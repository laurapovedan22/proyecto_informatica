"""Registro de actividad con filtro de categoría exclusivo de administración (H4.2)."""

from __future__ import annotations

from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ...models import LogCategory, LogEntry, Permission
from ..components import ActivityTable, Box, Note, PageHeader, SelectField
from ..routes import Route
from ..theme import Theme
from .base import ProtectedPage


class ActivityLogPage(ProtectedPage):
    """Muestra las entradas conservadas, de la más reciente a la más antigua."""

    route = Route.ACTIVITY
    title = 'Registros'
    permission = Permission.VIEW_ACTIVITY

    def render(self) -> None:
        PageHeader('Registros', 'Accesos, cambios y acciones del sistema')
        self._category = ''
        with Box(Theme.HISTORY_CONTROLS):
            SelectField(
                'Categoría', {'': 'Todas las categorías', **{item.value: item.label for item in LogCategory}},
                value='', on_change=self._filter, marker='activity-category',
            )
        self._entries = self.live(self._load, self._table.refresh)
        self._table()
        Note('Se conservan como máximo las 1000 entradas más recientes.')

    def _load(self) -> tuple[LogEntry, ...]:
        return tuple(self.services.activity.recent(self.user))

    def _filter(self, event: ValueChangeEventArguments[Any]) -> None:
        if self.actor() is not None and isinstance(event.value, str):
            self._category = event.value
            self._entries.reload()

    @ui.refreshable_method
    def _table(self) -> None:
        entries = self._entries.value
        if entries is not None:
            ActivityTable([item for item in entries if not self._category or item.category.value == self._category],
                          today=self.services.clock.today())
