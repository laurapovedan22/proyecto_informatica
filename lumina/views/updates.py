"""Alertas en tiempo real en las pantallas abiertas (revisión del 09/12/2026).

Antes, una alerta podía tardar hasta unos 10 s en verse: las reglas se evaluaban cada ``refresh_seconds``
(5 s) y cada pantalla volvía a leer los datos con ese mismo intervalo. Ahora:

1. :class:`lumina.app.LuminaApp` evalúa las reglas cada segundo (:attr:`LiveUpdates.RULES_SECONDS`), así
   que una lectura nueva (de la maqueta, del simulador o de YOLO) abre su alerta casi al instante.
2. Cada vez que se guarda una alerta o un equipo, :class:`LiveUpdates` sube un número de revisión
   (:meth:`lumina.controllers.SupervisionController.watch`). Ocurre en el hilo que guarda, a menudo uno
   de fondo, así que aquí no se toca la interfaz.
3. Cada pantalla abierta mira esa revisión cuatro veces por segundo con su propio temporizador
   (:meth:`LiveUpdates.follow`) y, si ha cambiado, relee sus datos: la lista de Supervisión, el aviso
   «Nueva alerta», el contador del menú, el aviso del dashboard y los equipos (la alarma que acaba de
   sonar). Lo hace dentro de la página, con su sesión, para que se siga comprobando el permiso.

La relectura periódica de cada ``refresh_seconds`` se mantiene para lo que escriben otros procesos.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import ClassVar

from nicegui import ui

from ..controllers import Services


class LiveUpdates:
    """Número de revisión de las alertas y los equipos, compartido por todas las pantallas abiertas."""

    CHECK_SECONDS: ClassVar[float] = 0.25
    """Cada cuánto mira una pantalla si hay alertas o equipos nuevos (solo compara dos números)."""
    RULES_SECONDS: ClassVar[float] = 1.0
    """Intervalo máximo de evaluación de las reglas (si ``refresh_seconds`` es menor, se usa ese)."""

    def __init__(self) -> None:
        self._revision = 0
        self._lock = threading.Lock()
        self._connected = False

    @property
    def revision(self) -> int:
        return self._revision

    def connect(self, services: Services) -> None:
        """Empieza a contar los cambios de alertas y equipos (una sola vez)."""
        if not self._connected:
            services.supervision.watch(self.changed)
            self._connected = True

    def changed(self) -> None:
        """Se ha guardado una alerta o un equipo. Se puede llamar desde cualquier hilo."""
        with self._lock:
            self._revision += 1

    def follow(self, on_change: Callable[[], object]) -> ui.timer:
        """En la página que se está construyendo, llama a ``on_change`` cuando cambien alertas o equipos."""
        seen = self._revision

        def check() -> None:
            nonlocal seen
            if self._revision != seen:
                seen = self._revision
                on_change()

        return ui.timer(self.CHECK_SECONDS, check)
