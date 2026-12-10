# Entrega del Sprint 4 de Lumina

Proyecto de Ingeniería Informática 1 · Universidad Europea · curso 2026-27.
**Fechas:** del 30 de noviembre al 13 de diciembre de 2026, ambos incluidos.
**Planificación:** tres historias y 22 horas (8 + 8 + 6). **Entrega final de la fase 1: 13 de diciembre.**

Se parte de una copia de la entrega auditada del Sprint 3. Se añaden únicamente históricos,
registro de actividad, adaptación/permisos y validación final. Los documentos y funciones
anteriores se mantienen, incluido el bloqueo tras tres contraseñas incorrectas seguidas que
se añadió al Sprint 1 el 29/10/2026; sus intentos, bloqueos y desbloqueos se anotan además
en el registro de actividad. No se añade maqueta física, base de datos ni nuevas funciones de fase 2.
El 04/11/2026 se incorporaron, igual que en los Sprints 2 y 3, superadministrador, cámaras con
vídeo real y datos en vivo, que aquí alimentan también los históricos; se describen en
[su apartado](#ampliación-del-04112026-superadministrador-cámaras-con-vídeo-y-datos-en-vivo).
El 02/12/2026 se integró además el análisis de imagen con YOLO que el Sprint 3 incorporó el
18/11/2026, con las correcciones de sus revisiones del 18/11 y del 25/11; esta carpeta se había
creado antes y no los tenía ([su apartado](#integración-del-02122026-análisis-de-imagen-con-yolo-del-sprint-3)).
Ese mismo día se cerró la **versión final** con tres retos más: caja e inventario con avisos de
stock, recuento de personas en la tienda con YOLO sin contar dos veces a nadie y un sistema
antirrobo con avisos ([su apartado](#versión-final-del-02122026-caja-e-inventario-recuento-de-personas-y-antirrobo)).
El 09/12/2026 se aplicaron los comentarios del profesor sobre esa versión: alertas al instante,
sin YOLO en el parking, una lectura con ruido ya no deja el parking a 0, vídeos e imágenes solo con
sesión y un antirrobo que distingue el robo de la falsa alarma
([su apartado](#revisión-del-09122026-comentarios-del-profesor)).

## Trazabilidad con el Product Backlog

| Historia | Responsable | Horas | Criterio de aceptación literal | Dónde está implementado | Tests que lo prueban |
| --- | --- | ---: | --- | --- | --- |
| **H4.1 · RF-12 · Importante** | Laura Poveda | 8 | «Las cuatro variables permiten consultar hoy y ayer; la gráfica, máximo y últimas lecturas corresponden al periodo elegido.» | `HistoryController`, `HistorySeries`, `HistorySnapshot`, `HistoryPage`, `BarChart`; `/historicos`. | `test_historicos_filtran_grafica_maximo_y_ultimas_lecturas`, `test_historicos_dias_disponibles_vacios_y_afluencia`, `test_pantalla_historicos_coherente_para_cada_variable_y_periodo`. |
| **H4.2 · RF-13 · Importante** | Alejandro Majado | 8 | «Un inicio de sesión y una acción crítica quedan registrados con fecha, usuario y tipo; solo Administración consulta los logs.» | `ActivityLog`, `LogRepository`, `JsonLogRepository`, `ActivityLogPage`, `ActivityTable`, dashboard; `/registros`. | `test_cada_operacion_confirmada_registra_fecha_usuario_accion_y_categoria`, `test_solo_administracion_consulta_registros_incluso_tras_cambio_de_rol`, `test_registros_filtran_categoria_y_dashboard_muestra_actividad_y_conectados`, `test_cerrar_ventana_registra_salida`, `test_intentos_fallidos_bloqueo_y_desbloqueo_quedan_registrados_sin_desbordar`. |
| **H4.3 · RNF-01 / RNF-02 · Importante** | Alejandro Majado | 6 | «Las vistas se adaptan a móvil y escritorio; cada rol ve solo sus controles autorizados y la entrega final queda validada.» | `Theme`, páginas protegidas, rutas/menús y controles; `docs/validacion-final.md`. | `test_todas_las_rutas_menus_y_controles_por_perfil`, `test_contrato_responsive_movil_y_escritorio`, `test_matriz_de_controles_autorizados_en_controlador`, `test_registros_abiertos_pierden_acceso_al_revocar_permiso`, `test_sesion_rechaza_cuentas_corruptas_sin_autorizar_con_cache`. |

Las pruebas se encuentran en [test_sprint4.py](../tests/test_sprint4.py) y
[test_sprint4_ui.py](../tests/test_sprint4_ui.py). Los esquemas se verifican en
[test_schemas.py](../tests/test_schemas.py), junto con todas las regresiones anteriores.

## Tareas del anteproyecto

- [x] **4.1.1.** Evolución de temperatura/humedad y aforo/parking por día y hora; variable y
  periodo independientes, máximo con su hora y últimas tres lecturas. Incluye picos de afluencia.
- [x] **4.1.2.** Acceso para Gerente y Administrador; también Seguridad, por la decisión razonada más abajo.
- [x] **4.2.1.** Registro automático de sesiones y actuadores, ampliado a todas las operaciones existentes.
- [x] **4.2.2.** Tabla de registros con categoría/filtro y contador de conectados para Administración;
  el dashboard incorpora las cinco acciones más recientes.
- [x] **4.3.1.** Estilos compartidos para móvil (390 px) y escritorio (1200 px), paneles flexibles,
  formularios apilados y tablas con desplazamiento horizontal local.
- [x] **4.3.2.** Gerente sin botones de control ni administración; Seguridad sin administración
  ni configuración. Las rutas y los controladores revalidan el acceso.

## Guion de demostración

El [guion completo de validación final](validacion-final.md#guion-completo-de-la-demostración-final)
incluye preparación, cuentas, simulador, todas las historias H1.1–H4.3, cifras esperadas y
comprobación visual manual. Los tests no abren ventanas, navegadores ni PyInstaller; el ejecutable de la
versión final se construyó aparte y se comprobó en modo servidor, sin abrir ventana.
La simulación de NiceGUI comprueba componentes y eventos; la comprobación visual real queda
expresamente pendiente para esa demostración, conforme a la restricción recibida.

## Definición de hecho

- [x] Tres criterios literales implementados, trazados y con pruebas de aceptación.
- [x] Sprints anteriores conservados, incluidas sus correcciones de auditoría.
- [x] MVC, páginas como clases, componentes reutilizables y controladores sin NiceGUI.
- [x] Interfaz solo Python y estilos con `Theme`/`Palette`, sin inyección HTML, CSS ni JavaScript.
- [x] `self.live(...)` para datos cambiantes y `actor()`/`act()` para acciones; los refrescos
  no reconstruyen los selectores ni pisan los borradores existentes.
- [x] Permisos revalidados por ruta, en cada acción/refresco y en las transacciones de escritura.
- [x] Registro atómico, lectura estricta, máximo 1000 entradas, orden por fecha y desempate estable.
- [x] Fallos del registro aislados de las acciones ya confirmadas; diagnóstico sin secretos.
- [x] Esquema de registros y documentación JSON regenerada; pruebas de lectura/escritura.
- [x] `CURRENT_SPRINT = 4`; las funciones del perfil son accesos directos.
- [x] Nombre `Lumina Sprint 4`, identificador `es.lumina.sprint4` y versión `0.4.0`.
- [x] Python 3.13 con NiceGUI 3.18 y 3.19, conservando compatibilidad ≥3.11 y sin PEP 695.
- [x] Análisis de imagen con YOLO y revisiones del Sprint 3 integrados; sus alertas, en Registros.
- [x] README, arquitectura, UML y tabla de validación de los 15 criterios actualizados.
- [x] Versión final: caja e inventario con avisos de stock, recuento de personas con YOLO y antirrobo,
  con sus pruebas, esquemas y documentación; ejecutable regenerado y comprobado.

Comandos desde esta carpeta, con el entorno del Sprint 1 (NiceGUI 3.18, sin YOLO) y con un
entorno con YOLO (`.venv` creado con `requirements-dev.txt`, como indica el README; NiceGUI 3.19):

```bash
../lumina-sprint1/.venv/bin/python -m pytest -q -p no:cacheprovider
../lumina-sprint1/.venv/bin/mypy
../lumina-sprint1/.venv/bin/ruff check .
.venv/bin/python -m pytest -q -p no:cacheprovider   # con YOLO real y NiceGUI 3.19
.venv/bin/mypy
```

**Resultado de la versión final (02/12/2026): 744 tests superados** con YOLO real y NiceGUI 3.19; con el
entorno del Sprint 1, **730 superados y 14 omitidos** (los que necesitan YOLO u OpenCV de verdad). mypy
estricto sin errores en 100 ficheros con los dos entornos; ruff sin incidencias. El ejecutable se
regeneró y se comprobó en modo servidor, sin abrir ventana
([validación final](validacion-final.md#resultado-de-las-herramientas)).

Resultado tras la integración de YOLO del 02/12/2026: **626 tests superados** con YOLO real
y NiceGUI 3.19; con el entorno del Sprint 1, 622 superados y 4 omitidos (los que necesitan YOLO u OpenCV de
verdad). Son los 574 anteriores, 51 del análisis de imagen y de las revisiones del Sprint 3 (47 de YOLO,
1 de NiceGUI 3.19 y 3 de tildes y diálogos) y 1 de la integración con el registro de actividad.
mypy estricto sin errores en 88 ficheros con los dos entornos; ruff sin incidencias. No se ha arrancado la
aplicación nativa, navegadores ni PyInstaller.

Antes de la integración: 574 tests superados (67,3 s) con el entorno del Sprint 1 (los 525 de la entrega
y 49 de la ampliación del 04/11/2026); mypy sin errores en 82 ficheros. Con NiceGUI 3.19, que es la
versión que instala hoy `requirements.txt`, fallaba
`test_alert_details_review_resolution_and_equipment_controls` (2 fallos y 2 errores), el defecto que
el Sprint 3 ya había corregido el 18/11/2026.

### Auditoría y regresiones

| Escenario auditado | Solución | Pruebas |
| --- | --- | --- |
| Periodo equivocado o mezcla de días | Una sola lectura del JSON produce serie, días y picos; filtrar antes de agregar. | `test_historicos_filtran_grafica_maximo_y_ultimas_lecturas`, `test_pantalla_historicos_coherente_para_cada_variable_y_periodo`. |
| NaN, infinitos, negativos y desbordamiento numérico | Omitir no finitos con aviso; barras con origen para negativos; desbordamiento convertido a error de datos. | `test_historicos_omiten_no_finitos_sin_contaminar_estadisticas`, `test_historicos_lecturas_no_finitas_y_temperaturas_negativas`, `test_historico_con_numero_desbordado_se_rechaza_con_error_de_datos`. |
| JSON inicial ausente/incompleto | Página construible con `LiveData.value=None`, aviso y reintento; sin inventar datos. | `test_datos_iniciales_ausentes_o_danados_no_rompen_paginas_y_se_recuperan`, `test_registro_ausente_se_crea_y_malformado_no_se_pisa`. |
| Registro dañado, disco no disponible o excepción inesperada | `ActivityLog.record` aísla las excepciones ordinarias después de confirmar; registra diagnóstico. | `test_fallar_el_registro_no_invalida_ninguna_accion_principal`, `test_reglas_y_accion_manual_siguen_funcionando_con_registro_corrupto`. |
| Escrituras simultáneas y rotación | Cerrojo compartido por ruta; leer, añadir, recortar y guardar en una transacción. | `test_registro_concurrente_entre_repositorios_no_pierde_entradas`, `test_registro_concurrente_al_rotar_conserva_todas_las_entradas_nuevas`, `test_registro_retiene_mil_mas_recientes_y_ordena_empates`. |
| Nombre/rol obsoleto y permisos retirados | Actor vigente dentro de transacción; consulta del registro reautoriza; la vista revalida cada evento. | `test_registro_usa_nombre_vigente_del_responsable`, `test_consultas_revalidan_cuenta_vigente`, `test_registros_abiertos_pierden_acceso_al_revocar_permiso`, `test_sesion_rechaza_cuentas_corruptas_sin_autorizar_con_cache`. |
| Refrescos que alteran selecciones o borradores | Controles fuera de los bloques refrescables; se mantienen filtro/variable/día. | `test_refrescos_nuevos_conservan_seleccion_y_releen_json`, más las regresiones de formulario de Sprint 3. |
| Intentos fallidos repetidos para desplazar entradas antiguas del registro | Solo se anotan los intentos que cuentan (tres por cuenta hasta el desbloqueo); no los de cuentas bloqueadas ni los de correos inexistentes. Nunca se anota la contraseña tecleada. | `test_intentos_fallidos_bloqueo_y_desbloqueo_quedan_registrados_sin_desbordar`, `test_cada_operacion_confirmada_registra_fecha_usuario_accion_y_categoria`, `test_fallar_el_registro_no_invalida_ninguna_accion_principal`. |

## Ampliación del 04/11/2026: superadministrador, cámaras con vídeo y datos en vivo

Las mismas tres mejoras del Sprint 2, integradas con las reglas del Sprint 3 y con los históricos y el registro de actividad del Sprint 4:

| Mejora | Qué se ha hecho | Dónde | Tests |
| --- | --- | --- | --- |
| **Superadministrador** | Nuevo perfil `superadmin` («Superadministrador») con todos los permisos, incluido el nuevo `gestionar_administradores`. Jerarquía: cada cuenta solo gestiona cuentas, y asigna perfiles, de rango inferior. **Los administradores no se pueden modificar entre sí** ni dar de alta o ascender administradores; el superadministrador gestiona sus perfiles y permisos, sus datos, su activación («cerrar la cuenta») y su desbloqueo. Nadie modifica ni asigna el perfil de superadministrador desde la aplicación. Se comprueba en el controlador, con las cuentas vigentes y dentro de la transacción; «Usuarios» solo muestra controles en las filas gestionables y el aviso de cuentas bloqueadas solo cuenta las que quien mira puede desbloquear. | [enums.py](../lumina/models/enums.py) (`Role.can_manage`, `assignable_roles`), [entities.py](../lumina/models/entities.py) (`User.can_manage`), [users.py](../lumina/controllers/users.py), [pages/users.py](../lumina/views/pages/users.py), [pages/dashboard.py](../lumina/views/pages/dashboard.py), [usuarios.json](../data/usuarios.json) | En [test_controllers.py](../tests/test_controllers.py): `test_admins_cannot_modify_other_admins`, `test_nobody_modifies_the_superadmin_from_the_list`, `test_only_the_superadmin_grants_the_admin_role`, `test_the_superadmin_role_is_never_assigned`, `test_the_superadmin_manages_admin_accounts`, `test_the_hierarchy_uses_the_current_accounts`, `test_two_superadmins_cannot_modify_each_other`, `test_counts_only_warn_about_accounts_the_viewer_can_unlock`. En [test_ui.py](../tests/test_ui.py): `test_admins_see_other_admins_without_being_able_to_touch_them`, `test_the_superadmin_manages_admin_accounts_and_permissions`. |
| **Cámaras funcionales** | Cada cámara reproduce en bucle, sin sonido ni controles, un vídeo real de videovigilancia: el interior de una tienda para la cámara 1 y un aparcamiento para la cámara 2 (grabaciones de dominio público en Wikimedia Commons). *Desde la integración del 02/12/2026 usan las copias locales de `assets/camaras/`, como el Sprint 3 desde el 18/11/2026.* Rótulo «EN DIRECTO», hora sobreimpresa que avanza cada segundo y aviso «Sin señal de vídeo» si no se puede reproducir. Los refrescos solo cambian los rótulos: el vídeo no se reinicia. | [components/camera.py](../lumina/views/components/camera.py), [pages/supervision.py](../lumina/views/pages/supervision.py), [sensores.json](../data/sensores.json) › `camaras[].url` | En [test_supervision_ui.py](../tests/test_supervision_ui.py): `test_cameras_play_a_supermarket_surveillance_video`, `test_refreshes_update_camera_captions_without_restarting_the_video`, `test_a_camera_that_loses_its_signal_says_so`, `test_the_camera_clock_ticks_every_second`, `test_a_camera_without_url_keeps_the_simulated_view`. |
| **Datos en vivo** | `LiveSimulator` genera lecturas verosímiles en cada refresco dentro de la propia aplicación: temperatura y humedad con ciclo diario, aforo y parking según la afluencia de cada hora, coches en el acceso y detecciones esporádicas, todas con su hora actual. Respeta los sensores sin lectura, en error o desactualizados y cede el control a cualquier otra fuente (maqueta IoT o simulador de terminal) durante dos minutos desde su última escritura. Se ejecuta en un hilo mediante `BackgroundCycle`; `LUMINA_SIMULATION=false` la desactiva. | [controllers/simulation.py](../lumina/controllers/simulation.py), [app.py](../lumina/app.py) (`BackgroundCycle`), [settings.py](../lumina/settings.py) | [test_live_simulation.py](../tests/test_live_simulation.py) (17 casos, entre ellos `test_demo_scenarios_keep_priority_over_the_live_simulation` y `test_live_motion_in_a_restricted_zone_raises_a_single_alert`) y, en [test_supervision_ui.py](../tests/test_supervision_ui.py), `test_the_live_simulation_refreshes_the_screens_by_itself`. |
| **Muestras horarias del histórico** | Tras cada ciclo, `HistoryRecorder` guarda con las lecturas operativas la muestra de la hora en curso (`HH:00`) de aforo, parking, temperatura y humedad; se actualiza como mucho una vez por minuto y al cambiar de hora empieza otra. Una variable sin lecturas operativas no se anota y se conservan como máximo 5000 lecturas. «Hoy» crece en directo en Históricos. | [controllers/history.py](../lumina/controllers/history.py) (`HistoryRecorder`), [json_repositories.py](../lumina/repositories/json_repositories.py) (`JsonReadingRepository.record`), [app.py](../lumina/app.py) | En [test_live_simulation.py](../tests/test_live_simulation.py): `test_live_data_add_an_hourly_sample_to_today`, `test_variables_without_operational_readings_are_not_recorded`, `test_the_history_keeps_a_bounded_number_of_readings`, `test_each_live_cycle_simulates_and_samples_the_history`. En [test_sprint4_ui.py](../tests/test_sprint4_ui.py): `test_los_datos_en_vivo_crecen_en_historicos`. |

Fuentes de vídeo (dominio público; se pueden sustituir por la URL de cualquier cámara en
`sensores.json`): [HD CCTV Camera video · retail store](https://commons.wikimedia.org/wiki/File:HD_CCTV_Camera_video_3MP_4MP_iProx_CCTV_HDCCTVCameras.net_retail_store.webm)
y [BLK-HDPTZ12 Security Camera Parking Lot Surveillance Video](https://commons.wikimedia.org/wiki/File:BLK-HDPTZ12_Security_Camera_Parking_Lot_Surveillance_Video.webm).
Se usa su versión de 480p en WebM (VP9), compatible con la ventana de escritorio en macOS,
Windows y Linux. Desde el 02/12/2026 esas versiones están en `assets/camaras/` y `sensores.json`
apunta a `/assets/camaras/tienda.webm` y `parking.webm`.

Integración con los Sprints 3 y 4: las reglas evalúan las lecturas simuladas como las de la
maqueta (una detección en zona restringida abre una alerta, una sola abierta por sensor; la
temperatura mueve el ventilador automático) y lo anotan en Registros como **Sistema**. Los
escenarios del simulador de terminal mandan sobre la simulación durante dos minutos desde su
última escritura. El superadministrador tiene todos los permisos, también Registros; los cambios
que hace sobre administradores quedan registrados con su nombre en la categoría Usuarios.
`test_matriz_de_controles_autorizados_en_controlador` recorre ya los cuatro perfiles.

## Integración del 02/12/2026: análisis de imagen con YOLO del Sprint 3

Esta carpeta se creó a partir del Sprint 3 del 04/11/2026. Después, el Sprint 3 recibió el análisis
de imagen con YOLO (18/11/2026) y la revisión del 25/11/2026, que no habían llegado aquí: ninguno de
sus cambios estaba en el Sprint 4. Se han integrado con una fusión a tres bandas cuya base común es
la copia del Sprint 3 del 04/11/2026, conservando todo lo del Sprint 4. 28 ficheros se fusionaron
sin conflictos; en 12 (aplicación, servicios, reglas, interfaces, estado, formato, paquetes,
`pyproject.toml`, README y UML) se resolvieron a mano para que convivan las dos partes. El detalle
funcional de YOLO está en el [Sprint 3](sprint-3.md#ampliación-del-18112026-análisis-de-imagen-con-yolo).

| Qué se integra | Detalle | Tests |
| --- | --- | --- |
| **Análisis de imagen con YOLO** | `VisionController` (ciclo en segundo plano), `YoloPersonDetector` y `VideoFrameReader` (ultralytics y OpenCV, cargados al usarse), `FileCaptureRepository` (imágenes marcadas en `capturas/`), regla `persona_zona_restringida` en `RulesController`, piloto rojo e imagen analizada en Supervisión, imagen en cada alerta de cámara, campos opcionales en los esquemas, `scripts/analizar_imagen.py`, `LUMINA_VISION`/`LUMINA_YOLO_MODEL` y `ultralytics` en `requirements.txt`. El ejecutable seguía sin YOLO hasta la versión final, que lo incluye con OpenCV (ver debajo). | [test_vision.py](../tests/test_vision.py) y [test_vision_ui.py](../tests/test_vision_ui.py), entre ellos `test_a_person_in_a_restricted_zone_lights_the_led_and_opens_an_alert_with_the_image`, `test_real_yolo_sees_the_shoppers_of_the_almacen_camera_and_the_rules_react`, `test_the_live_analysis_turns_on_the_led_and_warns_security`, `test_the_manager_never_sees_cameras_nor_images` y `test_importing_lumina_does_not_load_yolo_or_opencv`. |
| **Vídeos locales** | `assets/camaras/tienda.webm` y `parking.webm`: se ven sin conexión y YOLO analiza el mismo fichero (Wikimedia rechaza que un programa descargue sus vídeos). | `test_cameras_play_a_supermarket_surveillance_video`, `test_the_frame_reader_uses_the_videos_served_by_the_application`. |
| **Revisión del 18/11/2026 (NiceGUI 3.19)** | `ProtectedPage.act_async` muestra los avisos y relee los datos (`then=`) en la página y no en el botón pulsado, que un refresco puede haber borrado. | `test_async_actions_survive_a_refresh_while_they_run` y, con NiceGUI 3.19, `test_alert_details_review_resolution_and_equipment_controls`. |
| **Revisión del 25/11/2026** | Cerrar la pestaña con un diálogo abierto ya no deja un error en el registro; los rótulos de las imágenes marcadas escriben tildes y eñes. | `test_closing_the_page_with_a_dialog_open_leaves_no_error`, `test_closing_the_page_with_the_analyzed_image_open_leaves_no_error`, `test_the_marked_image_writes_accents_and_enes`. |
| **Registro de actividad (adaptación)** | La alerta de una cámara pasa por el mismo `RulesController._create_alert` que la de un sensor, así que queda anotada como «Sistema» en la categoría Alerta, igual que el encendido automático del LED y la alarma, sin repetirse mientras siga abierta. | `test_alerta_de_camara_yolo_queda_en_registros_como_sistema` (nuevo). |

Otras adaptaciones:

- **Composición.** `Services` tiene a la vez `recorder` (muestras horarias del histórico) y `vision`.
  `LuminaApp` mantiene el ciclo de datos en vivo del Sprint 4 (simulación y muestra horaria) y añade
  el ciclo de análisis de imagen.
- **Tests de pantalla de YOLO.** El Sprint 4 fija el reloj también en la interfaz, así que las horas
  del 14/10/2026 se muestran como «Hoy · 14:30». Se ajustaron tres expectativas de
  `test_vision_ui.py`, igual que se hizo con las de los Sprints 2 y 3.
- **Históricos.** El recuento de personas de YOLO no alimenta el aforo ni los históricos: el aforo
  sigue viniendo de los contadores (H2.2) y YOLO solo actúa en las zonas restringidas, como en el Sprint 3.
- **Documentación.** [sprint-3.md](sprint-3.md) pasa a ser la versión final de esa entrega (la copia
  anterior era del 29/10/2026) y se añaden sus capturas de YOLO. README, arquitectura, UML (apartado f),
  esquemas JSON y [validación final](validacion-final.md) incluyen el análisis de imagen.
- **Identificación.** Se mantienen `Lumina Sprint 4`, `es.lumina.sprint4` y la versión `0.4.0`.

## Versión final del 02/12/2026: caja e inventario, recuento de personas y antirrobo

Tres retos añadidos al cierre del proyecto, fuera de las historias del Product Backlog. Se apoyan en lo
que ya existía: permisos revalidados en el controlador y dentro de la transacción, escritura atómica de
los JSON, registro de actividad, reglas con actor «Sistema», avisos en pantalla y el ciclo de YOLO.

| Reto | Qué se ha hecho | Dónde | Tests |
| --- | --- | --- | --- |
| **Caja e inventario** | Nuevo perfil **Cajero** (`cajero`: dashboard, históricos, inventario y caja). En **Caja** (`/caja`) se arma el ticket (caja, productos, unidades, efectivo o tarjeta) y al cobrar se descuenta el stock en la misma transacción que guarda la venta; nunca se vende más de lo que hay, y si guardar la venta falla se devuelve el stock. Solo se ofrecen productos con stock. **Inventario** (`/inventario`) muestra stock, mínimo, estado (Disponible, Stock bajo, Sin stock) y etiqueta antirrobo de cada producto, las ventas e importe de hoy, los más vendidos y las últimas ventas; Administración repone desde un diálogo. Cada venta y reposición queda en Registros (categorías Ventas e Inventario). | [inventory.py](../lumina/controllers/inventory.py) (`InventoryController`, `CheckoutController`), [pages/checkout.py](../lumina/views/pages/checkout.py), [pages/inventory.py](../lumina/views/pages/inventory.py), [components/store.py](../lumina/views/components/store.py), [inventario.json](../data/inventario.json), [ventas.json](../data/ventas.json) | En [test_store.py](../tests/test_store.py): `test_a_sale_lowers_the_stock_saves_the_ticket_and_is_logged`, `test_a_sale_never_sells_more_than_the_stock_and_changes_nothing`, `test_store_controls_are_authorized_in_the_controller`, `test_a_deactivated_cashier_can_no_longer_sell`. En [test_store_ui.py](../tests/test_store_ui.py): `test_the_cashier_charges_a_ticket_and_the_stock_goes_down`, `test_the_till_refuses_to_sell_more_than_the_stock`, `test_admin_restocks_from_the_inventory`, `test_the_manager_consults_the_inventory_without_controls`. |
| **Simulación de cajas** | Con los datos en vivo, `StoreSimulator` hace que los clientes paguen en las tres cajas: más ventas cuanta más gente hay en la tienda (una por minuto por cada 40 personas de aforo, de media), de 1 a 4 artículos y con tarjeta el 70 % de las veces. Si un producto lleva 15 minutos sin stock, llega el proveedor. Se ejecuta en su propio hilo (`BackgroundCycle`) y sus ventas aparecen en Caja e Inventario como «Simulador de cajas». | [store_simulation.py](../lumina/controllers/store_simulation.py), [app.py](../lumina/app.py) | `test_simulated_customers_pay_at_the_tills_more_when_the_store_is_busy`, `test_the_simulation_never_leaves_negative_stock_and_the_supplier_restocks`. |
| **Avisos de stock** | Cuando un producto se queda a cero (por una venta, un robo o la simulación) se anota «Sin stock: …» en Registros y salta el aviso «Sin stock: …» en cualquier pantalla abierta de quien puede ver el inventario, sin recargar. El menú lleva un contador de productos agotados, e Inventario y el dashboard muestran el aviso con el enlace «Revisar inventario». | [components/shell.py](../lumina/views/components/shell.py) (`StockWatcher`), [pages/dashboard.py](../lumina/views/pages/dashboard.py) | `test_selling_the_last_units_leaves_the_product_without_stock_and_warns`, `test_selling_the_last_units_notifies_at_once_and_hides_the_product`, `test_out_of_stock_is_announced_on_any_open_page`. |
| **Recuento de personas con YOLO** | Tres cámaras nuevas **dentro de la tienda**, ninguna en el parking: Cajas, Pasillos y Entrada. Sus imágenes se solapan como las de unas cámaras reales del techo. `HeadcountFusion` combina lo que ve YOLO en las tres y cuenta **una sola vez** a quien sale en dos imágenes a la vez (ver debajo). Supervisión y el dashboard muestran «N personas distintas», las detecciones y cuántas se han contado una sola vez. Es un dato aparte del contador de aforo (H2.2), para no sumar dos veces la misma afluencia. | [headcount.py](../lumina/controllers/headcount.py), [vision.py](../lumina/controllers/vision.py), [entities.py](../lumina/models/entities.py) (`Area`, `Camera.view`, `Camera.sightings`), [sensores.json](../data/sensores.json), `assets/camaras/tienda-*.webm` | En [test_headcount.py](../tests/test_headcount.py): `test_a_person_seen_by_two_cameras_at_once_counts_once`, `test_two_people_side_by_side_in_one_image_are_never_merged`, `test_a_person_cut_by_the_edge_of_one_image_is_still_recognized`, `test_only_analyses_of_the_same_moment_are_combined`, `test_the_vision_cycle_feeds_the_store_headcount` y, con YOLO real, `test_real_yolo_counts_each_shopper_once_across_the_interior_cameras`. En pantalla: `test_supervision_and_dashboard_show_the_people_in_the_store`. |
| **Antirrobo** | Etiquetas antirrobo (EAS/RFID) en los productos caros y un **arco en la salida**. Al cobrar, la caja desactiva las etiquetas (la simulación no sigue cada unidad: el arco solo recibe las que salen sin pasar por caja). Una etiqueta activa que cruza el arco abre la alerta «Posible robo» con el producto, enciende en automático la alarma del arco y descontaba la unidad del stock (desde la [revisión del 09/12/2026](#revisión-del-09122026-comentarios-del-profesor) solo se descuenta al confirmar el robo). Si la cámara de la entrada tiene una imagen de hace menos de un minuto, va con la alerta. Seguridad recibe el aviso en pantalla, ve el arco en Supervisión y puede probarlo con «Simular robo» (queda en Registros con su nombre); la simulación de cajas también provoca algún robo, uno cada 15 minutos de media y nunca mientras otro siga sin atender. | [antitheft.py](../lumina/controllers/antitheft.py), [components/store.py](../lumina/views/components/store.py) (`GatePanel`), [pages/supervision.py](../lumina/views/pages/supervision.py), [inventario.json](../data/inventario.json) › `arcos`, [actuadores.json](../data/actuadores.json) › `alarma-arco` | `test_a_tagged_product_crossing_the_gate_opens_an_alert_and_sounds_the_alarm`, `test_untagged_products_do_not_trigger_the_gate`, `test_the_gate_camera_image_goes_with_the_alert_only_if_recent`, `test_a_confirmed_theft_of_the_last_unit_also_warns_that_it_is_out_of_stock`, `test_simulated_thefts_do_not_pile_up_while_one_is_unattended`, `test_security_tests_the_gate_and_gets_the_theft_alert`. |
| **YOLO en el ejecutable** | El ejecutable ya analiza imágenes y cuenta personas. No lleva PyTorch (pesaría cerca de 1 GB), sino el mismo YOLO26n exportado a ONNX (`assets/modelos/yolo26n.onnx`, 9 MB), que ejecuta el módulo DNN de OpenCV. Encuentra las mismas personas que ultralytics: en los cuatro vídeos de la tienda, mismas cuentas y recuadros a menos de 0,01. | [yolo.py](../lumina/controllers/yolo.py) (`OnnxPersonDetector`, `person_detector`), [empaquetar.py](../scripts/empaquetar.py), [exportar_modelo_onnx.py](../scripts/exportar_modelo_onnx.py) | En [test_vision.py](../tests/test_vision.py): `test_opencv_finds_the_same_people_as_ultralytics`, `test_without_pytorch_the_store_headcount_still_works`, `test_the_detector_is_chosen_by_what_is_installed`. |
| **Carpeta de datos anterior** | El ejecutable que ya se usó en un equipo conserva su carpeta de datos. Al abrir la versión final, `DataFolder.upgrade_from` le añade una sola vez lo que le falta de los datos de ejemplo: los ficheros nuevos (inventario y ventas), las cámaras, equipos y cuentas de ejemplo que no tiene (las tres cámaras interiores, la alarma del arco y la cuenta de cajero; en una carpeta anterior al 04/11/2026, también el superadministrador) y el vídeo de las cámaras de ejemplo que no lo tenían. Nunca cambia un valor que ya exista ni borra nada. | [launcher.py](../lumina/launcher.py) | En [test_desktop.py](../tests/test_desktop.py): `test_a_folder_of_a_previous_version_gets_the_new_features_once`, `test_the_upgrade_never_duplicates_an_account_with_the_same_email`, `test_a_damaged_file_is_left_alone_and_retried_next_time`, `test_sample_cameras_without_video_get_theirs_but_nothing_set_is_changed`. |

Cuenta de demostración del nuevo perfil: **Lucía Pérez**, `lucia.perez@lumina.es` / `cajero123`.
Permisos: Cajero cobra y consulta el inventario. Gerente consulta el inventario y las ventas, sin
botones. Seguridad prueba el arco y atiende sus alertas. Administración y Superadministración hacen
todo eso y además reponen stock.

### Antirrobo: por qué no se hace con las cámaras

Detectar un robo con las cámaras exigiría reconocer el gesto de esconder un producto. YOLO no lo hace
con los modelos de Lumina: detecta personas y objetos, no acciones ni intenciones. Haría falta un
modelo de reconocimiento de acciones entrenado con grabaciones de robos, que no existen en abierto
con la calidad necesaria. Aun así fallaría a menudo: los productos son pequeños, quedan tapados por
el cuerpo o el carro, y cada falsa alarma acusaría a un cliente inocente. Por eso los supermercados
reales usan **etiquetas antirrobo y arcos en la salida**, y es lo que se ha implementado: el aviso
salta cuando sale un producto que no se ha pagado, con independencia de cómo se haya cogido. Las
cámaras ayudan a revisar el aviso: la imagen de la entrada va con la alerta. En la fase 1 los arcos y
las etiquetas se simulan, como el resto de sensores. Los productos sin etiqueta no se detectan, igual
que en una tienda real; por eso se etiquetan los más caros o pequeños: aceite, jamón, queso, vino y cuchillas.

### Recuento sin contar dos veces a nadie

Cada cámara de la tienda tiene en `sensores.json` su `vista`: qué rectángulo del plano de la tienda
cubre (de 0 a 1). Al analizarla, YOLO guarda los recuadros de las personas (`detecciones`). Para contar:

1. Se sitúa cada recuadro en el plano de la tienda.
2. Para cada pareja de recuadros de **cámaras distintas**, se recortan los dos a la parte que ven las dos
   cámaras y se mide cuánto coinciden (intersección entre unión). Recortarlos permite reconocer a una
   persona que una cámara ve entera y la otra cortada por el borde de su imagen.
3. Se emparejan de la mayor coincidencia a la menor, a partir de 0,3, y nunca se juntan dos recuadros
   de la misma cámara: dos personas juntas en una imagen siguen siendo dos.
4. Cada grupo es una persona. Solo se combinan análisis del mismo momento (15 s como mucho entre
   ellos). Una cámara sin imagen o de otro momento se indica y no se cuenta.

Con YOLO real sobre los vídeos se comprueba que el total nunca es menor que lo que ve la cámara que
más ve, y siempre es menor que la suma de las tres.

### Cámaras interiores: de dónde salen sus imágenes

Solo hay una grabación real del interior con licencia libre, la del Sprint 2. Las tres cámaras nuevas
son **recortes solapados de esa grabación**, uno por cámara (`scripts/recortar_camaras.py`), con los
mismos fotogramas a la misma hora: así muestran el mismo instante, como unas cámaras reales, y se
puede comprobar que el recuento reconoce a la misma persona en dos imágenes. Son vídeos reales con
personas reales, pero no tres puntos de vista distintos. La cámara del almacén (Sprint 3) sigue
mostrando la grabación completa para la demostración de la zona restringida, así que esos clientes
aparecen también en las cámaras de la tienda. En una instalación real, cada cámara apuntaría a su
propio vídeo y bastaría con medir su `vista` sobre el plano.


## Revisión del 09/12/2026: comentarios del profesor

Tras revisar la versión final, el profesor señaló cinco puntos. Todos están resueltos en esta carpeta,
con sus pruebas, y se han comprobado también con la aplicación real en un navegador (Chrome sin ventana).

| Comentario | Qué se ha hecho | Dónde | Tests |
| --- | --- | --- | --- |
| **«No se actualizan en tiempo real las alertas»** | Antes, una alerta nueva tardaba entre 5 y 10 s en verse: las reglas se evaluaban cada `refresh_seconds` (5 s) y cada pantalla volvía a leer los datos con el mismo intervalo (medido: 6,6 s). Ahora las reglas se evalúan cada segundo como mucho (`LuminaApp.rules_seconds`), y en cuanto se guarda una alerta o cambia un equipo el repositorio avisa (`Repository.subscribe`). `LiveUpdates` anota el cambio y cada pantalla abierta (menú y aviso «Nueva alerta», Supervisión y dashboard) lo comprueba cada 0,25 s y se recarga al momento. Medido con la aplicación real: **0,6 s** desde el movimiento hasta la alerta en pantalla. Vale también para lo que escriben los hilos de fondo (YOLO, simulación de cajas) y para la maqueta o el simulador, que escriben desde otro proceso: las reglas lo leen cada segundo. | [views/updates.py](../lumina/views/updates.py) (`LiveUpdates`), [views/context.py](../lumina/views/context.py) (`follow_alerts`), [components/shell.py](../lumina/views/components/shell.py), [pages/supervision.py](../lumina/views/pages/supervision.py), [pages/dashboard.py](../lumina/views/pages/dashboard.py), [json_repositories.py](../lumina/repositories/json_repositories.py), [controllers/supervision.py](../lumina/controllers/supervision.py) (`watch`), [app.py](../lumina/app.py) | En [test_revision_ui.py](../tests/test_revision_ui.py): `test_a_new_alert_appears_at_once_without_waiting_for_the_refresh`, `test_without_refresh_nothing_is_followed`. En [test_revision.py](../tests/test_revision.py): `test_saving_an_alert_or_equipment_notifies_the_watchers`, `test_a_failing_watcher_never_undoes_the_saved_alert`, `test_rules_run_every_second_at_most`. |
| **«Quitar YOLO del parking»** | La cámara del parking ya no se analiza: lleva `"analisis_imagen": false` en `sensores.json`. El ciclo de YOLO la salta (y borra lo que quedara de análisis anteriores), no abre alertas de persona aunque el parking se marque como zona restringida, no entra en el recuento y analizarla a mano se rechaza. En Supervisión se sigue viendo su vídeo, con el rótulo «Solo vídeo · sin análisis de imagen». Las carpetas de datos anteriores se actualizan solas al arrancar. | [entities.py](../lumina/models/entities.py) (`Camera.image_analysis`), [vision.py](../lumina/controllers/vision.py), [headcount.py](../lumina/controllers/headcount.py), [analysis.py](../lumina/controllers/analysis.py), [components/camera.py](../lumina/views/components/camera.py), [launcher.py](../lumina/launcher.py), [sensores.json](../data/sensores.json), [sensores.schema.json](../schemas/sensores.schema.json) | En [test_vision.py](../tests/test_vision.py): `test_yolo_never_analyzes_the_parking_camera`. En [test_vision_ui.py](../tests/test_vision_ui.py), la cámara del parking sin análisis. En [test_desktop.py](../tests/test_desktop.py): `test_a_folder_of_the_previous_final_version_stops_analyzing_the_parking`. |
| **«Una lectura inválida del sensor del parking, por ruido: la ocupación se vuelve 0»** | Una lectura vacía, NaN o infinita dejaba el contador «sin datos», y la ocupación sumaba 0 coches: el dashboard decía «0 plazas ocupadas» y el histórico podía guardar ese 0. Ahora `ReadingFilter`, compartido por pantallas, reglas, histórico y simulación de cajas, distingue el ruido de una avería: una lectura no válida suelta de un sensor que sigue activo se descarta y se mantiene la última válida durante 30 s, con el aviso «Lectura no válida descartada». También se descarta una suma imposible: negativa o, en el parking, con más coches que plazas. Si el fallo dura más de 30 s es una avería: el panel dice **«Sin datos»** (nunca 0) y las reglas abren «Fallo de sensor». Un sensor que informa él mismo de un error (`"estado": "error"`) cuenta desde el primer momento. El histórico no guarda ninguna ocupación desconocida. Para la demostración: `python scripts/simular_sensores.py --escenario ruido`. | [controllers/readings.py](../lumina/controllers/readings.py) (`ReadingFilter`), [analysis.py](../lumina/controllers/analysis.py), [status.py](../lumina/models/status.py) (`CapacityStatus.known`, `discarded`), [facility.py](../lumina/controllers/facility.py), [history.py](../lumina/controllers/history.py), [rules.py](../lumina/controllers/rules.py), [components/facility.py](../lumina/views/components/facility.py), [simular_sensores.py](../scripts/simular_sensores.py) | En [test_revision.py](../tests/test_revision.py): `test_one_invalid_parking_reading_keeps_the_last_valid_occupancy`, `test_an_impossible_parking_count_keeps_the_last_valid_occupancy`, `test_the_store_may_exceed_its_capacity_but_never_go_negative`, `test_a_lasting_invalid_reading_is_a_failure_and_never_shows_zero`, `test_a_sensor_that_reports_its_own_error_counts_at_once`, `test_an_exit_counter_with_negative_values_is_still_valid`, `test_the_history_never_records_an_invented_zero`, `test_all_screens_and_rules_share_the_same_filter`, `test_the_noise_scenario_writes_one_invalid_reading_and_restores_it`. En pantalla: `test_a_noisy_parking_reading_never_empties_the_dashboard`. |
| **«Si haces un curl a las imágenes con la API puedes sacarlas: securizar»** | Los vídeos de las cámaras (`/assets/camaras/…`) y las imágenes de YOLO (`/capturas/…jpg`) se servían como ficheros estáticos públicos: cualquiera que conociera la dirección los descargaba sin iniciar sesión. Ahora `ProtectedMedia` los sirve por rutas que comprueban la sesión en cada petición: sin sesión responde **401**, con una cuenta sin permiso de supervisión (gerente, cajero) **403**, y solo Seguridad, Administración y Superadministración los reciben, con `Cache-Control: no-store`. El nombre se valida con una expresión estricta (nada de `../`), así que un nombre manipulado da 404, y el vídeo se sigue pudiendo pedir por partes. El modelo de YOLO ya no se sirve; solo el logotipo sigue siendo público. Al cerrar sesión se deja de tener acceso. | [views/media.py](../lumina/views/media.py) (`ProtectedMedia`), [app.py](../lumina/app.py), [theme.py](../lumina/views/theme.py) | En [test_revision_ui.py](../tests/test_revision_ui.py): `test_camera_videos_and_images_need_a_supervision_session`; sigue pasando `test_cameras_play_a_supermarket_surveillance_video` con la sesión iniciada. |
| **«Dar una pequeña vuelta al sistema antirrobo»** | Muchas alarmas de un arco real no son robos: en caja no se desactivó la etiqueta. Antes, cada alarma descontaba el producto del stock, aunque se hubiera pagado, y se descontaba dos veces. Ahora el aviso **se cruza con las ventas**: si ese producto se cobró en los últimos 10 minutos y esa unidad no explica ya otro aviso, la alerta lo dice («probable falsa alarma: se cobró en la caja 2 a las 14:30…») y guarda la venta. El stock **ya no cambia al saltar el arco**: Seguridad cierra el aviso con **«Confirmar robo»** (el producto sale del stock y puede dar «Sin stock») o con **«Falsa alarma»** (el stock no cambia). Un aviso de posible robo ya no se puede «marcar resuelto» sin decir qué fue. El veredicto se guarda en `alertas.json` y en Registros, y al cerrar el último aviso abierto del arco su alarma se apaga sola. Para probarlo, junto a «Simular robo» está **«Simular falsa alarma»** (cobra una unidad y la etiqueta sigue activa), y el simulador de cajas también produce de vez en cuando etiquetas sin desactivar. | [antitheft.py](../lumina/controllers/antitheft.py) (`paid_sale`, `settle`), [store_simulation.py](../lumina/controllers/store_simulation.py), [controllers/supervision.py](../lumina/controllers/supervision.py), [entities.py](../lumina/models/entities.py) (`Alert.product_id`, `sale_id`, `verdict`), [enums.py](../lumina/models/enums.py) (`TheftVerdict`), [components/incidents.py](../lumina/views/components/incidents.py), [components/store.py](../lumina/views/components/store.py), [alertas.schema.json](../schemas/alertas.schema.json) | En [test_revision.py](../tests/test_revision.py): `test_a_tag_of_something_just_paid_is_flagged_as_a_probable_false_alarm`, `test_each_unit_sold_explains_one_alarm_and_only_for_a_while`, `test_only_a_confirmed_theft_takes_the_product_out_of_stock`, `test_a_verdict_is_given_once`, `test_a_theft_alert_is_closed_with_a_verdict_not_just_resolved`, `test_simulating_a_false_alarm_charges_the_product_and_flags_the_alert`, `test_the_till_simulation_also_forgets_to_deactivate_tags`. En [test_revision_ui.py](../tests/test_revision_ui.py): `test_security_tells_a_false_alarm_from_a_theft`, `test_administration_can_also_close_a_theft_alert`. En [test_store.py](../tests/test_store.py): `test_a_confirmed_theft_of_the_last_unit_also_warns_that_it_is_out_of_stock`. |

### Ruido o avería: cómo decide `ReadingFilter`

Un sensor real da de vez en cuando una lectura mala (un pico, un valor vacío) y a la siguiente vuelve a
medir bien. Tratarla como dato hace saltar la pantalla a 0; tratarla siempre como ruido escondería una
avería. La regla es sencilla y se aplica igual en todas partes porque hay una sola instancia, creada
en `Services`:

1. Si el sensor está activo y su lectura no es válida, se usa su última lectura válida y se marca como
   descartada, mientras no pasen 30 s (`ReadingFilter.TOLERANCE`) desde que empezó el fallo y esa última
   lectura siga dentro de su tiempo de vigencia (H2.1).
2. Lo mismo con la suma de los contadores de una zona: si da un número imposible (negativo o, en el
   parking, más coches que plazas) se mantiene la última suma posible. Cada contador puede ser negativo,
   porque los de salida restan (H2.2); lo imposible es la suma.
3. Pasados los 30 s, el fallo es real: el sensor queda «Sin datos», la ocupación no se conoce («Sin
   datos», nunca 0) y las reglas abren «Fallo de sensor».
4. Un sensor que dice él mismo que está en error, o una lectura desactualizada, no es ruido: cuenta al
   momento, como antes.

### Alertas al instante sin romper las sesiones

El aviso del repositorio llega desde el hilo que escribe (las reglas, YOLO o las cajas). Desde ese hilo
no se puede tocar la pantalla de cada usuario: NiceGUI necesita el contexto de su petición para leer su
sesión y comprobar sus permisos. Por eso el aviso solo incrementa un contador (`LiveUpdates.revision`) y
cada pantalla, en su propio temporizador de 0,25 s, compara el contador y se recarga como si el usuario
hubiera pulsado: la consulta pasa por los mismos controladores y revalida los permisos. Con
`refresh_seconds = 0` (los tests) no se crea ningún temporizador.

## Decisiones de implementación

- **Históricos también para Seguridad.** El apartado 4.1.2 exige Gerente y Administrador,
  pero no prohíbe Seguridad. Su diagrama de casos de uso incluye «Consultar estadísticas»
  y la matriz existente ya concede `VIEW_HISTORY`. Se conservan ambas evidencias y se
  permite consultar a los tres roles, sin ampliar los permisos de escritura de Seguridad.
  La batería comprueba esta decisión tanto en controlador como en menú y rutas.
- **Periodo.** Hoy y Ayer siempre aparecen, aunque estén vacíos, además de todas las fechas
  de `historicos.json`. El día inicial es Hoy. No se sustituyen por el último día con datos:
  los ejemplos permanecen fechados el 13/14 de octubre y se seleccionan por su fecha.
  La consulta obtiene las cuatro variables y las series de afluencia de una sola lectura;
  los días nuevos aparecen con el siguiente refresco sin cambiar la selección.
- **Afluencia.** Se muestran todas las horas empatadas en la mayor ocupación observada para
  aforo y parking, del día seleccionado. No se deduce un flujo de entradas a partir de
  muestras de ocupación. Se conserva la precisión y el estado histórico del sensor; los
  valores numéricos finitos se representan con su estado, sin aplicarles la vigencia actual.
- **Adaptación de la referencia.** Se reutilizan sus entidades, contrato de log y tabla/gráfica,
  adaptándolos a las transacciones, `LiveData` y permisos del Sprint 3 auditado. Se añaden
  autorización de consultas en controlador, categoría visible, filtro, picos empatados,
  estados vacíos, valores negativos y tolerancia a lecturas iniciales fallidas.
- **Trazabilidad completa.** Inicio, cierre explícito y cierre de ventana; solicitud de cuenta;
  alta, edición, perfil/rol, activación/desactivación; perfil propio y contraseña; actuadores
  manuales y automáticos; creación de alertas por reglas y atención; configuración.
  Se registran operaciones confirmadas, sin contraseñas ni hashes. Las operaciones rechazadas
  y cambios efectivos repetidos no generan entradas de cambio. Guardar configuración registra
  la confirmación incluso si se reenvían valores iguales. Las reglas solo registran cambios
  efectivos y usan «Sistema». Registrar se hace inmediatamente después de cada escritura,
  antes de ejecutar acciones posteriores independientes.
- **Retención.** Máximo 1000 por fecha; en empates se conserva la última añadida y se muestra
  primero. La lectura estricta evita pisar un registro incompleto con la caché anterior.
  No hay transacción distribuida entre el fichero principal y el log: un fallo puede dejar
  una operación sin entrada, pero nunca convertir su éxito en error ni deshacerla.
- **Conectados.** Cuentas cuyo indicador `conectado` está activo, no número de pestañas.
  Se mantiene el cierre al apagar el servidor y el dato inicial de Carlos conectado.
- **Responsive.** Se revisan los componentes de todas las pantallas y sus puntos de adaptación,
  y después se comprobó con capturas reales a 390 y 1280 px. Detectaron que las tablas
  ensanchaban la columna de contenido en el móvil, y se corrigió con `max-w-full` en
  `Theme.CONTENT` (ver [validación final](validacion-final.md#capturas)).

## Inventario por fichero

| Fichero | Cambio del Sprint 4 |
| --- | --- |
| `lumina/models/history.py` | Series y snapshot inmutables, máximos y horas punta. |
| `lumina/models/entities.py`, `enums.py`, `status.py`, `__init__.py` | `LogEntry`, `LogCategory` y exportaciones. |
| `lumina/repositories/interfaces.py` | Contrato `LogRepository`, orden de entradas recientes. |
| `lumina/repositories/json_repositories.py` | Repositorio JSON de logs con transacción, límite y categoría obligatoria. |
| `lumina/repositories/container.py`, `__init__.py` | Registro e inyección de `registros.json`. |
| `lumina/repositories/json_store.py` | Desbordamiento numérico convertido en error de datos legible. |
| `lumina/controllers/history.py` | Consulta autorizada de variable/periodo y afluencia. |
| `lumina/controllers/activity.py` | Escritura aislada de fallos y lectura exclusiva de administración. |
| `lumina/controllers/auth.py` | Accesos, solicitudes, cierres explícitos/de ventana y autorización con lectura estricta. |
| `lumina/controllers/users.py` | Registro de todas las operaciones de cuenta/perfil/contraseña. |
| `lumina/controllers/supervision.py` | Registro de control manual, modo automático y estados de alertas. |
| `lumina/controllers/rules.py` | Registro de alertas/equipos automáticos con actor Sistema. |
| `lumina/controllers/configuration.py` | Registro del guardado antes de evaluar reglas. |
| `lumina/controllers/services.py`, `__init__.py` | Composición y exportación de históricos/actividad. |
| `lumina/views/pages/history.py`, `activity.py` | Nuevas páginas protegidas de históricos y registros. |
| `lumina/views/components/activity.py`, `data.py`, `__init__.py` | Tabla de actividad y gráfica accesible reutilizables. |
| `lumina/views/pages/dashboard.py` | Actividad reciente y enlaces directos con `CURRENT_SPRINT = 4`. |
| `lumina/views/routes.py`, `router.py`, `pages/__init__.py`, `formatting.py` | Rutas, menú, acceso recuperable con cuentas dañadas y etiquetas Hoy/Ayer. |
| `lumina/views/pages/base.py` | Manejo de revocación de permiso durante una consulta de `LiveData`. |
| `lumina/views/theme.py`, `components/layout.py`, `lumina/app.py` | Paneles/tablas flexibles, gráfica y ventana mínima de 390 px. |
| `lumina/settings.py`, `lumina/__init__.py`, `pyproject.toml`, `scripts/empaquetar.py` | Edición, versión e identificador de Sprint 4. |
| `data/registros.json`, `schemas/registros.schema.json` | Ejemplo limpio solicitado y contrato de actividad. |
| `scripts/documentar_esquemas.py`, `docs/esquemas-json.md` | Documentación regenerada de los contratos (siete en el Sprint 4; nueve con la versión final). |
| `tests/test_sprint4.py`, `tests/test_sprint4_ui.py`, `tests/test_sprint4_documentation.py` | Aceptación, permisos y auditoría de H4.1–H4.3. |
| `tests/conftest.py`, `test_schemas.py`, `test_desktop.py`, `test_empaquetar.py`, `test_supervision_ui.py` | Reloj fijo también en UI, esquemas y expectativas de la entrega. |
| `README.md`, `docs/sprint-4.md`, `docs/validacion-final.md`, `docs/arquitectura.md`, `docs/uml-clases.md` | Documentación de entrega final y validación completa. |
| `lumina/controllers/vision.py`, `yolo.py`, `lumina/repositories/captures.py`, `scripts/analizar_imagen.py` | Integración del 02/12/2026: análisis de imagen con YOLO del Sprint 3. |
| `lumina/app.py`, `controllers/services.py`, `rules.py`, `analysis.py`, `models/*`, `repositories/*`, `settings.py` | Integración de YOLO: ciclo de análisis, regla de cámaras con registro como «Sistema», campos y capturas. |
| `views/components/camera.py`, `incidents.py`, `views/pages/supervision.py`, `base.py`, `configuration.py`, `users.py`, `theme.py`, `formatting.py` | Piloto e imagen analizada; correcciones del 18/11 (NiceGUI 3.19) y del 25/11 (diálogos). |
| `assets/camaras/`, `data/sensores.json`, `schemas/alertas.schema.json`, `schemas/sensores.schema.json`, `requirements.txt`, `pyproject.toml`, `.gitignore` | Vídeos locales, contrato del análisis y dependencia `ultralytics`. |
| `tests/test_vision.py`, `tests/test_vision_ui.py` y casos añadidos en `test_sprint3_ui.py`, `test_supervision_ui.py`, `test_ui.py`, `test_schemas.py`, `test_empaquetar.py`, `test_sprint4.py` | Pruebas del Sprint 3 integradas y prueba de su registro en Registros. |
| `docs/sprint-3.md`, `docs/capturas/sprint-3/06-*`, `07-*` | Versión final del Sprint 3 y capturas de YOLO. |
| `lumina/models/enums.py`, `entities.py`, `status.py` | Versión final: perfil Cajero, permisos de inventario y venta, `Product`, `Sale`, `Gate`, `Area`, vista y detecciones de las cámaras, `Headcount`, `GateStatus`, `InventorySnapshot`. |
| `lumina/controllers/inventory.py`, `store_simulation.py`, `antitheft.py`, `headcount.py` | Versión final: caja e inventario, simulación de cajas, antirrobo y recuento de personas. |
| `lumina/controllers/yolo.py`, `services.py`, `supervision.py`, `facility.py`, `vision.py`, `lumina/app.py` | Versión final: YOLO con OpenCV sin PyTorch, composición, recuento en el estado y ciclo de la simulación de cajas. |
| `lumina/repositories/*` | Versión final: repositorios de productos, arcos y ventas (`inventario.json`, `ventas.json`) y campos de las cámaras. |
| `lumina/views/pages/checkout.py`, `inventory.py`, `components/store.py`, `components/shell.py`, `routes.py`, `pages/supervision.py`, `dashboard.py`, `auth.py` | Versión final: pantallas de Caja e Inventario, avisos de stock, paneles de recuento y del arco. |
| `lumina/launcher.py` | Versión final: carpetas de datos anteriores completadas una sola vez (`DataFolder.upgrade_from`). |
| `data/inventario.json`, `ventas.json`, `sensores.json`, `actuadores.json`, `usuarios.json`, `schemas/*` | Versión final: productos, arco, ventas de ejemplo, cámaras interiores, alarma del arco, cuenta de cajero y sus contratos. |
| `assets/camaras/tienda-*.webm`, `assets/modelos/yolo26n.onnx`, `scripts/recortar_camaras.py`, `scripts/exportar_modelo_onnx.py`, `scripts/empaquetar.py` | Versión final: vídeos de las cámaras interiores, modelo ONNX y ejecutable con análisis de imagen. |
| `tests/test_store.py`, `test_store_ui.py`, `test_headcount.py` y casos nuevos en `test_vision.py`, `test_desktop.py`, `test_empaquetar.py` | Versión final: pruebas de los tres retos, de YOLO con OpenCV y de la actualización de datos. |
| `lumina/views/updates.py`, `views/context.py`, `components/shell.py`, `pages/supervision.py`, `pages/dashboard.py`, `repositories/interfaces.py`, `json_repositories.py`, `controllers/supervision.py`, `lumina/app.py` | Revisión del 09/12/2026: alertas y equipos al instante en todas las pantallas; reglas cada segundo como mucho. |
| `lumina/views/media.py`, `views/theme.py`, `lumina/app.py` | Revisión del 09/12/2026: vídeos e imágenes solo con sesión de supervisión (401/403); el modelo ya no se sirve. |
| `lumina/models/entities.py`, `controllers/vision.py`, `headcount.py`, `analysis.py`, `components/camera.py`, `launcher.py`, `data/sensores.json`, `schemas/sensores.schema.json` | Revisión del 09/12/2026: la cámara del parking no se analiza con YOLO (`analisis_imagen`). |
| `lumina/controllers/readings.py`, `analysis.py`, `facility.py`, `history.py`, `rules.py`, `store_simulation.py`, `services.py`, `models/status.py`, `components/facility.py`, `scripts/simular_sensores.py` | Revisión del 09/12/2026: lecturas no válidas sueltas descartadas, «Sin datos» en vez de 0 y escenario `ruido`. |
| `lumina/controllers/antitheft.py`, `store_simulation.py`, `supervision.py`, `models/enums.py`, `entities.py`, `components/incidents.py`, `components/store.py`, `pages/supervision.py`, `schemas/alertas.schema.json` | Revisión del 09/12/2026: robo o falsa alarma; el stock solo baja al confirmar el robo. |
| `tests/test_revision.py`, `tests/test_revision_ui.py` y casos en `test_store.py`, `test_vision.py`, `test_vision_ui.py`, `test_facility.py`, `test_supervision_ui.py`, `test_desktop.py` | Revisión del 09/12/2026: pruebas de los cinco comentarios. |

## Fuera de alcance

Maqueta física, nuevas fuentes de datos reales y base de datos de servidor pertenecen a
la fase 2. Lo mismo vale para los terminales de caja, lectores de códigos y arcos antirrobo reales:
en la fase 1 la caja es una pantalla de Lumina y el arco, las etiquetas y las compras de los clientes
se simulan. La ventana nativa y la demostración presencial quedan para la persona que presenta el
proyecto; el ejecutable se ha construido y comprobado sin abrir ventana.
Los registros tienen persistencia local y no son un sistema de auditoría inmutable externo.
