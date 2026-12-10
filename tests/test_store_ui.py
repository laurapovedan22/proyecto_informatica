"""Caja, inventario, avisos de stock, antirrobo y recuento en la interfaz (ampliación del 02/12/2026)."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import cast

import pytest
from nicegui import ui
from nicegui.testing import User, user_simulation
from test_supervision_ui import LOGIN_RETRIES, MAIN_FILE, enter

from lumina.controllers import FixedClock
from lumina.models import ActuatorMode, AlertType, Area, Camera, PaymentMethod
from lumina.repositories import Repositories


def choose(user: User, marker: str, value: str) -> None:
    select = cast(ui.select, next(iter(user.find(marker=marker).elements)))
    select.set_value(value)


def set_number(user: User, marker: str, value: float) -> None:
    number = cast(ui.number, next(iter(user.find(marker=marker).elements)))
    number.set_value(value)


async def row_shows(user: User, marker: str, text: str) -> None:
    """Comprueba ``text`` dentro de la fila ``marker`` aunque la tabla se reconstruya entre medias."""
    for _ in range(10):
        try:
            with user.scope(marker=marker):
                await user.should_see(text, retries=1)
            return
        except AssertionError:
            await asyncio.sleep(0.05)
    raise AssertionError(f'{marker} no muestra {text!r}')


def analyzed(camera: Camera, *, boxes: tuple[Area, ...], at: datetime) -> Camera:
    return camera.with_analysis(len(boxes), at, None, boxes)


def stock(repositories: Repositories, product_id: str) -> int:
    product = repositories.products.get(product_id)
    assert product is not None
    return product.stock


async def test_the_cashier_charges_a_ticket_and_the_stock_goes_down(user: User, repositories: Repositories) -> None:
    await enter(user, 'cajero')
    await user.open('/caja')
    await user.should_see('El ticket está vacío.')
    choose(user, 'checkout-product', 'prd-pan')
    set_number(user, 'checkout-quantity', 3)
    user.find(marker='checkout-add').click()
    await user.should_see('3 × Barra de pan')
    with user.scope(marker='ticket-total'):
        await user.should_see('1,80 €')
    choose(user, 'checkout-payment', PaymentMethod.CASH.value)
    user.find(marker='checkout-charge').click()
    await user.should_see('Cobrado: 1,80 €')
    assert stock(repositories, 'prd-pan') == 32
    [sale] = repositories.sales.recent(1)
    assert (sale.cashier, sale.till, sale.payment, sale.total) == ('Lucía Pérez', 'Caja 1', PaymentMethod.CASH, 1.8)
    await user.should_see('El ticket está vacío.')
    await user.should_see(marker=f'sale-{sale.id}')  # en «Últimas ventas», con las del simulador


async def test_the_till_refuses_to_sell_more_than_the_stock(user: User, repositories: Repositories) -> None:
    await enter(user, 'cajero')
    await user.open('/caja')
    choose(user, 'checkout-product', 'prd-aceite')
    set_number(user, 'checkout-quantity', 6)
    user.find(marker='checkout-add').click()
    await user.should_see('Solo quedan 4 en stock')
    user.find(marker='checkout-charge').click()
    await user.should_see('Aceite de oliva virgen extra 1 L: solo quedan 4 unidades.')
    assert stock(repositories, 'prd-aceite') == 4
    assert len(repositories.sales.list_all()) == 4


async def test_selling_the_last_units_notifies_at_once_and_hides_the_product(
    user: User, repositories: Repositories,
) -> None:
    await enter(user, 'cajero')
    await user.open('/caja')
    choose(user, 'checkout-product', 'prd-aceite')
    set_number(user, 'checkout-quantity', 4)
    user.find(marker='checkout-add').click()
    user.find(marker='checkout-charge').click()
    await user.should_see('Sin stock: Aceite de oliva virgen extra 1 L')
    select = cast(ui.select, next(iter(user.find(marker='checkout-product').elements)))
    assert isinstance(select.options, dict) and 'prd-aceite' not in select.options  # lo agotado no se vende
    badge = next(iter(user.find(marker='stock-badge').elements))
    assert badge.visible and getattr(badge, 'text', '') == '1'


async def test_out_of_stock_is_announced_on_any_open_page(monkeypatch: pytest.MonkeyPatch, data_dir: Path) -> None:
    """Otra caja (o el simulador) deja un producto a cero: la gerente lo ve en su dashboard sin recargar."""
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '0.1')
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'gerente')
        await user.open('/dashboard')
        await user.should_see('Ventas de hoy')
        Repositories.from_json_dir(data_dir).products.modify('prd-leche', lambda item: replace(item, stock=0))
        await user.should_see('Sin stock: Leche entera 1 L', retries=LOGIN_RETRIES)
        await user.should_see('1 producto sin stock', retries=LOGIN_RETRIES)
        await user.should_see('Revisar inventario')


async def test_admin_restocks_from_the_inventory(user: User, repositories: Repositories) -> None:
    await enter(user, 'admin')
    await user.open('/inventario')
    await row_shows(user, 'product-prd-aceite', 'Stock bajo')
    user.find(marker='restock-prd-aceite').click()
    await user.should_see('Reponer Aceite de oliva virgen extra 1 L')
    set_number(user, 'restock-quantity', 20)
    user.find(marker='restock-confirm').click()
    await user.should_see('Aceite de oliva virgen extra 1 L: +20 unidades.')
    assert stock(repositories, 'prd-aceite') == 24
    await row_shows(user, 'product-prd-aceite', 'Disponible')


async def test_the_manager_consults_the_inventory_without_controls(user: User) -> None:
    await enter(user, 'gerente')
    await user.open('/inventario')
    for text in ('Productos', 'Ventas de hoy', '35,48 €', 'Más vendidos hoy', 'Agua mineral 1,5 L',
                 'Últimas ventas', 'Simulador de cajas', 'Etiqueta'):
        await user.should_see(text)
    await user.should_not_see('Reponer')


async def test_security_tests_the_gate_and_gets_the_theft_alert(user: User, repositories: Repositories) -> None:
    await enter(user, 'seguridad')
    await user.open('/supervision')
    with user.scope(marker='gate-arco-salida'):
        await user.should_see('Alarma del arco antirrobo: apagada')
        await user.should_see('Sin avisos de posible robo.')
    user.find(marker='simulate-theft-arco-salida').click()
    await user.should_see('Robo simulado: el arco ha detectado una etiqueta activa.')
    [theft] = [alert for alert in repositories.alerts.list_all() if alert.type is AlertType.THEFT]
    await user.should_see(marker=f'alert-{theft.id}')
    with user.scope(marker='gate-arco-salida'):
        await user.should_see('Alarma del arco antirrobo: encendida')
    alarm = repositories.actuators.get('alarma-arco')
    assert alarm is not None and (alarm.is_on, alarm.mode) == (True, ActuatorMode.AUTOMATIC)
    user.find(marker='actuator-alarma-arco').click()  # seguridad la apaga desde «Control de equipos»
    await user.should_see('Estado del equipo actualizado.')
    alarm = repositories.actuators.get('alarma-arco')
    assert alarm is not None and not alarm.is_on


async def test_supervision_and_dashboard_show_the_people_in_the_store(
    user: User, repositories: Repositories, clock: FixedClock,
) -> None:
    # la segunda persona de cajas y la única de pasillos son la misma, en la parte común de las dos imágenes
    sightings: dict[str, tuple[Area, ...]] = {
        'cam-cajas': (Area(0.1, 0.2, 0.2, 0.8), Area(0.75, 0.15, 0.79, 0.7)),
        'cam-pasillos': (Area(0.25, 0.15, 0.32, 0.7),),
        'cam-entrada': (),
    }
    for camera_id, boxes in sightings.items():
        repositories.cameras.modify(camera_id, partial(analyzed, boxes=boxes, at=clock.now()))
    await enter(user, 'seguridad')
    for route in ('/supervision', '/dashboard'):
        await user.open(route)
        with user.scope(marker='headcount'):
            await user.should_see('2 personas distintas')
            await user.should_see('3 detecciones en 3 cámaras · 1 persona vista por dos cámaras a la vez')


async def test_the_cashier_dashboard_shows_sales_and_the_till(user: User) -> None:
    await enter(user, 'cajero')
    await user.should_see('Dashboard · Caja')
    for text in ('Cobro en caja, inventario y afluencia del supermercado', 'Ventas de hoy', 'Importe de hoy',
                 'Cobrar tickets en caja', 'Consultar el inventario, las ventas y los avisos de stock'):
        await user.should_see(text)
    await user.should_not_see('Reponer productos')
