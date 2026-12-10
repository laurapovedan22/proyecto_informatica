"""Dashboard por rol: cuentas, establecimiento, alertas, equipos y tienda (Sprints 1 a 4 y ampliación final)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from nicegui import ui

from ...models import InventorySnapshot, Permission, Role, StockLevel, UserCounts
from ..components import (
    ActivityTable,
    AlertBanner,
    Box,
    Button,
    ButtonVariant,
    DefinitionRow,
    MetricCard,
    MetricGrid,
    PageHeader,
    Panel,
    StatusText,
    Text,
    TwoColumns,
)
from ..components.facility import FacilityMetrics, OccupancyPanels, SensorSummary
from ..components.incidents import EquipmentPanel, OpenAlertsBanner
from ..components.store import HeadcountPanel, SalesMetrics
from ..formatting import Formatter
from ..routes import Route
from ..theme import Theme, ToneName
from .base import LiveData, ProtectedPage


@dataclass(frozen=True, slots=True)
class RoleFeature:
    """Función de un perfil y sprint del backlog en el que se entrega."""

    label: str
    permission: Permission | None
    """``None``: la tienen todos los perfiles."""
    sprint: int
    route: Route
    """Acceso directo a la función entregada."""


class DashboardPage(ProtectedPage):
    """Resumen inicial. Su contenido depende del rol del usuario."""

    route = Route.DASHBOARD
    title = 'Dashboard'

    CURRENT_SPRINT: ClassVar[int] = 4
    SUMMARIES: ClassVar[dict[Role, str]] = {
        Role.SUPERADMIN: 'Gestión de administradores y cuentas, y supervisión del establecimiento',
        Role.ADMIN: 'Gestión de cuentas y supervisión del establecimiento',
        Role.SECURITY: 'Supervisión de sensores, cámaras y detecciones por zona',
        Role.MANAGER: 'Indicadores del supermercado y del parking',
        Role.CASHIER: 'Cobro en caja, inventario y afluencia del supermercado',
    }
    FEATURES: ClassVar[tuple[RoleFeature, ...]] = (
        RoleFeature('Gestionar cuentas, perfiles y solicitudes', Permission.MANAGE_USERS, 1, Route.USERS),
        RoleFeature(
            'Gestionar administradores: permisos, cuentas y desbloqueo', Permission.MANAGE_ADMINS, 2, Route.USERS
        ),
        RoleFeature('Consultar y modificar tu perfil', None, 1, Route.PROFILE),
        RoleFeature('Supervisar sensores y cámaras', Permission.SUPERVISE, 2, Route.SUPERVISION),
        RoleFeature('Consultar aforo, parking, temperatura y humedad', Permission.VIEW_FACILITY, 2, Route.DASHBOARD),
        RoleFeature('Consultar y atender alertas', Permission.MANAGE_ALERTS, 3, Route.SUPERVISION),
        RoleFeature('Controlar ventiladores, LED y alarma', Permission.CONTROL_ACTUATORS, 3, Route.SUPERVISION),
        RoleFeature('Configurar umbrales y zonas restringidas', Permission.CONFIGURE_SYSTEM, 3, Route.CONFIGURATION),
        RoleFeature('Consultar históricos y estadísticas', Permission.VIEW_HISTORY, 4, Route.HISTORY),
        RoleFeature(
            'Consultar usuarios conectados y registros de actividad', Permission.VIEW_ACTIVITY, 4, Route.ACTIVITY,
        ),
        RoleFeature('Cobrar tickets en caja', Permission.SELL, 4, Route.CHECKOUT),
        RoleFeature('Consultar el inventario, las ventas y los avisos de stock', Permission.VIEW_INVENTORY, 4,
                    Route.INVENTORY),
        RoleFeature('Reponer productos', Permission.MANAGE_INVENTORY, 4, Route.INVENTORY),
        RoleFeature('Contar las personas de la tienda con YOLO y vigilar el arco antirrobo', Permission.SUPERVISE, 4,
                    Route.SUPERVISION),
    )
    """Funciones de los casos de uso del anteproyecto, con el sprint del backlog que las entrega."""

    def render(self) -> None:
        self._account = self.live(lambda: self.services.users.get(self.user.id), self._refresh_user)
        PageHeader(f'Dashboard · {self.role.short_label}', self.SUMMARIES[self.role])
        if self.user.can(Permission.MANAGE_USERS):
            # Las cuentas bloqueadas que se avisan son las que este usuario puede desbloquear.
            self._counts: LiveData[UserCounts] = self.live(
                lambda: self.services.users.counts(self.user), self._accounts.refresh
            )
            self._accounts()
        if self.user.can(Permission.MANAGE_ALERTS):
            self._alerts = self.live(self.services.supervision.open_alerts, self._alerts_panel.refresh)
            self._context.follow_alerts(self._alerts.poll)  # el aviso aparece al instante
            self._alerts_panel()
        if self.user.can(Permission.VIEW_INVENTORY):
            self._inventory: LiveData[InventorySnapshot] = self.live(
                lambda: self.services.inventory.snapshot(self.user), self._inventory_panel.refresh,
            )
            self._inventory_panel()
        self._equipment = self.live(self.services.supervision.equipment, self._equipment_panel.refresh)
        self._context.follow_alerts(self._equipment.poll)  # p. ej., la alarma que enciende una alerta
        self._equipment_panel()
        self._facility = self.live(self.services.facility.status, self._facility_panel.refresh)
        self._facility_panel()
        if self.user.can(Permission.VIEW_ACTIVITY):
            self._activity = self.live(
                lambda: tuple(self.services.activity.recent(self.user, 5)), self._recent_activity.refresh,
            )
            self._recent_activity()
        with TwoColumns():
            self._account_panel()
            self._features_panel()

    # --- Administración: estado de las cuentas ------------------------------------------------

    @ui.refreshable_method
    def _accounts(self) -> None:
        counts = self._counts.value
        if counts is None:
            return
        if counts.pending:
            requests = Formatter.plural(
                counts.pending, 'solicitud de cuenta pendiente', 'solicitudes de cuenta pendientes'
            )
            AlertBanner(
                'El administrador debe asignarles un perfil para que puedan entrar.',
                emphasis=requests,
                action='Revisar solicitudes',
                on_action=lambda: ui.navigate.to(Route.USERS),
            )
        if counts.locked:
            AlertBanner(
                'El administrador debe desbloquearla para que pueda volver a entrar.' if counts.locked == 1
                else 'El administrador debe desbloquearlas para que puedan volver a entrar.',
                emphasis=Formatter.plural(
                    counts.locked, 'cuenta bloqueada por intentos fallidos', 'cuentas bloqueadas por intentos fallidos'
                ),
                action='Revisar cuentas',
                on_action=lambda: ui.navigate.to(Route.USERS),
            )
        with MetricGrid(columns=4):
            MetricCard('Usuarios', str(counts.total), 'Registrados')
            MetricCard('Conectados', str(counts.connected), 'En este momento')
            pending_tone = ToneName.WARNING if counts.pending else ToneName.MUTED
            MetricCard('Solicitudes', str(counts.pending), 'Pendientes de aprobación', caption_tone=pending_tone)
            MetricCard('Desactivadas', str(counts.inactive), 'Cuentas sin acceso')

    # --- Todos los perfiles --------------------------------------------------------------------

    @ui.refreshable_method
    def _facility_panel(self) -> None:
        status = self._facility.value
        if status is None:
            return
        today = self.services.clock.today()
        Text(f'Última lectura: {Formatter.moment(status.last_reading_at, today)}',
             tag='p', classes=Theme.READING_NOTE)
        FacilityMetrics(status, today)
        OccupancyPanels(status)
        if status.headcount is not None:
            HeadcountPanel(status.headcount, today)
        if self.user.can(Permission.SUPERVISE):
            SensorSummary(status.sensors)

    def _refresh_user(self) -> None:
        latest = self._account.value
        if latest is None:
            return
        self.user = latest
        self.shell.show_user(self.user)
        self._account_panel.refresh()

    @ui.refreshable_method
    def _account_panel(self) -> None:
        user = self.user
        with Panel('Tu cuenta'):
            DefinitionRow('Nombre', user.name, tone=ToneName.NORMAL)
            DefinitionRow('Correo electrónico', user.email, tone=ToneName.NORMAL)
            DefinitionRow('Perfil', user.role_label, tone=ToneName.NORMAL)
            last_access = Formatter.moment(user.last_login_at, self.services.clock.today())
            DefinitionRow('Último acceso', last_access, tone=ToneName.NORMAL)
            with Box(f'{Theme.BUTTON_ROW} mt-4'):
                Button('Editar mi perfil', href=Route.PROFILE)
                if user.can(Permission.MANAGE_USERS):
                    Button('Gestionar usuarios', variant=ButtonVariant.PRIMARY, href=Route.USERS)

    def _features_panel(self) -> None:
        with Panel('Funciones de tu perfil'):
            for feature in self.FEATURES:
                if feature.permission is not None and not self.user.can(feature.permission):
                    continue
                row = DefinitionRow(feature.label)
                with row.trailing:
                    if feature.route != self.route:
                        Button('Abrir', variant=ButtonVariant.LINK, href=feature.route)
                    else:
                        StatusText('Disponible en este panel', tone=ToneName.MUTED, classes=Theme.SMALL)

    @ui.refreshable_method
    def _alerts_panel(self) -> None:
        alerts = self._alerts.value
        if alerts is not None:  # sin primera lectura válida no se muestra (LiveData reintenta)
            OpenAlertsBanner(alerts, on_review=lambda: ui.navigate.to(Route.SUPERVISION))

    @ui.refreshable_method
    def _inventory_panel(self) -> None:
        snapshot = self._inventory.value
        if snapshot is None:
            return
        sold_out = snapshot.with_level(StockLevel.OUT)
        if sold_out:
            AlertBanner(
                ', '.join(product.name for product in sold_out),
                emphasis=Formatter.plural(len(sold_out), 'producto sin stock', 'productos sin stock'),
                action='Revisar inventario',
                on_action=lambda: ui.navigate.to(Route.INVENTORY),
            )
        SalesMetrics(snapshot.today, snapshot.products)

    @ui.refreshable_method
    def _equipment_panel(self) -> None:
        equipment = self._equipment.value
        if equipment is not None:
            EquipmentPanel(equipment)

    @ui.refreshable_method
    def _recent_activity(self) -> None:
        entries = self._activity.value
        if entries is not None:
            with Panel('Actividad reciente'):
                ActivityTable(entries, today=self.services.clock.today())
                Button('Ver todos los registros', href=Route.ACTIVITY)
