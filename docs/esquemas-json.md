# Esquemas de los ficheros JSON

Contrato de datos de Lumina (H1.1). Cada fichero de `data/` tiene un esquema formal en
`schemas/` (JSON Schema 2020-12) que **es la referencia**: este documento se genera a partir de
ellos y los tests (`tests/test_schemas.py`) comprueban que los datos de ejemplo y lo que escribe
la aplicación los cumplen.

- Las claves están en español porque son el contrato compartido con la parte IoT.
- Las fechas van en ISO 8601 y hora local (`2026-10-14T14:30:00`); con zona horaria se convierten.
- Un fichero se escribe siempre completo y de una vez (fichero temporal + renombrado), nunca a medias.
- Los identificadores (`id`) son únicos dentro de cada lista y las zonas se referencian por su `id`
  de `configuracion.json`.

| Fichero | Contenido | Se usa a partir de |
| ------- | --------- | ------------------ |
| `usuarios.json` | Cuentas, perfiles y solicitudes | **Sprint 1** (H1.2–H1.4) |
| `sensores.json` | Última lectura de cada sensor y cámaras | Sprint 2 (H2.1–H2.4) |
| `actuadores.json` | Estado de ventiladores, LED y alarma | Sprint 3 (H3.2, H3.3) |
| `alertas.json` | Alertas e incidencias | Sprint 3 (H3.2, H3.4) |
| `registros.json` | Accesos, cambios y acciones confirmadas | Sprint 4 (H4.2) |
| `historicos.json` | Serie histórica de lecturas | Sprint 4 (H4.1) |
| `configuracion.json` | Aforo, plazas, umbrales y zonas | Sprint 2 (consulta); Sprint 3 (H3.1, edición) |
| `inventario.json` | Productos del supermercado con su stock y arcos antirrobo de la salida (ampliación del 02/12/2026). Las ventas descuentan el stock; las reposiciones lo suman. | Por determinar |
| `ventas.json` | Ventas cobradas en las cajas, por una cuenta con permiso de vender o por el simulador de cajas (ampliación del 02/12/2026). Se conservan las 1000 más recientes. | Por determinar |

## `usuarios.json`

Cuentas de acceso a Lumina (H1.2, H1.3, H1.4). Las contraseñas nunca se guardan en claro.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `usuarios` | lista de *usuario* | ✓ | Todas las cuentas, incluidas las solicitudes pendientes de aprobación. |

**usuario** · Cuenta de un usuario.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único de la cuenta (p. ej. «usr-ana»). |
| `nombre` | texto | ✓ | Nombre visible. (máx. 45 caracteres) |
| `email` | texto | ✓ | Correo de acceso. Único sin distinguir mayúsculas; se guarda en minúsculas. |
| `password_hash` | texto | ✓ | Hash PBKDF2-SHA256: pbkdf2_sha256$iteraciones$sal$hash (hexadecimal). Nunca la contraseña en claro. |
| `rol` | `superadmin` · `admin` · `seguridad` · `gerente` · `cajero` · null |  | Perfil de acceso. null = solicitud de cuenta pendiente de que el administrador le asigne uno. Solo el superadministrador gestiona las cuentas de administración (los administradores no se modifican entre sí); «superadmin» no se asigna desde la aplicación. «cajero» cobra en las cajas y consulta el inventario (ampliación del 02/12/2026). |
| `activo` | booleano |  | false = cuenta desactivada: no puede iniciar sesión. (por defecto `true`) |
| `conectado` | booleano |  | Sesión abierta. Lo actualiza la aplicación al entrar y al salir. (por defecto `false`) |
| `creado_en` | fecha ISO 8601 · null |  | Momento del alta o de la solicitud. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `ultimo_acceso` | fecha ISO 8601 · null |  | Último inicio de sesión. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `intentos_fallidos` | entero |  | Contraseñas incorrectas seguidas desde el último inicio de sesión correcto o el último desbloqueo. Al llegar a 3, la cuenta se bloquea. (por defecto `0`; ≥ 0) |
| `bloqueado` | booleano |  | true = cuenta bloqueada tras 3 contraseñas incorrectas seguidas: no puede iniciar sesión hasta que un administrador la desbloquee (las cuentas de administración, el superadministrador). (por defecto `false`) |

## `sensores.json`

Última lectura de cada sensor y cámaras de vigilancia con su último análisis de imagen (Sprint 2: H2.1, H2.4; YOLO: ampliación del Sprint 3; vista en el plano y recuento sin duplicados: ampliación del 02/12/2026). Los escriben el simulador, la maqueta IoT y el análisis de imagen.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `sensores` | lista de *sensor* | ✓ | Sensores del establecimiento. |
| `camaras` | lista de *camara* |  | Cámaras de vigilancia. |

**sensor** · Sensor y su última lectura.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único del sensor (p. ej. «temp-tienda»). |
| `nombre` | texto | ✓ | Nombre visible. |
| `tipo` | `temperatura` · `humedad` · `movimiento` · `distancia` · `contador_personas` · `contador_vehiculos` | ✓ | Tipo de sensor; la unidad se deduce de él (°C, %, cm, personas, coches). |
| `zona` | texto | ✓ | Identificador de una zona de configuracion.json. |
| `valor` | número · booleano · null |  | Última lectura. En «movimiento», true/1 = detectado. null = sin lectura. |
| `estado` | `activo` · `error` · `desactualizado` |  | Estado del sensor. (por defecto `activo`) |
| `actualizado_en` | fecha ISO 8601 · null |  | Momento de la última lectura. ISO 8601 en hora local (2026-10-14T14:30:00). |

**camara** · Cámara de vigilancia y lo que vio YOLO en el último fotograma analizado.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único de la cámara. |
| `nombre` | texto | ✓ | Nombre visible. |
| `zona` | texto | ✓ | Identificador de una zona de configuracion.json. |
| `url` | texto · null |  | URL de un vídeo (.mp4, .webm, .ogv, .mov…), que se reproduce en bucle y sin sonido como señal en directo, o de una imagen o flujo MJPEG. null = vista simulada. |
| `estado` | `activo` · `error` |  | Estado de la cámara. (por defecto `activo`) |
| `analisis_imagen` | booleano |  | Si YOLO analiza la cámara. false = solo se muestra su vídeo, sin buscar personas (el parking). Sin el campo, se analiza. (por defecto `true`) |
| `personas` | entero · null |  | Personas que vio YOLO en el último fotograma analizado. null = sin analizar o sin imagen. (≥ 0) |
| `analizada_en` | fecha ISO 8601 · null |  | Momento del último análisis de imagen. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `captura` | texto · null |  | Imagen del último análisis con las personas recuadradas, relativa a la carpeta de datos (capturas/….jpg). Solo si vio a alguien. |
| `vista` | objeto |  | Parte del plano de la tienda que cubre la cámara, con coordenadas de 0 a 1. Las vistas de las cámaras de una zona se solapan; con ellas, el recuento de YOLO cuenta una sola vez a la persona que ven dos cámaras a la vez. Sin vista, la cámara no entra en el recuento. |
| `detecciones` | lista de lista de número |  | Recuadro de cada persona que vio YOLO en el último fotograma, relativo a la imagen: [izquierda, arriba, derecha, abajo], de 0 a 1. Lo escribe el análisis de imagen. |

## `actuadores.json`

Estado de los actuadores (Sprint 3: H3.2, H3.3). La maqueta debe leer «encendido» para actuar.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `actuadores` | lista de *actuador* | ✓ | Ventiladores, LED de aviso y alarma digital. |

**actuador** · Actuador y su estado.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único del actuador. |
| `nombre` | texto | ✓ | Nombre visible. |
| `tipo` | `ventilador` · `led` · `alarma` | ✓ | Tipo de actuador. |
| `zona` | texto | ✓ | Identificador de una zona de configuracion.json. |
| `encendido` | booleano |  | Estado binario: true = encendido o activada. (por defecto `false`) |
| `modo` | `automatico` · `manual` |  | Los controles pasan a manual. El ventilador manual se respeta hasta volver a automático; el movimiento restringido reactiva LED y alarma en automático. (por defecto `manual`) |
| `actualizado_en` | fecha ISO 8601 · null |  | Último cambio de estado. ISO 8601 en hora local (2026-10-14T14:30:00). |

## `alertas.json`

Alertas e incidencias (Sprint 3: H3.2, H3.4). Ciclo de vida: pendiente → en revisión → resuelta.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `alertas` | lista de *alerta* | ✓ | Alertas registradas. |

**alerta** · Incidencia detectada.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único de la alerta (p. ej. «alr-0002»). |
| `tipo` | `movimiento_zona_restringida` · `persona_zona_restringida` · `temperatura_critica` · `fallo_sensor` · `posible_robo` | ✓ | Situación que la generó. persona_zona_restringida: YOLO vio a una persona en la imagen de una cámara de una zona restringida. posible_robo: un producto con la etiqueta antirrobo activa (sin cobrar) ha cruzado un arco antirrobo; «sensor» es el arco. |
| `zona` | texto | ✓ | Identificador de una zona de configuracion.json. |
| `fecha_hora` | fecha ISO 8601 | ✓ | Momento en que se detectó. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `estado` | `pendiente` · `en_revision` · `resuelta` |  | Activa (pendiente), En revisión o Resuelta; pendiente y en_revision son abiertas. Solo una abierta por tipo, zona y sensor. (por defecto `pendiente`) |
| `descripcion` | texto · null |  | Texto breve para el personal de seguridad. |
| `sensor` | texto · null |  | Identificador del sensor, la cámara o el arco antirrobo que la detectó. |
| `atendida_por` | texto · null |  | Nombre de quien la revisó o resolvió por última vez. |
| `actualizada_en` | fecha ISO 8601 · null |  | Último cambio de estado. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `captura` | texto · null |  | Imagen en la que YOLO vio a la persona, relativa a la carpeta de datos (capturas/….jpg). |
| `producto` | texto · null |  | Solo en posible_robo: identificador del producto de inventario.json que hizo saltar el arco (revisión del 09/12/2026). |
| `venta` | texto · null |  | Solo en posible_robo: venta de ventas.json en la que se cobró ese producto poco antes. Si existe, el aviso es probablemente una falsa alarma (etiqueta sin desactivar). |
| `veredicto` | `robo_confirmado` · `falsa_alarma` · null |  | Solo en posible_robo resueltas: robo_confirmado (el producto sale del stock al confirmarlo) o falsa_alarma (el stock no cambia). |

## `registros.json`

Registro de accesos, cambios y acciones confirmadas (H4.2).

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `registros` | lista de objeto | ✓ | Las 1000 entradas más recientes como máximo. |

## `historicos.json`

Lecturas históricas para estadísticas (Sprint 4: H4.1).

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `lecturas` | lista de *lectura* | ✓ | Serie de lecturas de las variables consultables. |

**lectura** · Valor de una variable en un instante.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `variable` | `aforo` · `parking` · `temperatura` · `humedad` | ✓ | Variable medida. |
| `fecha_hora` | fecha ISO 8601 | ✓ | Momento de la lectura. ISO 8601 en hora local (2026-10-14T14:30:00). |
| `valor` | número | ✓ | Valor: personas, coches, °C o % según la variable. |
| `estado` | `activo` · `error` · `desactualizado` |  | Estado del sensor al tomar la lectura. (por defecto `activo`) |

## `configuracion.json`

Parámetros del establecimiento, editables por administración en el Sprint 3 (H3.1). Se conservan los valores por defecto cuando falta un campo.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `establecimiento` | texto |  | Nombre del establecimiento. (por defecto `Supermercado Lumina`) |
| `aforo_maximo` | entero |  | Personas que caben en la tienda. (por defecto `150`; ≥ 0) |
| `plazas_parking` | entero |  | Plazas del aparcamiento. (por defecto `50`; ≥ 0) |
| `umbral_temperatura` | número |  | °C que debe superar la temperatura para encender el ventilador automático; se apaga a umbral − 0,5 °C. (por defecto `26.0`) |
| `temperatura_critica` | número |  | °C a partir de los que se genera una alerta (incluye igualdad); debe ser mayor que el umbral del ventilador. (por defecto `30.0`) |
| `antiguedad_maxima_lectura_min` | entero · null |  | Minutos tras los que una lectura se considera desactualizada; null o 0 = no se comprueba. (≥ 0) |
| `zona_principal` | texto |  | Zona cuya temperatura y humedad muestra el dashboard. (por defecto `tienda`) |
| `zonas` | lista de *zona* |  | Zonas supervisadas; sensores, cámaras, actuadores y alertas las referencian por su id. |

**zona** · Zona del establecimiento.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único de la zona (p. ej. «almacen»). |
| `nombre` | texto | ✓ | Nombre visible. |
| `restringida` | booleano |  | true = el movimiento en esta zona genera una alerta. (por defecto `false`) |

## `inventario.json`

Productos del supermercado con su stock y arcos antirrobo de la salida (ampliación del 02/12/2026). Las ventas descuentan el stock; las reposiciones lo suman.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `productos` | lista de *producto* | ✓ | Productos del inventario. |
| `arcos` | lista de *arco* |  | Arcos antirrobo que detectan las etiquetas sin desactivar. |

**producto** · Producto y su stock.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único del producto (p. ej. «prd-leche»). |
| `nombre` | texto | ✓ | Nombre visible. |
| `categoria` | texto | ✓ | Sección del supermercado (Lácteos, Bebidas…). |
| `precio` | número | ✓ | Precio de venta por unidad, en euros. (≥ 0) |
| `stock` | entero | ✓ | Unidades disponibles. 0 = sin stock: no se puede vender y se avisa. (≥ 0) |
| `stock_minimo` | entero |  | Por debajo o en este valor, el producto aparece con «Stock bajo». (por defecto `0`; ≥ 0) |
| `antirrobo` | booleano |  | Lleva etiqueta antirrobo: se desactiva al cobrarlo; sin cobrar, hace saltar el arco de la salida. (por defecto `false`) |
| `actualizado_en` | fecha ISO 8601 · null |  | Último cambio de stock. ISO 8601 en hora local. |

**arco** · Arco antirrobo de una salida.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único del arco; aparece como «sensor» en sus alertas. |
| `nombre` | texto | ✓ | Nombre visible. |
| `zona` | texto | ✓ | Identificador de una zona de configuracion.json. |
| `camara` | texto · null |  | Cámara que enfoca el arco: su última imagen analizada acompaña a la alerta. |
| `alarma` | texto · null |  | Actuador de actuadores.json que suena al detectar una etiqueta activa. |

## `ventas.json`

Ventas cobradas en las cajas, por una cuenta con permiso de vender o por el simulador de cajas (ampliación del 02/12/2026). Se conservan las 1000 más recientes.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `ventas` | lista de *venta* | ✓ | Ventas, de la más antigua a la más reciente. |

**venta** · Ticket cobrado.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `id` | texto | ✓ | Identificador único de la venta (p. ej. «vta-0001»). |
| `fecha_hora` | fecha ISO 8601 | ✓ | Momento del cobro. ISO 8601 en hora local. |
| `caja` | `Caja 1` · `Caja 2` · `Caja 3` | ✓ | Caja en la que se cobró. |
| `cajero` | texto | ✓ | Quien cobró: el nombre de la cuenta o «Simulador de cajas». |
| `lineas` | lista de *linea* | ✓ | Productos del ticket. |
| `total` | número |  | Importe total en euros (suma de cantidad × precio de cada línea). (≥ 0) |
| `pago` | `tarjeta` · `efectivo` | ✓ | Forma de pago. |

**linea** · Línea del ticket.

| Campo | Tipo | Oblig. | Descripción |
| ----- | ---- | :----: | ----------- |
| `producto` | texto | ✓ | Identificador del producto en inventario.json. |
| `nombre` | texto | ✓ | Nombre del producto en el momento de la venta. |
| `cantidad` | entero | ✓ | Unidades vendidas. (≥ 1) |
| `precio` | número | ✓ | Precio por unidad en el momento de la venta, en euros. (≥ 0) |

---

_Generado a partir de `schemas/`. Si cambia un esquema, hay que regenerarlo._
