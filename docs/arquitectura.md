# Arquitectura de Lumina (Sprints 1 a 4)

Lumina sigue el patrón **Modelo–Vista–Controlador** del anteproyecto (apartado 4.1.3): Python
para la lógica, NiceGUI para la interfaz y ficheros JSON como almacenamiento de la fase 1. Se
ejecuta como aplicación de escritorio: un servidor local (solo `127.0.0.1`) y una ventana propia.

## Diagrama de componentes

```mermaid
flowchart LR
    U(["Usuario<br/>cajero · gerente · seguridad · administrador · superadministrador"])
    subgraph V["Vista · lumina/views (NiceGUI)"]
        R["Router<br/>sesión y permiso por ruta"]
        P["Páginas<br/>Login · Registro · Dashboard · Usuarios · Mi perfil · Supervisión · Caja · Inventario · Configuración · Históricos · Registros"]
        K["Componentes<br/>menú con avisos de alertas y de stock, indicadores, cámaras, recuento, arco, tablas, formularios, gráficas y actividad"]
        L["LiveData<br/>revalidación y refresco periódico"]
        LU["LiveUpdates<br/>alertas y equipos al instante"]
        PM["ProtectedMedia<br/>vídeos e imágenes solo con sesión de supervisión"]
    end
    subgraph C["Controlador · lumina/controllers (sin NiceGUI)"]
        A["AuthController<br/>login · bloqueo por intentos · registro · logout"]
        UC["UserController<br/>cuentas · roles · jerarquía · perfil"]
        FC["FacilityController · SupervisionController<br/>establecimiento, alertas y equipos"]
        FA["FacilityAnalyzer<br/>vigencia · contadores · ambiente · movimiento"]
        RF["ReadingFilter<br/>ruido o avería: última lectura válida"]
        CFG["ConfigurationController<br/>validación y guardado"]
        RE["RulesController<br/>alertas y ventilación automática"]
        H["HistoryController · ActivityLog<br/>periodos y registro de actividad"]
        S["PasswordHasher · UserInputValidator"]
        LS["LiveSimulator<br/>lecturas en vivo"]
        VC["VisionController<br/>análisis de imagen: personas por cámara"]
        Y["YoloPersonDetector · OnnxPersonDetector · VideoFrameReader<br/>YOLO (ultralytics o ONNX con OpenCV), cargados al usarse"]
        HF["HeadcountFusion<br/>personas distintas entre cámaras"]
        INV["InventoryController · CheckoutController<br/>stock, ventas y avisos de «Sin stock»"]
        AT["AntiTheftController<br/>arco, etiquetas, robo o falsa alarma"]
        SS["StoreSimulator<br/>clientes, robos y proveedor en vivo"]
    end
    subgraph M["Modelo · lumina/models + lumina/repositories"]
        E["Entidades<br/>User, Sensor, Camera, Actuator, Alert, Reading, SystemConfig, LogEntry, Product, Sale, Gate, Area"]
        I["Interfaces de repositorio"]
        J["Repositorios JSON<br/>validación, caché y escritura atómica"]
        CR["FileCaptureRepository<br/>imágenes marcadas"]
    end
    D[("data/*.json")]
    CP[("capturas/*.jpg")]
    X(["SensorSimulator<br/>scripts/simular_sensores.py"])
    U --> R --> P --> K
    P -- "acciones" --> A
    P -- "acciones" --> UC
    A --> S
    UC --> S
    A --> I
    UC --> I
    P --> L --> FC
    FC --> FA
    FC --> I
    P -- "guardar configuración" --> CFG
    CFG --> I
    CFG -- "tras guardar" --> RE
    RE --> FA
    RE --> I
    P --> H --> I
    A --> H
    UC --> H
    RE --> H
    CFG --> H
    FC --> H
    T["LuminaApp: un temporizador del servidor"] --> RE
    J -. "implementa" .-> I
    J --> E
    J <--> D
    X -- "modify: lectura estricta y escritura atómica" --> J
    LS -- "modify en cada refresco (BackgroundCycle)" --> I
    VC -- "fotograma y personas" --> Y
    VC -- "cameras.modify y captura (BackgroundCycle)" --> I
    CR -. "implementa" .-> I
    CR <--> CP
    FC -- "recuento de la tienda" --> HF
    P -- "cobrar · reponer" --> INV
    P -- "simular robo" --> AT
    INV --> I
    INV --> H
    AT --> INV
    AT --> I
    SS -- "ventas, robos y entregas (BackgroundCycle)" --> INV
    SS --> AT
    AT -- "¿se acaba de cobrar?" --> I
    FC --> RF --> FA
    RE --> RF
    J -- "alerta o equipo guardado" --> LU
    LU -- "recarga al instante" --> P
    U -- "GET /assets/camaras · /capturas" --> PM
    PM --> CP
```

## Capas y reglas

| Capa | Carpeta | Responsabilidad | Regla |
| ---- | ------- | --------------- | ----- |
| Modelo | `lumina/models` | Entidades inmutables, enumerados y variables calculadas (`UserCounts`, `FacilityStatus`, `SupervisionSnapshot`…) | Sin dependencias de E/S |
| Modelo | `lumina/repositories` | Contratos de lectura/escritura (`interfaces.py`) y su implementación JSON | Solo aquí se tocan ficheros |
| Controlador | `lumina/controllers` | Acceso, usuarios, supervisión, configuración, reglas, históricos y actividad | No importa NiceGUI: se prueba sin interfaz |
| Vista | `lumina/views` | Pantallas (una clase por pantalla), componentes y tema visual | No lee ficheros; solo Python (sin JavaScript, CSS ni HTML a mano) |
| Arranque | `main.py`, `lumina/launcher.py`, `lumina/app.py` | Prepara el proceso, une las tres capas, programa la simulación en vivo y el análisis de imagen (`BackgroundCycle`) y abre la ventana | — |

Las reglas se comprueban automáticamente: `mypy --strict` (tipos), `tests/test_project_rules.py`
(nada de JavaScript, Vue ni CSS en la interfaz) y `tests/test_desktop.py` (el lanzador no carga NiceGUI).

## Cómo se comunican la vista, la lógica y el almacenamiento

1. **Rutas.** `Router` registra cada pantalla en NiceGUI. En cada visita comprueba la sesión
   (el `id` del usuario en `app.storage.user`) y el permiso del rol; si no procede, redirige al
   inicio de sesión o al dashboard sin llegar a construir la página. Autorizar exige una lectura
   estricta de la cuenta; si las cuentas están dañadas, el router muestra el acceso con aviso
   y permite reintentar cuando los datos se recuperan.
2. **Acciones.** Un botón llama a un método del controlador a través de `ProtectedPage.act()` o
   `act_async()` (acciones que evalúan reglas, ejecutadas en un hilo). Ambas variantes
   vuelven a leer la sesión y el permiso en ese momento y muestran el resultado (o el error de
   negocio) como notificación. Así, quitar el permiso a alguien surte efecto en las páginas que ya
   tenía abiertas. `act_async()` muestra el aviso y relee los datos (`then=`) en la página y no en
   el botón pulsado, que un refresco ha podido borrar mientras se esperaba al hilo.
3. **Lógica.** El controlador valida los datos, aplica las reglas y usa los repositorios por su
   interfaz (`UserRepository`…), nunca los ficheros.
4. **Datos.** El repositorio JSON traduce entre entidades y JSON (claves en español), valida tipos
   con mensajes que indican fichero, posición y campo, y guarda de forma atómica.
5. **Refresco.** Las pantallas con datos cambiantes usan `LiveData`, que los relee cada
   `LUMINA_REFRESH_SECONDS` y redibuja si cambian los datos o el día actual del reloj.
   Cada consulta revalida la sesión y el permiso; una cuenta desactivada vuelve al login y un
   perfil sin permiso de supervisión vuelve al dashboard, sin consultar de nuevo el lector y
   desactivando su temporizador. También se recalcula la vigencia aunque el fichero no haya
   cambiado. Si falla la primera lectura, `value` es `None`, se avisa y se sigue reintentando;
   los bloques independientes del dashboard siguen visibles. Tras una lectura válida se
   conserva ese valor durante fallos posteriores. Un intervalo de cero desactiva el refresco periódico.
   Desde la revisión del 09/12/2026, las alertas y los equipos no esperan al refresco: al guardarse,
   el repositorio avisa, `LiveUpdates` anota el cambio y cada pantalla abierta lo comprueba cada 0,25 s
   y se recarga con su propia sesión. Las reglas se evalúan cada segundo como mucho.

### Sensores y refresco (H2.1–H2.4)

```mermaid
sequenceDiagram
    participant Sim as LiveSimulator / SensorSimulator
    participant Repo as Repositorios JSON
    participant JSON as sensores.json
    participant Live as LiveData
    participant Page as DashboardPage / SupervisionPage
    participant Ctrl as FacilityController / SupervisionController
    Sim->>Repo: modify(id, generar desde la lectura vigente)
    Repo->>JSON: lectura estricta + temporal + renombrado
    Note over Repo,JSON: Cada sensor tiene su propia transacción.<br/>Se conservan las cámaras y los demás sensores.
    Live->>Page: current_user(): revalidar sesión y permiso
    Live->>Ctrl: status() / snapshot()
    Ctrl->>Repo: cargar configuración, sensores y cámaras
    Repo->>JSON: releer si cambia fecha o tamaño
    Ctrl->>Ctrl: FacilityAnalyzer calcula estado y agregados
    Ctrl-->>Live: dataclasses inmutables comparables
    Live->>Page: refrescar si cambian los datos o el día
```

`FacilityController.status` alimenta aforo, plazas y ambiente de todos los dashboards.
`SupervisionController.snapshot` alimenta cámaras, movimiento por zona, lecturas, alertas y equipos. `FacilityAnalyzer` concentra las reglas puras. `SensorState` distingue el estado
efectivo de presentación del `SensorStatus` persistido: «Sin datos» no añade un valor al esquema.
Los valores NaN y ±infinito son errores de datos del sensor: se clasifican como «Error», se
excluyen de los agregados y detecciones y se presentan como «Lectura inválida» con su unidad.

La zona ambiental se obtiene de `zona_principal`; se muestran medias solo de sus sensores
operativos, con la hora más antigua de los contribuyentes. Los contadores operativos se suman,
se redondean a personas/plazas enteras y se acotan entre cero y capacidad, conservando en la
lista de sensores la lectura original. Sin contadores operativos el agregado es cero y su hora
es desconocida. Las zonas sin sensor de movimiento operativo muestran su indisponibilidad,
nunca una ausencia de movimiento inventada. Las reglas y sus prioridades están en
[sprint-2.md](sprint-2.md#decisiones-de-implementación).

`SensorSimulator` escribe sensores; la aplicación los consulta y genera alertas o modifica
equipos mediante `RulesController`. El simulador conserva el modo aleatorio y añade
escenarios deterministas de calor, crítica, movimiento, normalidad y fallo. No escribe
históricos: con los datos en vivo, la aplicación anota en cada ciclo la muestra horaria del
histórico con `HistoryRecorder` (ver más abajo).

**Datos en vivo.** Mientras no haya maqueta física, la propia aplicación hace de sensores:
`LuminaApp` programa un `BackgroundCycle` que, cada `LUMINA_REFRESH_SECONDS`, ejecuta
`LiveSimulator.step()` en un hilo (sin bloquear la interfaz, sin solaparse y esperando el ciclo
en curso al cerrar). Cada sensor operativo recibe una lectura nueva y verosímil mediante
`modify`: temperatura y humedad oscilan alrededor de su valor habitual con un ciclo diario suave,
aforo y parking siguen la afluencia de cada hora sin salir de [0, capacidad], la distancia del
acceso baja al pasar un coche y el movimiento aparece de forma breve y esporádica. Todas las
lecturas renuevan su hora, así que las pantallas nunca muestran siempre el mismo dato. Las reglas
evalúan esas lecturas igual que las de la maqueta: una detección simulada en una zona restringida
abre una alerta (una sola abierta por sensor) y enciende LED y alarma de su zona. No inventa
lecturas ausentes ni repara sensores en error o desactualizados, y si otra fuente escribe un
sensor (la maqueta, `SensorSimulator` y sus escenarios…) se lo deja durante dos minutos desde
su última escritura, de modo que los escenarios de demostración se comportan como antes.
`LUMINA_SIMULATION=false` la desactiva; los tests la desactivan por defecto.

**Históricos en vivo.** Tras cada ciclo de simulación, `HistoryRecorder.sample()` calcula con
`FacilityAnalyzer` el aforo, las plazas ocupadas, la temperatura y la humedad de la zona principal
a partir de las lecturas operativas y las guarda en `historicos.json` como la muestra de la hora en
curso (`HH:00`, el mismo formato horario que los datos de ejemplo). Mientras la hora no termina,
esa muestra se actualiza con el valor más reciente como mucho una vez por minuto; al cambiar de
hora empieza otra. `ReadingRepository.record` sustituye la lectura de la misma variable e instante
en una sola escritura atómica y conserva como máximo 5000 lecturas, descartando las más antiguas.
Una variable sin lecturas operativas no se anota: nunca se inventa un cero. Así «Hoy» crece en
directo en Históricos, que ya se refrescaba con `LiveData`.

**Cámaras.** `CameraTile` reproduce en bucle, sin sonido ni controles, el vídeo de la URL de la
cámara (`.mp4`, `.webm`…), con el rótulo «EN DIRECTO», la hora sobreimpresa que avanza cada
segundo y un aviso «Sin señal de vídeo» si el navegador no puede reproducirlo. Los datos de
ejemplo apuntan a grabaciones reales de videovigilancia de una tienda y de un aparcamiento
(dominio público, Wikimedia Commons), guardadas en `assets/camaras/` y servidas por la propia
aplicación desde el 18/11/2026. Una URL de imagen o MJPEG se muestra como imagen y, sin
URL, se mantiene la vista simulada o «Cámara sin conexión», con la detección de la zona aparte.
`SupervisionPage` construye las cámaras una sola vez y en cada refresco solo cambia sus rótulos,
de modo que el vídeo no se reinicia. No se añade captura de vídeo físico ni almacenamiento.

### Configuración, reglas y seguimiento (H3.1–H3.4)

```mermaid
sequenceDiagram
    participant Admin as ConfigurationPage
    participant Config as ConfigurationController
    participant App as LuminaApp (servidor)
    participant Rules as RulesController
    participant Repo as Repositories JSON
    participant View as LiveData / AlertWatcher
    Admin->>Config: act_async(): update(cambios, actor) en un hilo
    Config->>Repo: config.modify(validar y reautorizar)
    Repo-->>Config: configuración guardada atómicamente
    Config->>Rules: evaluate()
    loop Cada refresh_seconds (si es mayor que 0)
        App->>Rules: evaluate() en un hilo
        Rules->>Repo: configuración vigente estricta y sensores
        Rules->>Rules: calcular salud, temperatura por zona y condiciones
        Rules->>Repo: alerts.add(check=sin abierta del mismo tipo/zona/sensor)
        Rules->>Repo: actuators.modify(respetar manual, aplicar histéresis)
        Rules-->>App: RulesResult(alertas creadas, equipos cambiados)
    end
    View->>View: revalidar sesión y permiso
    View->>Repo: consultas mediante SupervisionController
    View->>View: refrescar estados, contador y aviso de alerta nueva
```

`LuminaApp.setup` crea un solo `app.timer` del servidor: abrir más páginas no crea más
motores. `refresh_seconds = 0` desactiva ese temporizador y los refrescos periódicos.
Guardar configuración o devolver un ventilador a automático evalúa las reglas también
con intervalo 0. Tanto el ciclo como esas acciones ejecutan el controlador en un hilo,
sin bloquear el bucle de eventos. Cualquier excepción del ciclo se anota en el diagnóstico
y permite el siguiente intento. Al cerrar se cancela el temporizador y se espera la
evaluación en curso antes de terminar. Las acciones confirmadas se anotan en el registro de actividad.

El motor no importa NiceGUI y recibe `Clock`; las pruebas lo llaman directamente con
`FixedClock`. Temperatura ≥ crítica, movimiento operativo en zona restringida y sensor
en error (explícito o por lectura no finita) generan sus respectivos tipos de alerta. La deduplicación está dentro de
`add(check=...)`, bajo el cerrojo del fichero. Una alerta resuelta se conserva y permite
una nueva incidencia si sigue presente la condición.

La ventilación usa la máxima temperatura operativa de la zona. Se enciende por encima
del umbral y se apaga a umbral − 0,5 °C o menos. En la banda o sin lectura válida conserva
el estado. La acción manual fija `modo=manual`, aunque no cambie el encendido; las reglas
lo respetan. «Volver a automático» reactiva su evaluación inmediata. El movimiento
restringido enciende LED y alarma de esa zona en automático; no los apaga al desaparecer.

`SupervisionPage` contiene el listado completo de alertas con su detalle; no se añade
`/alertas`. Activa se persiste como `pendiente`, junto con `en_revision` y `resuelta`.
`update_alert` conserva los datos originales y guarda el nombre vigente del responsable
en `atendida_por` y el momento en `actualizada_en`. Repetir el mismo estado conserva
ambos; una resuelta no se reabre. Cada control revalida al actor dentro de `modify`
mediante una lectura estricta de la cuenta, sin escribirla.

`ConfigurationPage` solo admite administración (`CONFIGURE_SYSTEM`). Alertas y controles
exigen `MANAGE_ALERTS` / `CONTROL_ACTUATORS`. Gerencia consulta estados de equipos en el
dashboard, sin controles ni avisos. `AlertWatcher` revalida el permiso antes de consultar.
La configuración se confirma antes de evaluar reglas: son transacciones independientes;
si falla la evaluación posterior, se mantiene la configuración y el siguiente ciclo reintenta.
También se validan los umbrales al leer el JSON: finitos, entre −10 y 60 °C y crítica mayor
que umbral; un documento inválido impide evaluar reglas con esos valores. El formulario
solo se reconstruye automáticamente si no tiene ediciones pendientes, conservando también
lo escrito mientras termina un guardado. El contador de alertas admite un fallo inicial:
reintenta y establece su referencia en la primera lectura válida, sin anunciar las alertas
anteriores como nuevas ni impedir construir el resto de la página.

### Análisis de imagen con YOLO (ampliación del 18/11/2026)

```mermaid
sequenceDiagram
    participant App as LuminaApp (BackgroundCycle)
    participant Vision as VisionController
    participant Frames as VideoFrameReader (OpenCV)
    participant Yolo as YoloPersonDetector (ultralytics)
    participant Repo as Repositorios (sensores.json, capturas/)
    participant Rules as RulesController
    loop Cada refresh_seconds, en un hilo
        App->>Vision: step()
        Vision->>Yolo: prepare() (descarga yolo26n.pt la primera vez)
        loop Cada cámara activa con URL
            Vision->>Frames: read(cámara, ahora)
            Frames-->>Vision: fotograma (o None sin señal)
            Vision->>Yolo: detect(fotograma)
            Yolo-->>Vision: recuadros de personas
            Vision->>Repo: captures.save(imagen marcada) si hay personas
            Vision->>Repo: cameras.modify(personas, analizada_en, captura)
        end
        Vision->>Repo: borrar capturas antiguas que nadie usa
    end
    App->>Rules: evaluate() (su propio temporizador)
    Rules->>Repo: cámaras con personas en zonas restringidas
    Rules->>Repo: alerts.add(persona_zona_restringida, captura) y actuators.modify(LED y alarma)
    Rules->>Repo: logs.append(«Sistema»: alerta y equipos) · registro del Sprint 4
```

El análisis de una cámara es una lectura más, guardada en la propia cámara: la regla lo trata como
el movimiento de su zona. `VisionController` no importa NiceGUI, YOLO ni OpenCV; recibe un
`PersonDetector` y un `FrameReader`, así que los tests usan otros de prueba y el detector se puede
sustituir (otro modelo, otra biblioteca o una cámara que ya detecte personas). `controllers/yolo.py`
es el único módulo que importa ultralytics y OpenCV, y lo hace la primera vez que se usan: sin ellos
el estado del análisis es «No disponible» y el resto de la aplicación funciona igual. Desde la
versión final, `person_detector` elige `YoloPersonDetector` si está ultralytics y, si no, el mismo
modelo exportado a ONNX con `OnnxPersonDetector` (módulo DNN de OpenCV), que es el del ejecutable. Si otro programa escribe el análisis de una cámara, el ciclo se lo deja
dos minutos. Las imágenes se guardan con nombres únicos en `capturas/` (carpeta de datos), se
referencian desde los JSON con rutas relativas y se sirven en `/capturas`.
Integrado en el Sprint 4 el 02/12/2026, el alta de la alerta de una cámara pasa por el mismo
`RulesController._create_alert` que la de un sensor, así que queda anotada en `registros.json`
como «Sistema» (categoría Alerta), igual que el encendido automático del LED y la alarma.

### Inicio de sesión (H1.2)

```mermaid
sequenceDiagram
    actor Usuario
    participant Login as LoginPage
    participant Auth as AuthController
    participant Repo as UserRepository (JSON)
    participant F as usuarios.json
    Usuario->>Login: correo y contraseña
    Login->>Auth: login(email, password)
    Auth->>Repo: find_by_email(email)
    Repo->>F: lectura (con caché por fecha de modificación)
    break cuenta bloqueada
        Auth-->>Login: AuthenticationError («pide al administrador que la desbloquee»)
    end
    Auth->>Auth: verificar hash PBKDF2
    break contraseña incorrecta
        Auth->>Repo: modify(id, sumar intento fallido)
        Note over Repo,F: al tercero seguido, bloqueado = true
        Repo->>F: escritura atómica
        Auth-->>Login: AuthenticationError (intentos restantes o bloqueo)
    end
    Auth->>Repo: modify(id, marcar conectado y poner el contador a cero)
    Note over Repo,F: bajo cerrojo: se comprueba que la cuenta sigue activa,<br/>con perfil y sin bloquear antes de guardar
    Repo->>F: escritura atómica (temporal + renombrado)
    Auth-->>Login: User con su rol
    Login->>Login: guarda la sesión (app.storage.user)
    Login-->>Usuario: dashboard de su perfil
```

Tras `MAX_FAILED_ATTEMPTS` (3) contraseñas incorrectas seguidas la cuenta queda bloqueada en
`usuarios.json`; la desbloquea desde «Usuarios» (`UserController.unlock`) un administrador o, si
es una cuenta de administración, el superadministrador.

### Edición de una cuenta por el administrador (H1.3)

```mermaid
sequenceDiagram
    actor Admin as Administrador
    participant Page as UsersPage
    participant UC as UserController
    participant Repo as UserRepository (JSON)
    Admin->>Page: Editar · Guardar cambios
    Page->>Page: act(): relee sesión y permiso
    Page->>UC: update_account(id, nombre, correo, actor)
    UC->>UC: normaliza y valida nombre y correo
    UC->>Repo: modify(id, cambio)
    Note over UC,Repo: en la misma transacción: el actor sigue teniendo el permiso,<br/>puede gestionar la cuenta vigente (jerarquía) y el correo no está ocupado
    Repo-->>UC: cuenta actualizada
    UC-->>Page: User
    Page-->>Admin: «Datos del usuario actualizados.»
```

## Control de acceso por roles

Los permisos salen de los casos de uso del anteproyecto (`lumina/models/enums.py`):

| Permiso | Gerente | Seguridad | Administrador | Superadministrador | Sprint |
| ------- | :-----: | :-------: | :-----------: | :----------------: | :----: |
| `gestionar_usuarios` (cuentas, roles, solicitudes, desbloqueos) | | | ✓ | ✓ | 1 |
| `gestionar_administradores` (perfil, datos, activación y desbloqueo de administradores) | | | | ✓ | 2 |
| `ver_establecimiento` (aforo, parking, clima) | ✓ | ✓ | ✓ | ✓ | 2 |
| `supervisar` (sensores y cámaras) | | ✓ | ✓ | ✓ | 2 |
| `gestionar_alertas` | | ✓ | ✓ | ✓ | 3 |
| `controlar_actuadores` | | ✓ | ✓ | ✓ | 3 |
| `configurar_sistema` (umbrales y zonas) | | | ✓ | ✓ | 3 |
| `ver_historicos` (históricos y estadísticas) | ✓ | ✓ | ✓ | ✓ | 4 |
| `ver_registros` (conectados y actividad) | | | ✓ | ✓ | 4 |

Versión final (02/12/2026): perfil **Cajero** y tres permisos nuevos.

| Permiso | Cajero | Gerente | Seguridad | Administrador | Superadministrador |
| ------- | :----: | :-----: | :-------: | :-----------: | :----------------: |
| `ver_establecimiento`, `ver_historicos` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `vender` (Caja) | ✓ | | | ✓ | ✓ |
| `ver_inventario` (stock, ventas y avisos de stock) | ✓ | ✓ | | ✓ | ✓ |
| `gestionar_inventario` (reponer) | | | | ✓ | ✓ |
| `gestionar_alertas` (también «Simular robo») | | | ✓ | ✓ | ✓ |

**Jerarquía de cuentas.** Superadministrador > administrador > seguridad, gerencia y caja. Una cuenta
con `gestionar_usuarios` solo modifica cuentas de rango inferior al suyo y solo asigna perfiles
inferiores (`Role.can_manage`, `User.can_manage`). Por eso **los administradores no se pueden
modificar entre sí** ni dar de alta o ascender administradores: el superadministrador es quien
gestiona sus perfiles y permisos, sus datos, su activación («cerrar la cuenta») y su desbloqueo.
El perfil `superadmin` no lo asigna ni lo modifica nadie desde la aplicación. `UserController`
lo comprueba con las versiones vigentes de las dos cuentas dentro de la transacción que guarda
el cambio, y «Usuarios» solo ofrece controles en las filas que quien mira puede gestionar.

«Mi perfil» está disponible para todos. El acceso se comprueba en tres sitios: el **menú** solo
muestra lo permitido, el **router** rechaza la ruta y el **controlador** vuelve a comprobar el
permiso del actor en las acciones de escritura (en la misma transacción que guarda el cambio).
Las consultas de supervisión se protegen mediante
`SupervisionPage.permission = Permission.SUPERVISE`, tanto al entrar como en cada `LiveData`.

Otras medidas: contraseñas con PBKDF2-SHA256 y sal aleatoria (nunca en claro); una solicitud sin
perfil y una cuenta desactivada no pueden entrar; tres contraseñas incorrectas seguidas bloquean la
cuenta hasta que la desbloquea quien puede gestionarla; la sesión dura lo que la ventana (clave
aleatoria por ejecución) y al cerrarla la cuenta queda desconectada.

## Persistencia en JSON

- **Lectura con caché**: un fichero solo se vuelve a leer si cambia su fecha o su tamaño.
- **Tolerancia**: si otro proceso deja un JSON a medias, la interfaz sigue mostrando la última
  versión válida durante unos segundos; las **escrituras**, en cambio, exigen la versión actual.
- **Escritura atómica**: fichero temporal en la misma carpeta y renombrado.
- **Transacciones**: `Repository.modify()` lee, cambia y guarda bajo un mismo cerrojo; `add()`
  admite una comprobación (`check`) dentro de esa transacción. `ConfigRepository.modify()`
  agrupa el cambio del documento de configuración. Los JSON con la misma ruta comparten
  cerrojo dentro del proceso, aunque se creen repositorios distintos. No hay bloqueo entre
  procesos externos ni una transacción conjunta de varios ficheros.
- **Imágenes**: las del análisis de imagen se guardan aparte, en `capturas/` (`CaptureRepository`),
  con escritura atómica; los JSON solo guardan su referencia.
- **Contrato**: `schemas/*.schema.json` describe cada fichero (ver [esquemas-json.md](esquemas-json.md)).
  `scripts/documentar_esquemas.py` regenera sus tablas con la biblioteca estándar y
  `tests/test_schema_documentation.py` comprueba que el documento esté al día.
- **Una sola instancia** por carpeta de datos (bloqueo del sistema sobre `data/.lumina.lock`).

## Aplicación de escritorio

`main.py` → `Launcher` (registro de diagnóstico en el ejecutable, bloqueo de instancia, sesiones de
la ventana, datos iniciales) → `LuminaApp` (une Modelo, Controlador y Vista) → NiceGUI en modo
nativo: servidor en `127.0.0.1` y ventana con pywebview. `scripts/empaquetar.py` lo convierte en
ejecutable con PyInstaller. Desde la versión final lleva OpenCV, NumPy, Pillow y el modelo ONNX
(análisis de imagen y recuento), pero no ultralytics ni PyTorch, que lo harían pesar cerca de 1 GB.
Si la carpeta de datos del usuario es de una versión anterior, `DataFolder.upgrade_from` le añade
una sola vez los ficheros y elementos de ejemplo que le faltan y el vídeo de las cámaras de ejemplo
que no lo tenían, sin cambiar ningún valor que ya tuviera.

## Evolución tras la entrega final

La fase 1 queda entregada con H1.1–H4.3. La validación está en [validacion-final.md](validacion-final.md).
- **Fase 2 (base de datos)**: basta con implementar las interfaces de `repositories/interfaces.py`
  (p. ej. `SqlUserRepository`) y pasar otro `Repositories` a `Services.create()`; controladores y
  vistas no cambian.


## Históricos, auditoría y adaptación (H4.1–H4.3)

`HistoryController.snapshot(metric, day, actor)` revalida el permiso contra la cuenta vigente
y lee una vez el histórico. `HistorySnapshot` contiene días, serie seleccionada y series de
aforo/parking del mismo periodo. `HistorySeries` ordena por hora, calcula máximo y empates,
últimas lecturas y escala; los valores no finitos se omiten con aviso. Los días siempre
incluyen Hoy y Ayer y todas las fechas disponibles, aunque falte una variable en alguno.
`HistoryPage` conserva sus selectores fuera del bloque refrescable. `BarChart` es un
componente Python con barras, origen para valores negativos y descripción accesible.

`ActivityLog` se inyecta una vez en autenticación, usuarios, configuración, supervisión y
reglas. Cada operación confirma su escritura atómica y después llama a `record`.
Las excepciones ordinarias de escritura del registro se anotan en el diagnóstico, sin
invalidar la acción principal. Las reglas registran cada cambio confirmado con actor
Sistema; un fallo posterior no impide haber anotado los cambios anteriores. Los nombres
humanos se obtienen de la cuenta vigente dentro de la transacción. No se anotan secretos.
Cada contraseña incorrecta contada se anota como «Contraseña incorrecta (n de 3)» y la tercera
como «Cuenta bloqueada tras 3 contraseñas incorrectas seguidas», en la categoría Sesión y a
nombre de la cuenta; el desbloqueo, como «Desbloqueo de cuenta» del administrador. Los intentos
sobre cuentas bloqueadas o correos inexistentes no se anotan, para que nadie pueda desplazar
las entradas antiguas del límite de 1000 repitiendo intentos.

`JsonLogRepository.append` mantiene leer-añadir-recortar-guardar bajo el cerrojo compartido
por ruta. Exige la versión estricta, conserva como máximo 1000 entradas por fecha y usa
el orden de inserción para los empates. `recent` devuelve primero la más reciente.
No hay transacción conjunta entre el dato principal y el registro: es posible confirmar
una acción y fallar su anotación. No se promete atomicidad entre ficheros ni entre procesos.

`ActivityLog.recent(actor, limit)` exige `VIEW_ACTIVITY` de la cuenta vigente. Su tabla,
filtro de categoría, contador de conectados y cinco entradas recientes del dashboard solo
se construyen para Administración. Las consultas de históricos exigen `VIEW_HISTORY`,
conservado en los tres roles por el caso de uso de Seguridad. Véase [sprint-4.md](sprint-4.md).
El contador usa el indicador persistido de cada cuenta; el cierre de sesión y de ventana
lo actualiza y añade su evento al registro.

Los estilos compartidos de `Theme` apilan la estructura en móvil, envuelven menús/botones
y limitan el desplazamiento horizontal a cada tabla. El contenido y los paneles usan
`min-w-0`; los formularios y controles se ajustan a su contenedor. La ventana admite
390 px de anchura mínima. La simulación comprueba el árbol de componentes y los permisos;
la revisión visual sin navegador queda descrita con sus límites en la validación final.

## Caja, inventario, recuento y antirrobo (versión final del 02/12/2026)

```mermaid
sequenceDiagram
    participant Caja as CheckoutPage
    participant Checkout as CheckoutController
    participant Inv as InventoryController
    participant Arco as AntiTheftController
    participant Repo as Repositorios (inventario.json, ventas.json, alertas.json, actuadores.json)
    participant Log as ActivityLog
    participant Shell as AppShell (StockWatcher)
    Caja->>Checkout: sell(actor, caja, productos, forma de pago)
    Checkout->>Repo: products.modify_all: comprueba y descuenta el stock (una transacción)
    Checkout->>Repo: sales.append(venta) · si falla, devuelve el stock
    Checkout->>Log: «Venta … en Caja 1: N artículos, X €» (Ventas)
    Checkout->>Inv: announce_sold_out(productos a cero)
    Inv->>Log: «Sin stock: …» como Sistema (Inventario)
    Shell-->>Caja: ui.notify «Sin stock: …» y contador del menú
    Note over Arco: una etiqueta activa cruza el arco (simulada)
    Arco->>Repo: alerts.add(posible_robo, producto, imagen de la entrada)
    Arco->>Repo: actuators.modify(alarma del arco: encendida, automático)
    Arco->>Inv: take(producto) · puede avisar «Sin stock»
```

`CheckoutController` valida caja, unidades (1–99) y productos y, dentro de la transacción de
`ProductRepository.modify_all`, comprueba el permiso `vender` de la cuenta vigente y el stock de
todo el ticket: o se vende entero o no cambia nada. Las etiquetas antirrobo se desactivan al cobrar,
así que el arco solo reacciona a productos que no han pasado por caja. `AntiTheftController.detect`
ignora los productos sin etiqueta, abre la alerta en la zona del arco con la imagen de su cámara si
tiene menos de un minuto, enciende la alarma en automático y registra todo como «Sistema».
`StoreSimulator.step(segundos)` genera ventas, robos y entregas con los mismos controladores, así
que la simulación pasa por las mismas validaciones, permisos de sistema y registros que una caja real.

`HeadcountFusion.count(zona, cámaras, ahora)` no lee ficheros: recibe las cámaras con su `vista` y sus
`detecciones` y devuelve un `Headcount`. `FacilityController` y `SupervisionController` lo calculan para
la zona principal al construir el estado, y `HeadcountPanel` lo muestra. El algoritmo está en
[sprint-4.md](sprint-4.md#recuento-sin-contar-dos-veces-a-nadie).
