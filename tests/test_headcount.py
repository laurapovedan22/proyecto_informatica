"""Recuento de personas con las cámaras interiores sin contar dos veces a nadie (ampliación del 02/12/2026)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image
from test_vision import FakeFrames, frame

from lumina.controllers import FixedClock, HeadcountFusion, PersonBox, PersonDetector, Services, VisionController
from lumina.models import Area, Camera, SensorStatus, Zone
from lumina.repositories import Repositories

ROOT = Path(__file__).resolve().parent.parent
STORE = Zone('tienda', 'Zona de tienda', restricted=False)
CAJAS = Area(0.0, 0.0, 0.662, 0.658)
PASILLOS = Area(0.338, 0.0, 1.0, 0.658)
ENTRADA = Area(0.338, 0.342, 1.0, 1.0)


def relative(view: Area, plan: Area) -> Area:
    """Recuadro en la imagen de la cámara de ``view`` de una persona que ocupa ``plan`` (recortado al borde)."""
    seen = plan.intersection(view)
    assert seen is not None
    return Area((seen.left - view.left) / view.width, (seen.top - view.top) / view.height,
                (seen.right - view.left) / view.width, (seen.bottom - view.top) / view.height)


def camera(camera_id: str, view: Area, people: tuple[Area, ...], at: datetime) -> Camera:
    """Cámara de la tienda que ha visto a las personas ``people`` (en el plano) en el momento ``at``."""
    return Camera(camera_id, camera_id, 'tienda', f'/assets/camaras/{camera_id}.webm', view=view).with_analysis(
        len(people), at, None, tuple(relative(view, person) for person in people),
    )


NOW = datetime(2026, 10, 14, 14, 30)
SHARED = Area(0.45, 0.10, 0.52, 0.45)
"""Persona en la parte común de la cámara de cajas y la de pasillos."""


def test_a_person_seen_by_two_cameras_at_once_counts_once() -> None:
    cashier_only, aisle_only = Area(0.05, 0.2, 0.12, 0.6), Area(0.8, 0.1, 0.9, 0.5)
    count = HeadcountFusion.count(STORE, [
        camera('cajas', CAJAS, (cashier_only, SHARED), NOW),
        camera('pasillos', PASILLOS, (SHARED, aisle_only), NOW),
    ], NOW)
    assert count is not None
    assert (count.people, count.detections, count.duplicates) == (3, 4, 1)
    assert (count.cameras, count.analyzed_at, count.missing) == (('cajas', 'pasillos'), NOW, ())


def test_two_people_side_by_side_in_one_image_are_never_merged() -> None:
    first, second = Area(0.45, 0.1, 0.5, 0.45), Area(0.46, 0.1, 0.51, 0.45)  # casi superpuestas
    count = HeadcountFusion.count(STORE, [camera('cajas', CAJAS, (first, second), NOW)], NOW)
    assert count is not None and count.people == 2


def test_two_people_seen_by_both_cameras_are_paired_correctly() -> None:
    left, right = Area(0.40, 0.1, 0.47, 0.45), Area(0.50, 0.1, 0.57, 0.45)
    count = HeadcountFusion.count(STORE, [
        camera('cajas', CAJAS, (left, right), NOW), camera('pasillos', PASILLOS, (right, left), NOW),
    ], NOW)
    assert count is not None and (count.people, count.duplicates) == (2, 2)


def test_a_person_cut_by_the_edge_of_one_image_is_still_recognized() -> None:
    """La de la puerta sale entera en la entrada y cortada por abajo en la de pasillos."""
    door = Area(0.81, 0.36, 0.92, 0.77)
    count = HeadcountFusion.count(STORE, [
        camera('pasillos', PASILLOS, (door,), NOW), camera('entrada', ENTRADA, (door,), NOW),
    ], NOW)
    assert count is not None and (count.people, count.detections) == (1, 2)


def test_cameras_without_a_common_area_never_merge() -> None:
    near_edge = Area(0.30, 0.70, 0.34, 0.99)  # fuera de la vista de la cámara de cajas
    left_view, right_view = Area(0.0, 0.66, 0.35, 1.0), Area(0.36, 0.66, 0.7, 1.0)
    twin = Area(0.36, 0.70, 0.40, 0.99)
    count = HeadcountFusion.count(STORE, [
        camera('izquierda', left_view, (near_edge,), NOW), camera('derecha', right_view, (twin,), NOW),
    ], NOW)
    assert count is not None and count.people == 2


def test_only_analyses_of_the_same_moment_are_combined() -> None:
    old = NOW - timedelta(minutes=1)
    count = HeadcountFusion.count(STORE, [
        camera('cajas', CAJAS, (SHARED,), NOW),
        camera('pasillos', PASILLOS, (SHARED,), old),  # de otro momento: no se puede comparar
        replace(camera('entrada', ENTRADA, (), NOW), people=None),  # sin imagen
    ], NOW)
    assert count is not None
    assert (count.people, count.cameras, count.missing) == (1, ('cajas',), ('pasillos', 'entrada'))


def test_cameras_without_view_other_zones_or_inactive_do_not_count() -> None:
    parking = replace(camera('parking', CAJAS, (SHARED,), NOW), zone_id='parking')
    no_view = replace(camera('sin-vista', CAJAS, (SHARED,), NOW), view=None)
    broken = replace(camera('averiada', CAJAS, (SHARED,), NOW), status=SensorStatus.ERROR)
    assert HeadcountFusion.count(STORE, [parking, no_view, broken], NOW) is None


def test_expired_analyses_are_not_counted() -> None:
    count = HeadcountFusion.count(STORE, [camera('cajas', CAJAS, (SHARED,), NOW - timedelta(minutes=10))], NOW, 5)
    assert count is not None and (count.people, count.cameras, count.analyzed_at) == (0, (), None)


# --- Con el análisis de imagen -------------------------------------------------------------------


class PlanDetector(PersonDetector):
    """Ve a las personas de ``plan`` (coordenadas del plano) que caen en la vista de cada cámara."""

    def __init__(self, views: dict[str, Area], plan: tuple[Area, ...]) -> None:
        self._views = views
        self._plan = plan

    @property
    def name(self) -> str:
        return 'YOLO-prueba'

    def detect(self, image: Image.Image) -> tuple[PersonBox, ...]:
        view = self._views.get(str(image.info.get('camera')))
        if view is None:
            return ()
        boxes = [relative(view, person) for person in self._plan if person.intersection(view) is not None]
        return tuple(PersonBox(box.left, box.top, box.right, box.bottom, 0.9) for box in boxes)


def test_the_vision_cycle_feeds_the_store_headcount(
    services: Services, repositories: Repositories, clock: FixedClock,
) -> None:
    views = {item.id: item.view for item in repositories.cameras.list_all() if item.view is not None}
    assert views == {'cam-cajas': CAJAS, 'cam-pasillos': PASILLOS, 'cam-entrada': ENTRADA}
    plan = (Area(0.05, 0.2, 0.12, 0.6), SHARED, Area(0.81, 0.36, 0.92, 0.77), Area(0.5, 0.75, 0.56, 0.98))
    VisionController(repositories, clock, PlanDetector(views, plan), FakeFrames()).step()
    stored = repositories.cameras.get('cam-pasillos')
    assert stored is not None and stored.people == len(stored.sightings) == 2
    headcount = services.facility.status().headcount
    assert headcount is not None
    # la de la zona común sale en las tres cámaras y la de la puerta en dos: 7 detecciones, 4 personas
    assert (headcount.people, headcount.detections, headcount.duplicates) == (4, 7, 3)
    assert headcount.cameras == ('Cámara 3 · Cajas', 'Cámara 4 · Pasillos', 'Cámara 5 · Entrada')
    assert services.supervision.snapshot().headcount == headcount


def test_the_sample_cameras_cover_the_whole_store_with_overlaps() -> None:
    cameras = json.loads((ROOT / 'data' / 'sensores.json').read_text(encoding='utf-8'))['camaras']
    interior = [item for item in cameras if item.get('vista')]
    assert [item['id'] for item in interior] == ['cam-cajas', 'cam-pasillos', 'cam-entrada']
    assert {item['zona'] for item in interior} == {'tienda'}  # ninguna nueva en el parking
    for item in interior:
        assert (ROOT / 'assets' / item['url'].removeprefix('/assets/')).is_file()


# --- Con YOLO de verdad (solo si ultralytics y OpenCV están instalados) ----------------------------


@pytest.fixture(scope='module')
def yolo() -> Iterator[PersonDetector]:
    pytest.importorskip('ultralytics')
    from lumina.controllers import VisionUnavailableError
    from lumina.controllers.yolo import YoloPersonDetector

    detector = YoloPersonDetector()
    try:
        detector.prepare()
    except VisionUnavailableError as error:
        pytest.skip(f'YOLO no disponible: {error}')
    yield detector


@pytest.mark.parametrize('second', [8, 56, 100])
def test_real_yolo_counts_each_shopper_once_across_the_interior_cameras(
    yolo: PersonDetector, data_dir: Path, second: int,
) -> None:
    """Vídeos recortados reales: nunca menos de lo que ve la cámara que más ve, y menos que la suma."""
    from lumina.controllers.yolo import VideoFrameReader

    moment = datetime.fromtimestamp(1_800_000_000 - 1_800_000_000 % 111 + second)  # mismo instante en el bucle
    clock = FixedClock(moment)
    repositories = Repositories.from_json_dir(data_dir)
    frames = VideoFrameReader(data_dir / 'videos', local_urls={'/assets': ROOT / 'assets'})
    VisionController(repositories, clock, yolo, frames).step()
    services = Services.create(repositories, clock=clock, detector=yolo, frames=FakeFrames())
    headcount = services.facility.status().headcount
    assert headcount is not None and len(headcount.cameras) == 3
    assert headcount.duplicates >= 1  # alguien sale en dos cámaras y no se cuenta dos veces
    interior = [item for item in repositories.cameras.list_all() if item.view is not None]
    assert all(item.analyzed_at == moment and item.people == len(item.sightings) for item in interior)
    assert max(item.people or 0 for item in interior) <= headcount.people < headcount.detections


def test_frames_of_the_fake_reader_carry_their_camera() -> None:
    assert frame('cam-cajas').info['camera'] == 'cam-cajas'
