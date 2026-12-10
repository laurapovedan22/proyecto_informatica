"""Tabla del registro de actividad."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from ...models import LogEntry
from ..formatting import Formatter
from ..theme import Theme
from .base import Text
from .data import DataTable


class ActivityTable(DataTable):
    """Hora, usuario y acción de cada entrada del registro."""

    def __init__(self, entries: Sequence[LogEntry], *, today: date) -> None:
        super().__init__(['Fecha', 'Usuario', 'Acción', 'Categoría'])
        for entry in entries:
            self.add_row(
                f'{Formatter.short_date(entry.timestamp.date())} {Formatter.clock(entry.timestamp)}',
                entry.actor, entry.action, entry.category.label,
            )
        if not entries:
            with self:
                Text('Todavía no hay actividad registrada.', tag='p', classes=Theme.NOTE)
