"""Revisión del 09/12/2026 (controladores): ruido en el parking, avisos de alertas y antirrobo.

Las pantallas (alertas en tiempo real, imágenes protegidas y ocupación con ruido) se prueban en
``test_revision_ui.py``. Que YOLO no analice el parking se prueba en ``test_vision.py``
(``test_yolo_never_analyzes_the_parking_camera``).
"""

from __future__ import annotations

import random
import threading
from dataclasses import replace
from datetime import timedelta
from math import isfinite
from pathlib import Path

import pytest

from lumina.app import LuminaApp
from lumina.controllers import (
    FixedClock,
    PermissionDeniedError,
    ReadingFilter,
    Services,
    StoreSimulator,
    ValidationError,
)
from lumina.models import (
    AlertStatus,
    AlertType,
    LogCategory,
    Metric,
    PaymentMethod,
    Sensor,
    SensorState,
    SensorStatus,
    SensorType,
    TheftVerdict,
    User,
)
from lumina.repositories import Repositories
from lumina.settings import AppSettings
from scripts.simular_sensores import SensorSimulator

PARKING = 'vehiculos-parking'


def set_parking(
    repositories: Repositories, clock: FixedClock, value: float | None, status: SensorStatus = SensorStatus.ACTIVE,
) -> None:
    """Nueva lectura del contador del parking, como la escribiría la maqueta."""
    repositories.sensors.modify(
        PARKING, lambda sensor: replace(sensor, value=value, status=status, updated_at=clock.now()),
    )


def parking_health(services: Services) -> tuple[SensorState, Sensor | None, float | None]:
    item = next(item for item in services.facility.status().sensors if item.sensor.id == PARKING)
    return item.state, item.discarded, item.sensor.value


def failure_alerts(repositories: Repositories) -> list[str]:
    return [alert.sensor_id or '' for alert in repositories.alerts.list_all()
            if alert.type is AlertType.SENSOR_FAILURE and alert.is_open]


# --- Una lectura no válida del parking no deja la ocupación a 0 ------------------------------------


@pytest.mark.parametrize('noise', [None, float('nan'), float('inf')])
def test_one_invalid_parking_reading_keeps_the_last_valid_occupancy(
    services: Services, repositories: Repositories, clock: FixedClock, noise: float | None,
) -> None:
    assert services.facility.status().parking.occupied == 32
    clock.advance(timedelta(seconds=5))
    set_parking(repositories, clock, noise)
    parking = services.facility.status().parking
    assert (parking.known, parking.occupied, parking.available, parking.discarded) == (True, 32, 18, 1)
    state, discarded, shown = parking_health(services)
    assert (state, shown) == (SensorState.ACTIVE, 32)  # la última válida…
    assert discarded is not None  # …y la descartada
    assert discarded.value is None if noise is None else discarded.value is not None and not isfinite(discarded.value)
    assert services.rules.evaluate().alerts_created == ()  # una lectura aislada no es una avería
    clock.advance(timedelta(seconds=5))
    set_parking(repositories, clock, 33)
    parking = services.facility.status().parking
    assert (parking.occupied, parking.discarded) == (33, 0)


@pytest.mark.parametrize('noise', [-3, 51, 9999])
def test_an_impossible_parking_count_keeps_the_last_valid_occupancy(
    services: Services, repositories: Repositories, clock: FixedClock, noise: float,
) -> None:
    """Negativo o con más coches que plazas (50): ni «0 ocupadas» ni «parking completo»."""
    assert services.facility.status().parking.occupied == 32
    set_parking(repositories, clock, noise)
    parking = services.facility.status().parking
    assert (parking.known, parking.occupied, parking.discarded) == (True, 32, 1)


def test_the_store_may_exceed_its_capacity_but_never_go_negative(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    repositories.sensors.modify('aforo-tienda', lambda sensor: replace(sensor, value=170))
    assert (services.facility.status().store.known, services.facility.status().store.occupied) == (True, 150)
    repositories.sensors.modify('aforo-tienda', lambda sensor: replace(sensor, value=-4))
    store = services.facility.status().store
    assert (store.known, store.occupied, store.discarded) == (True, 150, 1)  # la última posible


def test_a_lasting_invalid_reading_is_a_failure_and_never_shows_zero(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    services.facility.status()
    set_parking(repositories, clock, None)
    assert services.facility.status().parking.known
    assert services.rules.evaluate().alerts_created == ()
    clock.advance(ReadingFilter.TOLERANCE + timedelta(seconds=1))
    parking = services.facility.status().parking
    assert not parking.known and parking.discarded == 0  # «Sin datos», no «0 plazas ocupadas»
    assert parking_health(services)[0] is SensorState.NO_DATA
    set_parking(repositories, clock, float('nan'))
    assert not services.facility.status().parking.known
    assert failure_alerts(repositories) == []
    services.rules.evaluate()
    assert failure_alerts(repositories) == [PARKING]  # ahora sí es una avería del sensor


def test_a_sensor_that_reports_its_own_error_counts_at_once(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    """``"estado": "error"`` lo dice el propio sensor: no es ruido y no se espera (escenario «fallo»)."""
    services.facility.status()
    set_parking(repositories, clock, 32, status=SensorStatus.ERROR)
    assert not services.facility.status().parking.known
    services.rules.evaluate()
    assert failure_alerts(repositories) == [PARKING]


def test_an_exit_counter_with_negative_values_is_still_valid(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    """Los contadores se suman con signo (H2.2): lo imposible es la suma, no un contador de salidas."""
    repositories.sensors.add(
        Sensor('salidas-parking', 'Salidas', SensorType.VEHICLE_COUNTER, 'parking', -2, updated_at=clock.now())
    )
    parking = services.facility.status().parking
    assert (parking.known, parking.occupied, parking.sources, parking.discarded) == (True, 30, 2, 0)


def test_the_history_never_records_an_invented_zero(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    services.recorder.sample()
    set_parking(repositories, clock, None)
    clock.advance(ReadingFilter.TOLERANCE + timedelta(minutes=1))
    services.recorder.sample()
    hour = clock.now().replace(minute=0, second=0, microsecond=0)
    parking = [item.value for item in repositories.readings.list_all()
               if item.metric is Metric.PARKING and item.timestamp == hour]
    assert parking == [32.0]  # la muestra de esta hora no se ha cambiado por un 0


def test_all_screens_and_rules_share_the_same_filter(services: Services, repositories: Repositories,
                                                     clock: FixedClock) -> None:
    services.facility.status()
    set_parking(repositories, clock, None)
    snapshot = services.supervision.snapshot()
    item = next(item for item in snapshot.sensors if item.sensor.id == PARKING)
    assert item.discarded is not None and item.sensor.value == 32


def test_the_noise_scenario_writes_one_invalid_reading_and_restores_it(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    simulator = SensorSimulator(repositories, clock, random.Random(1))
    previous = [sensor for sensor in repositories.sensors.list_all() if sensor.type is SensorType.VEHICLE_COUNTER]
    services.facility.status()
    [noisy] = simulator.scenario('ruido')
    assert (noisy.id, noisy.value, noisy.status) == (PARKING, None, SensorStatus.ACTIVE)
    assert services.facility.status().parking.occupied == 32
    [restored] = simulator.restore(previous)
    assert restored.value == 32 and services.facility.status().parking.discarded == 0


# --- Avisos de alertas y equipos al guardarlos ----------------------------------------------------


def test_saving_an_alert_or_equipment_notifies_the_watchers(
    services: Services, repositories: Repositories, clock: FixedClock, security: User,
) -> None:
    calls: list[str] = []
    services.supervision.watch(lambda: calls.append(threading.current_thread().name))
    repositories.sensors.modify('mov-puerta-personal', lambda sensor: replace(sensor, value=1, updated_at=clock.now()))
    result = services.rules.evaluate()  # alerta nueva y LED/alarma encendidos
    assert result.alerts_created and calls
    calls.clear()
    services.supervision.update_alert(result.alerts_created[0].id, AlertStatus.RESOLVED, security)
    assert len(calls) == 1
    fan = repositories.actuators.get('ventilador-tienda')
    assert fan is not None
    services.supervision.set_actuator(fan.id, not fan.is_on, security)
    assert len(calls) == 2
    worker = threading.Thread(target=services.antitheft.simulate, args=(security,), name='cajas')
    worker.start()
    worker.join()
    assert 'cajas' in calls  # también desde los hilos de fondo (simulación de cajas, reglas…)


def test_a_failing_watcher_never_undoes_the_saved_alert(
    services: Services, repositories: Repositories, clock: FixedClock, caplog: pytest.LogCaptureFixture,
) -> None:
    def broken() -> None:
        raise RuntimeError('pantalla cerrada')

    services.supervision.watch(broken)
    repositories.sensors.modify('mov-puerta-personal', lambda sensor: replace(sensor, value=1, updated_at=clock.now()))
    [alert] = services.rules.evaluate().alerts_created
    assert repositories.alerts.get(alert.id) is not None
    assert 'No se ha podido avisar del cambio en alertas.json' in caplog.text


@pytest.mark.parametrize(('refresh', 'expected'), [(5.0, 1.0), (0.1, 0.1)])
def test_rules_run_every_second_at_most(data_dir: Path, refresh: float, expected: float) -> None:
    app = LuminaApp(replace(AppSettings(), data_dir=data_dir, refresh_seconds=refresh),
                    services=Services.create(Repositories.from_json_dir(data_dir)))
    assert app.rules_seconds == expected


# --- Antirrobo: robo o falsa alarma ---------------------------------------------------------------


@pytest.fixture
def cashier(repositories: Repositories) -> User:
    user = repositories.users.get('usr-lucia')
    assert user is not None
    return user


def stock(repositories: Repositories, product_id: str) -> int:
    item = repositories.products.get(product_id)
    assert item is not None
    return item.stock


def gate_alarm_on(repositories: Repositories) -> bool:
    alarm = repositories.actuators.get('alarma-arco')
    assert alarm is not None
    return alarm.is_on


def test_a_tag_of_something_just_paid_is_flagged_as_a_probable_false_alarm(
    services: Services, repositories: Repositories, clock: FixedClock, cashier: User,
) -> None:
    sale = services.checkout.sell(cashier, 'Caja 2', {'prd-jamon': 1}, PaymentMethod.CARD).sale
    clock.advance(timedelta(minutes=3))
    event = services.antitheft.detect('arco-salida', 'prd-jamon')
    assert event is not None
    alert = event.alert
    assert (alert.product_id, alert.sale_id, alert.probable_false_alarm) == ('prd-jamon', sale.id, True)
    assert alert.description.endswith(
        f'probable falsa alarma: se cobró en la caja 2 a las 14:30 ({sale.id}) y la etiqueta no se desactivó'
    )
    assert gate_alarm_on(repositories)  # el arco suena igual: es seguridad quien lo comprueba
    assert stock(repositories, 'prd-jamon') == 17  # solo la venta: el aviso no descuenta nada


def test_each_unit_sold_explains_one_alarm_and_only_for_a_while(
    services: Services, repositories: Repositories, clock: FixedClock, cashier: User,
) -> None:
    sale = services.checkout.sell(cashier, 'Caja 1', {'prd-queso': 2, 'prd-pan': 1}).sale
    first, second, third = (services.antitheft.detect('arco-salida', 'prd-queso') for _ in range(3))
    assert first is not None and second is not None and third is not None
    assert [first.alert.sale_id, second.alert.sale_id, third.alert.sale_id] == [sale.id, sale.id, None]
    assert services.antitheft.paid_sale('prd-vino') is None  # otro producto: no lo explica
    services.checkout.sell(cashier, 'Caja 1', {'prd-vino': 1})
    clock.advance(services.antitheft.SALE_WINDOW + timedelta(seconds=1))
    late = services.antitheft.detect('arco-salida', 'prd-vino')
    assert late is not None and late.alert.sale_id is None  # pasado el margen ya no se toma por un olvido


def test_only_a_confirmed_theft_takes_the_product_out_of_stock(
    services: Services, repositories: Repositories, security: User,
) -> None:
    theft = services.antitheft.detect('arco-salida', 'prd-vino')
    false_alarm = services.antitheft.detect('arco-salida', 'prd-jamon')
    assert theft is not None and false_alarm is not None
    assert (stock(repositories, 'prd-vino'), stock(repositories, 'prd-jamon')) == (20, 18)
    closed = services.antitheft.settle(false_alarm.alert.id, TheftVerdict.FALSE_ALARM, security)
    assert (closed.status, closed.verdict, closed.handled_by) == (AlertStatus.RESOLVED, TheftVerdict.FALSE_ALARM,
                                                                   'Carlos Ruiz')
    assert stock(repositories, 'prd-jamon') == 18
    assert gate_alarm_on(repositories)  # aún queda el otro aviso abierto
    confirmed = services.antitheft.settle(theft.alert.id, TheftVerdict.CONFIRMED, security)
    assert confirmed.verdict is TheftVerdict.CONFIRMED and stock(repositories, 'prd-vino') == 19
    assert not gate_alarm_on(repositories)  # ningún aviso abierto: la alarma se apaga
    assert [(entry.actor, entry.action, entry.category) for entry in repositories.logs.list_all()[-2:]] == [
        ('Carlos Ruiz', f'Alerta {theft.alert.id}: Robo confirmado (Vino tinto crianza 75 cl sale del stock)',
         LogCategory.ALERT),
        ('Sistema', 'Alarma del arco antirrobo: apagado, ningún aviso abierto', LogCategory.ACTUATOR),
    ]
    stored = repositories.alerts.get(theft.alert.id)
    assert stored is not None and stored.verdict is TheftVerdict.CONFIRMED  # se guarda en alertas.json


def test_a_verdict_is_given_once(services: Services, repositories: Repositories, security: User) -> None:
    event = services.antitheft.detect('arco-salida', 'prd-vino')
    assert event is not None
    services.antitheft.settle(event.alert.id, TheftVerdict.CONFIRMED, security)
    services.antitheft.settle(event.alert.id, TheftVerdict.CONFIRMED, security)  # doble clic: nada cambia
    assert stock(repositories, 'prd-vino') == 19
    with pytest.raises(ValidationError, match='ya está resuelto'):
        services.antitheft.settle(event.alert.id, TheftVerdict.FALSE_ALARM, security)


def test_a_theft_alert_is_closed_with_a_verdict_not_just_resolved(
    services: Services, repositories: Repositories, clock: FixedClock, security: User, manager: User,
) -> None:
    event = services.antitheft.detect('arco-salida', 'prd-vino')
    assert event is not None
    with pytest.raises(ValidationError, match='robo o una falsa alarma'):
        services.supervision.update_alert(event.alert.id, AlertStatus.RESOLVED, security)
    services.supervision.update_alert(event.alert.id, AlertStatus.IN_REVIEW, security)  # revisarlo sí
    with pytest.raises(PermissionDeniedError):
        services.antitheft.settle(event.alert.id, TheftVerdict.FALSE_ALARM, manager)
    repositories.sensors.modify('mov-puerta-personal', lambda sensor: replace(sensor, value=1, updated_at=clock.now()))
    [motion] = services.rules.evaluate().alerts_created
    with pytest.raises(ValidationError, match='Solo los avisos de posible robo'):
        services.antitheft.settle(motion.id, TheftVerdict.CONFIRMED, security)


def test_simulating_a_false_alarm_charges_the_product_and_flags_the_alert(
    services: Services, repositories: Repositories, security: User,
) -> None:
    sales = len(repositories.sales.list_all())
    event = services.antitheft.simulate(security, 'arco-salida', 'prd-cuchillas', paid=True)
    [sale] = repositories.sales.list_all()[sales:]
    assert [(line.product_id, line.quantity) for line in sale.lines] == [('prd-cuchillas', 1)]
    assert event.alert.sale_id == sale.id and stock(repositories, 'prd-cuchillas') == 7  # solo la venta
    assert any(entry.action == 'Simulación de falsa alarma en el arco antirrobo de la salida: Cuchillas de afeitar '
               '(4 uds.) cobrado sin desactivar la etiqueta' for entry in repositories.logs.list_all())


def test_the_till_simulation_also_forgets_to_deactivate_tags(
    services: Services, repositories: Repositories, clock: FixedClock, cashier: User,
    monkeypatch: pytest.MonkeyPatch, security: User,
) -> None:
    monkeypatch.setattr(StoreSimulator, 'THEFT_EVERY', timedelta(seconds=1))  # un aviso en cada ciclo
    monkeypatch.setattr(StoreSimulator, 'FORGOTTEN_TAG_SHARE', 1.0)
    repositories.sensors.modify('aforo-tienda', lambda sensor: replace(sensor, value=0, updated_at=clock.now()))
    store = StoreSimulator(repositories, clock, services.inventory, services.checkout, services.antitheft,
                           random.Random(1))
    sale = services.checkout.sell(cashier, 'Caja 3', {'prd-aceite': 1}).sale
    event = store.step(5).theft
    assert event is not None and (event.product.id, event.alert.sale_id) == ('prd-aceite', sale.id)
    services.antitheft.settle(event.alert.id, TheftVerdict.FALSE_ALARM, security)
    real = store.step(5).theft  # ya no queda nada cobrado sin explicar: un robo de verdad
    assert real is not None and real.alert.sale_id is None
