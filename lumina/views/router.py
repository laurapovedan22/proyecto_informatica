"""Registro de las páginas en NiceGUI con control de acceso por sesión y por rol."""

from __future__ import annotations

from fastapi.responses import RedirectResponse
from nicegui import ui

from ..models import User
from ..repositories import DataFormatError
from .context import ViewContext
from .pages import Page, ProtectedPage, PublicPage
from .routes import Route


class Router:
    """Asocia cada clase de página a su ruta.

    NiceGUI solo admite funciones libres como constructores de página, así que el router
    crea una pequeña función por ruta que instancia la página en cada visita. Si el
    usuario no puede verla, la función devuelve una redirección HTTP y la página no llega
    a construirse.
    """

    def __init__(self, context: ViewContext) -> None:
        self._context = context

    def _current_user(self) -> User | None:
        """Falla sin autorizar si las cuentas están dañadas; permite mostrar el acceso y reintentar."""
        try:
            return self._context.session().current_user()
        except (DataFormatError, OSError) as error:
            Page.report_data_error(error, 'No se ha podido comprobar tu sesión')
            return None

    def add_root(self) -> None:
        @ui.page(Route.ROOT)
        def root() -> RedirectResponse:
            user = self._current_user()
            return RedirectResponse(Route.DASHBOARD if user is not None else Route.LOGIN)

    def add_public(self, page_type: type[PublicPage]) -> None:
        context = self._context

        @ui.page(page_type.route, title=self._title(page_type.title))
        def build_public() -> RedirectResponse | None:
            if self._current_user() is not None:
                return RedirectResponse(Route.DASHBOARD)
            page_type(context).build()
            return None

    def add_protected(self, page_type: type[ProtectedPage]) -> None:
        context = self._context

        @ui.page(page_type.route, title=self._title(page_type.title))
        def build_protected() -> RedirectResponse | None:
            user = self._current_user()
            if user is None:
                return RedirectResponse(Route.LOGIN)
            if not page_type.allows(user):
                return RedirectResponse(Route.DASHBOARD)
            page_type(context, user).build()
            return None

    @staticmethod
    def _title(title: str) -> str:
        return f'{title} · Lumina'
