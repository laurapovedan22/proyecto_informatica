"""Pantallas de Lumina (Sprints 1 a 4 y ampliación del 02/12/2026)."""

from .activity import ActivityLogPage
from .auth import LoginPage, RegisterPage
from .base import LiveData, Page, ProtectedPage, PublicPage
from .checkout import CheckoutPage
from .configuration import ConfigurationPage
from .dashboard import DashboardPage
from .history import HistoryPage
from .inventory import InventoryPage
from .profile import ProfilePage
from .supervision import SupervisionPage
from .users import UsersPage

PUBLIC_PAGES: tuple[type[PublicPage], ...] = (LoginPage, RegisterPage)
PROTECTED_PAGES: tuple[type[ProtectedPage], ...] = (
    DashboardPage,
    UsersPage,
    ProfilePage,
    SupervisionPage,
    ConfigurationPage,
    HistoryPage,
    ActivityLogPage,
    CheckoutPage,
    InventoryPage,
)

__all__ = [
    'PROTECTED_PAGES',
    'PUBLIC_PAGES',
    'ActivityLogPage',
    'CheckoutPage',
    'ConfigurationPage',
    'DashboardPage',
    'HistoryPage',
    'InventoryPage',
    'LiveData',
    'LoginPage',
    'Page',
    'ProfilePage',
    'ProtectedPage',
    'PublicPage',
    'RegisterPage',
    'SupervisionPage',
    'UsersPage',
]
