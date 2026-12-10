"""Composición de todos los controladores a partir de los repositorios."""

from __future__ import annotations

from dataclasses import dataclass

from ..repositories import Repositories
from .activity import ActivityLog
from .antitheft import AntiTheftController
from .auth import AuthController
from .clock import Clock, SystemClock
from .configuration import ConfigurationController
from .facility import FacilityController
from .history import HistoryController, HistoryRecorder
from .inventory import CheckoutController, InventoryController
from .readings import ReadingFilter
from .rules import RulesController
from .security import PasswordHasher
from .simulation import LiveSimulator
from .store_simulation import StoreSimulator
from .supervision import SupervisionController
from .users import UserController
from .vision import FrameReader, PersonDetector, VisionController


@dataclass(frozen=True, slots=True)
class Services:
    """Controladores de las vistas de los Sprints 1 a 4, los datos en vivo, el análisis de imagen y la tienda."""

    activity: ActivityLog
    history: HistoryController
    clock: Clock
    auth: AuthController
    users: UserController
    facility: FacilityController
    supervision: SupervisionController
    configuration: ConfigurationController
    rules: RulesController
    simulation: LiveSimulator
    recorder: HistoryRecorder
    vision: VisionController
    inventory: InventoryController
    checkout: CheckoutController
    antitheft: AntiTheftController
    store: StoreSimulator
    """Simulación de las cajas, de los robos y del proveedor (ampliación del 02/12/2026)."""

    @classmethod
    def create(
        cls,
        repositories: Repositories,
        *,
        clock: Clock | None = None,
        hasher: PasswordHasher | None = None,
        detector: PersonDetector | None = None,
        frames: FrameReader | None = None,
    ) -> Services:
        """``detector`` y ``frames`` son, por defecto, YOLO y OpenCV (que solo se cargan al analizar)."""
        clock = clock or SystemClock()
        hasher = hasher or PasswordHasher()
        if detector is None or frames is None:
            from .yolo import VideoFrameReader, person_detector

            detector = detector or person_detector()
            frames = frames or VideoFrameReader()
        activity = ActivityLog(repositories.logs, clock, repositories.users)
        readings = ReadingFilter()  # compartido: todos ven lo mismo cuando un sensor manda ruido
        rules = RulesController(repositories, clock, activity, readings)
        inventory = InventoryController(repositories, clock, activity)
        checkout = CheckoutController(repositories, clock, activity, inventory)
        antitheft = AntiTheftController(repositories, clock, activity, inventory, checkout=checkout)
        return cls(
            activity=activity,
            history=HistoryController(repositories, clock),
            clock=clock,
            auth=AuthController(repositories.users, hasher, clock, activity),
            users=UserController(repositories.users, hasher, clock, activity),
            facility=FacilityController(repositories, clock, readings),
            supervision=SupervisionController(repositories, clock, rules, activity, antitheft, readings=readings),
            configuration=ConfigurationController(repositories, rules, activity),
            rules=rules,
            simulation=LiveSimulator(repositories, clock),
            recorder=HistoryRecorder(repositories, clock, readings),
            vision=VisionController(repositories, clock, detector, frames),
            inventory=inventory,
            checkout=checkout,
            antitheft=antitheft,
            store=StoreSimulator(repositories, clock, inventory, checkout, antitheft, readings=readings),
        )
