"""Variables virtuales inmutables de cuentas, supervisión, análisis de imagen, inventario y ventas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .entities import Actuator, Alert, Camera, Gate, Product, Sale, Sensor, Zone
from .enums import SensorStatus, StockLevel


class SensorState(StrEnum):
    """Estado calculado de una lectura; no cambia el contrato JSON del sensor."""

    ACTIVE = 'Activo'
    ERROR = 'Error'
    STALE = 'Desactualizado'
    NO_DATA = 'Sin datos'


@dataclass(frozen=True, slots=True)
class CapacityStatus:
    """Ocupación ya acotada por el controlador entre cero y la capacidad.

    ``sources`` son los sensores con lectura válida que la componen y ``plausible`` dice si su suma puede
    ser real (no es negativa ni, en el parking, mayor que las plazas). Si no hay ninguno o la suma es
    imposible, la ocupación no se conoce: se muestra «Sin datos», nunca 0. ``discarded`` cuenta las lecturas
    no válidas aisladas (ruido) que se han descartado manteniendo la última válida.
    """

    occupied: int
    capacity: int
    updated_at: datetime | None
    sources: int = 1
    discarded: int = 0
    plausible: bool = True

    @property
    def known(self) -> bool:
        """``True`` si al menos un sensor da una lectura válida y la suma es posible."""
        return self.sources > 0 and self.plausible

    @property
    def available(self) -> int:
        return self.capacity - self.occupied

    @property
    def ratio(self) -> float:
        return self.occupied / self.capacity if self.capacity > 0 else 0.0


@dataclass(frozen=True, slots=True)
class ClimateStatus:
    """Media de lecturas operativas de la zona principal y sus instantes de lectura."""

    zone: Zone
    temperature: float | None
    humidity: float | None
    temperature_at: datetime | None
    humidity_at: datetime | None


@dataclass(frozen=True, slots=True)
class SensorHealth:
    """Sensor, zona y estado efectivo calculado por el controlador.

    Si ``discarded`` no es ``None``, el sensor acaba de mandar esa lectura no válida (ruido), que se ha
    descartado: ``sensor`` es entonces su última lectura válida (ver :mod:`lumina.controllers.readings`).
    """

    sensor: Sensor
    zone: Zone
    state: SensorState
    discarded: Sensor | None = None


@dataclass(frozen=True, slots=True)
class ZoneMotion:
    """Detección agregada de los sensores operativos de una zona."""

    zone: Zone
    sensors: tuple[SensorHealth, ...]
    detected: bool | None
    state: SensorState
    updated_at: datetime | None

    @property
    def label(self) -> str:
        if self.detected is None:
            return self.state.value
        return 'Movimiento detectado' if self.detected else 'Sin movimiento'


@dataclass(frozen=True, slots=True)
class CameraFeed:
    """Señal de cámara junto con la detección de su zona (sin alertas)."""

    camera: Camera
    zone: Zone
    motion: ZoneMotion

    @property
    def restricted_presence(self) -> bool:
        """YOLO ve a alguien en la imagen de una cámara activa de una zona restringida (piloto rojo)."""
        return self.camera.status is SensorStatus.ACTIVE and bool(self.camera.people) and self.zone.restricted


class VisionState(StrEnum):
    """Situación del análisis de imagen con YOLO."""

    STARTING = 'Preparando'
    READY = 'Activo'
    UNAVAILABLE = 'No disponible'


@dataclass(frozen=True, slots=True)
class VisionStatus:
    """Estado del análisis de imagen: el modelo en uso o, si no se puede analizar, el motivo."""

    state: VisionState = VisionState.STARTING
    detail: str = ''


@dataclass(frozen=True, slots=True)
class Headcount:
    """Personas distintas que ven a la vez las cámaras de una zona según YOLO.

    ``detections`` suma las personas de cada cámara; ``people`` las cuenta una sola vez aunque las vean
    dos cámaras (``duplicates``). ``cameras`` son las cámaras que entran en el recuento y ``missing``
    las de la zona que ahora no tienen imagen analizada.
    """

    zone: Zone
    people: int
    detections: int
    cameras: tuple[str, ...]
    analyzed_at: datetime | None
    missing: tuple[str, ...] = ()

    @property
    def duplicates(self) -> int:
        return self.detections - self.people


@dataclass(frozen=True, slots=True)
class FacilityStatus:
    """Datos del establecimiento comunes a todos los dashboards."""

    climate: ClimateStatus
    store: CapacityStatus
    parking: CapacityStatus
    sensors: tuple[SensorHealth, ...]
    last_reading_at: datetime | None
    headcount: Headcount | None = None
    """Recuento de YOLO en la zona principal (``None`` si ninguna cámara de la zona tiene vista)."""


@dataclass(frozen=True, slots=True)
class ZoneAlert:
    """Alerta localizada para los listados y los avisos de seguridad."""

    alert: Alert
    zone: Zone


@dataclass(frozen=True, slots=True)
class ZoneActuator:
    """Actuador con su zona, para mostrar el nombre de la zona y no su identificador."""

    actuator: Actuator
    zone: Zone


@dataclass(frozen=True, slots=True)
class SupervisionSnapshot:
    """Lecturas, cámaras y movimiento para la pantalla de supervisión."""

    alerts: tuple[ZoneAlert, ...]
    actuators: tuple[ZoneActuator, ...]
    cameras: tuple[CameraFeed, ...]
    zones: tuple[ZoneMotion, ...]
    sensors: tuple[SensorHealth, ...]
    last_reading_at: datetime | None
    headcount: Headcount | None = None
    gates: tuple[GateStatus, ...] = ()


@dataclass(frozen=True, slots=True)
class GateStatus:
    """Arco antirrobo con su zona, su alarma y su último aviso de posible robo."""

    gate: Gate
    zone: Zone
    alarm: Actuator | None
    last_alert: Alert | None


@dataclass(frozen=True, slots=True)
class SalesSummary:
    """Ventas de un día: tickets, unidades, importe y productos más vendidos (nombre y unidades)."""

    sales: int
    units: int
    revenue: float
    top: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True, slots=True)
class InventorySnapshot:
    """Pantalla de inventario: productos, ventas del día y últimas ventas."""

    products: tuple[Product, ...]
    today: SalesSummary
    recent: tuple[Sale, ...]

    def with_level(self, level: StockLevel) -> tuple[Product, ...]:
        return tuple(product for product in self.products if product.level is level)


@dataclass(frozen=True, slots=True)
class UserCounts:
    """Contadores del panel de administración."""

    total: int
    connected: int
    pending: int
    inactive: int = 0
    locked: int = 0
