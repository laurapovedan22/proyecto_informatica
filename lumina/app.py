"""Raíz de composición: crea el Modelo, los Controladores y la Vista y arranca NiceGUI."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

from nicegui import app, ui
from nicegui.timer import Timer

from .controllers import RulesResult, Services
from .controllers.yolo import VideoFrameReader, person_detector
from .repositories import DataFiles, Repositories
from .settings import APP_NAME, DOWNLOADS_DIR, FROZEN, AppSettings
from .views import Router, Theme, ViewContext
from .views.components import Box, Button, Heading, Text
from .views.media import ProtectedMedia
from .views.pages import PROTECTED_PAGES, PUBLIC_PAGES
from .views.routes import Route
from .views.updates import LiveUpdates

log = logging.getLogger(__name__)


class BackgroundCycle:
    """Tarea periódica del servidor: se ejecuta en un hilo, nunca se solapa y al cerrar se espera.

    Así una escritura en disco no bloquea el bucle de eventos de la interfaz, y un fallo en un ciclo
    solo se registra: el siguiente lo vuelve a intentar.
    """

    def __init__(self, name: str, job: Callable[[], object]) -> None:
        self._name = name
        self._job = job
        self._timer: Timer | None = None
        self._task: asyncio.Task[object] | None = None
        self._closing = False

    @property
    def started(self) -> bool:
        return self._timer is not None

    def start(self, interval: float, *, immediate: bool = False) -> None:
        """Programa el ciclo cada ``interval`` segundos (una sola vez, aunque se llame de nuevo)."""
        if self._timer is None:
            self._timer = app.timer(interval, self.run, immediate=immediate)
            app.on_shutdown(self.stop)

    async def run(self) -> None:
        if self._closing or self._task is not None:
            return
        task = asyncio.create_task(asyncio.to_thread(self._job))
        self._task = task
        try:
            await asyncio.shield(task)
        except Exception:
            log.exception('No se ha podido completar el ciclo de %s', self._name)
        finally:
            if task.done():
                self._task = None

    async def stop(self) -> None:
        """Impide nuevos ciclos y espera al que esté en curso antes de cerrar el servidor."""
        self._closing = True
        if self._timer is not None:
            self._timer.cancel()
        if self._task is not None:
            try:
                await asyncio.shield(self._task)
            except Exception:
                log.exception('No se ha podido completar el último ciclo de %s', self._name)


class LuminaApp:
    """Aplicación Lumina.

    ``services`` permite inyectar otros controladores (por ejemplo, con repositorios de
    base de datos en la fase 2 o con un reloj fijo en los tests).
    """

    WINDOW_SIZE: ClassVar[tuple[int, int]] = (1200, 760)
    WINDOW_MIN_SIZE: ClassVar[tuple[int, int]] = (390, 520)
    WINDOW_TEXTS: ClassVar[dict[str, str]] = {
        'global.quitConfirmation': '¿Seguro que quieres salir?',
        'global.ok': 'Aceptar',
        'global.quit': 'Salir',
        'global.cancel': 'Cancelar',
        'global.saveFile': 'Guardar archivo',
        'cocoa.menu.about': 'Acerca de',
        'cocoa.menu.services': 'Servicios',
        'cocoa.menu.view': 'Visualización',
        'cocoa.menu.edit': 'Edición',
        'cocoa.menu.hide': 'Ocultar',
        'cocoa.menu.hideOthers': 'Ocultar otros',
        'cocoa.menu.showAll': 'Mostrar todo',
        'cocoa.menu.quit': 'Salir de',
        'cocoa.menu.fullscreen': 'Pantalla completa',
        'cocoa.menu.cut': 'Cortar',
        'cocoa.menu.copy': 'Copiar',
        'cocoa.menu.paste': 'Pegar',
        'cocoa.menu.selectAll': 'Seleccionar todo',
        'windows.fileFilter.allFiles': 'Todos los archivos',
        'windows.fileFilter.otherFiles': 'Otros tipos de archivo',
        'linux.openFile': 'Abrir archivo',
        'linux.openFiles': 'Abrir archivos',
        'linux.openFolder': 'Abrir carpeta',
    }
    """Textos de la ventana y del menú de la aplicación (pywebview los trae en inglés)."""

    def __init__(self, settings: AppSettings, *, services: Services | None = None) -> None:
        self._rules_timer: Timer | None = None
        self._rules_task: asyncio.Task[RulesResult] | None = None
        self._closing_rules = False
        self._settings = settings
        self._services = services or Services.create(
            Repositories.from_json_dir(settings.data_dir),
            detector=person_detector(settings.yolo_model, DOWNLOADS_DIR),
            frames=VideoFrameReader(DOWNLOADS_DIR / 'videos', local_urls={Theme.ASSETS_URL: settings.assets_dir}),
        )
        self._updates = LiveUpdates()
        self._simulation = BackgroundCycle('simulación de sensores', self._live_cycle)
        self._store = BackgroundCycle('simulación de cajas', self._store_cycle)
        self._vision = BackgroundCycle('análisis de imagen', self._services.vision.step)

    @property
    def services(self) -> Services:
        return self._services

    @property
    def simulates(self) -> bool:
        """Datos en vivo: hace falta la simulación activada y un intervalo de refresco."""
        return self._settings.simulation and self._settings.refresh_seconds > 0

    def _live_cycle(self) -> None:
        """Lecturas nuevas de los sensores y muestra horaria del histórico con ellas."""
        self._services.simulation.step(self._settings.refresh_seconds)
        self._services.recorder.sample()

    def _store_cycle(self) -> None:
        """Clientes que pagan en las cajas, algún robo en la salida y las entregas del proveedor."""
        self._services.store.step(self._settings.refresh_seconds)

    @property
    def rules_seconds(self) -> float:
        """Intervalo de las reglas: ``refresh_seconds``, pero nunca más de un segundo (revisión del 09/12/2026)."""
        return min(self._settings.refresh_seconds, LiveUpdates.RULES_SECONDS)

    @property
    def analyzes(self) -> bool:
        """Análisis de imagen con YOLO: hace falta activarlo y un intervalo de refresco."""
        return self._settings.vision and self._settings.refresh_seconds > 0

    @property
    def reloads(self) -> bool:
        """Recarga en caliente activa (nunca en el ejecutable, que no tiene ficheros ``.py`` que vigilar)."""
        return self._settings.reload and not FROZEN

    def setup(self) -> None:
        """Registra recursos estáticos, colores y páginas."""
        if self._settings.refresh_seconds > 0 and self._rules_timer is None:
            # Cada segundo como mucho, para que una lectura nueva abra su alerta casi al instante.
            self._rules_timer = app.timer(self.rules_seconds, self._evaluate_rules, immediate=False)
            app.on_shutdown(self._stop_rules)
        Theme.install()
        context = ViewContext(self._services, self._settings, self._updates)
        captures = self._settings.data_dir / DataFiles.CAPTURES  # imágenes en las que YOLO ha visto personas
        captures.mkdir(parents=True, exist_ok=True)
        # Imágenes y vídeos de las cámaras: solo con una sesión que pueda supervisar (no como ficheros
        # estáticos, que cualquiera podía descargar con curl sin iniciar sesión). Los logotipos, públicos.
        ProtectedMedia(context, self._settings.assets_dir, captures).install()
        self._updates.connect(self._services)
        app.on_page_exception(self._error_page)
        router = Router(context)
        router.add_root()
        for public_page in PUBLIC_PAGES:
            router.add_public(public_page)
        for protected_page in PROTECTED_PAGES:
            router.add_protected(protected_page)
        if self.simulates:
            # Una primera lectura al arrancar: las pantallas ya abren con datos de ahora mismo.
            # Las reglas evalúan después esas lecturas como las de la maqueta física.
            self._simulation.start(self._settings.refresh_seconds, immediate=True)
            self._store.start(self._settings.refresh_seconds)
        if self.analyzes:
            self._vision.start(self._settings.refresh_seconds, immediate=True)

    async def _evaluate_rules(self) -> None:
        """Evalúa fuera del bucle de eventos; cualquier fallo del ciclo permite reintentarlo."""
        if self._closing_rules or self._rules_task is not None:
            return
        task = asyncio.create_task(asyncio.to_thread(self._services.rules.evaluate))
        self._rules_task = task
        try:
            await asyncio.shield(task)
        except Exception:
            log.exception('No se han podido evaluar las reglas de seguridad')
        finally:
            if task.done():
                self._rules_task = None

    async def _stop_rules(self) -> None:
        """Impide nuevos ciclos y espera la escritura en curso antes de cerrar el servidor."""
        self._closing_rules = True
        if self._rules_timer is not None:
            self._rules_timer.cancel()
        if self._rules_task is not None:
            try:
                await asyncio.shield(self._rules_task)
            except Exception:
                log.exception('No se ha podido completar el último ciclo de reglas')

    def run(self) -> None:
        """Configura la aplicación y la abre en una ventana de escritorio (o en el navegador)."""
        self.setup()
        settings = self._settings
        if settings.native:
            self._setup_window()
        ui.run(
            host=settings.host,
            port=settings.port,
            title=APP_NAME,
            favicon=self._favicon(),
            dark=settings.dark_mode,
            language='es',
            storage_secret=settings.storage_secret,
            reload=self.reloads,
            show=settings.open_browser,
            native=settings.native,
            window_size=self.WINDOW_SIZE if settings.native else None,
            **self._server_logging(),
        )

    @staticmethod
    def _server_logging() -> dict[str, Any]:
        """En el ejecutable, uvicorn deja sus mensajes en ``lumina.log`` (ver :mod:`lumina.launcher`)."""
        return {'log_config': None} if FROZEN else {}

    def _favicon(self) -> Path | None:
        """Icono de la página.

        En Windows, NiceGUI usa el favicon como icono de la ventana de escritorio y solo admite
        ``.ico``; sin él, la ventana muestra el icono del ejecutable.
        """
        if self._settings.native and sys.platform == 'win32':
            return None
        return self._settings.assets_dir / 'logo-icono.png'

    def _setup_window(self) -> None:
        """Ventana de escritorio (pywebview): texto seleccionable como en la web y menús en español."""
        app.native.window_args.update(min_size=self.WINDOW_MIN_SIZE, text_select=True)
        app.native.start_args['localization'] = dict(self.WINDOW_TEXTS)
        if not self.reloads:
            # Cerrar la ventana termina la aplicación y, con ella, las sesiones. Con la recarga en
            # caliente el servidor se reinicia a menudo sin que nadie salga, así que no se hace.
            app.on_shutdown(self._services.auth.close_sessions)

    @staticmethod
    def _error_page(error: Exception) -> None:
        """Página amable cuando falla la construcción de una pantalla (p. ej. un JSON mal formado)."""
        log.exception('Error al construir la página', exc_info=error)
        Theme.apply_to_page()
        with Box('w-full max-w-[560px] mx-auto px-6 py-12'):
            Heading('No se ha podido mostrar la página')
            Text('Se ha producido un error al cargar los datos:', tag='p', classes=f'{Theme.MUTED} mb-3')
            Text(str(error), tag='p', classes=f'font-mono text-sm rounded px-3 py-2 mb-5 {Theme.CODE}')
            Button('Volver al inicio', href=Route.ROOT)
