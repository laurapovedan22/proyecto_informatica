"""Consulta del establecimiento para los dashboards (H2.2 y H2.3)."""

from __future__ import annotations

from ..models import FacilityStatus, SensorType
from ..repositories import Repositories
from .analysis import FacilityAnalyzer
from .clock import Clock
from .headcount import HeadcountFusion
from .readings import ReadingFilter


class FacilityController:
    """Combina configuración, sensores y el recuento de las cámaras; no consulta alertas ni actuadores."""

    def __init__(self, repositories: Repositories, clock: Clock, readings: ReadingFilter | None = None) -> None:
        self._repositories = repositories
        self._clock = clock
        self._readings = readings or ReadingFilter()

    def status(self) -> FacilityStatus:
        config = self._repositories.config.load()
        sensors = self._repositories.sensors.list_all()
        now = self._clock.now()
        health = self._readings.health(config, sensors, now)
        return FacilityStatus(
            climate=FacilityAnalyzer.climate(config, health),
            store=self._readings.capacity(health, SensorType.PEOPLE_COUNTER, config.max_occupancy, now),
            parking=self._readings.capacity(
                health, SensorType.VEHICLE_COUNTER, config.parking_spaces, now, strict=True,
            ),
            sensors=health,
            last_reading_at=FacilityAnalyzer.latest_update(sensors),
            headcount=HeadcountFusion.count(
                FacilityAnalyzer.zone(config, config.main_zone_id), self._repositories.cameras.list_all(), now,
                config.max_reading_age_minutes,
            ),
        )
