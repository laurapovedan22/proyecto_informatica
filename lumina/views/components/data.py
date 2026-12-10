"""Tablas de datos.

Se construyen con elementos HTML simples (``table``) desde Python, igual que en el mockup.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..formatting import Formatter
from ..theme import Theme
from .base import Box, Text


class ProgressMeter(Box):
    """Barra accesible de ocupación, limitada entre cero y el máximo."""

    def __init__(self, value: float, maximum: float, *, label: str) -> None:
        super().__init__(Theme.PROGRESS_TRACK)
        bounded = min(max(value, 0), max(maximum, 0))
        self.props['role'] = 'meter'
        self.props['aria-label'] = label
        self.props['aria-valuemin'] = '0'
        self.props['aria-valuemax'] = Formatter.number(max(maximum, 0))
        self.props['aria-valuenow'] = Formatter.number(bounded)
        with self:
            Box(Theme.PROGRESS_FILL).style(Theme.progress_width(bounded / maximum if maximum > 0 else 0))


class TableRow(Box):
    """Fila de :class:`DataTable`."""

    def __init__(self) -> None:
        super().__init__(tag='tr')

    def text(self, value: str, *, classes: str = '') -> Text:
        """Añade una celda de texto."""
        with self:
            return Text(value, tag='td', classes=f'{Theme.TD} {classes}'.strip())

    def cell(self, *, classes: str = '') -> Box:
        """Añade una celda vacía para meter dentro cualquier elemento (``with row.cell(): …``)."""
        with self:
            return Box(f'{Theme.TD} {classes}'.strip(), tag='td')


class DataTable(Box):
    """Tabla HTML con cabecera y filas añadidas desde Python."""

    def __init__(self, headers: Sequence[str], *, first_column_nowrap: bool = True) -> None:
        super().__init__(Theme.TABLE_WRAPPER)
        self._first_column_nowrap = first_column_nowrap
        with self, Box(Theme.TABLE, tag='table'):
            with Box(tag='thead'), Box(tag='tr'):
                for header in headers:
                    Text(header, tag='th', classes=Theme.TH).props['scope'] = 'col'
            self._body = Box(tag='tbody')

    def row(self) -> TableRow:
        with self._body:
            return TableRow()

    def add_row(self, *values: str) -> TableRow:
        row = self.row()
        for index, value in enumerate(values):
            row.text(value, classes='whitespace-nowrap' if index == 0 and self._first_column_nowrap else '')
        return row


@dataclass(frozen=True, slots=True)
class BarDatum:
    """Una barra del gráfico: etiqueta (hora), valor y texto a mostrar."""

    label: str
    value: float
    display: str


class BarChart(Box):
    """Gráfico de barras horizontales (``lm-chart``) con descripción accesible."""

    def __init__(self, data: Sequence[BarDatum], *, scale_max: float, description: str) -> None:
        super().__init__(Theme.CHART)
        self.props['role'] = 'img'
        self.props['aria-label'] = description
        scale = scale_max if scale_max > 0 else 1.0
        signed = any(datum.value < 0 for datum in data)
        with self:
            for datum in data:
                with Box(Theme.BAR_ROW):
                    Text(datum.label)
                    with Box(Theme.SIGNED_TRACK if signed else Theme.BAR_TRACK):
                        if signed:
                            with Box(Theme.NEGATIVE_TRACK):
                                if datum.value < 0:
                                    Box(Theme.BAR).style(Theme.progress_width(abs(datum.value) / scale))
                            with Box(Theme.BAR_TRACK):
                                if datum.value >= 0:
                                    Box(Theme.BAR).style(Theme.progress_width(datum.value / scale))
                        else:
                            Box(Theme.BAR).style(Theme.progress_width(datum.value / scale))
                    Text(datum.display, classes=Theme.CHART_NUMBER)
