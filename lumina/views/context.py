"""Dependencias compartidas por todas las vistas."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..controllers import Services
from ..settings import AppSettings
from .session import UserSession
from .updates import LiveUpdates


@dataclass(frozen=True, slots=True)
class ViewContext:
    """Controladores y configuración que reciben las páginas al construirse."""

    services: Services
    settings: AppSettings
    updates: LiveUpdates = field(default_factory=LiveUpdates)
    """Alertas y equipos nuevos al instante en las pantallas abiertas (revisión del 09/12/2026)."""

    def session(self) -> UserSession:
        """Sesión del navegador que está construyendo la página o atendiendo el evento."""
        return UserSession(self.services.auth)

    def follow_alerts(self, on_change: Callable[[], object]) -> None:
        """En la página que se está construyendo, ``on_change`` en cuanto cambien alertas o equipos.

        Como los demás refrescos, solo si están activados (``refresh_seconds`` mayor que cero).
        """
        if self.settings.refresh_seconds > 0:
            self.updates.follow(on_change)
