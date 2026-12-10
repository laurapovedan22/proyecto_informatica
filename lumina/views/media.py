"""Imágenes y vídeos de las cámaras, solo para quien puede verlos (revisión del 09/12/2026).

Hasta ahora ``capturas/`` y ``assets/`` se servían como ficheros estáticos: cualquiera que supiera la
dirección podía descargar con ``curl``, sin iniciar sesión, las imágenes en las que YOLO había visto a
alguien y las grabaciones de las cámaras. Ahora cada petición pasa por :class:`ProtectedMedia`, que
comprueba la sesión del navegador (la misma cookie que usan las páginas) y el permiso de supervisión,
igual que la pantalla de Supervisión:

- ``/capturas/<fichero>.jpg``: imágenes analizadas por YOLO (la carpeta ``capturas/`` de los datos).
- ``/assets/camaras/<fichero>``: grabaciones (o imágenes fijas) de las cámaras.

Sin sesión se responde 401; con una sesión sin ese permiso (gerencia, caja), 403; un nombre de fichero
que no es de la carpeta (``../usuarios.json``, por ejemplo) o que no existe, 404. Las respuestas no se
guardan en la caché del navegador, para que al cerrar la sesión no se puedan volver a ver.

Del resto de ``assets/`` solo son públicos los logotipos, que la pantalla de inicio de sesión muestra
antes de entrar; el modelo de YOLO (``assets/modelos``) ya no se sirve.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import ClassVar

from fastapi.responses import FileResponse, PlainTextResponse, Response
from nicegui import app

from ..models import Camera, Permission
from ..repositories import DataFormatError
from .context import ViewContext
from .theme import Theme

log = logging.getLogger(__name__)


class ProtectedMedia:
    """Rutas HTTP de las imágenes y los vídeos de las cámaras, con sesión y permiso obligatorios."""

    PERMISSION: ClassVar[Permission] = Permission.SUPERVISE
    """El de la pantalla de Supervisión, que es donde se ven las cámaras y las imágenes de las alertas."""
    PUBLIC_ASSETS: ClassVar[tuple[str, ...]] = ('logo.png', 'logo-icono.png')
    CAPTURE_NAME: ClassVar[re.Pattern[str]] = re.compile(r'[A-Za-z0-9_-]{1,80}\.jpg')
    CAMERA_EXTENSIONS: ClassVar[tuple[str, ...]] = (*Camera.VIDEO_EXTENSIONS, '.jpg', '.jpeg', '.png', '.webp')
    CAMERA_NAME: ClassVar[re.Pattern[str]] = re.compile(
        r'[A-Za-z0-9_-]{1,80}(?:' + '|'.join(re.escape(extension) for extension in CAMERA_EXTENSIONS) + ')',
        re.IGNORECASE,
    )
    HEADERS: ClassVar[dict[str, str]] = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}

    def __init__(self, context: ViewContext, assets_dir: Path, captures_dir: Path) -> None:
        self._context = context
        self._assets_dir = assets_dir
        self._cameras_dir = assets_dir / 'camaras'
        self._captures_dir = captures_dir

    def install(self) -> None:
        """Registra los logotipos públicos y las dos rutas protegidas."""
        for name in self.PUBLIC_ASSETS:
            logo = self._assets_dir / name
            if logo.is_file():
                app.add_static_file(local_file=logo, url_path=f'{Theme.ASSETS_URL}/{name}')
        app.add_api_route(
            f'{Theme.CAPTURES_URL}/{{name}}', self.capture, methods=['GET', 'HEAD'], include_in_schema=False,
        )
        app.add_api_route(
            f'{Theme.CAMERAS_URL}/{{name}}', self.camera, methods=['GET', 'HEAD'], include_in_schema=False,
        )

    async def capture(self, name: str) -> Response:
        """Imagen analizada por YOLO (``/capturas/<fichero>.jpg``)."""
        return self._serve(self._captures_dir, name, self.CAPTURE_NAME)

    async def camera(self, name: str) -> Response:
        """Grabación o imagen de una cámara (``/assets/camaras/<fichero>``)."""
        return self._serve(self._cameras_dir, name, self.CAMERA_NAME)

    def _serve(self, folder: Path, name: str, pattern: re.Pattern[str]) -> Response:
        refused = self._refusal()
        if refused is not None:
            return refused
        file = folder / name
        if not pattern.fullmatch(name) or not file.is_file():
            return PlainTextResponse('No existe.', status_code=404, headers=self.HEADERS)
        return FileResponse(file, headers=self.HEADERS)

    def _refusal(self) -> Response | None:
        """Respuesta de rechazo, o ``None`` si la sesión es de alguien con el permiso de supervisión."""
        try:
            user = self._context.session().current_user()
        except (DataFormatError, OSError) as error:
            log.warning('No se ha podido comprobar la sesión al pedir un fichero de las cámaras: %s', error)
            return PlainTextResponse('No se ha podido comprobar la sesión.', status_code=503, headers=self.HEADERS)
        if user is None:
            return PlainTextResponse('Inicia sesión para ver las cámaras.', status_code=401, headers=self.HEADERS)
        if not user.can(self.PERMISSION):
            return PlainTextResponse('Tu perfil no puede ver las cámaras.', status_code=403, headers=self.HEADERS)
        return None
