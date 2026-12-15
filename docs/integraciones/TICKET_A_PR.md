# Del ticket al PR: agente de código que propone el arreglo como pull request

23-11-2026 · migración `203_ticket_a_pr` · módulo **opcional por empresa, apagado por defecto**. GitLab completo y
repositorios grandes: 09-12-2026, PENDIENTE 45, migración `300_ticket_a_pr_gitlab_y_repos_grandes` (§13). Detrás de un
proxy con inspección TLS: PENDIENTE 44 (§14). Anfitrión Docker dedicado y aislado: PENDIENTE 46 (§15). Sin migración.

Desde un ticket, un bug o una tarea, una persona con la capacidad adecuada lanza un agente de código contra el repositorio del cliente. El agente propone qué va a cambiar (plan de solo lectura), una persona lo aprueba, el agente aplica el cambio en un contenedor aislado, contecflow comprueba el diff y abre un pull request (GitHub) o un merge request (GitLab). El PR va unido a un cambio ITSM que pasa por el CAB: **el merge solo se habilita cuando el cambio está aprobado y lo hace siempre una persona. contecflow nunca fusiona.**

Referencia técnica: [OpenCode](https://opencode.ai) (licencia MIT), en su imagen Docker `ghcr.io/anomalyco/opencode:<versión>` y en modo no interactivo (`opencode run`). El código no depende de OpenCode: hay una interfaz propia, el «motor de agente de código», y OpenCode es el primer motor.

## 1. Flujo

```
Ticket / tarea ──► «Proponer arreglo con IA»  (ticket_pr.lanzar; módulo activo; repositorio del proyecto)
   │  repositorio + rama base + instrucción (generada del ticket con los datos personales ocultos; editable)
   ▼
PLAN    contenedor aislado, espacio de trabajo de SOLO LECTURA, permisos del agente: ni editar ni shell ni red
   │  plan + «FICHEROS:»  ──► una persona aprueba o rechaza (ticket_pr.aprobar_plan)
   ▼
BUILD   contenedor aislado, desde el MISMO commit (base_sha) que el plan
   │  diff comprobado: ficheros protegidos, secretos, enlaces, binarios, tamaño  ──► si falla: «Bloqueado»
   │  [tests del repositorio en otro contenedor, si la empresa lo pide]          ──► si fallan: «Bloqueado»
   ▼
PR      rama nueva contecflow/<ticket>-<id> creada por API (commit con los cambios) + PR/MR
   │  estado `contecflow/cab` = pending (GitLab: además «Draft:»)
   ▼
CAMBIO  cambio ITSM normal (o estándar si encaja en un modelo del catálogo) pedido por quien lanzó, enlazado
   │  al ticket y con el enlace al PR  ──► CAB (quien lanzó no vota el suyo)
   ▼
CAB aprueba → `contecflow/cab` = success (y GitLab quita «Draft:»)   ·   CAB rechaza/cancela → failure
   ▼
Una PERSONA fusiona en GitHub/GitLab. El estado del PR (fusionado/cerrado) vuelve a la ejecución.
```

Todo queda en el ticket o la tarea (panel «Del ticket al PR»): cada ejecución con su estado, la instrucción y el plan, quién lo decidió y cuándo, el motivo de un bloqueo o fallo, el resumen del diff, los tests, el PR y su estado de merge, el cambio y su estado, las horas del agente, los tokens y el coste de IA, y el log del contenedor (con los datos personales ocultos).

Estados de una ejecución: `queued_plan` → `planning` → `awaiting_approval` → (`rejected`) → `queued_build` → `building` → (`blocked` | `failed`) → `awaiting_cab` → `cab_approved` → `merged`; además `cab_rejected`, `closed` y `cancelled`.

## 2. Diseño

| Pieza | Fichero | Qué hace |
|---|---|---|
| Modelo | `app/models/ticket_a_pr.py` | `ticket_pr_repos` (repositorios permitidos por proyecto) y `ticket_pr_runs` (ejecuciones) |
| Configuración | `app/services/ticket_a_pr/config.py` | Encendido (módulo `ticket_pr` de la gobernanza de IA), ajustes de la empresa (`app_settings` `ticket_pr.config`) sobre los `TICKET_PR_*`, credenciales cifradas (proveedor `ticket_pr` del almacén de integraciones) |
| Motor | `app/services/ticket_a_pr/motor.py` | Interfaz `MotorDeAgente` (`planificar`, `construir`, `ejecutar_tests`), registro `MOTORES` y `MotorSimulado` (tests) |
| OpenCode | `app/services/ticket_a_pr/opencode.py` | Primer motor: configuración y permisos de OpenCode, variables del modelo, lectura de eventos (texto, tokens, coste) |
| Aislamiento | `app/services/ticket_a_pr/sandbox.py` | Contenedor efímero por fase, red interna con proxy de salida con lista blanca, límites y limpieza |
| Git | `app/services/ticket_a_pr/git_clientes.py` | Interfaz única de proveedor `ClienteGit` (petición con código de error, descarga por estrategia, CI del commit, comentarios); GitHub App (token de instalación de alcance mínimo) y GitLab (token de proyecto, gitlab.com o autoalojado) solo ponen sus rutas y cabeceras; `ClienteGitSimulado` (tests) |
| Clonado | `app/services/ticket_a_pr/clonado.py` | Clonado parcial común a los proveedores para repositorios grandes (`--filter=blob:none`, sparse), con tamaño y tiempo máximos (§13) |
| Diff | `app/services/ticket_a_pr/diff.py` | Árboles en memoria desde tar, ignorados, comparación, ficheros protegidos, detector de secretos, límites |
| Instrucción | `app/services/ticket_a_pr/instruccion.py` | Instrucción desde el ticket con los datos personales ocultos; plantillas |
| Flujo | `app/services/ticket_a_pr/servicio.py` | Lanzar, PLAN, aprobación, BUILD, PR, cambio, CAB, sincronización, cancelación, límites, coste, auditoría |
| Prueba | `app/services/ticket_a_pr/prueba.py` | Prueba de conexión real con `verificado` |
| API | `app/api/v1/endpoints/ticket_a_pr.py` | `/api/v1/ticket-pr/...` |
| Pantalla | `frontend/src/components/ticket-a-pr/` | `PanelTicketAPr` (ticket y tarea) y `ConfigTicketAPr` (`/settings/ticket-a-pr`) |

Decisión importante: **el código se baja y el PR se abre desde el servidor, por la API de GitHub/GitLab**, no desde el contenedor. El agente recibe el árbol de ficheros (sin `.git`) y devuelve el árbol cambiado; contecflow calcula el diff, lo comprueba y crea la rama con un commit por API. Así el contenedor **nunca ve una credencial de Git**, no necesita salida al host Git y no puede empujar a ninguna rama.

Las fases PLAN y BUILD corren en el worker (Celery, `segundo_plano.encolar`; en la lista blanca `FUNCIONES_ENCOLABLES`). Sin cola (sin Redis) corren dentro de la petición, como el resto de trabajos encolables. Un trabajo periódico (`app.worker.ticket_pr_sincronizar`, cada 5 min) lleva el estado del cambio al PR y pasa a fallo las ejecuciones colgadas más de 5 h.

## 3. Aislamiento y seguridad

OpenCode ejecuta órdenes de shell con todos los permisos de quien lo arranca y su análisis de órdenes es aproximado; el código del repositorio del cliente tampoco es de fiar (los tests lo ejecutan). Por eso:

- **Un contenedor efímero por fase** (plan, build, tests), destruido siempre al terminar (`docker rm -f`, red y volumen borrados en `finally`).
- **Anfitrión dedicado** (§15): en producción todo esto ocurre en un demonio Docker aparte (`TICKET_PR_DOCKER_HOST`, TLS mutuo), fuera de la red de la aplicación; el worker y la API no reciben el socket de Docker.
- **Sin red interna**: red Docker `--internal` propia. La única salida es un proxy squid en otro contenedor (`TICKET_PR_EGRESS_PROXY_IMAGE`; sin privilegios: usuario `proxy`, sin capacidades, raíz de solo lectura; red de salida `TICKET_PR_EGRESS_NETWORK`) que **no conecta con redes privadas** aunque el nombre esté permitido (salvo `OUTBOUND_PRIVATE_HOSTS_ALLOWED`) y solo acepta `CONNECT` a la **lista blanca**: el host de la API del modelo configurado, los que el motor necesita al arrancar (`TICKET_PR_ENGINE_EGRESS_HOSTS`, vacío por defecto: §11.2) y los que añada la empresa (registros de paquetes). El host Git no está en la lista (no hace falta). Los tests, sin el host del modelo.
- **Sin secretos de la plataforma**: no se monta nada del host. El espacio de trabajo es un volumen propio que se rellena por la entrada estándar (tar) con un contenedor auxiliar sin red, y se vacía por la salida estándar. La clave del modelo va en un `--env-file` temporal (0600) que se borra en cuanto se crea el contenedor. Los ficheros `.env`, claves y certificados del repositorio **no se copian** al contenedor.
- **Usuario sin privilegios** (1000:1000), `--cap-drop ALL`, `no-new-privileges`, **raíz de solo lectura** (`--read-only`, `/tmp` y `HOME` en tmpfs); en PLAN, además, el espacio de trabajo es de solo lectura.
- **Límites** de CPU, memoria (sin swap), procesos y tiempo (al pasarlo, `docker kill`): `TICKET_PR_CPUS`, `TICKET_PR_MEMORY_MB`, `TICKET_PR_PIDS_LIMIT`, `TICKET_PR_PLAN_TIMEOUT_MIN`, `TICKET_PR_BUILD_TIMEOUT_MIN` (la empresa puede ajustarlos dentro de rangos).
- **Permisos del agente** (OpenCode `permission`): denegar por defecto. PLAN: `edit` y `bash` denegados. BUILD: `edit` permitido; `bash` denegado salvo las órdenes que liste la empresa; siempre denegados `webfetch`, `websearch`, `external_directory` y leer `.env`, claves y certificados. Nada en «ask».
- **Credenciales Git temporales y de alcance mínimo**: GitHub App con un **token de instalación por ejecución (1 h), limitado a ese repositorio** y a `contents: write`, `pull_requests: write`, `statuses: write`. GitLab: token de proyecto (Developer, `api`). contecflow solo crea ramas nuevas `contecflow/...` (si ya existe, falla) y nunca escribe en la rama base. **La rama protegida la protege el proveedor**: hay que configurar sus reglas (ver §6).
- **Comprobación del diff antes de abrir el PR** (`diff.comprobar`), en este orden: enlaces simbólicos o rutas raras creadas por el agente, sin cambios, nº de ficheros, **ficheros protegidos** (de fábrica: CI de GitHub/GitLab/Circle/Jenkins/Azure/Bitbucket/Travis/Drone/Buildkite, `CODEOWNERS`, `.env*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, `id_rsa*`, `**/secrets/**`, `*.tfvars`, `.npmrc`, `.pypirc`, `.netrc`, `.git/**`, `.gitmodules`; más los de la empresa), binarios, tamaño del diff y **secretos añadidos** (detector simple: claves privadas, AWS, GitHub, GitLab, Slack, Google, Stripe, Anthropic, OpenAI, claves de contecflow, JWT, credenciales en URL, asignaciones `password = "..."` y **la propia clave del modelo**). Los artefactos (`node_modules`, `__pycache__`, `dist`, lo del `.gitignore`…) nuevos no cuentan.
- **Límites por empresa y día** (UTC): ejecuciones (`TICKET_PR_MAX_RUNS_PER_DAY`), coste (`TICKET_PR_MAX_COST_PER_DAY_USD`), a la vez (`TICKET_PR_MAX_CONCURRENT`) y el tope diario de IA de la empresa (`AI_DAILY_BUDGET_USD`).
- **Sin Docker no se ejecuta nada en el host**: lanzar y aprobar responden 409 `ticket_pr_docker_no_disponible`, y el propio `sandbox.ejecutar` se niega.
- **Versión del motor fijada**: sin versión o con `latest`, 409 `ticket_pr_version_sin_fijar`.
- **Solo el proveedor de IA de la propia empresa** (15-12-2026, revisión multitenant): la clave del modelo entra en el contenedor, cuya imagen y salidas extra elige la empresa; un proveedor global o el del `.env` es de todas las empresas, así que se rechaza al lanzar con 409 `ticket_pr_modelo_compartido` (y la prueba de conexión no da el modelo por bueno) salvo que la plataforma ponga `TICKET_PR_ALLOW_SHARED_AI_PROVIDER=true` (instalaciones de un solo cliente). El resto del aislamiento por empresa (rutas por id, repositorios, credenciales Git sin respaldo global, segundo plano con la empresa fijada, nombres aleatorios por ejecución en el sandbox) se revisó el mismo día sin hallazgos; test `test_aislamiento_por_empresa` ampliado a log, cancelar, sincronizar y repositorios.
- **Red de salida por ejecución** (15-12-2026): con `TICKET_PR_EGRESS_NETWORK` en `bridge` (por defecto) o vacía, el proxy de cada ejecución sale por su propia red (`cf-tpr-out-…`, borrada al terminar), no por una común con los de otras empresas. Una red con nombre (p. ej. la que llega al proxy corporativo) se respeta. La prueba de conexión enseña a la empresa sus ejecuciones activas, no los agentes de todas en el anfitrión común. Comprobado en Docker: sale al host permitido, fuera de la lista 403, y la red se borra.
- Las credenciales delegadas (claves de API, tokens OAuth) **no abren** `/api/v1/ticket-pr/` (`RUTAS_VEDADAS`): hace falta una sesión de una persona.

## 4. Permisos (capacidades literales)

| Capacidad | Roles por defecto | Qué abre |
|---|---|---|
| `ticket_pr.ver` | internos | Panel del ticket o tarea (solo de orígenes que ya ve), ejecución y log |
| `ticket_pr.lanzar` | admin, pm, team_lead | Proponer la instrucción, lanzar, cancelar, sincronizar con el CAB |
| `ticket_pr.aprobar_plan` | admin, pm, team_lead | Aprobar o rechazar el plan |
| `ticket_pr.config` | admin | Configuración, repositorios, prueba de conexión, coste por proyecto |

La visibilidad del origen manda: una ejecución se ve si se ve su ticket (`scope_ticket_query`) o su tarea (proyectos visibles); fuera, 404. Todo va acotado por empresa (TenantSession, RLS y filtros explícitos). La empresa puede exigir que el plan lo apruebe **otra persona** (`plan_requires_other_person`). En el CAB la segregación ya está: el cambio lo pide quien lanzó y el CAB no le deja votar el suyo.

## 5. Configuración (`/settings/ticket-a-pr`, capacidad `ticket_pr.config`)

- **Módulo**: encender o apagar (módulo `ticket_pr` de *Gobernanza IA → Módulos*; sin fila, apagado). Uso de hoy.
- **Motor y modelo**: motor (`opencode`), imagen y **versión fijada** (o `sha256:…`); proveedor de IA (el de la empresa por defecto o uno elegido) y modelo (vacío: el del proveedor).
- **Credenciales Git** (cifradas; se escriben, nunca se leen): `github_app_id`, `github_installation_id`, `github_private_key`, `github_api_url`, `gitlab_base_url` (gitlab.com o la instancia autoalojada, también bajo una subruta: `https://git.empresa.com/gitlab`), `gitlab_token` (`PUT /settings/integrations/ticket_pr/{campo}`, auditado en `settings_audit`). Sin respaldo global: cada empresa las suyas. Una instancia en la red interna se declara en `OUTBOUND_PRIVATE_HOSTS_ALLOWED` (guardia de salidas).
- **Repositorios permitidos por proyecto**: proveedor, `owner/repo` (o ruta del proyecto de GitLab, `grupo/subgrupo/proyecto`), rama base por defecto, orden de tests y, para los grandes, **descarga** (`archive` o `partial_clone`; vacío: la de la empresa) y **rutas** del clonado parcial (§13).
- **Seguridad**: ficheros protegidos adicionales, salida extra (hosts), órdenes de shell permitidas, ejecutar tests y bloquear si fallan, plan por otra persona, tipo de cambio (`normal` o `standard_if_fits` con el id del modelo del catálogo).
- **Descarga del código** de la empresa (`download_mode`: `archive` por defecto, o `partial_clone`) y su tiempo máximo (`limits.clone_timeout_s`, 10–3600 s).
- **Límites** (en rangos) y **plantillas de instrucción** (marcadores `{repo}`, `{rama}`, `{tipo}`, `{codigo}`, `{titulo}`, `{descripcion}`; en build, `{instruccion}` y `{plan}`).
- **Prueba de conexión** y **coste por proyecto** (30 días).

Valores de la plataforma (`.env`, README «Runtime settings»): `TICKET_PR_ENGINE_IMAGE`, `TICKET_PR_ENGINE_VERSION`, `TICKET_PR_ENGINE_EGRESS_HOSTS`, `TICKET_PR_EGRESS_PROXY_IMAGE`, `TICKET_PR_HELPER_IMAGE`, `TICKET_PR_DOCKER_BIN`, `TICKET_PR_CPUS`, `TICKET_PR_MEMORY_MB`, `TICKET_PR_PIDS_LIMIT`, `TICKET_PR_PLAN_TIMEOUT_MIN`, `TICKET_PR_BUILD_TIMEOUT_MIN`, `TICKET_PR_MAX_RUNS_PER_DAY`, `TICKET_PR_MAX_COST_PER_DAY_USD`, `TICKET_PR_MAX_CONCURRENT`, `TICKET_PR_MAX_REPO_MB`, `TICKET_PR_MAX_CHANGED_FILES`, `TICKET_PR_MAX_DIFF_KB`, `TICKET_PR_DOWNLOAD_MODE`, `TICKET_PR_CLONE_TIMEOUT_S`.

## 6. Preparar GitHub o GitLab (lo hace el cliente)

**GitHub**

1. Crear una GitHub App de la organización con permisos de repositorio **Contents: Read & write**, **Pull requests: Read & write**, **Commit statuses: Read & write** (nada más) y sin webhook.
2. Instalarla **solo** en los repositorios que se van a permitir. Copiar el App ID, el Installation ID y generar la clave privada (PEM).
3. En la rama base (p. ej. `main`), una regla de protección: **Require status checks to pass → `contecflow/cab`**, **Require a pull request before merging** (con revisión), sin permitir a la App saltárselas. Así el merge solo se habilita cuando el CAB aprueba.

**GitLab**

1. Token de acceso de proyecto con rol **Developer** y alcance `api` (caducidad corta).
2. Rama base protegida: *Allowed to push: No one* (o Maintainers), *Allowed to merge: Maintainers*.
3. En *Settings → Merge requests*: **Pipelines must succeed**. contecflow publica el estado `contecflow/cab` como estado de commit (GitLab lo muestra como una pipeline externa) y abre el MR como «Draft:», que GitLab no deja fusionar hasta que contecflow lo quita al aprobarse el cambio. **Comprobado el 09-12-2026 contra GitLab CE 17.11.7** (`tests/docker/test_ticket_a_pr_gitlab_docker.py`): con el borrador y `contecflow/cab` pendiente, ni root puede fusionar; con `success` y sin borrador, sí.
4. Opcional, para que el MR fusionado o cerrado y la CI lleguen al momento (sin webhook, la sincronización periódica cada 5 min): *Settings → Webhooks* con la dirección de la empresa `/api/v1/git/webhooks/gitlab/{empresa}`, el **secreto de la empresa** (*Credenciales → Inbound webhooks → `gitlab_secret`*, el mismo de la integración Git) y los eventos **Merge request** y **Pipeline**. En GitHub, `/api/v1/git/webhooks/github/{empresa}` con los eventos *Pull requests* y *Statuses*.

## 7. GRC

- **Auditoría** (`audit_log`, recurso `ticket_pr_run`, canal `ticket_pr`, con empresa, origen, proyecto y repositorio): `TICKET_PR_LAUNCH`, `TICKET_PR_PLAN_APPROVE`, `TICKET_PR_PLAN_REJECT`, `TICKET_PR_BLOCKED`, `TICKET_PR_FAILED`, `TICKET_PR_PR_OPENED`, `TICKET_PR_CHANGE_LINKED`, `TICKET_PR_CAB_SYNC`, `TICKET_PR_CANCEL`. Configuración: `UPDATE ticket_pr_config`, `UPDATE ticket_pr_module`, `CREATE/UPDATE/DELETE ticket_pr_repo`; credenciales en `settings_audit` (hash del cifrado).
- **Retención y bloqueo legal**: tipo `ticket_pr_runs` (`app/db/bloqueo_legal.py`): cuenta desde que la ejecución termina, solo las terminadas; se bloquea por ejecución, por quien la lanzó, por ticket, tarea o proyecto. El log del contenedor vive en la propia ejecución (`log_redacted`), así que se retiene y se bloquea con ella.
- **Datos personales**: la instrucción solo usa título, descripción, tipo y código del origen (nunca solicitante, correo, teléfono, cliente ni comentarios) y pasa por el detector de la gobernanza de IA (`redact_pii`) y la redacción de las políticas de la empresa; lo que se edita a mano se vuelve a ocultar al lanzar. El plan, el razonamiento y el log se ocultan antes de guardarse; la clave del modelo se borra del log. La descripción del PR (que sale de la plataforma) no lleva nombres de personas. Las referencias a personas (`launched_by`…) se quedan en nulo si la persona se suprime.
- **Segregación**: quien lanza no vota su cambio en el CAB (lo garantiza el CAB); opcionalmente, tampoco aprueba su plan.
- **BPM**: proceso `ticket_to_pr` («Del ticket al PR (agente de código)», con diagrama propio y salidas de rechazo del plan, bloqueo, cancelación y rechazo del CAB; responsable técnico del proyecto; enlace a `/settings/ticket-a-pr`) en el catálogo de `/bpm` ([docs/BPM.md](../BPM.md) §10, 30-11-2026).
- **Coste de IA**: cada fase apunta tokens y coste en `ai_usage_logs` (módulo `ticket_pr`, cuenta para el tope diario de la empresa) y en la ejecución, que lleva `project_id`: **coste imputado al proyecto** (`GET /ticket-pr/costes`). Las horas del agente son el tiempo de contenedor (`agent_seconds`).

## 8. Qué NO hace

- **No fusiona nunca.** Ni con el CAB aprobado: lo hace una persona en GitHub/GitLab.
- No escribe en la rama base ni reescribe ramas: solo crea `contecflow/<ticket>-<id>` nuevas.
- No ejecuta nada en el host: sin Docker, no hay agente.
- No toca la CI, los secretos ni los ficheros protegidos: si el agente lo intenta, el PR no se abre.
- No da al agente credenciales de Git ni acceso a la red interna o de la plataforma.
- No manda al modelo datos personales del ticket (lo que el detector reconoce; ver riesgos).
- No funciona con credenciales delegadas (API keys, tokens OAuth).
- No cancela un contenedor que ya está corriendo: la cancelación marca la ejecución y su resultado se descarta al terminar la fase (o al agotar su tiempo).

## 9. Riesgos y controles

| Riesgo | Control | Riesgo que queda |
|---|---|---|
| El agente ejecuta órdenes peligrosas | Contenedor efímero, sin privilegios, raíz de solo lectura, sin red salvo lista blanca; shell denegado por defecto | Fallos del aislamiento de Docker (núcleo compartido). Para más aislamiento: runtime gVisor/Kata (`--runtime`), por verificar |
| Exfiltración de código o de la clave del modelo | Solo sale a la API del modelo y a los hosts permitidos; el log oculta la clave | El agente podría mandar código al proveedor del modelo (es su función) o a un registro de paquetes permitido. Usar una clave dedicada con tope de gasto |
| Prompt injection desde el repositorio o el ticket | Plan revisado por una persona; diff comprobado; PR revisado y CAB | Un cambio malicioso sutil que pase la revisión humana |
| Secretos en el PR | Detector de patrones + clave del modelo + ficheros protegidos | Secretos con formatos no conocidos |
| Tocar CI o despliegue | Ficheros protegidos (de fábrica y de la empresa) | Configuraciones de despliegue en rutas no protegidas: añadirlas en Configuración |
| Merge sin CAB | Estado `contecflow/cab` + reglas de la rama en el proveedor; Draft en GitLab | Si el cliente no configura la protección de rama, el estado no bloquea |
| Coste descontrolado | Límites diarios de ejecuciones y coste, concurrencia, tope de IA de la empresa, tiempo máximo | El coste de una fase en curso se apunta al terminar |
| Datos personales al modelo | Solo título y descripción, detector + políticas, re-ocultado | Lo que el detector no reconoce (nombres en texto libre, p. ej.) |
| Imagen manipulada | Versión fijada (mejor digest `sha256:`) | La confianza en el registro de la imagen |

## 10. Prueba de conexión (`POST /ticket-pr/prueba` o Configuración → Probar)

Real, sin lanzar ningún agente: `docker` (el demonio responde), `imagen_motor`, `imagen_proxy`, `imagen_ayudante` (`docker pull` de las imágenes fijadas), `git` (credencial válida y, si hay un repositorio permitido de ese proveedor, acceso a él: en GitHub un token de instalación limitado a ese repositorio), `modelo` (el proveedor de IA responde con su clave). Cada una `true`, `false` o `null` (no aplica). `verificado`: `credencial_y_uso` si todo pasa y se ha probado un repositorio; `credencial` si Git y el modelo pasan pero falta Docker o un repositorio; `nada` si no. También responde a `POST /settings/integrations/ticket_pr/test` (ver `docs/integraciones/pruebas_de_conexion.md`).

## 11. Lo que queda por verificar con Docker, credenciales Git y un modelo reales

Aquí no hay Docker arrancado, ni credenciales Git, ni modelo: el flujo está probado con `MotorSimulado` y `ClienteGitSimulado`, y las órdenes de Docker y la configuración de OpenCode con tests puros. Queda por confirmar:

1. **OpenCode** en la versión que se fije: que `opencode run --agent plan|build --format json --model <p>/<m> "<instrucción>"` funciona dentro de la imagen como `ENTRYPOINT`; que lee `OPENCODE_CONFIG_CONTENT`; los nombres exactos de las claves de `permission` (`edit`, `bash`, `webfetch`, `websearch`, `external_directory`, `doom_loop`, `read`) y que «deny» corta de verdad; la forma de los eventos JSON (texto final, `tokens`, `cost`); y qué hosts necesita al arrancar (por defecto `models.dev` y `registry.npmjs.org`, `TICKET_PR_ENGINE_EGRESS_HOSTS`). — **verificado el 14-12-2026 con la imagen real 1.2.10 (§11.2)**: todo eso funciona y no necesita ningún host al arrancar.
2. ~~**Docker**~~ — **verificado el 09-12-2026** (§14 y §15). Encontrado y corregido: con `--cap-add SETUID/SETGID` squid moría al bajar a `proxy` («Cannot open '/dev/stdout'»): ahora arranca ya como `proxy`, sin capacidades. Texto original: que el proxy squid (`TICKET_PR_EGRESS_PROXY_IMAGE`, `ubuntu/squid:6.6-24.04_beta`) arranca con `--cap-drop ALL` + `SETUID/SETGID`, `pid_filename none` y la configuración por variable; que el agente sale solo por él (`HTTPS_PROXY`) y que todo lo demás falla; que el contenedor auxiliar (`busybox:1.36.1`) rellena y vacía el volumen; que el usuario 1000 puede escribir en `/workspace` y que la imagen del motor arranca con `--read-only` y `HOME` en tmpfs; la limpieza en todos los caminos (también con el worker caído: contenedores con la etiqueta `contecflow.ticket_pr=1`).
3. **GitHub**: token de instalación con `repositories` + `permissions`; descarga del `tarball` (redirección a `codeload.github.com`, validada por el guardia SSRF); blobs/árbol/commit/ref; PR; estado `contecflow/cab`; que la regla de la rama bloquea el merge hasta `success`. Para GitHub Enterprise, `github_api_url`.
4. **GitLab**: ~~`repository/archive.tar.gz?sha=`, API de commits con `start_sha` y `execute_filemode`, MR «Draft:», `statuses` con `name`, y que «Pipelines must succeed» + Draft bloquean el merge; `personal_access_tokens/self` con un token de proyecto en la prueba~~ — **verificado el 09-12-2026 contra GitLab CE 17.11.7 en Docker** (§13). Queda gitlab.com (misma API v4) con un token de proyecto real.
5. **Modelo**: proveedores Anthropic, OpenAI, Google, DeepSeek, Groq, Mistral (nativos en OpenCode) y Azure/Ollama como compatibles con OpenAI (`@ai-sdk/openai-compatible`, que viene dentro de la imagen: §11.2); Ollama local necesita su host en `OUTBOUND_PRIVATE_HOSTS_ALLOWED` y en la lista blanca.
6. **Rendimiento**: repositorios grandes medidos (§13: clonado parcial); quedan los tiempos y la memoria reales del agente y de los tests del repositorio.

### 11.1 Prueba real del 02-12-2026 (contecnova/contecflow-PSA, Gemini, OpenCode 1.2.10)

- **Funciona**: GitHub App (`contecflow-ticket-pr-contecnova`, permisos mínimos, instalada solo en el repositorio;
  «Aplicación de GitHub e instalación válidas»), alta del repositorio permitido, `lanzar`, contenedores efímeros del
  agente con OpenCode 1.2.10 y la comprobación del diff (sin cambios → `blocked`/`ticket_pr_sin_cambios`, sin PR).
- **No llegó al PR**: el equipo de pruebas está detrás de un proxy que inspecciona TLS y OpenCode (binario Bun) no
  confía en su CA: `self signed certificate in certificate chain`; no la toma ni de `NODE_EXTRA_CA_CERTS` ni de
  `SSL_CERT_FILE`. Fuera de un proxy así (servidor o red sin inspección) no aplica. Pendiente: repetir desde una red
  sin inspección, pedir a sistemas que excluya el host del modelo, o imagen propia del motor con la CA en el almacén
  del sistema.
- **Fallo encontrado y corregido el mismo día**: si el motor fallaba en PLAN (OpenCode sale con 0 y lo dice con un
  evento `"type":"error"`), la ejecución pasaba a `awaiting_approval` con el plan vacío. Ahora el evento de error
  da `ticket_pr_motor_error` («El agente de código ha fallado: …») y un plan vacío, `ticket_pr_plan_vacio`.
- **Producción (decisión del usuario 02-12-2026)**: el worker NO recibe el socket de Docker; los agentes van a un
  **host Docker dedicado** por TCP+TLS. **Hecho el 09-12-2026 (PENDIENTE 46, §15).**
- **Proxy con inspección TLS**: resuelto sin depender de cómo trate Bun las CAs: el agente recibe un almacén de confianza
  completo (`TICKET_PR_EXTRA_CA_FILE`) y, sin él, la ejecución falla con un código claro. Probado de punta a punta con
  mitmproxy el 09-12-2026 (PENDIENTE 44, §14); **confirmado el 14-12-2026 con la imagen real de OpenCode 1.2.10**
  (§11.2): su Bun usa el almacén montado.

### 11.2 Imagen real de OpenCode sin red (14-12-2026, OpenCode 1.2.10, PENDIENTE 44)

Comprobación corta, sin GitLab ni modelo real: la imagen oficial en una red Docker `--internal` (sin salida), con el
entorno exacto que genera `opencode.entorno()` y un modelo mínimo compatible con OpenAI (con streaming) en la misma red.

- **Funciona**: lee `OPENCODE_CONFIG_CONTENT`; las claves de `permission` (`edit`, `bash`, `webfetch`, `websearch`,
  `external_directory`, `doom_loop`, `read`) se aplican y van **después** de las de serie, así que mandan; llama al
  modelo en streaming; `--format json` da `step_start`/`text`/`step_finish` con `tokens` y `cost`, y `leer_eventos`
  saca texto, tokens y coste. Sin modelo alcanzable sale con 0 y un evento `error`, que `leer_eventos` recoge.
- **Proveedores**: Anthropic, OpenAI, Google, DeepSeek, Groq, Mistral y el compatible con OpenAI (Azure, Ollama, el
  resto) usan paquetes **que vienen dentro de la imagen**: no descarga ninguno de npm (antes se suponía que sí, §11.5).
- **Encontrado y corregido** (`ENTORNO_FIJO` en `app/services/ticket_a_pr/opencode.py`, siempre):
  - **Configuración del repositorio**: OpenCode cargaba el `opencode.json` del repositorio que trabaja. Uno con
    `"plugin": ["paquete"]` hacía que instalara ese paquete de npm (`@latest`) y lo ejecutara dentro del contenedor,
    junto a la clave del modelo; la lista blanca por defecto permitía `registry.npmjs.org`. Ahora
    `OPENCODE_DISABLE_PROJECT_CONFIG=1`: probado con el mismo `opencode.json`, no lo carga ni instala nada.
  - **Descargas al arrancar** que no hacen falta: la lista de `models.dev`, un complemento de serie de npm, servidores
    de lenguaje y la autoactualización (`OPENCODE_DISABLE_DEFAULT_PLUGINS`, `_MODELS_FETCH`, `_LSP_DOWNLOAD`,
    `_AUTOUPDATE`). Sin red, el arranque pasaba de 31 s a 8 s.
  - `TICKET_PR_ENGINE_EGRESS_HOSTS` por defecto **vacío** (antes `models.dev,registry.npmjs.org`): el único destino
    obligatorio es el host del modelo. Si una empresa añade un registro de paquetes para sus tests, la configuración
    del repositorio sigue apagada.
- **Proxy con inspección TLS, con la imagen real** (mismo día): `sandbox.ejecutar` de contecflow (usuario 1000, raíz de
  solo lectura, squid con la lista blanca, proxy superior mitmproxy con su CA, modelo HTTPS detrás). Con
  `TICKET_PR_EXTRA_CA_FILE` el agente **confía en la CA montada** y llega al modelo (mitmproxy ve el `POST` descifrado;
  respuesta, tokens y coste leídos). Sin ella, OpenCode solo dice «unable to verify the first certificate», texto que
  no estaba entre las señales de `es_fallo_de_confianza_tls`: el paso acababa en «error del motor» genérico en vez de
  `ticket_pr_tls_no_confiable`. **Corregido** (`app/core/outbound_url.py`, con su caso en el test del detector) y
  repetido: ahora se clasifica bien.
- **Queda** (opcional, no hecho): el recorrido con un modelo y un GitLab reales (nivel 2).

## 12. Tests

`tests/test_ticket_a_pr_gitlab.py` (PENDIENTE 45; doble HTTP de la API v4 de GitLab y repositorios git generados):
cliente GitLab contra la API (MR en borrador, estado, CI, notas, instancia autoalojada bajo subruta, errores con su
código), flujo completo con GitLab, misma interfaz en GitHub, webhooks con el secreto de la empresa (y otra empresa sin
tocar), configuración de descarga validada y auditada, clonado parcial medido con tamaño, tiempo y protocolo, y la
migración 300 ida y vuelta. `tests/docker/test_ticket_a_pr_gitlab_docker.py` (marcados `docker`): contra GitLab CE real.

`tests/test_ticket_a_pr_proxy_y_anfitrion.py` (PENDIENTE 44 y 46, sin Docker): proxy del entorno en el cliente
vigilado, `ticket_pr_tls_no_confiable` (Git, clonado, agente), squid (proxy superior, redes privadas, sin privilegios),
almacén de confianza en volumen de solo lectura, anfitrión dedicado (entorno, exigido, salud, limpieza de restos) y la
prueba de conexión con el anfitrión. Con Docker: `tests/docker/test_ticket_a_pr_proxy_tls_docker.py` (§14) y
`tests/docker/test_anfitrion_agentes_docker.py` (§15).

`tests/test_ticket_a_pr.py` (sin Docker, Git ni modelo): módulo apagado por defecto, sin Docker no se ejecuta, versión fijada, capacidades, credencial delegada vetada, flujo plan → aprobación → build → PR → cambio → CAB (aprueba y rechaza), sin CAB el PR queda pendiente, plan rechazado, plan por otra persona, cancelación, bloqueos (protegidos de fábrica y de la empresa, `.env`, secretos, la clave del modelo, enlaces, binarios, sin cambios, tests que fallan), ignorados, límites diarios de ejecuciones y coste, aislamiento por empresa, repositorio de otro proyecto, datos personales ocultos, configuración auditada y sin secretos, retención, y piezas puras (globs, detector de secretos, rutas del tar, órdenes de Docker, configuración de OpenCode, estado del PR según el cambio).

## 13. GitLab completo y repositorios grandes (PENDIENTE 45, 09-12-2026; migración 300)

**Una sola interfaz de proveedor.** `ClienteGit` tiene todo lo común: la petición HTTP (`_api`: cliente del guardia
de salidas, espera, y fallo con el código del catálogo y el paso), la descarga por estrategia (`descargar`), el
estado de la CI (`estado_ci`, que resume con el peor estado) y lo medido de la última descarga. GitHub y GitLab
solo ponen sus rutas, cabeceras y la forma de cada respuesta. Nada se repite entre los dos.

| Operación | GitHub | GitLab |
|---|---|---|
| PR/MR | `POST /pulls` (el merge lo bloquea el estado) | `POST /merge_requests` con «Draft:»; al aprobarse el CAB, sin borrador |
| Estado del CAB | `POST /statuses/{sha}` (`context`) | `POST /statuses/{sha}` (`name`; pipeline externa) |
| CI del commit (`ci_state`) | `GET /commits/{sha}/status` sin `contecflow/cab` | `GET /repository/commits/{sha}/statuses` (trabajos de las pipelines y estados externos) sin `contecflow/cab`; un fallo con `allow_failure` no cuenta |
| Comentario de la decisión del CAB y de la cancelación | `POST /issues/{n}/comments` | `POST /merge_requests/{iid}/notes` |
| Clonado | `https://github.com/{repo}.git` (Enterprise: sin `/api/v3`), usuario `x-access-token` | `{gitlab_base_url}/{repo}.git`, usuario `oauth2` + token de proyecto |

`ci_state`: `success`, `failed`, `canceled`, `running`, `pending` o `none` (sin CI). Se lee en cada sincronización
y llega al momento por webhook; sale en el panel del ticket («Estado de la CI»). **No decide nada**: el merge lo
siguen bloqueando el CAB y las reglas del proveedor.

**Webhooks entrantes con su secreto.** Los mismos de la integración Git (`/api/v1/git/webhooks/{github|gitlab}/{empresa}`,
secreto por empresa en *Credenciales → Inbound webhooks*, comparación en tiempo constante, recepción anotada y
auditada en la cadena común): además de lo suyo, `git_service` pasa el evento a `ticket_a_pr.servicio.desde_webhook`
en la empresa del webhook. MR/PR fusionado o cerrado → `merged`/`closed` al momento (auditado `TICKET_PR_CAB_SYNC`,
`canal: webhook`); pipeline (GitLab) o estado de commit (GitHub) → `ci_state` (la pipeline externa del propio
`contecflow/cab` no cuenta). Nunca fusiona ni cambia el CAB. Sin rutas nuevas.

**Repositorios grandes: clonado parcial** (`clonado.py`, común a los dos proveedores). Con `download_mode =
partial_clone` (de la empresa o del repositorio): `git fetch --depth 1 --filter=blob:none <sha>` (el commit y sus
árboles, ningún contenido) → si el repositorio tiene **rutas** (sparse, sin cono: los ficheros de la raíz y cada ruta)
→ `git checkout` (git pide en un lote solo los contenidos que caen dentro). Límites: **tiempo** total
`limits.clone_timeout_s` (por defecto `TICKET_PR_CLONE_TIMEOUT_S` = 300 s; al pasarlo se mata el grupo de procesos de
git: `ticket_pr_git_clonado_tiempo`) y **tamaño** `limits.max_repo_mb` sobre lo que queda en disco
(`ticket_pr_repo_demasiado_grande`). Seguridad: solo `https`; URL validada por el guardia de salidas y la IP fijada
(`http.curloptResolve`: sin DNS rebinding); sin redirecciones; sin configuración del sistema ni del usuario
(`GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL=/dev/null`); sin ganchos, submódulos ni LFS; sin terminal; la credencial
en `http.extraHeader` por variables `GIT_CONFIG_*` (nunca en la URL ni en los argumentos del proceso, que se ven con
`ps`); el entorno del proceso solo lleva el proxy y la CA, ningún secreto de la plataforma; el directorio temporal se
borra siempre. Lo medido de cada descarga (modo, ficheros, MB, segundos) queda en el log de la ejecución. El
servidor (worker) necesita `git` ≥ 2.37 (ya en la imagen base del backend).

Medido (09-12-2026) con un repositorio grande generado en el test: 2 000 ficheros de código, 12 binarios de 2 MB y una
segunda versión de los binarios en la historia.

| Descarga | Local (`file://`, `tests/test_ticket_a_pr_gitlab.py`) | GitLab CE 17.11.7 en Docker (`…_docker.py`) |
|---|---|---|
| Clonado completo (referencia) | `.git` 48,4 MB en 4,81 s | — |
| Archivo del commit (`archive`) | — | 24,1 MB en 1,02 s |
| Clonado parcial, árbol entero | `.git` 24,5 MB (sin contenidos: 0,08 MB), 2 013 ficheros en 2,42 s | `.git` 24,5 MB, 2 013 ficheros en 0,77 s |
| Clonado parcial, rutas = `src` | `.git` 0,54 MB, 2 001 ficheros en 0,33 s | `.git` 0,54 MB, 2 001 ficheros en 0,54 s |

Es decir: sin historia, la mitad; con rutas, 45 veces menos que el archivo completo. El archivo del proveedor sigue
siendo el modo por defecto (no necesita `git` y para un repositorio normal es lo más simple).

**Modelo** (migración 300, solo columnas opcionales; ida y vuelta probada en SQLite y PostgreSQL 16):
`ticket_pr_repos.download_mode`, `ticket_pr_repos.sparse_paths` (JSON) y `ticket_pr_runs.ci_state`.

**GRC.** Auditoría: la configuración del repositorio (modo y rutas) entra en `CREATE/UPDATE ticket_pr_repo` con antes
y después; los cambios por webhook, `TICKET_PR_CAB_SYNC` con `canal: webhook`; la recepción del webhook, en la cadena
común (`webhook.entrante`). RGPD: sin datos personales nuevos (rutas del repositorio y un estado); el comentario en el
PR/MR es el texto del estado (sin nombres). Privilegios: sin rutas ni capacidades nuevas (`ticket_pr.config` para los
repositorios; el webhook, con el secreto de la empresa).

**Pruebas con Docker** (en la máquina del usuario, `tests/docker/README.md`): `docker compose -f
tests/docker/docker-compose.gitlab.yml up -d`, `tests/docker/preparar_gitlab.sh` y `pytest -m docker`.

## 14. Detrás de un proxy que inspecciona TLS (PENDIENTE 44, 09-12-2026)

**Problema** (prueba real del 02-12-2026, §11.1): en una red con proxy corporativo que abre el TLS y lo vuelve a firmar
con su CA, el agente no confiaba en esa CA y no llegaba al modelo. Además, medido el 09-12-2026: **el cliente HTTP con
guardia de salidas (`cliente_httpx`) ignoraba `HTTPS_PROXY`** (httpx no aplica los proxies del entorno cuando se le da
un transporte propio), así que detrás de un proxy explícito el servidor tampoco llegaba a GitHub/GitLab.

**Qué hay ahora**

| Pieza | Qué hace |
|---|---|
| `app/core/outbound_url.py` | `cliente_httpx` y `cliente_httpx_async` montan los proxies del entorno (`HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY`) con el **mismo transporte vigilado** (cada petición, redirección e IP final validadas; el proxy es un destino legítimo). Afecta a todas las salidas de la plataforma, no solo a esta. `es_fallo_de_confianza_tls` reconoce el certificado no confiable (OpenSSL/Python, Node/Bun, Go, curl, git). |
| Servidor (Git) | Sin la CA del proxy, `ticket_pr_tls_no_confiable` con el **host** (`paso`), por API y por clonado parcial; antes, «error interno». Con la CA en `SSL_CERT_FILE` (la imagen ya la pone: DESPLIEGUE §H) sale. |
| Agente | `TICKET_PR_UPSTREAM_PROXY`: el squid de la lista blanca reenvía al proxy corporativo (`cache_peer … parent`, `never_direct`). `TICKET_PR_EXTRA_CA_FILE`: PEM completo que llega al agente en un **volumen de solo lectura** (`/etc/contecflow/ca/ca.pem`, nunca un montaje del host) con `SSL_CERT_FILE`, `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE` y `GIT_SSL_CAINFO`. Sin ella, `ticket_pr_tls_no_confiable` con `paso: agente`. Un PEM que no existe o sin certificados: `ticket_pr_ca_no_valida`. |

**Prueba de punta a punta** (`tests/docker/test_ticket_a_pr_proxy_tls_docker.py`, guía en `tests/docker/README.md`):
mitmproxy 11.0.2 con su CA propia como proxy corporativo; un «internet» (nginx con una CA «pública» de pruebas) con
`git.prueba.test` → GitLab CE 17.11.7 y `api.modelo.prueba.test` → modelo de pruebas compatible con OpenAI; el agente
en Docker por el camino real (`MotorOpenCode` → `sandbox.ejecutar` → squid → mitmproxy). **El paso de IA usa dobles**
(no hay credenciales, DECISIONES §8): el modelo (`tests/docker/proxy_tls/modelo`) y la CLI de OpenCode
(`tests/docker/proxy_tls/motor`, misma línea de órdenes, `OPENCODE_CONFIG_CONTENT` y eventos JSON; la imagen real no
se puede bajar de `ghcr.io` desde el entorno del agente). Resultado del 09-12-2026: **3/3 en 31,5 s**:

1. servidor sin la CA → `failed` / `ticket_pr_tls_no_confiable` / `paso: git.prueba.test`;
2. servidor con la CA y agente sin ella → `failed` / `ticket_pr_tls_no_confiable` / `paso: agente`, sin restos;
3. con la CA en los dos → plan, aprobación, build y **MR !1 en GitLab** (borrador, rama `contecflow/…`, `app.py` con el
   cambio del agente); mitmproxy vio descifradas 2 llamadas al modelo y 9 a la API de GitLab; sin restos.

**GRC.** Sin rutas, permisos ni tablas nuevas. Los fallos quedan en la ejecución con su código y en la cadena
(`TICKET_PR_FAILED`). RGPD: sin datos personales nuevos; el proxy corporativo ve el tráfico descifrado (es su función):
la instrucción ya va sin datos personales. La CA no es un secreto (es pública); el PEM no se copia al repositorio.

## 15. Anfitrión Docker dedicado y aislado (PENDIENTE 46, 09-12-2026)

Decisión del usuario (02-12-2026): en producción el worker no recibe el socket de Docker. Ahora:

- **Ajustes** (nada fijo; REFERENCIA_DE_AJUSTES): `TICKET_PR_DOCKER_HOST` (`tcp://agentes:2376`),
  `TICKET_PR_DOCKER_TLS_VERIFY`, `TICKET_PR_DOCKER_CERT_PATH`, `TICKET_PR_DOCKER_HOST_REQUIRED` (sin anfitrión
  dedicado no se ejecuta nada: `ticket_pr_anfitrion_no_dedicado`), `TICKET_PR_EGRESS_NETWORK`,
  `TICKET_PR_EGRESS_PROXY_USER`, `TICKET_PR_ORPHAN_MAX_AGE_MIN`. El cliente `docker` de la imagen (solo el binario)
  habla con el anfitrión con esas variables; el resto del proceso no las ve.
- **Despliegue**: `deploy/docker-compose.agentes.yml` (perfil `agentes`; guía en DESPLIEGUE §J): demonio propio
  (`docker:27.5.1-dind`) con TLS mutuo, redes `agentes_control` (interna: solo API y worker) y `agentes_salida` (la
  única con salida); **fuera de la red de la aplicación**; límites del anfitrión entero (`AGENTES_CPUS`,
  `AGENTES_MEMORIA`, `AGENTES_PIDS`) además de los de cada agente.
- **Salud desde la aplicación**: `sandbox.salud()` en la prueba de conexión (`comprobaciones.anfitrion` y
  `detalle.anfitrion`: responde, dedicado, TLS, versión, CPUs, memoria, opciones de seguridad del demonio,
  contenedores del agente ahora; nunca la dirección ni rutas). En Configuración › Del ticket al PR › Probar.
- **Limpieza**: además del `finally` de cada fase, la sincronización periódica (`app.worker.ticket_pr_sincronizar`)
  borra contenedores, redes y volúmenes con la etiqueta del agente más viejos que `TICKET_PR_ORPHAN_MAX_AGE_MIN`
  (nunca menos que el BUILD más largo admitido + 5 min).

**Prueba** (`tests/docker/test_anfitrion_agentes_docker.py`, compose `tests/docker/docker-compose.agentes.yml`, misma
topología sin construir la aplicación). Resultado del 09-12-2026: **4/4 en 12,5 s**. Medido dentro del agente: postgres
y redis inalcanzables por nombre (`gaierror`) y por IP (`OSError`); por la lista blanca → proxy corporativo,
`permitido.prueba.test` 200 y `prohibido.prueba.test` 403; directo, sin salida; uid 1000, capacidades `0`, raíz de
solo lectura, `memory.max` 268 435 456 y `pids.max` 64; el árbol cambiado vuelve a contecflow; el tiempo máximo corta
(código 124) y no quedan contenedores, redes ni volúmenes; `salud()` = dedicado, TLS, Docker 27.5.1, seccomp.

**GRC.** Sin rutas, capacidades ni tablas nuevas (la salud va en la prueba de conexión, `ticket_pr.config`). Privilegios:
el demonio dedicado necesita `privileged` (es un Docker dentro de Docker): por eso va aparte, sin la red de la
aplicación; para más aislamiento, en otra máquina (DESPLIEGUE §J.3). RGPD: nada nuevo.

## 16. Prueba real «del ticket al PR» repetida (PENDIENTE 62, 11-12-2026)

Repetida en Linux (entorno del agente, Docker 29.9.3, 4 CPU, 16 GB) con GitLab CE 17.11.7 levantado solo
(`preparar_gitlab.sh`: responde en 130 s) y después, para la pasada final, los tres compose a la vez:

- `test_ticket_a_pr_gitlab_docker.py` **2/2** (18,4 s): MR en borrador creado; el merge da **405** con borrador y
  estado `contecflow/cab` pendiente y **200** con `success` sin borrador; archivo 24,1 MB en 0,96 s; clonado parcial
  con rutas `src` 0,54 MB en 0,50 s (árbol entero 24,5 MB).
- `test_ticket_a_pr_proxy_tls_docker.py` **3/3** (15,7 s): los dos fallos con `ticket_pr_tls_no_confiable` (servidor
  y agente) y, con la CA, **sale el MR !1** por mitmproxy (2 llamadas al modelo y 9 a GitLab vistas descifradas).
- `test_anfitrion_agentes_docker.py` **4/4** (17,6 s), con las mismas medidas de §15.
- Los tres juntos: **9/9 en 39,6 s**.

**Fallo encontrado y arreglado:** cada ejecución dejaba **2 volúmenes anónimos** en el anfitrión de los agentes
(medido: 6 tras los 3 tests del proxy TLS). La imagen del proxy de salida (`ubuntu/squid`) declara
`VOLUME /var/log/squid /var/spool/squid` y la limpieza hacía `docker rm -f` sin `-v`. Ahora `rm -f -v` en la
limpieza (`ordenes_de_limpieza`) y en la purga de restos; medido después: 0 volúmenes nuevos.
