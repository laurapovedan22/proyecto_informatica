"""Aplicación de escritorio: configuración, lanzador y datos iniciales del ejecutable."""

from __future__ import annotations

import filecmp
import json
import multiprocessing
import subprocess
import sys
from pathlib import Path

import pytest

from lumina.launcher import AlreadyRunningError, DataFolder, InstanceLock, Launcher
from lumina.models import Role
from lumina.repositories import Repositories
from lumina.settings import LOCAL_DATA_DIR, SAMPLE_DATA_DIR, AppSettings, user_data_root

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEVELOPMENT_SECRET = AppSettings().storage_secret


@pytest.fixture(autouse=True)
def isolated_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Carpeta personal temporal: el lanzador guarda ahí las sesiones (nunca en la del usuario real)."""
    home = tmp_path / 'home'
    monkeypatch.setenv('HOME', str(home))  # macOS y Linux
    monkeypatch.setenv('USERPROFILE', str(home))  # Windows
    monkeypatch.delenv('APPDATA', raising=False)  # que todo cuelgue de la carpeta personal temporal
    monkeypatch.delenv('XDG_DATA_HOME', raising=False)
    return home


# --- Configuración ----------------------------------------------------------------------------


def test_lumina_opens_in_a_desktop_window_by_default() -> None:
    settings = AppSettings.from_env({})
    assert settings.native
    assert settings.port is None  # NiceGUI busca un puerto libre
    assert not settings.reload


def test_browser_mode_and_port_can_be_chosen() -> None:
    settings = AppSettings.from_env({'LUMINA_NATIVE': 'false', 'LUMINA_PORT': '9000'})
    assert (settings.native, settings.port) == (False, 9000)
    with pytest.raises(ValueError, match='LUMINA_PORT'):
        AppSettings.from_env({'LUMINA_PORT': 'ochenta'})


@pytest.mark.parametrize(
    ('platform', 'environ', 'expected'),
    [
        ('darwin', {}, '~/Library/Application Support/Lumina Sprint 4'),
        ('win32', {'APPDATA': '/perfiles/ana/AppData/Roaming'}, '/perfiles/ana/AppData/Roaming/Lumina Sprint 4'),
        ('linux', {'XDG_DATA_HOME': '/datos'}, '/datos/lumina-sprint-4'),
        ('linux', {}, '~/.local/share/lumina-sprint-4'),
    ],
)
def test_user_data_folder_follows_each_system(platform: str, environ: dict[str, str], expected: str) -> None:
    assert user_data_root(environ, platform=platform) == Path(expected).expanduser()


# --- Datos iniciales del ejecutable -----------------------------------------------------------


def sample_files() -> list[str]:
    return sorted(path.name for path in SAMPLE_DATA_DIR.glob('*.json'))


def test_a_new_data_folder_starts_with_the_sample_data(tmp_path: Path) -> None:
    folder = DataFolder(tmp_path / 'Lumina' / 'data')
    assert folder.fill_from(SAMPLE_DATA_DIR)
    assert sorted(path.name for path in folder.path.iterdir()) == sample_files()
    for name in sample_files():
        assert filecmp.cmp(folder.path / name, SAMPLE_DATA_DIR / name, shallow=False)


def test_a_folder_with_only_hidden_files_counts_as_empty(tmp_path: Path) -> None:
    folder = tmp_path / 'datos'
    folder.mkdir()
    (folder / '.DS_Store').write_bytes(b'')
    assert DataFolder(folder).fill_from(SAMPLE_DATA_DIR)
    assert (folder / 'usuarios.json').is_file()


def test_existing_data_is_never_overwritten(tmp_path: Path) -> None:
    folder = tmp_path / 'datos'
    folder.mkdir()
    users = folder / 'usuarios.json'
    users.write_text('{"usuarios": []}', encoding='utf-8')
    assert not DataFolder(folder).fill_from(SAMPLE_DATA_DIR)
    assert [path.name for path in folder.iterdir()] == ['usuarios.json']
    assert users.read_text(encoding='utf-8') == '{"usuarios": []}'


def test_an_interrupted_first_copy_is_completed(tmp_path: Path) -> None:
    folder = tmp_path / 'datos'
    folder.mkdir()
    (folder / DataFolder.MARKER).touch()  # la primera ejecución se cortó a medias
    already_copied = folder / 'actuadores.json'
    already_copied.write_text('{"actuadores": []}', encoding='utf-8')
    assert DataFolder(folder).fill_from(SAMPLE_DATA_DIR)
    assert sorted(path.name for path in folder.iterdir()) == sample_files()  # y ya sin la marca
    assert already_copied.read_text(encoding='utf-8') == '{"actuadores": []}'


def test_the_sample_folder_is_not_copied_onto_itself() -> None:
    assert not DataFolder(SAMPLE_DATA_DIR).fill_from(SAMPLE_DATA_DIR)


def test_running_from_the_code_works_on_a_copy_of_the_sample_data(tmp_path: Path) -> None:
    """Con los datos en vivo la aplicación escribe sin parar: ``data/`` debe quedar intacta."""
    assert AppSettings().data_dir == LOCAL_DATA_DIR != SAMPLE_DATA_DIR
    assert LOCAL_DATA_DIR.parent == PROJECT_ROOT
    assert 'datos-locales/' in (PROJECT_ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()
    copy = tmp_path / 'datos-locales'
    assert DataFolder(copy).fill_from(SAMPLE_DATA_DIR)  # la primera ejecución la rellena
    assert sorted(path.name for path in copy.glob('*.json')) == sample_files()


# --- Carpetas de datos de versiones anteriores ----------------------------------------------------

NEW_IN_FINAL = {
    'sensores.json': ('camaras', {'cam-cajas', 'cam-pasillos', 'cam-entrada'}),
    'actuadores.json': ('actuadores', {'alarma-arco'}),
    'usuarios.json': ('usuarios', {'usr-lucia'}),
}


def edit_json(path: Path, key: str, change: object) -> None:
    document = json.loads(path.read_text(encoding='utf-8'))
    document[key] = change(document[key]) if callable(change) else change
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding='utf-8')


def previous_version(tmp_path: Path) -> Path:
    """Carpeta de datos como la dejaba el ejecutable anterior: sin inventario, ventas, cámaras interiores…"""
    folder = tmp_path / 'datos'
    assert DataFolder(folder).fill_from(SAMPLE_DATA_DIR)
    for name in ('inventario.json', 'ventas.json'):
        (folder / name).unlink()
    for name, (key, ids) in NEW_IN_FINAL.items():
        edit_json(folder / name, key, lambda items, ids=ids: [item for item in items if item['id'] not in ids])
    return folder


def test_a_folder_of_a_previous_version_gets_the_new_features_once(tmp_path: Path) -> None:
    folder = previous_version(tmp_path)
    edit_json(folder / 'usuarios.json', 'usuarios',
              lambda items: [{**items[0], 'nombre': 'Elena N. (cambiado)'}, *items[1:]])
    alerts = (folder / 'alertas.json').read_bytes()
    samples = {path.name: path.read_bytes() for path in SAMPLE_DATA_DIR.glob('*.json')}
    data = DataFolder(folder)
    assert data.upgrade_from(SAMPLE_DATA_DIR) == 2 + 3 + 1 + 1  # 2 ficheros, 3 cámaras, la alarma y la cuenta
    assert (folder / DataFolder.VERSION_FILE).read_text(encoding='utf-8').strip() == DataFolder.VERSION
    for name in ('inventario.json', 'ventas.json'):
        assert filecmp.cmp(folder / name, SAMPLE_DATA_DIR / name, shallow=False)
    repositories = Repositories.from_json_dir(folder)
    assert {'cam-cajas', 'cam-pasillos', 'cam-entrada'} <= {item.id for item in repositories.cameras.list_all()}
    assert repositories.actuators.get('alarma-arco') is not None
    assert len(repositories.products.list_all()) == 15 and repositories.gates.get('arco-salida') is not None
    cashier = repositories.users.get('usr-lucia')
    assert cashier is not None and cashier.role is Role.CASHIER
    elena = repositories.users.get('usr-elena')
    assert elena is not None and elena.name == 'Elena N. (cambiado)'  # lo que ya había no se toca
    assert (folder / 'alertas.json').read_bytes() == alerts
    # una sola vez por versión: si después se borra la cuenta de cajero, no vuelve a aparecer
    edit_json(folder / 'usuarios.json', 'usuarios', lambda items: [item for item in items if item['id'] != 'usr-lucia'])
    assert data.upgrade_from(SAMPLE_DATA_DIR) == 0
    assert Repositories.from_json_dir(folder).users.get('usr-lucia') is None
    assert {path.name: path.read_bytes() for path in SAMPLE_DATA_DIR.glob('*.json')} == samples


def test_the_upgrade_never_duplicates_an_account_with_the_same_email(tmp_path: Path) -> None:
    folder = previous_version(tmp_path)
    edit_json(folder / 'usuarios.json', 'usuarios', lambda items: [
        *items, {**items[-1], 'id': 'usr-lucia-propia', 'nombre': 'Lucía P.', 'email': 'Lucia.Perez@lumina.es'},
    ])
    DataFolder(folder).upgrade_from(SAMPLE_DATA_DIR)
    users = Repositories.from_json_dir(folder).users.list_all()
    assert [item.id for item in users if item.email.casefold() == 'lucia.perez@lumina.es'] == ['usr-lucia-propia']


def test_a_damaged_file_is_left_alone_and_retried_next_time(tmp_path: Path) -> None:
    folder = previous_version(tmp_path)
    sensors = folder / 'sensores.json'
    sensors.write_text('{ roto', encoding='utf-8')
    data = DataFolder(folder)
    assert data.upgrade_from(SAMPLE_DATA_DIR) == 2 + 1 + 1  # todo menos las cámaras
    assert sensors.read_text(encoding='utf-8') == '{ roto'
    assert not (folder / DataFolder.VERSION_FILE).exists()
    sensors.write_bytes((SAMPLE_DATA_DIR / 'sensores.json').read_bytes())
    edit_json(sensors, 'camaras', lambda items: [item for item in items if item['id'] != 'cam-entrada'])
    assert data.upgrade_from(SAMPLE_DATA_DIR) == 1  # al arreglarlo, se completa en el siguiente arranque
    assert (folder / DataFolder.VERSION_FILE).is_file()


def test_sample_cameras_without_video_get_theirs_but_nothing_set_is_changed(tmp_path: Path) -> None:
    """Las carpetas del ejecutable del 31/10/2026 tenían las cámaras 1 y 2 sin vídeo (``url`` nula)."""
    folder = previous_version(tmp_path)
    edit_json(folder / 'sensores.json', 'camaras', lambda items: [
        {**item, 'url': None} if item['id'] == 'cam-almacen' else
        {**item, 'url': 'rtsp://camara-propia/parking'} if item['id'] == 'cam-parking' else item
        for item in items
    ])
    assert DataFolder(folder).upgrade_from(SAMPLE_DATA_DIR) == 2 + 3 + 1 + 1 + 1  # y el vídeo del almacén
    cameras = {item.id: item for item in Repositories.from_json_dir(folder).cameras.list_all()}
    assert cameras['cam-almacen'].stream_url == '/assets/camaras/tienda.webm'
    assert cameras['cam-parking'].stream_url == 'rtsp://camara-propia/parking'  # la que ya tenía se respeta
    assert cameras['cam-cajas'].view is not None

def test_a_folder_of_the_previous_final_version_stops_analyzing_the_parking(tmp_path: Path) -> None:
    """Revisión del 09/12/2026: en las carpetas del 02/12/2026 YOLO aún analizaba la cámara del parking."""
    folder = tmp_path / 'datos'
    assert DataFolder(folder).fill_from(SAMPLE_DATA_DIR)
    edit_json(folder / 'sensores.json', 'camaras', lambda items: [
        {key: value for key, value in item.items() if key != 'analisis_imagen'} for item in items
    ])
    (folder / DataFolder.VERSION_FILE).write_text('2026-12-02', encoding='utf-8')
    assert DataFolder(folder).upgrade_from(SAMPLE_DATA_DIR) == 1  # solo ese campo
    cameras = {item.id: item for item in Repositories.from_json_dir(folder).cameras.list_all()}
    assert not cameras['cam-parking'].image_analysis
    assert all(camera.image_analysis for camera_id, camera in cameras.items() if camera_id != 'cam-parking')


def test_a_new_folder_is_prepared_with_the_current_version(tmp_path: Path) -> None:
    folder = DataFolder(tmp_path / 'datos')
    folder.prepare_from(SAMPLE_DATA_DIR)
    assert sorted(path.name for path in folder.path.glob('*.json')) == sample_files()
    assert (folder.path / DataFolder.VERSION_FILE).read_text(encoding='utf-8').strip() == DataFolder.VERSION
    assert folder.upgrade_from(SAMPLE_DATA_DIR) == 0


# --- Una sola Lumina por carpeta de datos -----------------------------------------------------


def test_a_data_folder_can_only_be_locked_once(tmp_path: Path) -> None:
    first, second = InstanceLock(tmp_path), InstanceLock(tmp_path)
    assert first.acquire()
    assert not second.acquire()
    first.release()
    assert second.acquire()
    second.release()


def test_a_second_lumina_on_the_same_data_does_not_start(data_dir: Path) -> None:
    environ = {'LUMINA_DATA_DIR': str(data_dir)}
    running = Launcher(environ)
    running.prepare()
    open_session = Path(environ['NICEGUI_STORAGE_PATH']) / 'storage-user-abierta.json'
    open_session.write_text('{"user_id": "usr-ana"}', encoding='utf-8')
    try:
        with pytest.raises(AlreadyRunningError, match='ya está abierta'):
            Launcher({'LUMINA_DATA_DIR': str(data_dir)}).prepare()
        assert open_session.exists()  # no toca nada de la que está abierta
    finally:
        running.release()
    after_closing = Launcher({'LUMINA_DATA_DIR': str(data_dir)})
    after_closing.prepare()
    after_closing.release()


# --- Sesiones ---------------------------------------------------------------------------------


def test_desktop_sessions_last_one_run(data_dir: Path) -> None:
    environ = {'LUMINA_DATA_DIR': str(data_dir)}
    launcher = Launcher(environ)
    try:
        settings = launcher.prepare()
        storage = Path(environ['NICEGUI_STORAGE_PATH'])
        assert settings.native
        assert settings.storage_secret == environ['LUMINA_STORAGE_SECRET'] != DEVELOPMENT_SECRET
        assert len(settings.storage_secret) >= 32
        assert storage.is_dir() and not any(storage.iterdir())
        assert storage.is_relative_to(user_data_root())  # carpeta del usuario, no un /tmp compartido
        (storage / 'storage-user-antigua.json').write_text('{"user_id": "usr-ana"}', encoding='utf-8')
    finally:
        launcher.release()  # como si la ejecución hubiera terminado de golpe
    next_run = {'LUMINA_DATA_DIR': str(data_dir)}
    launcher = Launcher(next_run)
    try:
        assert launcher.prepare().storage_secret != settings.storage_secret  # las cookies de antes no valen
        assert next_run['NICEGUI_STORAGE_PATH'] == str(storage)
        assert not any(storage.iterdir())  # ni las sesiones que quedaron
    finally:
        launcher.release()


def test_auxiliary_processes_reuse_the_main_process_sessions(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    environ = {'LUMINA_DATA_DIR': str(data_dir)}
    main = Launcher(environ)
    try:
        settings = main.prepare()
        monkeypatch.setattr(multiprocessing.current_process(), 'name', 'SpawnProcess-1')
        inherited = dict(environ)  # el proceso hijo hereda el entorno del principal
        assert Launcher(inherited).prepare().storage_secret == settings.storage_secret  # sin bloquear nada
        assert inherited == environ
    finally:
        main.release()


def test_auxiliary_processes_never_create_a_session_folder(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Si un proceso auxiliar no heredase la carpeta, no debe crear otra que nadie borraría."""
    monkeypatch.setattr(multiprocessing.current_process(), 'name', 'SpawnProcess-1')
    environ = {'LUMINA_DATA_DIR': str(data_dir)}
    Launcher(environ).prepare()
    assert 'NICEGUI_STORAGE_PATH' not in environ


def test_an_explicit_secret_is_respected(data_dir: Path, tmp_path: Path) -> None:
    environ = {
        'LUMINA_DATA_DIR': str(data_dir),
        'LUMINA_STORAGE_SECRET': 'clave-propia',
        'NICEGUI_STORAGE_PATH': str(tmp_path / 'sesiones'),
    }
    launcher = Launcher(environ)
    try:
        assert launcher.prepare().storage_secret == 'clave-propia'
    finally:
        launcher.release()


def test_browser_mode_keeps_the_configured_sessions(data_dir: Path) -> None:
    environ = {'LUMINA_DATA_DIR': str(data_dir), 'LUMINA_NATIVE': 'false'}
    launcher = Launcher(environ)
    try:
        assert launcher.prepare().storage_secret == DEVELOPMENT_SECRET
    finally:
        launcher.release()
    assert 'LUMINA_STORAGE_SECRET' not in environ
    assert 'NICEGUI_STORAGE_PATH' not in environ


def test_the_launcher_runs_before_nicegui_is_imported() -> None:
    """NiceGUI lee ``NICEGUI_STORAGE_PATH`` al importarse: el lanzador debe ejecutarse antes."""
    code = 'import sys, lumina.launcher; sys.exit("nicegui" in sys.modules)'
    result = subprocess.run(
        [sys.executable, '-c', code], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr or 'lumina.launcher importa NiceGUI'
