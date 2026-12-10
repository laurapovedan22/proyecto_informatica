"""Rutas de la aplicación y menú lateral según el rol."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from ..models import Permission, User


class Route(StrEnum):
    """URL de cada pantalla entregada en los Sprints 1 a 4 (y en su ampliación del 02/12/2026)."""

    ROOT = '/'
    LOGIN = '/login'
    REGISTER = '/registro'
    DASHBOARD = '/dashboard'
    SUPERVISION = '/supervision'
    USERS = '/usuarios'
    PROFILE = '/perfil'
    CONFIGURATION = '/configuracion'
    HISTORY = '/historicos'
    ACTIVITY = '/registros'
    CHECKOUT = '/caja'
    INVENTORY = '/inventario'


@dataclass(frozen=True, slots=True)
class NavItem:
    """Entrada del menú. ``permission=None`` la muestra a cualquier usuario autenticado."""

    route: Route
    label: str
    permission: Permission | None = None

    def visible_for(self, user: User) -> bool:
        return self.permission is None or user.can(self.permission)


class Navigation:
    """Menú principal: el mismo orden que el mockup, con las pantallas que ya existen."""

    ITEMS: ClassVar[tuple[NavItem, ...]] = (
        NavItem(Route.DASHBOARD, 'Dashboard'),
        NavItem(Route.SUPERVISION, 'Supervisión', Permission.SUPERVISE),
        NavItem(Route.CHECKOUT, 'Caja', Permission.SELL),
        NavItem(Route.INVENTORY, 'Inventario', Permission.VIEW_INVENTORY),
        NavItem(Route.CONFIGURATION, 'Configuración', Permission.CONFIGURE_SYSTEM),
        NavItem(Route.USERS, 'Usuarios', Permission.MANAGE_USERS),
        NavItem(Route.HISTORY, 'Históricos', Permission.VIEW_HISTORY),
        NavItem(Route.ACTIVITY, 'Registros', Permission.VIEW_ACTIVITY),
        NavItem(Route.PROFILE, 'Mi perfil'),
    )

    @classmethod
    def for_user(cls, user: User) -> list[NavItem]:
        return [item for item in cls.ITEMS if item.visible_for(user)]
