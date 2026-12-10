"""Exporta YOLO26n a ONNX para el análisis de imagen sin PyTorch (el del ejecutable).

Uso, desde la carpeta del proyecto (necesita ultralytics y el paquete ``onnx``, que no hace falta
para la aplicación)::

    pip install onnx
    python scripts/exportar_modelo_onnx.py

Deja ``assets/modelos/yolo26n.onnx``, que :class:`lumina.controllers.yolo.OnnxPersonDetector` ejecuta
con el módulo DNN de OpenCV. Se exporta con una entrada de 640 × 384 píxeles, la que usa ultralytics
con vídeo 16:9, para que encuentre las mismas personas que ``yolo26n.pt``. Solo hay que ejecutarlo
para cambiar de modelo: el fichero exportado ya está en ``assets/modelos/``.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from lumina.controllers.yolo import ONNX_MODEL, OnnxPersonDetector, YoloPersonDetector  # noqa: E402
from lumina.settings import DOWNLOADS_DIR  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description='Exporta YOLO26n a ONNX para el ejecutable de Lumina.')
    parser.add_argument('--modelo', default='yolo26n.pt', help='modelo de ultralytics (por defecto, yolo26n.pt)')
    parser.add_argument('--destino', type=Path, default=ONNX_MODEL, help='fichero .onnx que se crea')
    args = parser.parse_args()
    for variable, value in YoloPersonDetector.ENVIRONMENT.items():
        os.environ.setdefault(variable, value)
    try:
        from ultralytics import YOLO
    except ImportError:
        print('Falta ultralytics: pip install -r requirements.txt', file=sys.stderr)
        return 1
    source = Path(args.modelo).expanduser()
    if not source.is_file():
        DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
        source = DOWNLOADS_DIR / source.name  # ultralytics lo descarga ahí si no está
    width, height = OnnxPersonDetector.INPUT_SIZE
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / source.name
        if source.is_file():
            shutil.copyfile(source, copy)
        model = YOLO(str(copy if copy.is_file() else source))
        exported = Path(model.export(format='onnx', imgsz=[height, width], opset=17, simplify=False, dynamic=False))
        args.destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(exported, args.destino)
    print(f'Modelo exportado: {args.destino} ({args.destino.stat().st_size / 1_000_000:.1f} MB)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
