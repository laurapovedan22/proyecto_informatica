"""Bloques de la tienda (ampliación del 02/12/2026): inventario, ventas, recuento de personas y antirrobo."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from functools import partial

from ...models import GateStatus, Headcount, Product, Sale, SalesSummary
from ..formatting import Formatter
from ..theme import Theme, ToneName
from .base import Box, StatusText, Text
from .buttons import Button, ButtonVariant
from .data import DataTable
from .layout import DefinitionRow, MetricCard, MetricGrid, Note, Panel


class SalesMetrics(MetricGrid):
    """Ventas de hoy y estado del stock en cuatro tarjetas."""

    def __init__(self, today: SalesSummary, products: Sequence[Product]) -> None:
        super().__init__(columns=4)
        sold_out = sum(product.stock <= 0 for product in products)
        low = sum(0 < product.stock <= product.min_stock for product in products)
        with self:
            MetricCard('Ventas de hoy', str(today.sales), Formatter.plural(today.units, 'artículo', 'artículos'))
            MetricCard('Importe de hoy', Formatter.money(today.revenue), 'Total cobrado en las cajas')
            MetricCard(
                'Sin stock', str(sold_out), Formatter.plural(len(products), 'producto', 'productos') + ' en total',
                caption_tone=ToneName.DANGER if sold_out else ToneName.MUTED,
            )
            MetricCard(
                'Stock bajo', str(low), 'En el mínimo o por debajo',
                caption_tone=ToneName.WARNING if low else ToneName.MUTED,
            )


class ProductTable(Panel):
    """Productos con su stock y su estado; ``on_restock`` añade el botón «Reponer» de cada fila."""

    def __init__(self, products: Sequence[Product], on_restock: Callable[[str], object] | None = None) -> None:
        super().__init__('Productos')
        with self:
            if not products:
                Note('No hay productos en el inventario.')
                return
            headers = ['Producto', 'Categoría', 'Precio', 'Stock', 'Mínimo', 'Estado', 'Antirrobo']
            table = DataTable([*headers, 'Acción'] if on_restock is not None else headers)
            for product in products:
                row = table.row().mark(f'product-{product.id}')
                row.text(product.name, classes='whitespace-nowrap')
                row.text(product.category)
                row.text(Formatter.money(product.price), classes='tabular-nums')
                row.text(str(product.stock), classes='tabular-nums')
                row.text(str(product.min_stock), classes='tabular-nums')
                with row.cell():
                    StatusText(product.level.label, tone=Formatter.stock_tone(product.level))
                row.text('Etiqueta' if product.tagged else '—')
                if on_restock is not None:
                    with row.cell():
                        Button('Reponer', on_click=partial(on_restock, product.id)).mark(f'restock-{product.id}')


class SalesTable(Panel):
    """Últimas ventas, de las cajas y del simulador."""

    def __init__(self, sales: Sequence[Sale], today: date, *, title: str = 'Últimas ventas') -> None:
        super().__init__(title)
        with self:
            if not sales:
                Note('Todavía no hay ventas.')
                return
            table = DataTable(['Hora', 'Caja', 'Cajero', 'Artículos', 'Total', 'Pago'])
            for sale in sales:
                table.add_row(
                    Formatter.moment(sale.created_at, today), sale.till, sale.cashier,
                    ', '.join(f'{line.quantity} × {line.name}' for line in sale.lines),
                    Formatter.money(sale.total), sale.payment.label,
                ).mark(f'sale-{sale.id}')


class TopProducts(Panel):
    """Productos más vendidos hoy (unidades)."""

    def __init__(self, today: SalesSummary) -> None:
        super().__init__('Más vendidos hoy')
        with self:
            if not today.top:
                Note('Hoy todavía no se ha vendido nada.')
            for name, units in today.top:
                DefinitionRow(name, Formatter.units(units), tone=ToneName.NORMAL)


class HeadcountPanel(Panel):
    """Personas distintas dentro de la tienda según YOLO, sin contar dos veces a quien ven dos cámaras."""

    def __init__(self, headcount: Headcount, today: date) -> None:
        super().__init__('Personas en la tienda (YOLO)')
        self.mark('headcount')
        with self:
            if not headcount.cameras:
                Text('Sin análisis de las cámaras interiores', tag='strong', classes=Theme.OCCUPANCY_VALUE)
                Note('El recuento aparece cuando YOLO analiza las cámaras de la zona.')
                return
            Text(Formatter.plural(headcount.people, 'persona distinta', 'personas distintas'), tag='strong',
                 classes=Theme.OCCUPANCY_VALUE).mark('headcount-people')
            Text(f'a la vista en {headcount.zone.name.lower()}', classes=Theme.MUTED)
            seen = Formatter.plural(headcount.detections, 'detección', 'detecciones')
            cameras = Formatter.plural(len(headcount.cameras), 'cámara', 'cámaras')
            duplicates = Formatter.plural(
                headcount.duplicates,
                'persona vista por dos cámaras a la vez',
                'personas vistas por dos cámaras a la vez',
            )
            Text(
                f'{seen} en {cameras} · {duplicates}, contadas una sola vez · '
                f'{Formatter.moment(headcount.analyzed_at, today)}',
                tag='p', classes=f'{Theme.SMALL} {Theme.MUTED} mt-2',
            ).mark('headcount-detail')
            if headcount.missing:
                Note(f'Sin imagen analizada: {", ".join(headcount.missing)}.')


class GatePanel(Panel):
    """Arcos antirrobo: alarma, último aviso y las pruebas «Simular robo» y «Simular falsa alarma».

    ``on_simulate(gate_id, paid)``: ``paid`` es la falsa alarma (producto cobrado con la etiqueta activa).
    """

    def __init__(
        self, gates: Sequence[GateStatus], today: date, on_simulate: Callable[[str, bool], object] | None = None,
    ) -> None:
        super().__init__('Antirrobo')
        with self:
            if not gates:
                Note('No hay arcos antirrobo configurados.')
            for item in gates:
                row = DefinitionRow().mark(f'gate-{item.gate.id}')
                with row.leading:
                    Text(item.gate.name, tag='strong', classes=Theme.STRONG)
                    alarm = item.alarm
                    state = 'sin alarma' if alarm is None else (
                        f'{alarm.name}: {"encendida" if alarm.is_on else "apagada"}'
                    )
                    StatusText(
                        f'{item.zone.name} · {state}', tag='p', classes=Theme.SMALL,
                        tone=ToneName.DANGER if alarm is not None and alarm.is_on else ToneName.NORMAL,
                    )
                    last = item.last_alert
                    state = '' if last is None else (
                        last.verdict.label if last.verdict is not None else last.status.label
                    )
                    Text(
                        'Sin avisos de posible robo.' if last is None else
                        f'Último aviso: {Formatter.moment(last.created_at, today)} · {state} · {last.description}',
                        tag='p', classes=Theme.MUTED,
                    )
                if on_simulate is not None:
                    with row.trailing, Box(Theme.BUTTON_ROW):
                        Button('Simular robo', variant=ButtonVariant.DANGER,
                               on_click=partial(on_simulate, item.gate.id, False)).mark(
                            f'simulate-theft-{item.gate.id}')
                        Button('Simular falsa alarma',
                               on_click=partial(on_simulate, item.gate.id, True)).mark(
                            f'simulate-false-alarm-{item.gate.id}')
            Note('Los productos caros llevan etiqueta antirrobo: se desactiva al cobrarlos en caja. Si una etiqueta '
                 'activa cruza el arco de la salida, suena su alarma y se abre una alerta «Posible robo». Si ese '
                 'producto se acaba de cobrar, la alerta avisa de una probable falsa alarma (etiqueta sin '
                 'desactivar). Seguridad confirma el robo o lo descarta: el producto solo sale del stock al '
                 'confirmarlo.')
