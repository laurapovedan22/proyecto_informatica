"""Inventario y cajas del supermercado (ampliación del 02/12/2026).

Cada venta descuenta su stock en una sola transacción: o se cobran todas las líneas o ninguna, y nunca
se vende más de lo que hay. Al cobrar, la etiqueta antirrobo de los productos queda desactivada (ver
:mod:`.antitheft`). Cuando un producto se queda sin stock se anota en Registros («Sin stock: …») y la
interfaz avisa a quien consulta el inventario; reponerlo lo vuelve a dejar a la venta.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import ClassVar

from ..models import (
    InventorySnapshot,
    LogCategory,
    PaymentMethod,
    Permission,
    Product,
    Sale,
    SaleLine,
    SalesSummary,
    StockLevel,
    User,
)
from ..repositories import Repositories
from .activity import ActivityLog
from .authorization import require_actor
from .clock import Clock
from .errors import NotFoundError, PermissionDeniedError, ValidationError
from .security import IdGenerator


def money(amount: float) -> str:
    """Importe en euros con coma decimal (``12,08 €``) para los registros."""
    return f'{amount:.2f}'.replace('.', ',') + ' €'


@dataclass(frozen=True, slots=True)
class SaleResult:
    """Venta guardada y productos que se han quedado sin stock con ella."""

    sale: Sale
    sold_out: tuple[Product, ...] = ()


class InventoryController:
    """Consulta del inventario y de las ventas, reposición y avisos de productos sin stock."""

    MAX_RESTOCK: ClassVar[int] = 9_999
    RECENT_SALES: ClassVar[int] = 10
    TOP_PRODUCTS: ClassVar[int] = 5

    def __init__(self, repositories: Repositories, clock: Clock, activity: ActivityLog) -> None:
        self._repositories = repositories
        self._clock = clock
        self._activity = activity

    def snapshot(self, actor: User) -> InventorySnapshot:
        """Productos, ventas de hoy y últimas ventas (permiso de consultar el inventario)."""
        require_actor(self._repositories.users, actor, Permission.VIEW_INVENTORY)
        sales = self._repositories.sales.recent()
        return InventorySnapshot(
            products=tuple(self._repositories.products.list_all()),
            today=self.summary(sales, self._clock.today()),
            recent=tuple(sales[: self.RECENT_SALES]),
        )

    def products(self) -> tuple[Product, ...]:
        """Productos en el orden del inventario (para la caja y los avisos)."""
        return tuple(self._repositories.products.list_all())

    def sold_out(self) -> tuple[Product, ...]:
        """Productos sin stock: los que se avisan en el menú y al quedarse a cero."""
        return tuple(product for product in self._repositories.products.list_all() if product.level is StockLevel.OUT)

    @classmethod
    def summary(cls, sales: Sequence[Sale], day: date) -> SalesSummary:
        """Ventas del día ``day``: tickets, unidades, importe y los productos más vendidos."""
        selected = [sale for sale in sales if sale.created_at.date() == day]
        units: Counter[str] = Counter()
        for sale in selected:
            for line in sale.lines:
                units[line.name] += line.quantity
        top = tuple(sorted(units.items(), key=lambda item: (-item[1], item[0]))[: cls.TOP_PRODUCTS])
        return SalesSummary(
            sales=len(selected),
            units=sum(sale.units for sale in selected),
            revenue=round(sum(sale.total for sale in selected), 2),
            top=top,
        )

    def restock(self, actor: User, product_id: str, quantity: int) -> Product:
        """Suma ``quantity`` unidades al stock (permiso de gestionar el inventario)."""
        PermissionDeniedError.require(actor, Permission.MANAGE_INVENTORY)
        if not 1 <= quantity <= self.MAX_RESTOCK:
            raise ValidationError(f'Indica entre 1 y {self.MAX_RESTOCK} unidades.')
        responsible = actor.name

        def change(current: Product) -> Product:
            nonlocal responsible
            responsible = require_actor(self._repositories.users, actor, Permission.MANAGE_INVENTORY).name
            return current.with_stock(current.stock + quantity, self._clock.now())

        updated = self._repositories.products.modify(product_id, change)
        if updated is None:
            raise NotFoundError('El producto ya no existe.')
        self._activity.record(
            responsible, f'Reposición de {updated.name}: +{quantity} (stock {updated.stock})', LogCategory.INVENTORY,
        )
        return updated

    def deliver(self, product_id: str, quantity: int) -> Product | None:
        """Entrega del proveedor que recibe el simulador (sin cuenta: la anota «Sistema»)."""
        updated = self._repositories.products.modify(
            product_id, lambda current: current.with_stock(current.stock + quantity, self._clock.now())
        )
        if updated is not None:
            self._activity.record(
                ActivityLog.SYSTEM_ACTOR,
                f'Reposición automática de {updated.name} (proveedor): +{quantity} (stock {updated.stock})',
                LogCategory.INVENTORY,
            )
        return updated

    def take(self, product_id: str) -> Product | None:
        """Una unidad que sale de la tienda sin cobrar (un robo): baja del stock, sin pasar de cero."""
        before: Product | None = None

        def change(current: Product) -> Product:
            nonlocal before
            before = current
            return current.with_stock(current.stock - 1, self._clock.now()) if current.stock > 0 else current

        updated = self._repositories.products.modify(product_id, change)
        if updated is not None and before is not None and before.stock > 0 and updated.stock == 0:
            self.announce_sold_out((updated,))
        return updated

    def announce_sold_out(self, products: Sequence[Product], *, where: str = '') -> None:
        """Deja en Registros cada producto que se acaba de quedar sin stock."""
        for product in products:
            self._activity.record(
                ActivityLog.SYSTEM_ACTOR, f'Sin stock: {product.name}{where}', LogCategory.INVENTORY,
            )


class CheckoutController:
    """Cobro en las cajas, por una cuenta con permiso de vender o por el simulador de cajas."""

    TILLS: ClassVar[tuple[str, ...]] = ('Caja 1', 'Caja 2', 'Caja 3')
    MAX_UNITS: ClassVar[int] = 99
    SIMULATOR: ClassVar[str] = 'Simulador de cajas'

    def __init__(
        self, repositories: Repositories, clock: Clock, activity: ActivityLog, inventory: InventoryController,
    ) -> None:
        self._repositories = repositories
        self._clock = clock
        self._activity = activity
        self._inventory = inventory

    def sell(
        self, actor: User, till: str, items: Mapping[str, int], payment: PaymentMethod = PaymentMethod.CARD,
    ) -> SaleResult:
        """Cobra el ticket ``items`` (producto → unidades) en ``till`` con la cuenta ``actor``."""
        PermissionDeniedError.require(actor, Permission.SELL)
        return self._register(till, items, payment, lambda: self._cashier(actor))

    def simulate(self, till: str, items: Mapping[str, int], payment: PaymentMethod) -> SaleResult:
        """Venta del simulador de cajas: las mismas comprobaciones, sin cuenta de usuario."""
        return self._register(till, items, payment, lambda: self.SIMULATOR)

    def recent(self, actor: User, limit: int = 8) -> tuple[Sale, ...]:
        """Últimas ventas de todas las cajas (permiso de vender)."""
        require_actor(self._repositories.users, actor, Permission.SELL)
        return tuple(self._repositories.sales.recent(limit))

    def _cashier(self, actor: User) -> str:
        return require_actor(self._repositories.users, actor, Permission.SELL).name

    def _register(
        self, till: str, items: Mapping[str, int], payment: PaymentMethod, cashier: Callable[[], str],
    ) -> SaleResult:
        if till not in self.TILLS:
            raise ValidationError('Elige una de las cajas.')
        wanted = {product_id: quantity for product_id, quantity in items.items() if quantity}
        if not wanted:
            raise ValidationError('Añade al menos un producto al ticket.')
        if any(not 1 <= quantity <= self.MAX_UNITS for quantity in wanted.values()):
            raise ValidationError(f'Cada línea admite entre 1 y {self.MAX_UNITS} unidades.')
        now = self._clock.now()
        lines: list[SaleLine] = []
        sold_out: list[Product] = []
        seller = ''

        def change(products: list[Product]) -> list[Product]:
            nonlocal seller
            lines.clear()
            sold_out.clear()
            seller = cashier()  # la cuenta vigente, dentro de la transacción del stock
            by_id = {product.id: product for product in products}
            for product_id, quantity in wanted.items():
                product = by_id.get(product_id)
                if product is None:
                    raise NotFoundError('Uno de los productos del ticket ya no existe.')
                if product.stock < quantity:
                    left = 'no queda ninguna unidad' if product.stock == 0 else (
                        f'solo queda {product.stock} unidad' if product.stock == 1
                        else f'solo quedan {product.stock} unidades'
                    )
                    raise ValidationError(f'{product.name}: {left}.')
                by_id[product_id] = product.with_stock(product.stock - quantity, now)
                lines.append(SaleLine(product.id, product.name, quantity, product.price))
                if by_id[product_id].stock == 0:
                    sold_out.append(by_id[product_id])
            return [by_id[product.id] for product in products]

        self._repositories.products.modify_all(change)
        sale = Sale(IdGenerator.new('vta'), now, till, seller, tuple(lines), payment)
        try:
            self._repositories.sales.append(sale)
        except Exception:
            self._restore(lines)  # sin ticket guardado no hay venta: el stock vuelve a su sitio
            raise
        units = 'artículo' if sale.units == 1 else 'artículos'
        self._activity.record(
            seller if seller != self.SIMULATOR else ActivityLog.SYSTEM_ACTOR,
            f'Venta {sale.id} en {till}: {sale.units} {units}, {money(sale.total)} ({payment.label.lower()})'
            + (' · simulador de cajas' if seller == self.SIMULATOR else ''),
            LogCategory.SALES,
        )
        self._inventory.announce_sold_out(sold_out, where=f' (última venta en {till})')
        return SaleResult(sale, tuple(sold_out))

    def _restore(self, lines: Sequence[SaleLine]) -> None:
        returned = {line.product_id: line.quantity for line in lines}

        def change(products: list[Product]) -> list[Product]:
            return [
                replace(product, stock=product.stock + returned[product.id]) if product.id in returned else product
                for product in products
            ]

        self._repositories.products.modify_all(change)
