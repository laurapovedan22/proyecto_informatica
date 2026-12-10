"""Inventario: stock, ventas y avisos de productos sin stock (ampliación del 02/12/2026)."""

from __future__ import annotations

from nicegui import ui

from ...models import InventorySnapshot, Permission, Product, StockLevel
from ..components import AlertBanner, Box, Button, ButtonVariant, Heading, NumberField, PageHeader, Text
from ..components.store import ProductTable, SalesMetrics, SalesTable, TopProducts
from ..formatting import Formatter
from ..routes import Route
from ..theme import Theme
from .base import ProtectedPage


class InventoryPage(ProtectedPage):
    """Consulta para cajeros, gerencia y administración; solo administración repone productos."""

    route = Route.INVENTORY
    title = 'Inventario'
    permission = Permission.VIEW_INVENTORY

    def render(self) -> None:
        PageHeader(self.title, 'Stock de los productos, ventas de las cajas y avisos de productos sin stock')
        self._dialogs = Box()
        self._snapshot = self.live(lambda: self.services.inventory.snapshot(self.user), self._content.refresh)
        self._content()

    @ui.refreshable_method
    def _content(self) -> None:
        snapshot = self._snapshot.value
        if snapshot is None:
            return
        today = self.services.clock.today()
        manages = self.user.can(Permission.MANAGE_INVENTORY)
        sold_out = snapshot.with_level(StockLevel.OUT)
        if sold_out:
            AlertBanner(
                ', '.join(product.name for product in sold_out),
                emphasis=Formatter.plural(len(sold_out), 'producto sin stock', 'productos sin stock'),
            ).mark('sold-out-banner')
        SalesMetrics(snapshot.today, snapshot.products)
        ProductTable(snapshot.products, self._restock if manages else None)
        TopProducts(snapshot.today)
        SalesTable(snapshot.recent, today)

    def _product(self, snapshot: InventorySnapshot | None, product_id: str) -> Product | None:
        return next((item for item in snapshot.products if item.id == product_id), None) if snapshot else None

    async def _restock(self, product_id: str) -> None:
        product = self._product(self._snapshot.value, product_id)
        if product is None:
            return
        suggested = max(product.min_stock * 3 - product.stock, product.min_stock, 1)
        with self._dialogs, ui.dialog() as dialog, Box(Theme.DIALOG):
            Heading(f'Reponer {product.name}', level=2)
            Text(f'Stock actual: {Formatter.units(product.stock)} · mínimo {product.min_stock}', tag='p',
                 classes=f'{Theme.MUTED} mb-3')
            quantity = NumberField('Unidades que llegan', value=suggested, minimum=1, maximum=9_999, precision=0)
            quantity.input.mark('restock-quantity')
            with Box(f'{Theme.BUTTON_ROW} justify-end mt-5'):
                Button('Cancelar', on_click=lambda: dialog.submit(None))
                Button('Reponer', variant=ButtonVariant.PRIMARY,
                       on_click=lambda: self._save(dialog, product, quantity)).mark('restock-confirm')
        await dialog
        if not dialog.is_deleted:  # si se cierra la pestaña con el diálogo abierto, NiceGUI ya lo ha borrado
            dialog.delete()

    def _save(self, dialog: ui.dialog, product: Product, quantity: NumberField) -> None:
        units = round(quantity.value) if quantity.value is not None else 0
        saved = self.act(
            lambda actor: self.services.inventory.restock(actor, product.id, units),
            success=f'{product.name}: +{Formatter.units(units)}.',
        )
        if saved:
            dialog.submit(units)
            self._snapshot.reload()
            self.shell.refresh_stock()
