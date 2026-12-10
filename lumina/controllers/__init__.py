"""Controladores: lógica de negocio entre el Modelo (repositorios) y la Vista (NiceGUI).

Ningún módulo de este paquete importa NiceGUI, de modo que la lógica puede probarse
y reutilizarse sin interfaz gráfica.
"""

from .activity import ActivityLog
from .analysis import FacilityAnalyzer
from .antitheft import AntiTheftController, TheftEvent
from .auth import AuthController
from .clock import Clock, FixedClock, SystemClock
from .configuration import ConfigurationChanges, ConfigurationController
from .errors import AuthenticationError, LuminaError, NotFoundError, PermissionDeniedError, ValidationError
from .facility import FacilityController
from .headcount import HeadcountFusion
from .history import HistoryController, HistoryRecorder
from .inventory import CheckoutController, InventoryController, SaleResult
from .readings import ReadingFilter
from .rules import RulesController, RulesResult
from .security import IdGenerator, PasswordHasher, UserInputValidator
from .services import Services
from .simulation import LiveSimulator
from .store_simulation import StoreSimulator, StoreStep
from .supervision import SupervisionController
from .users import NewUserCredentials, UserController
from .vision import (
    CapturePainter,
    FrameReader,
    PersonBox,
    PersonDetector,
    VisionController,
    VisionUnavailableError,
)

__all__ = [
    'ActivityLog',
    'AntiTheftController',
    'AuthController',
    'AuthenticationError',
    'CapturePainter',
    'CheckoutController',
    'Clock',
    'ConfigurationChanges',
    'ConfigurationController',
    'FacilityAnalyzer',
    'FacilityController',
    'FixedClock',
    'FrameReader',
    'HeadcountFusion',
    'HistoryController',
    'HistoryRecorder',
    'IdGenerator',
    'InventoryController',
    'LiveSimulator',
    'LuminaError',
    'NewUserCredentials',
    'NotFoundError',
    'PasswordHasher',
    'PermissionDeniedError',
    'PersonBox',
    'PersonDetector',
    'ReadingFilter',
    'RulesController',
    'RulesResult',
    'SaleResult',
    'Services',
    'StoreSimulator',
    'StoreStep',
    'SupervisionController',
    'SystemClock',
    'TheftEvent',
    'UserController',
    'UserInputValidator',
    'ValidationError',
    'VisionController',
    'VisionUnavailableError',
]
