"""Históricos y horas de mayor afluencia por variable y día (H4.1)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ...models import HistorySnapshot, Metric, Permission
from ..components import BarChart, BarDatum, Box, DataTable, Note, PageHeader, Panel, SelectField, Text
from ..formatting import Formatter
from ..routes import Route
from ..theme import Theme
from .base import ProtectedPage


class HistoryPage(ProtectedPage):
    """La gráfica, el máximo, las últimas lecturas y la afluencia comparten el periodo."""

    route = Route.HISTORY
    title = 'Históricos'
    permission = Permission.VIEW_HISTORY
    LATEST_READINGS = 3

    def render(self) -> None:
        PageHeader('Históricos', 'Evolución de las lecturas por día y hora')
        self._metric = Metric.OCCUPANCY
        self._day = self.services.clock.today()
        with Box(Theme.HISTORY_CONTROLS):
            SelectField(
                'Variable', {metric.value: metric.label for metric in Metric}, value=self._metric.value,
                on_change=self._select_metric, marker='history-metric',
            )
            self._period = SelectField(
                'Periodo', self._options((self._day, self._day - timedelta(days=1))), value=self._day.isoformat(),
                on_change=self._select_day, marker='history-day',
            )
        self._snapshot = self.live(self._load, self._content.refresh)
        self._content()

    def _options(self, days: tuple[date, ...]) -> dict[str, str]:
        today = self.services.clock.today()
        return {day.isoformat(): Formatter.day_label(day, today) for day in days}

    def _load(self) -> HistorySnapshot:
        return self.services.history.snapshot(self._metric, self._day, self.user)

    def _select_metric(self, event: ValueChangeEventArguments[Any]) -> None:
        if self.actor() is not None and isinstance(event.value, str):
            self._metric = Metric(event.value)
            self._snapshot.reload()

    def _select_day(self, event: ValueChangeEventArguments[Any]) -> None:
        if self.actor() is not None and isinstance(event.value, str):
            self._day = date.fromisoformat(event.value)
            self._snapshot.reload()

    @ui.refreshable_method
    def _content(self) -> None:
        snapshot = self._snapshot.value
        if snapshot is None:
            return
        # También aparecen los días nuevos que escriba el simulador, sin cambiar la selección.
        days = tuple(sorted({*snapshot.days, self._day}, reverse=True))
        self._period.select.set_options(self._options(days))
        series = snapshot.series
        metric = series.metric
        Text(f'Periodo: {Formatter.short_date(series.day)}', tag='p', classes=Theme.READING_NOTE)
        with Panel(f'{metric.label} ({metric.unit})'):
            peak = series.peak
            if peak is None:
                Note('No hay lecturas de esta variable en el periodo seleccionado.')
            else:
                BarChart(
                    [BarDatum(Formatter.clock(item.timestamp), item.value, Formatter.number(item.value))
                     for item in series.readings],
                    scale_max=series.scale_max,
                    description=f'{metric.label}, {series.day.isoformat()}: ' + '; '.join(
                        f'{Formatter.clock(item.timestamp)} h, {Formatter.measurement(item.value, metric.unit)}'
                        for item in series.readings
                    ),
                )
                Text(
                    f'Máximo: {Formatter.measurement(peak.value, metric.unit)} a las {Formatter.clock(peak.timestamp)}',
                    tag='p', classes=Theme.NOTE,
                )
            if series.omitted:
                Note(f'Lecturas no finitas omitidas: {series.omitted}.')
        with Panel('Últimas lecturas del periodo'):
            latest = series.latest(self.LATEST_READINGS)
            if not latest:
                Note('No hay lecturas de esta variable en el periodo seleccionado.')
            else:
                table = DataTable(['Hora', metric.label, 'Estado del sensor'])
                for item in latest:
                    table.add_row(Formatter.clock(item.timestamp), Formatter.measurement(item.value, metric.unit),
                                  item.sensor_status.label)
        with Panel('Horas de mayor afluencia'):
            Note('Horas con la mayor ocupación observada en el periodo; no representan entradas por hora.')
            for crowd in snapshot.crowd:
                peak = crowd.peak
                if peak is None:
                    Text(f'{crowd.metric.label}: sin datos en este periodo.', tag='p')
                else:
                    hours = ', '.join(f'{hour}:00–{hour}:59' for hour in crowd.peak_hours)
                    Text(f'{crowd.metric.label}: {hours} · {Formatter.measurement(peak.value, crowd.metric.unit)}',
                         tag='p')
