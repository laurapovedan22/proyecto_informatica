"""Aceptación de H4.1–H4.3 mediante NiceGUI, sin abrir ventanas ni navegadores."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest
from nicegui import ui
from nicegui.testing import User, user_simulation
from test_supervision_ui import LOGIN_RETRIES, MAIN_FILE, enter

from lumina.controllers import FixedClock
from lumina.models import LogCategory, LogEntry, Metric, Reading, Role
from lumina.repositories import Repositories
from lumina.views.components import ActivityTable, BarChart, Button, DataTable, MetricCard, NavButton, Text
from lumina.views.formatting import Formatter
from lumina.views.pages import ActivityLogPage, HistoryPage
from lumina.views.routes import Route
from lumina.views.theme import Theme


def seleccionar(user: User, marker: str, value: str) -> None:
    """Dispara el mismo cambio de valor que el desplegable de NiceGUI."""
    select = cast(ui.select, next(iter(user.find(marker=marker).elements)))
    select.set_value(value)


@pytest.mark.parametrize('metric', list(Metric))
@pytest.mark.parametrize('days_ago', [0, 1])
async def test_pantalla_historicos_coherente_para_cada_variable_y_periodo(
    user: User, repositories: Repositories, clock: FixedClock, metric: Metric, days_ago: int,
) -> None:
    await enter(user, 'gerente')
    await user.open('/historicos')
    day = clock.today() - timedelta(days=days_ago)
    seleccionar(user, 'history-metric', metric.value)
    seleccionar(user, 'history-day', day.isoformat())
    selected = sorted((item for item in repositories.readings.list_all() if item.day == day and item.metric is metric),
                      key=lambda item: item.timestamp)
    peak = max(selected, key=lambda item: item.value)
    await user.should_see(
        f'Máximo: {Formatter.measurement(peak.value, metric.unit)} a las {Formatter.clock(peak.timestamp)}',
    )
    charts = user.find(BarChart).elements
    assert len(charts) == 1
    description = next(iter(charts)).props['aria-label']
    assert description == f'{metric.label}, {day.isoformat()}: ' + '; '.join(
        f'{Formatter.clock(item.timestamp)} h, {Formatter.measurement(item.value, metric.unit)}' for item in selected
    )
    tables = user.find(DataTable).elements
    assert len(tables) == 1
    texts = [element.text for element in next(iter(tables)).descendants() if isinstance(element, Text)]
    assert [Formatter.measurement(item.value, metric.unit) for item in selected[-3:]] == [
        text for text in texts if text.endswith(metric.unit)
    ]
    await user.should_see('Horas de mayor afluencia')
    for crowd_metric in (Metric.OCCUPANCY, Metric.PARKING):
        candidates = [item for item in repositories.readings.list_all()
                      if item.day == day and item.metric is crowd_metric]
        maximum = max(candidates, key=lambda item: item.value)
        hour = maximum.timestamp.hour
        await user.should_see(
            f'{crowd_metric.label}: {hour}:00–{hour}:59 · '
            f'{Formatter.measurement(maximum.value, crowd_metric.unit)}',
        )
    period = cast(ui.select, next(iter(user.find(marker='history-day').elements)))
    assert period.value == day.isoformat()
    assert isinstance(period.options, dict)
    assert 'Hoy · 14/10/2026' in period.options.values()
    assert 'Ayer · 13/10/2026' in period.options.values()


@pytest.mark.parametrize('route', ['/historicos', '/registros', '/caja', '/inventario'])
async def test_nuevas_rutas_exigen_sesion(user: User, route: str) -> None:
    await user.open(route)
    await user.should_see('Iniciar sesión')


@pytest.mark.parametrize('role', ['gerente', 'seguridad', 'admin', 'cajero'])
async def test_todas_las_rutas_menus_y_controles_por_perfil(user: User, role: str) -> None:
    """Recorre incluso las rutas públicas y las URL escritas sin usar el menú."""
    await enter(user, role)
    common = {'Dashboard', 'Históricos', 'Mi perfil'}
    allowed_menus = common | ({'Supervisión'} if role == 'seguridad' else set())
    allowed_routes = {Route.DASHBOARD, Route.PROFILE, Route.HISTORY}
    if role in ('gerente', 'cajero', 'admin'):  # inventario (ampliación del 02/12/2026)
        allowed_menus.add('Inventario')
        allowed_routes.add(Route.INVENTORY)
    if role in ('cajero', 'admin'):
        allowed_menus.add('Caja')
        allowed_routes.add(Route.CHECKOUT)
    if role == 'admin':
        allowed_menus |= {'Supervisión', 'Configuración', 'Usuarios', 'Registros'}
    if role in ('seguridad', 'admin'):
        allowed_routes.add(Route.SUPERVISION)
    if role == 'admin':
        allowed_routes |= {Route.USERS, Route.CONFIGURATION, Route.ACTIVITY}
    for route in Route:
        await user.open(route)
        await user.should_see('Cerrar sesión')
        assert {item.text for item in user.find(NavButton).elements} == allowed_menus
        links = {button.props['href'] for button in user.find(Button).elements if 'href' in button.props}
        assert links <= {str(item) for item in allowed_routes}
        if role in ('gerente', 'cajero'):
            for control in ('Encender', 'Apagar', 'Volver a automático', 'En revisión', 'Marcar resuelta',
                            'Añadir usuario', 'Guardar configuración', 'Actividad reciente', 'Reponer',
                            'Simular robo'):
                await user.should_not_see(control)
        if role in ('gerente', 'seguridad'):
            await user.should_not_see('Cobrar')
        if role != 'admin':
            await user.should_not_see(ActivityTable)
            for control in ('Añadir usuario', 'Guardar configuración', 'Gestionar usuarios', 'Ver todos los registros'):
                await user.should_not_see(control)
        if route not in allowed_routes:
            await user.should_see('Tu cuenta')  # redirección al dashboard autorizado
        if route is Route.HISTORY:
            await user.should_see('Últimas lecturas del periodo')
        if route is Route.SUPERVISION and role in ('seguridad', 'admin'):
            await user.should_see(marker='actuator-ventilador-tienda')
            await user.should_see(marker='simulate-theft-arco-salida')
        if route is Route.INVENTORY and route in allowed_routes:
            await user.should_see(marker='product-prd-leche')
            if role == 'admin':
                await user.should_see(marker='restock-prd-leche')
        if route is Route.CHECKOUT and route in allowed_routes:
            await user.should_see(marker='checkout-charge')
        if route is Route.ACTIVITY and role == 'admin':
            await user.should_see(marker='activity-category')
        await user.should_not_see('Sprint 4')


async def test_registros_filtran_categoria_y_dashboard_muestra_actividad_y_conectados(
    user: User, repositories: Repositories, clock: FixedClock,
) -> None:
    await enter(user, 'admin')
    await user.should_see('Actividad reciente')
    connected = next(card for card in user.find(MetricCard).elements
                     if any(getattr(item, 'text', '') == 'Conectados' for item in card.descendants()))
    assert connected.value.text == '2'
    await user.should_see('Inicio de sesión')
    await user.open('/registros')
    for text in ('Fecha', 'Usuario', 'Acción', 'Categoría', '14/10/2026 14:30', 'Ana López'):
        await user.should_see(text)
    seleccionar(user, 'activity-category', 'actuador')
    await user.should_see('Todavía no hay actividad registrada.')
    await user.should_not_see('Inicio de sesión')
    repositories.logs.append(LogEntry(clock.now(), 'Ana López', 'Prueba del filtro', LogCategory.ACTUATOR))
    seleccionar(user, 'activity-category', '')
    await user.should_see('Prueba del filtro')
    seleccionar(user, 'activity-category', 'sesion')
    await user.should_see('Inicio de sesión')
    await user.should_not_see('Prueba del filtro')


async def test_cerrar_ventana_registra_salida(data_dir: Path, repositories: Repositories) -> None:
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'gerente')
    assert any(entry.actor == 'Marta García' and entry.action == 'Cierre de sesión'
               for entry in repositories.logs.list_all())
    current = repositories.users.get('usr-marta')
    assert current is not None and not current.connected


@pytest.mark.parametrize('file', ['historicos.json', 'registros.json'])
@pytest.mark.parametrize('document', ['{incompleto', '{"lecturas": 3, "registros": 3}', '{}'])
async def test_datos_iniciales_ausentes_o_danados_no_rompen_paginas_y_se_recuperan(
    user: User, data_dir: Path, file: str, document: str,
) -> None:
    await enter(user, 'admin')
    path = data_dir / file
    original = path.read_bytes()
    path.write_text(document, encoding='utf-8')
    page_type = HistoryPage if file == 'historicos.json' else ActivityLogPage
    pages: list[Any] = []
    render = page_type.render

    def capturar(page: Any) -> None:
        pages.append(page)
        render(page)

    with patch.object(page_type, 'render', capturar):
        await user.open('/historicos' if file == 'historicos.json' else '/registros')
    await user.should_see('Cerrar sesión')
    path.write_bytes(original)
    page = pages[0]
    (page._snapshot if file == 'historicos.json' else page._entries).poll()
    await user.should_see('Máximo:' if file == 'historicos.json' else 'Inicio de sesión')


async def test_historicos_lecturas_no_finitas_y_temperaturas_negativas(
    user: User, repositories: Repositories, clock: FixedClock,
) -> None:
    repositories.readings.add(Reading(Metric.TEMPERATURE, clock.now(), float('inf')))
    repositories.readings.add(Reading(Metric.TEMPERATURE, clock.now(), -5))
    await enter(user, 'gerente')
    await user.open('/historicos')
    seleccionar(user, 'history-metric', 'temperatura')
    await user.should_see('Lecturas no finitas omitidas: 1.')
    await user.should_see('-5 °C')
    chart = next(iter(user.find(BarChart).elements))
    assert '-5 °C' in chart.props['aria-label'] and 'inf' not in chart.props['aria-label']
    assert all('nan' not in str(item.style) and 'inf' not in str(item.style) for item in chart.descendants())


@pytest.mark.parametrize('route', ['/historicos', '/registros', '/dashboard'])
async def test_refrescos_nuevos_conservan_seleccion_y_releen_json(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, repositories: Repositories, clock: FixedClock, route: str,
) -> None:
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '0.1')
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'admin')
        await user.open(route)
        if route == '/historicos':
            seleccionar(user, 'history-metric', 'humedad')
            yesterday = clock.today() - timedelta(days=1)
            seleccionar(user, 'history-day', yesterday.isoformat())
            repositories.readings.add(Reading(Metric.HUMIDITY, clock.now() - timedelta(days=1), 99))
            await user.should_see('Máximo: 99 %', retries=LOGIN_RETRIES)
            period = cast(ui.select, next(iter(user.find(marker='history-day').elements)))
            assert period.value == yesterday.isoformat()
            metric = cast(ui.select, next(iter(user.find(marker='history-metric').elements)))
            assert metric.value == 'humedad'
        else:
            if route == '/registros':
                seleccionar(user, 'activity-category', 'actuador')
            repositories.logs.append(LogEntry(clock.now(), 'Sistema', 'Actividad nueva', LogCategory.ACTUATOR))
            await user.should_see('Actividad nueva', retries=LOGIN_RETRIES)
            if route == '/registros':
                category = cast(ui.select, next(iter(user.find(marker='activity-category').elements)))
                assert category.value == 'actuador'
                await user.should_not_see('Inicio de sesión')


@pytest.mark.parametrize('change', ['rol', 'desactivar'])
async def test_registros_abiertos_pierden_acceso_al_revocar_permiso(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, repositories: Repositories, change: str,
) -> None:
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '0.1')
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'admin')
        await user.open('/registros')
        repositories.users.modify('usr-ana', lambda item: replace(item, role=Role.MANAGER) if change == 'rol'
                                  else replace(item, active=False))
        await user.should_see('Dashboard · Gerente' if change == 'rol' else 'Iniciar sesión', retries=LOGIN_RETRIES)
        await user.should_not_see(marker='activity-category')
        await user.should_not_see('Actualización del rol de Marta')


@pytest.mark.parametrize('width', [390, 1200])
def test_contrato_responsive_movil_y_escritorio(width: int) -> None:
    """Comprueba la adaptación declarada sin simular una medición de píxeles del navegador."""
    assert 'min-w-0' in Theme.CONTENT and 'min-w-0' in Theme.PANEL
    assert 'overflow-x-auto' in Theme.TABLE_WRAPPER and 'max-w-full' in Theme.TABLE_WRAPPER
    assert 'flex-wrap' in Theme.NAV and 'flex-wrap' in Theme.BUTTON_ROW
    assert 'minmax(0,1fr)' in Theme.BAR_ROW
    if width < 640:
        assert 'flex-col' in Theme.SHELL and 'w-full' in Theme.SIDEBAR
        assert 'grid-cols-1' in Theme.HISTORY_CONTROLS and 'grid-cols-1' in Theme.TWO_COLUMNS
    else:
        assert 'sm:flex-row' in Theme.SHELL and 'sm:w-[180px]' in Theme.SIDEBAR
        assert 'sm:grid-cols-2' in Theme.HISTORY_CONTROLS and 'md:grid-cols-2' in Theme.TWO_COLUMNS


@pytest.mark.parametrize('document', ['{incompleto', '{"usuarios": [{"id": 42}]}'])
async def test_cuentas_danadas_no_rompen_rutas_ni_autorizan_acceso(
    user: User, data_dir: Path, document: str,
) -> None:
    await enter(user, 'admin')
    path = data_dir / 'usuarios.json'
    original = path.read_bytes()
    try:
        path.write_text(document, encoding='utf-8')
        for route in Route:
            await user.open(route)
            await user.should_not_see('Cerrar sesión')
            await user.should_not_see('Actividad reciente')
            await user.should_see('Iniciar sesión')
    finally:
        path.write_bytes(original)
    await user.open('/dashboard')
    await user.should_see('Dashboard · Administración')


async def test_filtro_de_registros_revalida_permiso_antes_de_consultar(
    user: User, repositories: Repositories,
) -> None:
    await enter(user, 'admin')
    await user.open('/registros')
    repositories.users.modify('usr-ana', lambda item: replace(item, role=Role.MANAGER))
    seleccionar(user, 'activity-category', 'sesion')
    await user.should_see('Dashboard · Gerente')
    await user.should_not_see(marker='activity-category')
    await user.should_not_see('Inicio de sesión')


async def test_los_datos_en_vivo_crecen_en_historicos(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, clock: FixedClock,
) -> None:
    """Con la simulación en vivo, «Hoy» recibe la muestra de la hora en curso sin recargar."""
    monkeypatch.setenv('LUMINA_REFRESH_SECONDS', '0.1')
    monkeypatch.setenv('LUMINA_SIMULATION', 'true')
    clock.advance(timedelta(minutes=40))  # 15:10: los datos de ejemplo de hoy llegan hasta las 14:00
    async with user_simulation(main_file=MAIN_FILE) as user:
        await enter(user, 'gerente')
        await user.open('/historicos')
        charts = []
        for _ in range(LOGIN_RETRIES):
            charts = [chart for chart in user.find(BarChart).elements if '15:00 h' in chart.props['aria-label']]
            if charts:
                break
            await asyncio.sleep(0.1)  # el histórico se refresca solo, sin recargar la página
        assert charts, 'Históricos no muestra la muestra en vivo de las 15:00'
        latest = [item for item in Repositories.from_json_dir(data_dir).readings.list_all()
                  if item.day == clock.today() and item.metric is Metric.OCCUPANCY]
        assert max(item.timestamp for item in latest).hour == 15
