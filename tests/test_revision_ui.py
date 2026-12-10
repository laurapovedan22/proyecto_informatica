"""Revisión del 09/12/2026 (pantallas): alertas en tiempo real, imágenes protegidas, parking con ruido y antirrobo.

Con la simulación de usuario de NiceGUI, sin abrir ventana ni navegador.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import User, user_simulation
from test_supervision_ui import LOGIN_RETRIES, MAIN_FILE, enter
from test_vision import camera
from test_vision_ui import analyze

from lumina.controllers import FixedClock, ReadingFilter, Services
from lumina.models import AlertType, TheftVerdict
from lumina.models import User as LuminaUser
from lumina.repositories import Repositories

PORTERIA = 'mov-puerta-personal'
"""Sensor de movimiento de una zona restringida sin cámara: su alerta la abren solo las reglas."""


# --- Alertas en tiempo real -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('route', 'expected'),
    [
        ('/supervision', 'Movimiento en zona restringida: Movimiento · Puerta de personal'),
        ('/dashboard', '2 alertas pendientes'),
    ],
)
async def test_a_new_alert_appears_at_once_without_waiting_for_the_refresh(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, clock: FixedClock, route: str, expected: str,
) -> None:
    """Con 5 s de refresco, antes se veía a los 5-10 s; ahora, en cuanto las reglas la guardan (≤ 1 s)."""
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '5')
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'seguridad')
        await user.open(route)
        await user.should_not_see(expected)
        Repositories.from_json_dir(data_dir).sensors.modify(  # como la maqueta: otro proceso escribe el sensor
            PORTERIA, lambda sensor: replace(sensor, value=1, updated_at=clock.now()),
        )
        start = time.monotonic()
        await user.should_see(expected, retries=35)
        assert time.monotonic() - start < 3.5  # muy por debajo de los 5 s de la relectura periódica
        await user.should_see('Nueva alerta: Movimiento en zona restringida · Puerta de personal')
        badge = next(iter(user.find(marker='alerts-badge').elements))
        assert badge.visible and getattr(badge, 'text', '') == '2'


async def test_without_refresh_nothing_is_followed(user: User) -> None:
    """Con ``refresh_seconds = 0`` (los tests) no hay temporizadores: tampoco el de las alertas."""
    await enter(user, 'seguridad')
    client = await user.open('/supervision')
    assert not [element for element in client.elements.values() if isinstance(element, ui.timer)]


# --- Imágenes y vídeos solo con sesión de supervisión ------------------------------------------------


async def test_camera_videos_and_images_need_a_supervision_session(
    user: User, repositories: Repositories, clock: FixedClock,
) -> None:
    """Antes, ``curl /capturas/….jpg`` o ``/assets/camaras/tienda.webm`` los descargaba sin iniciar sesión."""
    analyze(repositories, clock, {'cam-almacen': 2})
    capture = camera(repositories, 'cam-almacen').capture
    assert capture is not None
    media = ('/assets/camaras/tienda.webm', f'/{capture}')
    http = user.http_client
    for url in media:  # sin sesión, como curl
        response = await http.get(url)
        assert response.status_code == 401, url
        assert response.headers['cache-control'] == 'no-store'
        assert not response.content.startswith((b'\x1a\x45\xdf\xa3', b'\xff\xd8'))
    assert (await http.get('/assets/modelos/yolo26n.onnx')).status_code == 404  # el modelo ya no se sirve
    assert (await http.get('/assets/logo-icono.png')).status_code == 200  # el logotipo sigue siendo público
    await enter(user, 'gerente')  # sin permiso de supervisión
    for url in media:
        assert (await http.get(url)).status_code == 403, url
    user.find('Cerrar sesión').click()
    await user.should_see('Entrar')
    await enter(user, 'seguridad')
    video = await http.get(media[0])
    assert video.status_code == 200 and video.content[:4] == b'\x1a\x45\xdf\xa3'  # cabecera WebM
    assert video.headers['cache-control'] == 'no-store'
    part = await http.get(media[0], headers={'Range': 'bytes=0-1023'})  # el vídeo se puede ir pidiendo por partes
    assert part.status_code == 206 and len(part.content) == 1024
    image = await http.get(media[1])
    assert image.status_code == 200 and image.content[:2] == b'\xff\xd8'  # JPEG
    for url in ('/capturas/usuarios.json', '/capturas/..%2Fusuarios.json', '/assets/camaras/..%2F..%2Fmain.py',
                '/capturas/no-existe-20261014-143000-abcdef.jpg'):
        assert (await http.get(url)).status_code == 404, url
    user.find('Cerrar sesión').click()
    await user.should_see('Entrar')
    for url in media:  # al cerrar la sesión deja de poder verlos
        assert (await http.get(url)).status_code == 401, url


# --- Una lectura no válida del parking -------------------------------------------------------------


async def test_a_noisy_parking_reading_never_empties_the_dashboard(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, clock: FixedClock,
) -> None:
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '0.1')
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'seguridad')
        await user.should_see('32 plazas ocupadas')
        repositories = Repositories.from_json_dir(data_dir)
        repositories.sensors.modify('vehiculos-parking', lambda sensor: replace(sensor, value=None))
        await user.should_see('Lectura no válida descartada', retries=LOGIN_RETRIES)
        await user.should_see('32 plazas ocupadas')
        await user.should_see('18 plazas libres')
        await user.open('/supervision')  # la tabla se redibuja cada 0,1 s: textos únicos del parking, sin scope
        await user.should_see('32 coches')
        await user.should_see('Activo · descartada: Sin datos · coches')
        clock.advance(ReadingFilter.TOLERANCE + timedelta(seconds=1))  # ya no es una lectura aislada
        await user.should_not_see('descartada', retries=LOGIN_RETRIES)
        await user.should_see('Sin datos · coches')
        await user.open('/dashboard')
        await user.should_see('Ningún contador da una lectura válida')
        await user.should_not_see('0 plazas ocupadas')


# --- Antirrobo: robo o falsa alarma ---------------------------------------------------------------


def stock(repositories: Repositories, product_id: str) -> int:
    item = repositories.products.get(product_id)
    assert item is not None
    return item.stock


def open_thefts(repositories: Repositories) -> list[str]:
    return [alert.id for alert in repositories.alerts.list_all() if alert.type is AlertType.THEFT and alert.is_open]


async def test_security_tells_a_false_alarm_from_a_theft(user: User, repositories: Repositories) -> None:
    await enter(user, 'seguridad')
    await user.open('/supervision')
    stock_before = {product.id: product.stock for product in repositories.products.list_all()}
    user.find(marker='simulate-false-alarm-arco-salida').click()
    await user.should_see('Falsa alarma simulada: el producto se ha cobrado y su etiqueta seguía activa.')
    [paid] = open_thefts(repositories)
    await user.should_see(marker=f'false-alarm-{paid}')  # «Probable falsa alarma: … se acaba de cobrar en caja.»
    await user.should_not_see(marker=f'resolve-{paid}')  # un aviso de robo no se «marca resuelto»
    user.find(marker=f'false-alarm-button-{paid}').click()
    await user.should_see('Falsa alarma: el stock no cambia.')
    await user.should_see(marker=f'verdict-{paid}')
    alert = repositories.alerts.get(paid)
    assert alert is not None and alert.verdict is TheftVerdict.FALSE_ALARM and alert.product_id is not None
    assert stock(repositories, alert.product_id) == stock_before[alert.product_id] - 1  # solo la venta
    with user.scope(marker='gate-arco-salida'):
        await user.should_see('Alarma del arco antirrobo: apagada')  # sin avisos abiertos se apaga sola

    user.find(marker='simulate-theft-arco-salida').click()
    await user.should_see('Robo simulado: el arco ha detectado una etiqueta activa.')
    [theft] = open_thefts(repositories)
    await user.should_not_see(marker=f'false-alarm-{theft}')
    stolen = repositories.alerts.get(theft)
    assert stolen is not None and stolen.product_id is not None
    before = stock(repositories, stolen.product_id)
    await user.should_see(marker=f'confirm-theft-{theft}')  # la lista se recarga en segundo plano
    user.find(marker=f'confirm-theft-{theft}').click()
    await user.should_see('Robo confirmado: el producto sale del stock.')
    assert stock(repositories, stolen.product_id) == before - 1


async def test_administration_can_also_close_a_theft_alert(
    user: User, repositories: Repositories, services: Services, security: LuminaUser,
) -> None:
    event = services.antitheft.simulate(security, product_id='prd-vino')
    await enter(user, 'admin')
    await user.open('/supervision')
    await user.should_see(marker=f'confirm-theft-{event.alert.id}')
    user.find(marker=f'confirm-theft-{event.alert.id}').click()
    await user.should_see('Robo confirmado: el producto sale del stock.')
    alert = repositories.alerts.get(event.alert.id)
    assert alert is not None and alert.handled_by == 'Ana López' and stock(repositories, 'prd-vino') == 19
