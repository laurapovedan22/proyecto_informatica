"""Lecturas no válidas aisladas (ruido) de los sensores (revisión del 09/12/2026).

Una sola lectura no válida del contador del parking (por ruido) dejaba la ocupación a 0: la lectura se
descartaba y, sin ninguna otra, el total salía cero. Lo mismo pasaba con un valor imposible, que se recortaba
a 0 (negativo) o al parking completo (más coches que plazas). Ahora :class:`ReadingFilter` recuerda la última
lectura válida de cada sensor y la última ocupación posible de la tienda y del parking, y:

- si un sensor que funcionaba manda una lectura no válida (sin valor o no numérica) y su estado sigue siendo
  «activo», se descarta y se sigue usando la última válida mientras el problema dure como mucho
  :attr:`ReadingFilter.TOLERANCE`; la tabla de sensores lo indica («descartada: …»);
- si la suma de los contadores sale imposible, se mantiene igualmente la última ocupación posible (los
  contadores se suman con signo, así que un contador de salidas negativo sí es válido: lo imposible es la
  suma, ver :meth:`FacilityAnalyzer.capacity`);
- si el problema dura más, es una avería: el sensor queda en error, como antes (con su alerta de fallo), y la
  ocupación muestra «Sin datos», nunca un 0 inventado;
- si es el propio sensor el que informa de su error (``"estado": "error"``, el escenario «fallo» del
  simulador), cuenta desde el primer momento, como antes.

No se aplica a los sensores de movimiento: una detección perdida no se puede suponer igual a la anterior.
Todos los controladores comparten el mismo filtro (:class:`lumina.controllers.Services`), así que dashboard,
Supervisión, reglas e históricos ven lo mismo. Este módulo no importa NiceGUI.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import ClassVar

from ..models import CapacityStatus, Sensor, SensorHealth, SensorState, SensorStatus, SensorType, SystemConfig
from .analysis import FacilityAnalyzer


class ReadingFilter:
    """Estado de los sensores sin que una lectura no válida aislada borre la última válida."""

    TOLERANCE: ClassVar[timedelta] = timedelta(seconds=30)
    """Tiempo que se mantiene la última lectura válida mientras solo llegan lecturas no válidas."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._valid: dict[str, Sensor] = {}
        """Última lectura válida de cada sensor."""
        self._invalid_since: dict[str, datetime] = {}
        """Desde cuándo un sensor solo manda lecturas no válidas."""
        self._capacities: dict[SensorType, CapacityStatus] = {}
        """Última ocupación posible de cada tipo de contador."""
        self._impossible_since: dict[SensorType, datetime] = {}
        """Desde cuándo la suma de un tipo de contador sale imposible."""

    def health(self, config: SystemConfig, sensors: Sequence[Sensor], now: datetime) -> tuple[SensorHealth, ...]:
        """Como :meth:`FacilityAnalyzer.health`, pero sustituye las lecturas no válidas aisladas."""
        items = FacilityAnalyzer.health(config, sensors, now)
        with self._lock:
            return tuple(self._filter(item, config, now) for item in items)

    def capacity(
        self,
        health: Sequence[SensorHealth],
        sensor_type: SensorType,
        capacity: int,
        now: datetime,
        *,
        strict: bool = False,
    ) -> CapacityStatus:
        """Como :meth:`FacilityAnalyzer.capacity`, pero una suma imposible aislada mantiene la última posible."""
        status = FacilityAnalyzer.capacity(health, sensor_type, capacity, strict=strict)
        with self._lock:
            if status.known:
                self._capacities[sensor_type] = status
                self._impossible_since.pop(sensor_type, None)
                return status
            if status.sources == 0:  # ningún sensor válido: de eso ya se ocupa health()
                self._impossible_since.pop(sensor_type, None)
                return status
            since = self._impossible_since.setdefault(sensor_type, now)
            last = self._capacities.get(sensor_type)
            if last is None or last.capacity != status.capacity or now - since > self.TOLERANCE:
                return status
            return replace(last, discarded=status.discarded + 1)

    def _filter(self, item: SensorHealth, config: SystemConfig, now: datetime) -> SensorHealth:
        sensor = item.sensor
        if item.state is SensorState.ACTIVE:
            self._valid[sensor.id] = sensor
            self._invalid_since.pop(sensor.id, None)
            return item
        if not self.is_noise(item):
            self._invalid_since.pop(sensor.id, None)
            return item
        since = self._invalid_since.setdefault(sensor.id, now)
        last = self._valid.get(sensor.id)
        if last is None or now - since > self.TOLERANCE:
            return item  # sin lectura válida anterior, o ya no es ruido sino una avería
        if FacilityAnalyzer.sensor_state(last, now, config.max_reading_age_minutes) is not SensorState.ACTIVE:
            return item  # la última válida también ha caducado
        held = replace(last, name=sensor.name, zone_id=sensor.zone_id)
        return SensorHealth(held, item.zone, SensorState.ACTIVE, discarded=sensor)

    @staticmethod
    def is_noise(item: SensorHealth) -> bool:
        """Lectura no válida de un sensor que dice estar activo (no de uno que informa de su propio error)."""
        sensor = item.sensor
        return (
            sensor.type is not SensorType.MOTION
            and sensor.status is SensorStatus.ACTIVE
            and item.state in (SensorState.ERROR, SensorState.NO_DATA)
        )
