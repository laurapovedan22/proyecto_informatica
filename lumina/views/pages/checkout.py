"""Caja: cobro de tickets con descuento de stock (ampliación del 02/12/2026)."""

from __future__ import annotations

from functools import partial

from nicegui import ui

from ...controllers import CheckoutController, SaleResult
from ...models import PaymentMethod, Permission, Product
from ..components import (
    Box,
    Button,
    ButtonVariant,
    DefinitionRow,
    NumberField,
    PageHeader,
    Panel,
    SelectField,
    StatusText,
    Text,
    TwoColumns,
)
from ..components.store import SalesTable
from ..formatting import Formatter
from ..routes import Route
from ..theme import Theme, ToneName
from .base import ProtectedPage


class CheckoutPage(ProtectedPage):
    """Terminal de caja: se arma el ticket, se cobra y el stock baja en el acto.

    Las ventas del simulador de cajas aparecen también en «Últimas ventas». Si un cobro deja un producto
    sin stock, el aviso salta en el momento a quien consulta el inventario.
    """

    route = Route.CHECKOUT
    title = 'Caja'
    permission = Permission.SELL

    def render(self) -> None:
        PageHeader(self.title, 'Cobro de tickets: cada venta descuenta el stock y desactiva las etiquetas antirrobo')
        self._ticket: dict[str, int] = {}
        self._products = self.live(self.services.inventory.products, self._products_changed)
        self._sales = self.live(lambda: self.services.checkout.recent(self.user), self._recent.refresh)
        with TwoColumns():
            with Panel('Nuevo ticket'), Box(Theme.FORM):
                self._till = SelectField(
                    'Caja', {till: till for till in CheckoutController.TILLS}, value=CheckoutController.TILLS[0],
                    marker='checkout-till',
                )
                self._product = SelectField('Producto', self._options(), marker='checkout-product')
                self._quantity = NumberField('Unidades', value=1, minimum=1, maximum=CheckoutController.MAX_UNITS,
                                             precision=0)
                self._quantity.input.mark('checkout-quantity')
                Button('Añadir al ticket', on_click=self._add).mark('checkout-add')
            with Panel('Ticket'):
                self._lines()
                with Box(Theme.FORM):
                    self._payment = SelectField(
                        'Forma de pago', {method.value: method.label for method in PaymentMethod},
                        value=PaymentMethod.CARD.value, marker='checkout-payment',
                    )
                    Button('Cobrar', variant=ButtonVariant.PRIMARY, on_click=self._charge).mark('checkout-charge')
                self._feedback = StatusText(tag='p', classes=f'{Theme.SMALL} mt-3')
                self._feedback.props['role'] = 'status'
        self._recent()

    # --- Productos y ticket --------------------------------------------------------------------

    def _catalog(self) -> dict[str, Product]:
        return {product.id: product for product in self._products.value or ()}

    def _options(self) -> dict[str, str]:
        """Solo los productos con stock: lo agotado no se puede vender."""
        return {
            product.id: f'{product.name} · {Formatter.money(product.price)} · {product.stock} en stock'
            for product in self._products.value or () if product.stock > 0
        }

    def _products_changed(self) -> None:
        options = self._options()
        selected = self._product.value
        self._product.select.set_options(options, value=selected if selected in options else None)
        self._lines.refresh()

    @ui.refreshable_method
    def _lines(self) -> None:
        catalog = self._catalog()
        if not self._ticket:
            Text('El ticket está vacío.', tag='p', classes=f'{Theme.MUTED} mb-3')
            return
        total = 0.0
        for product_id, quantity in self._ticket.items():
            product = catalog.get(product_id)
            name = product.name if product is not None else product_id
            amount = round(quantity * product.price, 2) if product is not None else 0.0
            total += amount
            row = DefinitionRow().mark(f'ticket-{product_id}')
            with row.leading:
                Text(f'{quantity} × {name}', tag='p')
                if product is not None and product.stock < quantity:
                    StatusText(f'Solo quedan {product.stock} en stock', tone=ToneName.DANGER, classes=Theme.SMALL)
            with row.trailing:
                Text(Formatter.money(amount), classes='tabular-nums')
                Button('Quitar', variant=ButtonVariant.LINK, on_click=partial(self._remove, product_id))
        DefinitionRow('Total', Formatter.money(round(total, 2)), tone=ToneName.NORMAL).mark('ticket-total')

    def _add(self) -> None:
        product = self._catalog().get(self._product.value or '')
        if product is None:
            self._feedback.show('Elige un producto con stock.', ToneName.DANGER)
            return
        quantity = round(self._quantity.value or 0)
        if not 1 <= quantity <= CheckoutController.MAX_UNITS:
            self._feedback.show(f'Indica entre 1 y {CheckoutController.MAX_UNITS} unidades.', ToneName.DANGER)
            return
        self._ticket[product.id] = min(self._ticket.get(product.id, 0) + quantity, CheckoutController.MAX_UNITS)
        self._feedback.show('')
        self._lines.refresh()

    def _remove(self, product_id: str) -> None:
        self._ticket.pop(product_id, None)
        self._lines.refresh()

    # --- Cobro ---------------------------------------------------------------------------------

    def _charge(self) -> None:
        if not self._ticket:
            self._feedback.show('Añade al menos un producto al ticket.', ToneName.DANGER)
            return
        results: list[SaleResult] = []
        till = self._till.value or ''
        payment = PaymentMethod(self._payment.value or PaymentMethod.CARD.value)
        charged = self.act(
            lambda actor: results.append(self.services.checkout.sell(actor, till, dict(self._ticket), payment)),
        )
        if not charged or not results:
            return
        sale = results[0].sale
        self._ticket.clear()
        self._feedback.show(
            f'Venta {sale.id} cobrada en {sale.till}: {Formatter.money(sale.total)}.', ToneName.POSITIVE,
        )
        ui.notify(f'Cobrado: {Formatter.money(sale.total)}', type='positive')
        self._products.reload()
        self._sales.reload()
        self.shell.refresh_stock()  # si se ha agotado algo, el aviso sale ya

    @ui.refreshable_method
    def _recent(self) -> None:
        sales = self._sales.value
        if sales is not None:
            SalesTable(sales, self.services.clock.today())
