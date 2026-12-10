"""Aceptación y auditoría del Sprint 4: periodos, trazabilidad y permisos."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from test_sprint3 import changes
from test_vision import FakeDetector, quiet_almacen, vision

from lumina.controllers import (
    AuthController,
    AuthenticationError,
    FixedClock,
    PermissionDeniedError,
    Services,
    ValidationError,
)
from lumina.models import AlertStatus, LogCategory, LogEntry, Metric, Reading, Role, User
from lumina.repositories import DataFormatError, JsonFile, Repositories
from lumina.repositories.json_repositories import JsonLogRepository


@pytest.mark.parametrize('metric', list(Metric))
@pytest.mark.parametrize('days_ago', [0, 1])
def test_historicos_filtran_grafica_maximo_y_ultimas_lecturas(
    services: Services, repositories: Repositories, clock: FixedClock, manager: User, metric: Metric, days_ago: int,
) -> None:
    day = clock.today() - timedelta(days=days_ago)
    expected = sorted(
        (item for item in repositories.readings.list_all() if item.metric is metric and item.day == day),
        key=lambda item: item.timestamp,
    )
    series = services.history.series(metric, day, manager)
    assert list(series.readings) == expected
    assert series.peak == max(expected, key=lambda item: item.value)
    assert series.latest(3) == tuple(expected[-3:])
    assert all(item.day == day for item in series.latest(3))


def test_historicos_dias_disponibles_vacios_y_afluencia(
    services: Services, repositories: Repositories, clock: FixedClock, manager: User,
) -> None:
    now = clock.now()
    # Dos máximos empatados, en horas distintas; también una muestra fuera del periodo.
    for hour in (15, 16):
        repositories.readings.add(Reading(Metric.OCCUPANCY, now.replace(hour=hour), 999))
    repositories.readings.add(Reading(Metric.OCCUPANCY, now - timedelta(days=5), 2000))
    snapshot = services.history.snapshot(Metric.TEMPERATURE, clock.today(), manager)
    assert snapshot.crowd[0].peak_hours == (15, 16)
    assert all(item.day == clock.today() for item in snapshot.crowd)
    assert now.date() - timedelta(days=5) in snapshot.days
    empty = services.history.series(Metric.HUMIDITY, clock.today() + timedelta(days=1), manager)
    assert empty.peak is None and empty.latest(3) == () and empty.latest(0) == ()
    assert empty.peak_hours == () and empty.scale_max == 1


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_historicos_omiten_no_finitos_sin_contaminar_estadisticas(
    services: Services, repositories: Repositories, clock: FixedClock, manager: User, value: float,
) -> None:
    before = services.history.series(Metric.OCCUPANCY, clock.today(), manager)
    repositories.readings.add(Reading(Metric.OCCUPANCY, clock.now(), value))
    after = services.history.series(Metric.OCCUPANCY, clock.today(), manager)
    assert after.readings == before.readings and after.peak == before.peak
    assert after.omitted == 1


@pytest.mark.parametrize('role', list(Role))
def test_todos_los_perfiles_consultan_historicos(
    services: Services, repositories: Repositories, clock: FixedClock, role: Role,
) -> None:
    actor = next(user for user in repositories.users.list_all() if user.role is role)
    assert services.history.series(Metric.PARKING, clock.today(), actor).readings


@pytest.mark.parametrize('state', ['desactivada', 'sin_perfil', 'eliminada'])
def test_consultas_revalidan_cuenta_vigente(
    services: Services, repositories: Repositories, clock: FixedClock, admin: User, state: str,
) -> None:
    if state == 'eliminada':
        repositories.users.delete(admin.id)
    else:
        repositories.users.modify(admin.id, lambda item: replace(item, active=False) if state == 'desactivada'
                                  else replace(item, role=None))
    with pytest.raises(PermissionDeniedError):
        services.history.series(Metric.OCCUPANCY, clock.today(), admin)
    with pytest.raises(PermissionDeniedError):
        services.activity.recent(admin)


@pytest.mark.parametrize('role', [Role.MANAGER, Role.SECURITY])
def test_solo_administracion_consulta_registros_incluso_tras_cambio_de_rol(
    services: Services, repositories: Repositories, admin: User, role: Role,
) -> None:
    actor = next(user for user in repositories.users.list_all() if user.role is role)
    with pytest.raises(PermissionDeniedError):
        services.activity.recent(actor)
    repositories.users.modify(admin.id, lambda item: replace(item, role=role))
    with pytest.raises(PermissionDeniedError):
        services.activity.recent(admin)


def ejecutar_accion(services: Services, actor: User, action: str) -> None:
    """Operaciones existentes que deben dejar rastro sin guardar secretos."""
    if action == 'inicio':
        services.auth.login('marta.garcia@lumina.es', 'gerente123')
    elif action == 'cierre':
        services.auth.logout(actor.id)
    elif action == 'ventana':
        services.auth.login('marta.garcia@lumina.es', 'gerente123')
        services.auth.close_sessions()
    elif action == 'solicitud':
        services.auth.register('Lucía Pérez', 'lucia@lumina.es', 'secreta1', 'secreta1')
    elif action == 'alta':
        services.users.create('Pedro Gil', 'pedro@lumina.es', Role.SECURITY, actor)
    elif action == 'edicion':
        services.users.update_account('usr-marta', 'Marta Editada', 'marta@lumina.es', actor)
    elif action == 'rol':
        services.users.change_role('usr-marta', Role.SECURITY, actor)
    elif action == 'estado':
        services.users.set_active('usr-marta', False, actor)
    elif action == 'perfil':
        services.users.update_profile(actor.id, 'Ana Editada', actor.email, actor)
    elif action == 'clave':
        services.users.change_password(actor.id, 'admin123', 'nueva123', 'nueva123', actor)
    elif action == 'intento':
        with pytest.raises(AuthenticationError):
            services.auth.login('marta.garcia@lumina.es', 'erronea99')
    elif action == 'desbloqueo':
        for _ in range(AuthController.MAX_FAILED_ATTEMPTS):
            with pytest.raises(AuthenticationError):
                services.auth.login('marta.garcia@lumina.es', 'erronea99')
        services.users.unlock('usr-marta', actor)
    elif action == 'actuador':
        services.supervision.set_actuator('ventilador-tienda', False, actor)
    elif action == 'automatico':
        services.supervision.set_automatic('ventilador-tienda', actor)
    elif action == 'alerta':
        services.supervision.update_alert('alr-0002', AlertStatus.IN_REVIEW, actor)
    elif action == 'configuracion':
        services.configuration.update(replace(changes(services), max_occupancy=180), actor)
    else:
        raise AssertionError(action)


ACCIONES = ['inicio', 'cierre', 'ventana', 'solicitud', 'alta', 'edicion', 'rol', 'estado', 'perfil', 'clave',
            'intento', 'desbloqueo', 'actuador', 'automatico', 'alerta', 'configuracion']


@pytest.mark.parametrize('action', ACCIONES)
def test_cada_operacion_confirmada_registra_fecha_usuario_accion_y_categoria(
    services: Services, repositories: Repositories, clock: FixedClock, admin: User, action: str,
) -> None:
    before = len(repositories.logs.list_all())
    ejecutar_accion(services, admin, action)
    entries = repositories.logs.list_all()[before:]
    assert entries
    assert all(entry.timestamp == clock.now() and entry.actor and entry.action for entry in entries)
    text = repr(entries)
    secrets = ('admin123', 'gerente123', 'nueva123', 'secreta1', 'erronea99', 'pbkdf2')
    assert not any(secret in text for secret in secrets)
    if action == 'ventana':
        assert any(entry.action == 'Cierre de sesión' and entry.actor == 'Marta García' for entry in entries)
        assert not services.users.get('usr-marta').connected


@pytest.mark.parametrize('action', ACCIONES)
@pytest.mark.parametrize('failure', [OSError, ValueError, RuntimeError])
def test_fallar_el_registro_no_invalida_ninguna_accion_principal(
    services: Services, repositories: Repositories, admin: User, monkeypatch: pytest.MonkeyPatch,
    action: str, failure: type[Exception],
) -> None:
    before = repositories.logs.list_all()

    def fallar(entry: LogEntry) -> None:
        raise failure('Registro no disponible')

    monkeypatch.setattr(repositories.logs, 'append', fallar)
    ejecutar_accion(services, admin, action)
    assert repositories.logs.list_all() == before
    if action == 'actuador':
        fan = repositories.actuators.get('ventilador-tienda')
        assert fan is not None and not fan.is_on
    if action == 'configuracion':
        assert services.configuration.current().max_occupancy == 180
    if action == 'intento':
        assert services.users.get('usr-marta').failed_attempts == 1
    if action == 'desbloqueo':
        assert not services.users.get('usr-marta').locked


def test_intentos_fallidos_bloqueo_y_desbloqueo_quedan_registrados_sin_desbordar(
    services: Services, repositories: Repositories, admin: User,
) -> None:
    """Solo se anotan los intentos contados: los de una cuenta bloqueada o un correo inexistente, no."""
    before = len(repositories.logs.list_all())
    for _ in range(AuthController.MAX_FAILED_ATTEMPTS + 2):
        with pytest.raises(AuthenticationError):
            services.auth.login('marta.garcia@lumina.es', 'incorrecta')
    for _ in range(3):
        with pytest.raises(AuthenticationError):
            services.auth.login('nadie@lumina.es', 'incorrecta')
    services.users.unlock('usr-marta', admin)
    entries = [(item.actor, item.action, item.category) for item in repositories.logs.list_all()[before:]]
    assert entries == [
        ('Marta García', 'Contraseña incorrecta (1 de 3)', LogCategory.SESSION),
        ('Marta García', 'Contraseña incorrecta (2 de 3)', LogCategory.SESSION),
        ('Marta García', 'Cuenta bloqueada tras 3 contraseñas incorrectas seguidas', LogCategory.SESSION),
        ('Ana López', 'Desbloqueo de cuenta: Marta García', LogCategory.USERS),
    ]


def test_reglas_registran_alertas_y_actuadores_como_sistema_sin_duplicados(
    services: Services, repositories: Repositories, admin: User,
) -> None:
    services.supervision.set_automatic('ventilador-tienda', admin)
    repositories.sensors.modify('temp-tienda', lambda item: replace(item, value=40))
    before = len(repositories.logs.list_all())
    result = services.rules.evaluate()
    entries = repositories.logs.list_all()[before:]
    assert len(entries) == len(result.alerts_created) + len(result.actuators_changed)
    assert {entry.category for entry in entries} == {LogCategory.ACTUATOR, LogCategory.ALERT}
    assert all(entry.actor == 'Sistema' for entry in entries)
    services.rules.evaluate()
    assert repositories.logs.list_all()[before:] == entries


def test_alerta_de_camara_yolo_queda_en_registros_como_sistema(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    """Integración del análisis de imagen del Sprint 3 (18/11/2026) con el registro de actividad."""
    quiet_almacen(repositories)
    vision(repositories, clock, FakeDetector({'cam-almacen': 2})).step()
    before = len(repositories.logs.list_all())
    result = services.rules.evaluate()
    [alert] = result.alerts_created
    entries = repositories.logs.list_all()[before:]
    assert [(entry.actor, entry.category, entry.timestamp) for entry in entries] == (
        [('Sistema', LogCategory.ALERT, clock.now())] + [('Sistema', LogCategory.ACTUATOR, clock.now())] * 2
    )
    assert entries[0].action == f'Creación de alerta {alert.id}: {alert.description}'
    assert 'por YOLO' in entries[0].action
    assert {entry.action for entry in entries[1:]} == {
        'LED de aviso: encendido, modo automático', 'Alarma digital: encendido, modo automático',
    }
    services.rules.evaluate()  # sigue viendo a las personas: ni otra alerta ni otra entrada
    assert repositories.logs.list_all()[before:] == entries


def test_reglas_y_accion_manual_siguen_funcionando_con_registro_corrupto(
    services: Services, repositories: Repositories, admin: User, data_dir: Path,
) -> None:
    path = data_dir / 'registros.json'
    services.activity.recent(admin)  # carga la caché; escribir debe exigir el contenido actual
    path.write_text('{registro incompleto', encoding='utf-8')
    services.supervision.set_automatic('ventilador-tienda', admin)
    repositories.sensors.modify('temp-tienda', lambda item: replace(item, value=40))
    result = services.rules.evaluate()
    assert result.alerts_created and result.actuators_changed
    assert path.read_text(encoding='utf-8') == '{registro incompleto'


def test_operaciones_rechazadas_y_sin_cambios_no_generan_falsos_registros(
    services: Services, repositories: Repositories, manager: User, admin: User,
) -> None:
    before = repositories.logs.list_all()
    with pytest.raises(PermissionDeniedError):
        services.supervision.set_actuator('ventilador-tienda', False, manager)
    with pytest.raises(ValidationError):
        services.users.update_account('usr-marta', '', 'invalido', admin)
    services.users.change_role(manager.id, Role.MANAGER, admin)
    services.users.set_active(manager.id, True, admin)
    services.users.unlock(manager.id, admin)  # no estaba bloqueada
    services.users.update_profile(manager.id, manager.name, manager.email, manager)
    assert repositories.logs.list_all() == before


def test_registro_concurrente_entre_repositorios_no_pierde_entradas(data_dir: Path, clock: FixedClock) -> None:
    path = data_dir / 'registros.json'
    JsonFile(path).write({'registros': []})

    def guardar(index: int) -> None:
        repository = JsonLogRepository(JsonFile(path))
        repository.append(LogEntry(clock.now(), 'Sistema', f'Acción {index}'))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(guardar, range(100)))
    entries = JsonLogRepository(JsonFile(path)).list_all()
    assert len(entries) == 100
    assert {entry.action for entry in entries} == {f'Acción {index}' for index in range(100)}


def test_registro_retiene_mil_mas_recientes_y_ordena_empates(data_dir: Path, clock: FixedClock) -> None:
    path = data_dir / 'registros.json'
    # Orden deliberadamente inverso; el límite se aplica por fecha, no por posición del JSON.
    raw: dict[str, Any] = {'registros': [
        {'fecha_hora': (clock.now() - timedelta(seconds=i)).isoformat(), 'usuario': 'Sistema',
         'accion': str(i), 'categoria': 'sistema'} for i in range(1005)
    ]}
    path.write_text(json.dumps(raw), encoding='utf-8')
    repository = JsonLogRepository(JsonFile(path), max_entries=5000)
    repository.append(LogEntry(clock.now(), 'Sistema', 'Empate nuevo'))
    entries = repository.recent()
    assert len(entries) == 1000 and entries[0].action == 'Empate nuevo'
    assert entries[1].action == '0' and entries[-1].action == '998'
    repository.append(LogEntry(clock.now() - timedelta(days=10), 'Sistema', 'Muy antigua'))
    assert len(repository.list_all()) == 1000
    assert not any(entry.action == 'Muy antigua' for entry in repository.list_all())


def test_registro_ausente_se_crea_y_malformado_no_se_pisa(data_dir: Path, clock: FixedClock) -> None:
    path = data_dir / 'registros.json'
    path.unlink()
    repository = JsonLogRepository(JsonFile(path))
    assert repository.list_all() == []
    repository.append(LogEntry(clock.now(), 'Sistema', 'Primera acción'))
    path.write_text('{"registros": [{"usuario": 5}]}', encoding='utf-8')
    before = path.read_bytes()
    with pytest.raises(DataFormatError):
        repository.append(LogEntry(clock.now(), 'Sistema', 'Segunda acción'))
    assert path.read_bytes() == before


def test_historico_con_numero_desbordado_se_rechaza_con_error_de_datos(
    services: Services, data_dir: Path, clock: FixedClock, manager: User,
) -> None:
    document = {'lecturas': [{'variable': 'aforo', 'fecha_hora': clock.now().isoformat(), 'valor': 10 ** 500}]}
    (data_dir / 'historicos.json').write_text(json.dumps(document), encoding='utf-8')
    with pytest.raises(DataFormatError, match='rango numérico'):
        services.history.series(Metric.OCCUPANCY, clock.today(), manager)


@pytest.mark.parametrize('role', list(Role))
@pytest.mark.parametrize(
    'action', ['alta', 'edicion', 'rol', 'estado', 'actuador', 'automatico', 'alerta', 'configuracion'],
)
def test_matriz_de_controles_autorizados_en_controlador(
    services: Services, repositories: Repositories, data_dir: Path, role: Role, action: str,
) -> None:
    actor = next(user for user in repositories.users.list_all() if user.role is role)
    allowed = role in (Role.ADMIN, Role.SUPERADMIN) or (
        role is Role.SECURITY and action in ('actuador', 'automatico', 'alerta')
    )
    if allowed:
        ejecutar_accion(services, actor, action)
    else:
        before = {path.name: path.read_bytes() for path in data_dir.glob('*.json')}
        with pytest.raises(PermissionDeniedError):
            ejecutar_accion(services, actor, action)
        assert {path.name: path.read_bytes() for path in data_dir.glob('*.json')} == before


@pytest.mark.parametrize(
    'action', ['alta', 'edicion', 'rol', 'estado', 'actuador', 'automatico', 'alerta', 'configuracion'],
)
def test_registro_usa_nombre_vigente_del_responsable(
    services: Services, repositories: Repositories, admin: User, action: str,
) -> None:
    repositories.users.modify(admin.id, lambda item: replace(item, name='Ana López Actualizada'))
    before = len(repositories.logs.list_all())
    ejecutar_accion(services, admin, action)
    entries = repositories.logs.list_all()[before:]
    assert any(item.actor == 'Ana López Actualizada' for item in entries)
    assert all(item.actor in ('Ana López Actualizada', 'Sistema') for item in entries)


def test_registro_concurrente_al_rotar_conserva_todas_las_entradas_nuevas(data_dir: Path, clock: FixedClock) -> None:
    path = data_dir / 'registros.json'
    raw = {'registros': [
        {'fecha_hora': (clock.now() - timedelta(days=1)).isoformat(), 'usuario': 'Sistema',
         'accion': f'Antigua {i}', 'categoria': 'sistema'} for i in range(950)
    ]}
    path.write_text(json.dumps(raw), encoding='utf-8')

    def guardar(index: int) -> None:
        JsonLogRepository(JsonFile(path)).append(LogEntry(clock.now(), 'Sistema', f'Nueva {index}'))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(guardar, range(100)))
    entries = JsonLogRepository(JsonFile(path)).list_all()
    assert len(entries) == 1000
    assert {item.action for item in entries if item.action.startswith('Nueva')} == {f'Nueva {i}' for i in range(100)}


def test_sesion_rechaza_cuentas_corruptas_sin_autorizar_con_cache(
    services: Services, data_dir: Path, admin: User,
) -> None:
    assert services.auth.session_user(admin.id) is not None
    path = data_dir / 'usuarios.json'
    path.write_text('{incompleto', encoding='utf-8')
    with pytest.raises(DataFormatError):
        services.auth.session_user(admin.id)
    assert path.read_text(encoding='utf-8') == '{incompleto'
