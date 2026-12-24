# Despliegue de Contecflow PSA

Guía para quien despliega: **A**, un entorno nuevo desde cero; **B**, la
actualización de uno existente hasta la cabeza actual de migraciones; **C**,
pruebas de humo. Todo sale del código (`app/core/config.py`,
`app/core/config_groups/*`, `.env.example`, `docker-compose.yml`, `setup.sh`,
`scripts/deploy.sh`, `scripts/backup.sh`, `alembic/versions/`). Rutas de la API
con el prefijo `/api/v1`. Lo que no se ha podido comprobar en ejecución lo dice.

Cabeza de migraciones al revisar esta guía (2026-11-30):
`224_indice_de_conocimiento` (176 revisiones, una sola cadena; `scripts/migrar.py` se
para si hay dos cabezas). La fuente de verdad es siempre `python -m alembic heads`.

Desarrollo en local (`./setup.sh demo|clean|start`, SQLite o Postgres en
Docker): README, «3. Requirements and installation». Esta guía trata el stack
de `docker-compose.yml` con el perfil `app`.

## A. Entorno nuevo

### A.1 Qué levanta el compose

`docker compose --profile app up -d` levanta `postgres` (16 con pgvector, imagen `pgvector/pgvector:pg16`; ver §F), `redis` (7), `s3`
(versitygw), `migrate`, `api` (uvicorn con `API_WORKERS` procesos, 4 por
defecto), `worker` (Celery), `beat` (Celery beat, único planificador: el
compose fija `ENABLE_APSCHEDULER=0` y `ENABLE_CELERY_BEAT=1`) y `web` (nginx con
el frontend construido, que hace de proxy de `/api`). Los puertos se publican
solo en `127.0.0.1`: `WEB_PORT` (por defecto `127.0.0.1:8080`), Postgres
`127.0.0.1:5434`, Redis `127.0.0.1:6381` y S3 `127.0.0.1:9003`. La API no
publica puerto: solo la alcanza nginx. El TLS y el dominio público los pone un
proxy por delante de `WEB_PORT`, que no está en el compose. Con
`--profile observability` se añaden Prometheus y los exportadores.

### A.2 Volúmenes externos

`contecflow_postgres_data` y `contecflow_s3_data` son `external: true`: compose
no los crea ni los borra (un `down -v` no los toca). En una máquina nueva hay
que crearlos antes del primer `up`; si no, `up` falla con «external volume not
found»:

```bash
docker volume create contecflow_postgres_data
docker volume create contecflow_s3_data
```

`setup.sh` y `setup.bat` los crean si faltan (`scripts/docker_stack.py` en el modo Docker y
`scripts/preparar_local.py infra` cuando el modo local levanta PostgreSQL en Docker).
`contecflow_redis_data` y `contecflow_prometheus_data` son regenerables y los
crea compose.

### A.3 El fichero `.env`

1. Copia `.env.example` a `.env`. En local, `setup.sh` y `setup.bat` lo hacen solos si no hay `.env`
   (o está vacío) y después rellenan lo que falta (`scripts/preparar_local.py env`, 01-12-2026; antes
   `setup.sh` con Docker creaba un `.env` mínimo y ya no copiaba el ejemplo).
2. `ENVIRONMENT`: el compose pone `production` si no la defines (también es el
   valor por defecto del código). Valores admitidos: `development`, `test`,
   `staging` y `production`.
3. Con `staging` o `production` el arranque **falla** (validadores de
   `app/core/config.py` y comprobaciones de `app/main.py`) si:
   - `SECRET_KEY` tiene menos de 32 caracteres o es un marcador (`CHANGE_ME…`);
   - `CLIENT_PORTAL_SECRET` tiene menos de 32 caracteres, poca entropía o es un marcador;
   - `SUPERADMIN_PASSWORD` es un marcador o una contraseña conocida, o tiene menos de 16 caracteres o menos de 8 distintos;
   - `DEFAULT_USER_PASSWORD` es un marcador o el valor por defecto conocido;
   - `WEBHOOK_SECRET` o `INBOUND_EMAIL_SECRET` están vacías o tienen menos de 24 caracteres;
   - `ALLOWED_ORIGINS` está vacía, contiene `*` o contiene `localhost`;
   - `FRONTEND_URL`, `BACKEND_URL`, `BASE_URL` o `WEBAUTHN_ORIGIN` apuntan a `localhost`, o `WEBAUTHN_RP_ID` es `localhost` o `127.0.0.1`;
   - en `production`, Redis no responde y `RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION` sigue activa (por defecto);
   - la base no está en la revisión que espera el código: con `FAIL_ON_SCHEMA_DRIFT` sin definir, el control de deriva aborta en `staging` y `production`.

   Genera cada secreto con `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
4. El compose exige además (`${VAR:?}`): `POSTGRES_USER`, `POSTGRES_PASSWORD`,
   `POSTGRES_DB`, `MINIO_ROOT_USER` y `MINIO_ROOT_PASSWORD`.
5. Aislamiento en la base (RLS): `APP_DB_USER` y `APP_DB_PASSWORD` (los genera
   `setup docker`, `scripts/docker_stack.py`). El servicio `migrate` ejecuta
   `python -m app.db.rls`, que crea ese rol sin superusuario ni `BYPASSRLS` y
   aplica las políticas. `api`, `worker` y `beat` conectan con ese rol; las
   migraciones, con el dueño (`POSTGRES_USER`). Auditoría 22-11-2026: el compose
   ya no cae al superusuario (sin `APP_DB_PASSWORD` la API no conecta) y en
   `staging`/`production` la API no arranca si RLS no está armado
   (`RLS_REQUIRED`, sin fijar = exigido ahí). En local, `setup.sh` y `setup.bat`
   preparan el rol igual (`scripts/rol_de_aplicacion.py`) cuando `DATABASE_URL`
   es Postgres.
6. Sesiones sin empresa (`TENANT_SESION_SIN_CONTEXTO`): `cerrar` por defecto
   desde el 23-11-2026: una sesión sin empresa, sin superadmin y sin contexto de
   sistema declarado falla (`TenantIsolationError`) y RLS no devuelve filas. Las
   93 rutas anónimas y las `SessionLocal()` a mano declaran su contexto
   (`docs/seguridad/rutas_anonimas.md`). `avisar` solo sirve para localizar un
   sitio sin declarar (un WARNING «sesión sin contexto de empresa» por sitio);
   no lo uses en producción. Un script propio que abra `SessionLocal()` debe
   declarar su contexto: `declarar_sistema(db, "motivo")`.

7. Las variables de integraciones (correo entrante, métricas, Stripe, GeoIP,
   passkeys…) y los ajustes por organización están en B.1. La lista completa,
   con su valor por defecto, está en docs/REFERENCIA_DE_AJUSTES.md.
   `.env.example` recoge las que necesita un operador y explica al final qué
   familias de ajustes finos se quedan fuera a propósito.

### A.4 Arranque

Opción recomendada: `./scripts/deploy.sh`. Hace, en orden: imágenes (las
descarga si `CONTECFLOW_APP_IMAGE`/`CONTECFLOW_WEB_IMAGE` apuntan a un
registro; si no, las construye), copia de seguridad (`scripts/backup.sh`; si la
base ya está en marcha y la copia falla, se para), `docker compose --profile app
up -d` comprobando que `migrate` sale con 0, y `GET /health` a través de nginx.

A mano: `docker compose --profile app up -d`. El servicio `migrate` ejecuta
`python scripts/migrar.py && python -m app.db.rls` y después
`python -m app.services.resumen_de_imputaciones actualizar` (PENDIENTE 79: el resumen mensual de imputaciones,
incremental; si falla solo avisa, el worker lo rehace a las 02:45), y `api`, `worker` y `beat` esperan a que termine
bien.

### A.5 Primer administrador

No hay ningún paso que se ejecute en producción y cree el primer usuario: el
seed (`python -m app.db.seed`) y `scripts/reset_to_admin_only.py` se niegan si
`ENVIRONMENT` no es de desarrollo o pruebas (`app/core/entorno.py`).
`reset_to_admin_only.py` **borra todos los datos** y crea la organización
`default` y el usuario `admin` (superadmin) con `SUPERADMIN_EMAIL` y
`SUPERADMIN_PASSWORD`. En una base recién migrada y vacía no hay nada que
perder, así que se puede lanzar una vez con `ENVIRONMENT=development` solo para
ese proceso, por ejemplo:

```bash
docker compose --profile app run --rm -e ENVIRONMENT=development api python scripts/reset_to_admin_only.py
```

**No verificado en ejecución**, y **nunca** sobre una base con datos. Después,
entra con el usuario `admin` y crea las organizaciones y los usuarios desde la
aplicación (README, «Organizations»).

### A.6 Detrás del proxy

- `BACKEND_URL` tiene que ser la URL pública (`https://<dominio>`): con ella se
  construyen las vueltas de OAuth y se comprueba la firma de Twilio (contra
  `BACKEND_URL` + ruta y, si no, contra la URL que ve la API).
- Con `docker-compose.yml` la API ya cree las cabeceras `X-Forwarded-*` de
  nginx: el servicio `api` fuerza `TRUST_PROXY_HEADERS=1` y
  `TRUSTED_PROXY_CIDRS` (los tres rangos privados; se acotan con
  `CONTECFLOW_PROXY_CIDRS`), y uvicorn arranca con `--no-proxy-headers`, así
  que `FORWARDED_ALLOW_IPS` no hace falta. El proxy de delante debe conservar
  el `Host` o mandar `X-Forwarded-Host`, y mandar `X-Forwarded-Proto: https`.
- Sin compose: `TRUST_PROXY_HEADERS=true` y en `TRUSTED_PROXY_CIDRS` la red del
  proxy. Si no, la IP del cliente (rate limiting, riesgo de sesión) será la del
  proxy.

### A.7 Después del primer arranque

Haz las pruebas de humo de la sección C. Configura en la aplicación lo que va
por organización (B.1: secreto de Jira, `SLACK_TEAM_ID`, `TEAMS_TENANT_ID`,
`TWILIO_PHONE_NUMBERS`, secreto propio de correo entrante). Las políticas de
gastos y las reglas de ausencias (tipos, cupos, turnos, documentos) las
configura cada empresa: docs/APPROVAL_ENGINE.md (anexo, §22 bis a §22 quater) y, en el README,
§22 Ausencias, §32 Finanzas (gastos) y §36 Aprobaciones.

## B. Actualizar un entorno existente

### B.0 Antes de empezar

1. **Copia de seguridad** de la base y de los ficheros: `./scripts/backup.sh`
   (`pg_dump -Fc` comprobado con `pg_restore --list`, el volumen S3 en tar y un
   manifiesto con SHA-256 y la revisión de Alembic). Se restaura con
   `./scripts/restore.sh <copia> --borra-lo-que-hay`. `scripts/deploy.sh` ya
   hace la copia. Las migraciones 159, 160, 161, 166 y 167 mueven datos (y, de la 170 en adelante, la 170, 177, 178, 179, 182, 183, 185, 186 y 188; la 186 además reescribe tablas). La 160
   borra `mfa_configs` y su `downgrade` no la recupera.
2. Mira en qué revisión está la base (`python -m alembic current`) y cuál es la
   cabeza del código (`python -m alembic heads`). La tabla de B.2 cubre desde la
   158; si vienes de antes, revisa también las intermedias con el mismo
   criterio.
3. Añade al `.env` las variables nuevas de B.1: un `.env` creado antes no las
   tiene.

### B.1 Variables y ajustes nuevos

Con `ENVIRONMENT=staging` o `production`, las marcadas *obligatoria* tumban el
arranque si faltan. El resto solo apaga su función.


Con `ENVIRONMENT=staging` o `production`, el arranque **falla** si falta algo
obligatorio o si se queda en el valor de desarrollo. Las variables marcadas
*obligatoria* tumban el arranque. El resto solo apaga su función.

| Variable | ¿Obligatoria? | De dónde sale el valor y qué hacer |
|---|---|---|
| `POSTGRES_SHARED_BUFFERS`, `POSTGRES_EFFECTIVE_CACHE_SIZE`, `POSTGRES_WORK_MEM`, `POSTGRES_MAINTENANCE_WORK_MEM`, `POSTGRES_RANDOM_PAGE_COST`, `POSTGRES_EFFECTIVE_IO_CONCURRENCY`, `POSTGRES_MAX_WAL_SIZE`, `POSTGRES_JIT`, `POSTGRES_LOG_LENTAS_MS`, `POSTGRES_SHM_SIZE`; `CACHE_COMPARTIDA_*`, `RESPUESTA_GZIP_*`, `RESPUESTA_API_CACHE_CONTROL` (13-12-2026, PENDIENTE 78) | No (defecto para un equipo de 16 GB). | Parámetros de PostgreSQL en `docker-compose.yml`: **se aplican al recrear el contenedor** (`setup start\|update` o `docker compose up -d postgres`; los datos siguen en el volumen). En un servidor dedicado, `POSTGRES_SHARED_BUFFERS` ~25 % y `POSTGRES_EFFECTIVE_CACHE_SIZE` ~60-75 % de la RAM. La imagen `web` se reconstruye (estáticos precomprimidos y nueva caché en nginx). Detalle y cifras: [RENDIMIENTO.md](RENDIMIENTO.md). |
| `API_TIMEOUT_LATIDO_WORKER`, `VIGIA_BUCLE_*`, `VIGIA_GC_UMBRAL_S`, `GC_CONGELAR_TRAS_ARRANQUE` (10-12-2026) | No (defecto correcto). | Latido de los workers de uvicorn (30 s) y vigía del bucle de eventos. Ver [§K](#k-workers-de-la-api-que-mueren-latido-de-uvicorn-y-vigía-del-bucle-10-12-2026-pendiente-67). El nuevo plazo aplica al recrear `api` (`docker compose --profile app up -d api`). |
| `DB_STATEMENT_TIMEOUT_MS`, `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `DB_TAREAS_*`, `ADMISION_*`, `API_HILOS`, `API_LIMITE_CONCURRENCIA` (22-12-2026, PENDIENTE 100 y 101) | No (defecto correcto). | Tiempos límite de PostgreSQL por conexión (API 30 s / 5 min, worker 15 min / 1 h; migraciones sin límite) y control de admisión por proceso de la API (503 `servidor_ocupado` con `Retry-After` en vez de 500 por pool agotado). **Con PgBouncer en modo transaction**: los cuatro `DB_*_TIMEOUT_MS` a `0` y `ALTER ROLE <rol_app> SET statement_timeout = '30s'` (y el resto) en la base, porque PgBouncer no admite `options` en el arranque. Aplica al recrear `api`, `worker` y `migrate`. Ver [docs/RENDIMIENTO.md §8](RENDIMIENTO.md). |
| `INBOUND_EMAIL_SECRET` | **Sí** en staging/producción (vacía o de menos de 24 caracteres → no arranca). Lo mismo vale para `WEBHOOK_SECRET`. | Genérala: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Configura la pasarela de correo (Mailgun, SendGrid o Postmark) para que haga `POST /api/v1/sd/inbound-email` con la cabecera `X-Contecflow-Email-Secret: <valor>`, o `POST /api/v1/sd/multichannel/inbound/email` con `X-Inbound-Secret: <valor>` (o el campo `token` del cuerpo). Los dos usan el mismo secreto. Una organización puede tener su propio secreto con la credencial `webhooks.inbound_email_secret` (Configuración → Integraciones, o `PUT /api/v1/settings/integrations/webhooks/inbound_email_secret`). La organización se reconoce por su `SD_INBOUND_ADDRESS`. Si no hay secreto, la respuesta es 403. |
| `METRICS_AUTH_TOKEN` | Solo si `METRICS_ENABLED=1`. | Genera un valor aleatorio y ponlo como `bearer_token` en el scrape de Prometheus. Si no hay token y el entorno no es `development`/`test`/`testing`, `/metrics` devuelve 401. Es un ajuste de plataforma: el superadmin también puede cambiarlo en caliente (grupo `observability`), y ese valor tiene prioridad sobre el del entorno. |
| `STRIPE_WEBHOOK_SECRET` | Solo si se cobra con Stripe. | En Stripe, ve a Developers → Webhooks → *Add endpoint*. Pon la URL `https://<dominio>/api/v1/invoices/stripe/webhook` y elige los eventos `checkout.session.completed` y `checkout.session.async_payment_succeeded` (son los únicos que aplica `payments_service`). Copia el *Signing secret* (`whsec_…`). También se puede guardar como credencial `stripe.webhook_secret`. Sin secreto, el webhook responde 503. Si la firma no cuadra o tiene más de 300 s, responde 400. Para crear los enlaces de pago hace falta `STRIPE_SECRET_KEY`. |
| `SLACK_TEAM_ID` | No es variable de entorno: es un **ajuste en vivo por organización** (grupo `ai`). | Es el ID del workspace (`T…`), el mismo que Slack manda como `team_id` en cada slash command. Se pone en Configuración → Configuración dinámica → IA, o con `PUT /api/v1/settings/runtime/ai/SLACK_TEAM_ID`, con la sesión de un admin de esa organización. Si dos organizaciones tienen el mismo valor, Slack recibe 403. Si ninguna lo tiene, el usuario se busca en todas y queda un aviso en el log. La firma se comprueba con `SLACK_SIGNING_SECRET` (global) o con la credencial `slack.signing_secret` de la organización. |
| `TEAMS_TENANT_ID` | Igual que el anterior: ajuste en vivo por organización (grupo `ai`). | Es el *Tenant ID* (GUID) de Microsoft Entra ID (Entra admin center → Overview). Es el `tenant.id` que pone el Bot Framework. Se configura igual que `SLACK_TEAM_ID`. El bot necesita además `TEAMS_BOT_APP_ID`. |
| Secreto del webhook de Jira | Por organización. **No** es `JIRA_WEBHOOK_SECRET`: el global ya no autentica nada, así que déjalo vacío. | Un admin entra en la pantalla *Jira* (`/jira-integration`) y pulsa *rotar secreto*, o llama a `POST /api/v1/jira/webhook-secret`. El secreto se ve **una sola vez**. Al rotarlo, el anterior deja de valer y queda en la auditoría. En Jira, apunta el webhook a `https://<dominio>/api/v1/jira/webhook?org=<organization_id>` (o a `/api/v1/integrations/jira/webhook?org=…`). Jira debe mandar el secreto en `X-Atlassian-Webhook-Token` o firmar el cuerpo en `X-Hub-Signature-256: sha256=…`. |
| Twilio por organización | Solo si se usa SMS o voz. | Cada organización declara sus números en el ajuste en vivo **`TWILIO_PHONE_NUMBERS`** (grupo `service_desk`, E.164 separados por comas, p. ej. `+34600000001,+34600000002`). Se pone desde Configuración dinámica → Service Desk, o con `PUT /api/v1/settings/runtime/service_desk/TWILIO_PHONE_NUMBERS`. La credencial `twilio.from_number` también vale. Cada organización puede tener su token: credencial `twilio.auth_token` (`PUT /api/v1/settings/integrations/twilio/auth_token`). Si no tiene, se usa el global `TWILIO_AUTH_TOKEN` (Twilio Console → Account → API keys & tokens → *Auth Token*). En Twilio Console → Phone Numbers → Active numbers: en *A call comes in*, `POST https://<dominio>/api/v1/sd/voice/webhook/twilio`; en *A message comes in*, `POST https://<dominio>/api/v1/sd/multichannel/inbound/sms`. **Cambio de comportamiento:** una llamada a un número que no declara ninguna organización, o que declaran dos, se rechaza (`<Reject/>`). Antes la atendía la instalación sin organización. Hay que declarar los números **antes** de desplegar. |
| `GEOIP_LOOKUP_ENABLED` | No. **Por defecto `true`.** Pon `false` para que ninguna IP salga a un tercero. | Activada, la IP pública de **cada inicio de sesión y cada refresco** se manda a `GEOIP_LOOKUP_URL` (por defecto `https://ipapi.co/{ip}/json/`), un tercero. Es una transferencia de datos personales, así que necesita base legal y aviso de privacidad, y el servidor necesita salida a Internet hacia ese servicio. La respuesta (país, región, ciudad, ASN) alimenta el riesgo de sesión: un cambio de país pesa 20 y uno de ASN pesa 25. Se guarda en caché por IP `GEOIP_CACHE_TTL_SECONDS` (86400), o 300 s si falla. Nunca se consultan IPs privadas ni reservadas. Revisa la cuota del proveedor. Si la apagas, solo se usan las cabeceras `cf-ipcountry`/`x-asn` del proxy. |
| `PROMETHEUS_MULTIPROC_DIR` | Si la API corre con más de un worker y `METRICS_ENABLED=1`. | Un directorio en el que se pueda escribir, **vaciado en cada arranque**. `docker-compose.yml` ya lo hace en el servicio `api` (`/tmp/prometheus-multiproc`, `rm -rf` + `mkdir` antes de uvicorn). Fuera de compose tienes que hacerlo tú. Sin él, cada worker tiene su propio registro y `/metrics` solo devuelve el del worker que atiende. El nombre tiene que ser exactamente `PROMETHEUS_MULTIPROC_DIR` y tiene que estar en el entorno del proceso, porque `prometheus_client` y `/metrics` la leen de ahí. El alias `METRICS_MULTIPROC_DIR` de `Settings` solo crea el directorio. Cada worker se da de baja al apagarse, y los que mueren sin apagarse bien (SIGKILL, OOM) se detectan en el siguiente scrape (solo en POSIX). |
| `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGIN` | **Sí** en staging/producción (con `localhost` no arranca). | `WEBAUTHN_RP_ID` es el dominio del frontend, sin esquema ni puerto (p. ej. `app.ejemplo.com`). `WEBAUTHN_ORIGIN` es el origen exacto que ve el navegador (p. ej. `https://app.ejemplo.com`). Las passkeys quedan atadas al RP ID: si lo cambias después, las ya registradas dejan de valer. |

**Licencias y hardware — fase 2 (uso real).** No hay variables de entorno nuevas
obligatorias. Cada empresa conecta sus fuentes en Licencias → Uso real → Fuentes
(administrador); las credenciales se guardan cifradas por empresa y **no** se leen
del entorno ni de la fila global. Antes de activar cada fuente:

- **Microsoft 365 / Intune:** registra una aplicación en Entra ID con permisos de
  *aplicación* `Organization.Read.All`, `User.Read.All`, `AuditLog.Read.All`
  (requiere Entra ID P1/P2), `Reports.Read.All` y, para Intune,
  `DeviceManagementManagedDevices.Read.All`; da consentimiento de administrador y
  crea un secreto. En el centro de administración de Microsoft 365 desactiva la
  ocultación de nombres en los informes.
- **Google Workspace:** cuenta de servicio con delegación de todo el dominio y los
  alcances `admin.directory.user.readonly`, `admin.reports.usage.readonly`,
  `admin.reports.audit.readonly` y `apps.licensing`; indica el administrador a
  suplantar y, si el cliente es `my_customer`, la opción `dominio`.
- **Okta:** token de API de un administrador de solo lectura.
- **Jamf Pro:** cliente de API con un rol que tenga «Read Computers».
- **Agente de inventario:** actualiza el agente para que envíe `serial_number`,
  `primary_user` y `software` en el check-in (campos opcionales).
- Salida a Internet del servidor (worker incluido) hacia `graph.microsoft.com`,
  `login.microsoftonline.com`, `admin.googleapis.com`, `licensing.googleapis.com`,
  `oauth2.googleapis.com` y las URL de Okta/Jamf de cada empresa (solo https).
- Beat: `alm-uso-sincronizar` (cada hora, :35) y `alm-uso-pasada-diaria` (07:40).
  Umbrales en Configuración dinámica, grupo `licencias_uso`. Para que la
  recuperación pida aprobación en la bandeja, crea un flujo para el tipo
  `license_reclaim`; sin flujo se aprueba desde la pantalla de Recuperación.

**Service desk — mejoras de mercado (16-11-2026, migración 174).** No hay
variables de entorno nuevas obligatorias. Los ajustes nuevos son en vivo
(Configuración dinámica → Service Desk): `SD_AUTONOMOUS_AGENT_MODE`,
`SD_AUTONOMOUS_DISABLED_PLAYBOOKS`, `SD_QUEUE_SLA_RISK_WEIGHT`,
`SD_DUPLICATE_*`, `SD_PRESENCE_TTL_SECONDS`, `SD_PORTAL_ASSISTANT_*` y
`SD_PASSWORD_RESET_SERVICE_ID`. Lo que hay que configurar fuera:

- **Slack (app interactiva).** En api.slack.com → *Your Apps* → la app de la
  empresa: *Slash Commands* → `/contecflow` con Request URL
  `https://<dominio>/api/v1/integrations-hub/slack/commands`; *Interactivity &
  Shortcuts* → activado, Request URL
  `https://<dominio>/api/v1/sd/channels/slack/interactions`. Copia el *Signing
  Secret* (Basic Information) en la credencial `slack.signing_secret` de la
  empresa (Ajustes → Credenciales) y pon el `SLACK_TEAM_ID` de la empresa
  (ajuste en vivo, grupo `ai`). Sin firma válida, 403. El servidor necesita
  salida a `hooks.slack.com` para actualizar las tarjetas.
- **WhatsApp Business (Meta Cloud API).** En developers.facebook.com → la app
  de WhatsApp: copia el *Phone number ID*, crea un token permanente de un
  usuario del sistema con `whatsapp_business_messaging`, copia el *App
  Secret* (Configuración → Básica) e inventa un *verify token*. Guárdalos en
  Ajustes → Credenciales → **WhatsApp Business** (`phone_number_id`,
  `access_token`, `app_secret`, `verify_token`; `api_version` opcional,
  `v20.0`). Después, en WhatsApp → Configuración → Webhook: Callback URL
  `https://<dominio>/api/v1/sd/channels/whatsapp/webhook`, el mismo verify
  token, y suscribe el campo `messages`. Un número que declaren dos empresas
  no es de ninguna (403). El servidor necesita salida a `graph.facebook.com`.
- **Teams**: lo de siempre (`TEAMS_BOT_APP_ID`, `TEAMS_TENANT_ID`); los
  comandos nuevos del service desk no piden nada más.
- **Aviso de colisión entre procesos**: usa el mismo Redis (`REDIS_URL`) que
  los avisos en tiempo real; sin Redis solo ve a quien está en el mismo
  proceso.
- **Aprobación multinivel del catálogo**: crea en Aprobaciones un flujo para
  el tipo «Petición del catálogo» (`catalog_request`) **antes** de pasar un
  servicio a *Flujo de aprobaciones* (sin flujo activo no se puede guardar).
- **Migración 174**: cifra la configuración de los proveedores de descubrimiento
  con la clave de cifrado de la instalación (la misma de las credenciales) y
  convierte los festivos de `sd_sla_holidays` en un calendario «Festivos
  generales» por empresa. Hazla con la clave de cifrado de producción cargada.

  - Viene **activada** en cada empresa: con el proveedor `ai` traduce en cuanto hay un proveedor de IA configurado.
  - Para apagarla o cambiar el proveedor: Ajustes → Sistema → Traducción (ajustes en vivo del grupo `traduccion`; los valores por defecto están en `.env.example`, `TRANSLATION_*`).
  - Con el proveedor `ai` usa el proveedor de IA ya configurado y su tope diario (`AI_DAILY_BUDGET_USD`).
  - Para DeepL o Azure AI Translator:
    - Cada empresa pone su clave en esa misma pantalla, como credenciales cifradas `deepl` (`api_key`; una clave `:fx` va al plan Free) o `azure_translator` (`api_key`, `region` y, si hace falta, `endpoint`). Nunca se usan las de otra empresa ni las del entorno.
    - El servidor necesita salida https a `api.deepl.com`/`api-free.deepl.com` o a `api.cognitive.microsofttranslator.com` (o al endpoint propio).
    - Si se quiere que su gasto cuente para el tope, hay que fijar `TRANSLATION_COST_PER_MILLION_CHARS_USD` con el precio contratado.
  - Hay una tarea nueva de beat, `purgar-cache-de-traducciones` (diaria a las 03:25).
- **Migración 175**: tablas nuevas y columnas que admiten nulos; no mueve datos.

**Canales en tiempo real (17-11-2026, migración 179).** Sin variables de
entorno nuevas obligatorias. Ajustes en vivo nuevos (Configuración dinámica →
Service Desk): `SD_SLACK_TICKET_CHANNEL`, `SD_SLACK_INTAKE_CHANNELS`,
`SD_CHANNEL_MAX_ATTACHMENT_MB` (16) y `SD_PORTAL_ASSISTANT_AI` (activado)
(`SD_PORTAL_ASSISTANT_MAX_TOKENS` se retiró el 21-12-2026, PENDIENTE 94: el tope
es ahora `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS`). Lo que hay que configurar fuera:

- **Slack: hilos ↔ ticket (Events API).** En api.slack.com → *Your Apps* → la
  app de la empresa:
  - *OAuth & Permissions* → **Bot Token Scopes**: `chat:write` (tarjetas y
    respuestas en hilos), `channels:history`, `groups:history` y
    `mpim:history` (leer los mensajes de los canales públicos, privados y de
    grupo donde esté el bot), `files:read` (bajar adjuntos), `files:write`
    (subir adjuntos del ticket al hilo), `users:read` y `users:read.email`
    (casar el autor por correo). Además de `commands`, que ya tenía. Reinstala
    la app en el workspace y copia el **Bot User OAuth Token** (`xoxb-…`) en
    la credencial cifrada **`slack.bot_token`** de la empresa (Ajustes →
    Credenciales → Slack). No va en `.env`.
  - *Event Subscriptions* → activado, Request URL
    `https://<dominio>/api/v1/sd/channels/slack/events` (Slack la verifica con
    un `url_verification` firmado: tiene que estar guardado antes el signing
    secret). **Subscribe to bot events**: `message.channels`, `message.groups`
    y `message.mpim`.
  - Invita al bot (`/invite @app`) a los canales de avisos y de entrada y pon
    sus ids en `SD_SLACK_TICKET_CHANNEL` / `SD_SLACK_INTAKE_CHANNELS`.
  - Requisitos: `SLACK_TEAM_ID` de la empresa (sin él los eventos dan 403) y
    salida https a `slack.com` y `files.slack.com`. Los eventos se procesan en
    el worker (Celery); sin cola, en la propia petición.
- **WhatsApp: adjuntos y plantilla.** El token ya configurado sirve para
  bajar y subir medios (`whatsapp_business_messaging`). Para escribir pasadas
  24 h del último mensaje del cliente, crea y aprueba en el *WhatsApp Manager*
  una plantilla de categoría *Utility* con **dos variables de cuerpo**
  (`{{1}}` número del ticket, `{{2}}` texto) y pon su nombre e idioma en
  Credenciales → WhatsApp Business (`template_name`, `template_language`). El
  servidor necesita salida https a `graph.facebook.com` y a los hosts de medios
  de Meta (`*.fbsbx.com`, `*.whatsapp.net`, `*.fbcdn.net`). Para el antivirus
  de los adjuntos, `CLAMAV_ENABLED=true` y clamd accesible (`CLAMAV_HOST`/
  `CLAMAV_PORT` o `CLAMAV_SOCKET`).
- **Antivirus en todas las subidas (22-12-2026, PENDIENTE 121).** Todas las rutas con fichero (documentos,
  portal de clientes y de proveedores, gastos y recibos, base de conocimiento, cuaderno, auditorías,
  importaciones, adjuntos del chat y de los canales) pasan por `app/core/antivirus.py`. Para activarlo:
  1. `docker compose --profile antivirus up -d clamav` (imagen oficial `clamav/clamav`, perfil propio; la
     primera vez descarga las firmas, varios minutos, y necesita ~1,5 GB de RAM). O un clamd propio.
  2. En el `.env`: `CLAMAV_ENABLED=true`, `CLAMAV_HOST=clamav` (app en Docker) o `127.0.0.1` (app en local),
     `CLAMAV_PORT=3310`; `CLAMAV_TIMEOUT` si los ficheros son grandes.
  3. `CLAMAV_SI_NO_RESPONDE`: `rechazar` (por defecto: con clamd caído la subida devuelve 503
     `antivirus_no_disponible`) o `aceptar` (se guarda sin analizar y queda aviso en el log).
  4. clamd limita lo que analiza (`StreamMaxLength`, 25 MB en la imagen oficial): súbelo en su `clamd.conf` hasta
     `MAX_FILE_SIZE_MB` o los ficheros mayores siguen `CLAMAV_SI_NO_RESPONDE`.
  Comprobación: subir la firma de prueba EICAR (un `.txt` con su texto) a Documentos → 422
  `antivirus_bloqueado` y entrada `UPLOAD_BLOCKED` en Auditoría.
- **Chat inmediato**: con más de un proceso de API hace falta `REDIS_URL` (los
  avisos del chat van por Redis, como los demás del WebSocket); el proxy tiene
  que dejar pasar WebSocket a `/api/v1/ws/` (ya lo necesitaba).
- **Asistente del portal con IA**: necesita un proveedor de IA de la empresa;
  opcionalmente, en *Hub de IA → Por función*, la ruta «Portal de valor»
  (`portal_valor`; la antigua `portal_assistant` se retiró el 21-12-2026,
  PENDIENTE 94, y una ruta guardada con ese nombre se ignora). Sin proveedor,
  el asistente sigue con el reconocimiento por palabras y avisa al cliente.
- **Migración 179**: columnas que admiten nulos en `sd_channel_conversations`,
  `sd_channel_messages` y `sd_portal_assistant_actions`; rellena
  `last_inbound_at` de las conversaciones existentes con su último mensaje
  entrante.

**Ronda 2 de la auditoría 22-11-2026 (informe 01), 23-11-2026:**
- **Permisos por capacidad en toda la API (M9)**: ninguna ruta se guarda ya por rol;
  todas por capacidad del catálogo, con los mismos roles que antes (ver
  `docs/seguridad/guardas_por_capacidad.md`). Sin migración ni variable. Cambio visible: el
  superadmin pasa también por las guardas que eran a mano (observabilidad predictiva, ABAC,
  gobierno de IA) y el 403 trae el código `capacidad_requerida` en vez de `roles_requeridos`
  o `solo_admin`. Las 4 rutas OLAP de `/analytics/olap/*` piden `analitica.ver` (admin y PM).
- **Arranque local (`setup.sh`/`setup.bat start`)**: la API escucha en `127.0.0.1`. Para
  abrirla a la red local, `BACKEND_HOST=0.0.0.0`. Docker no cambia.
- **`docker-clean`**: baja todos los perfiles y CONSERVA los volúmenes externos de
  PostgreSQL y S3 (lo dice al terminar, con el `docker volume rm` para borrarlos a propósito).
- **Prometheus**: sin `--web.enable-lifecycle`; para recargar su configuración,
  `docker compose restart prometheus`.
- **Imagen**: sin `curl`; `--build-arg PYTHON_IMAGE=python:3.12-slim@sha256:<digest>` fija la base.
- **`ACCESS_TOKEN_EXPIRE_MINUTES`**: la vida real es min(EXPIRE, `ACCESS_TOKEN_MAX_MINUTES`=30);
  `.env.example` ya dice 30. Un `.env` antiguo con 60 se recorta a 30: alinéalo.
- **Log de errores**: en staging/producción la traza no lleva el texto de la excepción sin
  redactar (correos, teléfonos, IBAN).
- **Scripts retirados**: `scripts/start.sh`, `start.bat`, `clean_and_start.sh`,
  `test_and_report.sh`, `update_endpoints_table.sh`, `smoke_test_simple.py`. La entrada es
  `setup.sh`/`setup.bat`.

Las que son variables de entorno están en `.env.example`, con su comentario
(`PROMETHEUS_MULTIPROC_DIR` comentada a propósito: basta con que exista, aunque
vacía, para que `prometheus_client` entre en modo multiproceso).
`tests/test_env_example_sincronizado.py` vigila que no vuelvan a faltar. Un
`.env` creado antes no las tiene: añádelas a mano.


### B.2 Migraciones

Con compose las aplica el servicio `migrate` (`alembic upgrade head` y después
`python -m app.db.rls`). Fuera de compose, lanza esos mismos dos comandos con el
dueño del esquema (`DATABASE_MIGRATIONS_URL`, o `DATABASE_URL` si no está).
`setup.sh` y `setup.bat` lo hacen con `scripts/migrar.py` (vía `scripts/preparar_local.py base`).

Resumen mensual de imputaciones (PENDIENTE 79, migración 371): tras migrar y tras sembrar la demo, `setup` (y el
servicio `migrate`) lanzan `python -m app.services.resumen_de_imputaciones actualizar`, que solo rehace lo que falta y
no falla si ya existe. Para rehacerlo entero (p. ej. tras cargar datos a mano en la base):
`python -m app.services.resumen_de_imputaciones reconstruir [--empresa ID]` (demo ×10, 3,3 M imputaciones: ~40 s).

La migración 376 vacía ese resumen para añadirle dos columnas; `actualizar` lo rehace (demo de 10 años: 10 s) y mientras
tanto las cifras se calculan en vivo.

Los paneles guardan su respuesta en Redis hasta que cambia algo que leyeron (docs/RENDIMIENTO.md, «Caché hasta que
cambie»). Tras cambiar datos con SQL a mano, espera una hora o vacía la caché borrando las claves `cf:cache:*`.

Particionado por tiempo (PENDIENTE 79, migración 372; `app/db/particiones.py`): en PostgreSQL, `security_events` y
`ai_usage_logs` pasan a particionadas por año. La migración bloquea esas dos tablas mientras convierte cada una (a ×10,
201 285 y 93 260 filas: 0,37 s y 0,23 s; del orden de 2 s por millón de filas): lánzala en una hora de poca carga si
son muy grandes. No copia filas (la tabla de siempre queda como `<tabla>_historico`) y tiene vuelta atrás sin pérdida.
Cada `alembic upgrade` (servicio `migrate`, `setup update`, ejecutor de actualizaciones) deja creadas las particiones
de los `PARTICIONES_ANTELACION` años siguientes, y la pasada nocturna de retención también (con el dueño del esquema,
`DATABASE_MIGRATIONS_URL`). Comprobar tras migrar:
`SELECT inhrelid::regclass FROM pg_inherits WHERE inhparent = 'security_events'::regclass ORDER BY 1;` (histórica,
un año por partición y `_default`). Las copias (`pg_dump`/`pg_restore`) las incluyen sin hacer nada más.

**Particionado de `audit_logs`, `notifications` e `imputations` (PENDIENTE 148, migración 386) — VENTANA DE
MANTENIMIENTO.** Esta migración **copia** las tres tablas a tablas particionadas por año y **borra la anterior** tras
comprobar recuento y suma de comprobación (destructiva: `scripts/migrar.py` hace `pg_dump` antes, salvo
`MIGRATION_BACKUP_MODE=off`). Mientras dura nadie puede escribir en ellas y, como toda acción escribe en
`audit_logs`, la aplicación no puede guardar nada:

1. Calcular el tiempo: `SELECT relname, n_live_tup, pg_size_pretty(pg_total_relation_size(relid)) FROM
   pg_stat_user_tables WHERE relname IN ('audit_logs','notifications','imputations');` — medido 15-25 s por millón de
   filas (PostgreSQL 16 en Docker); contar con hasta 1 minuto por millón. Comprobar que hay libre al menos el tamaño
   total de las tres (se duplican mientras dura).
2. Parar `api`, `worker` y `beat` (`docker compose stop api worker beat`), dejar `postgres` arriba.
3. `setup update` o el servicio `migrate` (`alembic upgrade head`), con el dueño del esquema y **directo a
   PostgreSQL**, no por PgBouncer (su `statement_timeout` cortaría la copia).
4. Comprobar: `SELECT inhparent::regclass, count(*) FROM pg_inherits WHERE inhparent IN ('audit_logs'::regclass,
   'notifications'::regclass, 'imputations'::regclass) GROUP BY 1;` y `SELECT count(*) FROM audit_log_chain_heads;`
   (una fila por empresa con auditoría). Arrancar de nuevo.

Si se para con «filas encadenadas de audit_logs sin created_at», no ha tocado nada: revisarlas a mano. Con
`PARTICIONES_CONSERVAR_TABLA_ANTERIOR=1` quedan `<tabla>_antes_386` (borrar a mano tras comprobar: fuera de la
retención y de la purga). Vuelta atrás: `alembic downgrade 385_resumenes_precalculados` (misma ventana, 33-42 s por
2,3 millones de filas medido). Detalle: CHANGELOG del 22-12-2026 y docs/RENDIMIENTO.md.

Migraciones con volumen (PENDIENTE 79, piezas 6 y 7): `scripts/migrar.py` (setup y servicio `migrate`) migra con
`lock_timeout` = `MIGRATION_LOCK_TIMEOUT_MS` (5 s): si una migración no consigue el bloqueo de una tabla porque hay
transacciones largas, no deja a la aplicación en cola detrás de ella; se deshace y se reintenta desde la última
revisión aplicada (`MIGRATION_LOCK_RETRIES` = 5, esperas de 15, 30, 60… s). Si se agotan, el setup para con el error:
repetir en una hora tranquila o subir el límite. Al acabar avisa de los **índices inválidos** (un
`CREATE INDEX CONCURRENTLY` cortado); se rehacen con `python -m app.db.mantenimiento reindexar` o en la pasada
semanal. Quien lance `alembic upgrade` a mano no tiene ese límite: usar `scripts/migrar.py` o
`PGOPTIONS="-c lock_timeout=5000"`. Medido a ×10 (demo de 10 años multiplicada, 2,9 GB): de la 340 a la cabeza, 47-97 s (caché caliente / fría), de
los que solo ~3 s bloquean escrituras (docs/RENDIMIENTO.md «Migraciones seguras con volumen»).

La migración 377 (facturas rectificativas) añade columnas a `invoices` y `cobros` sin reescribirlas y crea sus dos índices
con `CONCURRENTLY`; solo hay un bloqueo breve al añadir las dos claves ajenas. `downgrade` quita las columnas; las rectificativas ya emitidas quedan como
facturas negativas sin enlace con su original, así que haz copia antes.

La migración 374 pone autovacuum propio a las tablas grandes (`AUTOVACUUM_*`; solo catálogo, no bloquea). Si se
cambian esos ajustes después: `python -m app.db.mantenimiento autovacuum`. Comprobar:
`SELECT relname, reloptions FROM pg_class WHERE reloptions::text LIKE '%autovacuum%';`. Tamaño por tabla:
`python -m app.db.mantenimiento tamanos` o Ajustes → Estado del sistema (superadmin).

| Revisión | Qué hace | ¿Lenta o con bloqueos en PostgreSQL? |
|---|---|---|
| 158 `obligaciones_asc606_precio_y_metodo` | Añade a `rev_obligations` tres columnas que admiten nulos: `method`, `standalone_price` y `notes`. | Rápida: solo cambia el catálogo. |
| 159 `jira_una_sola_configuracion` | Añade `sd_jira_configs.usar_para_tareas` (`NOT NULL DEFAULT false`). Pasa la conexión Jira de tareas de `app_settings` (`jira_url`, …) a una fila de `sd_jira_configs` y borra esos `app_settings`. Las filas globales solo se asignan si hay una única organización. | Rápida. El default constante no reescribe la tabla (PG ≥ 11). Recorre pocas filas. |
| 160 `mfa_un_solo_sistema` | Añade `users.mfa_verified_at`. Copia el TOTP de `mfa_configs` a `users` y rehace `mfa_backup_codes` por `user_id`. **Borra `mfa_configs`**. Es irreversible. | Rápida (tablas pequeñas). `DROP TABLE` y la recreación de `mfa_backup_codes` toman un bloqueo exclusivo breve. |
| 161 `jira_hub_a_jira_config` | Pasa las credenciales Jira de `integration_configs` (tipo `jira`) a `sd_jira_configs`. Desactiva la fila antigua y borra su token. | Rápida (pocas filas). |
| 162 `perfil_semantico_por_organizacion` | Rellena `sem_profiles.organization_id` con la organización del usuario. Quita el único de `user_id` y crea el único `(user_id, organization_id)`. | `UPDATE` de toda la tabla. El índice y el único se crean **sin** `CONCURRENTLY`, así que bloquean las escrituras en `sem_profiles` mientras se construyen. Es una fila por usuario: en la práctica, segundos. |
| 163 `indices_de_claves_ajenas_calientes` | Crea 12 índices en claves ajenas muy filtradas (`sd_tickets.requester_client_id`, `tasks.parent_task_id`, …). | `CREATE INDEX CONCURRENTLY IF NOT EXISTS` dentro de `autocommit_block`. **No bloquea** lecturas ni escrituras, pero lee la tabla dos veces y espera a que acaben las transacciones abiertas. En tablas grandes, minutos. |
| 164 `paridad_postgres_e_indices_de_claves_ajenas` | (1) Pone a NULL los `budgets.cliente_id` huérfanos y crea la clave ajena `fk_budgets_cliente_id_clients` (`ON DELETE SET NULL`). (2) Crea hasta 319 índices: 2 de paridad en `budgets` y 317 en claves ajenas. | (1) `ALTER TABLE … ADD CONSTRAINT` sin `NOT VALID`: mientras valida, bloquea las escrituras en `budgets` (y en `clients`), lo que dura proporcional a `budgets`. (2) Igual que la 163, `CONCURRENTLY`, sin bloquear, uno tras otro. **Es la más lenta**: el tiempo total es la suma de leer cada tabla afectada. |
| 165 `motor_de_politicas_y_flujos` | Motor común de políticas (tarea #26). Crea `politicas`, `politica_reglas`, `tablas_de_referencia`, `tabla_de_referencia_filas`, `politica_evaluaciones` y `approval_request_steps`. Añade `approval_steps.kind` (`approve`/`inform`, por defecto `approve`) y `approver_level`, `approval_workflows.diagrama`, `approval_requests.contexto`, `approval_decisions.step_ref` y `expenses.country`/`city`. | Rápida: tablas nuevas y columnas que admiten nulos o llevan un default constante. |
| 166 `gastos_sobre_el_motor_de_politicas` | Gastos sobre el motor (tarea #27). Añade `expenses.attendees` y `trip`, `expense_attachments.document_type`, `users.grade` y `tablas_de_referencia.uso`. **Datos:** cada fila de `expense_policies` pasa a ser una política publicada del dominio `gastos` con el mismo comportamiento (tope por gasto o diario, justificante, justificación) y después **borra `expense_policies`**. **Cambio de comportamiento:** los importes se comparan en la moneda por defecto de la empresa (`DEFAULT_CURRENCY`), convirtiendo al tipo de cambio de la fecha del gasto; antes se comparaba la cifra sin mirar la moneda. El `downgrade` rehace `expense_policies` desde las políticas migradas. | Rápida (pocas filas). |
| 167 `ausencias_reglas_turnos_y_documentos` | Ausencias gobernadas por reglas (tarea #25). Tablas nuevas de tipos de ausencia y de documento, requisitos, turnos, patrones y cuadrante, huecos y reservas de cupo (lista de espera), documentos, eventos y acceso especial. En `absences`, `type` pasa de enum a `VARCHAR(50)` (se borra el tipo `absencetype`), el estado gana `waitlisted` y entran `absence_type_id`, `shift_id`, `substitute_id`, `unit`, `amount`, los medios días, `hours` y `requested_at`. **Datos:** en cada empresa crea los siete tipos anteriores (mismas claves) y tres tipos de documento, y enlaza cada ausencia con su tipo. **No crea cupos ni requisitos**: los configura cada empresa, o «Cargar ejemplos», que nunca se aplica sola. | `ALTER TYPE … ADD VALUE` va en `autocommit_block`. El cambio de tipo de `absences.type` **reescribe la tabla** con bloqueo exclusivo, y sus tres índices nuevos se crean sin `CONCURRENTLY` (bloquean las escrituras en `absences`). Proporcional al tamaño de `absences`: en la práctica, segundos. |
| 168 `indice_unico_procesos_bpmn` | Índices únicos `uq_bpmn_processes_org_key` sobre (`organization_id`, `key`) y `uq_bpmn_processes_key_global` sobre `key` donde `organization_id IS NULL`. **Antes** renombra las claves duplicadas: conserva la de la fila más antigua y añade `_dup_<n>` a las demás. No borra ni desactiva nada, y el sufijo no se revierte en el `downgrade`. | `CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS` en `autocommit_block`: no bloquea (mismas precauciones que la 163 y la 164, abajo). Tabla pequeña. |
| 169 `bpmn_decisiones_y_codigos_de_error` | Añade `bpmn_instance_steps.wait_kind` (lo rellena en los pasos existentes) y `bpmn_instances.error_code`/`error_params`. **Cambio de comportamiento:** una compuerta exclusiva sin condiciones pasa a ser una decisión que toma una persona desde la bandeja; antes la instancia fallaba en ella. | Rápida: columnas que admiten nulos y un `UPDATE` de los pasos. |
| 170 `alm_titulares_ciclo_y_costes` | Licencias y hardware, fases 1 y 3: `alm_license_assignments` se amplía en el sitio (mismos ids) y pasa a ser la asignación universal (recurso licencia o activo; titular persona, proyecto, departamento, cliente o dispositivo; modo, estado, intervalo, aprobación, coste). **Renombra columnas** (`user_id` → `holder_user_id`, `project_id` → `holder_project_id`, `asset_id` → `holder_asset_id`, `expires_at` → `valid_to`) y convierte `is_active` en `status`. Migra los datos: cada activo con `assigned_to_id` recibe su asignación vigente. | Con datos: renombra y reescribe asignaciones y activos (tablas pequeñas en la práctica); en una hora de poca carga. |
| 171 `alm_uso_real` | Licencias y hardware, fase 2 (uso real). Crea `alm_uso_conexiones`, `alm_uso_sincronizaciones`, `alm_uso_evidencias`, `alm_uso_mapeos`, `alm_uso_derechos`, `alm_uso_niveles`, `alm_uso_ajustes`, `alm_uso_recuperaciones` y `alm_software_no_controlado`. No toca tablas existentes. Depende de la 170 (`alm_titulares_ciclo_y_costes`). | Rápida: solo tablas nuevas. |
| 172 `alm_altas_bajas_y_autoservicio` | Licencias y hardware, fase 4: tablas nuevas `alm_kits`, `alm_kit_elementos`, `alm_propuestas_de_kit`, `alm_bajas`, `alm_devoluciones`, `alm_items_de_catalogo` y `alm_peticiones`. No toca tablas existentes; idempotente. | Rápida: solo tablas nuevas. |
| 173 `proyectos_planificador_y_hub` | Proyectos: columnas nuevas en `tasks` (progreso, restricciones y camino crítico), `task_dependencies` (`link_type`, `note`), `gantt_baselines` (`is_current`; `schedule_snapshot` admite NULL), `saved_filters` y `template_tasks`; tablas nuevas `gantt_baseline_tasks`, `evm_snapshots` (curva S diaria), `portfolio_criteria`, `portfolio_gates`, `portfolio_proposals` y las dependencias de tareas de plantilla. | Rápida en general: columnas que admiten nulos e índices nuevos; algún `UPDATE` pequeño de rellenado. |
| 174 `service_desk_mercado` | Service Desk, mejoras de mercado: tablas nuevas `sd_service_item_tasks` (pasa a ellas el JSON `fulfillment_tasks`, que queda vacío), `sd_sla_rules`, `sd_ola_targets`, `sd_ticket_lifecycles` (+ estados y transiciones), `sd_channel_conversations`, `sd_channel_messages`, `sd_ci_classes` y `sd_portal_assistant_actions`; columnas nuevas como `sd_service_items.approval_mode`. | Rápida: tablas nuevas y columnas que admiten nulos; copia las tareas de ejecución existentes. |
| 175 `traduccion_en_tiempo_real` | Traducción en tiempo real. Crea `translation_cache`, `message_translations`, `translation_glossary_terms` y `sd_kb_article_translations`. Añade columnas que admiten nulos: `sd_tickets.language`, `system_template` y `system_params`, `sd_ticket_comments.language` y `sd_channel_messages.language`. No mueve datos. El downgrade borra las tablas, las columnas, los ajustes `TRANSLATION_*` y las credenciales `deepl`/`azure_translator`. | Rápida: tablas nuevas y columnas que admiten nulos. |
| 177 `portal_idiomas_restos` | Portal en 8 idiomas: `sd_ticket_comments.system_template` y `system_params` (comentarios automáticos con plantilla, pintados en el idioma de cada lector). Datos: añade el canal `portal` a cada valor guardado no vacío de `TRANSLATION_CHANNELS` en `app_settings`. | Rápida: columnas que admiten nulos y un `UPDATE` de pocas filas de `app_settings`. |
| 178 `externos_como_internos` | Externos como internos: columnas nuevas en `subcontractor_workers` (`has_access`, `access_until`, `internal_owner_id`, `access_expiry_notified_at`), `subcontractor_assignments` (`project_member_id`, `is_active`, `ended_at`, `consumption_alert_pct`) y `subcontractor_timelogs` (`worker_id`, `source`). Datos: `access_until` = `available_until` en los trabajadores existentes. | Rápida: tablas pequeñas, columnas que admiten nulos y rellenado de pocas filas. |
| 179 `canales_tiempo_real` | Canales en tiempo real: `sd_channel_conversations` (`client_read_at`, `agent_read_at`, `last_inbound_at`), `sd_channel_messages` (`ticket_comment_id`, `attachment_document_id`, `delivery_status`) y `sd_portal_assistant_actions.engine`. Rellena `last_inbound_at` con el último mensaje entrante. | Rápida: columnas que admiten nulos y un `UPDATE` sobre las conversaciones de canal. |
| 180 `turnos_y_ausencias_por_horas` | Horario efectivo: tablas nuevas `jornadas_laborales`, `asignaciones_de_jornada` y `movimientos_de_saldo`; columnas nuevas en `users` (`office_id`, `hire_date`, `employment_type`), `turnos` (`tramos`, `pausa_minutos`) y `tipos_de_ausencia` (modo por horas). | Rápida: tablas nuevas y columnas que admiten nulos o con valor por defecto. |
| 181 `versiones_avisos_y_catalogo` | Tabla nueva `portal_content_translations`: versión revisable (`draft` → `in_review` → `published` / `rejected`) de un aviso o del nombre y la descripción de una categoría o servicio del catálogo en un idioma del portal. Sin datos. | Rápida: solo una tabla nueva. |
| 182 `comentarios_de_canal_y_festivos_por_empresa` | `sd_ticket_comments.edited_at` y `retracted_at` (mensajes editados o borrados en su canal de origen). Datos: copia cada festivo sin empresa a cada empresa que no lo tenga y borra el original sin empresa. **El `downgrade` no deshace la copia de festivos.** | Rápida: columnas que admiten nulos y copia de pocas filas de `holidays`. |
| 183 `contacto_principal_correlacionado` | Contacto principal de la ficha de cliente correlacionado con `client_contacts`: por cada cliente activo crea el contacto principal que falte, deja un único principal y hace que la ficha (`contact_*`) lo refleje. Solo datos, más un índice. | Proporcional al nº de clientes y contactos; en una hora de poca carga. |
| 184 `horas_extra` | Tablas nuevas `config_horas_extra`, `peticiones_de_horas_extra`, `eventos_de_horas_extra` y `presupuestos_de_horas_extra`. No crea configuración: sin fila el módulo está desactivado y la imputación se comporta como antes. El `downgrade` borra las cuatro tablas con sus datos. | Rápida: solo tablas nuevas. |
| 185 `ajustes_generales_una_fuente` | Solo datos: `/settings/general` pasa a leer y escribir las claves de ejecución `DEFAULT_CURRENCY`, `DEFAULT_TIMEZONE`, `DEFAULT_LANGUAGE` y `DEFAULT_WORKING_HOURS_PER_DAY`; copia el valor que una empresa cambió en las filas `app_settings` antiguas (`currency`, `timezone`, `language`, `work_hours_per_day`) a su clave de ejecución si aún no tenía una. No copia las filas globales. | Rápida: pocas filas de `app_settings`. |
| 186 `catalogos_de_tipo_sector_y_categoria` | `projects.project_type`, `clients.industry` y `expenses.category` dejan de ser enums de BD (`projecttype`, `clientindustry`, `expensecategory`) y guardan la clave (`VARCHAR(50)`) de su catálogo editable por empresa. Tablas nuevas `custom_client_industries` y `custom_expense_categories`, con sus semillas globales; siembra `custom_project_types` si está vacía. | **Lenta en PostgreSQL:** `ALTER COLUMN ... TYPE VARCHAR(50) USING ...::text` reescribe `projects`, `clients` y `expenses` con bloqueo exclusivo: en una hora de poca carga. |
| 188 `asistente_de_reuniones` | Asistente de reuniones: `ai_meetings.status` pasa a 30 caracteres y a los estados nuevos (`processing` → `procesando`, `done` → `lista`, `failed` → `error`), con columnas de origen, plataforma, bot, consentimiento, retención de audio y transcripción, acta y llamada del chat; `ai_meeting_actions.ticket_id`; tablas nuevas `ai_meeting_participants`, `ai_meeting_segments`, `ai_meeting_translations`, `ai_meeting_audio`, `ai_meeting_events` y `ai_meeting_user_prefs`. | Rápida en general: tablas nuevas y un `UPDATE` de los estados de `ai_meetings`. |
| 189 `proveedores_y_externalizacion` | Proveedores y externalización: columnas nuevas en `subcontractors` (tipo, modalidades, ciclo de vida, riesgo, revisión, baja), `tasks` (`supplier_id`, `supplier_work_package_id`) y `subcontractor_invoices` (`created_by`, `contract_id`); tablas nuevas `supplier_contracts`, `supplier_services`, `supplier_work_packages`, `supplier_pricing_lines`, `supplier_reports`, `supplier_statements`, `supplier_usage_records`, `supplier_documents`, `supplier_risk_assessments`, `supplier_access_grants` y catálogos propios. | Rápida: tablas nuevas y columnas que admiten nulos. |
| 190 `cmdb_software_y_vulnerabilidades` | CMDB de software: 15 tablas nuevas (`sw_products`, `sw_versions`, `sw_components`, `sw_sbom_imports`, `sw_product_licenses`, `sw_instances`, `sw_instance_relations`, `sw_config_snapshots`, `sw_baselines`, `sw_vulnerabilities`, `sw_vulnerability_affects`, `sw_findings`, `sw_vuln_exceptions`, `sw_sync_runs`, `sw_config`). No toca tablas existentes; el `downgrade` las borra con sus datos. | Rápida: solo tablas nuevas. |
| 191 `proveedores_portal_y_aprobacion` | Portal del proveedor, aprobación por importe y fuentes de medición: solo columnas nuevas (`subcontractor_workers.supplier_portal`, `supplier_services.metering_*`, `supplier_usage_records.detail` y `source_system`, `supplier_reports.report_type` y `attachments`, entre otras); ninguna tabla nueva. | Rápida: columnas que admiten nulos o con valor por defecto. |
| 192 `textos_por_clave_y_cierre` | Textos guardados por clave: `sd_ticket_history.new_value_key` y `new_value_params`, `sd_autonomous_playbook_executions.resolution_note_key` y `resolution_note_params`. El texto escrito sigue como respaldo. | Rápida: columnas que admiten nulos. |
| 193 `clientes_internos` | Clientes internos (showback/chargeback): `clients.kind` (`externo` por defecto, `NOT NULL`) e `internal_type`, vínculos con la estructura (`department_id`, `area_id`, `cost_center_id`, `group_organization_id`), `business_owner_id` y columnas de finanzas internas (`finance_mode`, `cost_method`, `internal_rate_table_id`, `transfer_markup_pct`…). Las filas existentes quedan como externas. | Rápida: columnas con valor por defecto constante y un índice. |
| 194 `indice_de_riesgo` | Índice de riesgo y vulnerabilidades: tablas nuevas `sw_risk_snapshots`, `sw_compensating_controls`, `sw_exploit_events`, `sw_saved_views` y `sw_risk_alert_log`; columnas nuevas `sw_config.risk_settings`, `sw_findings.detected_by`, `exploit_attempts`, `last_exploit_at`, `risk_points` y `sw_instances.exposure_source`. Idempotente; el `downgrade` borra lo nuevo con sus datos. | Rápida: tablas nuevas y columnas que admiten nulos. |
| 195 `flujo_de_demanda` | Flujo de demanda configurable por empresa: 8 tablas nuevas (`demand_request_types`, `demand_flows`, `demand_requests`, `demand_step_states`, `demand_transitions` con hash encadenado, `demand_field_versions`, `demand_documents`, `demand_comments`), todas con `organization_id`. | Rápida: solo tablas nuevas. |
| 196 `auditoria_2026_11_22` | (1) Columnas: `collaboration_audit_events.hash_version` (`NOT NULL DEFAULT 'v1'`), `client_documents.signed_pdf_sha256`, `collaboration_webhooks.secret_token_hash` (se rellena con el SHA-256 del secreto existente) y `automation_events.idempotency_key` con índice único `uq_automation_events_org_idempotency` (empresa, clave). (2) **Borra** 6 tablas sin modelo ni uso: `ai_anomalies`, `oauth_states`, `subcontractor_worker_skills`, `imputation_snapshots`, `whatif_tasks`, `wiki_export_jobs` (0 filas medidas en local; el `downgrade` las recrea vacías). (3) `ondelete` en las 171 claves ajenas a `users.id` que no lo tenían: 159 `SET NULL`, 8 `RESTRICT` (autorías obligatorias: aprobaciones, evaluaciones, votos del CAB, horas de ticket, planes de desarrollo, 360) y 4 `CASCADE` (datos de la propia persona). **Cambio de comportamiento:** el borrado definitivo de un usuario con historial protegido lo anonimiza (supresión RGPD) en vez de borrarlo. | PostgreSQL: suelta y recrea cada clave con su nombre (valida las filas: segundos con volúmenes normales). SQLite: recrea las ~140 tablas afectadas (`batch_alter_table`); medido sobre la base local: ~1 min, mismas filas en las 533 tablas, mismos índices, `foreign_key_check` vacío. `scripts/migrar.py` copia la base antes (es destructiva). |
| 197 `dinero_numeric` | 79 columnas de dinero de `Float` a `Numeric`: importes `Numeric(18,2)`, tarifas, tipos de cambio, precios unitarios y costes de IA `Numeric(18,6)` (tipos `Money`/`Rate` de `app/models/money.py`). Redondea los valores a esos decimales. Python sigue recibiendo `float`. 10 columnas del plan se descartan por no ser dinero (ver docstring). | PostgreSQL: `ALTER COLUMN ... TYPE NUMERIC USING round(...)` reescribe cada tabla con bloqueo exclusivo (incluidas `users` y `projects`): en una hora de poca carga. SQLite: recrea 46 tablas. |
| 198 `cambios_estandar_y_portal` | (1) Tabla nueva `sd_standard_change_models` (catálogo de cambios estándar por empresa, A-SD19) y `sd_change_requests.standard_model_id` (clave a ella, `ON DELETE SET NULL`, con índice). Los cambios existentes quedan sin modelo: un `standard` aún sin aprobar irá al CAB al enviarse. (2) `client_users.must_change_password` (`NOT NULL DEFAULT false`): el portal obliga a cambiar la contraseña generada por el sistema (alta y «Reenviar acceso»); las filas existentes quedan en `false`. (3) `ai_meeting_user_prefs`: el único `uq_ai_meeting_user_prefs_user` (user_id) pasa a `uq_ai_meeting_user_prefs_org_user` (organization_id, user_id). El `downgrade` lo deshace todo (vuelve al único por persona: falla si alguien tiene preferencias en dos empresas). Medido en una copia de la base local (23-11-2026): 195→198 sin errores, mismas 2 747 filas; bajada a 197 y subida de nuevo, mismos conteos en las 534 tablas; `alembic heads`: una cabeza. | Rápida: tabla nueva, columnas con valor por defecto constante e índices. SQLite recrea `sd_change_requests`, `client_users` y `ai_meeting_user_prefs` (`batch_alter_table`). PostgreSQL: el único nuevo de `ai_meeting_user_prefs` bloquea esa tabla (pequeña) mientras se crea. |
| 200 `esquema_pendiente_auditoria` | Lo que la auditoría 2026-11-22 dejó como «migración necesaria» (informes 01-03). (1) Columnas nuevas, todas NULL: `subcontractor_invoices.approved_by` (FK `users`, `SET NULL`) y `approved_at`; `contracts.currency` (vacía = moneda de la empresa); pares clave/datos de textos (`texto_clave`/`texto_params` en `grc_sod_rules`, `issue_types`, `workflow_states`, `workflow_transitions`, `approval_groups`; `*_key`/`*_params` en `sd_sla_events.note`, `alerts.title`/`description`, `invoices.notes`, `rev_entries.description`, `timesheets.review_notes`; `sprint_plans.ai_reasoning_params`). (2) `notificationtype` + `milestone_approved`/`milestone_rejected` (PostgreSQL: `ALTER TYPE … ADD VALUE` en bloque autocommit, antes de la transacción). (3) Tablas nuevas `sd_voice_sessions`, `sd_ticket_hold_snapshots`, `sd_dynamic_form_rules`, `sd_dynamic_form_rule_history`, y **movimiento de datos** desde `app_settings` (`sd.voice_agent.sessions`, `sd.ticket.pending_snapshot.*`, `sd.dynamic_forms.*`): número y transcripción de voz se **cifran** con `SECRET_KEY` (haz la copia y no cambies la clave a la vez); cada clave se borra solo tras copiarla; lo que no se puede copiar (sin empresa, ticket inexistente) se queda y sale en el log `alembic.200`. (4) `invoices.tax_rate`, `recurring_invoices.tax_rate` → `NUMERIC(18,6)`, `rev_obligations.standalone_price` → `NUMERIC(18,2)`. (5) `org_id` → `organization_id` en 11 tablas (ABAC, guardarraíles de IA, seguridad) con sus índices `ix_*`. (6) `integration_connectors`: únicos de `name`/`slug` sustituidos por `UNIQUE (organization_id, slug)` + único parcial de `slug` con `organization_id IS NULL`. (7) Relleno de `organization_id` NULL desde `project_id`/`ticket_id`. (8) **440 FK** con `ON DELETE` explícito (hacia `organizations` `CASCADE`; columna nullable `SET NULL`; si no, `RESTRICT`). El `downgrade` lo deshace todo y devuelve los datos a `app_settings` (la voz, descifrada); no deshace el relleno (7) ni el redondeo (4). Medido en una copia de la base local (23-11-2026): 195→199 en 22,5 s y 199→200 en 5,3 s (sembrando blobs de prueba, 11,6 s); 540→544 tablas, 2 766 filas antes y después (una clave de `app_settings` pasa a `sd_dynamic_form_rules`); 440 FK cambiadas, `integrity_check` y `foreign_key_check` limpios; bajada a 199 con los mismos conteos en las 540 tablas y los blobs de vuelta; subida otra vez y `scripts/comprobar_esquema.py` en verde; `alembic heads`: una cabeza. | SQLite: las FK se cambian reescribiendo la cláusula en `sqlite_master` (`writable_schema`, sin recrear tablas) y se comprueba con `integrity_check`; recrea solo `integration_connectors`, `invoices`, `recurring_invoices` y `rev_obligations` (`batch_alter_table`). PostgreSQL: cada FK es `DROP CONSTRAINT` + `ADD … NOT VALID` (bloqueo breve `SHARE ROW EXCLUSIVE` en hija y padre) + `VALIDATE` (recorre la hija con `SHARE UPDATE EXCLUSIVE`: no para escrituras); 440 FK sobre ~350 tablas: en bases grandes, lánzala en hora de poca carga. Los `ALTER COLUMN … TYPE` de (4) reescriben `invoices`, `recurring_invoices` y `rev_obligations` con bloqueo exclusivo (tablas medianas). Si una FK no valida (filas huérfanas), queda `NOT VALID` y lo avisa el log; límpialas y lanza `VALIDATE CONSTRAINT`. Tras el upgrade, `python -m app.db.rls` rehace las políticas (las 11 tablas renombradas ya usan `organization_id`). |
| 201 `cadena_colaboracion_y_cronometro` | (1) C5 del informe 02 (auditoría 2026-11-22): `collaboration_audit_events.hmac` y `key_id` (VARCHAR(64), NULL). Las filas nuevas de la cadena de colaboración guardan el HMAC con la clave activa del llavero (`key_management`) y su `kid`; la verificación usa la clave de ese `kid` (si el llavero ya la podó, la fila sale en `unverifiable`, no como rotura). Las filas anteriores se quedan con NULL y se verifican por `integrity_hash` (v1/v2) como antes. (2) M31: índice único parcial `uq_timer_sessions_un_activo_por_usuario` en `timer_sessions(user_id) WHERE ended_at IS NULL` (un cronómetro abierto por persona). Antes de crearlo **cierra los duplicados** (deja abierto el más reciente de cada persona; al resto `ended_at` = ahora, sin imputación) y lo cuenta en el log `alembic.201`. El `downgrade` quita el índice y las columnas (no reabre los cronómetros cerrados). Medido en una copia de la base local (23-11-2026): 195→201 sin errores; 2 filas en `collaboration_audit_events` y 0 en `timer_sessions` (0 duplicados abiertos), mismos conteos tras subir, bajar a 200 y volver a subir; `integrity_check` limpio y `scripts/comprobar_esquema.py` en verde; con 3 cronómetros abiertos sembrados para una persona, cierra 2 y el índice rechaza un cuarto; `alembic heads`: una cabeza. | Rápida. SQLite: `ADD COLUMN` (el `downgrade` recrea `collaboration_audit_events`). PostgreSQL: `ADD COLUMN` NULL sin reescritura; el `CREATE UNIQUE INDEX` bloquea escrituras en `timer_sessions` mientras se crea (tabla pequeña). |
| 214 `grabacion_con_consentimiento` | Grabación con consentimiento de las llamadas con clientes del portal ([portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md) §11): tabla nueva `portal_call_recording_consents` (evidencia de cada consentimiento: quién, cuándo, llamada, texto y su huella, idioma, IP, navegador, retirada). La grabación y la transcripción reutilizan `collaboration_recordings`/`collaboration_transcripts`. **Aditiva.** Deshacer: borra la tabla. | Rápida: tabla nueva. |
| 215 `motor_analitico` | Motor analítico ([MOTOR_ANALITICO.md](MOTOR_ANALITICO.md)): diez tablas `analitica_*`, vistas de solo lectura `ana_v_*` (en PostgreSQL con `security_barrier` y filtro por empresa) y rol sin login `contecflow_analitica` (sección E). **Datos:** copia, con los mismos ids, `ask_data_examples` (inactivos), `ask_data_conversations` y `ask_data_turns` a `analitica_*`; las de origen no se tocan (las borra la 218). Deshacer real: borra vistas, rol y tablas. | Proporcional al historial de Ask-the-Data (un `INSERT` por fila). Si el usuario de la migración no puede crear roles, sigue sin él (lo avisa Admin). |
| 216 `retirar_conector_analitico_externo` (revisión `216_retira_conector_ext`) | Retira el conector con el producto externo de analítica: **borra** sus credenciales en `integration_credentials`, su registro de llamadas en `conector_llamadas` y sus ajustes guardados. No toca `audit_logs`. **Destructiva e irreversible** (`downgrade` vacío). | Rápida. Hace copia previa (`copia_antes_de_migrar`). |
| 217 `cierres_multitenant` | Cierres del aislamiento entre empresas ([seguridad/multitenant.md](seguridad/multitenant.md) §5-§6): tablas nuevas `vinculos_de_bot`, `codigos_de_verificacion`, `identificadores_verificados`, `enlaces_de_estado_de_proyecto` y `bi_embed_tokens`. **Datos:** copia a `bi_embed_tokens` los tokens de BI embebido aún vigentes del JSON de ajustes. **Cambio de comportamiento:** los enlaces públicos de estado de proyecto emitidos antes dejan de valer (máximo 72 h). Deshacer: borra las cinco tablas. | Rápida. |
| 218 `retira_ask_data` | F4 del motor analítico: vuelve a copiar lo que falte de `ask_data_*` a `analitica_*`, **comprueba fila a fila (para sin borrar si no cuadra)**, pasa bloqueos legales y políticas de retención de `ask_data_conversations` a `analitica_conversaciones`, cambia la ruta de IA `ask_the_data` → `analitica`, borra los ajustes `ASK_DATA_*` y los de los constructores retirados y **borra las tres tablas `ask_data_*`**. Destructiva. Deshacer: recrea las tablas vacías (los datos siguen en `analitica_*`). | Proporcional a lo que falte por copiar. Hace copia previa. |
| 219 `catalogo_unico_bi` | F5 del motor analítico: `analitica_metricas.capacidad_requerida`; la sensibilidad de campo del BI (`bi.governance.field_sensitivity`) de las columnas de la capa semántica pasa a `analitica_columnas.sensibilidad` y sale del JSON. **Aditiva** (columna) con datos movidos entre ajustes y catálogo. Deshacer: quita la columna (la sensibilidad movida se queda en el catálogo). | Rápida. |
| 220 `acceso_de_superadmin` | Superadmin con empresa elegida ([seguridad/multitenant.md](seguridad/multitenant.md) §5.1): tablas nuevas `accesos_de_superadmin` (motivo, caducidad, IP, cierre) y `lecturas_de_superadmin` (contador de la franja). **Aditiva.** Deshacer: borra las dos tablas (lo volcado en `audit_logs` se queda). | Rápida. |
| 221 `informes_y_programas_unicos` | Generador único de informes y un solo almacén de programas ([MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) §15): columnas nuevas en `report_definitions` (`clave`, `definicion`) y `scheduled_reports` (formato, canales, cron, foto, cambios, errores). **Datos:** los programas y plantillas de entregas de BI guardados en `app_settings` pasan a filas (mismos ids) y esos ajustes se borran tras copiarlos. Idempotente. Deshacer: quita las columnas. | Rápida (ajustes y programas: pocas filas). |
| 222 `gestor_documental` | Gestor documental F1 ([DOCUMENTOS.md](DOCUMENTOS.md)): tablas nuevas `documentos_tipos`, `documentos_carpetas`, `documentos_permisos` y `documentos_enlaces`; columnas nuevas en `documents`, `document_versions` y `document_permissions`. **Datos:** por empresa, los 8 tipos de la categoría fija y la carpeta raíz; cada documento a la carpeta de su proyecto o cliente; estado de cada versión. Sin ampliar accesos. Deshacer real: quita columnas y tablas. | Proporcional a `documents` y `document_versions`. En SQLite, `batch_alter_table`. |
| 223 `retira_gestor_documental_externo` (revisión `223_retira_gestor_externo`) | Retira el conector con el gestor documental externo: **borra** sus credenciales, sus ajustes guardados, la tabla `conector_llamadas` y la política de retención y los bloqueos del tipo `connector_calls`. No toca `audit_logs`. **Destructiva e irreversible** (`downgrade` vacío). | Rápida. Hace copia previa. |
| 224 `indice_de_conocimiento` | Índice de conocimiento común y preguntas con cita ([DOCUMENTOS.md](DOCUMENTOS.md) §15-§24): tablas nuevas `conocimiento_fragmentos`, `conocimiento_indexados` y `conocimiento_preguntas`. Solo PostgreSQL: columna generada `tsv` con índice GIN y, si la extensión `vector` está disponible, `embedding_vec` (sección F). **Aditiva**, sin datos (los documentos se indexan con la tarea `conocimiento-reintentar`). Deshacer: borra las tres tablas. | Rápida; el índice GIN se crea vacío. |
| 225 `auditorias` | Crea las 20 tablas del módulo Auditorías (`frm_*`, `aud_*`). Copia `cert_auditorias`, `cert_hallazgos`, `cert_acciones`, `cert_accesos` y `cert_accesos_registro` a `aud_*` con los mismos ids, **comprueba fila a fila (para sin borrar si no cuadra)**, mueve la FK de `cert_paquetes.acceso_id` a `aud_accesos` y **borra las 5 tablas de origen**. Deshacer: devuelve las filas, salvo que el módulo ya tenga datos propios (`AUDITORIAS_DESHACER_DESCARTANDO=1` para descartarlos). [docs/AUDITORIAS.md](AUDITORIAS.md) §3. | Rápida (copia fila a fila; pocas filas). Los `DROP TABLE` y el cambio de FK de `cert_paquetes` toman un bloqueo exclusivo breve. Hace copia previa (`scripts/copia_antes_de_migrar.py`: es destructiva). |
| 226 `fusion_de_conocimiento` | Gestor documental F4 ([DOCUMENTOS.md](DOCUMENTOS.md) §26): `ai_kb_articles` pasa a `sd_kb_articles` con los mismos ids (nunca pública) y se **borra**; se **borran** los vectores de la KB (`sd_kb_articles.embedding`, `embedding_vec` y sus índices HNSW); lo que quedaba en las 5 claves ajenas de `documents` pasa a `documentos_enlaces` y se **borran** esas columnas y la `category` (con el tipo `documentcategory` en PostgreSQL); se **borran** `enlaces_documentales` y `carpetas_documentales` del conector retirado. Destructiva. | Proporcional a la KB y a `documents`. En SQLite, `batch_alter_table`. Hace copia previa. |
| 227 `flujos_en_bpm` | Flujos de otros editores en el BPM ([BPM.md](BPM.md) §12): tabla nueva `bpm_flujos_origen` (vínculo definición ↔ proceso BPM, con huella y versión). **Aditiva**, sin datos (los procesos los crea la sincronización al arrancar). Deshacer: borra la tabla. | Rápida. |
| 228 `documentos_f5` | Gestor documental F5 ([DOCUMENTOS.md](DOCUMENTOS.md) §27): `conocimiento_preguntas.client_user_id` (preguntas del portal), tabla nueva `documentos_transcripciones` (STT de vídeo y audio; dato personal) y, solo en PostgreSQL, `conocimiento_fragmentos.tsv_idioma` con índice GIN. **Aditiva.** Deshacer: quita lo añadido. | Rápida. |
| 229 `duplicados_con_migracion` | Duplicados del bloque 3 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-02, D-03, D-04, D-20). Columnas nuevas (admiten nulos o con valor por defecto constante): `threaded_comments.origen`, `custom_fields.project_id` (FK `projects`, `CASCADE`, con índice) y `show_in_list`, `sla_calendars.is_default` y `origen`, `sla_calendar_holidays.country`. **Datos**, con los mismos ids y **comprobación fila a fila (para sin borrar si no cuadra)**: `task_comments` y `wiki_comments` → `threaded_comments`; los hilos de ticket de `threaded_comments` → `sd_ticket_comments` como notas internas (los de un ticket que ya no existe se quedan); `project_custom_fields`/`project_custom_field_values` → `custom_fields`/`custom_field_values`; `sla_schedules`/`sla_holidays` → `sla_calendars`/`sla_calendar_holidays`; `sw_saved_views` y `collaboration_saved_searches` → `saved_filters`. Después **borra las 8 tablas de origen** y las filas de ticket movidas. Deshacer: recrea las 8 tablas y devuelve lo copiado (lo creado después en el sistema único se queda allí; ver docstring). | Rápida (copia fila a fila; tablas pequeñas). Los `DROP TABLE` toman un bloqueo exclusivo breve; en SQLite el `downgrade` recrea `threaded_comments`, `custom_fields`, `sla_calendars` y `sla_calendar_holidays` (`batch_alter_table`). Hace copia previa (`scripts/copia_antes_de_migrar.py`: es destructiva). |
| 230 `bitacoras_en_auditoria_comun` | Duplicados D-15 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): copia `settings_audit_log`, `grc_audit_log` y `portal_conversation_audits` a `audit_logs` como bloque marcado (`metadata.importado_de`, `id_original`, `bloque`; id uuid5 determinista), las encadena **detrás** de la cabeza de cada empresa (la cadena existente no se reescribe), comprueba fila a fila y la cabeza previa, y solo entonces **borra las tres tablas**. Si algo no cuadra, para sin borrar. Deshacer: recrea las tres tablas y copia de vuelta todo lo de esos `resource` (las filas de `audit_logs` se quedan: son de solo añadir). | Proporcional a esas tres tablas (un `INSERT` y un `UPDATE` de encadenado por fila, en una transacción). `DROP TABLE` toma un bloqueo exclusivo breve de tablas que ya no usa nadie. |
| 231 `auditorias_f3` | Auditorías F3 ([AUDITORIAS.md](AUDITORIAS.md) §12): columnas e índices únicos nuevos en `aud_planes`, `aud_auditorias`, `aud_escalados` y `aud_configuracion` (banco de preguntas, rotación, ocurrencia del plan, aviso previo, interruptores). **Aditiva.** | Rápida. |
| 232 `duplicados_dudosos` | Duplicados dudosos y restos ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-04, D-16, D-28). Columna nueva `sla_calendars.cuenta_festivos_empresa` (`NOT NULL DEFAULT true`: los festivos de la empresa cuentan en el SLA). `notifications.resource_id` pasa de `VARCHAR(36)` a `VARCHAR(120)`. **Datos:** el token y el webhook de `slack_configs` pasan a `integration_credentials` (`slack.bot_token`, `slack.webhook_url`, `microsoft.teams_webhook`; cifrados con `app.core.encryption`, marcados `updated_by = migracion_232`), se comprueban y **se borran las dos columnas**; si una empresa ya tenía esa credencial con otro valor, no se pisa y **no se borran** (aviso en el registro). Las filas de `dashboard_notifications` con destinatario pasan a `notifications` (mismos ids, comprobadas) y se borran; **la tabla se borra solo si queda vacía** (las filas sin destinatario no las veía nadie y se quedan). Deshacer: real (recrea tabla y columnas y devuelve las filas). Destructiva. | Rápida: tablas pequeñas. Ampliar un `VARCHAR` no reescribe la tabla en PostgreSQL; la columna con default constante tampoco (PG ≥ 11). En SQLite, `batch_alter_table` recrea `notifications`, `slack_configs` y `sla_calendars`. |
| 233 `citas_de_nexusassist` | `ai_messages.citas` (JSON de citas sin extracto, [DOCUMENTOS.md](DOCUMENTOS.md) §27.4.1). **Aditiva.** | Rápida. |
| 234 `auditorias_f4` | Auditorías F4, sin conexión ([AUDITORIAS.md](AUDITORIAS.md) §13): `aud_configuracion.dias_copia_local` y `dias_descarga`; tabla nueva `aud_copias_sin_conexion`. **Aditiva.** | Rápida. |
| 235 `analitica_tipo_de_personal` | Motor analítico: rehace `ana_v_personas` y `ana_v_imputaciones` con `tipo_personal` (interno/externo) ([MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) §3.3). Solo vistas. Deshacer: vuelven sin la columna. | Rápida (vistas). |
| 236 `auditorias_f5` | Auditorías F5, externos y portales ([AUDITORIAS.md](AUDITORIAS.md) §14): columnas nuevas en `aud_accesos` (código por correo, intentos, bloqueo, sesión, idioma), `aud_auditorias` (ejecutor externo), `aud_respuestas`, `aud_evidencias`, `aud_configuracion` y `supplier_risk_assessments.auditoria_id`. **Aditiva.** | Rápida. |
| 237 `analitica_personas_con_bajas` | Motor analítico: `ana_v_personas` incluye a las personas dadas de baja (columnas `activa` y `estado`; [MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) §18.7). Solo vistas. | Rápida (vistas). |
| 238 `flujos_motor_comun` | Núcleo común de los motores de flujo ([propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md) paso 2; [propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-01 y D-18). Tabla nueva `votos_de_comite` (votos de los dos CAB: `comite` proyecto/itil, FK `change_requests` o `sd_change_requests` con `CASCADE`, votante con `RESTRICT`, CHECK de un solo cambio, índices). **Datos**, con los mismos ids y **comprobación fila a fila (para sin borrar si no cuadra)**: `cab_votes` (approve/reject/abstain → approved/rejected/abstained) y `sd_change_approvals` → `votos_de_comite`. Después **borra las 2 tablas de origen**. Deshacer: las recrea con sus índices, devuelve cada voto con su id y vocabulario, comprueba y borra `votos_de_comite`. Sin cambios de esquema en el resto del paso 2 (el registro de `workflow_executions` usa columnas que ya existían). | Rápida (tablas pequeñas). `DROP TABLE` con bloqueo exclusivo breve. Hace copia previa (`scripts/copia_antes_de_migrar.py`: es destructiva). Beat: la tarea nueva `flujos-reloj` sustituye a `bpmn-timers`, `process-approval-timeouts`, `sd-flujos-esperas`, `automatizaciones-cola-de-flujos` y `demanda-plazos` (reinicia beat para que tome el calendario nuevo). Ajuste nuevo `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` (apagado de serie). |
| 239 `auditorias_f6` | Auditorías F6: seis vistas `ana_v_*` del motor analítico sobre las tablas `aud_*` ([AUDITORIAS.md](AUDITORIAS.md) §15.1). Solo vistas. | Rápida (vistas). |
| 240 `flujos_en_motor_bpmn` | Flujos de automatización y diseñador del SD en el motor BPMN y retirada del motor viejo ([propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md) P4 y P6; [BPM.md](BPM.md) §15), y códigos `CR-` con una sola secuencia ([NUMERACION.md](NUMERACION.md) §1.1). **Aditiva** en el esquema: `bpmn_instances` + `origen_tipo`, `origen_id`, `objetivo_tipo`, `objetivo_id`, `importado_de` e índices `ix_bpmn_instances_origen`/`ix_bpmn_instances_objetivo`; `workflow_queue.bpmn_instance_id`; tabla nueva `flujos_motor_viejo` (M4 y M5, sembrada en `convivencia`). **Datos** (destructiva, comprobación fila a fila; para sin borrar si no cuadra, `MigracionNoCuadra`): la secuencia `portal_change_request` de cada empresa se une a `change_request` (queda el mayor valor; se crea con el formato `CR-001` si no existía) y se borra. **No** retira el motor viejo: lo hace la aplicación (reloj `flujos_retirada`, cada hora) cuando no le queda nada en curso, copiando su historial a `bpmn_instances` con los mismos ids y comprobándolo fila a fila; sus tablas quedan como histórico de solo lectura. Antes de actualizar no hace falta vaciar nada: lo que esté en curso termina en el motor viejo. **Deshacer real**: borra las copias de la retirada (`importado_de`), quita columnas, índices y tabla, y devuelve la secuencia del portal con el valor de la común (no repite códigos). |
| 241 `formularios_comunes` | Auditorías F7, parte 1 ([AUDITORIAS.md](AUDITORIAS.md) §16): `frm_preguntas.extra` y tabla nueva `frm_envios`. **Aditiva** (la copia de datos y la retirada van en la 242). | Rápida. |
| 242 `formularios_comunes_datos` | Auditorías F7 ([AUDITORIAS.md](AUDITORIAS.md) §16): los otros cinco formularios pasan al motor común (la 241 solo añade `frm_envios` y `frm_preguntas.extra`). Copia, con los mismos ids, las preguntas de `review_questions` y `performance_reviews.answers_json`, `criterios`/`preguntas` de `pir_plantillas` y `pir_revisiones`, `alm_actas.checklist`, `public_forms.fields_config` y `public_form_submissions.extra_fields`, los `fields` de `sd_dynamic_form_rules.regla_json` y los valores de los tickets (`app_settings` `sd.ticket.dynamic_fields.*`) a `frm_plantillas`/`frm_versiones`/`frm_preguntas`/`frm_envios`; **comprueba fila a fila** y, solo si todo cuadra, **borra `review_questions`, esas columnas y esas filas de ajustes** (si no cuadra, para sin borrar nada). Deshacer real (recrea y copia de vuelta). | Rápida en tablas normales; en PostgreSQL las columnas se quitan con `ALTER TABLE … DROP COLUMN` (bloqueo breve). Copia antes (`copia_antes_de_migrar`). |
| 243 `bitacoras_restantes_en_cadena` | Duplicados D-15, resto ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): copia `policy_audit_log`, `ai_guardrail_audit_logs`, `financial_approval_audit_logs`, `document_access_logs`, `collaboration_audit_events` y `aud_accesos_registro` a `audit_logs` como bloque marcado (como la 230: `metadata.importado_de`, `id_original`, `bloque`; id uuid5 determinista), y copia también TODOS los eventos de `sd_ticket_events` (la bandeja se queda; desde ahora purga lo entregado tras `SD_EVENT_KEEP_DAYS`). Lo encadena **detrás** de la cabeza de cada empresa (la cadena existente no se reescribe), comprueba fila a fila y la cabeza previa, y solo entonces **borra las seis tablas**. Si algo no cuadra, para sin borrar. Las políticas de retención y bloqueos guardados con las claves retiradas no se tocan. Deshacer: recrea las seis tablas y copia de vuelta todo lo de esos `resource`; repone en la bandeja (como entregados) los eventos que ya se hubieran purgado. Destructiva. | Proporcional a esas tablas (un `INSERT` y un `UPDATE` de encadenado por fila, en una transacción; `ai_guardrail_audit_logs` y `policy_audit_log` pueden ser grandes: hacerla en ventana de mantenimiento). `DROP TABLE` toma un bloqueo exclusivo breve de tablas que ya no usa nadie. |
| 244 `etiquetas_comunes` | Duplicados D-26 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): tablas nuevas `etiquetas` (ámbito `privada`/`espacio`/`libre`, contexto, dueña, espacio, clave, nombre, color, icono, `is_active`; índices) y `etiquetas_enlaces` (objeto con clave ajena en cascada a `wiki_pages` o `documents`). **Datos**, con los **mismos ids** y comprobación fila a fila (para sin borrar si no cuadra, `MigracionNoCuadra`): `notebook_tags` → privadas del cuaderno, `wiki_tags` → catálogo de espacio, `wiki_page_tags` → enlaces de página, `document_tags` → una etiqueta libre por empresa y nombre (id uuid5) y un enlace por fila. Después **borra las cuatro tablas de origen**. Deshacer real: las recrea con sus índices, devuelve cada fila con su id, comprueba y borra las nuevas. Destructiva. | Rápida (tablas pequeñas). `DROP TABLE` con bloqueo exclusivo breve. Hace copia previa (`scripts/copia_antes_de_migrar.py`). |
| 250 `estados_de_tarea_un_modelo` | Duplicados D-29 resto ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): un solo modelo de estados de tarea. **Esquema:** `workflow_states.project_id` y `organization_id` admiten NULL; columnas nuevas `is_default` (NOT NULL DEFAULT false) y `catalogo_id` (FK a `workflow_states`, `SET NULL`, con índice); índice único parcial `uq_workflow_states_catalogo_valor` (empresa + valor, activos y sin proyecto). **Datos:** cada fila de `custom_task_statuses` pasa a `workflow_states` con el **mismo id** y `project_id` NULL (catálogo; `name` = label); los estados de los flujos de proyecto ganan `catalogo_id` (el del catálogo de su empresa con el mismo valor, o el de fábrica). **Comprueba fila a fila (para sin borrar si no cuadra)** y **borra `custom_task_statuses`**. Deshacer real: recrea la tabla, devuelve todo el catálogo (también lo creado después), comprueba y quita las columnas e índice nuevos. |
| 251 `webhooks_entrantes_comunes` | Duplicados D-17 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md); [integraciones/WEBHOOKS_ENTRANTES.md](integraciones/WEBHOOKS_ENTRANTES.md)): tablas nuevas `webhooks_entrantes` (registro único: `destino` flujo o canal del chat) y `webhooks_entrantes_recepciones` (cada llamada recibida; índice único parcial por id de entrega del emisor). **Datos**, con los **mismos ids**: `webhook_triggers` (destino `flujo`), `collaboration_webhooks` (destino `canal_chat`) y `webhook_trigger_logs` (recepciones del proveedor `disparador`). Si un id se repite entre los dos registros, para. **Comprueba fila a fila (para sin borrar si no cuadra)** y **borra las tres tablas**. Deshacer real: recrea las tres tablas, devuelve registro y llamadas de los disparadores (también los nuevos) y borra las dos tablas nuevas; las recepciones de proveedores externos no tienen tabla en el esquema anterior (se cuentan en el log; su rastro sigue en `audit_logs`). |
| 252 `bandeja_comun_de_avisos` | Duplicados D-28 resto ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): `notifications` pasa a ser la bandeja común de avisos y alertas. **Esquema:** columnas nuevas (`canal` NOT NULL DEFAULT `general`, `client_user_id`, `subtipo`, `severidad`, `estado`, textos por clave, `payload`, `detalle`, referencias a conversación, mensaje, proyecto, tarea, ticket y CI con sus claves ajenas, medidas, fechas, claves de deduplicación, estados de alerta y de entrega), sus índices, `ix_notifications_bandeja` y `uq_notifications_clave_unica`; `user_id` y `type` admiten nulo, `title` pasa a `VARCHAR(500)` y admite nulo, `body` a `TEXT`. **Datos**, con los **mismos ids** y comprobación fila a fila de cada columna (para sin borrar si no cuadra): `collaboration_notifications`, `alerts`, `resource_alerts`, `imputation_alerts`, `sw_risk_alert_log`, `alm_renewal_alerts` y `sd_monitoring_alerts` → filas de su `canal`. Después **borra las siete tablas** y, en PostgreSQL, los tipos ENUM que ya no usa nadie (`notificationkind`, `alerttype`, `alertseverity`, `resourcealerttype`). Las filas sin empresa no caben: se quedan en su tabla, que entonces no se borra (aviso en el registro). Deshacer real: recrea las siete tablas (con tipos, índices y únicos), devuelve cada fila de su canal, la comprueba y la borra de la bandeja, y deja `notifications` como estaba (título y cuerpo recortados si algo escrito después no cabe; aviso en el registro); lo escrito después que no cabe en la tabla antigua (tipo fuera de su ENUM, alerta sin la persona obligatoria) se cuenta en el registro y no se devuelve. Destructiva. | Proporcional a esas tablas (las alertas pueden ser muchas: en ventana de mantenimiento). En PostgreSQL añadir columnas con nulo o con valor constante no reescribe la tabla; cambiar `title` a `VARCHAR(500)` y `body` a `TEXT` tampoco. En SQLite, `batch_alter_table` recrea `notifications`. Hace copia previa (`copia_antes_de_migrar`). |
| 253 `secretos_de_conexiones_en_almacen_comun` | Duplicados D-16 resto ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): `integration_credentials` gana `conexion_id` (con índice); `uq_integration_credential` pasa a índice único parcial (`conexion_id IS NULL`) y se añade `uq_integration_credential_conexion`. **Datos:** los secretos de `integration_configs` (`access_token`, `refresh_token` y las cadenas sensibles de `config`), `sd_jira_configs.jira_api_token_enc`, `collaboration_integrations.access_token_enc`/`refresh_token_enc` (descifrados del MultiFernet propio), `integration_instances.encrypted_config` y `sw_config.nvd_api_key`/`ghsa_token` pasan a `integration_credentials` (proveedores `conexion.*`, `conexion_id` = id de la fila), cifrados con `encrypt_value`. **Comprueba valor a valor (para sin borrar si no cuadra)**; un secreto que ya no se podía descifrar con ninguna clave no se copia (se cuenta). Después **borra esas columnas** y deja `config` sin secretos. Necesita la `SECRET_KEY` (y las anteriores) con las que se cifraron. Deshacer real: repone las columnas con cada secreto cifrado como lo guardaba su tabla, los de `config` dentro del JSON, borra las filas de conexión y vuelve a la restricción única de antes. |
| 254 `riesgo_de_proyecto_unico` | Duplicados D-32 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): **aditiva**. `project_risk_scores` gana `prevision_nivel`, `prevision_coste_prob`, `prevision_plazo_prob`, `prevision_motor` y `nivel` (semáforo único); las filas existentes quedan con `nivel` = `level` (sin previsión inventada). Deshacer: quita las cinco columnas (derivadas). |
| 255 `terceros_maestro_unico` | Duplicados D-19 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md); [PROVEEDORES_Y_EXTERNALIZACION.md](PROVEEDORES_Y_EXTERNALIZACION.md)): maestro único de terceros. `subcontractors` gana `roles` (JSON) y los datos de fabricante (`category`, `support_email`, `support_phone`, `support_url`, `account_manager`, `account_number`). Cada `alm_vendors` pasa a `subcontractors` con SU id (rol `fabricante`) o, si una subcontrata lo enlazaba por `alm_vendor_id`, se **fusiona** en ella (sus claves ajenas pasan al id de la subcontrata). `alm_contracts`/`alm_licenses`/`alm_assets`/`alm_facturas_proveedor.vendor_id`, `sw_products.alm_vendor_id` (→ `vendor_id`) y `vendor_scores.vendor_id` (→ `subcontractor_id`) apuntan a `subcontractors`. `cert_entidades` y `cert_proveedores` quedan con `subcontractor_id` obligatorio (el tercero con el mismo nombre o uno nuevo) y pierden `nombre` (y `contacto_email`, `web`). Cada fila de origen deja su copia completa en `audit_logs` (`MERGE` sobre `subcontractors`, bloque marcado, encadenado detrás de la cabeza). Comprobación fila a fila; si no cuadra, `MigracionNoCuadra` y no borra nada. **Destructiva**: borra `alm_vendors`, `subcontractors.alm_vendor_id`, las columnas copiadas de las dos tablas de Certificaciones y, en PostgreSQL, el tipo `vendorcategory`. Deshacer real (recrea `alm_vendors` con los ids originales, repone claves, enlaces y columnas desde la copia). | Rápida en tablas de terceros (pocas filas). En SQLite las tablas con claves que cambian se reescriben (`batch_alter_table`); en PostgreSQL, `ALTER TABLE` con bloqueo exclusivo breve en `alm_contracts`, `alm_licenses`, `alm_assets`, `alm_facturas_proveedor`, `sw_products`, `vendor_scores`, `cert_entidades`, `cert_proveedores` y `subcontractors`. |
| 256 `historiales_de_producto_en_cadena` | Duplicados D-15, historiales de producto ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): copia `sd_ticket_history`, `sd_sla_events`, `cmdb_changelog`, `alm_asset_history`, `alm_eventos`, `task_movement_logs` y `skill_history` a `audit_logs` como bloque marcado (como la 243: `metadata.importado_de`, `id_original`, `bloque`; id uuid5 determinista; las pantallas siguen enseñando el id original). Lo encadena **detrás** de la cabeza de cada empresa (la cadena existente no se reescribe), comprueba la cabeza previa y fila a fila (empresa, usuario, acción, recurso, valores antes y después, metadata, fecha) y solo entonces **borra las siete tablas**. Si algo no cuadra, para sin borrar (`MigracionNoCuadra`). Ninguna era tipo de retención ni de bloqueo legal. Deshacer real: recrea las siete tablas (columnas, claves e índices; en PostgreSQL reutiliza los tipos `slaeventtype` y `skilllevel`) y copia de vuelta todo lo de esos `resource`, también lo escrito después y los eventos de ticket marcados como línea del historial o del SLA; lo que ya no cabe (ficha borrada) se cuenta en el log. Destructiva. | Proporcional a esas tablas (un `INSERT` y un `UPDATE` de encadenado por fila, en una transacción; `sd_ticket_history` y `alm_asset_history` pueden ser grandes: en ventana de mantenimiento). `DROP TABLE` con bloqueo exclusivo breve de tablas que ya no usa nadie. Hace copia previa (`copia_antes_de_migrar`). |
| 257 `adjuntos_en_el_gestor` | Duplicados D-27 ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md); [DOCUMENTOS.md](DOCUMENTOS.md) §28): los adjuntos de los módulos pasan al gestor documental. **Esquema:** `documents.modulo` (índice) y `caduca_en` (índice), `title` a `VARCHAR(500)` y `created_by` admite NULL; `document_versions.almacen` (NOT NULL DEFAULT `documentos`), `file_key` a `VARCHAR(800)`, `file_name` a 500, `file_mime_type` a 160, `change_note` a `TEXT` y `created_by` admite NULL; `documentos_tipos.modulo` (índice); `documentos_enlaces.rol`; `collaboration_moderation_cases.attachment_id` pasa a apuntar a `documents`. **Datos**, con los **mismos ids** y **sin copiar bytes** (cada versión apunta a la misma clave en el mismo almacén): `expense_attachments`, `notebook_attachments`, `collaboration_attachments` (+ `collaboration_attachment_versions`, mismos ids), `portal_conversation_attachments`, `sd_channel_attachments`, `client_documents` y `supplier_documents` → documentos del módulo (gastos, cuaderno, chat, chat_portal, chat_en_vivo, portal_cliente, proveedores) con su versión, sus enlaces (ids uuid5) y lo propio en metadatos de un tipo de sistema por empresa (`sistema_…`); `alm_adjuntos` → enlaces `alm_asset`/`alm_acta`/`alm_factura` con la clase en `rol`. **Comprueba fila a fila (para sin borrar si no cuadra, `MigracionNoCuadra`)** y **borra las nueve tablas**. Las políticas de retención y bloqueos guardados siguen valiendo (mismas claves de tipo). Deshacer real: recrea las nueve tablas, devuelve cada documento de módulo (también lo escrito después) a su fila con su id, comprueba, devuelve la clave de la moderación, borra los documentos de módulo y quita las columnas (anchos y NOT NULL solo si los datos caben; si no, se quedan y se avisa en el registro). Destructiva. | Proporcional a los adjuntos (un `INSERT` por documento, versión y enlace, en una transacción): en ventana de mantenimiento si hay muchos. En PostgreSQL, ampliar `VARCHAR`, quitar NOT NULL y añadir columnas con nulo o valor constante no reescribe las tablas; recrear la clave ajena de la moderación valida la tabla (pequeña). En SQLite, `batch_alter_table` recrea `documents`, `document_versions` y `collaboration_moderation_cases`. Hace copia previa (`copia_antes_de_migrar`). |
| 258 `secretos_restantes_en_almacen_comun` | Duplicados D-16 resto completo ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)): `integration_credentials.key` pasa de 80 a 255 caracteres (PostgreSQL). **Datos:** `ai_providers.api_key`, `sso_configs.oidc_client_secret`, `webhooks.secret` y `cmdb_discovery_providers.config_json` pasan a `integration_credentials` (`conexion.ia`, `conexion.sso`, `conexion.webhook`, `conexion.cmdb_discovery`, `conexion_id` = id de la fila); los secretos de los ajustes JSON `bi.phase2.connector_configs`, `bi.o365.config` y `reuniones.config`, a `ajuste.*` con `conexion_id` = id del ajuste (el JSON se queda sin ellos); los ajustes sueltos de e-firma, `jira_webhook_secret` y los de respaldo por empresa (`SLACK_BOT_TOKEN`, `TWILIO_AUTH_TOKEN`...), a su credencial (`docusign.*`, `adobe_sign.*`, `interno.*`, `slack.*`...); los globales sin lector y el `jira_api_token` que la 159 no pudo mover, a `interno.heredado` (inertes, se conservan). Si el destino ya tenía **otro** valor, gana el que la aplicación usaba y el otro se conserva en `interno.heredado`. **Comprueba valor a valor (para sin borrar si no cuadra)**; un valor que ya no se podía descifrar no se copia (se cuenta). Después **borra las cuatro columnas y esos ajustes**. Filas nuevas con `updated_by = migracion_258`. Necesita la `SECRET_KEY` (y las anteriores). Deshacer real: repone columnas, JSON y ajustes (cifrados o en claro, como estaban), devuelve lo conservado y vuelve a 80 si cabe. Destructiva. | Rápida: tablas pequeñas; en SQLite `batch_alter_table` recrea las cuatro tablas. Hace copia previa (`copia_antes_de_migrar`). |
| 259 `coste_de_preguntas_en_numeric` | Prueba general 01-12-2026: `analitica_preguntas.coste` (dólares de IA de una pregunta al motor analítico) pasa de `Float` a `Numeric(18, 6)` (`Rate`, como `ai_usage_logs.cost_usd`). **Aditiva en la práctica**: los valores se conservan (PostgreSQL `USING coste::numeric(18,6)`). Revisión `259_coste_de_preguntas_en_numeric`. Deshacer real: vuelve a `Float`. | Proporcional a `analitica_preguntas` (cambio de tipo: en PostgreSQL reescribe la tabla con bloqueo exclusivo; en SQLite, `batch_alter_table`). |
| 260 `ip_de_accesos_externos` | Cierre 01-12-2026 ([seguridad/ip_de_accesos_externos.md](seguridad/ip_de_accesos_externos.md)): tabla nueva `ip_de_accesos_externos` (empresa, origen, acceso, clave del externo, IP, fecha). Desde aquí la IP de cada consulta de un auditor externo por enlace vive en ella (plazo `EXTERNAL_ACCESS_IP_RETENTION_DAYS`, supresión RGPD y bloqueo legal) y la entrada de `audit_logs` guarda solo su referencia y su huella. Las entradas anteriores no se tocan. **Aditiva.** Deshacer: borra la tabla. | Rápida: tabla nueva. |
| 261 `version_de_marcos_mas_larga` | Prueba general 02-12-2026: `cert_marcos.version`, `cert_marcos.version_anterior` y `cert_correspondencias.version_marco` pasan de `String(40)` a `String(120)` (en PostgreSQL el sembrado de la biblioteca de Certificaciones fallaba y sus pantallas daban 500). **Amplía columnas.** Deshacer: vuelve a 40 recortando. | Rápida. |
| 262 `sod_retirada_y_quien_resuelve` | PENDIENTE 6: las reglas SoD se retiran (`retired_at`, `retired_by`) en vez de borrarse y la infracción guarda `resolved_by`. **Aditiva.** Deshacer: quita las columnas. | Rápida. |
| 263 `rgpd_registro_unico_y_limitacion` | PENDIENTE 7: `gdpr_requests.subject_ref`, tipo `restriction` (art. 18), tabla `rgpd_limitaciones`; las solicitudes del bloque `bi.gdpr.dsr` de `app_settings` pasan a `gdpr_requests` y el bloque se borra. **Mueve datos** (se copian antes de borrar). Deshacer: los devuelve al bloque. | Rápida. |
| 264 `proveedor_de_ia_texto` | PENDIENTE 8 (IA agnóstica): `ai_providers.provider` deja de ser el enumerado `aiprovidertype` y pasa a `VARCHAR(40)`, validado por el catálogo `_proveedores` de `app/core/ai_models.json`. **Cambia el tipo** (valores conservados). Deshacer: vuelve al enumerado si no hay proveedores fuera de él. | Rápida. |
| 265 `pg_stat_statements` | PENDIENTE 13: extensión `pg_stat_statements` (la leen Prometheus/Grafana y `make consultas-lentas`). Necesita `shared_preload_libraries=pg_stat_statements` (lo pone `docker-compose.yml`); sin permisos avisa y sigue. **Sin datos.** | Instantánea. |
| 266 `credenciales_de_uat_cifradas` | PENDIENTE 17: `uat_sessions.test_credentials` pasa de `VARCHAR(255)` a `TEXT` y se cifra (`app/db/texto_cifrado.py`, `app.core.encryption`); las que había en claro se cifran aquí. **Cifra datos.** Deshacer: descifra y vuelve a 255. Necesita la misma `SECRET_KEY` (o KMS) que la aplicación. | Rápida (pocas filas). |
| 269 `datos_de_efirma_en_el_registro` | PENDIENTE 29 (D-16): `esign.docusign_account_id`, `esign.docusign_base_url` y `esign.adobe_sign_base_url` pasan de `app_settings` al registro de credenciales (`docusign.account_id`/`base_url`, `adobe_sign.base_url`; misma empresa o global; en claro). Gana el ajuste; un valor distinto de la credencial se conserva en `interno.heredado`. Comprobación valor a valor. **Cambia datos de sitio** (deshacer los devuelve). | Instantánea. |
| 270 `escalados_y_feed_a_la_cadena` | PENDIENTE 30 (D-15): retira `sd_escalation_logs` (el mismo disparo que el evento `escalated` de la cadena) y `activity_events` (feed sin escritores ni pantalla). Lo que no estuviera ya en la cadena entra como bloque marcado (`importado_de`/`id_original`/`bloque`), encadenado detrás de la cabeza de cada empresa; comprobación de la cabeza y fila a fila; sin nombres de personas. **Destructiva** (deshacer recrea las tablas y copia de vuelta). | Instantánea (proporcional a las filas de las dos tablas). |
| 271 `retirada_de_compatibilidad` | PENDIENTE 33: retira `task_types` y `vacation_policies` (sin lector; sus rutas obsoletas se retiraron el mismo día) con la columna `user_vacation_balances.policy_id`, y borra las claves huérfanas `app_settings` `bi.phase3.versioning.*`. Configuración, sin datos de personas. **Destructiva** (deshacer recrea las tablas y la columna vacías; las filas, de la copia previa que hace el setup). | Instantánea. |
| 268 `documentos_de_demanda_al_gestor` | PENDIENTE 27: las filas de `demand_documents` pasan al gestor documental (módulo `demanda`, mismo id, versión 1 con la misma clave del almacén, enlace `demand_request`, tipo de sistema por empresa); comprobación fila a fila y se borra la tabla. **Destructiva** (deshacer: la recrea desde el gestor). Sin copiar bytes. | Rápida. |
| 267 `historial_de_flujos_sin_variables` | PENDIENTE 19: en `workflow_executions.steps_log` los pasos de Terraform y Ansible guardaban la orden con los valores de `-var` y `--extra-vars` (credenciales) en claro; se sustituyen por `***` en la orden y, si aparecen, en `stdout`/`stderr`. **Cambia datos** (sin vuelta atrás: los valores no se guardan). | Rápida. |
| 284 `almacen_s3_por_empresa` | PENDIENTE 52 ([ALMACENAMIENTO.md](ALMACENAMIENTO.md)): crea `almacenes_de_empresa` (modo `plataforma`/`propio`, cifrado en reposo y última prueba de conexión) y `almacen_migraciones` (migraciones de ficheros entre destinos con progreso y cursor). **Aditiva**: hasta que una empresa configure su destino, todo sigue en la plataforma. Deshacer: borra las dos tablas (antes, migrar de vuelta a la plataforma lo que esté en destinos propios). | Inmediata. |
| 308 `sso_entra_id_app_y_portal` | PENDIENTE 63 [M4] ([integraciones/SSO_ENTRA_ID.md](integraciones/SSO_ENTRA_ID.md)): en `sso_configs` añade `ambito` (`app` por defecto: las configuraciones existentes no cambian), `entra_tenant_ids`, `oidc_client_certificate`, `confiar_mfa_del_idp` y `asignacion_de_clientes`; en `client_users`, `sso_subject` y `sso_config_id`. Sin datos que mover. **Ojo**: un proveedor Azure AD `common`/`organizations` sin `entra_tenant_ids` deja de admitir entradas. Deshacer real: quita las columnas. Idempotente. | Rápida (tablas pequeñas). |
| 309 `punto_de_control_de_la_cadena` | PENDIENTE 71 (DECISIONES §11): tabla nueva `audit_chain_checkpoints` (una fila por empresa: hasta qué `seq` y con qué huella quedó verificada entera la cadena `audit_logs` por la verificación programada, resultado de la última y firma HMAC con el llavero). **Aditiva.** Deshacer: borra la tabla (el informe de cumplimiento vuelve a verificar la cadena entera hasta la siguiente verificación programada). | Rápida: tabla nueva. |
| 310 `dinero_en_decimal` | PENDIENTE 69: las 14 columnas de dinero que seguían en coma flotante pasan a `NUMERIC(18, 2)` (`Money`), redondeadas a céntimos: `evm_snapshots.bac/pv/ev/ac`, `budgets.techo`, `budget_lines.salario_anual`, `supplier_contracts.committed_minimum/expenses_cap`, `supplier_statements.credits/bonus/adjustments/difference`, `alm_facturas_proveedor.difference`, `alm_uso_ajustes.ahorro_estimado`. PostgreSQL: un `ALTER TABLE ... ALTER COLUMN ... TYPE NUMERIC(18, 2) USING round(col::numeric, 2)` por tabla (reescribe la tabla con bloqueo exclusivo); SQLite: `batch_alter_table`. Deshacer: vuelven a `DOUBLE PRECISION` (el redondeo a céntimos no se deshace). Idempotente. | Rápida: tablas de instantáneas, presupuestos y subcontrata (la mayor, `evm_snapshots`: un punto por proyecto y día). |
| 311 `paridad_del_esquema_en_postgresql` | PENDIENTE 62: cierra las 31 diferencias reales entre migraciones y modelos medidas en PostgreSQL. 10 claves ajenas se rehacen con el `ondelete` del modelo (9 de empresa → `CASCADE`, `alm_license_assignments.assigned_by` → `SET NULL`); se crean 8 que faltaban, todas `SET NULL` (`clients.department_id/area_id/cost_center_id/group_organization_id/business_owner_id/internal_rate_table_id`, `client_nps.respondent_user_id`, `uat_sessions.internal_signed_by`), poniendo antes a NULL las referencias a filas que ya no existen; `ai_meeting_user_prefs.bot_for_my_calendar` con defecto `true` (como el modelo); `uq_documentos_transcripciones_org_version` de índice único a restricción única. Solo PostgreSQL (en SQLite no hace nada). Idempotente; deshacer lo deja como estaba (las referencias puestas a NULL no vuelven). | Rápida: cada clave ajena valida su tabla una vez (`clients`, `client_nps`, `uat_sessions`, tablas de seguridad y ABAC). |
| 312 `orden_de_los_eventos_de_ausencia` | PENDIENTE 62: `eventos_de_ausencia.orden` (1, 2, 3… por ausencia) e índice `(absence_id, orden)`; los eventos existentes se numeran por `created_at` e `id` (el orden que se veía). Antes se ordenaba por `created_at`, que en PostgreSQL comparten todos los eventos de una transacción: rechazar una ampliación podía rechazar la ausencia entera. Deshacer quita la columna. | Rápida: una lectura y una actualización por evento de ausencia. |

**Destructivas desde la 214** (borran o reescriben tablas: haz la copia de seguridad antes y lee su
fila): `216_retira_conector_ext` (irreversible), `218_retira_ask_data`, `223_retira_gestor_externo`
(irreversible), `221_informes_y_programas_unicos` (borra los ajustes ya copiados), `225_auditorias`,
`226_fusion_de_conocimiento`, `229_duplicados_con_migracion`, `230_bitacoras_en_auditoria_comun`,
`232_duplicados_dudosos`, `238_flujos_motor_comun`, `240_flujos_en_motor_bpmn`,
`242_formularios_comunes_datos`, `243_bitacoras_restantes_en_cadena`, `244_etiquetas_comunes`,
`250_estados_de_tarea_un_modelo`, `251_webhooks_entrantes_comunes`, `252_bandeja_comun_de_avisos`,
`253_secretos_de_conexiones_en_almacen_comun`, `255_terceros_maestro_unico`,
`256_historiales_de_producto_en_cadena`, `257_adjuntos_en_el_gestor` y
`258_secretos_restantes_en_almacen_comun`. La lista completa, con las anteriores, está en
`alembic/NAMING_CONVENTION.md`. **Corregido el 01-12-2026:** el detector de la copia previa
(`scripts/copia_antes_de_migrar.py`) solo miraba el cuerpo de `upgrade()` y `op.`/`batch_op.`; las que
borran desde una función auxiliar o con otro nombre de lote (`221`, `226`, y antes `147`, `170`, `174`,
`182`, `200`, `206`, `208`) se aplicaban **sin copia automática**. Si alguna se aplicó así en un entorno,
la copia de seguridad del operador es la única vuelta atrás.

Sobre los índices `CONCURRENTLY` (163 y 164):

- Lanza la migración en una hora de poca carga. Una transacción larga abierta
  hace esperar a cada índice.
- Si un `CREATE INDEX CONCURRENTLY` se corta (timeout, cancelación), deja un
  índice **INVALID** con el nombre ya ocupado. La migración se salta los
  nombres que ya existen, así que repetirla **no** lo arregla. Compruébalo
  después:
  `SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;`
  Bórralo con `DROP INDEX CONCURRENTLY <nombre>;` y vuelve a lanzar `alembic upgrade head`.
- En SQLite no hay `CONCURRENTLY` y los índices se crean sin más.


### B.3 Arranque

1. `./scripts/deploy.sh`, o `docker compose --profile app up -d`. Sin compose,
   levanta API, worker y beat después de que hayan terminado las migraciones y
   `python -m app.db.rls`.
2. Si el arranque falla, el mensaje dice qué variable falta (A.3 y B.1).
3. Proxy: igual que en A.6.

### B.4 Volver atrás

Restaura la copia de B.0 con `scripts/restore.sh`. Un `alembic downgrade` no
devuelve el estado anterior en todas las revisiones: la 160 no recupera
`mfa_configs` y la 168 no quita los sufijos `_dup_<n>`. Las revisiones sin
`downgrade` real están en el README («5. Database and migrations»).

## C. Pruebas de humo después de desplegar


1. `GET /health` → 200. `GET /ready` → 200, con `db` y `redis` en `ok`. En staging y producción
   (23-11-2026, auditoría 01 B1) ninguna de las dos dice versión, producto, entorno ni modo del
   planificador: solo `status` de cada comprobación. Para depurar, mira el log o usa desarrollo.
2. `python -m alembic current` → la misma revisión que `python -m alembic heads` (B.0). La consulta de
   índices INVALID no devuelve filas.
3. Inicia sesión con un usuario normal y con uno que tenga passkey. La passkey
   tiene que funcionar con el `WEBAUTHN_RP_ID` nuevo.
4. `curl -H "Authorization: Bearer $METRICS_AUTH_TOKEN" https://<dominio>/metrics`
   → 200. Sin la cabecera → 401. Con varios workers, repite el scrape: los
   contadores no deben bajar de una vez a otra.
5. Correo entrante: manda un correo de prueba a la dirección de soporte (o
   haz `POST /api/v1/sd/inbound-email` con el secreto) → se crea un ticket en
   la organización de esa `SD_INBOUND_ADDRESS`. Con un secreto erróneo → 403.
6. Stripe: Dashboard → Webhooks → *Send test event* →
   `checkout.session.completed` → 200 (`applied: false` si no hay factura).
7. Jira: rota el secreto y haz un cambio en una incidencia enlazada. La tarea
   se actualiza. Una petición sin token → 403.
8. Slack/Teams: un slash command o un mensaje al bot desde el workspace o
   tenant vinculado responde como el usuario de esa organización.
9. Twilio: llama a un número declarado. Se oye el saludo de la organización y
   `GET /api/v1/sd/voice/sessions`, con un admin de esa organización, muestra la sesión. Manda un SMS
   al mismo número → se abre un ticket en esa organización. Una llamada a un
   número que no está en `TWILIO_PHONE_NUMBERS` se rechaza.
10. GeoIP (activada por defecto; sáltalo si pusiste `GEOIP_LOOKUP_ENABLED=false`):
    tras un inicio de sesión desde una IP pública, esa sesión queda con
    `country_code` y `city` rellenos.

## D. Versiones del producto (29-11-2026)

A producción (SaaS) y a casa del cliente (instalado) solo va una **versión etiquetada**, revisada por
otra persona y con su SBOM y su análisis de dependencias. En el día a día se sigue en `main` sin ramas;
la revisión es **por versión**, no por commit. Nada corre solo (ni hooks ni CI): lo lanza una persona.
Proceso completo, normas que cubre y riesgos: [seguridad/ciclo_de_desarrollo_seguro.md](seguridad/ciclo_de_desarrollo_seguro.md).

| Paso | Quién | Windows | Linux/macOS | make |
|---|---|---|---|---|
| Ver qué entra y quién puede revisar | cualquiera | `setup.bat release estado` | `./setup.sh release estado` | `make release-estado` |
| Revisión independiente | **otra persona** (ni autora, ni coautora, ni quien confirmó ningún commit) | `setup.bat release revisar v1.4.0 --resultado aprobada --notas "..."` | `./setup.sh release revisar v1.4.0 --resultado aprobada --notas "..."` | `make release-revisar VERSION=v1.4.0 NOTAS="..."` |
| Publicar: SBOM, análisis, manifiesto, etiqueta | quien publica | `setup.bat release v1.4.0` | `./setup.sh release v1.4.0` | `make release VERSION=v1.4.0` |
| Comprobar una versión | cualquiera (también el cliente) | `setup.bat release verificar v1.4.0` | `./setup.sh release verificar v1.4.0` | `make release-verificar VERSION=v1.4.0` |

1. La revisión deja `versiones/revisiones/<v>.json` confirmado por quien revisa (firmado si tiene clave).
   Súbelo (`git push`).
2. `release <v>` no publica si falta la revisión aprobada, si hay cambios posteriores a lo revisado
   (salvo la propia revisión), si el revisor aparece en los commits o si el análisis no está limpio
   (pip-audit con vulnerabilidades, npm audit con críticas o altas, o una herramienta que no corrió);
   esto último se puede aceptar con `--aceptar-riesgo "motivo"`, que queda en el manifiesto y en la
   etiqueta. **Firmas SSH: obligatorias en producción, opcionales en desarrollo** (decisión 30-11-2026). «Producción»
   es todo `ENVIRONMENT` fuera de `development|dev|local|test|testing|demo` (variable de entorno o `.env`; sin valor,
   producción). En producción `release revisar` y `release <v>` se niegan si el commit de revisión o la etiqueta no
   están firmados por un firmante real de `versiones/firmantes_permitidos` (`git verify-commit` / `git tag -v`
   con `gpg.ssh.allowedSignersFile`) o si ese fichero solo tiene comentarios; el error explica qué falta. En
   desarrollo solo avisa. `--exigir-firmas` las obliga también en desarrollo.
3. Deja en `versiones/<v>/`: `sbom-backend.cdx.json`, `sbom-frontend.cdx.json` (CycloneDX JSON),
   `auditoria-pip.json`, `auditoria-npm.json`, `sast-ruff.json` (informativo), `contecflow-<v>.tar.gz`
   (`git archive` de la etiqueta; no se sube a git), `MANIFIESTO.json` y `SHA256SUMS`. La etiqueta
   (`git tag -s` si hay `user.signingkey`; si no, anotada y con aviso) lleva la huella del manifiesto.
4. A mano: `git push origin <v>`; `git add versiones/<v> && git commit -m "Evidencias de la versión <v>"`;
   sube `MANIFIESTO.json` y los SBOM como evidencia del control `sbom-y-versiones-firmadas` del programa
   «contecflow como proveedor» (Certificaciones); despliega **la etiqueta** (`git checkout <v>`) con A o B.
5. Instalado en cliente: se entrega el `.tar.gz`, `SHA256SUMS`, `MANIFIESTO.json` y los SBOM; el cliente
   comprueba la huella (`sha256sum -c SHA256SUMS`) y, con el repositorio, la firma (`git tag -v <v>`).

Herramientas (`requirements-release.txt`, se instalan solas la primera vez): `cyclonedx-bom`
(SBOM del backend), `pip-audit` y `ruff`; el SBOM del frontend usa `npx @cyclonedx/cyclonedx-npm@1.19.3`
(versión fija, cambiable con `CYCLONEDX_NPM_VERSION`; no entra en `package.json` para no tocar el
`package-lock.json` que describe). `pip-audit` y `npx` necesitan red.


## E. Motor analítico: rol de solo lectura, clave de recibos y almacén (30-11-2026)

Manual técnico: [MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) (§6 enrutado y almacén, §7 recibos y GRC, §8 ajustes).

**1. Rol de solo lectura `contecflow_analitica`.** Lo crea la migración `215_motor_analitico` en PostgreSQL
(rol **sin login**, `SELECT` solo sobre las vistas `ana_v_*`, que son `security_barrier` y filtran por la empresa
de la transacción, `app.tenant`); la sesión de ejecución del motor hace `SET LOCAL ROLE contecflow_analitica`.
Por eso `DATABASE_MIGRATIONS_URL` (el dueño del esquema) tiene que poder crear roles; si no puede, la migración
sigue sin el rol y el motor ejecuta igual con la política del SQL y el filtro de las vistas, pero el motor lo registra
(«falta el rol contecflow_analitica»). Comprobación: `SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname='contecflow_analitica'`
debe dar una fila con `rolcanlogin = f`. Si el rol existe pero el usuario de la aplicación no puede asumirlo,
concédelo: `GRANT contecflow_analitica TO <APP_DB_USER>;`. En SQLite (desarrollo) no hay rol: la política del SQL
se aplica siempre y la sesión va en `PRAGMA query_only`.

**2. Clave de firma de los recibos (D8).** Una clave Ed25519 **por despliegue** en `ANALITICA_CLAVE_FIRMA`
(base64 de la semilla de 32 bytes, o PEM). `setup.sh`, `setup.bat` y `setup docker` la generan en `.env` si falta
(`scripts/clave_de_recibos.py`; nunca sustituyen una existente ni la imprimen). En producción con el `.env` a mano:
`python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`. Sin clave los recibos salen con
`firma: null` y el informe de cumplimiento lo marca (`analytics_signed_receipts`). La clave pública sale en
`GET /api/v1/analitica/recibos/clave-publica`; cada recibo lleva el `kid` (SHA-256 de la pública, 16 hex).
- **Copia:** la clave vive solo en el `.env` (o en tu gestor de secretos): inclúyela en la copia del `.env`; no se
  puede regenerar.
- **Rotación:** pon la clave nueva en `ANALITICA_CLAVE_FIRMA` y añade la **pública anterior** a
  `ANALITICA_CLAVES_ANTERIORES` como `kid:base64` (varias, separadas por comas) para que los recibos viejos se
  sigan verificando. Reinicia `api` y `worker`. No borres una anterior mientras haya recibos que verificar
  (los recibos se conservan según la retención de `analitica_preguntas`).

**3. Almacén DuckDB por empresa (D1).** Un fichero por empresa, `<ANALITICA_ALMACEN_DIR>/<organization_id>.duckdb`.
- **Ruta:** `ANALITICA_ALMACEN_DIR`; si está vacía, `analitica` junto a `DUCKDB_PATH`; y si tampoco, `/var/contecflow/analitica`
  (y, si no se puede escribir, una carpeta **temporal** con un error en el registro: en producción fíjala).
  En el compose, `api` y `worker` montan el volumen `contecflow_analitica_data` en `/var/contecflow/analitica`
  (compose lo crea; la imagen deja la carpeta a `appuser`) y fijan `ANALITICA_ALMACEN_DIR` ahí. El almacén **se
  comparte**: la API lee y el worker carga, así que ambos deben ver el mismo directorio.
- **Carga:** la tarea `analitica-carga-almacen` (cada hora, `app.worker.analitica_cargar_almacenes`) la hace desde
  PostgreSQL, incremental con solape (`ANALITICA_CARGA_SOLAPE_DIAS`) y completa cada `ANALITICA_CARGA_COMPLETA_HORAS`.
  Una carga manual: `POST /api/v1/analitica/almacen/cargar` (`analitica.catalogo`; en la pantalla Capa semántica). Sin Redis, la ejecuta el
  planificador integrado. El motor solo usa el almacén si la carga es reciente (`ANALITICA_FRESCURA_*`); si no, PostgreSQL.
- **Copia de seguridad:** el almacén es **regenerable** (se recarga entero desde PostgreSQL), por eso `scripts/backup.sh`
  no lo incluye; para no esperar la carga completa tras una restauración, copia el volumen
  (`docker run --rm -v contecflow_analitica_data:/d -v "$PWD":/b alpine tar czf /b/analitica.tgz -C /d .`) con la API y
  el worker parados, o el directorio configurado si no usas compose. Restaura igual al revés.
- **Dependencias:** `duckdb` y `sqlglot` están en `requirements.txt`; `setup.sh` y `setup.bat` las instalan cuando
  cambia ese fichero. Sin `duckdb`, el motor responde solo desde PostgreSQL.

**4. Qué comprobar tras desplegar:** la frescura del almacén (`GET /api/v1/analitica/almacen/estado`, cargado y al día), la clave pública (`GET /api/v1/analitica/recibos/clave-publica`), `/preguntar` con una
pregunta y su recibo (firmado, con `kid`), y el informe de cumplimiento (controles `analytics_*` en `pass`).


## F. Gestor documental: pgvector e índice de documentos (30-11-2026)

Detalle técnico: [docs/DOCUMENTOS.md](DOCUMENTOS.md) §15-§24 (F2 del gestor documental, migración
`224_indice_de_conocimiento`).

**1. Imagen de PostgreSQL (D3).** El compose usa `pgvector/pgvector:pg16` (PostgreSQL 16 con la extensión `vector`)
en lugar de `postgres:16-alpine`. `setup.sh` y `setup.bat` arrancan esa imagen y, tras migrar, dicen el estado con
`scripts/estado_pgvector.py` (`OK`, `WARN` o `SKIP`; nunca paran la instalación).

- **Entorno nuevo:** nada que hacer. La migración 224 crea la extensión, la columna `embedding_vec`, el tsvector
  generado con su índice GIN; los índices HNSW los crea el dueño del esquema (`python -m app.db.rls`, servicio
  `migrate`) en cuanto hay vectores.
- **Entorno existente con `postgres:16-alpine`:** misma versión mayor, el volumen `contecflow_postgres_data` sirve, y
  **`setup docker` lo hace todo solo** (30-11-2026, `scripts/docker_stack.py::preparar_base`), sin borrar datos:
  1. Levanta la base con la imagen nueva y espera a que esté sana.
  2. Compara la versión de intercalación guardada (`datcollversion`) con la real: Alpine (musl) y Debian (glibc)
     ordenan el texto distinto. Si no casan, `REINDEX DATABASE` y `ALTER DATABASE … REFRESH COLLATION VERSION`.
     Con versiones iguales no hace nada (idempotente).
  3. `CREATE EXTENSION IF NOT EXISTS vector` si la imagen la trae.
  4. Solo entonces migra (`migrate`: 224 y `python -m app.db.rls`, que rellena `embedding_vec` y crea los HNSW) y
     levanta el resto.
  Recomendado antes, como siempre: copia de seguridad (`setup backup`). Fuera de Docker, los mismos pasos a mano con
  el dueño de la base.
- **Almacén del motor analítico** (`contecflow_analitica_data`): no es externo como la base; si un `down -v` lo
  borra, se regenera solo desde la base en la siguiente carga (`analitica-carga-almacen`, cada hora).
- **PostgreSQL gestionado sin pgvector** (o si no se puede cambiar la imagen): funciona igual con **texto completo**
  (y similitud en Python si hay modelo de vectores); `GET /api/v1/conocimiento/buscar` devuelve `motivo:
  "sin_pgvector"`. Para activarlo después: instalar la extensión y ejecutar `python -m app.db.rls`.

**2. Vectores (D5).** Por defecto, **locales** con el modelo de frases de siempre (`EMBEDDING_MODEL_NAME`, backend
`transformer`, `requirements-ml.txt`); sin él, no hay vectores y la búsqueda es de texto completo. Por empresa se
puede usar el endpoint de vectores de un proveedor de IA (Configuración → Índice de documentos:
`CONOCIMIENTO_VECTORES_PROVEEDOR=ia`, `CONOCIMIENTO_VECTORES_PROVEEDOR_ID`, `CONOCIMIENTO_VECTORES_MODELO`). Al
cambiar de modelo, «Reindexar» (`POST /api/v1/conocimiento/reindexar`) o la tarea diaria `conocimiento-salud` los
pone a reindexar por lotes.

**3. IA local para lo confidencial (D6).** Las preguntas cuyas fuentes son «confidencial» o «restringido» (por encima
de `CONOCIMIENTO_MAX_CLASIF_EXTERNA`) solo se responden con un proveedor **local** (tipo Ollama, o con dirección
local o privada; `CONOCIMIENTO_PROVEEDORES_LOCALES`), sin respaldo a otro. Sin proveedor local, la respuesta son los
extractos con su cita. Da de alta Ollama en el Hub de IA si se quiere respuesta redactada para esos documentos.

**4. Dependencias.** `python-docx` entra en `requirements.txt` (Word con párrafos y tablas); el OCR de páginas
escaneadas usa `pytesseract` y necesita el binario `tesseract` en la imagen o el servidor (sin él, esas páginas no se
indexan).

**5. Primera indexación.** Los documentos que ya existían se indexan solos con la tarea `conocimiento-reintentar`
(cada 15 min, `CONOCIMIENTO_LOTE_REINDEXADO` por pasada y empresa). Sin Redis, la ejecuta el planificador integrado.

**6. Qué comprobar tras desplegar:** `GET /api/v1/conocimiento/estado` (con `documentos.administrar`: `pgvector`,
`texto_completo`, fuentes por estado, fallidos), una búsqueda (`modo: "hibrida"` si hay vectores) y una pregunta con
cita.

**7. F5 (30-11-2026): medios, ofimática y cola propia** ([docs/DOCUMENTOS.md](DOCUMENTOS.md) §27).

- **Migración `228_documentos_f5`**: tabla `documentos_transcripciones`, `conocimiento_preguntas.client_user_id` y, en
  PostgreSQL, `conocimiento_fragmentos.tsv_idioma` con su GIN. Sin pasos a mano: la salud diaria rellena el idioma de
  lo anterior por lotes.
- **Worker**: consume dos colas, `-Q celery,documentos` (docker-compose, `setup.sh` y `setup.bat` ya lo llevan). Si
  arrancas el worker a mano sin `-Q`, las tareas de documentos se quedan en Redis: añade la cola o deja vacío
  `CELERY_COLA_DOCUMENTOS`. Sin Redis (planificador integrado) no hay nada que hacer: APScheduler usa un ejecutor propio
  «documentos».
  **Desde el 22-12-2026 (PENDIENTE 117)** docker-compose separa dos workers: `worker` consume `celery` y
  `worker-pesadas` consume `documentos,pesadas` (`WORKER_PESADAS_CONCURRENCY`, 2 por defecto). En local
  (`setup.sh`/`setup.bat`) un solo worker consume las tres. Si arrancas workers a mano, alguno debe consumir `pesadas`.
- **Imagen del backend** (`deploy/Dockerfile.backend`), argumentos de construcción opcionales:

| Argumento | Defecto | Instala | Para |
|---|---|---|---|
| `CON_MEDIOS` | `1` | `ffmpeg` | Audio de los vídeos y su duración para la transcripción |
| `CON_OFIMATICA` | `1` (de serie desde el 30-11-2026; `0` para una imagen ligera) | LibreOffice sin interfaz (~400 MB) | Marca de agua de Word/Excel/PowerPoint/OpenDocument (convertidos a PDF) |
| `CON_OCR` | `1` (de serie desde el 03-12-2026) | `tesseract-ocr` (spa, eng, chi-sim) | OCR de PDF escaneados e imágenes del índice |
| `CON_EXTRAS_DOCUMENTOS` | `1` (de serie desde el 30-11-2026; `0` para una imagen ligera) | `requirements-documentos.txt` (`faster-whisper`; `docling` salió el 01-12-2026: no cabe con los pines, [DOCUMENTOS.md §27.5.1](DOCUMENTOS.md)) | Transcripción local con segmentos; usa el mismo secreto `ca_equipo` (§G) |

  Con el setup se fijan en el `.env` (`CON_OCR=0`, etc.): `docker-compose.yml` los pasa a la construcción (09-12-2026,
  PENDIENTE 48; antes el setup ignoraba el `.env` y construía siempre con los valores por defecto).
  Ejemplo: `docker build -f deploy/Dockerfile.backend --build-arg CON_OFIMATICA=1 --build-arg CON_EXTRAS_DOCUMENTOS=1
  --secret id=ca_equipo,src=deploy/ca/equipo.pem -t contecflow-api:local .`
- **Transcripción local sin extras**: un servidor de transcripción compatible con OpenAI en la red propia
  (`CONOCIMIENTO_STT_URL_LOCAL=http://10.0.0.5:8000/v1`; solo cuenta si la dirección es local o privada) o el binario
  `whisper` (`WHISPER_LOCAL_BIN`). Sin ninguno, lo confidencial queda *pendiente* con estado visible; lo interno o
  público usa el STT configurado de la empresa (`STT_PROVIDER`).
- **Qué comprobar**: `GET /api/v1/conocimiento/estado` (`texto_por_idioma`, `transcripciones` por estado), subir un
  audio corto y ver su transcripción en la ficha, y descargar un documento confidencial (sin enlace directo, con
  marca).

## G. Docker detrás de un proxy y saltos de línea de los lanzadores (30-11-2026)

**Red lenta o inestable (09-12-2026).** `frontend/.npmrc` da a `npm ci` hasta 6 reintentos por descarga y más margen
(`fetch-retries`, `fetch-retry-mintimeout`, `fetch-retry-maxtimeout`, `fetch-timeout`): con una conexión mala la
construcción de la imagen web cortaba con `ETIMEDOUT` a los ~450 s. En una red buena no cambia nada.

**La construcción se corta al descargar paquetes de Python (24-12-2026, PENDIENTE 164).** Con `Read timed out` o
`ReadTimeoutError … files.pythonhosted.org`, vuelve a lanzar la misma orden: lo ya descargado está en la caché de pip. Si se
repite, da más margen en el `.env`: `PIP_ESPERA_S` (segundos sin recibir datos, 120) y `PIP_REINTENTOS` (10). La base no se
toca hasta que las imágenes están construidas, también en `setup demo`; si la construcción falla, la aplicación anterior
vuelve a arrancar.

**Falta el `.env` y ya hay datos (24-12-2026, PENDIENTE 164).** `setup` se para en vez de crear uno nuevo: con otras claves,
lo cifrado en la base no se puede leer. Recupera el `.env` de tu copia o, si los contenedores siguen creados, sus valores
con `docker inspect contecflow-api`. Guarda siempre una copia del `.env` aparte de la copia de la base. Para seguir con
claves nuevas a propósito: `CONTECFLOW_ENV_NUEVO=1`.

**Límite de descargas de Docker Hub (09-12-2026, PENDIENTE 48).** En una red compartida, Docker Hub puede responder
`429 Too Many Requests` a las descargas anónimas (`pgvector/pgvector`, `redis`, `python`…). Antes el setup solo decía «La
base de datos no arranca» con un log vacío (el contenedor ni se había creado); ahora enseña el error real de compose y la
salida: `docker login` o un espejo en el daemon (`/etc/docker/daemon.json` → `{"registry-mirrors": ["https://mirror.gcr.io"]}`
y reiniciar Docker; en Docker Desktop, *Settings → Docker Engine*).

**Proxy corporativo que inspecciona TLS.** Dentro del build, `npm ci` y `pip install` fallaban con
`SELF_SIGNED_CERT_IN_CHAIN`: el contenedor no confía en la CA de la empresa, que el equipo sí tiene instalada.
`setup docker` (`scripts/docker_stack.py`) ahora:
1. exporta las raíces de confianza **de este equipo** a `deploy/ca/equipo.pem` (fuera de git): en Windows, los almacenes
   ROOT y CA del sistema válidos para TLS; en Linux/macOS, el paquete de CAs del sistema;
2. las pasa a los dos builds como **secreto de build** `ca_equipo` (`docker-compose.yml`): `npm` las añade con
   `NODE_EXTRA_CA_CERTS` y `pip` las suma a las suyas (`PIP_CERT`). No quedan en ninguna capa de la imagen;
3. construye primero (`compose build`) y levanta después: si falla la construcción lo dice así, con la pista del
   proxy, en vez de culpar a las migraciones.

Para un `docker compose build` a mano, crea antes el fichero (vacío vale): `python scripts/docker_stack.py` lo hace al
arrancar. Instalar la CA de la empresa en el equipo es requisito: lo que el equipo no confía, el build tampoco.

**Saltos de línea.** `setup.bat` y cualquier `.bat`/`.cmd` deben ir en CRLF: con LF, `cmd.exe` deja de encontrar sus
etiquetas («El sistema no encuentra la etiqueta por lotes especificada: wait_backend»). Los `.sh`, en LF.
`.gitattributes` lo fija al hacer checkout, y `tests/test_finales_de_linea_setup.py` lo vigila en la copia de trabajo.

### Linux limpio con `./setup.sh demo` (comprobado el 17-12-2026)

Ubuntu 24.04 sin Docker, 12 núcleos y 6,3 GB para la prueba: una orden, 22 min 49 s hasta tener los 14 contenedores y la demo
de 10 años. Después, `status`, `backup`, `stop` y `start` (3 min 14 s) también correctos. Hace falta Python 3 y `sudo`; Docker lo
instala el propio script. El grupo `docker` recién concedido no vale en la sesión abierta, así que la orden se relanza
con `sg docker`. **Sin probar:** un Mac real y otras distribuciones.

### Lanzadores `setup.bat` y `setup.sh`: iguales (01-12-2026, cierre 3k)

Comparados comando a comando y medidos: hacían cosas distintas. `setup.sh` levantaba PostgreSQL y Redis en Docker y
`setup.bat` no; `setup.bat` escribía secretos de desarrollo FIJOS si faltaban (`CLIENT_PORTAL_SECRET`, `SECRET_KEY`) y
`setup.sh` aleatorios; `setup.sh` rehacía siempre `contecflow.db` aunque la base del `.env` fuera otra y su `quick_check`
miraba ese fichero fijo; cada uno llevaba su lista de valores de `ENVIRONMENT`; `setup.sh` no tenía `install`, `start
demo|clean`, `SETUP_INIT_MODE`, `help` ni los alias (`seed`, `zero`, `cero`, `admin-only`), daba por bueno cualquier
comando desconocido (mostraba la ayuda sin error), no fallaba si el frontend no respondía y decía «60 segundos»
esperando 600; `setup.bat` migraba dos veces al instalar, imprimía `contecflow2024!` en la cabecera y no avisaba de
los contenedores al parar. Ahora:

- **Una sola lógica en Python** para lo común: `scripts/preparar_local.py` (`env`, `infra`, `base`, `aviso-docker`),
  `scripts/docker_stack.py` (`arrancar`, `estado`, `parar` y, nuevo, `limpiar` para `docker-clean`, con la lista de
  entornos seguros de `app/core/entornos_admitidos.py`), y los de siempre (`migrar.py`, `comprobar_esquema.py`,
  `rol_de_aplicacion.py`, `estado_pgvector.py`, `modo_tareas.py`, `sincronizar_contrasenas_demo.py`,
  `credenciales_iniciales.py`, `copia_local.py`, `test_postgres.py`, `cobertura.py`, `release.py`). Los valores
  admitidos de `ENVIRONMENT` están en `app/core/entornos_admitidos.py` (`ALIAS_DE_ENTORNO`), que usa también `Settings`.
- **Mismos comandos, pasos, orden y mensajes** (`[PASO 1/3]`…, `[INFO]`, `[OK]`, `[WARN]`, `[ERROR]`): tabla en el
  README, «3. Instalación y arranque». Solo cambia lo que es del sistema (instalar Python/Node, ventanas minimizadas
  frente a procesos en segundo plano, `--pool=solo` de Celery en Windows, carpeta de logs).
- **Contraseñas del `.env`** (decisión del usuario, 01-12-2026): si faltan, se generan; una que ya existe NO se cambia
  en desarrollo o pruebas aunque sea débil (solo se avisa); fuera de desarrollo/pruebas una débil se sustituye y se
  dice con claridad.
- **PostgreSQL y Redis en Docker en el modo local** (los dos lanzadores): solo en una instalación nueva (SQLite sin
  usuarios) o si el `.env` ya apunta al PostgreSQL de Docker; una SQLite con datos se conserva. `CONTECFLOW_INFRA_DOCKER=0`
  lo omite. Si el `.env` apunta al PostgreSQL de Docker y Docker no responde, se para (antes `setup.sh` volvía a SQLite
  en silencio: una base vacía).
- **Edición de `setup.bat`**: `cmd.exe` lee el `.bat` a trozos mientras se ejecuta; si se cambia con el lanzador en
  marcha ejecuta medias líneas. Cualquier cambio se escribe a un temporal y se sustituye de una vez (`os.replace`).

**Pruebas hechas el 01-12-2026** (resultado en el CHANGELOG): `setup.bat stop` y `setup.bat start` en Windows sobre la
base local existente (SQLite en la 259); `./setup.sh` en Linux dentro de un contenedor `python:3.12-slim` con Node 24 y
el repositorio montado (volúmenes aparte para `.venv` y `node_modules`, base SQLite nueva fuera del repositorio con
`DATABASE_URL`). `./setup.sh docker` no se probó desde ese contenedor: compartiría el daemon y los volúmenes
`contecflow_*` del equipo (los datos reales de PostgreSQL) y los montajes del compose se resolverían con rutas del
contenedor que el daemon no tiene; el modo Docker es el mismo `scripts/docker_stack.py` en los dos lanzadores y se
probó entero en la prueba general del 01-12-2026.

## H. Capacidad: pool de conexiones, analítica aparte y PgBouncer (02-12-2026)

**Incidente que lo motivó.** En local (SQLite, pool por defecto de 5 + 10) varias métricas de
analítica lentas (hasta 189 s) ocuparon todas las conexiones: el login y `/health` dejaron de
responder hasta reiniciar. Conexiones no son usuarios: una petición retiene una conexión solo lo
que dura su consulta; lo que tumba el sistema son consultas lentas compartiendo pool con todo.

**Qué hay ahora.**
- Pool principal configurable: `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT` (por proceso).
- El motor analítico (`app/services/analitica/sql/sesion.py`) usa `motor_de_analitica()`
  (`app/db/session.py`): pool propio y limitado (`ANALITICA_POOL_*`), con `statement_timeout`.
  Si se llena, esa consulta responde `analitica_ocupada` (503); login y operativa no se enteran.
- `ANALITICA_DATABASE_URL`: apunta el motor analítico a una réplica de lectura (las vistas
  `ana_v_*` y el rol `contecflow_analitica` viajan con la replicación física).

**Presupuesto del stack Docker (PENDIENTE 55, 09-12-2026).** El 06-12 se llegó a «too many clients» (100 de 100):
la API sola podía abrir 4 × (10 + 20) = 120 conexiones contra el `max_connections` de 100 de la imagen, y la
dependencia `bind_request_timezone` esperaba la conexión dentro del bucle de eventos (con el pool lleno, el worker se
bloqueaba y dejaba conexiones «idle in transaction»). Ahora el compose fija el pool **por servicio**
(`API_DB_*`, `WORKER_DB_*`, `BEAT_DB_*` y sus `*_ANALITICA_*`), `max_connections=${POSTGRES_MAX_CONNECTIONS:-200}` y
`application_name` (`contecflow-api`, `-worker`, `-beat`): `select application_name, state, count(*) from
pg_stat_activity group by 1, 2` dice de quién es cada conexión. Por defecto, 139 de 200. Medido: con 20 clientes
a la vez, pool 5+15 por worker frente a 10+20: 41,8 frente a 30,8 peticiones/s y 20 conexiones ociosas retenidas en
vez de 38 ([informe](auditoria/55_RENDIMIENTO.md)).

**Dimensionar.** Conexiones a PostgreSQL = servidores × workers × (DB_POOL_SIZE + DB_MAX_OVERFLOW
+ ANALITICA_POOL_SIZE + ANALITICA_MAX_OVERFLOW) + worker/beat de Celery. Debe quedar por debajo de
`max_connections` con margen. Con varios servidores, poner **PgBouncer en modo transaction**
delante de PostgreSQL y apuntar `DATABASE_URL` a él; el `SET LOCAL`/`set_config(..., true)` que
usan RLS y analítica es de transacción y es compatible con ese modo.

**PgBouncer en el compose (PENDIENTE 118, 22-12-2026).** Servicio `pgbouncer` (perfil `pgbouncer`, imagen
`edoburu/pgbouncer` 1.26.2 fijada por digest) en modo transaction delante de la API. Para usarlo, en el `.env`:
`COMPOSE_PROFILES=app,pgbouncer`, `API_DB_DIRECCION=pgbouncer:6432` y `DB_A_TRAVES_DE_PGBOUNCER=1`, y
`setup start`. El servidor ve como mucho `PGBOUNCER_POOL` (40) conexiones de la API, sean cuantos sean los workers y
las réplicas; `PGBOUNCER_MAX_CLIENTES` (1000) son las de los clientes. Comprobado el 22-12-2026 con una base
desechable: autenticación SCRAM, `statement_timeout` 30 s e `idle_in_transaction_session_timeout` 5 min puestos por
PgBouncer (`connect_query`), `set_config(..., true)` y cerrojos de transacción funcionan, y un cliente que manda
`options` en el arranque es rechazado (`unsupported startup parameter in options`): por eso con
`DB_A_TRAVES_DE_PGBOUNCER=1` la API no los manda. El cerrojo de arranque (`solo_uno`, sesión propia) va siempre directo
por `DATABASE_DIRECT_URL`. Worker, beat y migrate conectan directos (sus tiempos de «tareas» van en `options`).
En producción con varias réplicas de la API, un PgBouncer compartido (o uno por nodo) con la misma configuración.

**Gunicorn con `--preload` (PENDIENTE 119, 22-12-2026).** `API_SERVIDOR=gunicorn` arranca la API con
`deploy/gunicorn_conf.py`: el maestro importa la app una vez, congela lo cargado (`gc.freeze`) y los workers nacen con
fork compartiendo esa memoria; cada worker suelta las conexiones heredadas. Por defecto sigue uvicorn
(`--workers`, que lanza cada worker con spawn e importa la app entera en cada uno: 804-939 MB por worker medidos en
la auditoría) hasta medir la diferencia en Linux con la prueba de carga (§9 de RENDIMIENTO).

**Réplica de lectura (PENDIENTE 79, pieza 8; 14-12-2026).** Opcional. Con `DATABASE_READ_URL` el BI, los informes y
las exportaciones pesadas (lista y medida en [RENDIMIENTO.md](RENDIMIENTO.md#réplica-de-lectura-pendiente-79-pieza-8-14-12-2026))
leen de una réplica de PostgreSQL; sin ella todo va a la principal, como siempre. Lo que esas rutas escriben de rebote
(auditoría de la exportación, recibos) sigue yendo a la principal. Si la réplica no responde
(`DATABASE_READ_CONNECT_TIMEOUT_S`), su pool está lleno o va más atrasada que `DATABASE_READ_MAX_LAG_S` (30 s), la
ruta lee de la principal y queda un aviso `contecflow.lectura` en el registro; la comprobación se repite cada
`DATABASE_READ_CHECK_S`. El motor analítico la usa también si no tiene `ANALITICA_DATABASE_URL` propia.

- **En Docker** (una máquina): `docker compose --profile replica up -d postgres-replica` levanta
  `contecflow-postgres-replica`, una réplica en streaming de PostgreSQL 16 que comparte la red del servicio
  `postgres` (copia la base por 127.0.0.1 con la regla de replicación que la imagen trae de serie: la principal no
  se toca). La primera vez hace `pg_basebackup` (con la demo de 907 MB, 16 s medido) en el volumen regenerable
  `contecflow_postgres_replica_data`. En el `.env`:
  `DATABASE_READ_URL=postgresql+psycopg2://<APP_DB_USER>:<APP_DB_PASSWORD>@postgres:5433/<POSTGRES_DB>` y
  reiniciar api, worker y beat. Es el **mismo rol de aplicación**: nunca el superusuario.
- **En otra máquina** (lo que de verdad quita carga a la principal): rol con `REPLICATION` en la principal
  (`CREATE ROLE replicador WITH REPLICATION LOGIN PASSWORD '…'`), una línea
  `host replication replicador <ip-de-la-réplica>/32 scram-sha-256` en su `pg_hba.conf`, y en la réplica
  `pg_basebackup -h <principal> -U replicador -D <datos> -X stream -R` y arrancar con `hot_standby=on`.
  `max_connections` (y `max_worker_processes`, `max_wal_senders`, `max_locks_per_transaction`) de la réplica,
  **iguales o mayores** que los de la principal: PostgreSQL no arranca la réplica si no.
- **RLS en la réplica**: la replicación física copia la base entera, roles y políticas incluidos; no hay nada que
  configurar aparte. Comprobado el 14-12-2026 con la demo: el rol de aplicación sin superusuario ni `BYPASSRLS` en
  las dos, 626 tablas con RLS y 626 políticas en las dos, la empresa ninguna (`app.tenant='-'`) ve 0 proyectos en
  las dos, y en la réplica cualquier escritura falla (`cannot execute UPDATE in a read-only transaction`).
- **Conexiones**: el pool de lectura (`DATABASE_READ_POOL_SIZE` + `_MAX_OVERFLOW`, 3 + 2 por proceso) se abre en la
  réplica, no en la principal; con el perfil, api + worker + beat suman como mucho 81 de 200 en la réplica (91 con el margen de 10 de administración)
  (`tests/test_presupuesto_de_conexiones.py`). En la principal no cambia nada.
- **Consultas largas**: la réplica del perfil va con `hot_standby_feedback=on` para que un informe largo no se
  cancele por lo que llega de la principal; a cambio, la principal retrasa la limpieza de filas muertas mientras
  dura. Si la réplica se queda muy atrás (parada días), se borra su volumen y se vuelve a copiar al arrancar.

**Dirección pública (`PUBLIC_URL`).** El compose la pasa como `FRONTEND_URL` y `BACKEND_URL`; `setup` la rellena
con la web local (`http://localhost:8080`). **En producción, la dirección real** (`https://…`): la usan la URL para
conectar el MCP, los enlaces de los correos y los retornos de SSO.

**Proxy que inspecciona TLS (también en ejecución).** Además de en la construcción (§G), la imagen de la API deja las
CAs del equipo en `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE` (`/etc/ssl/contecflow/ca.pem` = certifi + `deploy/ca/equipo.pem`
si existe): sin ellas, detrás de un proxy así, la IA y los demás servicios externos fallaban con
`CERTIFICATE_VERIFY_FAILED`. La imagen de producción se construye en CI, sin las CAs del equipo de desarrollo.
El agente de «Del ticket al PR» corre en su propio contenedor y no hereda estas CAs: se le da su almacén con
`TICKET_PR_EXTRA_CA_FILE` y el proxy con `TICKET_PR_UPSTREAM_PROXY` (§J.4, TICKET_A_PR.md §14).

**Volúmenes con datos (02-12-2026).** Persistentes y protegidos (externos, `down -v` y `docker-clean` no los borran):
`contecflow_postgres_data` (base), `contecflow_s3_data` (almacén S3) y `contecflow_uploads_data` (`/app/uploads`:
adjuntos de conversaciones y demás ficheros de la app; antes vivían dentro del contenedor y se perdían al recrearlo).
`setup backup` copia los tres; en producción, inclúyelos también en la copia del servidor.

**Recuperación del setup.** `setup start`/`update` paran api/worker/beat/web antes de construir (memoria), construyen
las imágenes de una en una, reintentan una vez si el constructor se corta y reinician la web tras el `up`. Si Docker
se reinicia, los contenedores vuelven solos (`restart` en el compose); si desaparecen, `setup start` los recrea.

**Local = producción.** Desde el 02-12-2026 `setup install|demo|clean|start|update` levanta el stack
Docker completo (el de producción) con controles previos (`setup check`), copias (`setup backup`,
`scripts/copia_docker.py`) y actualización con copia previa (`setup update`). El modo programador
(`setup dev ...`) usa también PostgreSQL y Redis en Docker: SQLite ya no es una base de trabajo; si el
`.env` apunta a una, se pasa a PostgreSQL con aviso y el fichero se deja intacto (sin migrar datos).


## I. Actualizaciones desde Configuración (09-12-2026, PENDIENTE 53)

Especificación: [DECISIONES.md §4](DECISIONES.md). Pantalla: **Configuración → Sistema → Actualizaciones**, solo para
el **superadministrador de plataforma** (la versión es de la instalación, no de una empresa; ninguna empresa puede
verla ni decidirla). API: `GET|POST /api/v1/plataforma/actualizaciones…` (`require_superadmin`).

**Qué hace.** Consulta el origen (`ACTUALIZACIONES_ORIGEN`: GitHub Releases del repositorio o una carpeta con
`versiones/<v>/`), muestra la versión instalada, las publicadas con sus notas y el plan **N-1** (nunca se queda a más
de una versión mayor de la última ni se salta una: con la 5 publicada y la 3 instalada, primero la 4). Una persona
propone una versión permitida con motivo (y referencia del CAB si `ACTUALIZACIONES_EXIGIR_CAB=true`); **otra** la
aprueba o la rechaza (SoD: quien propone no aprueba, y el ejecutor lo vuelve a comprobar en la orden). Al aprobar, la
aplicación deja una **orden firmada** (HMAC con la `SECRET_KEY`) en `ACTUALIZACIONES_DIR/ordenes/` y el ejecutor hace
el resto, en este orden:

| Paso | Qué | Si falla |
|---|---|---|
| `orden` | firma de la orden, SoD y versión instalada = la de la solicitud | no se toca nada |
| `descarga` | manifiesto, firma y paquete; N-1 otra vez con la lista publicada | no se toca nada |
| `verificacion` | firma SSH del manifiesto contra `versiones/firmantes_permitidos` **de la instalación** y SHA-256 del paquete | no se toca nada |
| `parada` | para lo que escribe en la base (Docker: api, worker y beat; local: `setup dev stop`; o `ACTUALIZACIONES_CMD_PARAR`) para que la copia sea el último estado (13-12-2026) | vuelve a arrancar la aplicación |
| `copia` | copia previa de la base (`copia_docker.py` / `copia_local.py`) y de los ficheros que cambian | vuelve a arrancar la aplicación |
| `instalacion` | código del paquete; nunca toca `ACTUALIZACIONES_CONSERVAR` (`.env`, `uploads`, `backups`…) | vuelta atrás |
| `migracion` | `scripts/migrar.py` (en Docker, el servicio `migrate` al reiniciar) | vuelta atrás |
| `reinicio` | local: `setup dev stop/start`; Docker: `scripts/docker_stack.py reconstruir` | vuelta atrás |
| `salud` | `GET /health` hasta `ACTUALIZACIONES_SALUD_INTENTOS` veces | vuelta atrás |

La **vuelta atrás** es automática: restaura ficheros y base de la copia previa (en Docker, en una base **nueva**:
se borra y se crea, así no queda nada de lo que creó la migración nueva; `pg_restore --single-transaction`), reinicia y vuelve a comprobar la salud
(`revertir_ficheros`, `revertir_base`, `revertir_reinicio`, `revertir_salud`). Estado final: `completada`,
`revertida`, `fallida` o `fallida_sin_revertir` (este último pide intervención: restaurar a mano con
`setup restore` y la copia de `ACTUALIZACIONES_DIR`).

**Quién aplica la orden** (`ACTUALIZACIONES_EJECUTOR`):

- `anfitrion` (por defecto; obligatorio con Docker): en el servidor, `./setup.sh actualizar` / `setup.bat actualizar`
  (una pasada) o `python scripts/actualizar.py vigilar` como servicio del sistema (mira cada
  `ACTUALIZACIONES_VIGILAR_CADA_S`). `setup actualizar estado` muestra la versión instalada y las órdenes pendientes.
  Solo usa la biblioteca estándar (y `cryptography` si está), así que corre en el anfitrión sin la aplicación.
- `proceso`: la API lanza el ejecutor en segundo plano al aprobar (solo instalaciones locales sin Docker).

**Firma y origen.** `scripts/release.py publicar` firma `MANIFIESTO.json` con la clave SSH de la etiqueta
(`ssh-keygen -Y sign -n contecflow-version` → `MANIFIESTO.json.sig`) y lo verifica con `versiones/firmantes_permitidos`
(en producción, sin firma válida se para). En GitHub Releases se suben como activos `MANIFIESTO.json`,
`MANIFIESTO.json.sig` y `contecflow-<v>.tar.gz` (y las notas en el cuerpo). Sin salida a internet: copiar la carpeta
`versiones/<v>/` (con `NOTAS.md` opcional) a una carpeta y poner su ruta en `ACTUALIZACIONES_ORIGEN`. Solo claves
`ssh-ed25519`; el ancla de confianza es siempre el fichero de firmantes **local**, nunca el del paquete.

**En Docker, carpeta compartida (09-12-2026; 23-12-2026, PENDIENTE 160).** La API y el ejecutor del anfitrión
trabajan sobre la misma carpeta: `docker-compose.yml` monta `./backups/actualizaciones` en `/app/backups/actualizaciones`
(solo en la API) y el arranque (`scripts/docker_stack.py`, `asegurar_carpeta_de_actualizaciones`) la crea y, en Linux,
la deja **compartida** sin sudo: dueño, quien instala (`SUDO_UID` si va con sudo); grupo, el de la app (10001); escritura
de grupo y setgid en las carpetas. Hasta el 160 se dejaba solo del uid 10001 y el ejecutor del anfitrión no podía ni
crear su bloqueo (`PermissionError`), en cada arranque y también en el reinicio de la propia actualización; ahora, si
le pasa, `setup actualizar` lo explica en vez de dar una traza. Antes no se montaba: la imagen la tenía de solo lectura y `GET …/actualizaciones/aviso`, que se
pide en cada pantalla, daba 500 (`PermissionError`). Si la carpeta falla, el aviso ahora responde igualmente y lo
registra en el log; la pantalla de Actualizaciones sí muestra el error.

**Versión instalada.** `ACTUALIZACIONES_DIR/instalada.json` (versión, ficheros e historial) tras la primera
actualización; antes, `VERSION` del `.env` o la de fábrica (`VERSION_DE_FABRICA` en
`app/core/actualizaciones_ajustes.py`, la misma para la API y para el anfitrión).

**Auditoría.** Cada consulta (`ACTUALIZACION_CONSULTA`, también si falla), propuesta, aprobación, rechazo, paso y
resultado queda en la **cadena HMAC de la plataforma** (`audit_logs` sin empresa, recurso
`actualizacion_de_plataforma`); no hay tabla nueva ni migración. Los pasos del ejecutor van a un diario
(`solicitudes/<id>/diario.jsonl`) que la aplicación lleva a la cadena en cuanto vuelve a estar en marcha (la aplicación
está parada desde antes de la copia, así que restaurar la base no pierde nada guardado por las personas). Proceso BPM: `platform_update`
([BPM.md §16](BPM.md)).

**Ajustes** (`.env`, de la instalación; referencia en [REFERENCIA_DE_AJUSTES.md](REFERENCIA_DE_AJUSTES.md)):
`ACTUALIZACIONES_ORIGEN`, `ACTUALIZACIONES_TOKEN` (secreto, repositorio privado), `ACTUALIZACIONES_PREPUBLICACIONES`,
`ACTUALIZACIONES_MODO` (`docker`|`local`), `ACTUALIZACIONES_EJECUTOR`, `ACTUALIZACIONES_DIR`,
`ACTUALIZACIONES_FIRMANTES`, `ACTUALIZACIONES_CMD_MIGRAR`, `ACTUALIZACIONES_CMD_REINICIO`, `ACTUALIZACIONES_URL_SALUD`,
`ACTUALIZACIONES_SALUD_INTENTOS`, `ACTUALIZACIONES_SALUD_ESPERA_S`, `ACTUALIZACIONES_TIMEOUT_S`,
`ACTUALIZACIONES_PASO_TIMEOUT_S`, `ACTUALIZACIONES_MAX_MB`, `ACTUALIZACIONES_CONSULTA_CADA_S`,
`ACTUALIZACIONES_EXIGIR_CAB`, `ACTUALIZACIONES_COPIAS_CONSERVAR`, `ACTUALIZACIONES_CONSERVAR`,
`ACTUALIZACIONES_VIGILAR_CADA_S`.

**Pruebas.** `tests/test_actualizaciones_ejecutor_pendiente53.py`: de punta a punta con versiones reales generadas
en la prueba (repositorio git con etiquetas `v1.0.0`, `v1.1.0`, `v2.0.0` y `v3.0.0`, paquetes `git archive`,
manifiesto firmado con una clave ed25519 de prueba, base SQLite y servidor de salud): actualización completa, N-1 que
no deja saltar a la 3, migración que falla y salud mala con vuelta atrás, firma y huella alteradas, orden sin SoD o
de otra instalación y paquete con rutas fuera. `tests/test_actualizaciones_pendiente53.py`: API (solo superadmin,
SoD, CAB, origen caído, cadena) y lanzadores. `tests/test_release_firmas.py`: firma del manifiesto al publicar.
**De punta a punta en Docker (23-12-2026, PENDIENTE 160):** `python scripts/prueba_actualizaciones_docker.py`
instala el código de la carpeta como `v90.0.0` en un Docker **aislado** (`docker:dind`, con su propio demonio: no toca
el stack del equipo) con un usuario sin privilegios, y actualiza a `v90.0.1` por la API, como la pantalla: dos
superadministradores, ejecutor `vigilar`, versiones firmadas con una clave de prueba. Comprueba permisos de la
carpeta, avisos, «sin versiones», SoD, pasos, versión instalada, fichero nuevo dentro de la API y salud. Informe en
`.prueba_actualizaciones/informe.json`; `… limpiar` lo borra todo.

### I.1 Ponerlo en marcha en una instalación (23-12-2026, PENDIENTE 160)

La pantalla avisa de lo que falte (en amarillo, con qué hacer), y con lista vacía dice «No hay versiones publicadas:
no se puede comprobar» en vez de «al día».

1. **Firmantes.** `versiones/firmantes_permitidos` con la clave pública de quien publica (`correo
   namespaces="git,contecflow-version" ssh-ed25519 …`). Sin ninguno, se rechaza todo paquete (aviso «Falta quien firme
   las versiones»). Quien publica: `git config gpg.format ssh` y `git config user.signingkey <clave>.pub`.
2. **Dos superadministradores.** Quien propone no aprueba. Desde la consola del servidor (no hay pantalla, a
   propósito): `./setup.sh superadmin nombrar <correo>` (también `listar` y `retirar`; no deja retirar al último).
   Queda en la cadena de la plataforma (`SUPERADMIN_NOMBRADO`/`SUPERADMIN_RETIRADO`, con el usuario del servidor).
   Con el stack Docker en marcha se ejecuta dentro de la API.
3. **Ejecutor.** `./setup.sh actualizar servicio instalar` (o `setup.bat …`): `vigilar` como servicio del sistema
   (systemd; con `sudo`, del sistema y con el usuario que instala; sin sudo, de usuario con `loginctl enable-linger`;
   launchd en macOS; en Windows, tarea al iniciar sesión o, sin permiso, la carpeta Inicio). Deja un latido
   (`vigilante.json`); sin latido reciente la pantalla avisa «Nadie aplicaría lo aprobado». `servicio estado` y
   `servicio quitar`.
4. **Publicar.** `setup release publicar vX.Y.Z` (con revisión independiente; o `--sin-revision "motivo"`, que es un
   riesgo aceptado como `--aceptar-riesgo`: vale en cualquier entorno, queda con motivo, quién y cuándo en el
   manifiesto y en la etiqueta, y la pantalla lo enseña en las notas de esa versión) y después
   `setup release subir vX.Y.Z` (sube la etiqueta y crea la publicación en GitHub Releases con `MANIFIESTO.json`,
   `.sig` y el paquete; hace falta `gh auth login` una vez).
5. **Repositorio privado.** `ACTUALIZACIONES_TOKEN` en el `.env` (token de solo lectura de *Contents* del
   repositorio); sin él, GitHub responde 404 y la pantalla lo muestra como error del origen.
6. **Salud.** En Docker, si no hay `ACTUALIZACIONES_URL_SALUD`, el ejecutor pide `/health` a la web publicada
   (`PUBLIC_URL` o `WEB_PORT`, por defecto `http://127.0.0.1:8080`). Hasta el 160 usaba `BACKEND_URL`, que el `.env`
   que crea setup no trae: pedía «/health» sin servidor y **toda** actualización acababa vuelta atrás.


## J. Anfitrión Docker dedicado para los agentes de código (09-12-2026, PENDIENTE 46 y 44)

Los agentes de «Del ticket al PR» ejecutan código que no es de fiar. En producción **no** corren en el Docker de la
aplicación ni el worker recibe `/var/run/docker.sock`: van a un demonio Docker propio, aislado, al que la API y el
worker hablan por TCP con TLS mutuo. Detalle técnico y pruebas: [TICKET_A_PR.md §14 y §15](integraciones/TICKET_A_PR.md).

### J.1 En el mismo servidor (perfil `agentes`)

```bash
docker compose -f docker-compose.yml -f deploy/docker-compose.agentes.yml --profile app --profile agentes up -d
```

- `agentes` (`docker:27.5.1-dind`, `AGENTES_IMAGE`): demonio propio con TLS mutuo en el 2376; genera sus certificados
  en el volumen `agentes_certs`. La API y el worker montan solo la subcarpeta `client`, de solo lectura, y reciben
  `TICKET_PR_DOCKER_HOST=tcp://agentes:2376`, `TICKET_PR_DOCKER_TLS_VERIFY=true`,
  `TICKET_PR_DOCKER_CERT_PATH=/certs/agentes` y `TICKET_PR_DOCKER_HOST_REQUIRED=true`.
- Redes: `agentes_control` (interna, sin salida) con la API, el worker y el demonio; `agentes_salida`, solo el demonio.
  **El demonio no está en la red de la aplicación**: ni él ni sus contenedores llegan a postgres, redis, s3 ni a la
  API. Dentro, cada agente va en una red `--internal` propia y solo sale por el proxy de la lista blanca, que no
  conecta con redes privadas.
- Límites del anfitrión entero: `AGENTES_CPUS` (4), `AGENTES_MEMORIA` (8g), `AGENTES_PIDS` (4096); los de cada agente
  siguen en `TICKET_PR_CPUS`, `TICKET_PR_MEMORY_MB`, `TICKET_PR_PIDS_LIMIT` y los tiempos máximos.
- El cliente `docker` (solo el binario) viene en la imagen del backend (`DOCKER_CLI_IMAGE`, `docker:27.5.1-cli`).
- `docker:dind` necesita `privileged`: es un demonio Docker. Por eso es un servicio aparte en sus propias redes; si
  eso no basta, J.3.

### J.2 Comprobar

- **Desde la aplicación**: Configuración › Del ticket al PR › Probar: «Anfitrión de los agentes» = correcto, «Anfitrión
  dedicado · con TLS mutuo · Docker … · N contenedores del agente ahora». Si dice «Docker local» con el anfitrión
  exigido, no se ejecutará nada (`ticket_pr_anfitrion_no_dedicado`).
- **Desde el servidor**: `docker compose … ps agentes` (sano) y, desde el worker,
  `docker -H tcp://agentes:2376 --tlsverify --tlscacert /certs/agentes/ca.pem --tlscert /certs/agentes/cert.pem
  --tlskey /certs/agentes/key.pem info`.
- **Aislamiento** (lo mismo que el test `tests/docker/test_anfitrion_agentes_docker.py`, medido el 09-12-2026): un
  agente no resuelve ni conecta con postgres/redis, sale solo a lo permitido (403 lo demás), corre como uid 1000 sin
  capacidades, raíz de solo lectura y con sus límites de memoria y procesos, y al acabar no quedan contenedores,
  redes ni volúmenes.

### J.3 En otra máquina (más aislamiento)

Un servidor (o VM) solo para los agentes, sin acceso a la red de la aplicación salvo el puerto 2376 desde la API y el
worker: instala Docker, activa TLS mutuo en el demonio ([guía de Docker «Protect the Docker daemon socket»]
(https://docs.docker.com/engine/security/protect-access/)), copia `ca.pem`, `cert.pem` y `key.pem` del cliente a la
API y al worker y pon `TICKET_PR_DOCKER_HOST=tcp://<anfitrión>:2376`, `TICKET_PR_DOCKER_CERT_PATH=<carpeta>` y
`TICKET_PR_DOCKER_HOST_REQUIRED=true`. Cortafuegos: entrada solo 2376 desde la API y el worker; salida solo a lo que
necesite la lista blanca (API del modelo, registros de paquetes que la empresa permita) o al proxy corporativo.
Opcional: runtime gVisor o Kata para los agentes.

### J.4 Detrás de un proxy corporativo (con o sin inspección TLS)

- `TICKET_PR_UPSTREAM_PROXY=http://proxy.empresa:8080`: el proxy de la lista blanca reenvía a él y nunca sale directo.
  En el anfitrión dedicado, el proxy corporativo debe ser alcanzable desde `agentes_salida`.
- Si el proxy **inspecciona TLS**: `TICKET_PR_EXTRA_CA_FILE` = un PEM **completo** (raíces públicas + CA del proxy;
  el mismo `deploy/ca/equipo.pem` de §G sirve) en el worker. El agente lo recibe como almacén de confianza en un
  volumen de solo lectura. Sin él, la ejecución falla con «La conexión TLS con agente no es de confianza…»
  (`ticket_pr_tls_no_confiable`) en vez de un error genérico; si falta en el servidor, el mismo código con el host de
  Git.
- El servidor (API/worker) sale por `HTTPS_PROXY`/`NO_PROXY` del entorno: desde el 09-12-2026 también las peticiones
  con guardia de salidas (antes las ignoraban).

### J.5 Limpieza

Cada fase borra su contenedor, su red y sus volúmenes al acabar. Lo que quede de un worker caído a mitad lo borra la
sincronización periódica (cada 5 min) cuando pasa `TICKET_PR_ORPHAN_MAX_AGE_MIN` (300 min; nunca menos de 245). A mano:
`docker -H … ps -a --filter label=contecflow.ticket_pr=1`.


## K. Workers de la API que «mueren»: latido de uvicorn y vigía del bucle (10-12-2026, PENDIENTE 67)

**Síntoma.** En el log de `api`: `Waiting for child process [N]` / `Child process [N] died`; nginx da 502
(`upstream prematurely closed connection`) a lo que atendía ese worker y cierra sus WebSocket.

**Mecanismo (medido con uvicorn 0.54 en el contenedor).** El proceso padre manda un latido a cada worker y lo mata si
no contesta en `--timeout-worker-healthcheck` segundos (uvicorn trae 5). El latido lo contesta un **hilo** del worker:

- un bucle de eventos bloqueado por E/S (consulta síncrona, `time.sleep`) **no** mata al worker (suelta el GIL;
  probado: 8 s dormido → 200), pero congela todas sus peticiones y WebSockets;
- un worker que **retiene el GIL** más que el plazo **sí** muere (probado: regex de 5 s → `Child process died`). En
  esta aplicación lo que más retiene el GIL es la recolección completa del GC: 1,5-2,0 s en reposo sobre los ~4,5
  millones de objetos que deja el arranque;
- un worker recién lanzado tampoco contesta mientras arranca (importar la app tarda 60-100 s en el Docker local; uno
  murió a los 5 s del arranque de las 05:30:18).

**Lo que hay ahora.**

| Qué | Dónde | Ajuste |
|---|---|---|
| Plazo del latido: 30 s (antes 5) | `docker-compose.yml`, servicio `api` | `API_TIMEOUT_LATIDO_WORKER` |
| `gc.freeze()` al acabar el arranque (recolección completa 1,48 s → 0,000 s; 0,055 s con 600.000 objetos nuevos) | `app/main.py` → `app/core/vigia_del_bucle.py` | `GC_CONGELAR_TRAS_ARRANQUE` |
| Aviso `bucle de eventos bloqueado X s … lo bloquea:` con la pila del hilo del bucle mientras sigue parado, y `recuperado tras X s` | `app/core/vigia_del_bucle.py` | `VIGIA_BUCLE_ACTIVO`, `VIGIA_BUCLE_UMBRAL_S` (1 s), `VIGIA_BUCLE_INTERVALO_S` |
| Volcado de `faulthandler` a stderr (pila de todos los hilos, funciona con el GIL retenido) si el bucle sigue parado | ídem | `VIGIA_BUCLE_VOLCADO_S` (3 s; **menor** que `API_TIMEOUT_LATIDO_WORKER`) |
| Aviso `pausa del recolector (GC) de X s` | ídem | `VIGIA_GC_UMBRAL_S` (0,5 s) |
| El pid de cada línea de log (`[pid]`), para cruzarlo con `Child process [N] died` | `app/main.py` | — |

**Si vuelve a pasar.** `docker logs contecflow-api 2>&1 | grep -E "died|bucle de eventos|pausa del recolector|Thread 0x"`:
el volcado (`Thread 0x… (most recent call first)`) y el aviso llevan la pila de lo que bloqueó, y el `[pid]` dice qué
worker era. No subir `API_TIMEOUT_LATIDO_WORKER` para esconder un bloqueo: arreglar lo que diga la pila (una
consulta síncrona en `async def` va al pool de hilos con `run_db`, `app/core/async_db.py`; vigilante
`tests/test_bucle_de_eventos_p67.py`).
