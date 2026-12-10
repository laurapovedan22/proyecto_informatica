"""Recuento de personas dentro de la tienda con varias cámaras, sin contar dos veces a nadie.

Cada cámara interior cubre una parte del plano de la tienda (``Camera.view``) y esas partes se solapan,
como las de unas cámaras de techo reales: una persona que está en la zona común sale en las dos. Sumar
lo que ve cada cámara la contaría dos veces. El recuento la reconoce así:

1. Cada persona que ha visto YOLO (``Camera.sightings``, relativa a la imagen) se pasa al plano.
2. Para cada pareja de detecciones de **cámaras distintas** se recortan los dos recuadros a la parte del
   plano que cubren ambas cámaras. Si coinciden (intersección sobre unión de al menos :attr:`MATCH`), es
   la misma persona vista dos veces. Recortar antes de comparar evita que falle con alguien cortado por
   el borde de una de las imágenes.
3. Se unen las parejas de mejor a peor coincidencia, sin juntar nunca dos detecciones de la misma cámara
   (en una imagen, dos recuadros son siempre dos personas). Cada grupo es una persona.

Solo se combinan análisis del mismo momento (:attr:`SAME_MOMENT`): el análisis en vivo toma el fotograma
de todas las cámaras a la vez. En Lumina las cámaras interiores son vistas recortadas de una misma
grabación panorámica, así que su vista es un rectángulo de esa grabación; con cámaras físicas sería su
calibración sobre el plano del suelo.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import ClassVar

from ..models import Area, Camera, Headcount, SensorStatus, Zone


class HeadcountFusion:
    """Personas distintas que ven a la vez las cámaras con vista de una zona."""

    MATCH: ClassVar[float] = 0.3
    """Coincidencia mínima (intersección sobre unión) en la parte común para ser la misma persona."""
    SAME_MOMENT: ClassVar[timedelta] = timedelta(seconds=15)
    """Análisis que se combinan: los que distan como mucho esto del más reciente de la zona."""

    @classmethod
    def count(
        cls, zone: Zone, cameras: Sequence[Camera], now: datetime, max_age_minutes: int | None = None,
    ) -> Headcount | None:
        """Recuento de la zona, o ``None`` si ninguna de sus cámaras tiene vista en el plano."""
        candidates = [
            camera for camera in cameras
            if camera.zone_id == zone.id and camera.view is not None and camera.image_analysis
            and camera.status is SensorStatus.ACTIVE
        ]
        if not candidates:
            return None
        analyzed = [camera.analyzed_at for camera in candidates if camera.people is not None and camera.analyzed_at]
        latest = max(analyzed, default=None)
        if latest is not None and max_age_minutes and now - latest > timedelta(minutes=max_age_minutes):
            latest = None  # análisis caducados, como las lecturas de los sensores
        counted = [
            camera for camera in candidates
            if latest is not None and camera.people is not None and camera.analyzed_at is not None
            and latest - camera.analyzed_at <= cls.SAME_MOMENT
        ]
        missing = tuple(camera.name for camera in candidates if camera not in counted)
        detections = [
            (index, view.place(area))
            for index, camera in enumerate(counted)
            if (view := camera.view) is not None
            for area in camera.sightings
        ]
        views = [camera.view for camera in counted]
        return Headcount(
            zone=zone,
            people=cls.distinct(detections, views),
            detections=len(detections),
            cameras=tuple(camera.name for camera in counted),
            analyzed_at=latest,
            missing=missing,
        )

    @classmethod
    def distinct(cls, detections: Sequence[tuple[int, Area]], views: Sequence[Area | None]) -> int:
        """Personas distintas entre ``detections`` (cámara, recuadro en el plano) de las cámaras con ``views``."""
        pairs: list[tuple[float, int, int]] = []
        for first, (camera_a, area_a) in enumerate(detections):
            for second in range(first + 1, len(detections)):
                camera_b, area_b = detections[second]
                view_a, view_b = views[camera_a], views[camera_b]
                if camera_a == camera_b or view_a is None or view_b is None:
                    continue
                shared = view_a.intersection(view_b)
                if shared is None:
                    continue
                part_a, part_b = area_a.intersection(shared), area_b.intersection(shared)
                if part_a is None or part_b is None:
                    continue
                score = part_a.overlap(part_b)
                if score >= cls.MATCH:
                    pairs.append((score, first, second))
        group = list(range(len(detections)))
        members = [{camera} for camera, _ in detections]

        def root(index: int) -> int:
            while group[index] != index:
                index = group[index]
            return index

        for _, first, second in sorted(pairs, reverse=True):
            a, b = root(first), root(second)
            if a == b or members[a] & members[b]:
                continue
            group[b] = a
            members[a] |= members[b]
        return len({root(index) for index in range(len(detections))})
