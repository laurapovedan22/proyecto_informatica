"""Cámaras, sensores, alertas y control de equipos (H2.1, H2.4, H3.2–H3.4)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from ..models import (
    Actuator,
    ActuatorMode,
    ActuatorType,
    Alert,
    AlertStatus,
    AlertType,
    CameraFeed,
    LogCategory,
    Permission,
    SupervisionSnapshot,
    User,
    ZoneActuator,
    ZoneAlert,
)
from ..repositories import Repositories
from .activity import ActivityLog
from .analysis import FacilityAnalyzer
from .antitheft import AntiTheftController
from .authorization import require_actor
from .clock import Clock
from .errors import NotFoundError, PermissionDeniedError, ValidationError
from .headcount import HeadcountFusion
from .readings import ReadingFilter
from .rules import RulesController


class SupervisionController:
    """Construye la instantánea que muestra la página protegida por SUPERVISE."""

    def __init__(
        self,
        repositories: Repositories,
        clock: Clock,
        rules: RulesController,
        activity: ActivityLog,
        antitheft: AntiTheftController | None = None,
        *,
        readings: ReadingFilter | None = None,
    ) -> None:
        self._antitheft = antitheft
        self._readings = readings or ReadingFilter()
        self._activity = activity
        self._repositories = repositories
        self._clock = clock
        self._rules = rules

    def watch(self, listener: Callable[[], object]) -> None:
        """Avisa a ``listener`` en cuanto se guarda una alerta o un equipo, la cree quien la cree.

        Las crean las reglas, el arco antirrobo o el personal, a menudo en hilos de fondo: ``listener``
        se llama desde el hilo que guarda (ver :meth:`~lumina.repositories.interfaces.Repository.subscribe`).
        """
        self._repositories.alerts.subscribe(listener)
        self._repositories.actuators.subscribe(listener)

    def snapshot(self) -> SupervisionSnapshot:
        config = self._repositories.config.load()
        sensors = self._repositories.sensors.list_all()
        cameras = self._repositories.cameras.list_all()
        now = self._clock.now()
        health = self._readings.health(config, sensors, now)
        zone_ids = dict.fromkeys(
            [zone.id for zone in config.zones]
            + [sensor.zone_id for sensor in sensors]
            + [camera.zone_id for camera in cameras]
        )
        motion = {
            zone_id: FacilityAnalyzer.motion(FacilityAnalyzer.zone(config, zone_id), health) for zone_id in zone_ids
        }
        return SupervisionSnapshot(
            cameras=tuple(
                CameraFeed(camera, motion[camera.zone_id].zone, motion[camera.zone_id]) for camera in cameras
            ),
            zones=tuple(motion.values()),
            sensors=health,
            alerts=self.alerts(),
            actuators=self.equipment(),
            last_reading_at=FacilityAnalyzer.latest_update(sensors),
            headcount=HeadcountFusion.count(
                FacilityAnalyzer.zone(config, config.main_zone_id), cameras, now, config.max_reading_age_minutes,
            ),
            gates=self._antitheft.gates() if self._antitheft is not None else (),
        )

    def equipment(self) -> tuple[ZoneActuator, ...]:
        """Estados consultables también por gerencia, sin acciones de control, con el nombre de su zona."""
        config = self._repositories.config.load()
        return tuple(
            ZoneActuator(actuator, FacilityAnalyzer.zone(config, actuator.zone_id))
            for actuator in self._repositories.actuators.list_all()
        )

    def alerts(self) -> tuple[ZoneAlert, ...]:
        """Listado completo con zona; las fechas y el responsable se conservan en cada alerta."""
        config = self._repositories.config.load()
        alerts = sorted(self._repositories.alerts.list_all(), key=lambda item: item.created_at, reverse=True)
        return tuple(ZoneAlert(alert, FacilityAnalyzer.zone(config, alert.zone_id)) for alert in alerts)

    def open_alerts(self) -> tuple[ZoneAlert, ...]:
        return tuple(item for item in self.alerts() if item.alert.is_open)

    def update_alert(self, alert_id: str, status: AlertStatus, actor: User) -> Alert:
        """Revisión o resolución atómica con el usuario vigente como responsable (H3.4)."""
        PermissionDeniedError.require(actor, Permission.MANAGE_ALERTS)
        if status not in (AlertStatus.IN_REVIEW, AlertStatus.RESOLVED):
            raise ValidationError('Solo se puede marcar En revisión o Resuelta.')

        changed = False
        actor_name = actor.name

        def change(current: Alert) -> Alert:
            nonlocal changed, actor_name
            responsible = require_actor(self._repositories.users, actor, Permission.MANAGE_ALERTS)
            actor_name = responsible.name
            if current.status is status:
                return current
            if not current.is_open:
                raise ValidationError('La alerta ya está resuelta.')
            if status is AlertStatus.RESOLVED and current.type is AlertType.THEFT:  # revisión del 09/12/2026
                raise ValidationError('Indica si el aviso de posible robo fue un robo o una falsa alarma.')
            changed = True
            return replace(current, status=status, handled_by=responsible.name, updated_at=self._clock.now())

        updated = self._repositories.alerts.modify(alert_id, change)
        if updated is None:
            raise NotFoundError('La alerta ya no existe.')
        if changed:
            self._activity.record(actor_name, f'Alerta {updated.id}: {status.label}', LogCategory.ALERT)
        return updated

    def set_actuator(self, actuator_id: str, on: bool, actor: User) -> Actuator:
        """Un control manual fija el estado y pasa a modo manual, aunque ya tuviera ese estado."""
        return self._change_actuator(actuator_id, actor, on=on, mode=ActuatorMode.MANUAL)

    def set_automatic(self, actuator_id: str, actor: User) -> Actuator:
        """Devuelve un ventilador al control automático y evalúa inmediatamente las reglas."""
        updated = self._change_actuator(actuator_id, actor, on=None, mode=ActuatorMode.AUTOMATIC)
        self._rules.evaluate()
        return self._repositories.actuators.get(updated.id) or updated

    def _change_actuator(
        self, actuator_id: str, actor: User, *, on: bool | None, mode: ActuatorMode,
    ) -> Actuator:
        PermissionDeniedError.require(actor, Permission.CONTROL_ACTUATORS)

        changed = False
        actor_name = actor.name

        def change(current: Actuator) -> Actuator:
            nonlocal changed, actor_name
            actor_name = require_actor(self._repositories.users, actor, Permission.CONTROL_ACTUATORS).name
            if mode is ActuatorMode.AUTOMATIC and current.type is not ActuatorType.FAN:
                raise ValidationError('Solo los ventiladores ofrecen volver a automático.')
            state = current.is_on if on is None else on
            if (current.is_on, current.mode) == (state, mode):
                return current
            changed = True
            return replace(current, is_on=state, mode=mode, updated_at=self._clock.now())

        updated = self._repositories.actuators.modify(actuator_id, change)
        if updated is None:
            raise NotFoundError('El equipo ya no existe.')
        if changed:
            state = 'encendido' if updated.is_on else 'apagado'
            automatic = 'automático' if updated.mode is ActuatorMode.AUTOMATIC else 'manual'
            self._activity.record(actor_name, f'{updated.name}: {state}, modo {automatic}', LogCategory.ACTUATOR)
        return updated
