"""Registro de actividad: accesos y acciones de los usuarios (trazabilidad)."""

from __future__ import annotations

import logging

from ..models import LogCategory, LogEntry, Permission, User
from ..repositories import LogRepository, UserRepository
from .authorization import require_actor
from .clock import Clock

log = logging.getLogger(__name__)


class ActivityLog:
    """Añade y consulta entradas del registro (``registros.json``)."""

    SYSTEM_ACTOR = 'Sistema'

    def __init__(self, logs: LogRepository, clock: Clock, users: UserRepository) -> None:
        self._users = users
        self._logs = logs
        self._clock = clock

    def record(self, actor: str, action: str, category: LogCategory = LogCategory.SYSTEM) -> LogEntry:
        """Anota una acción que ya se ha hecho.

        Si ``registros.json`` no se puede escribir, la acción no se deshace ni se da por fallida:
        se deja constancia en el registro de diagnóstico.
        """
        entry = LogEntry(timestamp=self._clock.now(), actor=actor, action=action, category=category)
        try:
            self._logs.append(entry)
        except Exception as error:  # el registro nunca invalida una operación ya confirmada
            log.error('No se pudo anotar «%s» de %s en el registro de actividad: %s', action, actor, error)
        return entry

    def recent(self, actor: User, limit: int | None = None) -> list[LogEntry]:
        require_actor(self._users, actor, Permission.VIEW_ACTIVITY)
        return self._logs.recent(limit)
