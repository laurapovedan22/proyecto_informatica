"""Implementación de los repositorios sobre ficheros JSON (fase 1 del proyecto).

Cada clase sabe traducir entre su entidad y el objeto JSON correspondiente
(``_decode``/``_encode``). Las claves de los ficheros están en español porque son el
contrato de datos compartido con la parte IoT; ver el README para el formato completo.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Sequence
from math import isfinite
from typing import ClassVar, Generic, TypeVar

from ..models import (
    Actuator,
    ActuatorMode,
    ActuatorType,
    Alert,
    AlertStatus,
    AlertType,
    Area,
    Camera,
    Gate,
    LogCategory,
    LogEntry,
    Metric,
    PaymentMethod,
    Product,
    Reading,
    Role,
    Sale,
    SaleLine,
    Sensor,
    SensorStatus,
    SensorType,
    SystemConfig,
    TheftVerdict,
    User,
    Zone,
)
from .interfaces import (
    ActuatorRepository,
    AlertRepository,
    CameraRepository,
    ConfigRepository,
    DuplicateError,
    GateRepository,
    Identifiable,
    LogRepository,
    ProductRepository,
    ReadingRepository,
    SaleRepository,
    SensorRepository,
    UserRepository,
)
from .json_store import DataFormatError, JsonFile, JsonObject, Record, timestamp_to_json

ItemT = TypeVar('ItemT')
EntityT = TypeVar('EntityT', bound=Identifiable)

log = logging.getLogger(__name__)


class JsonCollection(ABC, Generic[ItemT]):
    """Lista de elementos guardada bajo la clave ``KEY`` de un fichero JSON."""

    KEY: ClassVar[str]

    def __init__(self, file: JsonFile) -> None:
        self._file = file
        self._listeners: list[Callable[[], object]] = []

    def subscribe(self, listener: Callable[[], object]) -> None:
        """Ver :meth:`lumina.repositories.interfaces.Repository.subscribe`."""
        self._listeners.append(listener)

    def _load(self, *, strict: bool = False) -> list[ItemT]:
        """Elementos del fichero; ``strict`` (al ir a escribir) exige la versión actual y válida."""
        records = Record.list_from(self._file.read(strict=strict), self.KEY, self._file.name)
        return [self._decode(record) for record in records]

    def _store(self, items: Iterable[ItemT]) -> None:
        document = dict(self._file.read(strict=True))  # conserva el resto de claves del fichero
        document[self.KEY] = [self._encode(item) for item in items]
        self._file.write(document)
        for listener in tuple(self._listeners):
            try:
                listener()
            except Exception:  # el cambio ya está guardado: un aviso fallido no lo invalida
                log.exception('No se ha podido avisar del cambio en %s', self._file.name)

    @abstractmethod
    def _decode(self, record: Record) -> ItemT:
        """Convierte un objeto JSON en un elemento del modelo."""

    @abstractmethod
    def _encode(self, item: ItemT) -> JsonObject:
        """Convierte un elemento del modelo en un objeto JSON."""


class JsonEntityCollection(JsonCollection[EntityT]):
    """Operaciones CRUD genéricas para entidades con ``id``."""

    def list_all(self) -> list[EntityT]:
        return self._load()

    def add(self, entity: EntityT, *, check: Callable[[list[EntityT]], object] | None = None) -> None:
        with self._file.lock:
            items = self._load(strict=True)
            self._check_new(entity, items)
            if check is not None:
                check(items)
            self._store([*items, entity])

    def update(self, entity: EntityT) -> None:
        with self._file.lock:
            items = self._load(strict=True)
            positions = [index for index, item in enumerate(items) if item.id == entity.id]
            if not positions:
                raise KeyError(f'No existe ningún elemento con id «{entity.id}» en {self._file.name}')
            items[positions[0]] = entity
            self._store(items)

    def modify(self, entity_id: str, change: Callable[[EntityT], EntityT]) -> EntityT | None:
        with self._file.lock:  # leer, cambiar y guardar sin que otra escritura de Lumina se cuele
            items = self._load(strict=True)
            position = next((index for index, item in enumerate(items) if item.id == entity_id), None)
            if position is None:
                return None
            current = items[position]
            updated = change(current)
            if updated is not current:
                items[position] = updated
                self._store(items)
            return updated

    def delete(self, entity_id: str) -> None:
        with self._file.lock:
            items = self._load(strict=True)
            remaining = [item for item in items if item.id != entity_id]
            if len(remaining) != len(items):
                self._store(remaining)

    def _check_new(self, entity: EntityT, items: list[EntityT]) -> None:
        """Lanza :class:`DuplicateError` si ``entity`` choca con un elemento existente."""
        if any(item.id == entity.id for item in items):
            raise DuplicateError(f'Ya existe un elemento con id «{entity.id}» en {self._file.name}')


class JsonUserRepository(JsonEntityCollection[User], UserRepository):
    """``usuarios.json`` › ``usuarios``."""

    KEY = 'usuarios'

    def _check_new(self, entity: User, items: list[User]) -> None:
        super()._check_new(entity, items)
        email = entity.email.casefold()
        if any(item.email.casefold() == email for item in items):
            raise DuplicateError(f'Ya existe una cuenta con el correo «{entity.email}» en {self._file.name}')

    def _decode(self, record: Record) -> User:
        return User(
            id=record.text('id'),
            name=record.text('nombre'),
            email=record.text('email'),
            password_hash=record.text('password_hash'),
            role=record.optional_choice('rol', Role),
            active=record.flag('activo', default=True),
            connected=record.flag('conectado', default=False),
            created_at=record.optional_timestamp('creado_en'),
            last_login_at=record.optional_timestamp('ultimo_acceso'),
            failed_attempts=record.optional_integer('intentos_fallidos') or 0,
            locked=record.flag('bloqueado', default=False),
        )

    def _encode(self, item: User) -> JsonObject:
        return {
            'id': item.id,
            'nombre': item.name,
            'email': item.email,
            'password_hash': item.password_hash,
            'rol': item.role.value if item.role is not None else None,
            'activo': item.active,
            'conectado': item.connected,
            'creado_en': timestamp_to_json(item.created_at),
            'ultimo_acceso': timestamp_to_json(item.last_login_at),
            'intentos_fallidos': item.failed_attempts,
            'bloqueado': item.locked,
        }


class JsonSensorRepository(JsonEntityCollection[Sensor], SensorRepository):
    """``sensores.json`` › ``sensores``."""

    KEY = 'sensores'

    def _decode(self, record: Record) -> Sensor:
        return Sensor(
            id=record.text('id'),
            name=record.text('nombre'),
            type=record.choice('tipo', SensorType),
            zone_id=record.text('zona'),
            value=record.measurement('valor'),
            status=record.optional_choice('estado', SensorStatus) or SensorStatus.ACTIVE,
            updated_at=record.optional_timestamp('actualizado_en'),
        )

    def _encode(self, item: Sensor) -> JsonObject:
        return {
            'id': item.id,
            'nombre': item.name,
            'tipo': item.type.value,
            'zona': item.zone_id,
            'valor': item.value,
            'estado': item.status.value,
            'actualizado_en': timestamp_to_json(item.updated_at),
        }


class JsonCameraRepository(JsonEntityCollection[Camera], CameraRepository):
    """``sensores.json`` › ``camaras``."""

    KEY = 'camaras'

    def _decode(self, record: Record) -> Camera:
        return Camera(
            id=record.text('id'),
            name=record.text('nombre'),
            zone_id=record.text('zona'),
            stream_url=record.optional_text('url'),
            status=record.optional_choice('estado', SensorStatus) or SensorStatus.ACTIVE,
            people=record.optional_integer('personas'),
            analyzed_at=record.optional_timestamp('analizada_en'),
            capture=record.optional_text('captura'),
            view=self._view(record),
            sightings=tuple(
                self._area(record, 'detecciones', *row, empty=True) for row in record.number_rows('detecciones', 4)
            ),
            image_analysis=record.flag('analisis_imagen', True),
        )

    @classmethod
    def _view(cls, record: Record) -> Area | None:
        view = record.optional_record('vista')
        if view is None:
            return None
        corners = (view.number('izquierda'), view.number('arriba'), view.number('derecha'), view.number('abajo'))
        return cls._area(record, 'vista', *corners)

    @staticmethod
    def _area(
        record: Record, key: str, left: float, top: float, right: float, bottom: float, *, empty: bool = False,
    ) -> Area:
        """Rectángulo de 0 a 1; ``empty`` admite recuadros sin anchura o altura (una detección degenerada)."""
        ordered = (left <= right and top <= bottom) if empty else (left < right and top < bottom)
        if not (ordered and left >= 0 and right <= 1 and top >= 0 and bottom <= 1):
            raise record.invalid(key, 'debe ser un rectángulo con coordenadas entre 0 y 1')
        return Area(left, top, right, bottom)

    def _encode(self, item: Camera) -> JsonObject:
        document: JsonObject = {
            'id': item.id,
            'nombre': item.name,
            'zona': item.zone_id,
            'url': item.stream_url,
            'estado': item.status.value,
            'personas': item.people,
            'analizada_en': timestamp_to_json(item.analyzed_at),
            'captura': item.capture,
        }
        if item.view is not None:
            view = item.view
            document['vista'] = {
                'izquierda': view.left, 'arriba': view.top, 'derecha': view.right, 'abajo': view.bottom,
            }
        if not item.image_analysis:  # solo se escribe la excepción: por defecto, YOLO analiza la cámara
            document['analisis_imagen'] = False
        if item.sightings:
            document['detecciones'] = [
                [round(area.left, 4), round(area.top, 4), round(area.right, 4), round(area.bottom, 4)]
                for area in item.sightings
            ]
        return document


class JsonActuatorRepository(JsonEntityCollection[Actuator], ActuatorRepository):
    """``actuadores.json`` › ``actuadores``."""

    KEY = 'actuadores'

    def _decode(self, record: Record) -> Actuator:
        return Actuator(
            id=record.text('id'),
            name=record.text('nombre'),
            type=record.choice('tipo', ActuatorType),
            zone_id=record.text('zona'),
            is_on=record.flag('encendido', default=False),
            mode=record.optional_choice('modo', ActuatorMode) or ActuatorMode.MANUAL,
            updated_at=record.optional_timestamp('actualizado_en'),
        )

    def _encode(self, item: Actuator) -> JsonObject:
        return {
            'id': item.id,
            'nombre': item.name,
            'tipo': item.type.value,
            'zona': item.zone_id,
            'encendido': item.is_on,
            'modo': item.mode.value,
            'actualizado_en': timestamp_to_json(item.updated_at),
        }


class JsonAlertRepository(JsonEntityCollection[Alert], AlertRepository):
    """``alertas.json`` › ``alertas``."""

    KEY = 'alertas'

    def _decode(self, record: Record) -> Alert:
        return Alert(
            id=record.text('id'),
            type=record.choice('tipo', AlertType),
            zone_id=record.text('zona'),
            created_at=record.timestamp('fecha_hora'),
            status=record.optional_choice('estado', AlertStatus) or AlertStatus.PENDING,
            description=record.optional_text('descripcion') or '',
            sensor_id=record.optional_text('sensor'),
            handled_by=record.optional_text('atendida_por'),
            updated_at=record.optional_timestamp('actualizada_en'),
            capture=record.optional_text('captura'),
            product_id=record.optional_text('producto'),
            sale_id=record.optional_text('venta'),
            verdict=record.optional_choice('veredicto', TheftVerdict),
        )

    def _encode(self, item: Alert) -> JsonObject:
        theft: JsonObject = {  # solo en los avisos de posible robo: el resto de alertas no cambia
            key: value for key, value in (
                ('producto', item.product_id),
                ('venta', item.sale_id),
                ('veredicto', item.verdict.value if item.verdict is not None else None),
            ) if value is not None
        }
        return {
            'id': item.id,
            'tipo': item.type.value,
            'zona': item.zone_id,
            'fecha_hora': timestamp_to_json(item.created_at),
            'estado': item.status.value,
            'descripcion': item.description,
            'sensor': item.sensor_id,
            'atendida_por': item.handled_by,
            'actualizada_en': timestamp_to_json(item.updated_at),
            'captura': item.capture,
            **theft,
        }


class JsonReadingRepository(JsonCollection[Reading], ReadingRepository):
    """``historicos.json`` › ``lecturas``."""

    KEY = 'lecturas'

    def list_all(self) -> list[Reading]:
        return self._load()

    def add(self, reading: Reading) -> None:
        with self._file.lock:
            self._store([*self._load(strict=True), reading])

    def record(self, readings: Sequence[Reading], *, keep: int | None = None) -> None:
        with self._file.lock:
            items = self._load(strict=True)
            positions = {(item.metric, item.timestamp): index for index, item in enumerate(items)}
            for reading in readings:
                index = positions.get((reading.metric, reading.timestamp))
                if index is None:
                    positions[(reading.metric, reading.timestamp)] = len(items)
                    items.append(reading)
                else:
                    items[index] = reading
            if keep is not None and len(items) > keep:
                newest = set(sorted(range(len(items)), key=lambda index: items[index].timestamp)[len(items) - keep:])
                items = [item for index, item in enumerate(items) if index in newest]
            self._store(items)

    def _decode(self, record: Record) -> Reading:
        return Reading(
            metric=record.choice('variable', Metric),
            timestamp=record.timestamp('fecha_hora'),
            value=record.number('valor'),
            sensor_status=record.optional_choice('estado', SensorStatus) or SensorStatus.ACTIVE,
        )

    def _encode(self, item: Reading) -> JsonObject:
        return {
            'variable': item.metric.value,
            'fecha_hora': timestamp_to_json(item.timestamp),
            'valor': item.value,
            'estado': item.sensor_status.value,
        }


class JsonConfigRepository(ConfigRepository):
    """``configuracion.json``. Si falta algún campo se usa el valor por defecto."""

    def __init__(self, file: JsonFile) -> None:
        self._file = file

    def load(self) -> SystemConfig:
        return self._load()

    def _load(self, *, strict: bool = False) -> SystemConfig:
        defaults = SystemConfig()
        record = Record(self._file.read(strict=strict), self._file.name)
        zones = tuple(
            Zone(id=zone.text('id'), name=zone.text('nombre'), restricted=zone.flag('restringida', default=False))
            for zone in record.records('zonas')
        )
        max_occupancy = record.optional_integer('aforo_maximo')
        parking_spaces = record.optional_integer('plazas_parking')
        fan_threshold = record.optional_number('umbral_temperatura')
        critical = record.optional_number('temperatura_critica')
        config = SystemConfig(
            facility_name=record.optional_text('establecimiento') or defaults.facility_name,
            max_occupancy=defaults.max_occupancy if max_occupancy is None else max_occupancy,
            parking_spaces=defaults.parking_spaces if parking_spaces is None else parking_spaces,
            fan_threshold=defaults.fan_threshold if fan_threshold is None else fan_threshold,
            critical_temperature=defaults.critical_temperature if critical is None else critical,
            max_reading_age_minutes=record.optional_integer('antiguedad_maxima_lectura_min'),
            main_zone_id=record.optional_text('zona_principal') or defaults.main_zone_id,
            zones=zones,
        )
        if any(
            not isfinite(value) or not -10 <= value <= 60
            for value in (config.fan_threshold, config.critical_temperature)
        ) or config.critical_temperature <= config.fan_threshold:
            raise DataFormatError(
                f'{self._file.name}: temperaturas finitas entre -10 y 60 °C; la crítica debe superar el umbral'
            )
        return config

    def modify(self, change: Callable[[SystemConfig], SystemConfig]) -> SystemConfig:
        with self._file.lock:
            current = self._load(strict=True)
            updated = change(current)
            if updated != current:
                self.save(updated)
            return updated

    def save(self, config: SystemConfig) -> None:
        with self._file.lock:
            document = dict(self._file.read(strict=True))
            document.update({
                'establecimiento': config.facility_name,
                'aforo_maximo': config.max_occupancy,
                'plazas_parking': config.parking_spaces,
                'umbral_temperatura': config.fan_threshold,
                'temperatura_critica': config.critical_temperature,
                'antiguedad_maxima_lectura_min': config.max_reading_age_minutes,
                'zona_principal': config.main_zone_id,
                'zonas': [
                    {'id': zone.id, 'nombre': zone.name, 'restringida': zone.restricted} for zone in config.zones
                ],
            })
            self._file.write(document)


class JsonLogRepository(JsonCollection[LogEntry], LogRepository):
    """``registros.json`` › ``registros``. Conserva como máximo ``max_entries`` entradas."""

    KEY = 'registros'

    def __init__(self, file: JsonFile, max_entries: int = 1000) -> None:
        super().__init__(file)
        self._max_entries = min(max(max_entries, 1), 1000)

    def list_all(self) -> list[LogEntry]:
        return self._load()

    def append(self, entry: LogEntry) -> None:
        with self._file.lock:
            entries = [*self._load(strict=True), entry]
            if len(entries) > self._max_entries:
                entries = sorted(entries, key=lambda item: item.timestamp)[-self._max_entries:]
            self._store(entries)

    def _decode(self, record: Record) -> LogEntry:
        return LogEntry(
            timestamp=record.timestamp('fecha_hora'),
            actor=record.text('usuario'),
            action=record.text('accion'),
            category=record.choice('categoria', LogCategory),
        )

    def _encode(self, item: LogEntry) -> JsonObject:
        return {
            'fecha_hora': timestamp_to_json(item.timestamp),
            'usuario': item.actor,
            'accion': item.action,
            'categoria': item.category.value,
        }


class JsonProductRepository(JsonEntityCollection[Product], ProductRepository):
    """``inventario.json`` › ``productos``."""

    KEY = 'productos'

    def modify_all(self, change: Callable[[list[Product]], list[Product] | None]) -> list[Product]:
        with self._file.lock:
            items = self._load(strict=True)
            updated = change(list(items))
            if updated is None or updated == items:
                return items
            ids = [item.id for item in updated]
            if len(set(ids)) != len(ids):
                raise DuplicateError(f'Hay productos repetidos en {self._file.name}')
            self._store(updated)
            return updated

    def _decode(self, record: Record) -> Product:
        price = record.number('precio')
        stock, minimum = record.integer('stock'), record.optional_integer('stock_minimo') or 0
        if not isfinite(price) or price < 0:
            raise record.invalid('precio', 'debe ser un número mayor o igual que cero')
        if stock < 0 or minimum < 0:
            raise record.invalid('stock', 'y «stock_minimo» no pueden ser negativos')
        return Product(
            id=record.text('id'),
            name=record.text('nombre'),
            category=record.text('categoria'),
            price=price,
            stock=stock,
            min_stock=minimum,
            tagged=record.flag('antirrobo', default=False),
            updated_at=record.optional_timestamp('actualizado_en'),
        )

    def _encode(self, item: Product) -> JsonObject:
        return {
            'id': item.id,
            'nombre': item.name,
            'categoria': item.category,
            'precio': item.price,
            'stock': item.stock,
            'stock_minimo': item.min_stock,
            'antirrobo': item.tagged,
            'actualizado_en': timestamp_to_json(item.updated_at),
        }


class JsonGateRepository(JsonCollection[Gate], GateRepository):
    """``inventario.json`` › ``arcos``."""

    KEY = 'arcos'

    def list_all(self) -> list[Gate]:
        return self._load()

    def _decode(self, record: Record) -> Gate:
        return Gate(
            id=record.text('id'),
            name=record.text('nombre'),
            zone_id=record.text('zona'),
            camera_id=record.optional_text('camara'),
            alarm_id=record.optional_text('alarma'),
        )

    def _encode(self, item: Gate) -> JsonObject:
        return {
            'id': item.id,
            'nombre': item.name,
            'zona': item.zone_id,
            'camara': item.camera_id,
            'alarma': item.alarm_id,
        }


class JsonSaleRepository(JsonCollection[Sale], SaleRepository):
    """``ventas.json`` › ``ventas``. Conserva como máximo ``max_entries`` ventas (las más recientes)."""

    KEY = 'ventas'

    def __init__(self, file: JsonFile, max_entries: int = 1000) -> None:
        super().__init__(file)
        self._max_entries = min(max(max_entries, 1), 1000)

    def list_all(self) -> list[Sale]:
        return self._load()

    def append(self, sale: Sale) -> None:
        with self._file.lock:
            sales = [*self._load(strict=True), sale]
            if len(sales) > self._max_entries:
                sales = sorted(sales, key=lambda item: item.created_at)[-self._max_entries:]
            self._store(sales)

    def _decode(self, record: Record) -> Sale:
        lines: list[SaleLine] = []
        for line in record.records('lineas'):
            quantity, price = line.integer('cantidad'), line.number('precio')
            if quantity <= 0 or not isfinite(price) or price < 0:
                raise line.invalid('cantidad', 'debe ser positiva y el precio mayor o igual que cero')
            lines.append(SaleLine(line.text('producto'), line.text('nombre'), quantity, price))
        if not lines:
            raise record.invalid('lineas', 'debe tener al menos una línea')
        return Sale(
            id=record.text('id'),
            created_at=record.timestamp('fecha_hora'),
            till=record.text('caja'),
            cashier=record.text('cajero'),
            lines=tuple(lines),
            payment=record.choice('pago', PaymentMethod),
        )

    def _encode(self, item: Sale) -> JsonObject:
        return {
            'id': item.id,
            'fecha_hora': timestamp_to_json(item.created_at),
            'caja': item.till,
            'cajero': item.cashier,
            'lineas': [
                {'producto': line.product_id, 'nombre': line.name, 'cantidad': line.quantity, 'precio': line.price}
                for line in item.lines
            ],
            'total': item.total,
            'pago': item.payment.value,
        }
