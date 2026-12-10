"""Agrupa todos los repositorios para inyectarlos en los controladores."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .captures import FileCaptureRepository
from .interfaces import (
    ActuatorRepository,
    AlertRepository,
    CameraRepository,
    CaptureRepository,
    ConfigRepository,
    GateRepository,
    LogRepository,
    ProductRepository,
    ReadingRepository,
    SaleRepository,
    SensorRepository,
    UserRepository,
)
from .json_repositories import (
    JsonActuatorRepository,
    JsonAlertRepository,
    JsonCameraRepository,
    JsonConfigRepository,
    JsonGateRepository,
    JsonLogRepository,
    JsonProductRepository,
    JsonReadingRepository,
    JsonSaleRepository,
    JsonSensorRepository,
    JsonUserRepository,
)
from .json_store import JsonFile


class DataFiles:
    """Nombres de los ficheros JSON de la carpeta de datos (arquitectura del anteproyecto)."""

    USERS = 'usuarios.json'
    SENSORS = 'sensores.json'
    ACTUATORS = 'actuadores.json'
    ALERTS = 'alertas.json'
    HISTORY = 'historicos.json'
    ACTIVITY = 'registros.json'
    CONFIGURATION = 'configuracion.json'
    INVENTORY = 'inventario.json'
    """Productos y arcos antirrobo (ampliación del 02/12/2026)."""
    SALES = 'ventas.json'
    """Ventas de las cajas (ampliación del 02/12/2026)."""
    CAPTURES = 'capturas'
    """Carpeta (no un JSON) con las imágenes en las que YOLO ha visto personas."""


@dataclass(frozen=True, slots=True)
class Repositories:
    """Punto único de acceso al Modelo."""

    users: UserRepository
    sensors: SensorRepository
    cameras: CameraRepository
    actuators: ActuatorRepository
    alerts: AlertRepository
    readings: ReadingRepository
    logs: LogRepository
    config: ConfigRepository
    captures: CaptureRepository
    products: ProductRepository
    gates: GateRepository
    sales: SaleRepository

    @classmethod
    def from_json_dir(cls, data_dir: Path) -> Repositories:
        """Crea los repositorios JSON leyendo los ficheros de ``data_dir``."""
        if not data_dir.is_dir():
            raise FileNotFoundError(f'No existe la carpeta de datos: {data_dir}')
        sensors_file = JsonFile(data_dir / DataFiles.SENSORS)  # sensores y cámaras comparten fichero
        inventory_file = JsonFile(data_dir / DataFiles.INVENTORY)  # igual que productos y arcos antirrobo
        return cls(
            users=JsonUserRepository(JsonFile(data_dir / DataFiles.USERS)),
            sensors=JsonSensorRepository(sensors_file),
            cameras=JsonCameraRepository(sensors_file),
            actuators=JsonActuatorRepository(JsonFile(data_dir / DataFiles.ACTUATORS)),
            alerts=JsonAlertRepository(JsonFile(data_dir / DataFiles.ALERTS)),
            readings=JsonReadingRepository(JsonFile(data_dir / DataFiles.HISTORY)),
            logs=JsonLogRepository(JsonFile(data_dir / DataFiles.ACTIVITY)),
            config=JsonConfigRepository(JsonFile(data_dir / DataFiles.CONFIGURATION)),
            captures=FileCaptureRepository(data_dir / DataFiles.CAPTURES),
            products=JsonProductRepository(inventory_file),
            gates=JsonGateRepository(inventory_file),
            sales=JsonSaleRepository(JsonFile(data_dir / DataFiles.SALES)),
        )
