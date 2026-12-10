"""Sistema antirrobo con arcos de etiquetas en la salida (ampliación del 02/12/2026).

Detectar un robo solo con cámaras no es viable aquí: YOLO reconoce personas y objetos, no la intención
de esconder un producto, y hacerlo exigiría modelos de reconocimiento de acciones entrenados con vídeos
de hurtos que no tenemos. Lumina usa lo que emplean los supermercados: **etiquetas antirrobo** (EAS o
RFID) en los productos caros y un **arco** en la salida. Cobrar un producto en caja desactiva su etiqueta;
si una etiqueta activa cruza el arco:

1. se abre una alerta «Posible robo» en la zona del arco, con el producto y la última imagen analizada
   de la cámara que lo enfoca (si en ella YOLO vio a alguien);
2. suena la alarma del arco (modo automático), como el LED y la alarma con el movimiento;
3. todo queda en Registros.

**Robo o falsa alarma (revisión del 09/12/2026).** Muchas alarmas de un arco no son robos: la cajera
no desactivó la etiqueta. Por eso el aviso se cruza con las ventas: si ese producto se cobró en una caja
en los últimos :attr:`AntiTheftController.SALE_WINDOW` (y esa unidad no explica ya otro aviso), la
alerta lo dice («probable falsa alarma») y guarda la venta. El stock **no** cambia al saltar el arco:
seguridad cierra el aviso con «Confirmar robo» (el producto sale del stock y puede quedarse sin stock)
o con «Falsa alarma» (el stock no cambia). Así no se descuenta dos veces lo que ya se vendió. Al cerrar
el último aviso abierto del arco se apaga su alarma.

Los productos sin etiqueta no hacen saltar el arco, como en la realidad. El paso de la etiqueta lo
simula el simulador de cajas (de vez en cuando un cliente sale sin pagar o con la etiqueta de algo que
acaba de pagar) o el personal de seguridad con «Simular robo» y «Simular falsa alarma».
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import ClassVar

from ..models import (
    Actuator,
    ActuatorMode,
    Alert,
    AlertStatus,
    AlertType,
    Gate,
    GateStatus,
    LogCategory,
    PaymentMethod,
    Permission,
    Product,
    Sale,
    TheftVerdict,
    User,
)
from ..repositories import Repositories
from .activity import ActivityLog
from .analysis import FacilityAnalyzer
from .authorization import require_actor
from .clock import Clock
from .errors import NotFoundError, PermissionDeniedError, ValidationError
from .inventory import CheckoutController, InventoryController
from .security import IdGenerator


@dataclass(frozen=True, slots=True)
class TheftEvent:
    """Etiqueta activa detectada en un arco: la alerta abierta y la alarma tras el aviso."""

    gate: Gate
    product: Product
    alert: Alert
    alarm: Actuator | None = None


class AntiTheftController:
    """Arcos antirrobo: estado, detección de etiquetas activas y simulación de un robo."""

    CAPTURE_AGE: ClassVar[timedelta] = timedelta(minutes=1)
    """Antigüedad máxima de la imagen de la cámara del arco que acompaña a la alerta."""
    SALE_WINDOW: ClassVar[timedelta] = timedelta(minutes=10)
    """Tiempo entre el cobro en caja y el paso por el arco en el que el aviso se toma por una etiqueta
    sin desactivar: lo que tarda un cliente en guardar la compra y salir."""

    def __init__(
        self,
        repositories: Repositories,
        clock: Clock,
        activity: ActivityLog,
        inventory: InventoryController,
        rng: random.Random | None = None,
        *,
        checkout: CheckoutController | None = None,
    ) -> None:
        self._repositories = repositories
        self._clock = clock
        self._activity = activity
        self._inventory = inventory
        self._rng = rng or random.Random()
        self._checkout = checkout or CheckoutController(repositories, clock, activity, inventory)

    def gates(self) -> tuple[GateStatus, ...]:
        """Cada arco con su zona, su alarma y su último aviso de posible robo."""
        config = self._repositories.config.load()
        actuators = {actuator.id: actuator for actuator in self._repositories.actuators.list_all()}
        thefts = sorted(
            (alert for alert in self._repositories.alerts.list_all() if alert.type is AlertType.THEFT),
            key=lambda alert: alert.created_at,
            reverse=True,
        )
        return tuple(
            GateStatus(
                gate=gate,
                zone=FacilityAnalyzer.zone(config, gate.zone_id),
                alarm=actuators.get(gate.alarm_id) if gate.alarm_id else None,
                last_alert=next((alert for alert in thefts if alert.sensor_id == gate.id), None),
            )
            for gate in self._repositories.gates.list_all()
        )

    def pending(self, gate_id: str) -> bool:
        """``True`` si el arco tiene un aviso de posible robo sin atender (ni en revisión ni resuelto)."""
        return any(
            alert.type is AlertType.THEFT and alert.sensor_id == gate_id and alert.status is AlertStatus.PENDING
            for alert in self._repositories.alerts.list_all()
        )

    def detect(self, gate_id: str, product_id: str) -> TheftEvent | None:
        """Un producto cruza el arco ``gate_id`` sin haberse cobrado.

        Devuelve ``None`` si no lleva etiqueta antirrobo (el arco no lo nota). No toca el stock: eso lo
        decide seguridad al confirmar el robo (:meth:`settle`).
        """
        gate = self._repositories.gates.get(gate_id)
        if gate is None:
            raise NotFoundError('El arco antirrobo ya no existe.')
        product = self._repositories.products.get(product_id)
        if product is None:
            raise NotFoundError('El producto ya no existe.')
        if not product.tagged:
            return None
        now = self._clock.now()
        sale = self.paid_sale(product.id)
        description = f'{AlertType.THEFT.label}: {product.name} con la etiqueta activa en el {gate.name.lower()}'
        if sale is not None:
            description += (
                f' · probable falsa alarma: se cobró en la {sale.till.lower()} a las {sale.created_at:%H:%M} '
                f'({sale.id}) y la etiqueta no se desactivó'
            )
        alert = Alert(
            id=IdGenerator.new('alr'),
            type=AlertType.THEFT,
            zone_id=gate.zone_id,
            sensor_id=gate.id,
            created_at=now,
            description=description,
            capture=self._capture(gate),
            product_id=product.id,
            sale_id=sale.id if sale is not None else None,
        )
        self._repositories.alerts.add(alert)
        self._activity.record(
            ActivityLog.SYSTEM_ACTOR, f'Creación de alerta {alert.id}: {alert.description}', LogCategory.ALERT,
        )
        alarm = self._sound_alarm(gate)
        return TheftEvent(gate, product, alert, alarm)

    def paid_sale(self, product_id: str) -> Sale | None:
        """Venta reciente (:attr:`SALE_WINDOW`) con una unidad de ``product_id`` que ningún aviso ha usado.

        Si en un ticket se cobraron dos unidades, explica hasta dos avisos; el tercero ya no.
        """
        now = self._clock.now()
        explained: dict[str, int] = {}
        for alert in self._repositories.alerts.list_all():
            if alert.type is AlertType.THEFT and alert.product_id == product_id and alert.sale_id is not None:
                explained[alert.sale_id] = explained.get(alert.sale_id, 0) + 1
        for sale in self._repositories.sales.recent():
            if sale.created_at > now:
                continue
            if now - sale.created_at > self.SALE_WINDOW:
                break  # de la más reciente a la más antigua: las demás son aún más viejas
            units = sum(line.quantity for line in sale.lines if line.product_id == product_id)
            if units > explained.get(sale.id, 0):
                return sale
        return None

    def forgotten_tags(self) -> tuple[Product, ...]:
        """Productos etiquetados cobrados hace poco cuya etiqueta podría seguir activa (simulador)."""
        return tuple(
            product for product in self._repositories.products.list_all()
            if product.tagged and self.paid_sale(product.id) is not None
        )

    def settle(self, alert_id: str, verdict: TheftVerdict, actor: User) -> Alert:
        """Seguridad cierra un aviso de posible robo: robo confirmado o falsa alarma.

        Solo un robo confirmado saca el producto del stock (y puede dejarlo sin stock). Volver a dar el
        mismo veredicto no cambia nada; dar el contrario a uno ya cerrado se rechaza.
        """
        PermissionDeniedError.require(actor, Permission.MANAGE_ALERTS)
        changed = False
        actor_name = actor.name

        def change(current: Alert) -> Alert:
            nonlocal changed, actor_name
            responsible = require_actor(self._repositories.users, actor, Permission.MANAGE_ALERTS)
            actor_name = responsible.name
            if current.type is not AlertType.THEFT:
                raise ValidationError('Solo los avisos de posible robo se confirman o se descartan.')
            if not current.is_open:
                if current.verdict is verdict:
                    return current
                raise ValidationError('El aviso ya está resuelto.')
            changed = True
            return replace(
                current, status=AlertStatus.RESOLVED, verdict=verdict, handled_by=responsible.name,
                updated_at=self._clock.now(),
            )

        updated = self._repositories.alerts.modify(alert_id, change)
        if updated is None:
            raise NotFoundError('La alerta ya no existe.')
        if not changed:
            return updated
        product = self._repositories.products.get(updated.product_id) if updated.product_id else None
        if verdict is TheftVerdict.CONFIRMED:
            detail = f'{product.name} sale del stock' if product is not None else 'sin producto que descontar'
        else:
            detail = 'etiqueta sin desactivar, el stock no cambia' if updated.probable_false_alarm else \
                'el stock no cambia'
        self._activity.record(actor_name, f'Alerta {updated.id}: {verdict.label} ({detail})', LogCategory.ALERT)
        if verdict is TheftVerdict.CONFIRMED and product is not None:
            self._inventory.take(product.id)
        self._silence_alarm(updated.sensor_id)
        return updated

    def simulate(
        self, actor: User, gate_id: str | None = None, product_id: str | None = None, *, paid: bool = False,
    ) -> TheftEvent:
        """Prueba del arco: un producto etiquetado (al azar, si no se indica) sale sin pagar.

        Con ``paid`` se prueba una falsa alarma: el simulador de cajas cobra una unidad y la etiqueta no
        se desactiva, así que el aviso sale como «probable falsa alarma».
        """
        PermissionDeniedError.require(actor, Permission.MANAGE_ALERTS)
        responsible = require_actor(self._repositories.users, actor, Permission.MANAGE_ALERTS)
        gates = self._repositories.gates.list_all()
        gate = next((item for item in gates if gate_id in (None, item.id)), None)
        if gate is None:
            raise NotFoundError('No hay ningún arco antirrobo configurado.')
        candidates = [
            product for product in self._repositories.products.list_all()
            if product.tagged and product.stock > 0 and product_id in (None, product.id)
        ]
        if not candidates:
            raise ValidationError('No queda ningún producto con etiqueta antirrobo en stock.')
        product = self._rng.choice(candidates)
        if paid:
            self._activity.record(
                responsible.name,
                f'Simulación de falsa alarma en el {gate.name.lower()}: {product.name} cobrado sin desactivar '
                'la etiqueta',
                LogCategory.ALERT,
            )
            self._checkout.simulate(self._rng.choice(CheckoutController.TILLS), {product.id: 1}, PaymentMethod.CARD)
        else:
            self._activity.record(
                responsible.name, f'Simulación de robo en el {gate.name.lower()}: {product.name}', LogCategory.ALERT,
            )
        event = self.detect(gate.id, product.id)
        if event is None:  # pragma: no cover - los candidatos llevan etiqueta
            raise ValidationError('El producto no lleva etiqueta antirrobo.')
        return event

    def _capture(self, gate: Gate) -> str | None:
        """Última imagen de la cámara del arco en la que YOLO vio a alguien, si es reciente."""
        camera = self._repositories.cameras.get(gate.camera_id) if gate.camera_id else None
        if camera is None or camera.capture is None or camera.analyzed_at is None:
            return None
        return camera.capture if self._clock.now() - camera.analyzed_at <= self.CAPTURE_AGE else None

    def _sound_alarm(self, gate: Gate) -> Actuator | None:
        if not gate.alarm_id:
            return None
        changed = False

        def change(current: Actuator) -> Actuator:
            nonlocal changed
            if current.is_on and current.mode is ActuatorMode.AUTOMATIC:
                return current
            changed = True
            return replace(current, is_on=True, mode=ActuatorMode.AUTOMATIC, updated_at=self._clock.now())

        alarm = self._repositories.actuators.modify(gate.alarm_id, change)
        if alarm is not None and changed:
            self._activity.record(
                ActivityLog.SYSTEM_ACTOR, f'{alarm.name}: encendido, modo automático', LogCategory.ACTUATOR,
            )
        return alarm

    def _silence_alarm(self, gate_id: str | None) -> None:
        """Apaga la alarma del arco cuando ya no le queda ningún aviso de posible robo abierto."""
        gate = self._repositories.gates.get(gate_id) if gate_id else None
        if gate is None or not gate.alarm_id or any(
            alert.type is AlertType.THEFT and alert.sensor_id == gate.id and alert.is_open
            for alert in self._repositories.alerts.list_all()
        ):
            return
        changed = False

        def change(current: Actuator) -> Actuator:
            nonlocal changed
            if not current.is_on:
                return current
            changed = True
            return replace(current, is_on=False, updated_at=self._clock.now())

        alarm = self._repositories.actuators.modify(gate.alarm_id, change)
        if alarm is not None and changed:
            self._activity.record(
                ActivityLog.SYSTEM_ACTOR, f'{alarm.name}: apagado, ningún aviso abierto', LogCategory.ACTUATOR,
            )
