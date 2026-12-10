# Validación final de la fase 1 · Lumina Sprint 4

Proyecto de Ingeniería Informática 1 · Universidad Europea · 2026-27.
Entrega final planificada: **13 de diciembre de 2026**. La versión final del 02/12/2026 añade tres
retos fuera del Product Backlog: caja e inventario, recuento de personas con YOLO y antirrobo. Se
validan con sus propias pruebas y con el [paso 9](#9-versión-final-caja-e-inventario-recuento-de-personas-y-antirrobo)
del guion; los 15 criterios siguientes no cambian. Los comentarios del profesor sobre esa versión se
aplicaron el 09/12/2026 y se validan con el [paso 10](#10-revisión-del-09122026-comentarios-del-profesor). Se conservan los documentos de
los Sprints 1–3 como evidencia de cada entrega, el del Sprint 3 en su versión final, con el análisis
de imagen con YOLO que se integró en esta carpeta el 02/12/2026. Los criterios siguientes se transcriben
literalmente de sus tablas del Product Backlog; no se sustituyen por tareas técnicas.

## Todos los criterios de aceptación H1.1–H4.3

| Historia | Criterio de aceptación literal | Cómo se cumple | Pruebas que lo demuestran |
| --- | --- | --- | --- |
| **H1.1** | «Existe un diagrama de arquitectura y esquemas de usuarios, sensores, actuadores, alertas e históricos con campos documentados.» | Arquitectura MVC, UML y nueve contratos JSON con campos documentados, incluidos el registro y, en la versión final, el inventario y las ventas. | [test_schemas.py](../tests/test_schemas.py): `test_every_data_file_has_its_schema`, `test_every_field_is_documented`, `test_every_repository_writes_what_its_schema_describes`. |
| **H1.2** | «Las credenciales válidas abren el panel correcto; las inválidas dan error; una nueva solicitud queda pendiente de asignación por el administrador.» | Acceso al panel por rol, rechazo de credenciales y solicitud sin perfil hasta aprobación. Ampliación del 29/10/2026: tres contraseñas incorrectas seguidas bloquean la cuenta. | [test_ui.py](../tests/test_ui.py): `test_each_role_opens_its_own_dashboard`, `test_wrong_password_shows_an_error`, `test_a_new_request_is_approved_by_the_administrator`, `test_three_wrong_passwords_lock_the_account_until_an_admin_unlocks_it`. |
| **H1.3** | «El administrador puede crear, editar, desactivar y asignar roles; usuarios no administradores no tienen acceso a esa gestión.» | Altas, edición, activación, desbloqueo manual y roles exclusivos de administración; revalidación en transacción. | [test_controllers.py](../tests/test_controllers.py): `test_admin_creates_a_user_with_a_temporary_password`, `test_admin_edits_an_account`, `test_admin_changes_roles_and_deactivates_accounts`, `test_only_admins_manage_users`, `test_only_an_administrator_unlocks_an_account`. |
| **H1.4** | «El usuario visualiza su información; cambios válidos se guardan y los datos de terceros no pueden modificarse.» | Perfil propio y contraseña con validación y titularidad; se conservan borradores durante refrescos. | [test_controllers.py](../tests/test_controllers.py): `test_user_updates_their_profile`, `test_user_changes_their_password`, `test_mi_perfil_rechaza_modificar_datos_de_terceros`. |
| **H2.1** | «Se muestran valores, unidad y estado; si falta una lectura o supera el tiempo de vigencia aparece estado sin datos/desactualizado.» | Lecturas con unidades y estado efectivo: Activo, Error, Sin datos y Desactualizado. | [test_facility.py](../tests/test_facility.py): `test_sensor_state_rules`, `test_reading_without_timestamp`, `test_old_readings_are_reported_as_stale`. |
| **H2.2** | «Se muestra aforo en personas y aparcamiento en plazas; libres = capacidad − ocupadas; valores acotados entre 0 y capacidad.» | Contadores acotados y plazas libres calculadas a partir de la capacidad. | [test_facility.py](../tests/test_facility.py): `test_facility_status_matches_the_mockup`, `test_counter_values_are_bounded`, `test_counters_sum_all_operational_sensors`. |
| **H2.3** | «Los indicadores muestran °C y % de la lectura JSON y su hora; la interfaz refleja nuevas lecturas simuladas.» | Medias ambientales de sensores operativos de la zona principal, unidades, hora y refresco desde JSON. | [test_supervision_ui.py](../tests/test_supervision_ui.py): `test_all_dashboards_show_occupancy_climate_units_and_reading_times`, `test_new_json_readings_refresh_the_open_screen`. |
| **H2.4** | «Las cámaras de almacén y parking son visibles para Seguridad y Administración; las detecciones muestran zona y estado.» | Cámaras de almacén y parking con vídeo, detecciones por zona y lo que ve YOLO; rechazo de gerencia. | [test_supervision_ui.py](../tests/test_supervision_ui.py): `test_security_and_admin_see_cameras_zones_and_sensor_values`, `test_manager_cannot_see_cameras_even_by_direct_route`; [test_vision_ui.py](../tests/test_vision_ui.py): `test_the_manager_never_sees_cameras_nor_images`. |
| **H3.1** | «El administrador guarda cambios válidos en JSON; las reglas posteriores usan la configuración actual.» | Configuración validada, guardada atómicamente y releída por las reglas. | [test_sprint3.py](../tests/test_sprint3.py): `test_configuration_saves_valid_changes_and_immediately_uses_them`, `test_configuration_rejects_invalid_changes_without_writing`, `test_rules_reread_thresholds_and_restricted_zones`. |
| **H3.2** | «Temperatura crítica o movimiento restringido generan alerta con hora y zona; LED y alarma cambian su estado al accionarlos.» | Alertas con hora/zona/sensor, sin duplicados; LED y alarma manuales y por reglas. Una persona vista por YOLO en una zona restringida cuenta como movimiento: alerta con la imagen y LED y alarma encendidos. | [test_sprint3_ui.py](../tests/test_sprint3_ui.py): `test_server_rules_timer_refreshes_dashboard_and_notifies_security`, `test_alert_details_review_resolution_and_equipment_controls`; [test_vision.py](../tests/test_vision.py): `test_a_person_in_a_restricted_zone_lights_the_led_and_opens_an_alert_with_the_image`. |
| **H3.3** | «Al superar el umbral se activa el ventilador simulado; un usuario con permiso puede cambiar su estado y ver el resultado.» | Ventilación automática con histéresis de 0,5 °C, modo manual y retorno a automático. | [test_sprint3.py](../tests/test_sprint3.py): `test_automatic_fan_hysteresis_and_manual_override`, `test_fan_uses_hottest_operational_sensor_in_its_zone`, `test_manager_cannot_use_any_control`. |
| **H3.4** | «Una alerta cambia de estado al revisarla; se conservan tipo, zona, fecha y usuario responsable del cambio.» | Revisión/resolución conserva detalles y registra responsable vigente y momento. | [test_sprint3.py](../tests/test_sprint3.py): `test_alert_changes_keep_original_details_and_current_responsible`, `test_alert_uses_current_responsible_name`. |
| **H4.1** | «Las cuatro variables permiten consultar hoy y ayer; la gráfica, máximo y últimas lecturas corresponden al periodo elegido.» | Cuatro variables, hoy/ayer y días del JSON; gráfica, máximo con hora, tres últimas lecturas y picos de afluencia del día elegido. | [test_sprint4.py](../tests/test_sprint4.py): `test_historicos_filtran_grafica_maximo_y_ultimas_lecturas`, `test_historicos_dias_disponibles_vacios_y_afluencia`. |
| **H4.2** | «Un inicio de sesión y una acción crítica quedan registrados con fecha, usuario y tipo; solo Administración consulta los logs.» | Todas las operaciones existentes registradas tras confirmar; tabla con fecha, usuario, acción, categoría, filtro y acceso exclusivo de administración. | [test_sprint4.py](../tests/test_sprint4.py): `test_cada_operacion_confirmada_registra_fecha_usuario_accion_y_categoria`, `test_solo_administracion_consulta_registros_incluso_tras_cambio_de_rol`, `test_reglas_registran_alertas_y_actuadores_como_sistema_sin_duplicados`, `test_alerta_de_camara_yolo_queda_en_registros_como_sistema`, `test_intentos_fallidos_bloqueo_y_desbloqueo_quedan_registrados_sin_desbordar`. |
| **H4.3** | «Las vistas se adaptan a móvil y escritorio; cada rol ve solo sus controles autorizados y la entrega final queda validada.» | Estilos adaptables compartidos, recorrido de todas las rutas con los tres perfiles y matriz de controles en el controlador; alcance visual descrito debajo. | [test_sprint4_ui.py](../tests/test_sprint4_ui.py): `test_todas_las_rutas_menus_y_controles_por_perfil`, `test_contrato_responsive_movil_y_escritorio`, `test_registros_abiertos_pierden_acceso_al_revocar_permiso`. |

Las ocho combinaciones variable/día también se verifican en pantalla mediante
`test_pantalla_historicos_coherente_para_cada_variable_y_periodo` de
[test_sprint4_ui.py](../tests/test_sprint4_ui.py): datos de cada barra, descripción accesible,
máximo, tabla y afluencia. `test_refrescos_nuevos_conservan_seleccion_y_releen_json`
comprueba los JSON modificados con la pantalla abierta.
`test_registros_filtran_categoria_y_dashboard_muestra_actividad_y_conectados` comprueba
el contador, los registros de acceso y el filtro. El cierre nativo queda cubierto por
`test_cerrar_ventana_registra_salida` mediante el ciclo de vida simulado del servidor.
`test_matriz_de_controles_autorizados_en_controlador` de [test_sprint4.py](../tests/test_sprint4.py)
comprueba además el rechazo de escrituras por perfil sin alterar ningún JSON.

## Método y alcance de la validación

Se ejecutan pytest, mypy estricto y ruff con el entorno del Sprint 1 (NiceGUI 3.18, sin YOLO), sin
modificarlo, y pytest y mypy con un entorno con YOLO real, PyTorch, OpenCV y NiceGUI 3.19 (la
versión que instala hoy `requirements.txt`). El análisis de imagen se prueba con un detector de
prueba; los casos con YOLO u OpenCV de verdad se omiten en el entorno del Sprint 1.
Los tests usan copias temporales de datos y `FixedClock(2026-10-14 14:30)`, también en
la simulación de usuario de NiceGUI. No arrancan ventanas, navegadores ni PyInstaller.

La revisión responsive abarca Login, Registro, Dashboard, Mi perfil, Usuarios,
Supervisión, Configuración, Históricos y Registros. Se inspeccionan sus componentes Python
y clases de `Theme`: a **390 px** el menú se envuelve, la estructura y los formularios se
apilan; a **1200 px** hay barra lateral, dos columnas y métricas distribuidas. Todas las
tablas tienen desplazamiento horizontal local; paneles y contenido usan `min-w-0` y los
textos pueden partirse. La gráfica reserva ancho flexible a las barras y admite negativos.
La ventana permite una anchura mínima de 390 px.

Los tests comprueban el contrato de clases responsive y la construcción/navegación de todas
las pantallas, **no miden píxeles renderizados**. Por la instrucción de no abrir ventanas ni
navegadores, la implementación no hizo la inspección visual; se hizo después, con capturas
reales a **390 px** (móvil) y **1280 px** (escritorio) de las pantallas principales (ver
[Capturas](#capturas)). Detectó que en Supervisión y en Usuarios las tablas ensanchaban la
columna de contenido por encima de los 390 px de la pantalla. Se corrigió limitando esa
columna con `max-w-full` (`Theme.CONTENT`): ahora las tablas se desplazan dentro de su panel
y todas las capturas móviles miden exactamente el ancho de la pantalla. Las funciones y sus
permisos se validan automáticamente; la demostración presencial sigue el guion siguiente.

## Guion completo de la demostración final

### Preparación manual posterior

Desde `lumina-sprint4`, utilizar una carpeta de demostración nueva para poder repetir
altas, cambios de contraseña y simulaciones sin alterar los datos entregados:

```bash
cp -R data /tmp/lumina-sprint4-demo
../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario normal
```

Si esa carpeta ya existe, elegir otra ruta nueva y usarla en todas las órdenes. Los datos
históricos entregados son del **13 y 14 de octubre de 2026**. Se pueden elegir esas fechas
sin cambiarlos. Para enseñar las etiquetas Hoy/Ayer con el reloj real, desplazar únicamente
las fechas del histórico de la copia de demostración, manteniendo horas y valores:

```bash
../lumina-sprint1/.venv/bin/python - <<'PYDEMO'
import json
from datetime import date, datetime
from pathlib import Path
path = Path('/tmp/lumina-sprint4-demo/historicos.json')
document = json.loads(path.read_text(encoding='utf-8'))
latest = max(datetime.fromisoformat(item['fecha_hora']).date() for item in document['lecturas'])
shift = date.today() - latest
for item in document['lecturas']:
    item['fecha_hora'] = (datetime.fromisoformat(item['fecha_hora']) + shift).isoformat()
path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
PYDEMO
LUMINA_SIMULATION=false LUMINA_VISION=false LUMINA_DATA_DIR=/tmp/lumina-sprint4-demo LUMINA_REFRESH_SECONDS=1 ../lumina-sprint1/.venv/bin/python main.py
```

`LUMINA_SIMULATION=false` desactiva los datos en vivo y `LUMINA_VISION=false` el análisis de imagen,
para que cada paso sea determinista; YOLO tiene su propio paso, el 5 bis. Para enseñar los datos en
vivo, repetir la última orden sin `LUMINA_SIMULATION=false`: aforo, parking, ambiente, distancia y
detecciones cambian en cada refresco, las cámaras muestran el vídeo en directo, «Hoy» recibe la
muestra horaria en Históricos y, de vez en cuando, una detección en zona restringida abre una
alerta. Esta última orden abre la ventana nativa solo cuando la ejecute la persona que demuestra
el proyecto. Los pasos siguientes se realizan en esa ventana. Tras cada «Cerrar sesión»,
esperar a ver **Iniciar sesión** antes de entrar con otro perfil.

### 1. Contrato, acceso y solicitud · H1.1–H1.2

Mostrar arquitectura, UML y los nueve esquemas, incluidos `registros.schema.json`, `inventario.schema.json` y `ventas.schema.json`.
Intentar entrar con contraseña incorrecta y comprobar el aviso, que indica los intentos restantes. En Registro solicitar
cuenta como «Lucía Pérez», `lucia.demo@lumina.es`, contraseña `lucia123` y confirmación.
Intentar entrar: queda pendiente. Entrar con Ana, `ana.lopez@lumina.es` / `admin123`:
se abre Administración y se ve la solicitud pendiente.

### 2. Administración y perfil · H1.3–H1.4

En Usuarios asignar Gerente a Lucía; crear otra cuenta con «Añadir usuario», enseñar la
contraseña temporal, editar nombre/correo, desactivar y volver a activar esa cuenta.
Entrar con Lucía y comprobar acceso tras aprobación. En Mi perfil guardar un nombre y
correo válidos y cambiar la contraseña, verificando después el acceso con la nueva.
Mostrar que no se pueden editar cuentas ajenas ni acceder a Usuarios con ese perfil.
Cerrar sesión e introducir tres veces una contraseña incorrecta para Lucía: la cuenta queda
bloqueada y ni siquiera su contraseña correcta permite entrar. Volver con Ana: el dashboard
avisa de la cuenta bloqueada; desbloquearla en Usuarios. Comprobar las acciones en Registros:
los intentos y el bloqueo en la categoría Sesión; el desbloqueo y el resto de cambios, en Usuarios.
En Usuarios, las filas de Javier (`javier.moreno@lumina.es`, administrador) y Elena
(`elena.navarro@lumina.es`, superadministradora) no tienen controles: los administradores no se
modifican entre sí y Ana no puede asignar el perfil de administrador. Entrar con Elena /
`superadmin123`: cambia el perfil de Javier, lo desactiva y lo reactiva, y puede dar de alta un
administrador; esas acciones aparecen en Registros con su nombre.

### 3. Supervisión y estados · H2.1–H2.4

Entrar con Carlos, `carlos.ruiz@lumina.es` / `seguridad123`. Mostrar aforo en personas,
parking con ocupadas/libres y capacidades, temperatura/humedad con unidades y hora.
En Supervisión enseñar las cámaras de Almacén y Parking con vídeo en directo («EN DIRECTO» y la
hora que avanza; son copias locales en `assets/camaras/` y no necesitan Internet), detecciones por
zona y tabla de sensores con valor, unidad y estado. La maqueta física pertenece a la fase 2.
Para actualizar las lecturas sin recargar la ventana:

```bash
../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --intervalo 1 --semilla 7 --ciclos 3
```

Comprobar nuevas horas y valores. Como Ana, poner vigencia de 1 minuto, esperar más de
un minuto sin simulador y observar Desactualizado; explicar que Sin datos corresponde a
lectura/fecha ausente. Los tests prueban ambos estados sin espera. Restaurar vigencia 0.

### 4. Configuración y alertas · H3.1–H3.2

Con Ana fijar umbral **26 °C**, crítica **30 °C**, aforo **150**, plazas **50**, vigencia
**0** y Almacén restringido. Intentar crítica 25 °C: se rechaza. Guardar 30 °C.
En Supervisión resolver la alerta inicial de almacén: con escenario normal no reaparece.
Apagar LED/alarma y pulsar «Volver a automático» en el ventilador, que queda apagado.
Volver con Carlos y ejecutar, una orden cada vez:

```bash
../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario calor
../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario critica
../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario movimiento
```

Tras cada orden esperar el ciclo: calor enciende el ventilador; crítica crea incidencias
con hora y zona; movimiento en Almacén genera alerta y activa LED/alarma. Esperar varios
ciclos y comprobar que no se duplican alertas abiertas. Hay dos sensores de temperatura,
por lo que puede aparecer una alerta crítica por cada uno.

### 5. Equipos y seguimiento · H3.3–H3.4

Apagar manualmente el ventilador con calor: permanece apagado en manual. «Volver a
automático» lo enciende de inmediato. Enseñar estado y modo en Supervisión y Dashboard.
Apagar alarma con movimiento persistente: el siguiente ciclo la reactiva. Marcar una
alerta «En revisión» y mostrar responsable/fecha, conservando tipo, zona y fecha original.
Ejecutar escenario normal para retirar la causa, resolverla y apagar avisos. Ejecutar
escenario fallo para enseñar el fallo de sensor; volver a normal y resolver incidencias.
Explicar que resolver no apaga equipos ni borra alertas; una causa persistente puede crear
otra incidencia. Mostrar configuración cambiada y actividad automática con actor Sistema.

### 5 bis. Análisis de imagen con YOLO · H3.2 (ampliación del Sprint 3)

Necesita un entorno con YOLO (`.venv`, ver el README). Cerrar la ventana y volver a abrirla con ese
entorno, con la misma carpeta y el análisis en vivo desactivado:

```bash
LUMINA_SIMULATION=false LUMINA_VISION=false LUMINA_DATA_DIR=/tmp/lumina-sprint4-demo LUMINA_REFRESH_SECONDS=1 .venv/bin/python main.py
```

Con Carlos, tras el escenario normal del paso anterior, resolver la alerta de almacén si queda
alguna abierta y apagar LED y alarma. En otra terminal:

```bash
.venv/bin/python scripts/analizar_imagen.py --datos /tmp/lumina-sprint4-demo --camara cam-almacen --ejemplo
```

En el siguiente ciclo aparece el aviso «Nueva alerta: Persona en zona restringida · Almacén», el LED
y la alarma se encienden y la cámara del almacén muestra el piloto rojo, «YOLO: 4 personas en zona
restringida» y «Ver imagen analizada»; la alerta incluye la foto con las personas recuadradas.
Repetir con `--camara cam-parking`: el parking no es restringido y solo se cuentan las personas.
En el paso 7 la alerta aparece en Registros como «Sistema». Para verlo en vivo, arrancar sin
`LUMINA_VISION=false`: YOLO analiza los vídeos cada pocos segundos y la cámara del almacén, que
muestra clientes, abre la alerta en el primer ciclo.

### 6. Históricos y estadísticas · H4.1

Con Marta, `marta.garcia@lumina.es` / `gerente123`, abrir Históricos. Elegir Hoy y Ayer
(si se desplazó la copia; en caso contrario 14/10 y 13/10), repitiendo con Aforo, Parking,
Temperatura y Humedad. Comprobar barras por hora, máximo con hora y tres últimas lecturas.
Los picos de los datos originales son aforo **110/98 personas** y parking **44/38 coches**,
respectivamente en el día más reciente/anterior; ambos a las **11:00**. Temperatura tiene
máximo **24,2/23,2 °C** a las 13:00; humedad **49/48 %**, respectivamente a las 13:00 y a las 12:00.
Mostrar las horas de mayor afluencia de supermercado y parking del mismo día, también
cuando la variable seleccionada sea temperatura. Son máximos de ocupación observados,
no una estimación de personas que entraron. Si no hay lecturas se indica expresamente.
Repetir el acceso con Seguridad y Administración, conforme a la decisión de permisos.

### 7. Auditoría · H4.2

Con Ana, mostrar Conectados y Actividad reciente en el dashboard. Abrir Registros y
filtrar Sesión, Usuarios, Configuración, Actuador y Alerta. Señalar un inicio de sesión,
un control manual con nombre del operador y acciones de reglas con usuario Sistema (también la
alerta de la cámara del paso 5 bis, «… detectadas por YOLO»),
todos con fecha, acción y categoría. La cuenta Carlos aparece conectada en los datos
iniciales; el contador representa cuentas marcadas conectadas, no pestañas ni conexiones IoT.
Cerrar sesión y volver a entrar: aparecen ambos eventos. Cerrar la ventana, reabrirla
con la misma carpeta y comprobar el cierre que dejó registrado el apagado del servidor.
Si el registro no es escribible, la acción principal se conserva y el diagnóstico informa
del fallo; este caso se demuestra con los tests, sin dañar la carpeta de demostración.

### 8. Adaptación, permisos y cierre · H4.3

Recorrer Login/Registro, Dashboard, Mi perfil, Usuarios (incluidos alta y diálogo de edición),
Supervisión, Configuración, Históricos y Registros con la ventana a **390 px** y a **1200 px**.
Comprobar etiquetas, botones, orden de lectura, barras, campos y desplazamiento local de tablas.
Con Marta no aparecen controles ni administración; sus rutas directas se redirigen.
Con Carlos hay supervisión/controles e históricos, sin configuración, usuarios ni registros.
Con Ana están disponibles todas las funciones salvo gestionar administradores, que solo tiene
Elena. Retirar un rol con una página abierta y
comprobar que el siguiente refresco/acción revalida el acceso. Mostrar los tres comandos
de verificación y sus resultados; cerrar sesión y ventana al terminar.

### 9. Versión final: caja e inventario, recuento de personas y antirrobo

Con la misma carpeta y la misma orden de la preparación (datos en vivo y análisis desactivados):

1. **Caja.** Entrar con Lucía, `lucia.perez@lumina.es` / `cajero123`. Su dashboard muestra las 4 ventas
   de ejemplo de hoy (35,48 €) con el reloj fijo de los datos; con el reloj real, «Ventas de hoy» empieza
   en 0. Abrir **Caja**, añadir 3 × Barra de pan y 4 × Aceite de oliva virgen extra 1 L (los 4 que
   quedan) y cobrar en efectivo: «Cobrado: 37,60 €», la venta aparece en «Últimas ventas» y salta el
   aviso **«Sin stock: Aceite de oliva virgen extra 1 L»**. El aceite desaparece de los productos de la
   caja y el menú «Inventario» muestra un producto agotado. Pedir más unidades de las que hay: la caja
   avisa «Solo quedan N en stock» y no cobra.
2. **Inventario.** Con Marta (gerente), abrir **Inventario**: el aceite sale «Sin stock», con el aviso y
   sin botones. Con Ana, pulsar «Reponer» en el aceite e indicar 20 unidades: vuelve a «Disponible».
   En Registros, filtrar **Ventas** e **Inventario**: la venta con el nombre de Lucía, «Sin stock: …»
   como Sistema y la reposición con el nombre de Ana.
3. **Antirrobo.** Con Carlos, en Supervisión, panel **Antirrobo**: pulsar «Simular robo». Aparecen el
   aviso «Nueva alerta: Posible robo · Zona de tienda», la alerta con el producto («… con la etiqueta
   activa en el arco antirrobo de la salida») y «Alarma del arco antirrobo: encendida». El stock aún no
   cambia. Pulsar **«Confirmar robo»** en la alerta: «Robo confirmado: el producto sale del stock», el
   producto tiene una unidad menos en Inventario y la alarma se apaga sola. Después, pulsar **«Simular
   falsa alarma»**: el simulador cobra una unidad y su etiqueta sigue activa; la alerta avisa «Probable
   falsa alarma: ese producto se acaba de cobrar en caja» y cita la venta. Pulsar **«Falsa alarma»**: el
   stock no cambia (solo baja la unidad vendida). En Registros quedan los dos veredictos con el nombre de
   Carlos. Explicar por qué no se hace con cámaras ([sprint-4.md](sprint-4.md#antirrobo-por-qué-no-se-hace-con-las-cámaras)).
4. **Recuento de personas.** Necesita YOLO: el entorno `.venv` o el ejecutable. Arrancar sin
   `LUMINA_VISION=false`. En Supervisión, las cámaras 3, 4 y 5 (Cajas, Pasillos y Entrada) muestran lo
   que ve YOLO, y el panel **Personas en la tienda (YOLO)** da el total de personas distintas, las
   detecciones y cuántas personas se han contado una sola vez por salir en dos cámaras. El dashboard
   muestra el mismo panel. Señalar en los vídeos a una persona en la parte común de dos cámaras.
5. **En vivo.** Arrancar sin `LUMINA_SIMULATION=false`: las ventas del «Simulador de cajas» aparecen en
   Caja e Inventario, con más ventas cuanta más gente hay; de vez en cuando salta el arco, por un robo o
   por una etiqueta sin desactivar de algo recién cobrado (nunca mientras otro aviso siga pendiente), y
   el proveedor repone lo que lleva 15 minutos sin stock.

### 10. Revisión del 09/12/2026: comentarios del profesor

Con datos en vivo y análisis de imagen (sin `LUMINA_SIMULATION=false` ni `LUMINA_VISION=false`) y un
puerto fijo para poder usar `curl`:

```bash
LUMINA_PORT=8765 LUMINA_DATA_DIR=/tmp/lumina-sprint4-demo ../lumina-sprint1/.venv/bin/python main.py
```

Con el entorno del Sprint 1 no hay YOLO: todo se ve igual salvo la nota de análisis del punto 2, que
necesita el entorno `.venv` o el ejecutable.

1. **Alertas al instante.** Con Carlos en Supervisión, ejecutar en otra terminal
   `../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario movimiento`. La alerta «Movimiento en zona
   restringida» y el aviso «Nueva alerta» aparecen en menos de un segundo, sin esperar al refresco de
   5 s, y el contador del menú sube a la vez. Lo mismo en el dashboard («N alertas pendientes»).
2. **Parking sin YOLO.** La cámara 2 (Parking) muestra su vídeo con «Solo vídeo · sin análisis de
   imagen», sin recuadros ni «Ver imagen analizada»; la nota de análisis dice «El parking no se analiza».
3. **Ruido en el parking.** Con el dashboard abierto, ejecutar
   `../lumina-sprint1/.venv/bin/python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario ruido --intervalo 8`: durante 8 s el contador del
   parking da una lectura vacía. El panel sigue mostrando las mismas plazas ocupadas, con «Lectura no
   válida descartada: se mantiene la última válida del contador», y al volver la lectura buena el aviso
   desaparece. Con `--escenario fallo` (error del propio sensor) el panel dice «Sin datos», nunca
   «0 plazas ocupadas».
4. **Imágenes protegidas.** Con la aplicación abierta, en una terminal:
   `curl -i http://127.0.0.1:8765/assets/camaras/tienda.webm` → **401** sin el vídeo; lo mismo con una
   imagen de alerta (`curl -i http://127.0.0.1:8765/capturas/<nombre>.jpg`, con un nombre de la carpeta
   `/tmp/lumina-sprint4-demo/capturas`). `curl -i http://127.0.0.1:8765/assets/modelos/yolo26n.onnx`
   → **404**. En la ventana, con Carlos, los vídeos y las imágenes se siguen viendo. Que una cuenta sin
   supervisión (Marta) reciba **403** lo comprueba la prueba automática
   `test_camera_videos_and_images_need_a_supervision_session`.
5. **Robo o falsa alarma.** Repetir el punto 3 del paso 9: «Simular robo» y «Confirmar robo» (el stock
   baja), «Simular falsa alarma» y «Falsa alarma» (el stock no cambia). Una alerta de posible robo ya
   no tiene «Marcar resuelta».

## Auditoría técnica

Se conservan el valor inicial `None` de `LiveData`, el reintento tras fallo, el único ciclo
de reglas en un hilo, la validación de configuración al leer y el borrador del formulario.
Las pruebas nuevas cubren JSON incompleto, claves de tipo incorrecto, registros ausentes,
NaN/infinito, temperaturas negativas y números desbordados. También cubren nombres de
responsable vigentes, ausencia de secretos, rechazo sin escrituras, concurrencia entre
repositorios, retención por fecha y empates, y fallos de registro de todas las operaciones.
Los intentos fallidos solo se anotan mientras cuentan (tres por cuenta hasta el desbloqueo),
así que repetirlos no desplaza entradas antiguas del registro:
`test_intentos_fallidos_bloqueo_y_desbloqueo_quedan_registrados_sin_desbordar`.
`test_sesion_rechaza_cuentas_corruptas_sin_autorizar_con_cache` comprueba la lectura estricta
al autorizar; `test_cuentas_danadas_no_rompen_rutas_ni_autorizan_acceso` recorre todas las
rutas con cuentas dañadas, sin construir pantallas privadas ni perder los datos.
Los cerrojos coordinan hilos del mismo proceso; el lanzador mantiene una instancia por
carpeta. No hay una transacción conjunta de varios JSON ni coordinación con escritores
externos. El simulador de terminal no genera series históricas; con los datos en vivo, la
aplicación anota la muestra horaria de cada variable (`HistoryRecorder`), venga la lectura de la
simulación interna, del simulador o de la maqueta.

La integración del 02/12/2026 trae del Sprint 3 la corrección de `ProtectedPage.act_async` para
NiceGUI 3.19: antes, con esa versión, «Volver a automático» o «Guardar configuración» fallaban al
avisar si un refresco redibujaba la página mientras trabajaban
(`test_async_actions_survive_a_refresh_while_they_run`). También trae el borrado seguro de los
diálogos al cerrar la pestaña (`test_closing_the_page_with_a_dialog_open_leaves_no_error`).

## Resultado de las herramientas

| Comprobación | Resultado final |
| --- | --- |
| `../lumina-sprint1/.venv/bin/python -m pytest -q -p no:cacheprovider` | **766 tests superados y 14 omitidos** (los que necesitan YOLO u OpenCV de verdad). |
| `.venv/bin/python -m pytest -q -p no:cacheprovider` (YOLO real, NiceGUI 3.19) | **780 tests superados**, incluidos los que comparan YOLO con OpenCV y ultralytics y el recuento con YOLO real. |
| `../lumina-sprint1/.venv/bin/mypy` y `.venv/bin/mypy` | **Sin errores en 105 ficheros** (modo estricto: código, scripts y tests). |
| `../lumina-sprint1/.venv/bin/ruff check .` | **Sin incidencias**. |

Resultados anteriores: 574 tests antes de integrar YOLO; 626 (YOLO real) y 622 más 4 omitidos
(Sprint 1) tras integrarlo. La versión final añade 118: 95 de los tres retos, de YOLO con OpenCV y de
la actualización de carpetas de datos, y 23 casos de pruebas parametrizadas existentes que ahora
incluyen el perfil de cajero, los ficheros de inventario y ventas y las cámaras interiores. La
revisión del 09/12/2026 (resultados del 10/12/2026) pasa de 744 a 780: 31 tests nuevos en
`test_revision.py` y `test_revision_ui.py` y 5 más en `test_vision.py`, `test_facility.py`,
`test_desktop.py` y `test_store.py`. Varias pruebas anteriores se han adaptado a los cambios pedidos:
la cámara del parking ya no se analiza, una lectura no válida suelta mantiene la última válida y un
posible robo ya no descuenta el stock hasta que se confirma.

Los comandos se han ejecutado desde esta carpeta con los dos entornos.
Se conservan los datos previos y el ejemplo limpio de registros. El ejecutable
`dist/Lumina Sprint 4.app` se construyó con `scripts/empaquetar.py` y se probó el 31/10/2026: abría su
ventana, bloqueaba y desbloqueaba una cuenta con sus entradas en Registros y al cerrarla no dejaba
sesiones abiertas. **El 02/12/2026 se regeneró como versión final** (255 MB, con OpenCV y el modelo
ONNX, sin PyTorch). Se probó en macOS en modo servidor, sin abrir ventana, sobre una copia de la
carpeta de datos que dejó en este equipo el ejecutable del 31/10/2026. Sirvió la pantalla de inicio de
sesión y completó la carpeta una sola vez (inventario, ventas, cámaras interiores, alarma del arco,
cuentas que faltaban y vídeo de las cámaras 1 y 2) sin cambiar lo que había. En menos de un minuto
YOLO analizó las cinco cámaras con OpenCV, la del almacén abrió la alerta de persona en zona
restringida, el recuento dio 7 personas distintas de 9 detecciones y el simulador de cajas registró
sus ventas, sin errores en el diagnóstico. La ampliación se comprobó además en un navegador real (Chrome sin ventana): los dos
vídeos se reproducen sin reiniciarse con los refrescos, la hora avanza, la simulación genera
lecturas, alertas y la muestra horaria de Históricos. Queda la demostración presencial del guion.

La revisión del 09/12/2026 se comprobó con la aplicación arrancada desde el código (no con el
ejecutable), con datos en vivo y YOLO, en Chrome sin ventana. Una alerta de movimiento se vio en
Supervisión 0,6 s después de escribir el sensor (antes, 6,6 s). Sin sesión, `curl` recibió 401 en los
vídeos y en una imagen de alerta, y 404 en el modelo. Con la sesión de Seguridad los cinco vídeos se
reproducían y la imagen de la alerta se cargaba. La cámara del parking mostraba «Solo vídeo · sin
análisis de imagen». Con `--escenario ruido` el panel del parking mantuvo sus plazas ocupadas y mostró
«Lectura no válida descartada».

**El ejecutable se regeneró el 10/12/2026** con la revisión (`scripts/empaquetar.py`, 255 MB, NiceGUI 3.19,
OpenCV y el modelo ONNX, sin PyTorch). Se probó en modo servidor, sin abrir ventana, primero sobre una
copia de la carpeta de datos que dejó en este equipo el ejecutable del 02/12/2026. La carpeta pasó a
la versión 2026-12-09 cambiando un solo dato: la cámara del parking deja de analizarse. YOLO analizó con
OpenCV las cámaras del almacén, Cajas, Pasillos y Entrada, y no la del parking. La simulación de cajas
siguió registrando ventas y no hubo errores en el diagnóstico. Sin sesión, `curl` recibió 401 en los
vídeos y en una imagen de alerta, y 404 en el modelo. Después, sobre una copia de `data/` y en Chrome
sin ventana, se comprobó lo siguiente:
- Los cinco vídeos se reprodujeron y la cámara del parking mostraba «Solo vídeo · sin análisis de imagen».
- Una alerta de movimiento apareció en Supervisión 1,2 s después de escribir el sensor.
- Con Carlos, «Simular falsa alarma» y «Falsa alarma» dejaron el stock como estaba, y «Simular robo» y
  «Confirmar robo» lo bajaron una unidad. Al cerrar cada aviso, la alarma del arco se apagó sola.

En las carpetas de iCloud Drive (como `Documents`), `codesign --verify --strict` rechaza la app copiada
en `dist/` por los atributos que añade iCloud; le pasaba igual al ejecutable del 02/12/2026. La firma se
verifica en la carpeta temporal donde se construye, antes de copiarla.

## Capturas

Tomadas con los datos de ejemplo, los escenarios `critica` y `movimiento` del simulador y el
histórico desplazado a la fecha actual, como en la preparación del guion:

Las capturas son anteriores a la ampliación del 04/11/2026: muestran las cámaras simuladas.

| Pantalla | Captura |
| -------- | ------- |
| Dashboard de administración: actividad reciente y accesos directos | ![](capturas/sprint-4/01-dashboard-administracion.png) |
| Históricos: gráfica por horas, máximo, últimas lecturas y horas de mayor afluencia | ![](capturas/sprint-4/02-historicos.png) |
| Registros de actividad con filtro por categoría | ![](capturas/sprint-4/03-registros.png) |
| Supervisión | ![](capturas/sprint-4/04-supervision.png) |
| Dashboard del gerente | ![](capturas/sprint-4/05-dashboard-gerente.png) |
| Históricos en el móvil (390 px) | ![](capturas/sprint-4/06-movil-historicos.png) |
| Supervisión en el móvil (390 px) | ![](capturas/sprint-4/07-movil-supervision.png) |
| Registros en el móvil (390 px) | ![](capturas/sprint-4/08-movil-registros.png) |

Las capturas del análisis de imagen con YOLO están con las del Sprint 3
([06](capturas/sprint-3/06-yolo-zona-restringida.png) y [07](capturas/sprint-3/07-yolo-imagen-analizada.png)).
Las capturas de los sprints anteriores están en [capturas/sprint-3/](capturas/sprint-3/),
[capturas/sprint-2/](capturas/sprint-2/) y [capturas/](capturas/) (Sprint 1).
