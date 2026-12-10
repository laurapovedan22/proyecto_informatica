"""Enumerados del dominio.

El *valor* de cada miembro es exactamente el texto que aparece en los ficheros JSON,
así que sirven a la vez de contrato de datos y de vocabulario del código.
"""

from __future__ import annotations

from enum import StrEnum


class Permission(StrEnum):
    """Acciones que puede tener permitidas un rol (casos de uso del anteproyecto)."""

    VIEW_FACILITY = 'ver_establecimiento'
    VIEW_HISTORY = 'ver_historicos'
    SUPERVISE = 'supervisar'
    MANAGE_ALERTS = 'gestionar_alertas'
    CONTROL_ACTUATORS = 'controlar_actuadores'
    MANAGE_USERS = 'gestionar_usuarios'
    MANAGE_ADMINS = 'gestionar_administradores'
    """Gestionar las cuentas de administración: perfil, datos, activación y desbloqueo."""
    VIEW_ACTIVITY = 'ver_registros'
    CONFIGURE_SYSTEM = 'configurar_sistema'
    VIEW_INVENTORY = 'ver_inventario'
    """Consultar el inventario, las ventas y los avisos de productos sin stock."""
    MANAGE_INVENTORY = 'gestionar_inventario'
    """Reponer productos."""
    SELL = 'vender'
    """Cobrar en una caja."""


class Role(StrEnum):
    """Perfiles de usuario de Lumina, del que más permisos tiene al que menos."""

    SUPERADMIN = 'superadmin'
    ADMIN = 'admin'
    SECURITY = 'seguridad'
    MANAGER = 'gerente'
    CASHIER = 'cajero'
    """Cobra en las cajas y consulta el inventario (ampliación del 02/12/2026)."""

    @property
    def label(self) -> str:
        """Nombre completo del perfil (``Personal de seguridad``)."""
        return _ROLE_LABELS[self]

    @property
    def short_label(self) -> str:
        """Nombre corto para títulos (``Dashboard · Seguridad``)."""
        return _ROLE_SHORT_LABELS[self]

    @property
    def permissions(self) -> frozenset[Permission]:
        return _ROLE_PERMISSIONS[self]

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions

    def can_manage(self, role: Role | None) -> bool:
        """Si este perfil puede gestionar las cuentas con ``role`` y asignar ese perfil (``None``: solicitud).

        Los administradores gestionan seguridad, gerencia y solicitudes, pero no a otros
        administradores: eso corresponde al superadministrador. El perfil de superadministrador
        no lo gestiona ni lo asigna nadie desde la aplicación.
        """
        if not self.can(Permission.MANAGE_USERS) or role is Role.SUPERADMIN:
            return False
        return role is not Role.ADMIN or self.can(Permission.MANAGE_ADMINS)

    @property
    def assignable_roles(self) -> tuple[Role, ...]:
        """Perfiles que puede asignar, de menos a más permisos (el orden de los desplegables)."""
        return tuple(
            role for role in (Role.CASHIER, Role.MANAGER, Role.SECURITY, Role.ADMIN) if self.can_manage(role)
        )


_ROLE_LABELS: dict[Role, str] = {
    Role.SUPERADMIN: 'Superadministrador',
    Role.ADMIN: 'Administrador',
    Role.SECURITY: 'Personal de seguridad',
    Role.MANAGER: 'Gerente',
    Role.CASHIER: 'Cajero',
}

_ROLE_SHORT_LABELS: dict[Role, str] = {
    Role.SUPERADMIN: 'Superadministración',
    Role.ADMIN: 'Administración',
    Role.SECURITY: 'Seguridad',
    Role.MANAGER: 'Gerente',
    Role.CASHIER: 'Caja',
}

# El gerente solo consulta; seguridad supervisa y actúa; el cajero cobra y consulta el inventario; el
# administrador lo puede todo salvo gestionar a otros administradores, que es lo único que añade el
# superadministrador.
_ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.MANAGER: frozenset({Permission.VIEW_FACILITY, Permission.VIEW_HISTORY, Permission.VIEW_INVENTORY}),
    Role.CASHIER: frozenset({
        Permission.VIEW_FACILITY, Permission.VIEW_HISTORY, Permission.VIEW_INVENTORY, Permission.SELL,
    }),
    Role.SECURITY: frozenset({
        Permission.VIEW_FACILITY,
        Permission.VIEW_HISTORY,
        Permission.SUPERVISE,
        Permission.MANAGE_ALERTS,
        Permission.CONTROL_ACTUATORS,
    }),
    Role.ADMIN: frozenset(Permission) - {Permission.MANAGE_ADMINS},
    Role.SUPERADMIN: frozenset(Permission),
}


class SensorType(StrEnum):
    """Tipos de sensor del hexágono IoT."""

    TEMPERATURE = 'temperatura'
    HUMIDITY = 'humedad'
    MOTION = 'movimiento'
    DISTANCE = 'distancia'
    PEOPLE_COUNTER = 'contador_personas'
    VEHICLE_COUNTER = 'contador_vehiculos'

    @property
    def label(self) -> str:
        return _SENSOR_LABELS[self]

    @property
    def unit(self) -> str:
        return _SENSOR_UNITS[self]


_SENSOR_LABELS: dict[SensorType, str] = {
    SensorType.TEMPERATURE: 'Temperatura',
    SensorType.HUMIDITY: 'Humedad',
    SensorType.MOTION: 'Movimiento',
    SensorType.DISTANCE: 'Distancia',
    SensorType.PEOPLE_COUNTER: 'Contador de personas',
    SensorType.VEHICLE_COUNTER: 'Contador de vehículos',
}

_SENSOR_UNITS: dict[SensorType, str] = {
    SensorType.TEMPERATURE: '°C',
    SensorType.HUMIDITY: '%',
    SensorType.MOTION: '',
    SensorType.DISTANCE: 'cm',
    SensorType.PEOPLE_COUNTER: 'personas',
    SensorType.VEHICLE_COUNTER: 'coches',
}


class SensorStatus(StrEnum):
    """Estado operativo de un sensor o cámara."""

    ACTIVE = 'activo'
    ERROR = 'error'
    STALE = 'desactualizado'

    @property
    def label(self) -> str:
        return _SENSOR_STATUS_LABELS[self]


_SENSOR_STATUS_LABELS: dict[SensorStatus, str] = {
    SensorStatus.ACTIVE: 'Conectado',
    SensorStatus.ERROR: 'Error',
    SensorStatus.STALE: 'Desactualizado',
}


class ActuatorType(StrEnum):
    """Actuadores controlables desde la plataforma."""

    FAN = 'ventilador'
    LED = 'led'
    ALARM = 'alarma'

    @property
    def label(self) -> str:
        return _ACTUATOR_LABELS[self]


_ACTUATOR_LABELS: dict[ActuatorType, str] = {
    ActuatorType.FAN: 'Ventilador',
    ActuatorType.LED: 'LED de aviso',
    ActuatorType.ALARM: 'Alarma digital',
}


class ActuatorMode(StrEnum):
    """Quién decidió el estado actual del actuador."""

    AUTOMATIC = 'automatico'
    MANUAL = 'manual'


class AlertType(StrEnum):
    """Situaciones anómalas que generan una alerta."""

    RESTRICTED_MOTION = 'movimiento_zona_restringida'
    PERSON_IN_RESTRICTED_ZONE = 'persona_zona_restringida'
    """YOLO ha visto a una persona en la imagen de una cámara de una zona restringida."""
    CRITICAL_TEMPERATURE = 'temperatura_critica'
    SENSOR_FAILURE = 'fallo_sensor'
    THEFT = 'posible_robo'
    """Un producto con la etiqueta antirrobo activa (sin cobrar) ha cruzado el arco de la salida."""

    @property
    def label(self) -> str:
        return _ALERT_TYPE_LABELS[self]


_ALERT_TYPE_LABELS: dict[AlertType, str] = {
    AlertType.RESTRICTED_MOTION: 'Movimiento en zona restringida',
    AlertType.PERSON_IN_RESTRICTED_ZONE: 'Persona en zona restringida',
    AlertType.CRITICAL_TEMPERATURE: 'Temperatura crítica',
    AlertType.SENSOR_FAILURE: 'Fallo de sensor',
    AlertType.THEFT: 'Posible robo',
}


class AlertStatus(StrEnum):
    """Ciclo de vida de una alerta: pendiente → en revisión → resuelta."""

    PENDING = 'pendiente'
    IN_REVIEW = 'en_revision'
    RESOLVED = 'resuelta'

    @property
    def label(self) -> str:
        return _ALERT_STATUS_LABELS[self]

    @property
    def is_open(self) -> bool:
        return self is not AlertStatus.RESOLVED


_ALERT_STATUS_LABELS: dict[AlertStatus, str] = {
    AlertStatus.PENDING: 'Activa',
    AlertStatus.IN_REVIEW: 'En revisión',
    AlertStatus.RESOLVED: 'Resuelta',
}


class TheftVerdict(StrEnum):
    """Cómo cierra seguridad un aviso de posible robo (revisión del 09/12/2026)."""

    CONFIRMED = 'robo_confirmado'
    """Se lo han llevado sin pagar: el producto sale del stock."""
    FALSE_ALARM = 'falsa_alarma'
    """Estaba cobrado (etiqueta sin desactivar) o el arco se equivocó: el stock no cambia."""

    @property
    def label(self) -> str:
        return _THEFT_VERDICT_LABELS[self]


_THEFT_VERDICT_LABELS: dict[TheftVerdict, str] = {
    TheftVerdict.CONFIRMED: 'Robo confirmado',
    TheftVerdict.FALSE_ALARM: 'Falsa alarma',
}


class Metric(StrEnum):
    """Variables con histórico consultable."""

    OCCUPANCY = 'aforo'
    PARKING = 'parking'
    TEMPERATURE = 'temperatura'
    HUMIDITY = 'humedad'

    @property
    def label(self) -> str:
        return _METRIC_LABELS[self]

    @property
    def unit(self) -> str:
        return _METRIC_UNITS[self]


_METRIC_LABELS: dict[Metric, str] = {
    Metric.OCCUPANCY: 'Aforo del supermercado',
    Metric.PARKING: 'Ocupación del parking',
    Metric.TEMPERATURE: 'Temperatura',
    Metric.HUMIDITY: 'Humedad',
}

_METRIC_UNITS: dict[Metric, str] = {
    Metric.OCCUPANCY: 'personas',
    Metric.PARKING: 'coches',
    Metric.TEMPERATURE: '°C',
    Metric.HUMIDITY: '%',
}


class LogCategory(StrEnum):
    """Categoría de una entrada del registro de actividad."""

    SESSION = 'sesion'
    ACTUATOR = 'actuador'
    ALERT = 'alerta'
    USERS = 'usuarios'
    CONFIGURATION = 'configuracion'
    SYSTEM = 'sistema'
    INVENTORY = 'inventario'
    SALES = 'ventas'

    @property
    def label(self) -> str:
        return {
            LogCategory.SESSION: 'Sesión',
            LogCategory.ACTUATOR: 'Actuador',
            LogCategory.ALERT: 'Alerta',
            LogCategory.USERS: 'Usuarios',
            LogCategory.CONFIGURATION: 'Configuración',
            LogCategory.SYSTEM: 'Sistema',
            LogCategory.INVENTORY: 'Inventario',
            LogCategory.SALES: 'Ventas',
        }[self]


class PaymentMethod(StrEnum):
    """Forma de pago de una venta."""

    CARD = 'tarjeta'
    CASH = 'efectivo'

    @property
    def label(self) -> str:
        return {PaymentMethod.CARD: 'Tarjeta', PaymentMethod.CASH: 'Efectivo'}[self]


class StockLevel(StrEnum):
    """Estado del stock de un producto respecto a su mínimo."""

    AVAILABLE = 'disponible'
    LOW = 'bajo'
    OUT = 'agotado'

    @property
    def label(self) -> str:
        return {StockLevel.AVAILABLE: 'Disponible', StockLevel.LOW: 'Stock bajo', StockLevel.OUT: 'Sin stock'}[self]
