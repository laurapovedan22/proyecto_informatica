"""Piezas reales del análisis de imagen: YOLO y fotogramas con OpenCV.

YOLO funciona de dos formas con el mismo modelo, YOLO26n:

- :class:`YoloPersonDetector`, con el paquete ``ultralytics`` (y PyTorch), al ejecutar desde el código.
- :class:`OnnxPersonDetector`, con el modelo exportado a ONNX (``assets/modelos/yolo26n.onnx``) y el
  módulo DNN de OpenCV, sin PyTorch. Es el del ejecutable, donde PyTorch pesaría cerca de 1 GB.

:func:`person_detector` elige el que se puede usar. Son las únicas piezas que importan esas
bibliotecas, y lo hacen la primera vez que se usan: sin ellas Lumina funciona igual, pero sin
análisis de imagen.
"""

from __future__ import annotations

import hashlib
import importlib.util
import logging
import os
import threading
from collections.abc import Mapping
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar
from urllib.parse import unquote, urlparse

import httpx

from ..models import Camera
from ..settings import DOWNLOADS_DIR, RESOURCES_DIR
from .vision import FrameReader, PersonBox, PersonDetector, VisionUnavailableError

if TYPE_CHECKING:
    from PIL.Image import Image

log = logging.getLogger(__name__)


class YoloPersonDetector(PersonDetector):
    """Personas (clase 0 de COCO) con un modelo YOLO preentrenado de ultralytics.

    ``model`` es el nombre de un modelo de ultralytics (``yolo26n.pt``, el más ligero), que se
    descarga la primera vez en ``folder``, o la ruta de un fichero ``.pt``. Se desactivan la
    telemetría, las comprobaciones de versión y las instalaciones automáticas de ultralytics.
    """

    PERSON_CLASS = 0
    CONFIDENCE = 0.5
    ENVIRONMENT: ClassVar[dict[str, str]] = {'YOLO_OFFLINE': '1', 'YOLO_VERBOSE': 'false', 'YOLO_AUTOINSTALL': 'false'}

    def __init__(
        self, model: str = 'yolo26n.pt', folder: Path = DOWNLOADS_DIR, *, confidence: float = CONFIDENCE,
    ) -> None:
        self._model_name = model
        self._folder = folder
        self._confidence = confidence
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        stem = Path(self._model_name).stem
        return f'YOLO{stem[4:]}' if stem.lower().startswith('yolo') else stem

    def prepare(self) -> None:
        self._load()

    def detect(self, image: Image) -> tuple[PersonBox, ...]:
        result = self._load().predict(image, classes=[self.PERSON_CLASS], conf=self._confidence, verbose=False)[0]
        boxes = zip(result.boxes.xyxyn.tolist(), result.boxes.conf.tolist(), strict=True)
        return tuple(
            PersonBox(float(left), float(top), float(right), float(bottom), float(confidence))
            for (left, top, right, bottom), confidence in boxes
        )

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                for variable, value in self.ENVIRONMENT.items():
                    os.environ.setdefault(variable, value)  # antes de importar ultralytics, que las lee al cargarse
                try:
                    from ultralytics import YOLO
                except ImportError as error:
                    message = 'falta el paquete ultralytics (pip install -r requirements.txt)'
                    raise VisionUnavailableError(message) from error
                path = Path(self._model_name).expanduser()
                if not path.is_file():
                    self._folder.mkdir(parents=True, exist_ok=True)
                    path = self._folder / path.name  # ultralytics lo descarga ahí si no está
                try:
                    self._model = YOLO(str(path))
                except Exception as error:  # descarga fallida, fichero dañado o modelo desconocido
                    raise VisionUnavailableError(f'no se ha podido cargar el modelo {path.name} ({error})') from error
            return self._model


ONNX_MODEL = RESOURCES_DIR / 'assets' / 'modelos' / 'yolo26n.onnx'
"""YOLO26n exportado a ONNX con ``scripts/exportar_modelo_onnx.py`` (viaja en el ejecutable)."""


class OnnxPersonDetector(PersonDetector):
    """Personas con YOLO exportado a ONNX y ejecutado con el módulo DNN de OpenCV, sin PyTorch.

    Prepara la imagen como ultralytics: la reduce sin deformarla hasta :attr:`INPUT_SIZE`, rellena
    el resto de gris (114) y normaliza a 0–1. De la salida (``1 × 84 × N``: centro, tamaño y una
    puntuación por cada clase de COCO) se queda con las personas que superan la confianza y elimina
    los recuadros repetidos con NMS, con el mismo umbral que ultralytics (0,7). Con vídeo 16:9
    encuentra las mismas personas que :class:`YoloPersonDetector` con ``yolo26n.pt``.
    """

    PERSON_CLASS = 0
    CONFIDENCE = YoloPersonDetector.CONFIDENCE
    OVERLAP = 0.7
    INPUT_SIZE = (640, 384)
    """Ancho y alto con los que se exportó el modelo: los de ultralytics para vídeo 16:9."""
    PADDING = 114

    def __init__(self, model: Path = ONNX_MODEL, *, confidence: float = CONFIDENCE) -> None:
        self._model_path = model
        self._confidence = confidence
        self._net: Any = None
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        stem = self._model_path.stem
        model = f'YOLO{stem[4:]}' if stem.lower().startswith('yolo') else stem
        return f'{model} (OpenCV)'

    def prepare(self) -> None:
        self._load()

    def detect(self, image: Image) -> tuple[PersonBox, ...]:
        cv2 = VideoFrameReader._opencv()
        import numpy as np

        pixels = np.asarray(image.convert('RGB'))
        height, width = pixels.shape[:2]
        canvas, scale, left, top = self._letterbox(cv2, np, pixels)
        blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, self.INPUT_SIZE, swapRB=False)
        with self._lock:
            net = self._load_unlocked()
            net.setInput(blob)
            output = np.asarray(net.forward())
        predictions = output.reshape(output.shape[-2], output.shape[-1]).T  # una fila por recuadro candidato
        people = predictions[predictions[:, 4 + self.PERSON_CLASS] >= self._confidence]
        if not len(people):
            return ()
        rectangles = [[float(x - w / 2), float(y - h / 2), float(w), float(h)] for x, y, w, h in people[:, :4]]
        scores = [float(score) for score in people[:, 4 + self.PERSON_CLASS]]
        kept = np.asarray(cv2.dnn.NMSBoxes(rectangles, scores, self._confidence, self.OVERLAP)).flatten()
        boxes: list[PersonBox] = []
        for index in sorted(kept.tolist(), key=lambda item: -scores[item]):
            x, y, w, h = rectangles[index]
            boxes.append(PersonBox(
                self._clamp((x - left) / scale / width), self._clamp((y - top) / scale / height),
                self._clamp((x + w - left) / scale / width), self._clamp((y + h - top) / scale / height),
                scores[index],
            ))
        return tuple(boxes)

    def _letterbox(self, cv2: Any, np: Any, pixels: Any) -> tuple[Any, float, int, int]:
        target_width, target_height = self.INPUT_SIZE
        height, width = pixels.shape[:2]
        scale = min(target_width / width, target_height / height)
        new_width, new_height = round(width * scale), round(height * scale)
        resized = cv2.resize(pixels, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        left, top = (target_width - new_width) // 2, (target_height - new_height) // 2
        canvas = np.full((target_height, target_width, 3), self.PADDING, dtype=np.uint8)
        canvas[top:top + new_height, left:left + new_width] = resized
        return canvas, scale, left, top

    @staticmethod
    def _clamp(value: float) -> float:
        return min(max(value, 0.0), 1.0)

    def _load(self) -> Any:
        with self._lock:
            return self._load_unlocked()

    def _load_unlocked(self) -> Any:
        if self._net is None:
            cv2 = VideoFrameReader._opencv()
            if not self._model_path.is_file():
                raise VisionUnavailableError(f'no se encuentra el modelo {self._model_path.name}')
            try:
                self._net = cv2.dnn.readNetFromONNX(str(self._model_path))
            except cv2.error as error:
                raise VisionUnavailableError(
                    f'no se ha podido cargar el modelo {self._model_path.name} ({error})',
                ) from error
        return self._net


def person_detector(model: str = 'yolo26n.pt', folder: Path = DOWNLOADS_DIR) -> PersonDetector:
    """El detector de personas que se puede usar con ``model``.

    Un fichero ``.onnx`` se ejecuta con OpenCV. Con el modelo de siempre, ``yolo26n.pt``, se usa
    ultralytics si está instalado y, si no (el ejecutable), su versión ONNX con OpenCV, si OpenCV está.
    En cualquier otro caso, :class:`YoloPersonDetector`, que explica lo que falta.
    """
    if model.lower().endswith('.onnx'):
        return OnnxPersonDetector(Path(model).expanduser())
    bundled = Path(model).name == ONNX_MODEL.with_suffix('.pt').name and ONNX_MODEL.is_file()
    if bundled and not _installed('ultralytics') and _installed('cv2'):
        return OnnxPersonDetector(ONNX_MODEL)
    return YoloPersonDetector(model, folder)


def _installed(package: str) -> bool:
    """Si ``package`` se puede importar, sin importarlo (no carga PyTorch ni OpenCV)."""
    try:
        return importlib.util.find_spec(package) is not None
    except (ImportError, ValueError):
        return False


class VideoFrameReader(FrameReader):
    """Fotograma «en directo» de cada cámara.

    - **Vídeo local**: una dirección de la propia aplicación (``/assets/camaras/tienda.webm``, según
      ``local_urls``), una ruta o ``file://``. Se toma el fotograma que corresponde a la hora actual,
      con el vídeo en bucle, como en pantalla.
    - **Vídeo de Internet**: se descarga una vez, en segundo plano, a ``folder`` y después se trata
      como uno local. Algunos servidores (Wikimedia, por ejemplo) rechazan las descargas automáticas:
      por eso las cámaras de ejemplo usan copias locales de sus vídeos.
    - **Imagen** (JPEG, PNG…): se vuelve a pedir en cada ciclo, por si la cámara la renueva.

    Las descargas usan httpx (lo trae NiceGUI) con sus certificados raíz (certifi): así también
    funcionan con el Python de python.org en macOS, que no usa los del sistema. ``transport``
    permite sustituir la red en los tests.
    """

    USER_AGENT = 'Lumina/0.3 (proyecto universitario de supervision IoT; httpx)'
    TIMEOUT = 30.0
    MAX_VIDEO_BYTES = 200_000_000
    MAX_IMAGE_BYTES = 20_000_000

    def __init__(
        self,
        folder: Path = DOWNLOADS_DIR / 'videos',
        *,
        local_urls: Mapping[str, Path] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        """``local_urls`` relaciona direcciones que sirve la aplicación con su carpeta (``/assets`` → ``assets/``)."""
        self._folder = folder
        self._local_urls = {prefix.rstrip('/') + '/': path for prefix, path in (local_urls or {}).items()}
        self._transport = transport
        self._lock = threading.Lock()
        self._downloads: dict[str, threading.Thread] = {}
        self._reported: dict[str, str] = {}

    def read(self, camera: Camera, now: datetime) -> Image | None:
        url = camera.stream_url
        if not url:
            return None
        try:
            if Camera.is_video_url(url):
                video = self._video(url)
                frame = self._video_frame(video, now) if video is not None else None
            else:
                frame = self._picture(url)
        except (OSError, ValueError) as error:  # sin conexión, URL o fichero no válidos
            self._report(camera, str(error))
            return None
        self._reported.pop(camera.id, None)
        return frame

    def wait_for_downloads(self, timeout: float | None = None) -> None:
        """Espera a que terminen las descargas en curso (para los tests y la línea de órdenes)."""
        for thread in list(self._downloads.values()):
            thread.join(timeout)

    # --- Vídeo ---------------------------------------------------------------------------------

    def _video(self, url: str) -> Path | None:
        """Fichero local del vídeo; ``None`` mientras se descarga."""
        local = self._local_path(url)
        if local is not None:
            return local
        target = self._folder / (hashlib.sha256(url.encode('utf-8')).hexdigest()[:16] + Path(urlparse(url).path).suffix)
        if target.is_file():
            return target
        with self._lock:
            thread = self._downloads.get(url)
            if thread is None or not thread.is_alive():
                thread = threading.Thread(target=self._download_video, args=(url, target), daemon=True)
                self._downloads[url] = thread
                thread.start()
        return None

    def _download_video(self, url: str, target: Path) -> None:
        try:
            data = self._download(url, self.MAX_VIDEO_BYTES)
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(f'.{target.name}.parcial')
            partial.write_bytes(data)
            os.replace(partial, target)
            log.info('Vídeo descargado para el análisis de imagen: %s', target.name)
        except (OSError, ValueError) as error:
            log.warning('No se ha podido descargar el vídeo %s: %s', url, error)

    @staticmethod
    def _video_frame(path: Path, now: datetime) -> Image:
        cv2 = VideoFrameReader._opencv()
        from PIL import Image as PillowImage

        capture = cv2.VideoCapture(str(path))
        try:
            if not capture.isOpened():
                raise OSError(f'OpenCV no puede abrir el vídeo {path.name}')
            fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
            frames = float(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if fps > 0 and frames > 0:  # el fotograma de este momento, con el vídeo en bucle
                capture.set(cv2.CAP_PROP_POS_MSEC, now.timestamp() % (frames / fps) * 1000)
            ok, frame = capture.read()
            if not ok:  # la duración que da el contenedor puede ser aproximada: se vuelve al principio
                capture.set(cv2.CAP_PROP_POS_MSEC, 0)
                ok, frame = capture.read()
            if not ok:
                raise OSError(f'No se ha podido leer ningún fotograma de {path.name}')
            image: Image = PillowImage.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            return image
        finally:
            capture.release()

    @staticmethod
    def _opencv() -> Any:
        try:
            import cv2
        except ImportError as error:
            message = 'falta OpenCV (se instala con ultralytics: pip install -r requirements.txt)'
            raise VisionUnavailableError(message) from error
        return cv2

    # --- Imagen --------------------------------------------------------------------------------

    def _picture(self, url: str) -> Image:
        from PIL import Image as PillowImage

        local = self._local_path(url)
        data = local.read_bytes() if local is not None else self._download(url, self.MAX_IMAGE_BYTES)
        with PillowImage.open(BytesIO(data)) as picture:
            return picture.convert('RGB')

    # --- Utilidades ----------------------------------------------------------------------------

    def _local_path(self, url: str) -> Path | None:
        """Ruta de un fichero local (de la aplicación, ruta o ``file://``); ``None`` si es una URL de Internet."""
        for prefix, folder in self._local_urls.items():
            if url.startswith(prefix):
                relative = Path(unquote(urlparse(url).path.removeprefix(prefix)))
                if relative.is_absolute() or '..' in relative.parts:
                    raise ValueError(f'Dirección no válida: {url}')
                return folder / relative
        parsed = urlparse(url)
        if parsed.scheme in ('http', 'https'):
            return None
        if parsed.scheme == 'file':
            return Path(unquote(parsed.path))
        if parsed.scheme and len(parsed.scheme) > 1:  # «C:» en Windows no es un esquema
            raise ValueError(f'Esquema de URL no admitido: {parsed.scheme}')
        return Path(url).expanduser()

    def _download(self, url: str, limit: int) -> bytes:
        """Contenido de una URL http(s) (las demás se rechazan en :meth:`_local_path`)."""
        data = bytearray()
        try:
            with httpx.Client(
                transport=self._transport,
                headers={'User-Agent': self.USER_AGENT},
                timeout=self.TIMEOUT,
                follow_redirects=True,
            ) as client, client.stream('GET', url) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    data += chunk
                    if len(data) > limit:
                        raise ValueError(f'El fichero de {url} es demasiado grande')
        except httpx.HTTPError as error:
            raise OSError(f'No se ha podido descargar {url} ({error})') from error
        return bytes(data)

    def _report(self, camera: Camera, problem: str) -> None:
        """Avisa en el registro una sola vez de cada problema de una cámara, no en cada ciclo."""
        if self._reported.get(camera.id) != problem:
            self._reported[camera.id] = problem
            log.warning('Sin imagen de %s para el análisis: %s', camera.name, problem)
