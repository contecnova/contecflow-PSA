# BPM — Procesos de negocio (`/bpm`)

Guía para quien usa los procesos (diseña, inicia, completa tareas) y para quien
los administra (permisos, ajustes, auditoría, RGPD). Estado a 23-11-2026
(migración `204_bpm`). Sustituye a la sección «Revisión BPM (16-11-2026)» de
`DOCS.md` como referencia; aquella queda como historia.

## 1. Qué es

Un proceso es un diagrama **BPMN 2.0** (el estándar de Camunda, Bizagi o
Signavio) que la aplicación **ejecuta**: cada vez que se inicia nace una
*instancia*, una ficha que recorre el diagrama. Donde hace falta una persona
(una tarea, una decisión, una aprobación) la instancia espera en la **bandeja**
de quien le toca; lo automático (crear un ticket, pedir una aprobación, evaluar
políticas, avisar) lo hace el motor solo; los temporizadores los despierta el
worker cada minuto.

Piezas:

| Pieza | Dónde |
|---|---|
| Catálogo, editor, versiones, variables, prueba | `/bpm` → pestaña «Catálogo» (`pages/BPMPage.tsx`, `pages/bpm/*`) |
| Bandeja, instancias, métricas | `/bpm` → pestaña «Ejecución» (`pages/bpm/BpmRunPanel.tsx`); la bandeja también en `/inbox` → «Procesos» |
| Motor | `app/services/bpmn_engine.py` |
| Acciones automáticas | `app/services/bpmn_acciones.py` |
| Métricas y RGPD | `app/services/bpmn_gobierno.py` |
| Registro de procesos y versiones | `app/services/bpmn_process_service.py` |
| API | `/api/v1/bpmn-processes`, `/api/v1/bpmn-instances` |
| Worker | `app.worker.bpmn_vencer_temporizadores` (cada minuto); `app.worker.bpm_flujos_reconciliar` (diario, §12) |
| Modelos | `app/models/bpmn_process.py` (5 tablas; `bpm_flujos_origen` desde la migración 227) |
| Flujos de otros editores como procesos (§12) | `app/services/bpm/flujos/`, enganche `app/db/flujos_en_bpm.py`, pantalla `pages/bpm/BpmOrigenFlujo.tsx` y `pages/bpm/flujos.ts` |

## 2. Modelar

Se modela en el editor gráfico (bpmn-js) o se **importa** un `.bpmn` de otra
herramienta («Importar BPMN»). En edición, el **panel de propiedades** (debajo
del lienzo) muestra lo que el motor ejecuta del elemento seleccionado.

### Elementos que se ejecutan

| Elemento | Qué hace |
|---|---|
| Inicio simple | Arranca la instancia. Un inicio de mensaje o temporizador se acepta, con aviso, como inicio manual o por API. |
| Tarea de usuario / tarea / tarea manual | Espera en la bandeja de quien le toca (ver *Asignación*). |
| Tarea de servicio, de envío, de regla de negocio, de script | Con **acción** se ejecuta sola (sección 5). Sin acción, la confirma una persona en la bandeja. **Nunca se ejecuta código** escrito en el diagrama. |
| Tarea de recepción, evento intermedio de mensaje | Espera un mensaje con su nombre. |
| Evento intermedio de temporizador | Espera una duración (`PT2H`, `P1D`) o hasta una fecha ISO. |
| Compuerta exclusiva | La primera salida cuya condición se cumple; si no, la de por defecto. **Sin ninguna condición** es una decisión manual: alguien elige la salida en la bandeja. |
| Compuerta inclusiva | Reparte por **todas** las salidas cuya condición se cumple (o la de por defecto). Sin condiciones, decisión manual de una o varias salidas. Como unión, espera mientras quede alguna ficha que aún pueda llegar. |
| Compuerta paralela | Reparte por todas; como unión espera una ficha **por cada flujo de entrada**. |
| Subproceso | Ejecuta su interior (un único inicio simple) y sigue cuando no le queda nada pendiente dentro. |
| Llamada a proceso (`callActivity`) | Arranca la versión publicada de otro proceso de la empresa (por su clave) y sigue cuando termina, con sus variables. |
| Evento de borde | Temporizador (interrumpe o no: escalados), mensaje y error, sobre tareas, subprocesos y llamadas. |
| Fin | Normal; de **terminación** (corta su ámbito: el subproceso o la instancia); de **error** (lo captura el borde de error más cercano; si nadie, la instancia falla con el código). |
| Evento intermedio de lanzamiento sin definición | Pasa (hito). |

### Lo que no se ejecuta (y por eso no se publica)

Compensación, señales, escalados BPMN, eventos condicionales y de enlace,
compuertas complejas y por eventos, subprocesos de evento, transacciones,
actividades múltiples o en bucle, temporizadores cíclicos y varias piscinas con
inicio. Un diagrama que los usa se puede **guardar** (como documentación), pero
no **publicar** ni iniciar: la validación los lista con su motivo.

### Condiciones

`variable operador valor`, con `==`, `!=`, `>`, `<`, `>=`, `<=`, unidas por
`and`/`or` (o `&&`/`||`), `${…}` opcional. Ejemplos: `importe > 1000`,
`aprobado == true and pais == 'ES'`. Es una comparación, no código: lo que no
se puede leer se rechaza al validar.

### Asignación de tareas

En el panel de propiedades de una tarea (atributos `contecflow:*`; al importar
se aceptan también los de Camunda, `camunda:assignee`…):

- **Asignar a**: correo o id de una persona, `${initiator}` (quien inició) o
  `${variable}` (una variable con la persona). Solo esa persona (o un admin) la
  completa.
- **Grupos candidatos**: separados por comas; cada uno es un rol (`pm`, `hr`,
  `team_lead`, `employee`, `admin` o su nombre en pantalla), un **grupo de
  aprobación** o una **cola de agentes** del service desk, por su nombre (o
  `approval:<id>`, `team:<id>`).
- **Personas candidatas**: correos o ids.
- **Calle (lane)**: si su nombre es un rol o un grupo, también restringe.
- Sin nada de lo anterior, cualquiera de la empresa con acceso a BPM.

Quien gestiona (`bpm.gestionar`) puede **reasignar** o liberar una tarea desde
el detalle de la instancia. Al asignar una tarea a una persona se le avisa en
la campana.

### Plazo (SLA) de tareas

**Plazo** (`dueIn`, duración ISO: `PT4H`, `P2D`) o `dueDate` (fecha o
`${variable}`). Vencido, la tarea se marca «fuera de plazo» en la bandeja, se
avisa a la persona asignada y a quien inició, y queda en la auditoría
(`ESCALATE`), una vez. Para **cambiar el camino** al vencer, un borde de
temporizador (interrumpe: la tarea se cancela y sigue por el borde; no
interrumpe: abre un camino paralelo).

### Formularios

**Formulario** de una tarea: lista JSON de campos `name`, `label`, `type`
(`string`, `text`, `number`, `integer`, `boolean`, `date`, `enum` con
`options`, `user`), `required`, `personal`. La bandeja pinta el control de
cada tipo; el motor valida tipos y obligatorios y **no acepta datos que no son
del formulario**. Sin formulario, la bandeja ofrece variables libres
(`nombre=valor` por línea).

> La aplicación no tiene un catálogo reutilizable de formularios dinámicos (los
> «formularios dinámicos» del service desk son reglas de campos de tickets): por
> eso el formulario vive en la tarea.

### Aprobaciones

Una tarea con **«Es una aprobación»** se completa con *Aprobar* / *Rechazar*
(deja `aprobado = true/false`) y está sujeta a la segregación de funciones. Para
usar el **motor de aprobaciones** (grupos, quórum, niveles, escalados, correo),
una tarea de servicio con la acción `approval` (sección 5).

Un flujo del motor puede **encadenar** otro al aprobarse («Encadenar con flujo al aprobar»). Vacío = sin encadenar;
solo se puede encadenar con un flujo de la misma empresa y nunca consigo mismo (si no, 404 `no_encontrado`). Hasta el
09-12-2026 crear un flujo sin encadenar desde Configuración daba 500 (PENDIENTE 48).

### Variables

«Variables» en el detalle del proceso declara las variables con su **tipo**,
si son **obligatorias** y si son **dato personal**. El motor convierte y valida
el tipo al iniciar, al completar y al recibir mensajes (`"3"` → `3` en un
entero; `"tres"` es un 422). Las no declaradas se aceptan tal cual. Las marcadas
como dato personal entran en la copia y la supresión RGPD.

## 3. Validar, probar y publicar

- **Guardar** crea una versión nueva (borrador) y dice si se puede ejecutar.
  El XML se parsea sin DTD, sin entidades y sin referencias externas
  (`defusedxml`, `forbid_dtd=True`): no hay XXE ni bombas de expansión; un XML
  roto o que no es BPMN 2.0 no se guarda (422). Tamaño máximo
  `BPMN_MAX_XML_BYTES`.
- **Validación**: *problemas* (impiden publicar) y *avisos* (no impiden:
  elementos inalcanzables, salidas sin condición que nunca se toman, inicio con
  definición).
- **Probar**: recorre la última versión en memoria, **sin escribir nada**, con
  las variables que se le den: las tareas se dan por hechas, temporizadores y
  mensajes llegan al momento, las acciones no se ejecutan (se listan). Dice por
  dónde pasa, si llega al final y **dónde se queda colgado** (por ejemplo, una
  unión paralela tras una compuerta exclusiva). Lo marca sobre el diagrama.
- **Versiones**: ciclo **borrador → publicada → retirada**.
  - Publicar exige un diagrama ejecutable; queda una sola publicada.
  - Las instancias nuevas usan la publicada. Mientras un proceso no ha
    publicado ni retirado nada, se inicia con la última guardada (modo
    borrador, para probar).
  - **Retirar** (con confirmación) impide instancias nuevas de esa versión; si
    se retiran todas, el proceso no arranca hasta publicar otra (409).
  - **Las instancias en curso siguen siempre en su versión.**
- **Archivar** el proceso impide instancias nuevas; **eliminar** (solo los
  propios, con confirmación) lo desactiva y cancela sus instancias.

## 4. Ejecutar y seguir

- **Iniciar** (`bpm.gestionar`): desde el detalle del proceso o por API
  (`POST /bpmn-processes/{id}/instances` con `variables` y `business_key`).
  La **clave de negocio** (p. ej. el número de pedido) sirve para buscar la
  instancia y para entregarle mensajes.
- **Bandeja** (pestaña «Ejecución» y `/inbox` → «Procesos»): las tareas y
  decisiones que el usuario puede completar, con proceso, clave de negocio, a
  quién están asignadas y su plazo; buscador.
- **Ficha desde la bandeja** (15-12-2026): pulsar la fila (o Intro sobre ella)
  abre un panel lateral (`FichaDeInstancia.tsx`) con qué es la instancia
  (proceso, código = clave de negocio, estado, quién la inició y cuándo), sus
  datos legibles, la línea de tiempo (`LineaDeTiempo` del kit, la misma que la
  ficha de Aprobaciones) y el botón para completar el paso. Una sola petición:
  `GET /bpmn-instances/{id}` (`bpmn_engine.detalle`), que añade:
  - `data`: variables legibles (`datos_legibles`): primero las declaradas con su
    etiqueta, luego el resto; personas por su nombre; fuera ids sin persona,
    claves `*_id`, estructuras anidadas y las anotaciones internas del motor.
  - `steps[].activity` (la línea no pinta compuertas ni eventos) y, en los
    hechos, `steps[].outcome`: aprobado o no, salidas elegidas (por su nombre),
    error de negocio, mensaje, si fue automático y los datos que aportó.
  - `upcoming`: actividades que quedan desde los pasos activos (recorrido en
    anchura del diagrama, sin bordes de error ni temporizador), con su rol o
    calle y `conditional` si dependen de una compuerta con varias salidas.
  Las consultas son fijas (no dependen del número de pasos; lo mide
  `test_la_ficha_da_datos_legibles_historial_y_lo_que_queda_sin_n_mas_1`).
- **Instancias**: lista con buscador (proceso, clave, id) y filtro por estado
  (`running`, `suspended`, `completed`, `cancelled`, `failed`). El detalle
  muestra el **diagrama de su versión** con lo hecho, lo pendiente y los
  incidentes, el historial (cada paso, quién lo hizo y cuándo) y las
  instancias llamadas. Acciones (con `bpm.gestionar`, las destructivas con
  confirmación):
  - **Suspender / reanudar**: suspendida, nadie completa sus pasos y sus
    temporizadores esperan; al reanudar, lo vencido salta en la siguiente
    pasada.
  - **Migrar** a otra versión: solo si cada paso pendiente existe igual
    (mismo id, tipo y ámbito) en la versión destino; si no, 409 con los pasos.
  - **Cancelar**: cancela sus pasos, cierra sus aprobaciones abiertas y
    cancela sus instancias llamadas.
  - **Reasignar** una tarea y **reintentar** un incidente.
- **Mensajes**: `POST /bpmn-instances/{id}/messages` o
  `POST /bpmn-instances/messages` (por clave de negocio) con `message` y
  `variables`. 404 si nadie lo espera.
- **Errores de negocio**: quien completa una tarea con borde de error puede
  «terminar con un error» (`error_code`); la ficha sale por el borde.

## 5. Tareas automáticas

Una tarea de servicio con **acción** se ejecuta sola en una cola: al iniciar o
completar se ejecutan las que tocan y el worker recoge las que quedan. Cada
acción corre en su propia transacción con la identidad y las capacidades de
**quien inició la instancia**.

| Acción | Configuración (JSON, `${variable}` se sustituye) | Deja |
|---|---|---|
| `set` | `{"variables": {"estado": "alta de ${nombre}"}}` | esas variables |
| `notify` | `{"to": "initiator" \| "${var}" \| correo, "message": "…"}` | — (aviso en la campana) |
| `ticket` | `{"title", "description"?, "project_id"?}` — exige `sd.trabajar` | `ticket_id`, `ticket_number` |
| `change` | `{"title", "project_id", "description"?, "justification"?}` — exige `cambios.responsables` | `change_request_id`, `change_request_code` (borrador) |
| `demand` | `{"title", "description"?, "type_key"?}` | `demand_id`, `demand_code` (borrador) |
| `approval` | `{"summary"?}`; `resultVariable` en la tarea | `aprobado` (o la indicada), `approval_status` |
| `policy` | `{"domain": "<dominio>", "resultVariable"?}` | `policy_decision` (`block`, `review`, `auto_approve`, `allow`) |
| `flujo_paso` (P4) | la pone la traducción de un flujo de automatización (§15); solo vale en sus instancias | `__paso` (resultado del paso, el del historial de siempre) |
| `sd_nodo` (P4) | la pone la traducción de un blueprint del diseñador (§15); solo vale en sus instancias | `__r_<nodo>`/`__rama`, `__pago` y los cambios del contexto |

- **Aprobación**: abre una solicitud de tipo `bpmn_step` en el motor de
  aprobaciones, con las variables como contexto de sus reglas (ramas,
  auto-aprobación). Hace falta un flujo para `bpmn_step` en Aprobaciones; sin
  él, la tarea pasa a la bandeja de BPM como aprobación humana. La decisión
  final (bandeja de aprobaciones o correo) continúa la instancia.
- **Fallos**: se reintenta (`retries` en la tarea o `BPMN_SERVICE_RETRIES`,
  esperando 1, 2, 4… minutos). Agotados: si la tarea tiene un borde de error sin
  código o con `action_failed`, la ficha sale por él; si no, el paso queda como
  **incidente** (la instancia sigue en curso, sale en métricas) y se reintenta a
  mano.
- Sin acción, una tarea de servicio **espera confirmación humana** (la marca
  `automatic: false` de la auditoría del 22-11-2026): así los catálogos
  sembrados, cuyas tareas de servicio no tienen acción, no fingen
  automatización.

## 6. Métricas

Pestaña «Ejecución» → «Métricas» (`GET /bpmn-instances/metrics`, últimos 30
días, por proceso opcional): instancias iniciadas por estado, **duración**
(media, p50, p90), **cuellos de botella** (pasos humanos, de aprobación, de
mensaje o temporizador con más espera media y su p90), **instancias atascadas**
(en curso con un incidente, una tarea fuera de plazo o un paso pendiente desde
hace más de `BPMN_STUCK_HOURS`) y **tareas fuera de plazo**.

## 7. Permisos y aislamiento

| Capacidad | Quién (de serie) | Qué |
|---|---|---|
| `bpm.usar` | personal interno | ver procesos, versiones y validación; probar; bandeja; completar sus pasos; ver sus instancias (ver abajo) y métricas |
| `bpm.gestionar` | dirección y PM | crear, editar, importar, versionar, publicar, retirar, archivar, eliminar, variables; iniciar; cancelar, suspender, reanudar, migrar, reasignar, reintentar; mensajes por API |
| `bpm.editar` | dirección y PM | la pantalla muestra las acciones de gestión (misma población que `bpm.gestionar`) |
| `procesos.bandeja` | personal interno | pestaña «Procesos» de `/inbox` |

Completar un paso exige además ser su persona asignada o candidata (rol, grupo,
cola o persona); el admin puede siempre, salvo la segregación de funciones.
Ver una instancia (`GET /bpmn-instances/{id}` y el listado, 15-12-2026): quien
tiene `bpm.gestionar`, quien la inició, quien tiene o hizo uno de sus pasos y
quien puede completar uno de los pendientes (`bpmn_engine.puede_ver`); al resto,
404 como si no existiera, y el listado solo le trae las suyas. Antes cualquier
interno con `bpm.usar` veía todas las instancias de la empresa con sus variables.
Portal de clientes y subcontratistas: 403. Todo se acota por empresa (filtro de
tenant de la sesión y filtro explícito en el motor); una llamada a proceso solo
encuentra procesos de la misma empresa.
La aprobación por el enlace del correo corre en la empresa de la solicitud,
también si quien aprueba es un superadmin (PENDIENTE 57, 09-12-2026; antes su
sesión quedaba sin filtro de empresa).
Quien prepara no aprueba también fuera de la bandeja (PENDIENTE 59, 09-12-2026, migración 285): en *Gestión de
Entregables* acepta o rechaza un responsable distinto de quien lo entregó (`delivered_by`); en *Solicitud GDPR* el
rechazo no lo hace el interesado ni quien la registró; el análisis de causa de un problema no lo aprueba su
responsable; la discrepancia de una factura de ALM no la acepta quien la registró y una línea base de software no la
aprueba quien la creó o cambió. Cada intento bloqueado (403) queda en la cadena de auditoría.

## 8. GRC

- **Auditoría** (`audit_log`): procesos — `CREATE`, `UPDATE`, `DELETE`,
  versión guardada, `PUBLISH`, `RETIRE`, siembra; instancias — `CREATE`
  (iniciar), `COMPLETE`, `CANCEL`, `SUSPEND`, `RESUME`, `MIGRATE`, `REASSIGN`,
  `RETRY`, `MESSAGE`, `ESCALATE`, `INCIDENT`, `AUTOMATIC_STEP`,
  `APPROVE`/`REJECT` (desde el motor de aprobaciones) y `SOD_BLOCKED`.
  El historial de pasos de cada instancia es además su traza.
- **Retención y bloqueo legal**: tipo `bpmn_instances` en Configuración →
  Retención: instancias **terminadas**, desde que terminan, con su historial en
  cascada. Se bloquean por `id`, `process_id`, `started_by_user_id` o
  `business_key`; una instancia bloqueada no se borra (ni por retención ni a
  mano) ni se tacha en una supresión RGPD. Las en curso nunca se retienen.
- **RGPD**: la copia de datos de una persona (acceso y portabilidad) incluye
  las instancias que inició (con sus variables) y los pasos que completó (con lo
  que aportó). La supresión tacha (`[ERASED]`) las variables marcadas como dato
  personal de lo que inició y, en cualquier instancia, los valores que son su
  correo, nombre, usuario o id; quién inició o completó queda en NULL al borrar
  la persona.
- **Limitación del tratamiento** (proceso `gdpr_request`, tipo `restriction`): desde el PENDIENTE 7b (09-12-2026),
  la limitación que crea el proceso se aplica de verdad. La persona queda fuera de la analítica, la IA y la grabación
  hasta que se levanta ([docs/seguridad/rgpd_tratamiento.md](seguridad/rgpd_tratamiento.md)).
- **Autoservicio del interesado** (`/mis-datos-rgpd` y `/portal/mis-datos-rgpd`, 04-12-2026): las solicitudes que
  abre la propia persona entran en el mismo proceso `gdpr_request`; la tramitación sigue siendo del administrador
  (enlazado en `app/core/procesos_de_modulo.py` el 10-12-2026, PENDIENTE 62).
- **Segregación de funciones**: con `BPMN_SEGREGACION_DE_FUNCIONES` activo,
  quien creó o publicó la versión que corre no completa decisiones, tareas de
  aprobación ni aprobaciones `bpmn_step` en sus instancias (403, auditado). El
  admin no se la salta.

## 9. Ajustes (Configuración → Automatizaciones)

| Clave | Por defecto | Qué |
|---|---|---|
| `BPMN_MAX_AUTOMATIC_STEPS` | 500 | pasos automáticos seguidos antes de dar la instancia por bucle (falla) |
| `BPMN_MAX_XML_BYTES` | 2 000 000 | tamaño máximo de un diagrama (413) |
| `BPMN_MAX_VARIABLES_BYTES` | 65 536 | tamaño máximo de las variables (413) |
| `BPMN_SERVICE_RETRIES` | 3 | reintentos de una acción automática antes del incidente |
| `BPMN_STUCK_HOURS` | 72 | horas de un paso pendiente para contar la instancia como atascada |
| `BPMN_SEGREGACION_DE_FUNCIONES` | no | quien diseña o publica no aprueba |

## 10. Límites y lo que no hace

- No ejecuta código del diagrama (scripts, expresiones JUEL/FEEL): las
  condiciones son comparaciones y las acciones, una lista cerrada.
- No hay eventos de inicio programados (un temporizador de inicio no arranca
  solo), ni señales, compensación, escalados BPMN, actividades múltiples o
  bucles estándar, temporizadores cíclicos, subprocesos de evento ni varias
  piscinas colaborando.
- La llamada a proceso pasa **todas** las variables a la hija y recoge todas al
  volver (sin mapeo de entrada y salida).
- Suspender una instancia no suspende sus instancias llamadas.
- La migración de versión exige elementos con el mismo id; no reubica fichas.
- Las métricas miran 30 días (hasta 365 por API) y hasta 5 000 filas por
  consulta.
- El catálogo de procesos del sistema es documentación de cómo funciona la
  aplicación: iniciarlo crea su registro con el diagrama visto, pero sus tareas
  de servicio no tienen acción y las confirma una persona.
- 24-11-2026: el catálogo incluye **Conversación del portal (chat y llamadas)**
  (`portal_conversation`, service desk; 56 procesos sembrados, 40 lineales):
  mensaje del cliente → validar adjuntos (contenido por bytes, antivirus/DLP,
  tipos y tamaño por empresa) → política GRC y aprobación → respuesta del
  operador → **el operador** inicia llamada o videollamada → el cliente acepta o
  rechaza (nunca inicia: el servidor responde 403 `portal_llamada_solo_operador`)
  → consentimiento de grabación del cliente (opcional: solo si la empresa lo
  permite y el operador lo propone; el cliente puede negarse o retirarlo y la
  grabación se para; migración 214) → llamada y cierre. Documenta el flujo real de
  [docs/portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md); se resiembra con
  `seed_catalogue(force=True)` (los procesos personalizados no se tocan). Cubre
  las conversaciones formales y la pestaña «Chat» del portal (chat de colaboración).
  PENDIENTE 51 (09-12-2026, migración 286, [portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md) §12.1): paso nuevo
  tras el consentimiento, **Grabación en el servidor y transcripción** (solo con el consentimiento de todos y sin
  limitación RGPD → egress de LiveKit de la empresa → aviso firmado → audio al gestor documental con su clasificación,
  retención y bloqueo legal → STT de la empresa, lo confidencial solo local → retirar el consentimiento para el
  egress); en es/en/zh, se resiembra con `seed_catalogue(force=True)`.
- 24-11-2026 (migración 212, [docs/CERTIFICACIONES.md](CERTIFICACIONES.md) §11): tres procesos lineales más
  (59 sembrados, 43 lineales; categoría `admin`): **Programa de certificación** (`cert_program`: alcance y
  objetivos → carencias y riesgos → declaración de aplicabilidad → implantación → pruebas de eficacia por otra
  persona → auditoría interna → revisión por la dirección → auditoría de certificación → certificado vigente),
  **Auditoría, hallazgo y acción correctiva** (`cert_audit_capa`: auditoría → muestras → hallazgo → CAPA como tarea →
  hecha → verificación por otra persona → corregido → cierre por quien no corrigió) e **Incidente notificable NIS2**
  (`nis2_incident`: ticket → significatividad → alerta 24 h → notificación 72 h → intermedios → informe final 1 mes →
  cierre). Textos en `textosLineales/{es,en,zh}.ts`.
  09-12-2026 (PENDIENTE 39): el paso «muestras» de `cert_audit_capa` ya se registra en la pantalla (agenda y
  muestras pedidas de cada auditoría, con su estado `pedida → entregada → revisada`); el proceso no cambia.
- 29-11-2026 (certificar contecflow, [docs/seguridad/ciclo_de_desarrollo_seguro.md](seguridad/ciclo_de_desarrollo_seguro.md)):
  un proceso lineal más (60 sembrados, 44 lineales; categoría `admin`): **Versión del producto: revisión
  independiente → SBOM → firma → despliegue** (`product_release`: cambios en main con prueba general → estado de la
  versión → revisión independiente por otra persona → SBOM y análisis de dependencias → manifiesto y etiqueta
  firmada → despliegue de la etiqueta → evidencias en Certificaciones). Sin migración: lo siembra
  `sincronizar_catalogo_sembrado` al arrancar.
- 24-11-2026 (migración 208): **Intake Multi-Canal** (`multichannel_intake`) gana el paso «Identificar
  empresa destinataria (sin ella, se ignora)»: un correo o SMS que no es de ninguna empresa (con varias) no
  abre ticket ([docs/seguridad/empresa_obligatoria.md](seguridad/empresa_obligatoria.md) §6). Se resiembra con
  `seed_catalogue(force=True)`.
- 29-11-2026 (migración 217, [docs/seguridad/multitenant.md](seguridad/multitenant.md) §6.1-§6.2): un proceso
  lineal más (61 sembrados, 45 lineales; categoría `admin`): **Vincular persona con el bot de Teams**
  (`bot_identity_link`: pedir código en el perfil → escribir «vincular <código>» al bot → comprobar firma de
  Microsoft, código y tenant de la empresa → guardar vínculo tenant + aadObjectId, auditado → el bot reconoce por
  el vínculo, sin él pide vincular → quitar vínculo). Y la descripción de **Intake Multi-Canal** añade que una
  dirección o número declarado por varias empresas va a la única que ha verificado su propiedad (si ninguna, se
  ignora). Textos en `textosLineales/{es,en,zh}.ts`; lo siembra `sincronizar_catalogo_sembrado` al arrancar (la
  descripción cambiada, con `seed_catalogue(force=True)`).
- 30-11-2026 (migración 220, [docs/seguridad/multitenant.md](seguridad/multitenant.md) §5.1 y §7): un proceso
  lineal más (62 sembrados, 46 lineales; categoría `admin`): **Acceso del superadmin a los datos de una empresa**
  (`superadmin_company_access`: elegir empresa en el selector → motivo y duración con tope → auditar la elección
  en la empresa y en la plataforma → trabajar con la sesión filtrada a esa empresa, con identidad propia →
  lecturas agregadas por franja `SUPERADMIN_READ` → salir, cambiar o caducar, auditado → revisión por la
  administración de la empresa en su auditoría y en el informe de cumplimiento). Textos en
  `textosLineales/{es,en,zh}.ts`; lo siembra `sincronizar_catalogo_sembrado` al arrancar.
- 30-11-2026 (motor analítico, fase F6 de cierre; [docs/MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) y decisión D9): dos procesos
  lineales más (64 sembrados, 48 lineales; categoría `admin`) y un proceso ajustado. **Certificación de métricas**
  (`metric_certification`: propuesta del autor → ensayo y validación contra los datos → revisión de negocio →
  certificación por un administrador distinto del autor, separación de funciones → publicada en el catálogo → revisión
  periódica → retirada auditada). **Revisión de preguntas analíticas** (`analytics_question_review`: valoración negativa
  o confianza frágil → triaje → corrección del catálogo o ejemplo validado → publicado en el banco de ejemplos → deriva
  vigilada; desde el 30-11-2026 el banco se revisa y un ejemplo que deriva se retira en `/metricas/catalogo` → «Ejemplos
  validados», sin cambio del proceso, docs/MOTOR_ANALITICO.md §17.1). 22-12-2026 (PENDIENTE 102): **Certificación de métricas** sin cambio de pasos, pero se aplica a las
  métricas de la empresa; las de serie con la definición de fábrica llegan certificadas por el producto (auditado,
  docs/MOTOR_ANALITICO.md §22) y, si la empresa edita una, vuelve a borrador y entra en este proceso. **Revisión Data Governance** (`data_governance_review`): su descripción añade que catalogar y clasificar
  incluye la sensibilidad de las columnas de la capa semántica. No hay proceso propio para informes programados y
  alertas: hoy son un único programa (`scheduled_reports`) y las alertas leen el catálogo único, sin flujo de
  aprobación que modelar. Textos en `textosLineales/{es,en,zh}.ts`; los siembra `sincronizar_catalogo_sembrado`.
- 30-11-2026 (gestor documental F1, migración 222, [docs/DOCUMENTOS.md](DOCUMENTOS.md) §5-§7): dos procesos lineales
  más (66 sembrados, 50 lineales; categoría `admin`) y uno revisado. **Aprobación de documento** (`document_approval`,
  con diagrama propio): ahora sobre los estados de versión (borrador → enviar al flujo del tipo → aprobar o rechazar,
  nunca quien la subió o la envió → vigente, la anterior obsoleta → próxima revisión según el tipo). **Revisión
  periódica de documento** (`document_periodic_review`: vigente con revisión del tipo → aviso al autor al vencer, tarea
  diaria → revisar → marcar revisado o subir versión nueva → aprobación si el tipo la pide → siguiente plazo).
  **Disposición al fin de la retención** (`document_retention_disposition`: retención vencida por tipo y carpeta →
  comprobar bloqueo legal, también por carpeta → disposición del tipo: papelera, decisión o conservar → decisión de la
  dirección → papelera con restauración → purga pasados los días de la empresa, salvo bloqueo → auditoría encadenada).
  Gestor documental F5 (30-11-2026, migración 228, [DOCUMENTOS.md](DOCUMENTOS.md) §27): **Transcripción de vídeo y
  audio** (`document_media_transcription`: versión subida → pendiente en la cola de documentos → proveedor local
  primero y externo solo hasta el tope → sin proveedor permitido, pendiente visible → hecha con segundos → índice con
  cita por segundo → borrado a petición salvo bloqueo legal) y **Pregunta del cliente a la documentación**
  (`portal_knowledge_question`: pregunta en su idioma → portal activo, ritmo y gasto → solo lo publicado para ese
  cliente → respuesta con citas → valoración → hueco de la KB si no hay respuesta o no es útil → artículo que lo
  cierra).
  PENDIENTE 50 (09-12-2026, migración 282, [DOCUMENTOS.md](DOCUMENTOS.md) §29): **Análisis de imágenes y datos
  personales al indexar** (`document_image_analysis`: documento con texto, imágenes o vídeo → detectar datos personales
  (contar; enmascarar si la empresa lo pide) → clasificación para la IA (la del documento o la de los datos personales)
  → IA de visión de la empresa hasta el tope, por encima solo local (D6) → sin IA permitida, sin descripción y con
  aviso visible → descripción de cada imagen o fotograma con tope de gasto y uso registrados → vector de imagen local
  → índice con cita por página o segundo y análisis visible en la ficha).
  PENDIENTE 49 (09-12-2026, migración 281, [AUDITORIAS.md](AUDITORIAS.md) §16.9): **IA que propone respuestas (PIR y
  auditorías)** (`form_ai_answers`: petición de quien puede rellenar → uso permitido (nunca desempeño, actas ni
  públicos), IA activada y RGPD → clasificación y D6 → punto único de IA con tope de gasto → propuesta validada con la
  evaluación común y rastro `IA_PROPUESTA` → la persona acepta, edita o descarta → guardado por la ruta de siempre con
  `IA_DECISION`).
  PENDIENTE 52 (09-12-2026, migración 284, [ALMACENAMIENTO.md](ALMACENAMIENTO.md)): **Cambio de destino del
  almacenamiento de ficheros** (`storage_destination_change`, capacidad `org`: destino propio con claves cifradas →
  prueba de conexión de verdad (bucket, escribir cifrado, leer y borrar) → activar (exige la prueba buena tras el último
  cambio) → migrar por lotes con progreso y cursor → lo retenido por bloqueo legal no se toca → copiar cifrado,
  comprobar y borrar del origen → reanudar si se interrumpe → terminada, todo en la cadena de auditoría).
  Auditorías F0 (30-11-2026, migración 225, [AUDITORIAS.md](AUDITORIAS.md) §8): **Ciclo de una auditoría**
  (`audit_execution`: planificada → asignada con independencia si el tipo la exige → en curso con la versión congelada
  → respuestas y evidencias → enviada → revisión por otra persona → hallazgos propuestos → cerrada con nota y semáforo,
  nunca favorable con NC mayor abierta) y **Hallazgo, no conformidad y acción** (`audit_nonconformity_capa`: hallazgo
  clasificado → contención → análisis de causa → acción como tarea → hecha → eficacia verificada por otra persona →
  destino acción, riesgo o mejora → cierre por quien no corrigió; generaliza `cert_audit_capa`, que se conserva).
  Auditorías F1 (30-11-2026, [AUDITORIAS.md](AUDITORIAS.md) §10.5): **Publicación de una plantilla de formulario**
  (`audit_template_publication`: borrador → constructor → traducción revisada → validación completa → publicación,
  por otra persona si la empresa separa diseño y publicación → versión congelada con huella y vigente → cambios en
  una versión nueva con diferencias).
  Auditorías F3 (30-11-2026, [AUDITORIAS.md](AUDITORIAS.md) §12): **Programa anual de auditorías y planes recurrentes**
  (`audit_program`: propuesto → aprobado → planes RRULE → generación por el planificador común sin duplicados →
  asignación con rotación, ausencias e independencia → aviso previo → cumplimiento → cierre), **Auditoría por capas
  (LPA)** (`layered_process_audit`: niveles → plan por nivel y ámbito → banco por ejecución → ejecución y corrección en
  el sitio → hallazgos → cobertura por capa → escalado) y **Escalado de auditorías** (`lpa_escalation`: regla → tarea
  periódica → aviso común → registro una vez por regla y objeto → BPM si está publicado → nivel siguiente →
  resuelto). 58 lineales.
  Textos en `textosLineales/{es,en,zh}.ts` y `textos/{es,en,zh}.ts`; los siembra `sincronizar_catalogo_sembrado` (la
  descripción cambiada de `document_approval`, con `seed_catalogue(force=True)`).
- 30-11-2026 ([docs/integraciones/TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §1 y §7): un proceso más con
  **diagrama propio** (categoría `servicedesk`; no cuenta como lineal, siguen 58): **Del ticket al PR (agente de
  código)** (`ticket_to_pr`): lanzar desde el ticket o la tarea con la instrucción sin datos personales → plan en un
  contenedor de solo lectura → aprobación humana del plan (opcionalmente por otra persona) → ¿aprobado? (no: «Plan
  rechazado»; cancelar: «Cancelada») → construcción aislada desde el mismo commit → comprobación del diff y de los
  tests → ¿pasa? (no: «Bloqueada») → PR en una rama nueva → cambio ITSM enlazado → CAB, donde quien lanzó no vota →
  ¿aprobado? (no: «Rechazado o cancelado en el CAB») → fusión siempre por una persona. Responsable: responsable técnico
  del proyecto (configura la administración de integraciones en `/settings/ticket-a-pr`, enlace en la descripción).
  SLA: según el CAB. Estructura en `catalogo/estructura.ts`, textos en `catalogo/textos/{es,en,zh}.ts`; en el backend,
  `PROCESS_CATALOGUE` con sus 9 pasos (lo siembra `sincronizar_catalogo_sembrado`). Test:
  `test_del_ticket_al_pr_se_siembra_con_diagrama_propio`.
- 09-12-2026 (PENDIENTE 45, [TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §13): el proceso `ticket_to_pr` **no cambia
  de pasos**; cambia cómo se cumplen en GitLab y con repositorios grandes. «PR en una rama nueva» es, en GitLab, un
  **MR en borrador** con el estado `contecflow/cab` (pipeline externa; con «Pipelines must succeed», ni el borrador ni
  el estado pendiente dejan fusionar: comprobado contra GitLab CE 17.11.7); «CAB aprueba» quita el borrador, publica
  `success` y deja la decisión como **comentario** en el PR/MR (también al cancelar); «fusión por una persona» llega
  **al momento por webhook** (mismo secreto por empresa que la integración Git) o en la sincronización periódica.
  La CI del repositorio (`ci_state`) se muestra en el panel pero no decide. La construcción baja el código con el
  **clonado parcial** si la empresa o el repositorio lo piden (rutas, tamaño y tiempo máximos).
- 09-12-2026 (PENDIENTE 44 y 46, [TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §14 y §15): el proceso `ticket_to_pr`
  **no cambia de pasos**. «Plan» y «Construcción» se ejecutan, en producción, en el **anfitrión Docker dedicado** (sin
  acceso a la red de la aplicación; sin él y con el anfitrión exigido, el paso no empieza:
  `ticket_pr_anfitrion_no_dedicado`), y detrás de un proxy que inspecciona TLS salen por el proxy corporativo con su CA.
  Un certificado no confiable termina el paso en «Fallo» con `ticket_pr_tls_no_confiable` (antes, error interno). La
  salud del anfitrión se ve en la prueba de conexión de la configuración.
- 14-12-2026 (PENDIENTE 44, [TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §11.2): `ticket_to_pr` **no cambia de
  pasos**. «Plan» y «Construcción» arrancan OpenCode sin la configuración del repositorio y sin descargas: un
  repositorio ya no puede cambiar cómo se comporta el agente, y el paso empieza antes.
  Detrás de un proxy con inspección TLS y sin su CA, el paso termina en «Fallo» con `ticket_pr_tls_no_confiable`
  también con el mensaje real de OpenCode (antes, «error del motor»).
- 15-12-2026 (revisión multitenant, [TICKET_A_PR.md](integraciones/TICKET_A_PR.md) §3): `ticket_to_pr` **no cambia de
  pasos**. «Plan» solo empieza con un proveedor de IA de la propia empresa; con el compartido de la plataforma termina
  en «Fallo» con `ticket_pr_modelo_compartido` (salvo `TICKET_PR_ALLOW_SHARED_AI_PROVIDER`).

## 11. Pruebas

`tests/test_bpm_profesional_2026_11_23.py` (compuertas inclusivas y
paralelas, bordes y plazos, subprocesos, errores, mensajes, llamadas,
versionado y migración, formularios y variables, asignación, segregación,
suspensión, acciones con reintentos e incidente, simulación, XXE, aislamiento,
auditoría, métricas, retención y RGPD), `tests/test_motor_bpmn.py`,
`tests/test_bpm_revision_2026_11_16.py`, `tests/test_bpm_i18n_codigos.py`,
`frontend/src/__tests__/BpmRunPanel.test.tsx`.

### Catálogo sembrado siempre al día (24-11-2026)

Al arrancar, la aplicación pone al día con el catálogo los procesos sembrados que nadie ha editado (su última versión
no tiene autor): crea una versión nueva con la nota «actualizado desde el catálogo». Si alguien editó el proceso,
no se toca. Antes un cambio del catálogo solo llegaba a una base existente sembrando con `force`.
Código: `bpmn_process_service.sincronizar_catalogo_sembrado` y `app/main.py::_sincronizar_catalogo_bpm`.

## 12. Flujos de otros editores en el BPM (30-11-2026, migración 227)

Paso 1 de 2 aprobado por el usuario: **todo flujo de trabajo definido en cualquier editor del sistema
aparece solo en el BPM como proceso, siempre sincronizado**. Este paso no cambiaba cómo se ejecuta cada
flujo. El paso 2 —unificar motores— se hizo el 30-11-2026 (§14 y §15; plan y estado en
[propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md)).

### 12.1 Qué se registra y qué no (medido el 30-11-2026)

| Tipo (`origen.tipo`) | Definición | Editor (botón «Abrir en su editor») | Ejecuciones medidas |
|---|---|---|---|
| `aprobacion` | `approval_workflows` + `approval_steps` | Configuración → Flujos de aprobación | `approval_requests` + `approval_decisions` |
| `automatizacion_regla` | `automation_rules` | `/automations` | `automation_executions` (cuántas y fallidas) |
| `automatizacion_flujo` | `automation_workflows` + `workflow_steps` | `/automations` | `workflow_executions` (cuántas) y `workflow_queue` (atasco) |
| `demanda` | `demand_flows` (fases, pasos, puertas) | Configuración → Flujos de demanda | `demand_requests` + `demand_transitions` |
| `estados_proyecto` | `workflow_states` + `workflow_transitions` (un flujo por proyecto) | Configuración → Flujos de proyecto | `tasks` del proyecto |
| `disenador_sd` | `sd_workflow_blueprints` + versiones (la publicada o la última) | `/sd/workflow-designer?id=…` | `sd_workflow_runs` + `sd_workflow_run_steps` |
| `politica` | `politicas` + `politica_reglas` (una familia; la versión publicada o la última) | Configuración → Políticas (con su dominio) | `politica_evaluaciones` (cuántas) |
| `ciclo_ticket` | `sd_ticket_lifecycles` + estados + transiciones | Configuración → Service desk | `sd_tickets` del tipo |

`ciclo_ticket` no estaba en la lista inicial: al medir apareció como máquina de estados editable
(estados y transiciones por tipo de ticket), igual que los estados de proyecto.

**Excluido, y por qué** (no son definiciones de flujo: no tienen secuencia de pasos; son parámetros
que un flujo consulta en un punto):

| Tabla | Por qué no |
|---|---|
| `sd_escalation_rules` | Regla suelta «si pasa X (tiempo, SLA) → haz Y» que evalúa el barrido de SLA sobre un ticket; dibujada sería un nodo y una flecha. La consulta el ciclo del ticket. |
| `sd_routing_rules` | Tabla de decisión de asignación (gana la primera que casa); un paso del alta del ticket, no un flujo. |
| `sd_sla_rules` | Objetivos de plazo por condición; no tienen pasos. |
| `sd_dynamic_form_rules` | Reglas de visibilidad de campos de un formulario (una fila por empresa). |
| `aud_reglas_escalado` | Regla «evento + horas → destino» del módulo de Auditorías; si el destino es un proceso, ya apunta a uno del BPM (`proceso_bpm`). |
| `collaboration_notification_rules` | Preferencias de avisos de **cada persona** (dato personal), no un flujo de la empresa. |
| `approval_groups` | Grupos de aprobadores (quién), no un flujo. |
| `automation_events`, `automation_executions`, `workflow_executions`, `sd_workflow_runs`… | Son ejecuciones, no definiciones: alimentan las cifras de uso (§12.4). |

### 12.2 Cómo se ve en la pantalla

- Cada proceso que viene de un flujo lleva la etiqueta de su origen (en la tarjeta y en el detalle).
- En la barra lateral, el filtro **Origen**: todos, «Catálogo y propios del BPM» o un tipo de flujo
  (con cuántos hay).
- El detalle es de **solo lectura**: no hay editar, importar, archivar, borrar ni iniciar; un aviso del
  kit dice de dónde viene y lleva a su editor (`AvisoDeConfiguracion` para las secciones de
  Configuración, que respeta el permiso de la sección; `EnlaceBoton` para `/automations` y el
  diseñador). Se pueden ver las versiones, probar el diagrama, exportarlo y **duplicarlo** (la copia es
  un proceso propio, editable).
- Responsable: la persona que mantiene la definición en su editor; si el origen no lo guarda (flujos de
  aprobación, ciclos de ticket), «sin responsable en su editor».
- El diagrama lo genera el backend; los textos de estructura («Inicio», «¿Aprobado?», el disparador de
  una automatización…) viajan como fichas `⟦clave|param=valor|_=alternativa⟧` y el frontend las
  traduce al idioma de quien mira (`pages/bpm/flujos.ts`; claves `bpm_flujos.*` en es/en/zh). Los
  nombres que escribió alguien (pasos, estados, reglas) van tal cual; los de las fases de demanda, que
  el origen guarda en varios idiomas, en el de quien mira.

### 12.3 Cómo se sincroniza

Orquestación de servicios: `app/services/bpm/flujos/` con **un adaptador por tipo** (`adaptadores.py`:
definición → grafo de nodos y aristas, responsable, editor y uso), un generador común grafo → BPMN 2.0
con dibujo (`grafo.py`: colocación por capas, vueltas atrás por debajo, `isExecutable="false"`) y el
registro (`registro.py`), que usa las piezas de siempre del catálogo (`create_process`,
`save_new_version`). No hay un segundo catálogo: el proceso es un `bpmn_processes` con
`source_kind = "flujo"` y `source_ref = "<tipo>:<id>"`, y su vínculo en `bpm_flujos_origen`.

Tres disparadores, del más inmediato a la red de seguridad:

1. **Enganche tras confirmar** (`app/db/flujos_en_bpm.py`, eventos de SQLAlchemy): en `after_flush` se
   apunta (empresa, tipo, origen) de cada fila nueva, cambiada o borrada de los modelos de cada
   adaptador (también los hijos: pasos, estados, transiciones, versiones, reglas); en `after_commit` se
   encola `registro.sincronizar_en_fondo` (`segundo_plano.encolar`, con la empresa; sin Redis, en línea
   en una sesión propia). Un cambio deshecho no llega al BPM. Se eligió el evento y no una llamada en
   cada servicio porque, medido, las definiciones se crean en 115 sitios de 16 ficheros (servicios,
   plantillas, bibliotecas, siembras, herramientas del asistente y MCP), sin contar cambios y borrados:
   una llamada a mano se olvidaría en el siguiente.
2. **Arranque** (`app/main.py::_sincronizar_catalogo_bpm` → `sincronizar_todas`): todas las empresas
   activas, cada una con `con_empresa`; lo que ya existía también aparece.
3. **Reconciliación diaria** (`app.worker.bpm_flujos_reconciliar`, 03:40, `en_cada_organizacion`): lo
   que el enganche no ve (`query().update()` masivos, SQL a mano, restauraciones). A mano:
   `POST /api/v1/bpmn-processes/flujos/sincronizar` (`bpm.gestionar`, auditado como `SYNC`).

Reglas del registro (idempotente):

- **Huella** SHA-256 del nombre, la descripción y el grafo normalizado. Sin cambio de huella no hay
  versión nueva: arrancar o reconciliar mil veces no crea versiones.
- Cambia la definición → **versión nueva** del proceso con la nota «sincronizado desde <tipo> vN»; las
  anteriores se conservan.
- Se borra o se desactiva el origen → el proceso se **archiva** (no se borra). Si vuelve a estar activo,
  se reactiva. Un origen inactivo que nunca tuvo proceso no lo crea.
- Responsable y versión del origen se ponen al día sin versión nueva (no cambian el diagrama).

### 12.4 Cifras de uso (medidas, nunca inventadas)

`GET /api/v1/bpmn-processes/{id}/uso-de-flujo?dias=90` (1-365; `bpm.usar`), en el detalle del proceso:
ejecuciones del periodo, duración media y p90 de las terminadas, y **dónde más se atasca** (el paso con
más espera media, con cuántos casos). Se leen como mucho 5 000 ejecuciones (las más recientes), como las
métricas del motor. Lo que no se puede medir es `null` y la pantalla dice **«Sin datos»**, nunca un 0:

| Tipo | Ejecuciones | Duración | Atasco |
|---|---|---|---|
| `aprobacion` | solicitudes | alta → decisión final | paso con más espera entre decisiones (y las pendientes en su paso) |
| `automatizacion_regla` | ejecuciones (y fallidas) | sin datos (instantánea) | sin datos |
| `automatizacion_flujo` | instancias BPMN del proceso del flujo (P4, §15) y, mientras conviva, ejecuciones del motor viejo | inicio → fin de las completadas | paso con más espera media (de los pasos de las instancias; del motor viejo, la antigüedad de sus continuaciones pendientes) |
| `demanda` | expedientes | envío → cierre | fase con más tiempo (entre transiciones, y la fase actual de los abiertos) |
| `estados_proyecto` | tareas creadas | alta → completada | estado con las tareas abiertas más antiguas (no hay historial de cambios de estado de tareas) |
| `disenador_sd` | instancias BPMN del proceso del flujo (P4, §15) y, mientras conviva, ejecuciones del motor viejo | inicio → fin | nodo con más espera (pasos en espera incluidos) |
| `politica` | evaluaciones de la familia | sin datos (instantánea) | sin datos |
| `ciclo_ticket` | tickets del tipo | alta → resuelto | estado con los tickets abiertos más antiguos |

### 12.5 Solo lectura y ejecución

Un proceso de flujo se edita en su editor. La API responde 409 `bpm_proceso_de_flujo_solo_lectura` a
editar, versionar, publicar, retirar, archivar, borrar e **iniciar** (`POST …/instances`): documenta un
flujo que ejecuta su propio motor, y arrancarlo en el motor BPM lo ejecutaría dos veces. Duplicar sí se
puede. **Salvo** los flujos de automatización y el diseñador del Service Desk (P4, §15): su proceso es
ejecutable y sus instancias las arranca su editor (o su disparador), nunca el BPM; en el BPM se ven, se
siguen, se cancelan y sus aprobaciones se deciden desde la bandeja. Límite conocido: una llamada a proceso (`callActivity`) de otro diagrama con la clave de un
proceso de flujo (`flujo_<tipo>_<id>`) no está bloqueada; esas claves no se ofrecen en ningún sitio.

### 12.6 Multitenant, permisos y GRC

- `bpm_flujos_origen`: `organization_id` NOT NULL, únicos `(organization_id, tipo, origen_id)` y
  `(organization_id, process_id)`, RLS (la aplica `env.py`). Cada consulta del registro y de los
  adaptadores filtra por la empresa además del filtro de la sesión; el enganche toma la empresa de la
  fila. Los procesos de flujo se crean siempre con empresa (nunca globales).
- Permisos: los del BPM (`bpm.usar` para ver el proceso y su uso; `bpm.gestionar` para sincronizar a
  mano). Abrir el editor de origen exige el permiso de ese editor (el aviso lo comprueba).
- **Auditoría encadenada** (`audit_log`, recurso `bpmn_process`): `SYNC_CREATE`, `SYNC_VERSION`,
  `ARCHIVE` (motivo `origen_borrado` u `origen_inactivo`), `RESTORE` y `SYNC` (a mano), cada una con el
  origen, la versión, la huella y la versión del origen.
- **Retención**: ni los procesos de flujo ni sus versiones ni `bpm_flujos_origen` entran en la retención:
  son la documentación de los procesos y su historial es evidencia (como el registro de auditoría). Se
  borran solo con la empresa (`ON DELETE CASCADE`). Las instancias del motor BPM siguen con su retención
  (`bpmn_instances`, §8).
- **RGPD**: el responsable se guarda como id (`responsable_user_id`, `SET NULL` al borrar la persona) y su
  nombre se lee al mostrarlo; no hay copias del nombre.
- **Evidencia para Certificaciones y Auditorías**: medida nueva `procesos_documentados` en el control común
  `procedimientos-operacion` (ISO 27001 A.5.37, IEC 62443 SG-5; `app/data/certificaciones/controles.yaml`):
  procesos activos de la empresa, cuántos vienen de flujos (por tipo), cuántos sin responsable y cuántos
  con varias versiones (`registro.resumen_de_procesos`); `pass` si todos tienen responsable, `info` si
  no, `attention` si no hay ninguno. La aporta el cumplimiento continuo
  ([CERTIFICACIONES.md](CERTIFICACIONES.md) §4).

### 12.7 Pruebas

`tests/test_flujos_en_bpm.py` (grafo → BPMN válido y determinista; cada tipo da su proceso con
responsable y editor; huella, versión, archivado y reactivación con auditoría; uso medido y «sin datos»;
API de solo lectura con su código, duplicar y uso; empresas aisladas; enganche al confirmar y al
deshacer; evidencia de Certificaciones; una sola cabeza de Alembic) y
`frontend/src/pages/bpm/flujos.test.ts` (fichas traducidas y escapadas, nombres en varios idiomas,
«Sin datos», textos en es/en/zh).

## 13. Todo módulo con su proceso (30-11-2026)

Regla: ningún módulo ni flujo de la herramienta sin su proceso en el BPM (además de su GRC y su documentación).
Inventario medido y lo que se arregló: [INVENTARIO_GRC_BPM.md](INVENTARIO_GRC_BPM.md).

- **Registro** `app/core/procesos_de_modulo.py`: `PROCESOS_DE_MODULO` (módulo de la API → claves de
  `PROCESS_CATALOGUE` o `flujo:<tipo>` de §12), `PROCESOS_DE_CAPACIDAD` (grupo de capacidades → procesos),
  `SIN_PROCESO`/`SIN_PROCESO_CAPACIDAD` (lo que no es proceso de negocio, con motivo) y `PROCESOS_SIN_MODULO`
  (procesos sembrados que ningún módulo ejecuta, con motivo).
- **Al añadir un módulo**: nueva ruta o grupo de capacidades → su proceso en el catálogo (backend y, si es lineal,
  `estructuraLineal.ts` y `textosLineales/{es,en,zh}.ts`; si tiene diagrama propio, `estructura.ts` y `textos/`) y
  su línea en el registro. Si no es un proceso de negocio, a la lista blanca con el motivo.
- **Pasos reales**: los pasos salen de los estados y funciones del servicio, no de un ideal. El 30-11-2026 se
  corrigieron 8 procesos que no los reflejaban (`gdpr_request`, `change_management`, `expense_approval`,
  `timesheet_approval`, `absence_request`, `invoice_workflow`, `kb_authoring`, `anomaly_detection`) y se sembraron
  16 que solo tenían diagrama en el catálogo del frontend y 12 lineales nuevos (ver el inventario §2).
- **Vigilante** `tests/test_vigilantes_grc_bpm_2026_11_30.py`: falla con un módulo o grupo sin declarar, un proceso
  enlazado que no existe, un proceso sembrado sin módulo o una excepción sin motivo.
- **Evidencia**: la medida `procesos_documentados` de Certificaciones (§12.6) añade `cobertura_de_modulos`: los
  procesos que exigen los módulos y los que faltan en el BPM de la empresa.
- `problem_management`: el error conocido caduca (barrido diario) y vuelve a «Investigando»; desde el 01-12-2026 su
  diagrama propio dibuja esa vuelta.
- **Diagramas propios alineados con el código (01-12-2026, cierre).** Un proceso sembrado y sin editar se ve con el
  diagrama del catálogo del frontend (`BPMPage`: el diagrama traducido manda sobre el esqueleto lineal de la
  semilla). Medido: de los 33 procesos sembrados con diagrama propio, 32 enseñaban una plantilla genérica distinta de
  lo que hace la herramienta (pasos inexistentes como «Revisión CFO», «Sesión de formación», «Backup de datos»; faltaban
  la segregación de funciones, las listas de espera, los bloqueos legales…). Rehechos en `estructura.ts` y
  `textos/{es,en,zh}.ts` desde los estados y funciones reales, con sus ramas (aprobar/rechazar, cupo, bloqueo legal,
  falso positivo, reabrir, caducidad): los 16 que sembró el inventario (`risk_management`, `okr_cycle`,
  `contract_management`, `budget_management`, `asset_lifecycle`, `tenant_lifecycle`, `user_onboarding`,
  `user_offboarding`, `subcontractor_onboarding`, `subcontractor_invoice`, `sales_process`, `meeting_followup`,
  `security_incident`, `scope_change`, `public_form_intake`, `portfolio_review`), los 5 corregidos que tenían diagrama
  (`change_management`, `expense_approval`, `timesheet_approval`, `absence_request`, `gdpr_request`) y 11 más
  (`incident_management`, `service_request`, `major_incident`, `problem_management`, `sprint_planning`,
  `document_approval`, `milestone_billing`, `revenue_recognition`, `performance_review`, `review_360`, `grc_audit`),
  cuyos pasos de la semilla se corrigieron también en el backend (p. ej. `grc_audit` es la segregación de funciones y
  la matriz de permisos del GRC: las auditorías de cumplimiento son de Auditorías). Ningún paso sembrado lleva ya
  nombres técnicos (el de RGPD mostraba el nombre del ajuste; el del superadmin, el de la acción de auditoría).
  Vigilantes nuevos en `tests/test_bpm_catalogo_traducible.py`: los pasos en castellano de cada diagrama propio
  sembrado son los de la semilla, y ningún paso ni nombre sembrado lleva identificadores técnicos. Los procesos sin
  editar de cada empresa se ponen al día solos al arrancar (`sincronizar_catalogo_sembrado`).
- **Las 29 plantillas del frontend que el backend no sembraba (09-12-2026, PENDIENTE 38).** Medido: ninguna de las
  29 claves la usaba ningún módulo ni código fuera del catálogo, pero `BPMPage` las enseñaba a todas las empresas como
  procesos y se podían «iniciar». Decisión por medida, una a una (pasos de los estados y funciones reales):
  - **Sembradas (11)**, con su diagrama, pasos es/en/zh y módulo en `PROCESOS_DE_MODULO`: `release_mgmt` (sd;
    liberar solo sin cambios pendientes, `change_calendar_service.py`), `status_page_comms` (sd, `status_page_service.py`),
    `event_mgmt` (sd, `monitoring_ingest.py`; `alert_correlation` agrupa tickets ya abiertos), `autonomous_resolution`
    (sd, agente de playbooks `autonomous_agent_service.py`, distinto de `auto_resolution`), `cmdb_management` (sd,
    descubrimiento y reconciliación `cmdb/models.py`), `feature_request` (portal, `client_portal_service/peticiones.py`),
    `deliverable_management` (deliverables), `resource_allocation` (bookings, `bookings_service/reservas.py`),
    `development_plan` (performance, `dev_plan_service.py`), `devops_release` (git, `git_service.py`) y
    `epic_management` (epics y epic-dependencies, `epics_service.py`). SLA numéricos que no salían del código, quitados.
  - **Retiradas por duplicadas (13)**: `uat_process` (= `uat_acceptance`), `invoicing` (= `invoice_workflow`),
    `kb_lifecycle` (= `kb_authoring`), `esignature_process` (= `esign_workflow`), `task_lifecycle` (= `task_workflow`),
    `governed_conversation` (= `portal_conversation`), `capacity_forecast` (= `resource_forecast`), `proj_creation`
    (= `portfolio_review` + `project_lifecycle`), `project_closure` (= `project_lifecycle` + PIR + `lessons_learned`),
    `work_order` (paso de `contract_management`), `access_request` (plantilla `acceso_permisos` de la demanda),
    `sla_breach` (= `sla_monitoring` + `escalation_routing`), `training_request` (= `training_plan`).
  - **Retiradas por no existir lo que dibujaban (5)**: `sprint_review` (demo y aceptación del cliente inventadas; el
    cierre es `sprint_planning` y la retro, `lessons_learned`), `nps_survey` (no hay envío ni seguimiento de
    detractores), `scenario_planning` (`scenarios` está en `SIN_PROCESO`), `claim_management` y `client_onboarding`.
  - Recuentos: diagramas propios del frontend 62 → 44 (todos sembrados); `PROCESS_CATALOGUE` 108 → 119; lineales 75.
    Vigilante nuevo en `tests/test_bpm_catalogo_traducible.py`: `test_ningun_diagrama_propio_queda_sin_sembrar`. Un
    registro que una empresa hubiera guardado con una clave retirada no se pierde: `BPMPage` lo enseña como proceso
    propio. Los 11 sembrados entran en cada empresa al arrancar (`sincronizar_catalogo_sembrado`).
- **Auditorías en campo (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md §17).** `supplier_audit`: el último paso es
  ya la auditoría in situ que nace de la autoevaluación (a mano o sola si llega en rojo y la empresa lo pide; mismo
  formulario y ámbito, por dentro). `audit_execution`: el paso de respuestas recoge la foto revisada (caras
  difuminadas), el vídeo comprimido en el dispositivo, el QR del ámbito leído en el sitio y el trabajo sin conexión
  también para quien la hace desde fuera. Backend y es/en/zh; mismo número de pasos.
- **Procesos siempre de una empresa: retiradas las plantillas globales (09-12-2026, PENDIENTE 38; migración 280;
  decisión del usuario en [DECISIONES.md](DECISIONES.md) §2, opción a).** Antes `bpmn_processes.organization_id` admitía
  NULL (plantilla global, exceptuada en `app/db/empresa_obligatoria.py`; `_filtro_de_claves_visibles` y
  `list_processes` las enseñaban a todas las empresas), pero `bpmn_process_versions.organization_id` es NOT NULL: una
  global no podía tener versión y `POST /bpmn-processes/seed` con un usuario sin empresa fallaba a medias al crear la
  primera. Ahora:
  - `bpmn_processes.organization_id` es NOT NULL (modelo y migración 280), sale de `TABLAS_SIN_EMPRESA_PERMITIDA` y se
    retira el índice parcial `uq_bpmn_processes_key_global`; la clave es única por empresa (`uq_bpmn_processes_org_key`).
  - `_filtro_de_claves_visibles` y `list_processes` solo miran las filas de la empresa (sin `organization_id.is_(None)`
    ni la deduplicación «propia frente a global»).
  - `seed_catalogue` y `create_process` (y por ellos `duplicate_process`, el alta y los flujos) exigen empresa con
    `exigir_empresa`: sin ella, **400 `bpm_proceso_sin_empresa`** (es/en/zh en `err_srv`) antes de tocar la base.
  - La migración 280 copia cada fila global a cada empresa que no tenía esa clave (con sus versiones, o una versión 1
    con diagrama mínimo si no tenía), lleva a la copia las instancias y flujos de esa empresa que colgaban de la
    global, deja rastro `CREATE bpmn_process` en la cadena HMAC de cada empresa (`encadenar_existentes`) y borra las
    globales. Sin empresas no borra nada (para con `MigracionParada`). Deshacer: la columna vuelve a admitir NULL y se
    recrea el índice parcial; las copias se quedan (datos válidos, con rastro).
  - Vigilante y pruebas: `tests/test_procesos_bpm_siempre_de_una_empresa.py` (modelo NOT NULL, fuera de las
    excepciones, sin índice global, el servicio no lee NULL, siembra y alta sin empresa con el código, siembra con
    empresa sin filas NULL, textos es/en/zh, migración ida y vuelta e idempotente, y que sin empresas no borra).
  - GRC: auditoría (la siembra sigue con `auditar_y_confirmar`; las copias de la migración, en la cadena); RGPD sin
    impacto (catálogo de procesos, sin datos personales; las `variables` de instancias no se tocan); privilegios sin
    cambios (`bpm.gestionar`).

- `integration_connection` (09-12-2026, PENDIENTE 42): el paso «Sincronizar» refleja los conectores del marketplace con
  código: a mano o según `sync_frequency` (tarea `conectores_marketplace_programados`) y, en Salesforce bidireccional,
  conflictos resueltos por la regla de la instalación
  ([integraciones/CONECTORES_MARKETPLACE.md](integraciones/CONECTORES_MARKETPLACE.md)).

## 14. Núcleo común de los motores de flujo (30-11-2026, paso 2; D-01)

Los flujos de §12 se siguen ejecutando en su motor, pero los motores comparten ahora un núcleo
(`app/services/flujos_comunes/`; plan, estado y motivos en
[propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md)):

- **Condiciones**: el lenguaje común es el árbol de políticas (traza, tres valores). Las condiciones de
  BPMN (`variable op valor` con and/or) se leen con su adaptador; `bpmn_engine.cumple` delega en él.
- **Reloj**: los temporizadores BPMN los despierta el latido común `flujos-reloj` (cada minuto, como antes;
  `app.worker.bpmn_vencer_temporizadores` sigue para lanzarlo a mano). `flujos_comunes.reloj.vencimientos()`
  lista lo que espera en los cinco motores.
- **Aprobar**: la acción `approval` sigue abriendo una solicitud en el motor de aprobaciones; la segregación
  de funciones y el quórum de los comités y de la demanda son los comunes.
- **Acciones**: la acción `ticket` crea el ticket con la acción común (`flujos_comunes.acciones.crear_ticket`);
  catálogo de acciones en `flujos_comunes.acciones.CATALOGO`.
- **Uso**: los flujos de automatización registran ahora su duración real (§12.4 ya no dice «sin datos» para
  ellos). `flujos_comunes.ejecuciones.ejecuciones()` lee las ejecuciones de todos los motores en una forma común.
- **Proceso del catálogo**: `workflow_common_core` (*Núcleo común de los flujos*), enlazado desde `bpmn-processes`,
  `automatizacion` y `bpm` en `procesos_de_modulo.py`.
- **Hecho en la segunda ronda (30-11-2026)**: los flujos del diseñador del SD y de automatización ejecutan sobre
  el motor BPMN (P4) y su motor viejo se retira al vaciarse (P6): §15.

## 15. Flujos de automatización y diseñador del SD sobre el motor BPMN (30-11-2026, P4/P6; migración 240)

Detalle, medida tipo a tipo y diferencias documentadas en
[propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md) §6.4.

- **Traducción** (`flujos_comunes/traduccion.py`): la definición de cada flujo de automatización (pasos) y
  de cada blueprint del diseñador (grafo publicado) se traduce a un proceso BPMN **ejecutable**
  (`isExecutable="true"`) que se guarda como versión del proceso del flujo (§12) cada vez que cambia su huella:
  al guardar en el editor. Pasos y nodos automáticos son `serviceTask` con las acciones nuevas `flujo_paso` y
  `sd_nodo` (§5: lista cerrada; solo valen en instancias de su origen), las esperas son temporizadores, la
  aprobación del diseñador es una decisión manual con candidatos `role:<rol>` y cada rama del diseñador es un
  flujo con condición `__r_<nodo> == '<rama>'`. Los fallos salen por un borde de error a un fin de error
  (`ejecutor_fallo`, `sin_transicion`).
- **Arranque**: el editor y sus disparadores (la cola de flujos de automatización, la API del diseñador, los
  eventos de ticket) arrancan la instancia; el BPM no (§12.5). `bpmn_instances` guarda el origen
  (`origen_tipo`, `origen_id`) y el objeto (`objetivo_tipo`, `objetivo_id`; sin clave de negocio, que
  sería un id a la vista: el objeto se enseña con su rótulo legible).
  «Ejecutar ahora» de un flujo de automatización cuenta en `errors` la instancia con algún paso fallido en esa
  misma pasada (o que acaba `failed`), como la cola vieja; el elemento de la cola queda `done` porque los
  reintentos son del paso, dentro de la instancia (02-12-2026).
- **Pantallas**: el historial de los flujos de automatización y las ejecuciones del diseñador se ven igual que
  antes (vistas sobre las instancias). En el BPM aparecen en «Ejecución» y sus aprobaciones en la bandeja (con
  la segregación común: quien lanzó la ejecución no la aprueba). Los nombres de los pasos se traducen al
  idioma de quien mira (fichas, como el diagrama).
- **Convivencia e interruptor**: lo que corre en el motor viejo termina allí; lo nuevo arranca aquí. Ajuste
  por empresa **`FLUJOS_EN_MOTOR_BPMN`** (Configuración → Automatizaciones; encendido de serie): apagado, lo
  nuevo de esa empresa vuelve al motor viejo mientras no se haya retirado.
- **Retirada del motor viejo (P6)**: el reloj común (`flujos_retirada`, cada hora a las :20) la hace cuando el
  motor viejo no tiene nada en curso y ninguna empresa tiene el interruptor apagado: copia su historial a
  `bpmn_instances` con los mismos ids, comprueba fila a fila, deja `workflow_executions`, `sd_workflow_runs` y
  `sd_workflow_run_steps` como histórico de solo lectura y lo marca en `flujos_motor_viejo` (auditoría
  `FLUJOS_RETIRADA`). Vuelta atrás: `flujos_comunes.retirada.deshacer` o bajar la migración 240.
- **Motor**: `ejecutar_trabajos(..., en_linea=True)` ejecuta las acciones dentro de la transacción de quien
  llama (puntos de guardado; lo usa el arranque desde un evento de ticket); ganchos al terminar (contadores del
  flujo de automatización y texto del fallo) y al completar (segregación del diseñador); la hora de cada paso
  la pone el motor con microsegundos (el historial ya no empata).
- **Pruebas**: `tests/test_flujos_p4_paridad.py` (paridad tipo a tipo con el motor viejo, traducción,
  convivencia, interruptor, retirada y su vuelta atrás).

## 16. Actualización de la plataforma (09-12-2026, PENDIENTE 53)

Proceso `platform_update` (lineal, 8 pasos, es/en/zh en `frontend/src/pages/bpm/catalogo/textosLineales/`), enlazado
al módulo `plataforma` en `app/core/procesos_de_modulo.py`. Especificación en [DECISIONES.md §4](DECISIONES.md) y
operación en [DESPLIEGUE.md «I»](DESPLIEGUE.md).

0. **Puesta en marcha** (una vez por instalación; 23-12-2026, PENDIENTE 160): firmante en
   `versiones/firmantes_permitidos`, segundo superadministrador (`setup superadmin nombrar`, auditado) y ejecutor como
   servicio (`setup actualizar servicio instalar`). La pantalla avisa de lo que falte y, sin versiones publicadas,
   dice que no se puede comprobar (no «al día»).
1. **Consulta** de las versiones publicadas (auditada: `ACTUALIZACION_CONSULTA`, también si el origen falla).
2. **Propuesta** de una versión permitida por N-1 con motivo y, si la instalación lo exige, referencia del CAB
   (`ACTUALIZACION_PROPUESTA`, código `ACT-0001`…). Una sola solicitud activa a la vez.
3. **Aprobación** por otro superadministrador (SoD, `403 act_sod` si es quien propuso) o **rechazo** con motivo
   (`ACTUALIZACION_APROBADA` / `ACTUALIZACION_RECHAZADA`).
4. **Orden firmada** (HMAC con la `SECRET_KEY`), descarga y verificación de la firma SSH del manifiesto y del SHA-256.
5. **Copia previa** de la base y de los ficheros que cambian, con la aplicación **parada** antes (api, worker y beat;
   13-12-2026): la copia es el último estado y volver atrás no pierde nada. En Docker la vuelta atrás restaura en una
   base nueva.
6. **Instalación y migraciones** (`scripts/migrar.py`).
7. **Reinicio** (local o Docker) y **comprobación de salud**.
8. **Completada o vuelta atrás automática** (ficheros, base, reinicio y salud otra vez); cada paso y el resultado
   (`ACTUALIZACION_PASO`, `ACTUALIZACION_RESULTADO`) en la cadena.

Actor: superadministrador de plataforma (no hay rol por empresa: la versión es de la instalación). El historial está
en la cadena HMAC de la plataforma (no hay tabla de solicitudes): el estado se deduce leyendo los sucesos en orden. En
pantalla, solo códigos (`ACT-…`) y nombres de persona, nunca ids. Pruebas: `tests/test_actualizaciones_pendiente53.py`
y `tests/test_actualizaciones_ejecutor_pendiente53.py`.

## 17. Certificar contecflow (09-12-2026, PENDIENTE 54)

Siete procesos lineales (es/en/zh en `frontend/src/pages/bpm/catalogo/textosLineales/`), enlazados en
`app/core/procesos_de_modulo.py`. Todos dejan rastro en la cadena HMAC de la empresa y separan funciones.

| Proceso | Pasos | Módulos | Documento |
|---|---|---|---|
| `pam_elevacion` | petición (capacidades, motivo, minutos) → aviso → aprobación por otra persona o rechazo → ventana con cada uso auditado (`ELEVATED_ACCESS`) → caducidad, fin o revocación | `pam` | [seguridad/elevacion_temporal.md](seguridad/elevacion_temporal.md) |
| `information_classification` | catálogo sobre D6 → nivel en proyecto, ticket o documento → marca → exportación hasta el máximo → IA externa hasta el tope → lecturas de prototipo registradas | `clasificacion`, `documents` | [seguridad/clasificacion_de_la_informacion.md](seguridad/clasificacion_de_la_informacion.md) |
| `encryption_key_rotation` | alta con su KMS → rotación (anterior retirada) → recifrado → comprobación → informe firmado | `cifrado` | [seguridad/cifrado_en_reposo.md](seguridad/cifrado_en_reposo.md) |
| `period_close` | cierre del mes por ámbito → bloqueo de escritura → petición de reapertura → aprobación por otra persona o rechazo → reapertura con rastro y nuevo cierre | `cierre`, `revenue-recognition`, `finanzas` | [CIERRE_DE_PERIODOS.md](CIERRE_DE_PERIODOS.md) |
| `cmdb_zones_conduits` | zonas con SL objetivo por requisito → CI en su zona → conductos → SL alcanzado y brecha → evidencia 62443-3-2 | `cmdb` | [CMDB_ZONAS_Y_CONDUCTOS.md](CMDB_ZONAS_Y_CONDUCTOS.md) |
| `pentest_automatico` | ventana y objetivo autorizados → nuclei (plantillas del producto y oficiales) → ZAP pasivo y activo sobre el OpenAPI → informe con huella → CAPA de media en adelante → nueva prueba | `certificaciones` | [seguridad/pruebas_de_intrusion.md](seguridad/pruebas_de_intrusion.md) |
| `dr_drill` | (borra antes los entornos de pruebas anteriores que no terminaron, de más de `DR_RESTOS_TRAS_HORAS`; 14-12-2026) → copia íntegra más reciente → entorno limpio desechable → restauración de base y ficheros → comprobaciones (revisión, filas, ficheros, cadena HMAC) → RTO/RPO frente a objetivo → acta con huella como evidencia (o acción correctiva) | `certificaciones` | [seguridad/plan_de_dr.md](seguridad/plan_de_dr.md) |

## 18. Calidad y deuda menor en los procesos (09-12-2026, PENDIENTE 55 [A3])

- **Diseñador de flujos del SD**: cada versión guarda solo el grafo (`graph_json`); la «compilación declarativa»
  `rules_json`, que ningún motor leía, se retira (migración 306). Lo que se ejecuta y lo que se ve es lo mismo.
- **Envío de correo (CAB, automatizaciones)**: el paso termina en `sent`, `failed` o `simulated` (sin SMTP); el
  registro ya no marca como enviado un correo que no salió.
- **Informes programados**: si la consulta de una métrica o un KPI falla, la entrega queda en error (y se reintenta)
  en vez de enviar un informe vacío. Detalle: [auditoria/55_CALIDAD_Y_DEUDA.md](auditoria/55_CALIDAD_Y_DEUDA.md).

## 19. Seguridad en los procesos (09-12-2026, PENDIENTE 55 [A2])

- `user_onboarding`: el paso «Cambios de rol, responsable o correo auditados» incluye que el correo propio solo cambia
  con el enlace firmado que llega al correo nuevo (aviso al antiguo, auditado, cierra las demás sesiones).
- `ciclo_ticket` y `incident_management`/`service_request`: las transiciones automáticas (pausa de SLA, fusión, CSAT,
  asignación automática, primera respuesta, respuesta del cliente, cierre automático de la IA y automatizaciones)
  pasan por la máquina de estados, con historial, ciclo de vida, SLA y auditoría con su `origen`.
- Informe: [auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md](auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md).

## 20. Entrada y alta por SSO (09-12-2026, PENDIENTE 63 [M4])

- Proceso nuevo `sso_federated_access`: la persona de la empresa (aplicación) o el usuario del portal (cliente o unidad
  interna) entra con Entra ID u otro OIDC. Pasos: configurar el proveedor (inquilino, certificado o secreto, ámbito);
  entrar (MFA de Entra si se confía en ella); validar inquilino, emisor, audiencia, firma y dominio; alta automática
  (rol por grupo; en el portal, cliente o unidad por grupo o dominio) o solo cuentas existentes; sesión y entrada en la
  cadena de auditoría; baja (desactivar la cuenta y quitarla del grupo o asignación en Entra; al salir se cierra también
  la sesión del proveedor).
- Se apoya en `user_onboarding`/`user_offboarding` (personal) y `portal_user_access` (portal, alta con invitación); SCIM
  sigue siendo la vía de altas y bajas automáticas desde Entra.
- Detalle: [integraciones/SSO_ENTRA_ID.md](integraciones/SSO_ENTRA_ID.md).

## 21. Testing y usabilidad (09-12-2026, PENDIENTE 55 [A4])

- Sin procesos nuevos ni pasos cambiados. El aviso de versión nueva del proceso de actualizaciones enlaza a
  Configuración solo a quien puede abrir la sección (`AvisoDeConfiguracion`). Detalle:
  [auditoria/55_TESTING_Y_USABILIDAD.md](auditoria/55_TESTING_Y_USABILIDAD.md).

## 22. Verificación programada de la cadena de auditoría (10-12-2026, PENDIENTE 71)

- Tarea de control nueva, sin proceso de negocio: cada día (`AUDIT_CHAIN_CHECKPOINT_HOUR`:`AUDIT_CHAIN_CHECKPOINT_MINUTE`)
  verificar la cadena entera de cada empresa → sin roturas, avanzar el punto de control → con roturas, no avanzar y
  avisar a los administradores (`security_alert`) → `VERIFY audit_chain` en la cadena. El informe de cumplimiento
  verifica solo el tramo nuevo desde ese punto. Detalle: [INVENTARIO_GRC_BPM.md](INVENTARIO_GRC_BPM.md) §7.16.

## 23. Contecflow para FDE (13-12-2026, PENDIENTE 75)

Cinco procesos lineales (es/en/zh en `frontend/src/pages/bpm/catalogo/textosLineales/`), módulo y capacidades `fde`.
Detalle: [FDE.md](FDE.md).

| Proceso | Pasos | Responsables |
|---|---|---|
| `fde_deployment_onboarding` | asignación del FDE (gestión) → alta del despliegue sin secretos → credenciales como referencia al PAM → integraciones y runbook → versiones en la cadena o desde Git → estado en «Mis cuentas» | gestión (dirección/PM) asigna; el FDE da de alta y mantiene |
| `fde_value_tracking` | resultado comprometido → responsable del cliente y evidencia → mediciones → progreso, % cumplidos y ROI → publicación en el portal → foto mensual de salud y alerta en rojo | el FDE; el contacto del cliente responde del indicador; el líder y su responsable reciben la alerta |
| `fde_data_onboarding` | alta de la fuente → acceso pedido y concedido → conectada → calidad revisada → mapeo → validada (firma del cliente) | el FDE marca las fases; el contacto del cliente valida |
| `fde_field_to_product` | petición de campo → agrupación en necesidad → peso → decisión con épica → parches por cliente | el FDE propone; dirección/PM agrupa y decide |
| `fde_client_stay` | registro → sin solape → calendario común → gastos del viaje → ausencias → retención y bloqueo | el FDE (o gestión) registra; gastos por su flujo de siempre |

## 24. La IA y las herramientas como coste; tipos de cambio del BCE (13-12-2026, PENDIENTE 77)

Detalle: [PRESUPUESTOS_Y_DIVISAS.md](PRESUPUESTOS_Y_DIVISAS.md). Va dentro del proceso `budget_management` que ya
tenía el módulo `budgets` (no es un flujo nuevo: son pasos y datos del mismo ciclo); la actualización de divisas
sigue sin proceso propio (`currency` en `SIN_PROCESO`: dato maestro sin ciclo de vida), con su rutina descrita aquí.

**Presupuestar y seguir la IA y las herramientas** (dentro de `budget_management`):

| Paso | Qué pasa | Quién |
|---|---|---|
| 1. Plantilla | toda plantilla nueva trae las partidas de `BUDGET_TEMPLATE_DEFAULT_TYPES` (de serie `ia` y `herramientas`) | quien gestiona presupuestos (`BUDGET_MANAGER_ROLES`) |
| 2. Plan | asientos y suscripciones como «unidades × precio» con recurrencia y **moneda del precio** (cada mes al tipo de ese mes); consumo por uso como importe | gestor del presupuesto |
| 3. Aprobación | la de siempre (bandeja o `BUDGET_APPROVER_ROLES`) | aprobador |
| 4. Real, cada día | `ia`: `ai_usage_logs.cost_usd` del proyecto al tipo de su día (y el uso sin proyecto según `BUDGET_AI_UNATTRIBUTED_RULE`); `herramientas`: licencias y contratos de ALM de los meses pasados (cada licencia en su `partida_presupuesto`) y gastos de software | automático |
| 5. Semáforo y previsión | consumido sobre el plan con el umbral `presupuesto` (Ajustes › Umbrales); la previsión de la IA va al ritmo real (`BUDGET_AI_FORECAST_METHOD`) y pone ámbar si pasa del plan | automático; lo mira el responsable |
| 6. Cierre del mes y desviaciones | las de siempre (`BUDGET_VARIANCE_EXPLAIN_*`): una desviación de IA se explica antes de cerrar | responsable del presupuesto |

**Actualización de divisas** (rutina):

| Paso | Qué pasa | Quién |
|---|---|---|
| Carga inicial | «Cargar histórico» (Configuración → Divisas, `divisas.administrar`): `eurofxref-hist.xml` desde la fecha elegida o `EXCHANGE_RATES_HISTORY_FROM`; idempotente; en la cadena (`SYNC`) | administrador de divisas |
| Cada día | trabajo `actualizar-tipos-de-cambio` (16:30) si `EXCHANGE_RATES_AUTO_UPDATE` (activo en la demo, recomendado) | automático |
| Aviso | más de `EXCHANGE_RATES_STALE_DAYS` días sin tipos: aviso en Divisas y en la ficha de cada presupuesto | lo ve quien tenga `divisas.usar` |
| A mano | «Actualizar ahora» (en la cadena, `SYNC`) o un tipo propio de la empresa (gana al del BCE el mismo día) | administrador de divisas |

## 25. Portal de valor del cliente (13-12-2026, PENDIENTE 76, bloques 1-4)

Cuatro procesos lineales (es/en/zh en `frontend/src/pages/bpm/catalogo/textosLineales/`), categoría `proyectos`,
módulos `portal` y `portal-valor`. Detalle: [portal/PORTAL_DE_VALOR.md](portal/PORTAL_DE_VALOR.md).

| Proceso | Pasos | Responsables |
|---|---|---|
| `portal_client_approval` | el equipo pide la aprobación (motor común, aprobador «cliente») → aparece en la bandeja del portal → el cliente lee el documento → firma (nombre, cargo, aceptación; esign) o rechaza con motivo → decisión en el motor → aviso al equipo | el FDE o el PM pide; decide un usuario del cliente con `can_approve_deliverables` |
| `portal_online_payment` | factura pendiente en el portal → «Pagar» → sesión en la pasarela configurada (`PORTAL_PASARELA_DE_PAGO`; doble de pruebas fuera de producción) → vuelta y confirmación → pago registrado → estado de cobro al día | usuario del cliente con `can_view_budget`; finanzas concilia |
| `portal_executive_report` | preparación el día `PORTAL_INFORME_DIA_PREPARACION` (IA del catálogo, agnóstica) → borrador → revisión y edición del FDE → publicación → envío programado a los destinatarios con enlace firmado y caducidad → lectura en el portal o PDF | el FDE revisa y publica; el cliente lee |
| `portal_request_voting` | petición del cliente → consulta de su ficha (explicación, justificación, respuesta y estimación del equipo; desde 14-12-2026) → votos de su empresa (peso `PORTAL_VOTOS_PESO`) → suma en «necesidades de producto» del FDE → decisión con épica → estado visible en el portal | votan usuarios del cliente; dirección/PM decide en el FDE |

## 26. Cobro, pago y conciliación (13-12-2026, PENDIENTE 74; migración 350)

Detalle: [FACTURACION_COBROS.md](FACTURACION_COBROS.md). Son pasos de procesos que ya existían: el cobro cierra
`invoice_workflow` (módulo `invoices`) y el pago cierra `subcontractor_invoice` (facturas de subcontrata); no hay flujo
nuevo. Cada paso deja rastro en la cadena (`cobros` / `pagos`).

| Paso | Qué pasa | Quién |
|---|---|---|
| 1. Cobro | se registra un cobro (importe ≤ saldo, fecha, medio, referencia) sobre una factura enviada o vencida; la factura pasa a `parcial` o `cobrada` (`paid`, fecha del último cobro); la pasarela (Stripe) y «marcar como cobrada» registran el cobro solos | facturación (`facturacion.gestionar`); automático |
| 2. Vencimiento | con saldo y vencimiento pasado la factura queda `vencida` (`overdue`) al recalcular | automático |
| 3. Pago a proveedor | sobre una factura de subcontrata aprobada; nunca quien la aprobó (segregación); al saldarla pasa a `paid` | administración (`empresa.gestionar`) |
| 4. Conciliación | se marca el cobro o pago como conciliado con el extracto (fecha y persona); un conciliado no se quita sin deshacer antes la conciliación | facturación / administración |
| 5. Corrección | quitar un cobro o pago no conciliado recalcula la factura; una factura con cobros no se anula: se rectifica | facturación |
| 6. Rectificación (PENDIENTE 85) | «Rectificar» con motivo → borrador en negativo → revisión (entera o parcial) → aprobación si hay flujo para facturas, por el importe sin signo → emisión: compensa lo pendiente y, si se pidió, libera horas e hitos | facturación; aprueba la bandeja |
| 7. Devolución | lo cobrado de más queda por devolver en la rectificativa; se apunta la devolución y se concilia | facturación |

## 27. Portal de servicio: alertas, formación, autoservicio y almacén local (13-12-2026, PENDIENTE 76, bloques 5-7)

Procesos lineales (es/en/zh en `frontend/src/pages/bpm/catalogo/textosLineales/`). Detalle:
[portal/PORTAL_SERVICIO.md](portal/PORTAL_SERVICIO.md) y [portal/FORMACION_DEL_PORTAL.md](portal/FORMACION_DEL_PORTAL.md).

| Proceso | Pasos | Responsables |
|---|---|---|
| `portal_security_alert` | redacción o borrador automático (CVE/CERT) → traducción → revisión → aprobación o rechazo por otra persona (motor común, SoD) → publicación (banner, campana, push, integraciones) → acuses «leída» y «medida aplicada» → seguimiento, reenvío y caducidad o retirada → retención de acuses | redacta `portal.alertas.gestionar`; aprueba `portal.alertas.aprobar`; acusan los usuarios del cliente |
| `portal_training_assignment` | contenido y ficheros → aprobación por otra persona y publicación → asignación en 4 niveles o por reglas → avance en el visor y cuestionario → certificado y renovación → recordatorios, informe por cliente y retención | `formacion.gestionar`; responsable de formación del cliente; usuarios del portal |
| `portal_self_service` | petición en el portal → aprobación interna del cliente (otro administrador) → equipo → en curso → hecha (aplica alta o baja) o rechazada → aviso e integraciones | usuarios y administradores del cliente; el equipo con `clientes.gestionar` |
| `local_storage_migration` | aviso de cuota → configurar S3/MinIO → `setup migrar-almacen-s3` (o `--simular`) → copia y verificación SHA-256 → referencias al día → borrado local verificado, informe y auditoría | administración de la plataforma |

## 28. Demo, rendimiento y escala a 20 años (13/14-12-2026, PENDIENTE 74, 78 y 79)

Sin procesos de negocio nuevos ni cambiados. Detalle en [RENDIMIENTO.md](RENDIMIENTO.md),
[propuestas/ESCALA_20_ANIOS.md](propuestas/ESCALA_20_ANIOS.md) e [INVENTARIO_GRC_BPM.md](INVENTARIO_GRC_BPM.md)
§7.21 y §7.27-7.34. Lo que sí cambia en el día a día:

| Qué | Efecto en los procesos | Quién / cuándo |
|---|---|---|
| Archivado de lo terminado (migración 373) | proyectos, tareas, tickets y avisos leídos terminados hace más de `ARCHIVADO_TRAS_ANIOS` años salen de listas y selectores; se ven con el filtro «Archivados»; ningún flujo en marcha se ve afectado (solo lo cerrado) | automático; 0 = desactivado |
| Resumen mensual de imputaciones (371, 375, 376) | el panel y la lista de proyectos leen los meses cerrados del resumen; corregir una imputación de un mes cerrado lo rehace en el mismo guardado | tarea nocturna 02:45 (`resumen_imputaciones_actualizar`) |
| Particiones de `security_events` y `ai_usage_logs` (372) | la retención borra particiones enteras vencidas, respetando el bloqueo legal | dentro de `aplicar_retencion` (02:55) |
| Mantenimiento de la base (374) | reindexado sin bloqueo y aviso de crecimiento en «Estado del sistema» | semanal (`mantenimiento_reindexar`, domingo 04:30 por defecto); superadmin |
| Auditoría inmutable en bases nuevas | el setup instala los disparadores de `audit_logs` si faltan | `setup` (instalación y actualización) |
| Estadísticas de consultas (PENDIENTE 13, 14-12-2026) | el setup activa `pg_stat_statements` en cada arranque; `make consultas-lentas` lee con el rol propietario y tapa los valores; sin cambio en ningún proceso de negocio | `setup` (cada arranque); superadmin a petición |
| Demo de 10 años (74) | `setup demo` siembra datos de todos los módulos; no toca instalaciones reales | a petición |
| Rentabilidad de la cartera y panel de finanzas (14-12-2026) | mismas cifras, con un número fijo de consultas (antes ~6 por proyecto) | a petición |
| Export de imputaciones (14-12-2026) | mismo fichero, ahora con un número fijo de consultas (antes tres por fila) | a petición, desde Exportaciones |

Regla permanente de la herramienta (docs/GUIA_DE_DISENO.md §10 «Nunca ids a la vista»). En este módulo:

- Detalle de instancia: cada subinstancia trae `process_name` y `business_key`; los pasos sin nombre salen como «Paso sin nombre», nunca con su `element_id`.

## 29. Vulnerabilidades: la remediación automática va por versión (16-12-2026, PENDIENTE 81)

Proceso `software_vulnerability_management`, paso «Remediación»: con el ticket automático activado, el trabajo diario abre
**un ticket por producto y versión que hay que actualizar** (antes, uno por hallazgo). Los pasos y los responsables no
cambian: el ticket va al responsable del producto, los hallazgos pasan a «En curso» y se cierran al reevaluar.

| Situación | Qué hace el trabajo diario |
|---|---|
| Versión sin ticket automático abierto | abre uno con la prioridad del hallazgo más grave y enlaza todos |
| Ya hay uno abierto de igual o mayor prioridad | enlaza los nuevos y añade un comentario interno |
| Lo nuevo es más grave que el ticket abierto | abre otro con su prioridad |

El resto del PENDIENTE 81 (Mi departamento, Gantt, reuniones, lecciones, avisos) es rendimiento: ningún proceso cambia.

## 30. Manual de usuario y registro de horas (16-12-2026, PENDIENTE 82)

Ningún proceso cambia de responsables. Lo que se nota en cada uno:

| Proceso | Qué se nota |
|---|---|
| `timesheet_approval` | Las horas sin tarea vuelven a poder registrarse y lo escrito (2,25 h) llega tal cual a la semana que se aprueba. «Facturable» sale como diga el proyecto |
| Oportunidad → proyecto → contrato → horas → factura → cobro | El manual lo cuenta paso a paso y `e2e/test_20_manual_oportunidad_a_cobro.py` lo recorre por la pantalla |
| Ciclo del ticket (portal) | El cliente que responde a un ticket resuelto lo reabre, por el portal o por correo; si lo valora, se cierra |
| `portal_client_approval` y aprobaciones comunes | El rechazo lleva siempre motivo |
| Demanda → cartera, proyecto o cambio | Si el cierre del flujo ya lo crea, «Ejecutar» no está disponible: un expediente, un resultado |
| Evaluación del desempeño | La persona evaluada consulta la suya; las opiniones de compañeros le llegan anónimas |
| Informe ejecutivo del portal | publicado → retirado → borrador otra vez, con el mismo código |
| Cierre de periodos | Cerrar un mes sin terminar pide confirmación |

## 31. Pantallas más rápidas con 10 años de datos (16-12-2026, PENDIENTE 86)

Ningún proceso cambia de pasos, responsables ni avisos. Las alertas de presupuesto (`budget_*`) se calculan con el mismo
criterio, ahora por lotes. Quien aprueba o sigue un presupuesto ve sus cambios en el acto; las horas recién imputadas
pueden tardar hasta un minuto en la lista y están siempre al día en la ficha.

## 32. Todo se abre, se edita y se enlaza (17-12-2026, PENDIENTE 88)

Ningún proceso cambia de responsables. Cambia lo que se puede corregir y hasta cuándo:

| Proceso | Qué cambia |
|---|---|
| Facturación por hito | El hito se edita y se borra en su pantalla. Su importe queda fijo al pedir la aprobación: para cambiarlo, se rechaza antes |
| Contrato y órdenes de trabajo | Cliente, tipo e inicio, solo en borrador. Con órdenes de trabajo no se elimina. Cada orden se edita entera |
| `timesheet_approval` | Quien revisa abre el parte línea a línea y, además de aprobar o rechazar, puede **devolverlo** con una explicación |
| Presupuesto | Datos y partidas se editan en borrador o rechazado. Una campaña abierta admite ampliar el plazo |
| Factura de subcontrata | recibida → aprobada → pagada, ahora con pagos parciales; se puede rechazar y reabrir |
| Informe del proveedor | Quien lo envía lo corrige o lo retira hasta que se revisa |
| Pruebas con el cliente (UAT) | La sesión se edita hasta que el cliente la firma. Una incidencia cerrada se puede reabrir |
| Petición del cliente | La respuesta se corrige mientras el cliente no decida |
| `portal_client_approval` | El cliente lee la solicitud entera antes de firmar y ve después quién firmó |
| Cambio (CAB) | La ficha se lee antes de votar. Las ventanas se crean, editan y borran; con cambios programados, no se borran |
| Evaluación del desempeño | El ciclo se edita hasta cerrarlo. La evaluación 360 se cierra en pantalla |
| Reconocimiento de ingresos | Una obligación se marca como cumplida, con fecha. Cada cierre enseña quién lo hizo y sus notas |
| Auditorías y certificaciones | La auditoría se edita mientras está planificada; hallazgos y acciones, hasta cerrarse o verificarse |
| Cartera | La propuesta se edita en su ficha. Al convertirla se eligen el nombre y el responsable del proyecto |
| Aprobaciones | Nueva pestaña **Historial** con las solicitudes ya resueltas |
| Incidente mayor | activo → resuelto (con explicación obligatoria) → cerrado; se puede reabrir. Lo mueve la administración |
| Problema | Se desvinculan incidentes. Pasarlo a error conocido exige solución temporal y lo publica a la vez; lo que se corrige después pasa también al error conocido. Lo ve toda la empresa |
| Cambio del Service Desk | Se cancela con confirmación; no se borra |
| Tiempo en tickets | Lo corrige su autor o la administración hasta que pasa a los partes |
| Duplicados de la CMDB | Administración los fusiona; el duplicado queda retirado. No se deshace |
| Formación de clientes | El plazo de una asignación obligatoria se cambia, también para quien no la ha terminado |

## 33. Importación desde Excel (21-12-2026, PENDIENTE 98 y 99)

Proceso nuevo para dar de alta en bloque clientes y contactos, personas, proyectos y tareas, activos de la CMDB y, desde el
99, las imputaciones de horas y los gastos propios
(docs/IMPORTAR_DESDE_EXCEL.md). No es un flujo del motor BPMN: es un asistente de tres pasos sobre las altas de
siempre, que siguen siendo las que disparan sus procesos (alta de persona con su kit de ALM, proyecto con su equipo y
canal, tarea con el planificador).

| Paso | Quién | Qué pasa |
|---|---|---|
| 1. Plantilla | Quien puede dar de alta esa ficha (`clientes.dirigir`, `personas.administrar`, `proyectos.dirigir`, `cmdb.gestionar`; imputaciones con sesión y gastos con `gastos.trabajar`, solo propias) | Descarga el .xlsx en su idioma, con una fila de ejemplo y la hoja de valores admitidos |
| 2. Vista previa | El mismo | Sube el Excel; cada fila sale nueva, repetida (ya existe: no se duplica) o con errores (columna y motivo). No se guarda nada |
| 3. Confirmar | El mismo | Sin errores, se dan de alta las filas nuevas en una transacción: todas o ninguna. Si una falla, se dice su fila y no queda nada |

- Sin aprobaciones propias: lo que exigiría aprobación al darlo de alta a mano la exige igual (no hay atajos).
- Rastro: un `CREATE` por alta (origen «importacion», con su fila) y un `IMPORT` con el resumen, en la cadena de auditoría.
- El fichero no se guarda (RGPD); los límites de filas y tamaño son `IMPORTAR_MAX_FILAS` e `IMPORTAR_MAX_MB`.
- Los gastos importados entran en **borrador**: el proceso de gasto (políticas, envío, aprobación) empieza cuando la
  persona los envía, igual que uno hecho a mano. Las imputaciones siguen el de siempre (hoja semanal y aprobación).
- Cada confirmación (y cada rechazo por errores) queda en el historial de importaciones (`import_jobs`), visible en
  Configuración › Importar datos, que es además el lanzador de los seis tipos. La importación CSV antigua se retiró
  (PENDIENTE 99).
