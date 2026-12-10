"""Series y estadísticas inmutables del periodo seleccionado (H4.1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .entities import Reading
from .enums import Metric


@dataclass(frozen=True, slots=True)
class HistorySeries:
    """Lecturas finitas ordenadas por fecha; los máximos conservan todos los empates."""

    metric: Metric
    day: date
    readings: tuple[Reading, ...]
    omitted: int = 0

    @property
    def peak(self) -> Reading | None:
        return max(self.readings, key=lambda reading: reading.value, default=None)

    @property
    def peak_hours(self) -> tuple[int, ...]:
        """Horas con la mayor ocupación observada, sin inferir entradas entre muestras."""
        peak = self.peak
        return tuple(sorted({item.timestamp.hour for item in self.readings if peak and item.value == peak.value}))

    @property
    def scale_max(self) -> float:
        return max((abs(item.value) for item in self.readings), default=1.0) or 1.0

    def latest(self, count: int) -> tuple[Reading, ...]:
        return self.readings[-count:] if count > 0 else ()


@dataclass(frozen=True, slots=True)
class HistorySnapshot:
    """Días disponibles, serie y afluencia obtenidos de una misma lectura del histórico."""

    days: tuple[date, ...]
    series: HistorySeries
    crowd: tuple[HistorySeries, ...]
