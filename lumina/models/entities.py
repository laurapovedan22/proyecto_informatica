"""Entidades del dominio (H1.1: modelo de datos de Lumina).

Todas son *dataclasses* inmutables (``frozen``): para cambiar algo se crea una copia con
los métodos ``with_*``… y se guarda a través del repositorio. Así ninguna vista puede
modificar por accidente datos compartidos entre usuarios.

En el Sprint 1 solo los usuarios tienen comportamiento. El resto de entidades definen el
contrato de datos de sensores, cámaras, actuadores, alertas e históricos (ver
``docs/esquemas-json.md``) sobre el que se construirán los Sprints 2 a 4. Las cámaras guardan
además el último análisis de imagen con YOLO (ampliación del 18/11/2026). La ampliación del 02/12/2026
añade la vista de cada cámara en el plano de la tienda (para no contar dos veces a la misma persona),
los productos del inventario, las ventas de las cajas y los arcos antirrobo de la salida.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import ClassVar
from urllib.parse import urlparse

from .enums import (
    ActuatorMode,
    ActuatorType,
    AlertStatus,
    AlertType,
    LogCategory,
    Metric,
    PaymentMethod,
    Permission,
    Role,
    SensorStatus,
    SensorType,
    StockLevel,
    TheftVerdict,
)


@dataclass(frozen=True, slots=True)
class User:
    """Cuenta de acceso. ``role=None`` indica una solicitud pendiente de aprobación."""

    id: str
    name: str
    email: str
    password_hash: str = field(repr=False)
    role: Role | None = None
    active: bool = True
    connected: bool = False
    created_at: datetime | None = None
    last_login_at: datetime | None = None
    failed_attempts: int = 0
    """Contraseñas incorrectas seguidas desde el último inicio de sesión correcto o desbloqueo."""
    locked: bool = False
    """Bloqueada por intentos fallidos: no puede iniciar sesión hasta que la desbloquee un administrador."""

    @property
    def is_pending(self) -> bool:
        return self.role is None

    @property
    def can_sign_in(self) -> bool:
        """Cuenta activa y con perfil. El bloqueo solo impide iniciar sesiones nuevas: no cierra las abiertas."""
        return self.active and self.role is not None

    @property
    def role_label(self) -> str:
        return self.role.label if self.role is not None else 'Pendiente de aprobación'

    def can(self, permission: Permission) -> bool:
        return self.role is not None and self.role.can(permission)

    def can_manage(self, other: User) -> bool:
        """Puede cambiar la cuenta ``other`` desde «Usuarios»: nunca la propia ni una de su rango o superior.

        Así los administradores no se pueden modificar entre sí; solo el superadministrador
        gestiona sus cuentas (ver :meth:`Role.can_manage`).
        """
        return self.role is not None and self.id != other.id and self.role.can_manage(other.role)

    def signed_in(self, at: datetime) -> User:
        return replace(self, connected=True, last_login_at=at, failed_attempts=0)

    def signed_out(self) -> User:
        return replace(self, connected=False)

    def with_failed_attempt(self, max_attempts: int) -> User:
        """Suma una contraseña incorrecta; al llegar a ``max_attempts`` seguidas, la cuenta se bloquea."""
        attempts = self.failed_attempts + 1
        return replace(self, failed_attempts=attempts, locked=self.locked or attempts >= max_attempts)

    def unlocked(self) -> User:
        """Cuenta desbloqueada por el administrador, con el contador de intentos a cero."""
        return replace(self, failed_attempts=0, locked=False)

    def with_role(self, role: Role) -> User:
        return replace(self, role=role)

    def with_active(self, active: bool) -> User:
        return replace(self, active=active, connected=self.connected and active)

    def with_profile(self, name: str, email: str) -> User:
        return replace(self, name=name, email=email)

    def with_password_hash(self, password_hash: str) -> User:
        return replace(self, password_hash=password_hash)


@dataclass(frozen=True, slots=True)
class Zone:
    """Zona supervisada del establecimiento (tienda, almacén, parking…)."""

    id: str
    name: str
    restricted: bool = False


@dataclass(frozen=True, slots=True)
class SystemConfig:
    """Parámetros del establecimiento (``configuracion.json``); editables en el Sprint 3."""

    facility_name: str = 'Supermercado Lumina'
    max_occupancy: int = 150
    parking_spaces: int = 50
    fan_threshold: float = 26.0
    """Temperatura (°C) a partir de la cual debe activarse el ventilador."""
    critical_temperature: float = 30.0
    """Temperatura (°C) que genera un aviso al personal de seguridad."""
    max_reading_age_minutes: int | None = None
    """Antigüedad máxima de una lectura antes de marcar el sensor como desactualizado."""
    main_zone_id: str = 'tienda'
    """Zona cuyas condiciones ambientales se muestran en los dashboards."""
    zones: tuple[Zone, ...] = ()


@dataclass(frozen=True, slots=True)
class Sensor:
    """Última lectura conocida de un sensor físico (o simulado)."""

    id: str
    name: str
    type: SensorType
    zone_id: str
    value: float | None = None
    """Valor numérico; en los sensores de movimiento 1 = detectado y 0 = sin movimiento."""
    status: SensorStatus = SensorStatus.ACTIVE
    updated_at: datetime | None = None

    @property
    def unit(self) -> str:
        return self.type.unit


@dataclass(frozen=True, slots=True)
class Area:
    """Rectángulo con coordenadas de 0 a 1: una persona en la imagen o lo que cubre una cámara en el plano."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def size(self) -> float:
        return max(self.width, 0.0) * max(self.height, 0.0)

    @property
    def is_empty(self) -> bool:
        return self.width <= 0 or self.height <= 0

    def intersection(self, other: Area) -> Area | None:
        """Parte común de los dos rectángulos (``None`` si no se tocan)."""
        common = Area(
            max(self.left, other.left), max(self.top, other.top),
            min(self.right, other.right), min(self.bottom, other.bottom),
        )
        return None if common.is_empty else common

    def overlap(self, other: Area) -> float:
        """Intersección sobre unión (de 0, sin parte común, a 1, idénticos)."""
        common = self.intersection(other)
        if common is None:
            return 0.0
        return common.size / (self.size + other.size - common.size)

    def place(self, inner: Area) -> Area:
        """Pasa ``inner``, relativo a este rectángulo, a las coordenadas en las que está este."""
        return Area(
            self.left + inner.left * self.width, self.top + inner.top * self.height,
            self.left + inner.right * self.width, self.top + inner.bottom * self.height,
        )


@dataclass(frozen=True, slots=True)
class Camera:
    """Cámara de vigilancia con el último análisis de imagen de YOLO.

    ``stream_url`` admite un vídeo, una imagen o un flujo MJPEG. El análisis funciona como la lectura
    de un sensor: ``people`` son las personas que YOLO vio en el último fotograma analizado
    (``None`` = sin analizar o sin imagen), ``analyzed_at`` cuándo, y ``capture`` la imagen guardada
    con las personas recuadradas (``capturas/…jpg``, solo si vio a alguien).

    ``view`` es la parte del plano de la tienda que cubre la cámara y ``sightings`` dónde estaba cada
    persona en la imagen (de 0 a 1). Con ambos, el recuento sabe que dos cámaras ven a la misma
    persona cuando sus recuadros coinciden en la parte del plano que cubren las dos.

    ``image_analysis`` indica si YOLO analiza la cámara. El parking no se analiza (revisión del
    09/12/2026): solo se ve su vídeo, y ni las reglas ni el recuento usan lo que hubiera guardado.
    """

    VIDEO_EXTENSIONS: ClassVar[tuple[str, ...]] = ('.mp4', '.m4v', '.webm', '.ogv', '.ogg', '.mov')

    id: str
    name: str
    zone_id: str
    stream_url: str | None = None
    status: SensorStatus = SensorStatus.ACTIVE
    people: int | None = None
    analyzed_at: datetime | None = None
    capture: str | None = None
    view: Area | None = None
    sightings: tuple[Area, ...] = ()
    image_analysis: bool = True

    @property
    def signal(self) -> tuple[str, str, str, str | None, SensorStatus, bool]:
        """Lo que se ve en pantalla de la cámara, sin el análisis (que cambia en cada ciclo)."""
        return (self.id, self.name, self.zone_id, self.stream_url, self.status, self.image_analysis)

    @property
    def analysis(self) -> tuple[int | None, datetime | None, str | None, tuple[Area, ...]]:
        return (self.people, self.analyzed_at, self.capture, self.sightings)

    @classmethod
    def is_video_url(cls, url: str) -> bool:
        """Las URL de vídeo se reconocen por la extensión del fichero (sin contar la consulta)."""
        return urlparse(url).path.lower().endswith(cls.VIDEO_EXTENSIONS)

    def with_analysis(
        self, people: int | None, at: datetime, capture: str | None = None, sightings: tuple[Area, ...] = (),
    ) -> Camera:
        """Resultado de analizar un fotograma (``people=None``: no había imagen que analizar)."""
        return replace(self, people=people, analyzed_at=at, capture=capture, sightings=sightings)

    def without_analysis(self) -> Camera:
        """La misma cámara sin ningún análisis guardado (la misma, si no tenía ninguno)."""
        if self.analysis == (None, None, None, ()):
            return self
        return replace(self, people=None, analyzed_at=None, capture=None, sightings=())


@dataclass(frozen=True, slots=True)
class Actuator:
    """Ventilador, LED de aviso o alarma digital."""

    id: str
    name: str
    type: ActuatorType
    zone_id: str
    is_on: bool = False
    mode: ActuatorMode = ActuatorMode.MANUAL
    updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Alert:
    """Incidencia detectada (movimiento en zona restringida, temperatura crítica…)."""

    id: str
    type: AlertType
    zone_id: str
    created_at: datetime
    status: AlertStatus = AlertStatus.PENDING
    description: str = ''
    sensor_id: str | None = None
    """Sensor o cámara que la detectó."""
    handled_by: str | None = None
    updated_at: datetime | None = None
    capture: str | None = None
    """Imagen en la que YOLO vio a la persona (``capturas/…jpg``), en las alertas de las cámaras."""
    product_id: str | None = None
    """Producto que hizo saltar el arco (avisos de posible robo)."""
    sale_id: str | None = None
    """Venta reciente de ese producto: probablemente se cobró y no se desactivó la etiqueta."""
    verdict: TheftVerdict | None = None
    """Robo confirmado o falsa alarma, cuando seguridad cierra un aviso de posible robo."""

    @property
    def is_open(self) -> bool:
        return self.status.is_open

    @property
    def probable_false_alarm(self) -> bool:
        """El producto del aviso se había cobrado poco antes en una caja."""
        return self.sale_id is not None


@dataclass(frozen=True, slots=True)
class Reading:
    """Lectura histórica de una variable en un instante."""

    metric: Metric
    timestamp: datetime
    value: float
    sensor_status: SensorStatus = SensorStatus.ACTIVE

    @property
    def day(self) -> date:
        return self.timestamp.date()


@dataclass(frozen=True, slots=True)
class LogEntry:
    """Entrada del registro de actividad (trazabilidad de accesos y acciones)."""

    timestamp: datetime
    actor: str
    action: str
    category: LogCategory = LogCategory.SYSTEM


@dataclass(frozen=True, slots=True)
class Product:
    """Producto del inventario (``inventario.json`` › ``productos``).

    ``tagged``: lleva etiqueta antirrobo. Se desactiva al cobrarlo; si cruza el arco de la salida sin
    pasar por caja, salta la alarma.
    """

    id: str
    name: str
    category: str
    price: float
    stock: int
    min_stock: int = 0
    tagged: bool = False
    updated_at: datetime | None = None

    @property
    def level(self) -> StockLevel:
        if self.stock <= 0:
            return StockLevel.OUT
        return StockLevel.LOW if self.stock <= self.min_stock else StockLevel.AVAILABLE

    def with_stock(self, stock: int, at: datetime) -> Product:
        return replace(self, stock=max(stock, 0), updated_at=at)


@dataclass(frozen=True, slots=True)
class SaleLine:
    """Línea de un ticket: producto, unidades y precio unitario en el momento de la venta."""

    product_id: str
    name: str
    quantity: int
    price: float

    @property
    def amount(self) -> float:
        return round(self.quantity * self.price, 2)


@dataclass(frozen=True, slots=True)
class Sale:
    """Venta cobrada en una caja (``ventas.json`` › ``ventas``)."""

    id: str
    created_at: datetime
    till: str
    cashier: str
    """Quien cobró: el nombre de la cuenta o «Simulador de cajas»."""
    lines: tuple[SaleLine, ...]
    payment: PaymentMethod = PaymentMethod.CARD

    @property
    def total(self) -> float:
        return round(sum(line.amount for line in self.lines), 2)

    @property
    def units(self) -> int:
        return sum(line.quantity for line in self.lines)


@dataclass(frozen=True, slots=True)
class Gate:
    """Arco antirrobo (``inventario.json`` › ``arcos``): detecta las etiquetas sin desactivar.

    ``camera_id`` es la cámara que lo enfoca (su última imagen acompaña a la alerta) y ``alarm_id`` la
    alarma que hace sonar.
    """

    id: str
    name: str
    zone_id: str
    camera_id: str | None = None
    alarm_id: str | None = None
