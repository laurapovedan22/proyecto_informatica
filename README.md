# Lumina · Sprint 4 · Entrega final de la fase 1

Plataforma IoT de supervisión de un supermercado y su parking. Proyecto de Ingeniería
Informática 1 · Universidad Europea · 2026-27. **Sprint 4: 30 de noviembre–13 de diciembre
de 2026; tres historias, 22 horas; entrega final el 13 de diciembre.**

Esta carpeta conserva los Sprints 1–3 y añade H4.1–H4.3: históricos, registro completo de
actividad, adaptación a móvil/escritorio y validación de los tres perfiles. Aplicación de
escritorio con ventana nativa pywebview, Python 3.13, NiceGUI 3.18 o 3.19 y almacenamiento JSON.
Se mantiene compatibilidad con Python ≥3.11, mypy estricto y ruff `py311`.

**Ampliación del 04/11/2026** ([detalle](docs/sprint-4.md#ampliación-del-04112026-superadministrador-cámaras-con-vídeo-y-datos-en-vivo)),
igual que en los Sprints 2 y 3:

- **Superadministrador.** Los administradores ya no se pueden modificar entre sí: solo el
  superadministrador gestiona los perfiles y permisos de los administradores, sus datos, su
  activación («cerrar la cuenta») y su desbloqueo, y solo él asigna el perfil de administrador.
- **Cámaras funcionales.** Cada cámara reproduce un vídeo real de videovigilancia (interior de
  una tienda y aparcamiento), con rótulo «EN DIRECTO» y hora que avanza.
- **Datos en vivo.** La aplicación simula continuamente las lecturas de los sensores; las reglas
  las evalúan como las de la maqueta y cada hora queda una muestra en «Históricos», de modo que
  «Hoy» crece en directo.

**Ampliación del 18/11/2026: análisis de imagen con YOLO** ([detalle](docs/sprint-3.md#ampliación-del-18112026-análisis-de-imagen-con-yolo)).
En cada refresco, YOLO busca personas en un fotograma de cada cámara. Funciona como un sensor de
movimiento de la zona de la cámara: si ve a alguien en una **zona restringida**, se enciende un
piloto rojo sobre la imagen, las reglas encienden el **LED de aviso y la alarma** de la zona y abren
una alerta «Persona en zona restringida» con la **imagen marcada** (las personas recuadradas).
En las zonas no restringidas solo se cuentan las personas. Se incorporó al Sprint 3 después de
crear esta carpeta y se ha integrado aquí el 02/12/2026 con las correcciones de sus revisiones del
18/11 y del 25/11; las alertas de las cámaras también quedan en «Registros» como **Sistema**.

**Versión final del 02/12/2026: tres retos** ([detalle](docs/sprint-4.md#versión-final-del-02122026-caja-e-inventario-recuento-de-personas-y-antirrobo)):

- **Caja e inventario.** Nuevo perfil **Cajero**. En **Caja** se cobran tickets y cada venta descuenta
  el stock en el acto. En **Inventario** se ven el stock, las ventas de hoy y los más vendidos, y
  Administración repone. Con los datos en vivo, unos clientes simulados pagan en las tres cajas y el
  proveedor repone lo que lleva un rato agotado. Cuando un producto se queda **sin stock**, salta un
  aviso en cualquier pantalla abierta de quien consulta el inventario y queda en «Registros».
- **Recuento de personas con YOLO.** Tres cámaras nuevas dentro de la tienda (Cajas, Pasillos y
  Entrada; ninguna en el parking) con imágenes que se solapan. Lumina combina lo que ve YOLO en las
  tres y cuenta **una sola vez** a quien sale en dos cámaras a la vez.
- **Antirrobo.** Con las cámaras no es viable: YOLO detecta personas, no el gesto de esconder un
  producto, y cada falsa alarma acusaría a un cliente. Se hace como en los supermercados: **etiquetas
  antirrobo** en los productos caros, que la caja desactiva al cobrar, y un **arco en la salida**. Una
  etiqueta activa en el arco abre la alerta «Posible robo» con el producto y la imagen de la cámara de
  la entrada, y enciende la alarma del arco. Seguridad puede probarlo con «Simular robo».

**Revisión del 09/12/2026: comentarios del profesor** ([detalle](docs/sprint-4.md#revisión-del-09122026-comentarios-del-profesor)):

- **Alertas al instante.** Una alerta nueva se ve en todas las pantallas abiertas en menos de un
  segundo (antes, entre 5 y 10 s).
- **Parking sin YOLO.** La cámara del parking solo muestra su vídeo: no se analiza ni abre alertas.
- **Ruido en el parking.** Una lectura no válida suelta se descarta y se mantiene la última válida;
  si el fallo dura más de 30 s, el panel dice «Sin datos» y se abre «Fallo de sensor». La ocupación
  ya no salta a 0.
- **Imágenes protegidas.** Los vídeos y las imágenes de YOLO solo se sirven a una sesión con permiso
  de supervisión: con `curl` sin sesión se recibe 401 y con una cuenta sin permiso, 403.
- **Robo o falsa alarma.** El aviso del arco se cruza con las ventas: si el producto se acaba de cobrar,
  se marca como probable falsa alarma (etiqueta sin desactivar). Seguridad lo cierra con «Confirmar
  robo» (el producto sale del stock) o «Falsa alarma» (el stock no cambia).

El ejecutable incluye ya el análisis de imagen: el mismo YOLO26n en formato ONNX, ejecutado con
OpenCV y sin PyTorch.

## Funciones y perfiles

| Pantalla o función | Cajero | Gerente | Seguridad | Administración | Superadministración |
| --- | :---: | :---: | :---: | :---: | :---: |
| Dashboard: ambiente, aforo, parking, personas en la tienda y estado de equipos | ✓ | ✓ | ✓ | ✓ | ✓ |
| Mi perfil y contraseña | ✓ | ✓ | ✓ | ✓ | ✓ |
| Históricos: cuatro variables, periodos, máximos y afluencia | ✓ | ✓ | ✓ | ✓ | ✓ |
| Caja: cobro de tickets con descuento de stock | ✓ | | | ✓ | ✓ |
| Inventario: stock, ventas, más vendidos y avisos de «Sin stock» | ✓ | ✓ | | ✓ | ✓ |
| Reponer stock | | | | ✓ | ✓ |
| Supervisión: sensores, cámaras con YOLO, recuento, arco antirrobo, alertas y actuadores | | | ✓ | ✓ | ✓ |
| Configuración, usuarios, solicitudes, roles y desbloqueo de cuentas | | | | ✓ | ✓ |
| Registros, usuarios conectados y actividad reciente | | | | ✓ | ✓ |
| Administradores: perfiles y permisos, datos, activación y desbloqueo | | | | | ✓ |

Jerarquía: superadministrador > administrador > seguridad, gerencia y caja. Cada cuenta solo modifica
cuentas de rango inferior al suyo, así que los administradores no pueden tocarse entre sí ni crear
o ascender administradores. El perfil de superadministrador no se asigna ni se modifica desde la
aplicación.

Seguridad conserva «Consultar estadísticas», según sus casos de uso y el permiso existente.
Gerencia consulta estados sin botones de control ni administración. Los permisos se revalidan
al navegar, al actuar, en cada refresco y dentro de las transacciones de escritura.

Tres contraseñas incorrectas seguidas bloquean la cuenta, incluso para la contraseña correcta;
solo Administración la desbloquea desde «Usuarios» (las cuentas de administración, el
superadministrador), y el dashboard avisa de las bloqueadas que quien mira puede desbloquear.

En **Históricos** (`/historicos`) se eligen aforo, parking, temperatura o humedad y un día.
Siempre aparecen Hoy y Ayer, además de los días disponibles en `historicos.json`. Gráfica,
máximo con hora, tres últimas lecturas y horas de mayor afluencia corresponden al mismo día.
Se indican periodos vacíos y se omiten NaN/infinitos con aviso. La afluencia expresa la mayor
ocupación observada en aforo y parking, incluidos empates; no estima entradas por hora.
Con los datos en vivo, cada hora de «Hoy» recibe una muestra (`HH:00`) que se actualiza mientras
la hora está en curso; se conservan como máximo 5000 lecturas.

En **Registros** (`/registros`, solo Administración) se muestran fecha, usuario, acción y
categoría con filtro. El dashboard incluye conectados y las cinco entradas más recientes.
Se registran accesos y cierres (también al cerrar la ventana), contraseñas incorrectas,
bloqueos y desbloqueos, solicitudes/cuentas, perfil, contraseña, controles manuales y por
reglas, alertas y configuración. Las reglas usan
**Sistema**. No se guardan contraseñas ni hashes en el log. Se conservan **1000 entradas**
como máximo; fallar su escritura no invalida la operación principal ya confirmada.

## Instalación y uso manual

Python 3.13, NiceGUI 3.18 o 3.19 y pywebview; compatible con Python ≥ 3.11. `requirements.txt`
incluye `ultralytics` (YOLO), que instala también PyTorch y OpenCV (unos 700 MB en macOS; más en
Windows y Linux). Desde esta carpeta, para crear un entorno propio:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python main.py
```

En Windows se activa con `.venv\Scripts\activate`. `main.py` abre la ventana nativa;
los tests descritos abajo no abren ventanas ni navegadores.

La primera vez que analiza imágenes descarga en `descargas/` (ignorada por git) el modelo
`yolo26n.pt` (5 MB); hace falta conexión solo esa vez. Sin `ultralytics` pero con OpenCV (como en el
ejecutable), usa el mismo modelo en ONNX que viene en `assets/modelos/`. Sin ninguno de los dos la
aplicación funciona igual y Supervisión indica que el análisis no está disponible.

Al ejecutar desde el código, la primera vez se copian los datos de ejemplo de `data/` en
`datos-locales/` (ignorada por git) y la aplicación trabaja sobre esa copia, porque con los datos
en vivo escribe continuamente. `data/` no se modifica: la usan los tests y el ejecutable. Para
volver a empezar con los datos de ejemplo, basta con borrar `datos-locales/`.

| Perfil | Correo de demostración | Contraseña |
| --- | --- | --- |
| Superadministración | `elena.navarro@lumina.es` | `superadmin123` |
| Administración | `ana.lopez@lumina.es` | `admin123` |
| Administración | `javier.moreno@lumina.es` | `admin123` |
| Seguridad | `carlos.ruiz@lumina.es` | `seguridad123` |
| Gerente | `marta.garcia@lumina.es` | `gerente123` |
| Cajero | `lucia.perez@lumina.es` | `cajero123` |

Si se bloquea la cuenta del superadministrador, se recupera editando `usuarios.json` en la
carpeta de datos (`datos-locales/` desde el código): `"bloqueado": false` e
`"intentos_fallidos": 0` en esa cuenta.

Los datos de ejemplo mantienen el **14/10/2026 a las 14:30**, con históricos del 13 y 14.
Al usar el reloj real, elegir esas fechas en el selector. Hoy/Ayer pueden estar vacíos;
no se sustituyen por datos de otro día. El guion de validación explica cómo desplazar las
fechas únicamente en una copia de demostración para enseñar Hoy/Ayer con lecturas.

## Configuración, reglas y simulación

`LUMINA_DATA_DIR` selecciona la carpeta JSON. `LUMINA_REFRESH_SECONDS` fija el intervalo
(5 s por defecto); con 0 se desactivan ciclos y refrescos periódicos. Las acciones explícitas
siguen funcionando. `LUMINA_SIMULATION=false` desactiva los datos en vivo y `LUMINA_VISION=false`,
el análisis de imagen con YOLO (ver [su apartado](#análisis-de-imagen-con-yolo)).

**Caja y antirrobo en vivo.** Con los datos en vivo, la aplicación simula también la actividad de las
cajas: unos clientes pagan más a menudo cuanta más gente hay en la tienda, de vez en cuando salta el arco
(uno cada 15 minutos de media, nunca mientras otro aviso de robo siga pendiente), por alguien que sale
con un producto etiquetado sin pagar o por una etiqueta que no se desactivó al cobrar, y el proveedor
repone los productos que llevan 15 minutos sin stock. El escenario `ruido` del simulador
(`scripts/simular_sensores.py --escenario ruido`) escribe una lectura no válida del contador del parking
y, pasados `--intervalo` segundos, la válida: la ocupación no cambia.

**Datos en vivo (por defecto).** Mientras no haya maqueta física, la aplicación genera ella misma
una lectura nueva de cada sensor operativo en cada refresco (afluencia según la hora, temperatura
y humedad estables con un ciclo diario, coches en el acceso y detecciones breves) y anota la
muestra horaria del histórico. Las reglas evalúan esas lecturas como las de la maqueta: una
detección en una zona restringida abre una alerta (una sola abierta por sensor) y enciende LED y
alarma. No se tocan los sensores sin lectura, en error o desactualizados, y si el simulador de
terminal o la maqueta escriben un sensor, la simulación se lo deja durante dos minutos desde su
última escritura: los escenarios funcionan igual.

**Cámaras.** Los datos de ejemplo usan dos grabaciones reales de videovigilancia de dominio
público de Wikimedia Commons ([interior de una tienda](https://commons.wikimedia.org/wiki/File:HD_CCTV_Camera_video_3MP_4MP_iProx_CCTV_HDCCTVCameras.net_retail_store.webm)
y [aparcamiento](https://commons.wikimedia.org/wiki/File:BLK-HDPTZ12_Security_Camera_Parking_Lot_Surveillance_Video.webm),
480p WebM). Desde el 18/11/2026 se guardan en `assets/camaras/` y la aplicación las sirve en
`/assets/camaras/…`: se ven sin conexión y YOLO analiza el mismo fichero (Wikimedia rechaza que un
programa descargue sus vídeos). Cada cámara puede apuntar a otra URL de vídeo, imagen o MJPEG en
`sensores.json`; si el navegador no puede reproducirla, la cámara indica «Sin señal de vídeo».
Las cámaras 3, 4 y 5 (Cajas, Pasillos y Entrada) están dentro de la tienda y sus imágenes se solapan.
Son recortes de la misma grabación del interior, con los mismos fotogramas a la misma hora
(`scripts/recortar_camaras.py`, que solo hay que ejecutar si se cambia la `vista` de una cámara).
Una carpeta de datos de una versión anterior (`datos-locales/` o la del ejecutable) se completa una
sola vez al arrancar con lo que le falta de los datos de ejemplo: inventario, ventas, las cámaras,
equipos y cuentas que no tiene (cámaras interiores, alarma del arco, cuenta de cajero…) y el vídeo de
las cámaras de ejemplo que no lo tenían. No se cambia ningún valor que ya tuviera, así que conserva las
URL de sus vídeos: si eran de Internet, hay que borrarla (o cambiar las URL) para usar las copias locales.
`LUMINA_RELOAD`, `LUMINA_DARK_MODE` y `LUMINA_PORT` permiten ajustar recarga, apariencia y
puerto. El modo normal es nativo con servidor local en `127.0.0.1`.

Un único temporizador del servidor evalúa reglas en un hilo. La configuración se valida
al leer y al guardar; el formulario conserva borradores durante los refrescos. El motor
crea alertas por temperatura crítica, movimiento restringido y fallo de sensor, sin duplicar
incidencias abiertas del mismo tipo/zona/sensor. El ventilador usa la temperatura máxima
operativa de su zona: enciende por encima del umbral y apaga a umbral −0,5 °C; respeta
el modo manual hasta «Volver a automático». Movimiento restringido activa LED y alarma;
no se apagan al resolver una alerta. Si persiste la causa, una incidencia resuelta permite
crear otra nueva. Una cámara cuyo último análisis de YOLO ve personas en una zona restringida
cuenta como movimiento de esa zona: alerta `persona_zona_restringida` (una abierta por cámara) con
la imagen marcada, y LED y alarma encendidos en automático. Los actuadores se simulan en JSON
durante la fase 1.

Preparar una copia nueva de `data/` para la demostración y usar la misma ruta en aplicación
y simulador. Por ejemplo, instrucciones manuales:

```bash
cp -R data /tmp/lumina-sprint4-demo
python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --escenario normal
LUMINA_SIMULATION=false LUMINA_DATA_DIR=/tmp/lumina-sprint4-demo LUMINA_REFRESH_SECONDS=1 python main.py
```

`LUMINA_SIMULATION=false` hace que cada paso del guion sea determinista; para enseñar los datos
en vivo, arrancar sin esa variable.

En otra terminal ejecutar escenarios `calor`, `critica`, `movimiento`, `fallo` o `normal`;
cada uno escribe una vez y termina. También se conserva la simulación aleatoria:

```bash
python scripts/simular_sensores.py --datos /tmp/lumina-sprint4-demo --intervalo 3 --semilla 7 --movimiento --ciclos 10
```

El simulador de terminal modifica sensores; las reglas de la aplicación generan alertas y cambios
de equipos. Él no escribe históricos: con los datos en vivo, la propia aplicación anota la muestra
horaria con las lecturas operativas, vengan de la simulación interna, del simulador o de la maqueta.

## Análisis de imagen con YOLO

`LuminaApp` ejecuta en segundo plano, cada `LUMINA_REFRESH_SECONDS`, el ciclo de
`VisionController` (`controllers/vision.py`):

1. Toma el fotograma actual de cada cámara activa que se analiza (`VideoFrameReader`, con OpenCV),
   recorriendo el vídeo en bucle según la hora, como en pantalla. La del parking no se analiza
   (`"analisis_imagen": false`): solo se ve su vídeo. Las cámaras de ejemplo usan los vídeos de
   `assets/camaras/`, que la aplicación sirve a la pantalla solo con una sesión de supervisión, igual
   que las imágenes de `capturas/`; un vídeo de Internet se descargaría una vez en `descargas/videos/`.
2. YOLO (`YoloPersonDetector`, modelo preentrenado `yolo26n.pt`) busca personas (clase *person* de COCO,
   confianza ≥ 50 %).
3. Guarda en la cámara (`sensores.json` › `camaras`) cuántas personas ve y cuándo y, si ve a
   alguien, la imagen con las personas recuadradas en `capturas/` (dentro de la carpeta de datos):
   en rojo y con el rótulo «PERSONA EN ZONA RESTRINGIDA» si la zona es restringida.
4. Las reglas (`RulesController`) lo tratan como un sensor de movimiento: en una zona restringida
   encienden el LED y la alarma y abren la alerta con la imagen, sin repetirla mientras siga abierta.

**Recuento de la tienda.** Cada cámara de la tienda tiene en `sensores.json` su `vista` (qué parte
del plano cubre) y guarda los recuadros de las personas que ve YOLO (`detecciones`). `HeadcountFusion`
sitúa los recuadros en el plano y empareja los de cámaras distintas que coinciden en la parte común de
sus imágenes: cada pareja es una sola persona. Supervisión y el dashboard muestran el total («N
personas distintas»), las detecciones y cuántas personas se han contado una sola vez.

En **Supervisión**, cada cámara indica lo que ve YOLO («YOLO: 2 personas en zona restringida ·
Hoy · 18:05»), enciende un piloto rojo sobre el vídeo y permite abrir la imagen analizada. Cada
alerta de una cámara muestra su imagen. Las capturas que ya no usa ninguna cámara ni ninguna
alerta se borran a los dos minutos; las de las alertas se conservan como prueba.

| Variable | Por defecto | Uso |
| --- | --- | --- |
| `LUMINA_VISION` | `true` | `false` desactiva el análisis de imagen |
| `LUMINA_YOLO_MODEL` | `yolo26n.pt` | otro modelo de ultralytics (p. ej. `yolo26s.pt`, más preciso y lento), la ruta de un `.pt` o la de un `.onnx` (con OpenCV) |

**Sin PyTorch.** `OnnxPersonDetector` ejecuta YOLO26n exportado a ONNX (`assets/modelos/yolo26n.onnx`,
9 MB) con el módulo DNN de OpenCV: prepara la imagen como ultralytics (640 × 384, la entrada de
ultralytics para vídeo 16:9) y elimina los recuadros repetidos con NMS. Lo usa el ejecutable y
cualquier instalación con OpenCV pero sin ultralytics. En los vídeos de la tienda encuentra las
mismas personas que `yolo26n.pt`. `scripts/exportar_modelo_onnx.py` lo vuelve a exportar (necesita
ultralytics y `pip install onnx`).

Para analizar una foto concreta como si la hubiera captado una cámara (por ejemplo, en una
demostración con `LUMINA_VISION=false`):

```bash
python scripts/analizar_imagen.py --datos /tmp/lumina-sprint4-demo --camara cam-almacen --imagen foto.jpg
python scripts/analizar_imagen.py --datos /tmp/lumina-sprint4-demo --camara cam-almacen --ejemplo
```

`--ejemplo` usa la foto de un autobús con cuatro peatones que trae ultralytics. El análisis de un
programa externo manda durante dos minutos sobre el análisis en vivo, igual que los escenarios del
simulador. Se desactivan la telemetría, los avisos de versión y las instalaciones automáticas de
ultralytics (`YOLO_OFFLINE=1`); solo se conecta para descargar el modelo y los vídeos. ultralytics
y sus modelos tienen licencia AGPL-3.0, válida para este proyecto académico.

## Verificación de la entrega

Desde esta carpeta se comprueba con el entorno propio (`.venv`, con YOLO y NiceGUI 3.19) y con
el del Sprint 1 (NiceGUI 3.18, sin YOLO), sin modificarlo:

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/mypy
.venv/bin/ruff check .
../lumina-sprint1/.venv/bin/python -m pytest -q -p no:cacheprovider
```

**Resultado tras la revisión del 09/12/2026 (comprobado el 10/12/2026): 780 tests superados** con el
entorno con YOLO real (NiceGUI 3.19). Con el entorno del Sprint 1 (NiceGUI 3.18, sin YOLO), **766
superados y 14 omitidos** porque necesitan YOLO u OpenCV de verdad. mypy estricto sin errores en 105
ficheros (código, scripts y tests) con los dos entornos; ruff sin incidencias. La revisión añade 36
tests a los 744 de la versión final (`test_revision.py`, `test_revision_ui.py` y casos en
`test_vision.py`, `test_facility.py`, `test_desktop.py` y `test_store.py`). La versión final tenía 118
tests más que tras integrar YOLO (626): 95
nuevos de caja e inventario (`test_store.py` y `test_store_ui.py`), recuento de personas
(`test_headcount.py`), YOLO con OpenCV y actualización de carpetas de datos, más 23 casos de pruebas
parametrizadas que ya existían y ahora recorren también el perfil de cajero, los dos ficheros nuevos y
las cámaras interiores. Los tests desactivan los datos en vivo y el análisis de imagen salvo en las
pruebas que los comprueban, que usan un detector de prueba.

Las pruebas usan copias temporales de `data/`, `FixedClock(2026-10-14 14:30)` y simulación
NiceGUI. Comprueban los 15 criterios H1.1–H4.3, el bloqueo tras tres contraseñas incorrectas,
periodos, permisos, refrescos, transacciones, fallos de datos, concurrencia, rotación del registro
y el análisis de imagen. El alcance de la revisión responsive, sin medir píxeles de un navegador,
se detalla en la validación final. El contrato JSON añade, como opcionales, el análisis de las
cámaras (`personas`, `analizada_en`, `captura`, `vista`, `detecciones`), la imagen de las alertas
(`captura`) y los tipos `persona_zona_restringida` y `posible_robo`; `inventario.json` (productos y
arcos antirrobo) y `ventas.json` tienen sus propios esquemas. La revisión del 09/12/2026 añade, también
opcionales, `analisis_imagen` en las cámaras y `producto`, `venta` y `veredicto` en las alertas de
posible robo.

Para regenerar la documentación del contrato JSON:

```bash
.venv/bin/python scripts/documentar_esquemas.py
```

## Índice de documentación

- [Validación final: los 15 criterios literales, pruebas y guion completo](docs/validacion-final.md).
- [Sprint 4: trazabilidad, tareas, decisiones, auditoría e inventario por fichero](docs/sprint-4.md).
- [Arquitectura MVC, permisos, persistencia y registro](docs/arquitectura.md).
- [Diagramas de clases UML](docs/uml-clases.md).
- [Esquemas JSON de los nueve ficheros](docs/esquemas-json.md).
- [Sprint 1](docs/sprint-1.md), [Sprint 2](docs/sprint-2.md) y [Sprint 3](docs/sprint-3.md), conservados
  (el del Sprint 3, en su versión final, con el análisis de imagen con YOLO).
- [Capturas del Sprint 4](docs/capturas/sprint-4), [del Sprint 3](docs/capturas/sprint-3), [del Sprint 2](docs/capturas/sprint-2) y [del Sprint 1](docs/capturas).

## Identificación y límites de la fase 1

Edición **Lumina Sprint 4**, versión **0.4.0**, identificador **`es.lumina.sprint4`**.
El ejecutable se crea con `scripts/empaquetar.py` desde un entorno con `requirements-dev.txt`.
**`dist/Lumina Sprint 4.app` es la versión final con la revisión del 09/12/2026, regenerada el
10/12/2026** (255 MB) con todo lo anterior: superadministrador, cámaras con vídeo, datos en vivo, YOLO,
caja e inventario, recuento de personas, antirrobo con robo o falsa alarma, alertas al instante,
parking sin YOLO, filtro de ruido e imágenes protegidas. Lleva OpenCV y el modelo ONNX, pero no ultralytics ni PyTorch, que lo harían pesar
cerca de 1 GB. Se comprobó en macOS sin abrir ventana (modo servidor) sobre una copia de la carpeta
de datos que dejó en este equipo el ejecutable del 31/10/2026. La carpeta se completó con lo nuevo sin
perder nada. YOLO (en ONNX) analizó las cinco cámaras, la del almacén abrió su alerta y el recuento dio
7 personas distintas de 9 detecciones. La simulación de cajas registró sus ventas. El 10/12/2026 se
comprobó igual sobre una copia de la carpeta que dejó el ejecutable del 02/12/2026: se actualizó una
sola vez (la cámara del parking deja de analizarse), YOLO analizó las cuatro cámaras de la tienda y no
la del parking, `curl` sin sesión recibió 401 en vídeos e imágenes, y en Chrome sin ventana los cinco
vídeos se reprodujeron, una alerta nueva apareció en 1,2 s y el antirrobo cerró una falsa alarma y un
robo confirmado (con su descuento de stock). Para empezar con
los datos de ejemplo tal cual, basta con borrar la carpeta de datos antes de abrirlo.
Los datos de una instalación empaquetada se separan por entrega:
`~/Library/Application Support/Lumina Sprint 4` (macOS), `%APPDATA%\Lumina Sprint 4`
(Windows) y `~/.local/share/lumina-sprint-4` (Linux).

Leer/cambiar/guardar se hace bajo un cerrojo por ruta dentro del proceso y la escritura
es atómica por fichero. El lanzador impide dos instancias con la misma carpeta. No hay
transacciones entre ficheros ni bloqueo de escritores externos. El log es local: si su
escritura falla, queda el diagnóstico y puede faltar esa entrada. La inspección visual
presencial a 390/1200 px y la demostración se dejan para ejecución manual; las pruebas
automáticas no abren ventanas ni navegadores. Maqueta física y base de datos son de la fase 2.
