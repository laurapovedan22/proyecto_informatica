"""Simulación de las cajas del supermercado (ampliación del 02/12/2026).

En cada refresco de los datos en vivo, unos cuantos clientes pagan en una de las tres cajas: más cuanta
más gente hay en la tienda según el contador de personas. Cada ticket lleva de uno a cuatro productos con
stock y pasa por :class:`~.inventory.CheckoutController`, igual que una venta de la pantalla «Caja», así
que descuenta el stock y avisa cuando un producto se agota. De vez en cuando salta el arco de la salida: o
un cliente se lleva sin pagar un producto con etiqueta antirrobo o (revisión del 09/12/2026) sale con uno
que acaba de pagar y cuya etiqueta no se desactivó, y la alerta lo marca como probable falsa alarma. Para
que una demostración larga no se quede sin nada que vender, el proveedor repone lo que lleva un rato sin
stock.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from datetime import timedelta
from typing import ClassVar

from ..models import PaymentMethod, Product, Sale, SensorType, StockLevel
from ..repositories import Repositories
from .antitheft import AntiTheftController, TheftEvent
from .clock import Clock
from .errors import LuminaError
from .inventory import CheckoutController, InventoryController
from .readings import ReadingFilter

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class StoreStep:
    """Lo que ha pasado en un ciclo: ventas, robo detectado y entregas del proveedor."""

    sales: tuple[Sale, ...] = ()
    theft: TheftEvent | None = None
    deliveries: tuple[Product, ...] = ()


class StoreSimulator:
    """Clientes que pagan en caja, algún robo y las entregas del proveedor."""

    PEOPLE_PER_SALE_MINUTE: ClassVar[float] = 40.0
    """Cada 40 personas en la tienda, una venta por minuto (86 personas: unas dos ventas por minuto)."""
    ITEMS_PER_SALE: ClassVar[tuple[int, ...]] = (1, 1, 2, 2, 3, 4)
    CARD_SHARE: ClassVar[float] = 0.7
    THEFT_EVERY: ClassVar[timedelta] = timedelta(minutes=15)
    """Frecuencia media de un aviso del arco; no se simula otro mientras el anterior siga sin atender."""
    FORGOTTEN_TAG_SHARE: ClassVar[float] = 0.4
    """Parte de esos avisos que son etiquetas sin desactivar de algo cobrado hace poco (si lo hay)."""
    RESTOCK_AFTER: ClassVar[timedelta] = timedelta(minutes=15)
    """Tiempo sin stock hasta que llega la entrega del proveedor."""

    def __init__(
        self,
        repositories: Repositories,
        clock: Clock,
        inventory: InventoryController,
        checkout: CheckoutController,
        antitheft: AntiTheftController,
        rng: random.Random | None = None,
        *,
        readings: ReadingFilter | None = None,
    ) -> None:
        self._readings = readings or ReadingFilter()
        self._repositories = repositories
        self._clock = clock
        self._inventory = inventory
        self._checkout = checkout
        self._antitheft = antitheft
        self._rng = rng or random.Random()

    def step(self, seconds: float) -> StoreStep:
        """Simula ``seconds`` segundos de actividad en las cajas y en la salida."""
        sales: list[Sale] = []
        for _ in range(self._poisson(self._occupancy() * max(seconds, 0) / 60 / self.PEOPLE_PER_SALE_MINUTE)):
            sale = self._customer()
            if sale is not None:
                sales.append(sale)
        theft = self._theft(seconds)
        return StoreStep(tuple(sales), theft, self._deliveries())

    def _occupancy(self) -> int:
        config = self._repositories.config.load()
        now = self._clock.now()
        health = self._readings.health(config, self._repositories.sensors.list_all(), now)
        return self._readings.capacity(health, SensorType.PEOPLE_COUNTER, config.max_occupancy, now).occupied

    def _poisson(self, expected: float) -> int:
        """Número de llegadas en un intervalo con media ``expected`` (algoritmo de Knuth)."""
        if expected <= 0:
            return 0
        limit, count, product = math.exp(-expected), 0, self._rng.random()
        while product > limit:
            count += 1
            product *= self._rng.random()
        return count

    def _customer(self) -> Sale | None:
        available = [product for product in self._repositories.products.list_all() if product.stock > 0]
        if not available:
            return None
        chosen = self._rng.sample(available, min(self._rng.choice(self.ITEMS_PER_SALE), len(available)))
        items = {product.id: min(2 if self._rng.random() < 0.25 else 1, product.stock) for product in chosen}
        payment = PaymentMethod.CARD if self._rng.random() < self.CARD_SHARE else PaymentMethod.CASH
        try:
            return self._checkout.simulate(self._rng.choice(CheckoutController.TILLS), items, payment).sale
        except LuminaError as error:  # otra caja se ha llevado las últimas unidades: el cliente se va
            log.debug('Venta simulada descartada: %s', error)
            return None

    def _theft(self, seconds: float) -> TheftEvent | None:
        if self._rng.random() >= max(seconds, 0) / self.THEFT_EVERY.total_seconds():
            return None
        gate = next(iter(self._repositories.gates.list_all()), None)
        if gate is None or self._antitheft.pending(gate.id):
            return None
        forgotten = self._antitheft.forgotten_tags()
        if forgotten and self._rng.random() < self.FORGOTTEN_TAG_SHARE:
            return self._antitheft.detect(gate.id, self._rng.choice(forgotten).id)
        tagged = [product for product in self._repositories.products.list_all() if product.tagged and product.stock]
        if not tagged:
            return None
        return self._antitheft.detect(gate.id, self._rng.choice(tagged).id)

    def _deliveries(self) -> tuple[Product, ...]:
        limit = self._clock.now() - self.RESTOCK_AFTER
        delivered: list[Product] = []
        for product in self._repositories.products.list_all():
            if product.level is StockLevel.OUT and (product.updated_at is None or product.updated_at <= limit):
                updated = self._inventory.deliver(product.id, max(product.min_stock * 3, 12))
                if updated is not None:
                    delivered.append(updated)
        return tuple(delivered)
