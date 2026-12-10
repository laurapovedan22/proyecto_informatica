"""Consulta autorizada de las cuatro variables y de las horas de mayor afluencia; muestras en vivo."""

from __future__ import annotations

import threading
from datetime import date, datetime, timedelta
from math import isfinite
from typing import ClassVar

from ..models import HistorySeries, HistorySnapshot, Metric, Permission, Reading, SensorType, User
from ..repositories import Repositories
from .analysis import FacilityAnalyzer
from .authorization import require_actor
from .clock import Clock
from .readings import ReadingFilter


class HistoryController:
    """Filtra por día antes de calcular gráficas, máximos y últimas lecturas."""

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        self._repositories = repositories
        self._clock = clock

    def snapshot(self, metric: Metric, day: date, actor: User) -> HistorySnapshot:
        require_actor(self._repositories.users, actor, Permission.VIEW_HISTORY)
        readings = self._repositories.readings.list_all()
        today = self._clock.today()
        days = tuple(sorted({today, today - timedelta(days=1), *(item.day for item in readings)}, reverse=True))

        def series(variable: Metric) -> HistorySeries:
            selected = [item for item in readings if item.metric is variable and item.day == day]
            valid = tuple(sorted((item for item in selected if isfinite(item.value)), key=lambda item: item.timestamp))
            return HistorySeries(variable, day, valid, len(selected) - len(valid))

        return HistorySnapshot(days, series(metric), (series(Metric.OCCUPANCY), series(Metric.PARKING)))

    def series(self, metric: Metric, day: date, actor: User) -> HistorySeries:
        return self.snapshot(metric, day, actor).series


class HistoryRecorder:
    """Guarda en ``historicos.json`` una muestra por hora y variable con las lecturas operativas actuales.

    Con los datos en vivo, la muestra de la hora en curso (``HH:00``) se actualiza con el valor más
    reciente, como mucho una vez por minuto; al cambiar de hora empieza otra. Así «Hoy» crece en
    directo en Históricos con el mismo formato horario que los datos de ejemplo. Una variable sin
    lecturas operativas no se anota: nunca se inventa un cero. Se conservan como máximo
    :attr:`MAX_READINGS` lecturas, descartando las más antiguas.
    """

    SAMPLE_EVERY: ClassVar[timedelta] = timedelta(minutes=1)
    MAX_READINGS: ClassVar[int] = 5000

    def __init__(self, repositories: Repositories, clock: Clock, readings: ReadingFilter | None = None) -> None:
        self._repositories = repositories
        self._clock = clock
        self._readings = readings or ReadingFilter()
        self._lock = threading.Lock()
        self._last: datetime | None = None

    def sample(self) -> tuple[Reading, ...]:
        """Anota (o actualiza) la muestra de la hora en curso y devuelve las lecturas guardadas."""
        with self._lock:
            now = self._clock.now()
            hour = now.replace(minute=0, second=0, microsecond=0)
            last = self._last
            same_hour = last is not None and last.replace(minute=0, second=0, microsecond=0) == hour
            if same_hour and last is not None and now - last < self.SAMPLE_EVERY:
                return ()
            config = self._repositories.config.load()
            health = self._readings.health(config, self._repositories.sensors.list_all(), now)
            store = self._readings.capacity(health, SensorType.PEOPLE_COUNTER, config.max_occupancy, now)
            parking = self._readings.capacity(
                health, SensorType.VEHICLE_COUNTER, config.parking_spaces, now, strict=True,
            )
            climate = FacilityAnalyzer.climate(config, health)
            values: dict[Metric, float | None] = {
                Metric.OCCUPANCY: store.occupied if store.known and store.updated_at is not None else None,
                Metric.PARKING: parking.occupied if parking.known and parking.updated_at is not None else None,
                Metric.TEMPERATURE: climate.temperature,
                Metric.HUMIDITY: climate.humidity,
            }
            readings = tuple(
                Reading(metric, hour, float(value)) for metric, value in values.items() if value is not None
            )
            if readings:
                self._repositories.readings.record(readings, keep=self.MAX_READINGS)
            self._last = now
            return readings
