"""Inventario, cajas, antirrobo y simulación de la tienda (ampliación del 02/12/2026)."""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from lumina.controllers import (
    CheckoutController,
    FixedClock,
    InventoryController,
    NotFoundError,
    PermissionDeniedError,
    Services,
    StoreSimulator,
    ValidationError,
)
from lumina.models import (
    ActuatorMode,
    AlertStatus,
    AlertType,
    LogCategory,
    PaymentMethod,
    Permission,
    Product,
    Role,
    Sale,
    SaleLine,
    StockLevel,
    TheftVerdict,
    User,
)
from lumina.repositories import JsonFile, Repositories
from lumina.repositories.json_repositories import JsonSaleRepository

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def cashier(repositories: Repositories) -> User:
    user = repositories.users.get('usr-lucia')
    assert user is not None and user.role is Role.CASHIER
    return user


def product(repositories: Repositories, product_id: str) -> Product:
    found = repositories.products.get(product_id)
    assert found is not None
    return found


def store_files(data_dir: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in data_dir.glob('*.json')}


def schema_errors(name: str, data_dir: Path) -> list[str]:
    schema = json.loads((ROOT / 'schemas' / name.replace('.json', '.schema.json')).read_text(encoding='utf-8'))
    document = json.loads((data_dir / name).read_text(encoding='utf-8'))
    return [error.message for error in Draft202012Validator(schema).iter_errors(document)]


# --- Caja ---------------------------------------------------------------------------------------


def test_a_sale_lowers_the_stock_saves_the_ticket_and_is_logged(
    services: Services, repositories: Repositories, clock: FixedClock, cashier: User,
) -> None:
    result = services.checkout.sell(cashier, 'Caja 2', {'prd-leche': 2, 'prd-cafe': 1}, PaymentMethod.CASH)
    sale = result.sale
    assert (sale.till, sale.cashier, sale.created_at, sale.payment) == ('Caja 2', 'Lucía Pérez', clock.now(),
                                                                         PaymentMethod.CASH)
    assert [(line.product_id, line.quantity, line.price) for line in sale.lines] == [
        ('prd-leche', 2, 0.95), ('prd-cafe', 1, 3.4),
    ]
    assert (sale.total, sale.units, result.sold_out) == (5.3, 3, ())
    assert (product(repositories, 'prd-leche').stock, product(repositories, 'prd-cafe').stock) == (46, 29)
    assert repositories.sales.recent(1) == [sale]
    entry = repositories.logs.recent(1)[0]
    assert (entry.actor, entry.category) == ('Lucía Pérez', LogCategory.SALES)
    assert entry.action == f'Venta {sale.id} en Caja 2: 3 artículos, 5,30 € (efectivo)'


def test_a_sale_never_sells_more_than_the_stock_and_changes_nothing(
    services: Services, data_dir: Path, cashier: User,
) -> None:
    before = store_files(data_dir)
    with pytest.raises(ValidationError, match='Aceite de oliva virgen extra 1 L: solo quedan 4 unidades'):
        services.checkout.sell(cashier, 'Caja 1', {'prd-leche': 1, 'prd-aceite': 5})
    assert store_files(data_dir) == before  # ni stock, ni ticket, ni registro: todo o nada


def test_a_ticket_with_an_unknown_product_is_rejected_whole(
    services: Services, data_dir: Path, cashier: User,
) -> None:
    before = store_files(data_dir)
    with pytest.raises(NotFoundError):
        services.checkout.sell(cashier, 'Caja 1', {'prd-leche': 1, 'prd-caviar': 1})
    assert store_files(data_dir) == before


@pytest.mark.parametrize(
    ('till', 'items', 'message'),
    [
        ('Caja 9', {'prd-leche': 1}, 'Elige una de las cajas'),
        ('Caja 1', {}, 'Añade al menos un producto'),
        ('Caja 1', {'prd-leche': 0}, 'Añade al menos un producto'),
        ('Caja 1', {'prd-leche': 100}, 'entre 1 y 99 unidades'),
        ('Caja 1', {'prd-leche': -2}, 'entre 1 y 99 unidades'),
    ],
)
def test_tills_tickets_and_quantities_are_validated(
    services: Services, data_dir: Path, cashier: User, till: str, items: dict[str, int], message: str,
) -> None:
    before = store_files(data_dir)
    with pytest.raises(ValidationError, match=message):
        services.checkout.sell(cashier, till, items)
    assert store_files(data_dir) == before


def test_selling_the_last_units_leaves_the_product_without_stock_and_warns(
    services: Services, repositories: Repositories, clock: FixedClock, cashier: User, admin: User,
) -> None:
    result = services.checkout.sell(cashier, 'Caja 3', {'prd-aceite': 4})
    assert [item.id for item in result.sold_out] == ['prd-aceite']
    assert product(repositories, 'prd-aceite').level is StockLevel.OUT
    assert [item.id for item in services.inventory.sold_out()] == ['prd-aceite']
    warning = repositories.logs.recent(1)[0]
    assert (warning.actor, warning.category, warning.timestamp) == ('Sistema', LogCategory.INVENTORY, clock.now())
    assert warning.action == 'Sin stock: Aceite de oliva virgen extra 1 L (última venta en Caja 3)'
    with pytest.raises(ValidationError, match='no queda ninguna unidad'):
        services.checkout.sell(cashier, 'Caja 1', {'prd-aceite': 1})

    restocked = services.inventory.restock(admin, 'prd-aceite', 3)
    assert (restocked.stock, restocked.level, restocked.updated_at) == (3, StockLevel.LOW, clock.now())
    entry = repositories.logs.recent(1)[0]
    assert (entry.actor, entry.action, entry.category) == (
        'Ana López', 'Reposición de Aceite de oliva virgen extra 1 L: +3 (stock 3)', LogCategory.INVENTORY,
    )
    assert services.inventory.sold_out() == ()


@pytest.mark.parametrize('quantity', [0, -1, 10_000])
def test_restocking_needs_a_sensible_quantity(services: Services, data_dir: Path, admin: User, quantity: int) -> None:
    before = store_files(data_dir)
    with pytest.raises(ValidationError, match='entre 1 y 9999'):
        services.inventory.restock(admin, 'prd-leche', quantity)
    assert store_files(data_dir) == before


def theft(services: Services, actor: User) -> object:
    return services.antitheft.simulate(actor, product_id='prd-vino')


ACTIONS: dict[str, tuple[Permission, Callable[[Services, User], object]]] = {
    'vender': (Permission.SELL, lambda services, actor: services.checkout.sell(actor, 'Caja 1', {'prd-pan': 1})),
    'reponer': (Permission.MANAGE_INVENTORY, lambda services, actor: services.inventory.restock(actor, 'prd-pan', 5)),
    'consultar': (Permission.VIEW_INVENTORY, lambda services, actor: services.inventory.snapshot(actor)),
    'ventas': (Permission.SELL, lambda services, actor: services.checkout.recent(actor)),
    'robo': (Permission.MANAGE_ALERTS, theft),
}


@pytest.mark.parametrize('role', list(Role))
@pytest.mark.parametrize('action', list(ACTIONS))
def test_store_controls_are_authorized_in_the_controller(
    services: Services, repositories: Repositories, data_dir: Path, role: Role, action: str,
) -> None:
    permission, run = ACTIONS[action]
    actor = next(user for user in repositories.users.list_all() if user.role is role)
    assert actor.can(permission) == (
        role in (Role.SUPERADMIN, Role.ADMIN)
        or (role is Role.CASHIER and permission in (Permission.SELL, Permission.VIEW_INVENTORY))
        or (role is Role.MANAGER and permission is Permission.VIEW_INVENTORY)
        or (role is Role.SECURITY and permission is Permission.MANAGE_ALERTS)
    )
    if actor.can(permission):
        run(services, actor)
    else:
        before = store_files(data_dir)
        with pytest.raises(PermissionDeniedError):
            run(services, actor)
        assert store_files(data_dir) == before


def test_a_deactivated_cashier_can_no_longer_sell(services: Services, repositories: Repositories, cashier: User,
                                                  data_dir: Path) -> None:
    repositories.users.modify(cashier.id, lambda user: replace(user, active=False))
    before = store_files(data_dir)
    with pytest.raises(PermissionDeniedError):
        services.checkout.sell(cashier, 'Caja 1', {'prd-pan': 1})  # la cuenta de la sesión ya no vale
    assert store_files(data_dir) == before


def test_the_inventory_summarizes_todays_sales(services: Services, manager: User) -> None:
    snapshot = services.inventory.snapshot(manager)
    assert (snapshot.today.sales, snapshot.today.units, snapshot.today.revenue) == (4, 19, 35.48)
    assert snapshot.today.top[0] == ('Agua mineral 1,5 L', 6)
    assert [sale.id for sale in snapshot.recent] == ['vta-0004', 'vta-0003', 'vta-0002', 'vta-0001']
    assert snapshot.with_level(StockLevel.LOW) == (next(p for p in snapshot.products if p.id == 'prd-aceite'),)


def test_the_sales_file_keeps_only_the_most_recent_sales(tmp_path: Path, clock: FixedClock) -> None:
    sales = JsonSaleRepository(JsonFile(tmp_path / 'ventas.json'), max_entries=3)
    for minute in range(5):
        sales.append(Sale(f'vta-{minute}', clock.now() + timedelta(minutes=minute), 'Caja 1', 'Lucía Pérez',
                          (SaleLine('prd-pan', 'Barra de pan', 1, 0.6),)))
    assert [sale.id for sale in sales.list_all()] == ['vta-2', 'vta-3', 'vta-4']


# --- Antirrobo ----------------------------------------------------------------------------------


def test_a_tagged_product_crossing_the_gate_opens_an_alert_and_sounds_the_alarm(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    before = len(repositories.logs.list_all())
    event = services.antitheft.detect('arco-salida', 'prd-vino')
    assert event is not None
    alert = event.alert
    assert (alert.type, alert.zone_id, alert.sensor_id, alert.status) == (
        AlertType.THEFT, 'tienda', 'arco-salida', AlertStatus.PENDING,
    )
    assert alert.description == 'Posible robo: Vino tinto crianza 75 cl con la etiqueta activa en el arco antirrobo ' \
                                'de la salida'
    assert alert.capture is None  # la cámara de la entrada aún no ha visto a nadie
    alarm = repositories.actuators.get('alarma-arco')
    assert alarm is not None and (alarm.is_on, alarm.mode) == (True, ActuatorMode.AUTOMATIC)
    assert product(repositories, 'prd-vino').stock == 20  # el stock no cambia hasta que seguridad confirme el robo
    assert (alert.product_id, alert.sale_id, alert.verdict) == ('prd-vino', None, None)  # vta-0004 es de las 13:58
    entries = repositories.logs.list_all()[before:]
    assert [(entry.actor, entry.category) for entry in entries] == [
        ('Sistema', LogCategory.ALERT), ('Sistema', LogCategory.ACTUATOR),
    ]
    assert entries[0].action == f'Creación de alerta {alert.id}: {alert.description}'
    assert entries[1].action == 'Alarma del arco antirrobo: encendido, modo automático'
    assert services.supervision.open_alerts()[0].alert.id == alert.id  # la más reciente
    services.rules.evaluate()
    alarm = repositories.actuators.get('alarma-arco')
    assert alarm is not None and alarm.is_on  # las reglas no la apagan: la apaga seguridad


def test_the_gate_camera_image_goes_with_the_alert_only_if_recent(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    repositories.cameras.modify('cam-entrada', lambda camera: camera.with_analysis(1, clock.now(), 'capturas/x.jpg'))
    event = services.antitheft.detect('arco-salida', 'prd-jamon')
    assert event is not None and event.alert.capture == 'capturas/x.jpg'
    clock.advance(timedelta(minutes=2))
    later = services.antitheft.detect('arco-salida', 'prd-jamon')
    assert later is not None and later.alert.capture is None


def test_untagged_products_do_not_trigger_the_gate(
    services: Services, repositories: Repositories, data_dir: Path,
) -> None:
    before = store_files(data_dir)
    assert services.antitheft.detect('arco-salida', 'prd-leche') is None
    assert store_files(data_dir) == before


def test_a_confirmed_theft_of_the_last_unit_also_warns_that_it_is_out_of_stock(
    services: Services, repositories: Repositories, security: User,
) -> None:
    repositories.products.modify('prd-cuchillas', lambda item: replace(item, stock=1))
    event = services.antitheft.detect('arco-salida', 'prd-cuchillas')
    assert event is not None and product(repositories, 'prd-cuchillas').stock == 1
    services.antitheft.settle(event.alert.id, TheftVerdict.CONFIRMED, security)
    assert product(repositories, 'prd-cuchillas').level is StockLevel.OUT
    assert [entry.action for entry in repositories.logs.recent(2)] == [  # y se apaga la alarma del arco
        'Alarma del arco antirrobo: apagado, ningún aviso abierto', 'Sin stock: Cuchillas de afeitar (4 uds.)',
    ]


def test_simulating_a_theft_records_who_tested_the_gate(
    services: Services, repositories: Repositories, security: User,
) -> None:
    before = len(repositories.logs.list_all())
    event = services.antitheft.simulate(security, 'arco-salida', 'prd-queso')
    first = repositories.logs.list_all()[before]
    assert (first.actor, first.action, first.category) == (
        'Carlos Ruiz', 'Simulación de robo en el arco antirrobo de la salida: Queso curado 250 g', LogCategory.ALERT,
    )
    assert event.product.id == 'prd-queso'
    [gate] = services.antitheft.gates()
    assert gate.last_alert == event.alert and gate.alarm is not None and gate.alarm.is_on


def test_without_tagged_products_in_stock_there_is_nothing_to_simulate(
    services: Services, repositories: Repositories, security: User,
) -> None:
    def empty(products: list[Product]) -> list[Product]:
        return [replace(item, stock=0) if item.tagged else item for item in products]

    repositories.products.modify_all(empty)
    with pytest.raises(ValidationError, match='etiqueta antirrobo en stock'):
        services.antitheft.simulate(security)


def test_what_the_store_writes_follows_the_schemas(
    services: Services, data_dir: Path, cashier: User, admin: User, security: User,
) -> None:
    services.checkout.sell(cashier, 'Caja 1', {'prd-aceite': 4, 'prd-pan': 2}, PaymentMethod.CARD)
    services.inventory.restock(admin, 'prd-aceite', 10)
    event = services.antitheft.simulate(security, product_id='prd-vino')
    services.antitheft.settle(event.alert.id, TheftVerdict.CONFIRMED, security)
    services.antitheft.simulate(security, product_id='prd-queso', paid=True)  # producto, venta…
    [paid] = [alert for alert in services.supervision.open_alerts() if alert.alert.sale_id is not None]
    services.antitheft.settle(paid.alert.id, TheftVerdict.FALSE_ALARM, security)  # …y veredicto
    services.inventory.deliver('prd-pan', 12)
    for name in ('inventario.json', 'ventas.json', 'alertas.json', 'actuadores.json', 'registros.json'):
        assert schema_errors(name, data_dir) == [], name


# --- Simulación de las cajas ------------------------------------------------------------------


def simulator(services: Services, repositories: Repositories, clock: FixedClock, seed: int = 7) -> StoreSimulator:
    return StoreSimulator(repositories, clock, services.inventory, services.checkout, services.antitheft,
                          random.Random(seed))


def set_occupancy(repositories: Repositories, clock: FixedClock, people: int) -> None:
    repositories.sensors.modify('aforo-tienda', lambda sensor: replace(sensor, value=people, updated_at=clock.now()))


def total_stock(repositories: Repositories) -> int:
    return sum(item.stock for item in repositories.products.list_all())


def test_simulated_customers_pay_at_the_tills_more_when_the_store_is_busy(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    store = simulator(services, repositories, clock)
    set_occupancy(repositories, clock, 0)
    assert all(store.step(5).sales == () for _ in range(20))  # tienda vacía: nadie paga
    set_occupancy(repositories, clock, 150)
    before = total_stock(repositories)
    sales = [sale for _ in range(60) for sale in store.step(5).sales]
    assert 10 <= len(sales) <= 50  # 150 personas: unas 3,75 ventas por minuto
    assert {sale.cashier for sale in sales} == {CheckoutController.SIMULATOR}
    assert {sale.till for sale in sales} <= set(CheckoutController.TILLS)
    assert before - total_stock(repositories) == sum(sale.units for sale in sales)
    simulated = [entry for entry in repositories.logs.list_all() if entry.category is LogCategory.SALES]
    assert simulated and all(entry.actor == 'Sistema' and 'simulador de cajas' in entry.action for entry in simulated)


def test_the_simulation_never_leaves_negative_stock_and_the_supplier_restocks(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    repositories.products.modify_all(lambda products: [replace(item, stock=1) for item in products])
    set_occupancy(repositories, clock, 150)
    store = simulator(services, repositories, clock, seed=3)
    for _ in range(200):
        store.step(5)
        assert all(item.stock >= 0 for item in repositories.products.list_all())
    assert services.inventory.sold_out()  # se ha vendido todo lo que había
    assert store.step(5).deliveries == ()  # el proveedor tarda un rato
    clock.advance(StoreSimulator.RESTOCK_AFTER)
    set_occupancy(repositories, clock, 0)
    delivered = store.step(5).deliveries
    assert delivered and all(item.stock == max(item.min_stock * 3, 12) for item in delivered)
    assert any(entry.action.startswith('Reposición automática de') for entry in repositories.logs.list_all())


def test_simulated_thefts_do_not_pile_up_while_one_is_unattended(
    services: Services, repositories: Repositories, clock: FixedClock, monkeypatch: pytest.MonkeyPatch,
    security: User,
) -> None:
    monkeypatch.setattr(StoreSimulator, 'THEFT_EVERY', timedelta(seconds=1))  # un robo en cada ciclo
    set_occupancy(repositories, clock, 0)
    store = simulator(services, repositories, clock)
    first = store.step(5).theft
    assert first is not None and first.product.tagged
    assert store.step(5).theft is None  # sigue sin atender
    services.supervision.update_alert(first.alert.id, AlertStatus.IN_REVIEW, security)
    assert store.step(5).theft is not None


def test_the_inventory_controller_does_not_need_an_account_for_the_system(
    services: Services, repositories: Repositories,
) -> None:
    assert isinstance(services.inventory, InventoryController)
    assert services.inventory.deliver('prd-desconocido', 5) is None
    assert services.inventory.take('prd-desconocido') is None
