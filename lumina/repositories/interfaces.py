"""Contratos de acceso a datos.

Los controladores solo conocen estas clases abstractas. En la fase 1 se implementan con
ficheros JSON (:mod:`lumina.repositories.json_repositories`); en la fase 2 bastará con
escribir otras implementaciones (por ejemplo ``SqlUserRepository``) sin tocar ni los
controladores ni las vistas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Collection, Sequence
from datetime import datetime
from pathlib import Path
from typing import Generic, Protocol, TypeVar

from ..models import Actuator, Alert, Camera, Gate, LogEntry, Product, Reading, Sale, Sensor, SystemConfig, User


class Identifiable(Protocol):
    """Cualquier entidad con un identificador de texto."""

    @property
    def id(self) -> str: ...


class DuplicateError(ValueError):
    """Ya existe un elemento con el mismo ``id`` (o, en los usuarios, con el mismo correo)."""


EntityT = TypeVar('EntityT', bound=Identifiable)


class Repository(ABC, Generic[EntityT]):
    """Colección de entidades identificadas por ``id``."""

    @abstractmethod
    def list_all(self) -> list[EntityT]:
        """Todas las entidades, en el orden en que están guardadas."""

    @abstractmethod
    def add(self, entity: EntityT, *, check: Callable[[list[EntityT]], object] | None = None) -> None:
        """Añade una entidad nueva. Lanza :class:`DuplicateError` si el ``id`` ya existe.

        ``check`` recibe las entidades actuales justo antes de guardar, en la misma transacción, y
        puede lanzar una excepción para que no se añada nada.
        """

    @abstractmethod
    def update(self, entity: EntityT) -> None:
        """Sustituye la entidad con el mismo ``id``. Lanza ``KeyError`` si no existe."""

    @abstractmethod
    def delete(self, entity_id: str) -> None:
        """Elimina la entidad (no hace nada si no existe)."""

    @abstractmethod
    def subscribe(self, listener: Callable[[], object]) -> None:
        """Llama a ``listener`` (sin argumentos) cada vez que esta colección guarda cambios.

        Se llama desde el hilo que guarda, justo después de escribir; si ``listener`` falla, el error
        se registra y la escritura sigue siendo válida. Así las pantallas abiertas se enteran al momento
        de una alerta nueva (revisión del 09/12/2026). Los cambios que haga otro proceso no se avisan:
        las pantallas los siguen viendo al releer los datos.
        """

    def get(self, entity_id: str) -> EntityT | None:
        return next((entity for entity in self.list_all() if entity.id == entity_id), None)

    def modify(self, entity_id: str, change: Callable[[EntityT], EntityT]) -> EntityT | None:
        """Aplica ``change`` a la versión actual de la entidad y guarda el resultado.

        Devuelve la entidad guardada, o ``None`` si no existe. Si ``change`` devuelve la misma
        entidad no se escribe nada, y si lanza una excepción tampoco. Las implementaciones deben
        hacerlo de forma atómica, para que ninguna otra escritura se cuele entre leer y guardar.
        """
        current = self.get(entity_id)
        if current is None:
            return None
        updated = change(current)
        if updated is not current:
            self.update(updated)
        return updated


class UserRepository(Repository[User], ABC):
    """Usuarios de la plataforma. ``add`` también lanza :class:`DuplicateError` si el correo ya existe."""

    def find_by_email(self, email: str) -> User | None:
        normalized = email.strip().casefold()
        return next((user for user in self.list_all() if user.email.casefold() == normalized), None)


class SensorRepository(Repository[Sensor], ABC):
    """Última lectura de cada sensor."""


class CameraRepository(Repository[Camera], ABC):
    """Cámaras de vigilancia."""


class ActuatorRepository(Repository[Actuator], ABC):
    """Estado de los actuadores (ventiladores, LED, alarma)."""


class AlertRepository(Repository[Alert], ABC):
    """Alertas e incidencias."""


class ReadingRepository(ABC):
    """Histórico de lecturas para estadísticas por variable y periodo."""

    @abstractmethod
    def list_all(self) -> list[Reading]: ...

    @abstractmethod
    def add(self, reading: Reading) -> None: ...

    @abstractmethod
    def record(self, readings: Sequence[Reading], *, keep: int | None = None) -> None:
        """Guarda ``readings`` sustituyendo las de la misma variable e instante, en una sola escritura.

        Con ``keep`` se conservan como mucho esas lecturas: se descartan las más antiguas.
        """


class ConfigRepository(ABC):
    """Configuración del establecimiento (un único documento)."""

    @abstractmethod
    def load(self) -> SystemConfig: ...

    @abstractmethod
    def save(self, config: SystemConfig) -> None: ...

    @abstractmethod
    def modify(self, change: Callable[[SystemConfig], SystemConfig]) -> SystemConfig:
        """Lee estrictamente, modifica y guarda el documento en una única transacción."""


class LogRepository(ABC):
    """Registro de actividad (solo se añaden entradas)."""

    @abstractmethod
    def list_all(self) -> list[LogEntry]: ...

    @abstractmethod
    def append(self, entry: LogEntry) -> None: ...

    def recent(self, limit: int | None = None) -> list[LogEntry]:
        """Entradas de la más reciente a la más antigua (a igual hora, primero la última añadida)."""
        ordered = sorted(enumerate(self.list_all()), key=lambda pair: (pair[1].timestamp, pair[0]), reverse=True)
        entries = [entry for _, entry in ordered]
        return entries if limit is None else entries[:limit]


class ProductRepository(Repository[Product], ABC):
    """Productos del inventario."""

    @abstractmethod
    def modify_all(self, change: Callable[[list[Product]], list[Product] | None]) -> list[Product]:
        """Cambia varios productos en una sola transacción (una venta con varias líneas).

        ``change`` recibe la versión actual de todos los productos y devuelve la lista que se guarda, o
        ``None`` para no escribir nada; si lanza una excepción, tampoco se escribe. Devuelve la lista
        guardada (o la actual, si no ha cambiado).
        """


class GateRepository(ABC):
    """Arcos antirrobo de la salida (solo se configuran en el JSON)."""

    @abstractmethod
    def list_all(self) -> list[Gate]: ...

    def get(self, gate_id: str) -> Gate | None:
        return next((gate for gate in self.list_all() if gate.id == gate_id), None)


class SaleRepository(ABC):
    """Ventas de las cajas (solo se añaden; se conservan las más recientes)."""

    @abstractmethod
    def list_all(self) -> list[Sale]: ...

    @abstractmethod
    def append(self, sale: Sale) -> None: ...

    def recent(self, limit: int | None = None) -> list[Sale]:
        """Ventas de la más reciente a la más antigua."""
        ordered = sorted(enumerate(self.list_all()), key=lambda pair: (pair[1].created_at, pair[0]), reverse=True)
        sales = [sale for _, sale in ordered]
        return sales if limit is None else sales[:limit]


class CaptureRepository(ABC):
    """Imágenes que guarda el análisis de las cámaras con YOLO (las personas recuadradas).

    Los JSON solo guardan una referencia (``capturas/<fichero>.jpg``), relativa a la carpeta de datos.
    """

    @abstractmethod
    def save(self, camera_id: str, moment: datetime, image: bytes) -> str:
        """Guarda una imagen JPEG con un nombre nuevo y devuelve su referencia."""

    @abstractmethod
    def path(self, reference: str) -> Path | None:
        """Fichero de una referencia válida, o ``None`` si no es una captura (p. ej. apunta fuera)."""

    @abstractmethod
    def remove_unused(self, keep: Collection[str], older_than: datetime) -> int:
        """Borra las capturas que no están en ``keep`` y son anteriores a ``older_than``; devuelve cuántas."""
