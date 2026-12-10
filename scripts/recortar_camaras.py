"""Genera los vídeos de las cámaras interiores de la tienda a partir de la grabación panorámica.

Uso, desde la carpeta del proyecto (necesita PyAV, que no hace falta para la aplicación)::

    pip install av
    python scripts/recortar_camaras.py

Solo hay una grabación real del interior (``assets/camaras/tienda.webm``, dominio público). Cada
cámara con ``vista`` en ``data/sensores.json`` cubre ese rectángulo de la grabación (coordenadas de 0
a 1), y las vistas se solapan como las de unas cámaras reales colocadas en el techo. Este script recorta
cada vista, fotograma a fotograma, y la guarda como el vídeo de la cámara (``url``), con los mismos
fotogramas por segundo y la misma duración que la grabación. Así todas las cámaras muestran el mismo
instante a la misma hora y el recuento de YOLO puede reconocer a la persona que ven dos cámaras a la vez.

Solo hay que ejecutarlo si se cambia una ``vista``: los vídeos generados ya están en ``assets/camaras/``.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / 'assets' / 'camaras' / 'tienda.webm'
CAMERAS = PROJECT / 'data' / 'sensores.json'
ASSETS_URL = '/assets/'
QUALITY = 34
"""CRF de VP9: a mayor valor, menos peso y menos calidad (34 da unos 4 MB por cámara)."""


@dataclass(frozen=True, slots=True)
class Crop:
    """Recorte en píxeles (ancho y alto pares, como exige el formato de color yuv420p)."""

    camera: str
    target: Path
    left: int
    top: int
    width: int
    height: int


def even(value: float) -> int:
    return round(value / 2) * 2


def crops(cameras: list[dict[str, Any]], width: int, height: int) -> list[Crop]:
    """Recortes de las cámaras con ``vista`` cuyo vídeo está en ``assets/`` y no es la grabación original."""
    result: list[Crop] = []
    for camera in cameras:
        view, url = camera.get('vista'), camera.get('url') or ''
        if not isinstance(view, dict) or not url.startswith(ASSETS_URL):
            continue
        target = PROJECT / 'assets' / url.removeprefix(ASSETS_URL)
        if target.resolve() == SOURCE.resolve():
            continue
        left, top = even(view['izquierda'] * width), even(view['arriba'] * height)
        right, bottom = even(view['derecha'] * width), even(view['abajo'] * height)
        result.append(Crop(camera['id'], target, left, top, right - left, bottom - top))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='Recorta las vistas de las cámaras interiores.')
    parser.add_argument('--calidad', type=int, default=QUALITY, help='CRF de VP9 (por defecto, 34)')
    args = parser.parse_args()
    try:
        import av
    except ImportError:
        sys.exit('Falta PyAV: pip install av')

    cameras = json.loads(CAMERAS.read_text(encoding='utf-8'))['camaras']
    with av.open(str(SOURCE)) as probe:
        stream = probe.streams.video[0]
        size = (stream.codec_context.width, stream.codec_context.height)
    jobs = crops(cameras, *size)
    if not jobs:
        sys.exit('Ninguna cámara de sensores.json tiene una vista que recortar.')
    outputs: list[tuple[Crop, Any, Any]] = []
    with av.open(str(SOURCE)) as source:
        stream = source.streams.video[0]
        rate = stream.average_rate or Fraction(13)
        for job in jobs:
            output = av.open(str(job.target.with_suffix('.parcial.webm')), 'w', format='webm')
            video = output.add_stream('libvpx-vp9', rate=rate)
            video.width, video.height, video.pix_fmt = job.width, job.height, 'yuv420p'
            video.options = {'crf': str(args.calidad), 'b': '0', 'row-mt': '1', 'deadline': 'good', 'cpu-used': '4'}
            outputs.append((job, output, video))
        frames = 0
        for frame in source.decode(stream):
            image = frame.to_ndarray(format='rgb24')
            for job, output, video in outputs:
                part = image[job.top:job.top + job.height, job.left:job.left + job.width]
                crop = av.VideoFrame.from_ndarray(part.copy(), format='rgb24').reformat(format='yuv420p')
                crop.pts = frames
                crop.time_base = 1 / Fraction(rate)
                for packet in video.encode(crop):
                    output.mux(packet)
            frames += 1
        for job, output, video in outputs:
            for packet in video.encode():
                output.mux(packet)
            output.close()
            job.target.with_suffix('.parcial.webm').replace(job.target)
            size_mb = job.target.stat().st_size / 1_000_000
            print(f'{job.camera}: {job.target.name} · {job.width}×{job.height} · {frames} fotogramas · '
                  f'{size_mb:.1f} MB')


if __name__ == '__main__':
    main()
