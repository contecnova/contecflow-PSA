# contecflow — Guía de implantación y operación

Antes era la «Parte A» del [README](../README.md) (PENDIENTE 155, 22-12-2026). Para quien instala, configura, opera y mantiene la plataforma; misma numeración (§1-§16). El uso de la aplicación está en el [manual funcional](MANUAL_FUNCIONAL.md).


---

## 1. Qué es contecflow y cómo está construido

### 1.1 Qué es

contecflow es una plataforma **PSA + ITSM multiempresa**: una sola instalación sirve a varias empresas aisladas entre sí (filtro del ORM y, en PostgreSQL, políticas RLS; ver [7](#7-multiempresa-y-aislamiento-de-datos)). Módulos principales:

- Proyectos, planificación, imputaciones de horas, ausencias y recursos.
- Service Desk (incidencias, peticiones, problemas, cambios, SLA), CMDB, software y vulnerabilidades, licencias y activos (ALM).
- Clientes, CRM, pipeline comercial, portal de clientes, proveedores y flujo de demanda.
- Finanzas (facturación, gastos, rentabilidad, presupuestos), BI y analítica.
- BPM, automatizaciones y motor de aprobaciones.
- Colaboración (chat, llamadas, reuniones), inteligencia artificial, agentes MCP y del ticket al PR.

### 1.2 Arquitectura

```
                    Navegador (SPA React 18)
                           │  mismo origen: cookies httpOnly + comprobación CSRF de Origin
          ┌────────────────┴────────────────────┐
  Local: Vite :3000                      Docker: nginx «web» (127.0.0.1:8080)
  proxy /api → :8000 (con WebSocket)     /api/ → api:8000 · WebSocket (Upgrade) · /health,
          └────────────────┬────────────────────┘  /ready, /status → api · resto → index.html
                           ▼
  ┌──────────────── API FastAPI (app/main.py, uvicorn) ────────────────┐
  │ /api/v1 · /health · /ready · /status · /metrics                    │
  │ endpoints (app/api) → servicios (app/services) → modelos (app/models)│
  │ multiempresa: TenantSession + RLS · CSRF · cabeceras · limitador    │
  └───┬─────────────┬───────────────┬──────────────────┬───────────────┘
      ▼             ▼               ▼                  ▼
  PostgreSQL 16   Redis 7         Ficheros:          Servicios externos:
  (SQLite en      broker Celery,  S3 compatible      8 proveedores de IA, M365,
   desarrollo)    limitador, WS,  (versitygw) o      Jira, Slack, Stripe, Twilio,
      ▲           pub/sub         uploads/ local     DocuSign, SMTP/IMAP…
      │             ▲
  ┌───┴─────────────┴──────────┐    Observabilidad (perfil observability):
  │ Celery worker (app.worker) │    Prometheus ← /metrics (API, worker :9808,
  │ Celery beat (62 entradas)  │    beat :9809, exportadores) → Alertmanager
  └────────────────────────────┘    → Grafana (6 paneles)
```

- **Planificador**: Celery beat (recomendado y el que usan los scripts y Docker) o APScheduler dentro del proceso de la API (`ENABLE_APSCHEDULER=1`, valor por defecto del código), que replica el mismo calendario. Nunca los dos ([13.3](#133-planificador-celery-beat-o-apscheduler)).
- **Ficheros**: con `AWS_ACCESS_KEY` y `AWS_SECRET_KEY` van a S3 (en Docker, el servicio `s3`, versitygw); si no, a `uploads/` (`UPLOAD_DIR`). Todo fichero pasa por `app/services/s3_service.py` con URL firmada. El respaldo local tiene límite por fichero y tipo y una cuota total (`ALMACEN_LOCAL_CUOTA_MB`, `ALMACEN_LOCAL_AVISO_PCT`, `ALMACEN_LOCAL_MAX_MB_POR_TIPO`): Configuración › Almacenamiento avisa de que se usa disco local y, lleno, se rechaza con `almacen_local_lleno`; `setup migrar-almacen-s3` lo pasa a S3 (PENDIENTE 76).
- **IA**: `PROVIDER_CATALOG` (`app/services/ai_provider_service/catalogo.py`) declara 8 proveedores: `anthropic`, `openai`, `gemini`, `deepseek`, `groq`, `mistral`, `ollama` y `azure`.
- **Almacén analítico**: un fichero DuckDB por empresa (`ANALITICA_ALMACEN_DIR`) que carga cada hora la tarea `analitica-carga-almacen` del motor analítico; el OLAP compartido entre empresas y su carga nocturna se retiraron el 29-11-2026 ([§33.10](MANUAL_FUNCIONAL.md#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)).

### 1.3 Componentes y versiones

Versiones fijadas en `requirements.txt` y declaradas en `frontend/package.json`. **Lockfiles (04-12-2026):** lo que se
instala de verdad son los `requirements*.lock` (todas las dependencias, también las indirectas, con sus hashes, para
Linux y Windows) con `pip install --require-hashes`; se regeneran con `python scripts/bloquear_dependencias.py`
(necesita `uv`; `--actualizar` deja subir las indirectas) y un test (`tests/test_lockfiles_al_dia.py`) falla si un
`.txt` y su `.lock` no casan. El frontend usa `package-lock.json` (`npm ci`). `make pip-audit` revisa el lock.


| Pieza | Versión |
|---|---|
| Python | ≥ 3.10 (`setup.sh`); imagen Docker `python:3.12-slim` |
| FastAPI / Pydantic / pydantic-settings | 0.135.3 / 2.12.5 / 2.14.2 |
| Uvicorn | 0.54.0 (`[standard]` fuera de Windows) |
| SQLAlchemy / Alembic | 2.0.36 / 1.13.0 |
| psycopg2-binary | 2.9.11 (imagen `pgvector/pgvector:pg16`: PostgreSQL 16 con pgvector, D3 del gestor documental) |
| Celery / redis-py / APScheduler | 5.6.3 / 6.4.0 / 3.11.2 (imagen `redis:7-alpine`) |
| PyJWT / bcrypt / slowapi | 2.15.0 / 4.0.1 / 0.1.9 |
| prometheus-client / instrumentator / sentry-sdk | 0.21.1 / 8.1.0 / 2.57.0 |
| boto3 / duckdb / pandas / scikit-learn | 1.42.83 / 1.3.0 / 2.2.3 / 1.5.0 |
| ML opcional (`requirements-ml.txt`) | torch, sentence-transformers, prophet, lightgbm… (lo instala el setup si existe el fichero) |
| React / TypeScript / Vite | ^18.3.1 / ^6.0.3 / ^7.1.12 (imagen `node:24-alpine`, npm 11) |
| TanStack Query / react-router-dom / axios | ^5.45.0 / ^7.18.3 / ^1.21.1 |
| Tailwind / zod / Vitest / recharts | ^3.4.4 / ^4.6.7 / ^4.1.5 / ^2.12.7 |

### 1.4 Estructura del repositorio

| Carpeta / fichero | Contenido |
|---|---|
| `app/` | Backend: `main.py` (aplicación, middlewares, `/health`, arranque), `worker.py` (Celery y calendario), `api/` (endpoints y routers), `services/` (lógica de negocio), `models/`, `schemas/`, `core/` (configuración, seguridad, métricas, capacidades), `db/` (sesión, multiempresa, RLS, semillas), `integrations/` |
| `alembic/` | Migraciones (`versions/`) y `NAMING_CONVENTION.md` |
| `frontend/` | SPA (`src/`), `nginx.frontend.conf`, `vite.config.js`, scripts de i18n y lint |
| `tests/`, `tests_e2e/` | Pruebas de backend (pytest) y extremo a extremo (Playwright) |
| `scripts/` | Utilidades: migrar, comprobar esquema, rol de BD, copias, despliegue, modo Docker, semillas, auditorías, `ci_local.sh` |
| `deploy/` | `Dockerfile.backend` y `Dockerfile.frontend` |
| `ops/` | Prometheus (objetivos y reglas), Alertmanager (generador de configuración) y Grafana (aprovisionamiento y paneles) |
| `docs/` | Documentación por tema |
| `docker-compose.yml` | Único compose, con perfiles |
| `setup.sh`, `setup.bat` | Instalación y arranque (Linux/macOS y Windows) |
| `.env.example` | Plantilla de variables para el operador |
| `seed_*.json` | Datos de la semilla demo (usuarios, clientes, plantillas de correo) |
| `uploads/`, `backups/` | Ficheros locales y copias (no se versionan) |

---

## 2. Requisitos

### 2.1 Software

| Pieza | Instalación normal (todo en Docker) | Modo programador (`setup dev`) |
|---|---|---|
| Docker con Compose v2 | Obligatorio (2.20 o superior recomendado). Si falta, el setup intenta instalarlo: winget en Windows, Homebrew en macOS o el gestor de paquetes en Linux. En Windows necesita WSL2 | Obligatorio: PostgreSQL y Redis van en Docker |
| Python | 3.10 o superior, solo para lanzar el setup (biblioteca estándar) | 3.10 o superior; si falta, se instala |
| Node.js y npm | No hace falta: la web se construye dentro de la imagen | 18 o superior; si falta, se instala |
| Git | Para que `update` traiga el código; sin él se actualiza con el que hay | Igual |
| PostgreSQL 16, Redis 7 y almacén S3 | Van en contenedores; no se instala nada en el equipo | PostgreSQL y Redis en contenedores; los ficheros, en `uploads/` |

SQLite ya no es una base de trabajo (desde el 02-12-2026).

### 2.2 Hardware

`setup check` lo comprueba antes de cada arranque:

| | Mínimo (por debajo, para) | Recomendado (por debajo, avisa) |
|---|---|---|
| Memoria para Docker | 4 GB | 6 GB |
| Disco libre | 10 GB | 20 GB |

Los consumos que se pueden ajustar en el `.env`: `API_WORKERS` (4 procesos), `WORKER_CONCURRENCY` (4), `REDIS_MAXMEMORY` (256 MB), `PROMETHEUS_RETENTION` (15 días), `PROMETHEUS_RETENTION_SIZE` (5 GB) y `ALERTMANAGER_RETENTION` (120 h).

### 2.3 Puertos

Se publican solo en `127.0.0.1`.

| Puerto | Servicio | Variable |
|---|---|---|
| 8080 | Web y API (nginx) | `WEB_PORT` |
| 5434 | PostgreSQL | `POSTGRES_PORT`; con `setup dev`, `CF_POSTGRES_PORT` |
| 6381 | Redis | `REDIS_PORT`; con `setup dev`, `CF_REDIS_PORT` |
| 9003 | Almacén S3 | `MINIO_PORT` |
| 3001 | Grafana | `GRAFANA_PORT` |
| 9090 | Prometheus | `PROMETHEUS_PORT` |
| 9093 | Alertmanager | `ALERTMANAGER_PORT` |
| 3000 y 8000 | Web (Vite) y API, solo con `setup dev` | `FRONTEND_PORT` y `BACKEND_PORT` |
| 9808 / 9809 | `/metrics` del worker y de beat (solo red interna) | `CELERY_METRICS_PORT` |

---

## 3. Instalación y arranque (setup.sh y setup.bat)

`setup.sh` (Linux, macOS, Git Bash) y `setup.bat` (Windows; en PowerShell, `.\setup.bat`) son la entrada única y hacen lo mismo. Por defecto levantan **todo en Docker, igual que en producción** (`scripts/docker_stack.py`). Sin argumentos, o con `help`, enseñan la ayuda.

### 3.1 Comandos

| Comando | Qué hace |
|---|---|
| `install` | Comprueba el equipo, construye y arranca. Si la base está vacía, pregunta: 1 = datos de ejemplo, 2 = solo `admin` |
| `demo` (alias `seed`) | **Rehace la base desde cero** con los datos de ejemplo; antes guarda una copia de la que hubiera |
| `clean` (alias `zero`, `cero`, `admin-only`) | Arranca y **borra todos los datos** salvo `admin`. No hace copia: lanza antes `backup` |
| `start` | Arranca conservando los datos y aplica las migraciones pendientes. `start demo` y `start clean` equivalen a los dos anteriores |
| `stop` | Para todos los contenedores; conserva los datos |
| `status` | Estado de los contenedores y direcciones |
| `check` | Solo las comprobaciones: Docker, WSL2, Compose, memoria, disco y puertos |
| `update` | Trae el código, hace una copia, descarga y reconstruye las imágenes, migra y comprueba que responde. Sin copia no actualiza |
| `actualizar [aplicar\|vigilar\|estado]` | Aplica la versión aprobada en Configuración, Actualizaciones; si falla, vuelve a la anterior |
| `backup` | Copia de la base y de los ficheros en `backups/` ([10](#10-copias-de-seguridad-y-restauración)) |
| `restore <carpeta>` | Verifica la copia, para la aplicación y restaura; pide confirmación |
| `prueba-recuperacion [<carpeta>]` | Ensaya la recuperación en un entorno aparte y deja el acta |
| `pruebas-intrusion <url>` | ZAP y nuclei en Docker contra la instalación |
| `migrar-almacen-s3 [--simular\|--sin-borrar\|--limite N\|--prefijos a,b]` | Pasa los ficheros de `uploads/` al almacén S3 ([docs/ALMACENAMIENTO.md](ALMACENAMIENTO.md)) |
| `docker-clean` | Borra los volúmenes regenerables; conserva PostgreSQL y S3. Solo en desarrollo o pruebas |
| `dev [install\|demo\|clean\|start\|stop\|update\|backup\|restore <carpeta>]` | Modo programador: API y web en el equipo, con recarga en caliente; PostgreSQL y Redis en Docker |
| `test-postgres`, `e2e`, `cobertura`, `lint-css` | Pruebas y calidad a mano ([16.6](#166-calidad-a-mano-postgresql-cobertura-y-stylelint)) |
| `release …` | Proceso de versión ([docs/DESPLIEGUE.md](DESPLIEGUE.md)) |

`docker`, `docker-start` y `docker-up` equivalen a `start`; `docker-stop`, a `stop`; `docker-status`, a `status`. Para no preguntar (CI): `SETUP_INIT_MODE=demo ./setup.sh start` (o `clean`).

Variables del modo programador: `BACKEND_PORT`, `FRONTEND_PORT`, `BACKEND_HOST` (`0.0.0.0` abre la API a la red local), `CF_POSTGRES_PORT`, `CF_REDIS_PORT`, `CONTECFLOW_TAREAS` (`auto`, `celery` o `integrado`; [13.3](#133-planificador-celery-beat-o-apscheduler)) y `CONTECFLOW_INFRA_DOCKER=0` (usar un PostgreSQL propio).

### 3.2 `demo`, `clean`, `install` y `update` paso a paso

En Docker (lo normal):

1. Comprueba el equipo ([3.4](#34-modo-docker-por-defecto-setup-installdemocleanstartstopstatusupdatecheck)).
2. Completa el `.env` con lo que falte ([3.5](#35-qué-escribe-en-env)) y crea los volúmenes persistentes.
3. Con `demo`, copia la base actual y la rehace vacía. Con `update`, antes trae el código y hace la copia.
4. Construye las imágenes, aplica las migraciones (si fallan, la API no arranca) y levanta todo.
5. Espera a que la API responda (hasta 5 minutos), carga los datos si se pidieron y enseña direcciones y usuarios.

Con `setup dev`: prepara `.venv` y `frontend/node_modules` (solo si cambiaron sus dependencias), levanta PostgreSQL y Redis en Docker, migra y comprueba el esquema, y arranca API, worker, beat y Vite en el equipo. `setup dev update` actualiza dependencias y esquema sin arrancar; `setup dev stop` no para los contenedores.

`demo` y `clean` se niegan fuera de desarrollo o pruebas.

#### Datos de demostración (10 años de uso)

`demo` siembra la base (`app/db/seed_parts/*`) y después la **historia** (`app/db/seed_parts/historia/`, contrato en su
`LEEME.md`): la empresa demo como si llevase 10 años en uso, con datos ficticios y reproducibles (semilla fija). Medido
el 13-12-2026 en PostgreSQL de Docker (este equipo): **~4 min** la siembra completa (233 s; más ~3 min de migraciones
en una base vacía), **~789.000 filas** en 599 tablas: 324.000 imputaciones, 52.000 partes de horas, 26.000 solicitudes
de aprobación con 43.000 pasos y 42.000 decisiones, 39.000 tareas en épicas y sprints, 23.000 eventos de ausencia,
7.800 ausencias, 6.200 gastos, miles de tickets, comentarios, documentos y mensajes; 185 personas activas con
jerarquía, 352 proyectos y 133 clientes. Ninguna tabla con menos de 10 filas salvo 11 exentas con motivo (cachés,
colas, llaveros), ninguna persona activa con la bandeja, sus solicitudes, imputaciones, ausencias, tareas o avisos
vacíos, ningún proyecto sin miembros, épicas, tareas, sprints (si es ágil), hitos, riesgos, documentos, imputaciones
o aprobaciones, ningún cliente sin contactos, contratos, facturas, tickets o documentos, y todos los tipos de
aprobación, flujo del BPM y disparador de automatización con instancias. Lo que se siembra con efectos fuera (SSO,
integraciones, webhooks, políticas, retención) queda **desactivado**. Service desk, conocimiento, CMDB, colaboración
y ML/BI llevan datos propios (`p63`-`p67`, ~517.000 filas, ~4 min): 13.600 tickets con conversación, SLA, CSAT,
problemas y cambios con CAB; wikis, KB, cuaderno y documentos (500 con fichero real ligero en el almacén); 1.200 CIs
con dependencias, software y vulnerabilidades; chat, portal, reuniones, NPS, auditorías y OKR; y modelo de sobrecoste
entrenado, predicciones y series de 10 años con anomalías etiquetadas (`tags`/`raw_event` = `anomalia:<clave>`) para
que cada pantalla de ML y BI tenga qué enseñar. Además (PENDIENTE 77): `p12_tipos_bce` activa la actualización
automática de los tipos del BCE y carga su histórico (~160.000 tipos, ~24 s, necesita red) y `p80_proyecto_contecflow`
siembra el proyecto **«Contecflow · plataforma PSA a medida»** (PRJ-CFLOW, ~5.800 filas, ~11 s) sacado del historial
real del repositorio, con su presupuesto de IA y herramientas, UAT, PIR y wiki (docs/PRESUPUESTOS_Y_DIVISAS.md). Repetirlo no duplica (cada módulo deja su
entrada `SEED_HISTORIA` en la auditoría). Comprobarlo: `python scripts/medir_siembra_demo.py` (sale con 1 si algo
queda vacío). Solo la base: `python -m app.db.seed --sin-historia`; solo la historia:
`python -m app.db.seed_parts.historia [módulo…] [--forzar]`.

### 3.3 Lo que cambia por sistema

Solo afecta al modo programador (`setup dev`); en Docker es igual en todos.

| | `setup.sh` (Linux, macOS, Git Bash) | `setup.bat` (Windows) |
|---|---|---|
| Python si falta | Homebrew, apt, dnf, yum, pacman, zypper o apk | Descarga 3.12.7 de python.org; además instala `pip-system-certs` (certificados de Windows para Python, proxy corporativo) |
| Node si falta | Homebrew o NodeSource / paquetes del sistema | Descarga 20.11.0 de nodejs.org |
| Procesos | En segundo plano con su PID en `${TMPDIR:-/tmp}`; `Ctrl+C` en ese terminal o `./setup.sh stop` los para | Una ventana minimizada por proceso («Contecflow Backend», «Worker», «Beat», «Frontend»); `setup.bat stop` las cierra por título y libera los puertos |
| Worker de Celery | `--concurrency=2` | `--pool=solo` (Celery en Windows no usa el pool por defecto) |
| Consola | — | `PYTHONUTF8=1` para que el sembrado no falle por la página de códigos (también lo fija `setup.sh`, por igual) |

### 3.4 Modo Docker (por defecto: `setup install|demo|clean|start|stop|status|update|check`)

Lo hace `scripts/docker_stack.py` (igual en los dos lanzadores). Antes de nada, `comprobar`
(`setup check`): Docker instalado (Windows: winget lo instala), WSL2, daemon (lo enciende), Docker
Compose v2 (≥ 2.20 recomendado), memoria de Docker (≥ 4 GB, aviso < 6), disco libre (≥ 10 GB, aviso
< 20), puertos publicados libres o ya del stack, git y aviso si el modo dev sigue arrancado. Después
completa el `.env`, crea los volúmenes persistentes, construye y levanta infraestructura + `app` + `observability`, intenta `host-metrics` aparte, espera a la API (5 min), alinea la contraseña de Grafana y, con `demo`/`clean`, siembra dentro del contenedor `api`. Detalle en [4](#4-docker-y-observabilidad).

### 3.5 Qué escribe en `.env`

Nunca sobrescribe un valor válido; solo rellena lo que falta o es un marcador (`CHANGE_ME…`, `REPLACE_ME…`, `TODO…`, `PLACEHOLDER…`, `YOUR_…`). Lo hace `scripts/preparar_local.py` (los dos lanzadores) o `scripts/docker_stack.py` (modo Docker).

| Variable | Quién | Valor |
|---|---|---|
| Todo el fichero | `preparar_local.py env` | Si no hay `.env` (o está vacío), una copia de `.env.example` |
| `SECRET_KEY` | `preparar_local.py env` | 64 hex aleatorios si falta, mide < 32 o es un marcador |
| `CLIENT_PORTAL_SECRET`, `WEBHOOK_SECRET` | `preparar_local.py env` | 64 hex aleatorios si faltan o son un marcador |
| `SUPERADMIN_EMAIL` | `preparar_local.py env` | `admin@company.com` si falta |
| `SUPERADMIN_PASSWORD`, `DEFAULT_USER_PASSWORD` | `preparar_local.py env` | Aleatorias (+ `Aa1!`) si **faltan** o son un marcador. Una que ya existe **no se cambia** en desarrollo o pruebas aunque sea débil (p. ej. `contecflow2024!`): solo se avisa. Fuera de desarrollo/pruebas, una débil se sustituye por una aleatoria y se dice con claridad |
| `ENVIRONMENT` | `preparar_local.py env` | `development` si falta; si el valor no es canónico ni un alias admitido, el setup se para |
| `ANALITICA_CLAVE_FIRMA` | `preparar_local.py env`, `docker_stack.py` | Clave de firma de recibos del motor analítico, si falta |
| `ALLOWED_ORIGINS` | `preparar_local.py env` / `docker_stack.py` | Añade `http://localhost:$FRONTEND_PORT` y `http://localhost:$BACKEND_PORT` (local) o el origen de la web (Docker, `http://localhost:8080`); sin él el login da 403 por CSRF |
| `POSTGRES_USER`, `POSTGRES_DB`, `MINIO_ROOT_USER` | `preparar_local.py infra` (con Docker), `docker_stack.py` | `contecflow` |
| `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD` | ídem | Aleatoria; si el volumen ya existe, `contecflow_dev` para no romper la autenticación |
| `REDIS_PASSWORD` | ídem | Aleatoria (Redis con `requirepass`; la app la añade a `REDIS_URL`) |
| `DATABASE_URL`, `REDIS_URL` | `preparar_local.py infra` (instalación nueva con Docker) | PostgreSQL `127.0.0.1:${CF_POSTGRES_PORT:-5434}` y Redis `127.0.0.1:${CF_REDIS_PORT:-6381}` |
| `REDIS_URL` | `scripts/modo_tareas.py`, al arrancar | El primer Redis que responda (6379 local o el de Docker), solo si faltaba |
| `APP_DB_USER`, `APP_DB_PASSWORD`, `DATABASE_MIGRATIONS_URL` | `scripts/rol_de_aplicacion.py`, `docker_stack.py` | Rol `contecflow_app` con contraseña generada; las migraciones van con el dueño |
| `METRICS_AUTH_TOKEN`, `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | `docker_stack.py` | Aleatorios (`admin` como usuario) |

El `.env` contiene secretos: no se sube al repositorio. Lista completa de variables: [6](#6-configuración-y-variables-de-entorno) y `docs/REFERENCIA_DE_AJUSTES.md`.

### 3.6 Logs y PID

| Proceso | Linux / macOS (`setup.sh`) | Windows (`setup.bat`) |
|---|---|---|
| API | `${TMPDIR:-/tmp}/contecflow-backend.log` (PID en `contecflow-backend.pid`) | `%TEMP%\contecflow-backend.log` y `.err.log` |
| Web (Vite) | `${TMPDIR:-/tmp}/contecflow-frontend.log` (`.pid`) | `%TEMP%\contecflow-frontend.log` y `.err.log` |
| Worker | `${TMPDIR:-/tmp}/contecflow-worker.log` (`.pid`) | `%TEMP%\contecflow-worker.log` |
| Beat | `${TMPDIR:-/tmp}/contecflow-beat.log` (`.pid`); calendario en `contecflow-celerybeat-schedule` | `%TEMP%\contecflow-beat.log`; `%TEMP%\contecflow-celerybeat-schedule` |
| Docker | `docker compose logs -f api worker beat` | igual |

### 3.7 Puertos y host

`BACKEND_PORT=8010 FRONTEND_PORT=3010 ./setup.sh start` cambia los puertos en Linux/macOS; en Windows, `set BACKEND_PORT=8010` y `set FRONTEND_PORT=3010` antes de `setup.bat start`; con `make`, `make dev BACKEND_PORT=8010`. `CF_POSTGRES_PORT` y `CF_REDIS_PORT` cambian dónde publica Docker PostgreSQL y Redis en el modo local y lo que se escribe en `DATABASE_URL`/`REDIS_URL` (los dos lanzadores). Los orígenes de `FRONTEND_PORT` y `BACKEND_PORT` se añaden solos a `ALLOWED_ORIGINS`.

### 3.8 Instalación manual (sin los scripts)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install --require-hashes -r requirements.lock
cp .env.example .env                                   # y edítalo: SECRET_KEY, contraseñas, DATABASE_URL, REDIS_URL
python scripts/migrar.py && python scripts/comprobar_esquema.py
ENVIRONMENT=development python -m app.db.seed          # o: python scripts/reset_to_admin_only.py
ENABLE_APSCHEDULER=0 ENABLE_CELERY_BEAT=1 uvicorn app.main:app --reload --port 8000
celery -A app.worker.celery_app worker --loglevel=info -Q celery,documentos,pesadas  # Windows: añade --pool=solo
celery -A app.worker.celery_app beat --loglevel=info
cd frontend && npm install && npm run dev               # :3000, proxy de /api a :8000
```

Sin Celery beat, arranca la API con `ENABLE_APSCHEDULER=1` (valor por defecto) para que el calendario corra dentro del proceso. No actives los dos: la API no arranca. El frontend no necesita `.env`: usa `/api/v1` y el proxy de Vite; si defines `VITE_API_URL`, debe terminar en `/api/v1`.

### 3.9 Primer acceso y usuarios demo

- El login acepta usuario o correo.
- **`admin`** (superadmin): contraseña `SUPERADMIN_PASSWORD` del `.env`. La semilla (`app/db/seed_parts/core.py`) la reaplica y reactiva la cuenta en cada ejecución, y `reset_to_admin_only.py` también. Cambiarla desde la interfaz no sobrevive a un nuevo `demo`: cámbiala también en el `.env`.
- **Correo de `admin`** en `demo`: sale de `seed_users_data.json` (`admin@company.com`), no de `SUPERADMIN_EMAIL`; en `clean` se usa `SUPERADMIN_EMAIL`.
- **Resto de usuarios demo** (`seed_users_data.json`): `ana.torres` (pm), `luis.vega` (employee), `marta.gil`, `carlos.ruiz` (pm), `sara.lope`, `diego.mora`, `elena.pardo` y `rrhh` (hr), con `DEFAULT_USER_PASSWORD`.
- **`sync_demo_passwords`** (`scripts/sincronizar_contrasenas_demo.py`, solo con `ENVIRONMENT` de desarrollo o pruebas): cuando cambian `DEFAULT_USER_PASSWORD` o `SUPERADMIN_PASSWORD` respecto a la huella SHA-256 de `<venv>/.pwd_hash`, alinea las contraseñas con la misma regla que la semilla: `admin` con `SUPERADMIN_PASSWORD` y `ana.torres`, `luis.vega` y `rrhh` con `DEFAULT_USER_PASSWORD`. Hasta el 23-11-2026 le ponía a `admin` `DEFAULT_USER_PASSWORD`, y en Windows perdía los `!` de la contraseña.
- **Resumen final del setup** (`scripts/credenciales_iniciales.py`, en `setup.sh` y `setup.bat`): lista solo los usuarios de prueba que existen y están activos (en `clean`, solo `admin`), cada uno con su contraseña real. Con `ENVIRONMENT` distinto de `development`/`test` no imprime ninguna: dice de qué variable del `.env` sale.
- **Restablecer el admin sin borrar nada**: `make init-admin` o `python scripts/reset_to_admin_only.py --solo-admin` crea o reactiva `admin` con `SUPERADMIN_EMAIL` y `SUPERADMIN_PASSWORD`, cierra sus sesiones y lo deja en la auditoría (vale en cualquier entorno).
- Primer administrador en producción (sin semilla): [12.3](#123-primer-administrador).

---

## 4. Docker y observabilidad

### 4.1 Perfiles y servicios

Un único `docker-compose.yml` (proyecto `contecflow`). Los escenarios se eligen con perfiles:

| Perfil | Servicios | Uso |
|---|---|---|
| (ninguno) | `postgres` (16-alpine), `redis` (7-alpine) | Desarrollo: la app corre en local |
| `s3` | `s3` (versitygw v1.8.0, fijado por digest) | Probar el almacén S3 en local |
| `app` | `s3`, `migrate`, `api`, `worker`, `beat`, `web` | Producción |
| `observability` | `prometheus`, `alertmanager`, `grafana`, `postgres-exporter`, `redis-exporter` | Métricas, alertas y paneles |
| `host-metrics` | `node-exporter`, `cadvisor` | Métricas de máquina y contenedores |

```bash
docker compose up -d                                  # solo infraestructura
docker compose --profile app up -d                    # + aplicación
docker compose --profile observability up -d         # + observabilidad
docker compose down                                   # apaga, conserva datos
```

Qué hace cada servicio de la aplicación:

- **`migrate`**: `alembic upgrade head && python -m app.db.rls`. `api`, `worker` y `beat` esperan a que termine bien (`service_completed_successfully`): con una migración rota la aplicación no arranca.
- **`api`**: uvicorn con `API_WORKERS` procesos (4), `METRICS_ENABLED=1`, `TRUST_PROXY_HEADERS=1`, `TRUSTED_PROXY_CIDRS` = rangos privados (ajustable con `CONTECFLOW_PROXY_CIDRS`) y `--no-proxy-headers`. **No publica puerto**: solo la alcanza nginx.
- **`worker`** (`--concurrency=${WORKER_CONCURRENCY:-4}`) y **`beat`** (singleton). El compose fija `ENABLE_APSCHEDULER=0` y `ENABLE_CELERY_BEAT=1`.
- **`web`**: nginx con el frontend construido.
- La aplicación conecta con el rol `APP_DB_USER` (`contecflow_app`); las migraciones, con el dueño `POSTGRES_USER` (`DATABASE_MIGRATIONS_URL`). Ficheros en el servicio `s3` (`AWS_S3_ENDPOINT_URL=http://s3:9000`, bucket `MINIO_BUCKET`, por defecto `contecflow-documents`).
- Variables obligatorias con `${VAR:?}` (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`): si faltan, `up` falla en vez de usar un valor por defecto.
- `ENVIRONMENT`: el compose pone `production` si no está en `.env` (`setup docker` escribe `development` cuando falta).

### 4.2 Volúmenes persistentes

| Volumen | Tipo | Contenido |
|---|---|---|
| `contecflow_postgres_data` | **externo** | Base de datos |
| `contecflow_s3_data` | **externo** | Documentos y ficheros |
| `contecflow_redis_data`, `contecflow_prometheus_data`, `contecflow_alertmanager_data`, `contecflow_grafana_data` | regenerables | Cola, series, silencios, sesiones de Grafana |

Los externos (`external: true`) no los crea ni los borra compose: un `docker compose down -v` no puede perderlos. Por eso `setup.sh` (`ensure_persistent_volumes`) y `docker_stack.py` los crean si faltan. En una máquina nueva sin los scripts:

```bash
docker volume create contecflow_postgres_data
docker volume create contecflow_s3_data
```

`docker-clean` borra solo los regenerables y lo dice. Para borrar de verdad los datos: `docker volume rm contecflow_postgres_data contecflow_s3_data`.

### 4.3 `scripts/docker_stack.py`

Lo llaman `setup.sh docker` y `setup.bat docker` (`arrancar [demo|clean]`, `estado`, `parar`). Usa solo la biblioteca estándar.

1. Comprueba Docker y, si el daemon está parado, intenta arrancarlo.
2. Completa el `.env` con lo que falta ([3.5](#35-qué-escribe-en-env)); si no hay `.env`, crea uno mínimo con secretos aleatorios.
3. Crea los volúmenes persistentes; nunca los borra.
4. `docker compose --profile app --profile observability up -d --build`. Si `migrate` falla, enseña su log y para.
5. Intenta `--profile host-metrics`; si no arranca (habitual en Docker Desktop), avisa y sigue.
6. Espera a que la API esté sana, comprueba worker, beat, web, Prometheus y Alertmanager, y alinea la contraseña del admin de Grafana con el `.env`.
7. Siembra si se pide (`demo`/`clean`); si la base no tiene usuarios, avisa. Enseña las URLs.

### 4.4 Imágenes y nginx

- `deploy/Dockerfile.backend`: `python:3.12-slim`, `pip install --require-hashes -r requirements.lock` (sin el stack ML), usuario sin privilegios `appuser` (uid 10001), puerto 8000. Imagen `CONTECFLOW_APP_IMAGE` (por defecto `contecflow-api:local`).
- `deploy/Dockerfile.frontend`: `node:24-alpine` (`npm ci && npm run build`) + `nginx:1.27-alpine`. Imagen `CONTECFLOW_WEB_IMAGE`.
- `frontend/nginx.frontend.conf`: sirve la SPA y hace de proxy a la API por el mismo origen (sin CORS, cookies httpOnly). Pasa `/api/`, los WebSocket (`/api/v1/ws/…`, colaboración y tiempo real de BI) con `Upgrade`, `/health`, `/ready`, `/status`, `/widget/ticket.js`. **No pasa `/metrics`**: Prometheus lo lee en `api:8000`. Límite de cuerpo 110 MB, CSP, `X-Frame-Options: DENY`, `nosniff`, caché larga para estáticos y `no-store` para `index.html`. Propaga `X-Forwarded-For/-Proto/-Host` y `X-Real-IP`.
- TLS y dominio público los pone un proxy por delante de `WEB_PORT` (no está en el compose).

### 4.5 Prometheus, Alertmanager y Grafana

| Pieza | URL | Configuración |
|---|---|---|
| Grafana | <http://localhost:3001> | `ops/grafana/provisioning/` y 6 paneles en `ops/grafana/dashboards/` (Plataforma, Negocio por empresa, Seguridad, IA, Service desk y SLA, Riesgo y vulnerabilidades). No arranca con `GRAFANA_ADMIN_PASSWORD` vacía o `admin` |
| Prometheus | <http://localhost:9090> | `ops/prometheus/prometheus.yml` (objetivos: api, worker, beat, exportadores, node, cAdvisor) y reglas en `ops/prometheus/rules/` |
| Alertmanager | <http://localhost:9093> | `ops/alertmanager/generar-config.sh` escribe la configuración en un tmpfs a partir de `ALERT_WEBHOOK_URL`, `ALERT_EMAIL_*`, `ALERT_SMTP_*` |

**`/metrics`**: se activa con `METRICS_ENABLED=1` (el contenedor `api` lo fuerza). Con `METRICS_AUTH_TOKEN` exige `Authorization: Bearer <token>`; sin token responde 401 fuera de `development`/`test`. El token también puede venir del ajuste en vivo del mismo nombre (rotación sin redesplegar). Prometheus lo lee de un fichero en tmpfs que se escribe al arrancar desde `METRICS_AUTH_TOKEN`.

Paneles aprovisionados sin edición en la interfaz: para cambiarlos se edita `ops/grafana/generar_dashboards.py` y se ejecuta `python ops/grafana/generar_dashboards.py ops/grafana/dashboards`.

**Docker Desktop (Windows/macOS)**: node-exporter mide la máquina virtual Linux de Docker, no el anfitrión; cAdvisor puede no arrancar. Si falla, los paneles de contenedores quedan vacíos y la alerta informativa `ObjetivoDeMetricasCaido` lo señala.

Métricas, alertas, cardinalidad y variables: `docs/OBSERVABILIDAD.md`.

### 4.6 Pasar los datos de un almacén S3 a otro

El almacén es versitygw sobre el volumen `contecflow_s3_data`, con cada objeto como fichero normal. No se reutiliza un volumen antiguo de MinIO (`contecflow_minio_data`): MinIO guarda los objetos en su propio formato (`xl.meta`) y versitygw montado encima serviría eso como si fueran objetos. Para traer documentos de un MinIO antiguo, se copian por la API de S3 mientras el antiguo sigue levantado:

```bash
docker compose --profile s3 up -d s3
aws() { docker run --rm --network host -v "$PWD/copia-s3:/copia" \
  -e AWS_ACCESS_KEY_ID="$1" -e AWS_SECRET_ACCESS_KEY="$2" \
  public.ecr.aws/aws-cli/aws-cli "${@:3}"; }
# 1) del MinIO antiguo (9000) a una carpeta del anfitrión
aws <usuario-minio> <secreto-minio> s3 sync s3://contecflow-documents /copia \
  --endpoint-url http://127.0.0.1:9000
# 2) de la carpeta al almacén nuevo (9003)
aws "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" s3 sync /copia s3://contecflow-documents \
  --endpoint-url http://127.0.0.1:9003
```

El mismo procedimiento sirve para cualquier S3 compatible (cambia los `--endpoint-url`). `--network host` funciona en Linux; en Docker Desktop no está comprobado. versitygw comprueba la región de la firma: `AWS_REGION` (por defecto `eu-west-1`) debe ser la misma en la app y en el servicio `s3` (el compose usa la misma variable).

---

## 5. Base de datos y migraciones

### 5.1 Motores y `DATABASE_URL`

| Motor | Uso | `DATABASE_URL` |
|---|---|---|
| SQLite | Desarrollo (por defecto en `.env.example` y en `setup.bat`) | `sqlite:///./contecflow.db` |
| PostgreSQL 16 | Producción y desarrollo con Docker | `postgresql+psycopg2://usuario:clave@host:5432/base` |

Con PostgreSQL, `DATABASE_MIGRATIONS_URL` (si existe) es la conexión del dueño del esquema que usan las migraciones. `alembic/env.py` toma la URL de `Settings`.

### 5.2 Rol de aplicación y RLS

Con PostgreSQL, la aplicación no debe conectar como dueño ni superusuario (se saltan las políticas RLS):

- `scripts/rol_de_aplicacion.py` (lo llaman `setup.sh` y `setup.bat`): si `DATABASE_URL` es PostgreSQL, crea o actualiza con `python -m app.db.rls` el rol `APP_DB_USER` (por defecto `contecflow_app`, sin superusuario ni `BYPASSRLS`) y las políticas; guarda en `.env` `APP_DB_USER`, `APP_DB_PASSWORD`, `DATABASE_MIGRATIONS_URL` (dueño) y `DATABASE_URL` con el rol. Imprime `OK`, `SKIP` o `FAIL` y nunca para el setup. `CONTECFLOW_DB_APP_ROLE=0` lo omite.
- En Docker lo hace el servicio `migrate`.
- Las políticas se reaplican en cada `alembic upgrade`, así que una tabla nueva no se queda sin política.
- En `staging`/`production` (o con `RLS_REQUIRED=1`) la API no arranca si RLS no está armado. Detalle: [7](#7-multiempresa-y-aislamiento-de-datos).

### 5.3 Migraciones con Alembic

Alembic es el único camino del esquema. La API **no migra al arrancar**; solo comprueba ([5.5](#55-comprobación-del-esquema)).

- Cadena lineal de 207 revisiones; cabeza actual **`260_ip_de_accesos_externos`** (01-12-2026; la tabla de [DESPLIEGUE.md](DESPLIEGUE.md) §B.2 recoge cada revisión desde la 214 —y muchas anteriores— con las destructivas). La fuente de verdad es `python -m alembic heads`.
- **`scripts/migrar.py`** (lo usan `setup.sh`, `setup.bat` y `update`): se niega si hay dos cabezas (y dice cómo arreglarlo), hace la copia previa si toca (conserva las `MIGRATION_BACKUP_KEEP` más recientes, 3), aplica `upgrade head` y asigna a su empresa las filas globales antiguas de `app_settings` ([multitenant §6.6](seguridad/multitenant.md); idempotente). Sale siempre con 0 o 1.
- Docker: servicio `migrate` (`alembic upgrade head` + RLS). `make migrate` ejecuta lo mismo que los lanzadores: `scripts/migrar.py` (con copia previa) y `scripts/comprobar_esquema.py`.

```bash
python scripts/migrar.py                 # lo recomendado (copia previa + una sola cabeza)
python -m alembic current                # revisión de la base
python -m alembic heads                  # debe devolver UNA cabeza
python -m alembic downgrade -1           # volver un paso (no siempre restaura: ver abajo)
```

Varias revisiones no tienen `downgrade` real (borran datos sin vuelta atrás). Para volver atrás, restaura una copia ([10](#10-copias-de-seguridad-y-restauración)). Quien escribe migraciones: `alembic/NAMING_CONVENTION.md` y [16.4](#164-añadir-un-endpoint-un-servicio-una-migración-un-ajuste-o-una-capacidad).

### 5.4 Copia automática antes de migrar

`scripts/copia_antes_de_migrar.py`, llamado por `migrar.py` antes de `upgrade head`:

1. Calcula las revisiones pendientes (de la actual a la cabeza). Una base nueva (sin revisión) no se copia.
2. Con `MIGRATION_BACKUP_MODE=destructive` (por defecto) copia solo si alguna pendiente es destructiva: su `upgrade()` contiene `op.drop_table`, `drop_column`, `DELETE FROM`, `TRUNCATE` o `DROP TABLE/COLUMN`. `always` copia siempre que haya pendientes; `off` nunca.
3. SQLite: copia consistente con la API de backup de `sqlite3` (vale con la app arrancada). PostgreSQL: `pg_dump -Fc` si está en el `PATH` (contraseña por `PGPASSWORD`); si no está, **avisa y sigue sin copia**.
4. Deja la copia en `MIGRATION_BACKUP_DIR` (por defecto `backups/`) como `antes_de_migrar_<fecha>_<revisión-origen>.db` o `.dump`.
5. Si la copia falla, **no migra** (salida 1), salvo `MIGRATION_BACKUP_MODE=off`.

Las copias contienen datos personales: mismo control de acceso y retención que la base. Restaurarlas:

```bash
# SQLite: con la app parada
cp backups/antes_de_migrar_<fecha>_<rev>.db contecflow.db      # el fichero de DATABASE_URL
# PostgreSQL
pg_restore --clean --if-exists --no-owner -d "<url del dueño>" backups/antes_de_migrar_<fecha>_<rev>.dump
```

Tras restaurar, el código sigue esperando la cabeza nueva: corrige la causa del fallo y vuelve a migrar, o vuelve también a la versión anterior del código.

### 5.5 Comprobación del esquema

- **`scripts/comprobar_esquema.py`** (después de cada migración en los setup): compara tablas y columnas de los modelos con la base real. Si falta algo, lo lista y sale con 1. Detecta bases marcadas con `alembic stamp` sin haber ejecutado las revisiones. No repara nada.
- **Al arrancar la API** (`app/main.py`): compara `alembic_version` con las cabezas del código y, si se define, con `EXPECTED_ALEMBIC_REVISION`. Con `FAIL_ON_SCHEMA_DRIFT` sin definir, aborta en `staging`/`production` y solo avisa en el resto; `FAIL_ON_SCHEMA_DRIFT=1/0` lo fuerza.
- **`scripts/paridad_postgres.py`**: paridad columna a columna (tipos, nulos, índices, claves, enums) entre un PostgreSQL migrado y los modelos. `--url <base migrada>` o `--servidor <url> --migrar`. Sale con 1 si hay diferencias reales.

### 5.6 De SQLite a PostgreSQL

```bash
python -m app.db.migrate_to_pg --sqlite-path ./contecflow.db --pg-url postgresql://u:p@host:5432/base
```

Crea las tablas desde los modelos (`create_all`), copia los datos tabla a tabla en lotes de 500 y compara recuentos. No pasa por Alembic: después marca la base con `python -m alembic stamp head`, ejecuta `scripts/comprobar_esquema.py` y prepara el rol con `scripts/rol_de_aplicacion.py`. **No verificado en ejecución.**

### 5.7 Semillas

| Orden | Qué hace |
|---|---|
| `python -m app.db.seed` | Datos demo (`setup demo`): organización «Consultora Contecflow SL», usuarios de `seed_users_data.json`, clientes de `seed_clients_data.json`, plantillas de correo y datos de proyectos, Service Desk, ITSM, ALM… Conversaciones de ejemplo en el chat interno y los tres chats del portal (imagen, reacciones, cita, edición, conversación formal con supervisión y chat en vivo con ticket; `seed_parts/chats_demo.py`). Idempotente por registro |
| `python scripts/reset_to_admin_only.py` | **Borra todos los datos** y deja la organización por defecto y `admin` con `SUPERADMIN_EMAIL`/`SUPERADMIN_PASSWORD` (`setup clean`) |
| `python scripts/seed_full_data.py` | Generador más pesado (`make seed-full`; `make seed` es `python -m app.db.seed`) |

Las dos primeras se niegan (salida 2) si `ENVIRONMENT` no es de desarrollo o pruebas (`app/core/entorno.py`). Las rutas de los JSON se cambian con `SEED_USERS_DATA_PATH`, `SEED_CLIENTS_DATA_PATH` y `SEED_EMAIL_TEMPLATES_PATH`.

---

## 6. Configuración y variables de entorno

contecflow se configura en dos capas: el fichero `.env`, que se lee al arrancar, y los ajustes en vivo, que se
cambian desde la aplicación sin reiniciar. Las credenciales de las integraciones van aparte, cifradas y por empresa.

Esta sección explica cómo funcionan las capas y lista lo que hay que tocar sí o sí para implantar. La lista
completa (1122 campos de `Settings` y 591 claves en vivo, medidos el 25-12-2026, con su defecto y su significado) está en
[`docs/REFERENCIA_DE_AJUSTES.md`](REFERENCIA_DE_AJUSTES.md). El mapa de la pantalla de Configuración está en
[§41](MANUAL_FUNCIONAL.md#41-configuración-mapa-de-secciones) y en [`docs/CONFIGURACION.md`](CONFIGURACION.md).

### 6.1 Las dos capas

| Capa | Dónde vive | Quién la cambia | Cuándo surte efecto |
|---|---|---|---|
| Entorno | `.env` → `app/core/config.py` (`Settings`, pydantic-settings) y los *mixins* de `app/core/config_groups/` | El operador del servidor | Al reiniciar API, worker y beat |
| Ajustes en vivo | Tabla `app_settings` de la base | Un administrador desde **Configuración** | En 60 s como máximo |
| Credenciales de integración | Tabla de credenciales, cifradas | Un administrador desde **Configuración → Integraciones → Credenciales de integraciones** (`/settings/integrations`) | En 60 s como máximo |

**Entorno.** `Settings` se construye una vez al importar la aplicación. Una variable desconocida se ignora
(`extra="ignore"`). Los validadores de `app/core/config.py` **impiden arrancar** si:

- `SECRET_KEY` es débil o un valor de plantilla (`CHANGE_ME_*`);
- `ENVIRONMENT` no es `development`, `test`, `staging` ni `production` ni uno de sus alias (`dev`, `local`, `demo`, `testing`, `stage`, `pre`, `preprod`, `prod`, `prd`, que se normalizan al canónico);
- `JWT_ALGORITHM` no es HS256, HS384 ni HS512;
- `DEFAULT_USER_PASSWORD`, `CLIENT_PORTAL_SECRET` o `SUPERADMIN_PASSWORD` tienen un valor de plantilla.

En `staging` y `production` exigen además `WEBHOOK_SECRET` e `INBOUND_EMAIL_SECRET` (24 caracteres o más) y
rechazan `localhost` en `ALLOWED_ORIGINS`, `FRONTEND_URL`, `BACKEND_URL`, `BASE_URL`, `WEBAUTHN_ORIGIN` y
`WEBAUTHN_RP_ID`. `app/core/comprobacion_de_produccion.py` añade otras comprobaciones de arranque: `APP_PUBLIC_URL`
en localhost, un remitente `.local` sin `SMTP_FROM`, `DOCUSIGN_DEMO=true` en producción o Adobe Sign sin región.

**Ajustes en vivo.** El catálogo es `RUNTIME_FLAG_GROUPS` (`app/services/settings_service/_catalogo.py`): 591 claves
en 32 grupos (`sla`, `service_desk`, `tenants`, `audit`, `password_policy`, `account_security`, `locale`, `tokens`,
`ai`, `storage`, `security_network`…). Se editan en **Configuración → Sistema → Config. dinámica**
(`/settings/runtime-flags`, capacidad `org.administrar`). Algunos grupos tienen pantalla propia y no salen allí:
la política de cuenta (Seguridad de cuentas), el service desk y la traducción.

Cómo se resuelve una clave (`app/services/settings_service/runtime.py`):

1. la fila de la empresa (`organization_id` = la empresa activa);
2. la fila global (`organization_id IS NULL`);
3. el valor de `settings.<CLAVE>` que viene del `.env` (o el defecto del código).

Cada lectura se guarda en caché del proceso 60 s. Al escribir, la caché se invalida en ese proceso y, si hay
`REDIS_URL`, en todos los demás por *pub/sub* (`app/core/settings_pubsub.py`). Sin Redis, los otros procesos
tardan hasta 60 s en ver el cambio.

Reglas que conviene conocer:

- **Si hay fila en la base, gana la base.** Cambiar el `.env` de una clave que ya tiene fila no hace nada.
- **No toda variable tiene ajuste en vivo.** Solo las claves del catálogo. En la referencia, la columna
  «Consumer» dice si la clave se lee en caliente (`rt`) o solo al arrancar (`static`).
- **Ajustes de plataforma.** Algunas claves solo las cambia el superadmin y solo en la fila global
  (`AJUSTES_DE_PLATAFORMA` en `runtime.py`): rotación de claves, `REFRESH_TOKEN_EXPIRE_DAYS`,
  `TRUST_PROXY_HEADERS`, `TRUSTED_PROXY_CIDRS`, `METRICS_AUTH_TOKEN`, cuarentena de baja de empresas,
  «entrar como» y cupos por defecto de empresa nuevas, entre otras. Un administrador de empresa recibe 403
  (`ajuste_solo_superadmin`).
- **Auditoría.** Cada cambio queda registrado con valor anterior y nuevo, actor, IP y navegador
  (`GET /api/v1/settings/audit-log`).

**Ajustes por empresa.** Moneda, IVA, jornada, capacidad semanal, zona horaria e idioma por defecto son por
empresa (grupo `locale`). El código los lee con `ajuste_de_empresa()` (`settings_service/por_empresa.py`), que
toma la empresa del registro (proyecto, factura, usuario…) o de la sesión. Se editan en **Configuración → Empresa y
marca → General** (`/settings/general`).

**Credenciales de integración.** Cada proveedor (SMTP, buzón del service desk, S3, Microsoft Graph, Slack, Twilio,
WhatsApp, Stripe, DocuSign, Adobe Sign, proveedores de IA, DeepL, Azure Translator, secretos de webhooks,
OpenExchangeRates, fuentes de uso de licencias, Del ticket al PR) declara sus
campos en `app/services/integration_credentials_service.py`. Los secretos se cifran antes de guardarse y la pantalla
solo muestra si están puestos, nunca el valor. Si una empresa no tiene fila, la mayoría de proveedores cae a la
variable de entorno equivalente; vaciar el campo vuelve a ella. Excepción: Microsoft 365 / Graph no cae a los
`AZURE_*` salvo con `M365_PLATFORM_CREDENTIALS_ENABLED=true` (ver [§9](#9-integraciones-y-pruebas-de-conexión)).
Las integraciones con **varias conexiones por empresa** (Jira, las de Enterprise, las del chat, el marketplace y la
CMDB de software) guardan sus secretos en el mismo almacén cifrado, uno por conexión (`conexion_id`), con la misma
rotación de clave y la misma auditoría (01-12-2026, migración 253, [DUPLICADOS.md](propuestas/DUPLICADOS.md) D-16).
Desde la migración 258 (01-12-2026) **ningún secreto de integración vive fuera de ese almacén**: también la clave de
los proveedores de IA, el secreto OIDC del SSO, el de firma de los webhooks salientes, la configuración del discovery
de la CMDB, los secretos de los conectores de BI y del asistente de reuniones, las credenciales y tokens de e-firma
(los mismos que ves en Credenciales) y el secreto del webhook de Jira. Borrar una conexión borra sus secretos. Un
secreto ya no se puede guardar como ajuste general (va aquí); ver [entrada_y_salida.md](seguridad/entrada_y_salida.md).

**Webhooks entrantes.** Todo lo que empuja un sistema externo (disparadores de flujos, canales del chat, GitHub,
GitLab, Stripe, Jira, firma electrónica, Slack, WhatsApp, Twilio, alertas, correo, reuniones) se verifica, se registra,
se audita y, si falla, se reintenta en un solo sitio (01-12-2026, migración 251):
[docs/integraciones/WEBHOOKS_ENTRANTES.md](integraciones/WEBHOOKS_ENTRANTES.md).

### 6.2 `.env.example`: la plantilla

`.env.example` es la plantilla comentada. `setup.sh` y `setup.bat` la copian a `.env` si no existe y rellenan los
secretos que faltan (ver [§3](#3-instalación-y-arranque-setupsh-y-setupbat)). Cada bloque lleva una etiqueta:

| Etiqueta | Significado |
|---|---|
| `[bootstrap]` | Solo entorno. Cambiarla exige reiniciar. |
| `[ui-managed]` | Editable en Config. dinámica o en Credenciales. El `.env` solo vale si no hay fila en la base. |
| `[keep-env]` | No es de arranque, pero se deja en el entorno (URLs públicas de proveedores). |
| `[deploy]` / `[runtime]` | Valores del despliegue o de funcionamiento con defecto razonable. |

`tests/test_env_example_sincronizado.py` obliga a mantenerla: todo campo nuevo de `Settings` tiene que estar en
la plantilla o en una de las familias que el final del fichero declara como omitidas a propósito, y toda variable
con pinta de secreto (`SECRET`, `PASSWORD`, `_TOKEN`, `_KEY`, `DSN`) tiene que estar escrita.

> **Atención:** el repositorio versiona `.env` a propósito (cabecera de `.gitignore`). Lo propio de cada máquina
> o despliegue va en `.env.local`, `.env.produccion`… (ignorados). No escribas secretos reales en `.env`.

### 6.3 Variables imprescindibles para implantar

Lo mínimo que hay que revisar en cada despliegue. Los defectos son los del código, no los de `.env.example`.

**Entorno y secretos de la aplicación**

| Variable | Defecto | Para qué |
|---|---|---|
| `ENVIRONMENT` | `production` | `development`, `test`, `staging` o `production`. Alias normalizados al arrancar (23-11-2026): `dev`, `local`, `demo` → `development`; `testing` → `test`; `stage`, `pre`, `preprod` → `staging`; `prod`, `prd` → `production`. Antes los scripts los aceptaban y la API se negaba a arrancar. Sin fijar, la app se comporta como producción. `setup.sh` y `setup.bat` escriben `development` si falta. Decide el endurecimiento: cookies `Secure`, HSTS, documentación de la API, comprobaciones de arranque |
| `SECRET_KEY` | obligatoria | Raíz del cifrado de secretos en la base y clave JWT heredada. 32 caracteres o más, sin plantilla. Genérala con `python -c "import secrets; print(secrets.token_hex(32))"` |
| `SECRET_KEY_PREVIOUS` | vacía | Claves anteriores, separadas por comas, solo para descifrar durante una rotación ([§8.13](#813-secretos-cifrados-y-rotación-de-claves)) |
| `AUDIT_CHAIN_KEYS` | la crea el setup | Llavero de la cadena de auditoría, independiente de `SECRET_KEY` ([§8.13](#813-secretos-cifrados-y-rotación-de-claves)). |
| `CLIENT_PORTAL_SECRET` | obligatoria | Firma de los tokens del portal de clientes. 32 caracteres o más en staging/production |
| `KMS_PROVIDER`, `AWS_KMS_KEY_ID`, `AWS_KMS_REGION` | vacías | `aws` cifra las credenciales con AWS KMS (sobre); vacío, cifrado local con `SECRET_KEY` |

**Base de datos y Redis**

| Variable | Defecto | Para qué |
|---|---|---|
| `DATABASE_URL` | obligatoria | SQLite (`sqlite:///./contecflow.db`, desarrollo) o `postgresql+psycopg2://…` (producción). En producción, con el rol de aplicación sin privilegios ([§7.3](#73-aislamiento-en-la-base-rls-de-postgresql-database-isolation)) |
| `DATABASE_MIGRATIONS_URL` | vacía | Conexión del dueño del esquema para migraciones y RLS. Vacía: `DATABASE_URL` |
| (imagen de PostgreSQL) | `pgvector/pgvector:pg16` | D3 (30-11-2026): la del compose trae pgvector para el índice de documentos; la activa `python -m app.db.rls` y `scripts/estado_pgvector.py` (que llaman los `setup`) dice si está. Sin ella, búsqueda por texto completo. Al pasar de `postgres:16-alpine`: `REINDEX DATABASE` ([docs/DESPLIEGUE.md](DESPLIEGUE.md)) |
| `APP_DB_USER`, `APP_DB_PASSWORD` | vacías | Rol de aplicación sin BYPASSRLS. Los rellena `scripts/rol_de_aplicacion.py` (lo llaman los `setup`) |
| `RLS_REQUIRED` | sin fijar | Sin fijar: exigido en staging/production. `0` solo en una emergencia documentada |
| `REDIS_URL` | vacía | Broker y resultados de Celery, límite de peticiones, tickets de WebSocket, invalidación de ajustes. **Obligatoria en producción** |
| `REDIS_PASSWORD` | vacía | `requirepass` de Redis; la app la añade a `REDIS_URL` si esta no lleva credenciales. La generan los `setup` |
| `RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION` | `true` | En producción, no arrancar si el limitador no alcanza Redis |

**URLs públicas, CORS y proxy**

| Variable | Defecto | Para qué |
|---|---|---|
| `ALLOWED_ORIGINS` | localhost:3000/5173/8000/8080 | Lista JSON. Es a la vez la lista CORS y la de `Origin` permitidos por el CSRF. Explícita, sin `*`, sin localhost en staging/production |
| `FRONTEND_URL` | `http://localhost:5173` | URL pública de la interfaz: enlaces de correos y redirecciones |
| `BACKEND_URL` | `http://localhost:8000` | URL pública de la API. Base de las vueltas de OAuth y de la comprobación de firmas de Twilio |
| `BASE_URL` | `http://localhost:8000` | URL pública del backend en enlaces y en la metadata SAML |
| `APP_PUBLIC_URL` | vacía | Base de los enlaces del resumen de chat por correo. Vacía: `FRONTEND_URL` |
| `WEBAUTHN_RP_ID`, `WEBAUTHN_ORIGIN` | `localhost`, `http://localhost:5173` | Dominio y origen de las passkeys. Con localhost no arranca en staging/production |
| `TRUST_PROXY_HEADERS`, `TRUSTED_PROXY_CIDRS` | `false`, `127.0.0.1/32,::1/128` | Creer `X-Forwarded-*` solo si la IP que conecta es un proxy de confianza. Con `docker-compose.yml` las fuerza el servicio `api` |
| `TENANT_ENTRY_MODE`, `TENANT_ROOT_DOMAIN` | `email_selector`, vacía | Cómo entra cada persona en su empresa ([§7.1](#71-modelo-multiempresa)) |

**Arranque de la plataforma**

| Variable | Defecto | Para qué |
|---|---|---|
| `SUPERADMIN_EMAIL` | obligatoria | Correo del superadmin de plataforma que crea la siembra |
| `SUPERADMIN_PASSWORD` | obligatoria | Su contraseña. Se vuelve a aplicar en cada siembra. 16 caracteres o más fuera de los entornos locales |
| `DEFAULT_USER_PASSWORD` | obligatoria | Contraseña de los usuarios de demostración de la siembra. No la reutilices en producción |
| `ENABLE_APSCHEDULER`, `ENABLE_CELERY_BEAT` | `true`, `false` | Qué planificador corre. Nunca los dos ([§13](#13-monitorización-y-tareas-programadas)) |
| `DEFAULT_TIMEZONE`, `DEFAULT_LANGUAGE`, `DEFAULT_CURRENCY` | `Europe/Madrid`, `en`, `EUR` | Valores por defecto de empresa. La zona es también la de los planificadores. `DEFAULT_LANGUAGE` es el último eslabón de la cadena del idioma (elegido a mano → navegador → empresa → instalación, [§17.9](MANUAL_FUNCIONAL.md#179-idiomas)); de fábrica `en` desde el 10-12-2026: para castellano, `es` |

**Correo**

| Variable | Defecto | Para qué |
|---|---|---|
| `SMTP_HOST`, `SMTP_PORT` | vacío, `587` | Servidor SMTP de salida de la plataforma |
| `SMTP_USER`, `SMTP_PASS` | vacías | Credenciales SMTP. **La contraseña es `SMTP_PASS`, no `SMTP_PASSWORD`** |
| `SMTP_FROM` | vacía | Remitente. Sin él y con remitente `.local`, staging/production no arrancan |
| `SMTP_TLS_VERIFY` | `true` | Verificar certificado y nombre del servidor. `false` solo para un relay interno autofirmado |
| `NOTIFICATION_EMAIL_FROM` | `alerts@contecflow.local` | Remitente de alertas |

Cada empresa puede tener su SMTP propio en Credenciales; el de la plataforma es el respaldo.

**Webhooks y correo entrante**

| Variable | Defecto | Para qué |
|---|---|---|
| `WEBHOOK_SECRET` | vacía | Firma HMAC de webhooks. Obligatoria (24+ caracteres) en staging/production |
| `INBOUND_EMAIL_SECRET` | vacía | Cabecera `X-Contecflow-Email-Secret` del relay de correo entrante. Mismas reglas |
| `SLACK_SIGNING_SECRET`, `GITHUB_WEBHOOK_SECRET`, `GITLAB_WEBHOOK_SECRET`, `STRIPE_WEBHOOK_SECRET`, `DOCUSIGN_CONNECT_HMAC_KEY` | vacías | Secretos globales de entrada. Cada empresa puede tener el suyo como credencial |

**Métricas y observabilidad** (detalle en [§4](#4-docker-y-observabilidad) y [`docs/OBSERVABILIDAD.md`](OBSERVABILIDAD.md))

| Variable | Defecto | Para qué |
|---|---|---|
| `METRICS_ENABLED` | `false` | Publica `/metrics` (Prometheus) |
| `METRICS_AUTH_TOKEN` | vacía | Bearer de `/metrics`. Fuera de development, sin él responde 401 |
| `METRICS_TENANT_LABEL`, `METRICS_TENANT_MAX` | `slug`, `50` | Etiqueta `empresa` de las métricas (nunca un dato personal) y cuántas empresas la tienen propia |
| `SENTRY_DSN`, `OTEL_*` | vacías | Sentry y OpenTelemetry. En `.env.example` van comentadas a propósito: una variable vacía no equivale a no tenerla |

**Almacenamiento de ficheros**

| Variable | Defecto | Para qué |
|---|---|---|
| `AWS_ACCESS_KEY`, `AWS_SECRET_KEY` | vacías | Con las dos, los documentos van a S3; sin ellas, a disco local (`UPLOAD_DIR`) |
| `AWS_S3_BUCKET`, `AWS_REGION` | `contecflow-documents`, `eu-west-1` | Bucket y región |
| `AWS_S3_ENDPOINT_URL`, `AWS_S3_FORCE_PATH_STYLE` | vacías | Almacén compatible con S3 (versitygw del stack Docker, MinIO). El direccionamiento por ruta se deduce si no se fija |
| `UPLOAD_DIR` | `uploads` | Directorio de subidas sin S3 |
| `MAX_FILE_SIZE_MB` | `100` | Tope de una subida |
| `MAX_REQUEST_BODY_MB` | `110` | Tope de cualquier cuerpo de petición (413). Mayor que `MAX_FILE_SIZE_MB` |

**Inteligencia artificial** (detalle en [§38](MANUAL_FUNCIONAL.md#38-inteligencia-artificial))

| Variable | Defecto | Para qué |
|---|---|---|
| `AI_PROVIDER` | vacía | `anthropic`, `openai`, `gemini`, `deepseek`, `ollama`, `groq`, `mistral` o `azure`. Último escalón de la cadena empresa → global → `.env` |
| `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL` | vacías | Clave, modelo (vacío: el del catálogo) y URL base (solo Ollama o Azure) |
| `*_API_URL`, `OLLAMA_BASE_URL` | URLs públicas | Bases de cada proveedor. Las llamadas a estas URLs de plataforma no pasan por el guardia SSRF |

En un despliegue multiempresa, el proveedor de IA se elige por empresa en **Configuración → IA e idiomas →
Proveedores de IA** (`/settings/ai-hub`). El `.env` basta para una instalación de una sola empresa.

### 6.4 Variables que no lee `Settings`

- **Solo de Docker Compose** (las lee `docker-compose.yml`, no Python): `POSTGRES_USER`, `POSTGRES_PASSWORD`,
  `POSTGRES_DB`, `POSTGRES_PORT`, `REDIS_PORT`, `REDIS_MAXMEMORY`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`,
  `MINIO_BUCKET`, `MINIO_PORT`, `API_WORKERS`, `WORKER_CONCURRENCY`, `WEB_PORT`, `PROMETHEUS_PORT`,
  `CONTECFLOW_APP_IMAGE`, `CONTECFLOW_WEB_IMAGE`, `CONTECFLOW_PROXY_CIDRS` (se convierte en `TRUSTED_PROXY_CIDRS`
  del contenedor `api`), `GRAFANA_*`, `ALERTMANAGER_*`, `ALERT_*`. Varias llevan `${VAR:?}`: si faltan,
  `docker compose up` se para con un mensaje claro. Los `setup` las rellenan.
- **Del frontend (Vite):** `VITE_API_URL`, `VITE_WS_URL`, `VITE_PORT` y `API_URL` (destino del proxy de
  desarrollo). Se leen de `frontend/.env` (plantilla `frontend/.env.example`), **no** del `.env` de la raíz. Sin
  `VITE_API_URL`, la interfaz llama a `/api/v1` del mismo origen.
- **Del entorno del proceso:** `TESTING` y `PYTEST_CURRENT_TEST` (pruebas), `PROMETHEUS_MULTIPROC_DIR` (la pone
  compose en el servicio `api`; en `.env` va comentada porque basta con que exista para activar el modo
  multiproceso).

**Fallos típicos.**

- La app no arranca con «SECRET_KEY…», «SUPERADMIN_PASSWORD…» o «WEBHOOK_SECRET…»: un valor de plantilla o
  demasiado corto. Ejecuta de nuevo `setup` o pon un valor real.
- Cambias una variable del `.env` y no pasa nada: o no has reiniciado, o la clave tiene fila en la base. Mírala
  en Config. dinámica.
- En producción, errores CORS o 403 de CSRF en cada escritura: el dominio público no está en `ALLOWED_ORIGINS`.

---

## 7. Multiempresa y aislamiento de datos

Una instalación sirve a varias empresas (*organizaciones*). Los datos de una empresa no son visibles para otra.
El aislamiento tiene dos capas que se cubren entre sí: el filtro del ORM y la seguridad por filas (RLS) de
PostgreSQL. Además, toda sesión sin empresa conocida está cerrada por defecto. El modelo completo (filtro, sellado,
guarda de escrituras, NOT NULL, RLS, cachés, ficheros, tiempo real, fondo, portales y navegador) y la revisión de
punta a punta del 29-11-2026 están en [docs/seguridad/multitenant.md](seguridad/multitenant.md).

### 7.1 Modelo multiempresa

- **Empresa.** Cada registro de negocio lleva `organization_id` (unas pocas tablas, `org_id`). La única tabla
  exenta es la de empresas.
- **Empresa obligatoria** (migración `208_empresa_obligatoria_y_portal`). `organization_id` es NOT NULL en todas
  las tablas que lo tienen, salvo 21 catálogos y ajustes del sistema donde el vacío significa «común a todas las
  empresas» (valores de fábrica, ajustes del despliegue, auditoría del sistema). La lista, con el motivo de cada
  una, es `TABLAS_SIN_EMPRESA_PERMITIDA` (`app/db/empresa_obligatoria.py`) y `tests/test_empresa_obligatoria.py`
  la vigila. Una fila nueva sin empresa la toma de su proyecto, ticket, usuario u otro padre; si no sale de
  ninguno, el guardado se corta con el error `fila_sin_empresa`. La migración rellena los vacíos así, y lo que no
  se puede deducir lo asigna a la empresa única (o a la única que tiene usuarios); con varias empresas con
  usuarios se para y pide
  `EMPRESA_PARA_FILAS_SIN_EMPRESA=<id>`. Detalle en
  [docs/seguridad/empresa_obligatoria.md](seguridad/empresa_obligatoria.md).
- **Pertenencia.** Una persona tiene su empresa de ficha (`users.organization_id`) y puede pertenecer a otras
  (`user_organization_memberships`).
- **Empresa activa.** La empresa con la que se trabaja viaja en el claim `org` de los tokens. Se revalida en cada
  petición: la pertenencia tiene que seguir vigente y la empresa, activa.
- **Entrar en una empresa** (`TENANT_ENTRY_MODE`, uno por despliegue, `app/services/entrada_service.py`):

  | Modo | Cómo entra la persona |
  |---|---|
  | `email_selector` (defecto) | Correo y contraseña. Con una empresa entra directo; con varias, elige en un selector (token corto de elección, `TENANT_SELECTION_TOKEN_MINUTES`) |
  | `subdomain` | Decide el host: `<slug>.TENANT_ROOT_DOMAIN` o el dominio propio de la empresa. Quien no es miembro no entra, y un token de otra empresa no vale en ese host |
  | `org_field` | El login pide el código de la empresa |

- **Cambiar de empresa.** Quien pertenece a varias cambia desde la cabecera (`POST /api/v1/auth/switch-organization`).
  El cambio revoca el refresco anterior y emite tokens nuevos para la empresa elegida.
- **Superadmin de plataforma** (`is_superadmin`). No es un rol de empresa. Sin filtro de empresa solo en las rutas
  de plataforma (`/auth`, `/plataforma`, `/organizations`, `/ws/notifications/stats`). Para ver o cambiar datos de
  una empresa **la elige** en la cabecera (motivo obligatorio y caducidad, `SUPERADMIN_ACCESS_*`; auditado en la
  empresa y en la plataforma) y su sesión queda filtrada a ella, con su identidad; sin empresa, la API responde 409
  `empresa_requerida` y se abre la elección. Sus lecturas quedan agregadas por franja en la auditoría de la empresa
  leída (`SUPERADMIN_READ`, `SUPERADMIN_READS_*`). Detalle en
  [docs/seguridad/multitenant.md](seguridad/multitenant.md) §7 (30-11-2026, migración 220). Sus conexiones en
  tiempo real (notificaciones, documentos, cuaderno, chat y BI) siguen la misma regla: la empresa elegida o ninguna,
  y se cierran en ≤ 30 s al salir, cambiar o caducar la elección (§7.5). Los valores de fábrica de los catálogos
  comunes (tipos y estados de proyecto y tarea, sectores, gastos, proveedores, conectores) son siempre de la
  plataforma, quien los abra primero.
  Gestiona las empresas en **Configuración → Empresa y marca → Empresas de la plataforma** (`/settings/organizations`,
  capacidad `plataforma.empresas`, que nadie más tiene): alta, plan, cupos, suspensión con motivo, token SCIM de la
  empresa, baja y exportación.

### 7.2 Filtro del ORM (`TenantSession`)

`app/db/session.py` define `TenantSession`, la sesión de SQLAlchemy de toda la aplicación.

- **Filtra cada consulta.** Sobrescribe `query()` y `execute()` y, con un *listener* global (`do_orm_execute`),
  añade `organization_id = <empresa de la sesión>` a toda SELECT del ORM. Es **cerrado ante el fallo**: un modelo
  que no sabe acotar lanza `TenantIsolationError`.
- **Sella las inserciones.** Un `before_flush` rellena `organization_id` en las filas nuevas que no lo traen, con
  la empresa de la sesión. Desde el 29-11-2026 también en los catálogos y ajustes que admiten filas globales: una
  empresa ya no crea valores comunes a todas.
- **Vigila las escrituras** (29-11-2026). En una sesión de empresa, una fila nueva con la empresa de otra o una fila
  movida de empresa corta el guardado (`TenantIsolationError`), y cambiar o borrar un valor global de un catálogo
  da 403 `valor_sistema_no_editable`. Los UPDATE/DELETE masivos de una empresa no alcanzan las filas globales.
  Para escribir en otra empresa a propósito: `con_empresa(db, otra)`.
- **Quién pone la empresa.** `get_current_user` (y sus equivalentes del portal) publica en la sesión la empresa
  activa, si es superadmin y quién es el usuario.
- **Sin filtro, a propósito.** El superadmin y los trabajos de sistema declarados (ver [§7.4](#74-sesiones-sin-contexto-de-empresa-cerradas))
  no se filtran. Un servicio que necesita leer entre empresas lo declara con `sin_filtro_de_tenant(session)`.

Interruptores (solo para aislar un problema, nunca en producción): `TENANT_AUTO_FILTER_GLOBAL=1` y
`TENANT_AUTO_STAMP_ON_INSERT=1`. Ponerlos a 0 desactiva el filtro global o el sellado.

### 7.3 Aislamiento en la base: RLS de PostgreSQL (Database isolation)

El filtro del ORM no ve el SQL escrito a mano ni algunas operaciones masivas. Por eso la base tiene su propia red:
seguridad por filas (*Row Level Security*) en PostgreSQL, en `app/db/rls.py`. En SQLite no existe.

**Tres piezas:**

1. **Políticas.** Una por tabla con `organization_id` u `org_id` (`aislamiento_por_empresa`), generadas desde los
   modelos con la misma regla que el ORM: la fila es de la empresa de la sesión, o global si el modelo admite filas
   globales, o (usuarios) de un miembro de la empresa. Las aplica cada `alembic upgrade head` (`alembic/env.py`):
   una tabla nueva no se queda sin política.
2. **Contexto.** Antes de cada sentencia y de cada *flush*, la sesión pone la variable `app.tenant` de la
   transacción con su empresa. Vacía cuando el ORM tampoco filtra (superadmin, sistema declarado). Un valor que
   no casa con ninguna empresa cuando no hay contexto, para que la base no devuelva filas.
3. **Rol de aplicación** sin superusuario ni `BYPASSRLS` (`NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE`).
   Sin él, las políticas existen pero no actúan: el dueño de las tablas se las salta.

**Cómo se crea el rol.** Lo hacen `setup.sh`, `setup.bat` y el modo Docker con un único script:

```bash
python scripts/rol_de_aplicacion.py
```

Con una `DATABASE_URL` de PostgreSQL, el script:

1. crea o actualiza el rol (`APP_DB_USER`, por defecto `contecflow_app`) llamando a `python -m app.db.rls`;
2. aplica las políticas;
3. guarda en `.env` `APP_DB_USER`, `APP_DB_PASSWORD` (generada una vez), `DATABASE_MIGRATIONS_URL` (el dueño) y
   `DATABASE_URL` con el rol de aplicación.

Imprime `OK`, `SKIP` o `FAIL` y nunca para el `setup`. `CONTECFLOW_DB_APP_ROLE=0` lo omite. Para hacerlo a mano:

```bash
python -m app.db.rls      # lee APP_DB_USER / APP_DB_PASSWORD y conecta con DATABASE_MIGRATIONS_URL
```

**Arranque.** Al arrancar, la API mide el rol con el que conecta (`rls.estado`):

- RLS armado: log `RLS armado: N tablas, rol …`.
- Desarmado en `staging`/`production` (o con `RLS_REQUIRED=1`): **la API no arranca** (`RuntimeError:
  RLS_REQUIRED…`).
- Desarmado en desarrollo: aviso `Aislamiento en la base (RLS) desarmado: <motivo>. Ver README, «Database
  isolation».`

Motivos típicos y arreglo:

| Motivo | Arreglo |
|---|---|
| «la aplicación conecta como X, que se salta RLS» | `DATABASE_URL` usa el dueño o un superusuario. Ejecuta `python scripts/rol_de_aplicacion.py` |
| «N tablas con RLS de M: falta `alembic upgrade head`» | Migra (ver [§5](#5-base-de-datos-y-migraciones)) |

`RLS_REQUIRED=0` permite arrancar sin RLS. Úsalo solo en una emergencia documentada.

### 7.4 Sesiones sin contexto de empresa cerradas

Una ruta anónima (login, webhook, formulario público, SCIM, WebSocket…) no tiene empresa en su sesión. Con
`TENANT_SESION_SIN_CONTEXTO=cerrar` (defecto), una sesión sin empresa, sin superadmin y sin contexto de sistema
declarado lanza `TenantIsolationError`, y RLS no devuelve filas. Cada ruta anónima, por tanto:

1. verifica su credencial propia (firma del webhook, token del formulario, token SCIM, ticket del WebSocket…);
2. declara un contexto de sistema con nombre mientras busca la empresa
   (`Depends(sesion_de_sistema("<motivo>"))`);
3. publica la empresa en cuanto la conoce (`publicar_empresa` o `publicar_contexto_de_tenant`). Desde ahí la sesión
   filtra, sella y corta si la empresa está desactivada.

Los trabajos de fondo y los scripts declaran su contexto con `declarar_sistema(db, motivo)` o
`fijar_contexto(db, org, motivo)` (`app/db/contexto_de_tenant.py`). `TENANT_SESION_SIN_CONTEXTO=avisar` deja
pasar sin filtro y escribe un WARNING por sitio: sirve para localizar un sitio sin declarar, no para producción.

La tabla completa ruta → credencial → empresa está en
[`docs/seguridad/rutas_anonimas.md`](seguridad/rutas_anonimas.md).

### 7.5 «Entrar como» (suplantación de soporte)

El superadmin puede entrar como un usuario de una empresa para dar soporte
(`POST /api/v1/organizations/{org_id}/impersonate`):

- **Motivo obligatorio.** Sin motivo, 422.
- **Límites.** No se puede entrar como otro superadmin ni como un usuario inactivo, ni en una empresa inactiva.
  El token dura `IMPERSONATION_MAX_MINUTES` (30) y se puede apagar con `IMPERSONATION_ENABLED` (ajustes de
  plataforma).
- **Rutas vedadas** mientras se suplanta: cambio de contraseña, MFA, passkeys, cambio de empresa, claves de API,
  empresas, SSO y aplicaciones del portal de desarrolladores (403 `no_disponible_entrando_como`).
- **Rastro.** El token lleva el superadmin real (`actor_real`) y el motivo. Queda en la auditoría **de la propia
  empresa** (`IMPERSONATION_START`): su administrador ve quién entró y por qué.
- La cookie de refresco sigue siendo la del superadmin: al refrescar, recupera su propia sesión.
- «Entrar como» es distinto de **elegir empresa** (§7.1): elegir empresa no suplanta a nadie (el superadmin trabaja
  con su identidad en la empresa elegida); «entrar como» ve la aplicación como esa persona.

### 7.6 Baja de una empresa con cuarentena

`app/services/baja_de_empresa_service.py`. Solo el superadmin, desde Empresas de la plataforma:

1. **Pedir la baja** (con motivo). La empresa se suspende en el acto: nadie entra y las sesiones abiertas se
   cortan. Empieza una cuarentena de `TENANT_DELETION_QUARANTINE_DAYS` (30 días). Pedirla otra vez no reinicia
   el plazo.
2. **Durante la cuarentena** se puede deshacer (la empresa sigue suspendida) y se puede descargar todo lo suyo:
   un ZIP con un JSON por tabla (`GET /api/v1/organizations/{id}/export`).
3. **Al vencer**, la tarea diaria `purgar-empresas-caducadas` borra sus filas de todas las tablas en una sola
   transacción: o se borra todo o nada. Es el único borrado permitido del registro de auditoría
   ([§15.1](#151-registro-de-auditoría-inmutable)). Después borra sus ficheros de los almacenes (documentos,
   adjuntos, logotipo, informes, audio…; también en su S3 propio) y barre sus carpetas (PENDIENTE 99,
   `app/services/ficheros_de_empresa.py`); un fichero que no se puede borrar queda en el registro y la tarea no
   termina en SUCCESS. Con un bloqueo legal activo no se borra nada.

Los usuarios cuya ficha es de esa empresa pero pertenecen a otras no se borran: su ficha pasa a otra de sus
empresas. Todas las acciones quedan auditadas.

### 7.7 Límites por empresa

Cada empresa tiene `max_users` y `max_projects`. Al crearla, si no se indican, se toman
`ORG_DEFAULT_MAX_USERS` (25) y `ORG_DEFAULT_MAX_PROJECTS` (100), ajustes de plataforma. Dar de alta un usuario o un
proyecto por encima del cupo devuelve 409 (`plan_limite_usuarios` y equivalente para proyectos). El superadmin
cambia los cupos en la ficha de la empresa.

---

## 8. Seguridad

Resumen de los controles de seguridad y de lo que hay que configurar. El detalle de cada área está en
`docs/seguridad/`.

**Pruebas de intrusión automáticas (09-12-2026, PENDIENTE 54):** `./setup.sh pruebas-intrusion <url>` o `setup.bat pruebas-intrusion <url>` lanza nuclei (plantillas del producto) y OWASP ZAP (pasivo y activo sobre todo el OpenAPI) en Docker contra tu instalación y deja un informe con huella en `informes/intrusion/`; los hallazgos de media en adelante se tratan como CAPA ([docs/seguridad/pruebas_de_intrusion.md](seguridad/pruebas_de_intrusion.md)). Solo contra instalaciones propias o con permiso.

Aislamiento entre empresas (todas las capas y la revisión del 29-11-2026):
[`docs/seguridad/multitenant.md`](seguridad/multitenant.md) y [§7](#7-multiempresa-y-aislamiento-de-datos).

Ciclo de desarrollo seguro y versiones firmadas (IEC 62443-4-1, ISO 27001 A.8.25-A.8.32, cambios SOX):
[`docs/seguridad/ciclo_de_desarrollo_seguro.md`](seguridad/ciclo_de_desarrollo_seguro.md) (§12.5). Notificar una
vulnerabilidad y avisos a clientes: [`SECURITY.md`](../SECURITY.md).

### 8.1 Autenticación y sesiones

- **JWT en cookies.** El login deja tres cookies:

  | Cookie | Contenido | Atributos |
  |---|---|---|
  | `access_token` | Token de acceso (JWT HS256 con `kid`) | httpOnly, SameSite=Lax |
  | `refresh_token` | Token de refresco | httpOnly, SameSite=Strict, solo en la ruta `/api/v1/auth` |
  | `session_expires_at` | Instante en que caduca el acceso (sin secretos) | Legible por la interfaz |

  `Secure` se activa en `staging` y `production`. La API también acepta `Authorization: Bearer <JWT>`.
- **Duración.** Acceso: `ACCESS_TOKEN_EXPIRE_MINUTES` (15), con tope `ACCESS_TOKEN_MAX_MINUTES` (30): la vida real
  es el menor de los dos. Refresco: `REFRESH_TOKEN_EXPIRE_DAYS` (30). Son ajustes en vivo del grupo `tokens`.
- **Renovación anticipada.** La interfaz lee `session_expires_at` y renueva la sesión 60 s antes de que caduque
  (`frontend/src/services/api/_core.ts`). Al volver a una pestaña dormida lo revisa. Si falla, un 401 dispara el
  refresco silencioso.
- **Firma.** Los tokens se firman con un llavero JWT guardado en la base y rotado solo ([§8.13](#813-secretos-cifrados-y-rotación-de-claves)).
  Cada proceso guarda el llavero `JWT_KEYRING_CACHE_SECONDS` (60) y un `kid` desconocido fuerza la recarga.
- **Sesión revocable.** El token lleva `sid`. En cada petición se comprueba que la sesión no está revocada, ni
  inactiva más de lo permitido, ni pasada de su tope. Revocar corta en el acto.
- **CSRF** (`app/core/csrf.py`), solo en peticiones de escritura autenticadas por cookie:
  1. siempre, `Origin` (o `Referer`) tiene que estar en `ALLOWED_ORIGINS`;
  2. con `CSRF_DOUBLE_SUBMIT=true`, además la cabecera `X-CSRF-Token` tiene que coincidir con la cookie
     `csrf_token` (doble envío).

  Las peticiones con `Authorization` y los webhooks firmados (lista de exentos del módulo) no pasan por el CSRF.
- **WebSocket.** La interfaz pide un ticket de un solo uso (`GET /api/v1/ws/ticket`, con sesión) y conecta con
  `?ticket=…`. Dura `WS_TICKET_TTL_SECONDS` (60 s) y vive en Redis. Sin Redis y con varios workers, un ticket
  emitido por uno no lo conoce otro. El JWT en la URL solo se admite fuera de producción.
- **Restablecer contraseña.** «¿Olvidaste tu contraseña?» para operadores y portal: respuesta igual exista o no
  la cuenta, enlace de un solo uso de 30 min, política de la empresa al guardar y cierre de todas las sesiones.

### 8.2 Políticas de cuenta

Por empresa, en **Configuración → Seguridad y GRC → Seguridad de cuentas** (`/settings/seguridad-cuentas`,
capacidad `seguridad.administrar`). Solo se guardan por `PUT /api/v1/security/policy`, que valida, aplica la
segregación de funciones y audita; Config. dinámica rechaza esos grupos. Detalle y valores recomendados (NIST
SP 800-63B, ISO 27001, CIS) en [`docs/seguridad/politicas_de_cuenta.md`](seguridad/politicas_de_cuenta.md).

| Área | Ajustes principales (defecto) |
|---|---|
| Contraseñas | `MIN_PASSWORD_LENGTH` (8), `PASSWORD_MAX_LENGTH` (128), `PASSWORD_BLOCK_COMMON` (sí, lista local), `PASSWORD_BLOCK_PERSONAL` (sí), `PASSWORD_HISTORY_COUNT` (5), `PASSWORD_MIN_AGE_HOURS` (0), `PASSWORD_EXPIRY_DAYS` (0 = no caduca), `TEMP_PASSWORD_EXPIRY_HOURS` (72) |
| Bloqueo | `LOGIN_MAX_ATTEMPTS` (5) en `LOGIN_ATTEMPT_WINDOW_SECONDS` (900), bloqueo `LOGIN_LOCKOUT_SECONDS` (900), aviso al usuario. El bloqueo se guarda también en `users.locked_until` |
| MFA | TOTP y passkeys/WebAuthn, códigos de recuperación de un solo uso. Obligatorio para toda la empresa (`require_mfa`), por rol (`MFA_REQUIRED_ROLES`, `admin`) o por capacidad sensible (`MFA_REQUIRED_FOR_SENSITIVE`). Métodos permitidos (`MFA_ALLOWED_METHODS`), gracia (`MFA_GRACE_DAYS`, 7), recordar dispositivo (`MFA_REMEMBER_DEVICE_DAYS`, 0) |
| Sesiones | Inactividad (`idle_timeout_minutes`, aplicada en el servidor), duración máxima (`SESSION_MAX_HOURS`, 0 = sin tope), sesiones concurrentes (`SESSION_MAX_CONCURRENT`, 0 = sin tope; cierra la más antigua) |
| Acceso | Lista de IP o CIDR (`ACCESS_IP_ALLOWLIST`), horario y días (`ACCESS_HOURS`, `ACCESS_DAYS`), países bloqueados (`ACCESS_BLOCKED_COUNTRIES`, solo con país conocido) |
| Cuentas inactivas | `ACCOUNT_INACTIVE_DISABLE_DAYS` (0): la tarea diaria `seguridad-de-cuentas-diario` desactiva las cuentas sin acceso en ese plazo |

Acciones del administrador, todas auditadas: forzar el cambio de contraseña (a uno o a todos), contraseña
temporal, forzar restablecimiento con motivo, desbloquear, restablecer el MFA de otro, ver y cerrar sesiones de
la empresa. Las passkeys sin contraseña se controlan con `PASSKEY_PASSWORDLESS_ENABLED` (ajuste de plataforma).

**Revocación al desactivar.** Al desactivar a un usuario, venga de donde venga (pantalla, SCIM, recertificación,
inactividad), se revocan todas sus sesiones (`app/db/revocar_al_desactivar.py`). También al cambiar o restablecer
la contraseña y al restablecer su MFA.

**Excepción del superadmin.** No le afectan la lista de IP, el horario ni el país de ninguna empresa: es la vía de
recuperación si una empresa se deja fuera. Antes de guardar la lista de IP, la pantalla comprueba que quien guarda
queda dentro.

**Alertas.** El administrador recibe en la campana: fallos masivos (`SECURITY_ALERT_FAILED_LOGINS`, 20 en 15 min),
entrada desde IP nueva, MFA desactivado o restablecido, cambio de política y cuenta bloqueada.

### 8.3 SSO, SCIM y passkeys

- **OIDC.** Se configura por empresa en **Configuración → Integraciones → Empresa: SSO, webhooks y OAuth**
  (`/settings/enterprise`, pestaña SSO), con botón de validación (`POST /api/v1/enterprise/sso/{id}/test`).
  El flujo (`app/api/v1/routers/auth_sso.py`) verifica la firma contra el JWKS, usa PKCE S256, `state` firmado de
  un solo uso y `nonce`. Ajustes: `SSO_HTTP_TIMEOUT_SECONDS`, `SSO_CLOCK_SKEW_SECONDS`, `SSO_RATE_LIMIT`. El MFA
  obligatorio se aplica también en SSO.
- **SAML 2.0** (23-11-2026, `app/services/auth_service/saml.py` y `app/api/v1/routers/auth_saml.py`). Se configura
  en la misma pestaña SSO eligiendo **SAML 2.0**: entity ID, URL de SSO y (opcional) de logout del IdP, certificado
  X.509 de firma (PEM o base64) y atributos de correo, nombre y grupos. La pantalla muestra lo que hay que dar de
  alta en el IdP: metadata (`GET /api/v1/auth/saml/metadata`, con `BASE_URL`), ACS (`POST /auth/saml/callback`,
  HTTP-POST) y SLO (`GET /auth/saml/logout`, HTTP-Redirect).
  - **Flujo**: el botón del login pide `GET /auth/saml/{id}/login` (AuthnRequest con un ID de un solo uso); el IdP
    vuelve al ACS; el ACS valida y redirige a `/login?saml_ticket=…`; el frontend canjea el ticket (un solo uso) en
    `POST /auth/saml/canjear` y sigue el mismo camino que OIDC: alta JIT con `create_or_update_sso_user` (dominios
    permitidos, rol por grupos, límite de usuarios, nunca el superadmin), empresa del proveedor, MFA de la empresa.
  - **Controles del ACS**, todos obligatorios: XML sin DTD ni entidades; firma XML-DSig (SHA-256 o superior) de la
    respuesta o de la aserción con el certificado configurado, usando solo lo firmado; exactamente una aserción;
    emisor = entity ID; **audiencia** = entity ID del SP; **destino** (`Destination` y `Recipient`) = ACS;
    **caducidad** (`NotBefore`/`NotOnOrAfter`, holgura `SSO_CLOCK_SKEW_SECONDS`); **anti-replay**: `InResponseTo`
    = la petición pendiente, que se consume al llegar. No se admiten aserciones cifradas ni el SSO iniciado por el
    IdP (sin petición previa no hay forma de impedir la reutilización).
  - **SLO**: al cerrar sesión, si la persona entró por SAML y el IdP tiene logout, se le redirige allí con una
    LogoutRequest; una LogoutRequest del IdP (firma de la query RSA-SHA256/512 obligatoria) cierra todas sus sesiones.
  - **Auditoría**: cada login SAML (`LOGIN`, método `saml`), cada rechazo (`LOGIN_FAILED` con el motivo, sin la
    respuesta del IdP) y cada logout. Los logins OIDC también quedan ahora como `LOGIN` (método `sso`).
  - **Librería**: `signxml` (Python puro sobre `lxml` y `cryptography`). `python3-saml` y `pysaml2` exigen `xmlsec`
    nativo, que haría fallar la instalación de `setup.sh`/`setup.bat` en equipos sin `libxmlsec1`.
- **SCIM 2.0** (`/api/v1/scim/v2/{org_id}/…`: usuarios, grupos y *bulk*). La credencial es el token SCIM de la
  empresa, que genera el superadmin (`POST /api/v1/organizations/{id}/scim-token`, se muestra una vez). Hay además
  un token global opcional (`SCIM_BEARER_TOKEN`, acotado a `SCIM_ALLOWED_ORG_ID`).
- **Passkeys.** Registro en **Mi verificación en dos pasos** (`/settings/mfa`). Necesitan `WEBAUTHN_RP_ID` y
  `WEBAUTHN_ORIGIN` con el dominio real.

### 8.4 Claves de API y tokens de desarrollador

`app/core/credenciales_delegadas.py`. Además de la sesión, `get_current_user` acepta:

- **Claves de API** (`nxpm_…`), en `X-API-Key` o `Authorization: Bearer`. Se crean en **Empresa: SSO, webhooks y
  OAuth → Claves de API**.
- **Tokens del portal de desarrolladores** (**Configuración → Integraciones → Portal de desarrolladores**,
  `/settings/developer`): cada aplicación obtiene token con `client_id` y `client_secret`
  (`POST /api/v1/developer/token`); caduca a los `DEVELOPER_TOKEN_TTL_MINUTES` (60).

La credencial actúa **como su dueño** (su rol y su empresa) y sus alcances la recortan:

| Alcance | Qué abre |
|---|---|
| `read` | Solo lectura (GET, HEAD, OPTIONS) |
| `write`, `admin` | También escritura |
| `projects`, `tasks`, `timesheets`, `billing`, `expenses` | Lectura y escritura solo en esa área (tokens del portal) |
| `mcp:read`, `mcp:write` | Solo el servidor MCP (`POST /api/v1/mcp`); nada más de la API |

Una credencial delegada **nunca** gestiona credenciales: sesión, contraseña, MFA, SSO, claves de API, aplicaciones
del portal, configuración del MCP y Del ticket al PR exigen iniciar sesión (403). Los secretos se guardan como
huella SHA-256.

### 8.5 MCP para agentes de código

Servidor MCP (`POST /api/v1/mcp`) para que OpenCode o Claude Code trabajen con tareas, tickets, horas y cambios,
y consulten las métricas y pregunten a los datos con el motor analítico (canal `mcp`, con recibo).
Se enciende por empresa en **Configuración → Integraciones → Agentes de código (MCP)** (`/settings/mcp`; ajustes,
`gobierno.administrar`). Cada herramienta pide la capacidad de su ruta REST equivalente, respeta módulos cerrados,
matriz GRC y ABAC, y queda en la auditoría (`MCP_CONNECT`, `MCP_TOOL_CALL`…). Límite por credencial:
`MCP_RATE_LIMIT_PER_MINUTE` (60). Detalle en [§39](MANUAL_FUNCIONAL.md#39-mcp-agentes-de-código-externos) y
[`docs/integraciones/MCP.md`](integraciones/MCP.md).

### 8.6 Autorización en cuatro capas

Debajo de todo está el aislamiento por empresa ([§7](#7-multiempresa-y-aislamiento-de-datos)). Encima, cada petición
pasa por cuatro capas. Ninguna sustituye a otra.

1. **Rol base** (`users.role`): `admin` (Dirección), `pm`, `team_lead`, `hr`, `employee` y `subcontractor`. El
   superadmin es una marca aparte (`is_superadmin`).
2. **Capacidad por ruta** (`app/core/capacidades.py`). Cada ruta de la API declara `requiere_capacidad("x")`
   (`sd.gestionar`, `org.administrar`…) en vez de una lista de roles. La pantalla pregunta por las mismas
   capacidades, así que lo que se ve no da 403. Un **rol personalizado** solo restringe: cierra módulos (403 en
   sus rutas y fuera del menú) y nunca da algo que el rol base no tenga. Un administrador no se restringe. Las
   rutas de plataforma usan `require_superadmin`.
3. **Matriz GRC** (`app/core/grc_enforce.py`), editable en **GRC y segregación de funciones** (`/settings/grc`,
   pestaña Matriz de permisos). **Denegación aditiva**: una casilla desmarcada da 403; una marcada no concede
   nada que el rol no tuviera.
4. **ABAC** (`app/core/abac_dependency.py`, `abac_enforce.py`): políticas por atributos de la empresa. Es
   **discrecional y abierta ante el fallo**: sin políticas activas no restringe nada. Nunca es el único control de
   una ruta. Una regla puede nombrar la fila (`recurso.*`, `app/services/abac_recursos.py`); en un documento, sus
   fichas salen de sus enlaces (`recurso.project_id`, y `recurso.project_ids` con todas; 30-11-2026).

Las capas 3 y 4 se aplican dentro de `get_current_user` sobre el usuario ya resuelto (sesión, clave de API o token).
Dentro de la empresa hay además mínimo privilegio sobre personas y ajustes
(`app/services/politica_de_visibilidad.py`): un subcontratista solo ve la ficha mínima de la gente de sus
proyectos. Las herramientas del asistente de IA aplican la guarda de su ruta REST equivalente.

Matriz de capacidades por rol: [§42](MANUAL_FUNCIONAL.md#42-roles-y-capacidades) y
[`docs/seguridad/guardas_por_capacidad.md`](seguridad/guardas_por_capacidad.md).

### 8.7 Segregación de funciones

- **Nadie aprueba lo suyo.** En la bandeja de aprobaciones y en las aprobaciones directas (ausencias, imputaciones,
  documentos, hitos, traspasos de presupuesto, cambios) el solicitante no puede aprobar su solicitud (403). Es una
  regla del código. Cada intento queda como violación en GRC.
- **Reglas SoD** en **GRC y segregación de funciones → Segregación SoD**: pares de operaciones incompatibles por rol,
  con riesgo y flujo de mitigación. **Violaciones** muestra las activas (`GET /api/v1/grc/sod-check`): las que
  da la matriz de permisos y los roles con conflicto que declara la propia regla (marcados «Declarado en la regla»).
  Una regla no se borra: se **retira** (deja de evaluarse y queda su rastro, migración 262). Cada infracción
  registrada dice quién la resolvió, y su evento de auditoría lleva la gravedad del riesgo de la regla (crítico y
  alto → crítico, medio → aviso, bajo → información).
- **Segundo administrador en seguridad** (`SECURITY_SOD_TWO_ADMINS`, defecto no): un cambio de política de cuenta o
  un restablecimiento de MFA crea una solicitud que aplica otro administrador.
- **Forzar el restablecimiento** de la propia contraseña no está permitido.

### 8.8 Cabeceras HTTP

`security_headers_middleware` (`app/main.py`) añade a todas las respuestas:

| Cabecera | Valor |
|---|---|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` (`SAMEORIGIN` en la vista de documentos; la página de BI incrustado trae su propio `frame-ancestors`) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains; preload`, **solo con `ENVIRONMENT=production`** |
| `Permissions-Policy` | `camera=(), microphone=(self), geolocation=()` |
| `Content-Security-Policy` | Restrictiva; fuentes y estilos solo del propio origen |

La documentación interactiva (`/api/v1/docs`) se apaga en producción salvo `EXPOSE_API_DOCS=true`.

### 8.9 Limitador de peticiones

`app/core/ratelimit.py` (slowapi):

- Rutas con límite propio (login 5/min, restablecer contraseña, SSO…).
- El resto: `RATE_LIMIT_DEFAULT` (`200/minute`), por ruta y por usuario; sin sesión, por IP.
- La IP real sale de `X-Forwarded-For` solo si el salto es un proxy de confianza (`TRUST_PROXY_HEADERS`,
  `TRUSTED_PROXY_CIDRS`).
- Los contadores viven en **Redis**. Sin Redis, cada worker lleva los suyos (los límites se multiplican por el
  número de workers). En producción, sin Redis la API no arranca (`RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION`).

### 8.10 SSRF y salidas de red

`app/core/outbound_url.py` es el único guardia de las llamadas salientes que configura una empresa (webhooks,
proveedores de IA con URL propia, automatizaciones, pruebas de conexión, conectores, Salesforce, CMDB, GitHub
Enterprise…):

- **Rechaza** todo lo que no sea una IP pública: privadas, loopback, link-local (metadatos de nube), CGN,
  reservadas, `localhost`, `*.local`, `*.internal` y URLs con usuario y contraseña.
- **Permite** hosts internos legítimos (un Jira o un SMTP de la casa) solo si están en
  `OUTBOUND_PRIVATE_HOSTS_ALLOWED` (CSV).
- **Cierra el DNS rebinding.** Valida cada petición y cada redirección y comprueba la IP a la que el socket se ha
  conectado de verdad antes de enviar nada. Al paginar, un enlace `next` no puede llevarse el token a otro host.
- **Conexión fijada** (`app/core/conexion_fijada.py`) para el IMAP del service desk y el SMTP de empresa: valida el
  host, conecta a esa IP sin volver a resolver y TLS verifica el nombre configurado. Un host que no resuelve se
  rechaza.
- Los errores no devuelven el cuerpo remoto.

**Geolocalización de IP** (`GEOIP_LOOKUP_ENABLED`): apagada por defecto. Encenderla envía la IP de cada inicio de
sesión a un tercero fuera del EEE (base legal, registro de tratamientos y contrato de encargo necesarios).

Detalle en [`docs/seguridad/entrada_y_salida.md`](seguridad/entrada_y_salida.md).

### 8.11 Subidas de ficheros

- **Tope global de cuerpo** (`app/core/limite_de_cuerpo.py`): `MAX_REQUEST_BODY_MB` (110) con 413, aunque la
  cabecera mienta. nginx mantiene su `client_max_body_size` (110m en el stack Docker).
- **Validación central** (`app/core/uploads.py`): todo endpoint con subida lee por trozos con tope y valida
  extensión, MIME declarado, bytes mágicos y coherencia entre ellos *antes* de procesar.
  - Admitidos: PDF, Office y OpenDocument, texto, CSV, Markdown, JSON, XML, imágenes (JPEG, PNG, GIF, WebP, SVG,
    TIFF), MP4, WebM, MP3, M4A.
  - Rechazados: ejecutables (cabeceras `MZ`, ELF, Mach-O, `#!`) y comprimidos (`.zip`, `.gz`, `.tar`, `.7z`,
    `.rar`…).
  - Topes por perfil: documentos y adjuntos, `MAX_FILE_SIZE_MB` (100); recibos y PDF, 10 MB; importación CSV,
    5 MB; importaciones de datos de terceros, 25 MB. Los adjuntos de canales (WhatsApp, Slack) no admiten SVG.
- **Antivirus** (opcional): `CLAMAV_ENABLED=true` escanea con clamd (`CLAMAV_HOST`/`CLAMAV_PORT` o
  `CLAMAV_SOCKET`) los adjuntos del chat de colaboración y de los canales del service desk. El resto de subidas no
  pasa por ClamAV.
- **Exportaciones CSV/XLSX**: un texto que empieza por `= + - @` se neutraliza (inyección de fórmulas).

### 8.12 Webhooks entrantes

Todos verifican su firma o secreto antes de tocar datos, y después fijan la empresa
([§7.4](#74-sesiones-sin-contexto-de-empresa-cerradas)): GitHub (`X-Hub-Signature-256`), GitLab
(`X-Gitlab-Token`), Jira (secreto por empresa), Stripe (`Stripe-Signature`), DocuSign Connect (HMAC), Adobe Sign
(client id), Slack (firma), Teams (JWT de Bot Framework), Twilio (firma), WhatsApp (firma de Meta), correo entrante
(secreto), disparadores propios (`X-Contecflow-Signature`). Sin secreto configurado, se rechazan.

### 8.13 Secretos cifrados y rotación de claves

**Cifrado en reposo** (`app/core/encryption.py`). Credenciales de integración, secretos TOTP, buzones, tokens de
colaboración y demás columnas sensibles se guardan como `v2:<sal>.<token>` (Fernet con clave derivada por HKDF de
`SECRET_KEY` y sal por registro). Con `KMS_PROVIDER=aws`, cifrado de sobre con AWS KMS (`kmsv1:`). Para auditar
que no queda nada en claro: `python scripts/audit_secrets_encryption.py`.

**Rotación automática.** La tarea `run-key-rotation` (diaria a las `KEY_ROTATION_RUN_HOUR`:17, por defecto 02:17 en
`DEFAULT_TIMEZONE`) rota el llavero JWT cada `JWT_KEY_ROTATION_DAYS` (30), conserva `JWT_KEY_RETENTION_COUNT` (3)
claves antiguas para verificar, y recifra los secretos de integración cada `INTEGRATION_SECRET_ROTATION_DAYS` (60).
Se apaga con `KEY_ROTATION_ENABLED=false`. Son ajustes de plataforma.

**Rotar `SECRET_KEY`** (a mano, por ejemplo tras una fuga):

```bash
bash scripts/rotate_keys.sh                          # desde la raíz, con la base accesible
venv/bin/python scripts/reencrypt_secrets.py --check # cuenta lo que aún depende de la clave vieja
```

`rotate_keys.sh`:

1. copia `.env` a `.env.bak.<fecha>` (permisos 600; contiene la clave vieja);
2. pone una clave nueva en `SECRET_KEY` y la vieja al principio de `SECRET_KEY_PREVIOUS` (la aplicación descifra
   con las dos);
3. recifra todo con la nueva (`scripts/reencrypt_secrets.py`, que recorre todas las columnas de texto de todas las
   tablas);
4. no imprime ninguna clave.

Después, reinicia API, worker y beat y prevé que los usuarios tengan que volver a iniciar sesión. Cuando
`reencrypt_secrets.py --check` diga 0 pendientes, vacía `SECRET_KEY_PREVIOUS` y borra la copia `.env.bak.*`.

**Cadena de auditoría (06-12-2026).** Sus claves viven en su propio llavero, `AUDIT_CHAIN_KEYS` (la primera firma,
todas verifican), y no dependen de `SECRET_KEY`: rotarla ya no deja filas `unknown_key`. El setup y `rotate_keys.sh`
lo crean si falta, con una clave nueva y la que se usaba hasta entonces. Para rotar la de la cadena:
`python scripts/llavero_de_auditoria.py rotar` (clave nueva delante; **no** quites las anteriores, verifican lo ya
firmado). La firma Ed25519 de las exportaciones sale de la clave actual del llavero.

Sin `.env` (secretos en un gestor), cambia la clave allí y ejecuta `scripts/reencrypt_secrets.py`.
`scripts/rotar_secret_key.py` es otra cosa: lo usa `setup.bat` para generar `SECRET_KEY` si falta o es insegura.

### 8.14 Interruptores que nunca deben llegar a producción

| Interruptor | Qué hace | Protección |
|---|---|---|
| `ENABLE_SUPERADMIN_BYPASS` | Entrada de superadmin sin contraseña, para desarrollo | Solo con `ENVIRONMENT=development` y SQLite; fuera de ahí la app no arranca. Encendido deja un aviso CRITICAL y cada uso queda en la auditoría (`SUPERADMIN_BYPASS_LOGIN`) y en el informe de cumplimiento |
| `DISABLE_CSRF_MIDDLEWARE` | Quita el CSRF | Rechazado en staging/production |
| `TENANT_AUTO_FILTER_GLOBAL=0`, `TENANT_AUTO_STAMP_ON_INSERT=0`, `TENANT_SESION_SIN_CONTEXTO=avisar` | Debilitan el aislamiento | Solo para diagnosticar |
| `RLS_REQUIRED=0` | Arranca sin RLS | Solo emergencia documentada |
| `SEED_*` | Siembra de datos de demostración | Solo desarrollo y demos |

---

## 9. Integraciones y pruebas de conexión

### 9.1 Integraciones disponibles

Casi todas se configuran **por empresa** y guardan sus secretos cifrados. Rutas de API relativas a `/api/v1`.

| Integración | Dónde se configura | Prueba de conexión |
|---|---|---|
| SMTP de salida | Credenciales de integraciones (`/settings/integrations`); respaldo `SMTP_*` | Sí: conexión con IP fijada, TLS, login y `NOOP` |
| Buzón del service desk (IMAP o Microsoft Graph) | Credenciales (`sd_mailbox`) y Service desk → Correo entrante (`/settings/sd?sub=mail`) | Sí: login y lectura de la bandeja |
| Correo entrante por relay | `INBOUND_EMAIL_SECRET` o credencial `webhooks` | Pasiva (llega el primer correo) |
| Microsoft 365 / Graph (calendario, presencia, Planner, Teams, SharePoint, OneDrive) | Credenciales (`ms_graph`); Microsoft 365 (`/settings/m365`) | Sí: token de la empresa y lectura del tenant |
| Informes de uso de Microsoft 365 | Informes de Microsoft 365 (`/settings/m365-informes`) | No comprobado |
| Slack (avisos, comandos, hilos de ticket) | Credenciales (`slack`: webhook, signing secret, bot token); ajuste en vivo `SLACK_TEAM_ID` por empresa | Sí: el webhook responde; el hub envía un mensaje |
| Microsoft Teams (avisos y bot) | Empresa: SSO, webhooks y OAuth → Integraciones; `TEAMS_BOT_*`; `TEAMS_TENANT_ID` por empresa | Sí: envía un mensaje (`/integrations-hub/teams/test`) |
| WhatsApp Business (Meta Cloud API) | Credenciales (`whatsapp`) | Sí: lee el número |
| SMS y voz (Twilio) | Credenciales (`twilio`); ajuste en vivo `TWILIO_PHONE_NUMBERS` | Sí: lee la cuenta |
| Jira (tareas y service desk) | Jira (`/settings/jira`); secreto de webhook por empresa | Sí: usuario, proyecto, búsqueda y estados |
| GitHub y GitLab (commits, PR, despliegues) | Git (`/settings/git`, solo lectura); secretos en Credenciales → webhooks; `GITHUB_*`/`GITLAB_*` para Enterprise Server o GitLab propio | Pasiva (webhooks) |
| GitHub, GitLab, Jira, Google y Microsoft 365 del chat (OAuth por usuario) | Variables `*_CLIENT_ID`, `*_CLIENT_SECRET` (una app OAuth por proveedor) | No |
| Google Calendar, Xero, QuickBooks Online | Empresa: SSO, webhooks y OAuth → Integraciones | Xero y QuickBooks: sí (`/accounting/xero/test`, `/accounting/qb/test`) |
| Salesforce | Solo por API (`/salesforce-sync/…`); no se ha encontrado pantalla | Sí (`/salesforce-sync/integrations/salesforce/test`); solo entrada: la salida no está implementada y pedirla da 422 (PENDIENTE 42) |
| Stripe (cobro de facturas) | Credenciales (`stripe`), cada empresa con su cuenta | Sí: lee el saldo |
| DocuSign y Adobe Sign | Firma electrónica (`/settings/esign`) y Credenciales | Sí, parcial: comprueba la configuración; la cuenta se conecta por OAuth |
| AWS S3 | Credenciales (`aws_s3`); respaldo `AWS_*` | Sí: `head_bucket` |
| Proveedores de IA (8) | Proveedores de IA (`/settings/ai-hub`); respaldo `AI_*` | Sí, por proveedor y «probar sin guardar» |
| DeepL y Azure Translator | Traducción (`/settings/traduccion`) | Sí: traduce una palabra |
| OpenExchangeRates | Credenciales | Sí |
| Fuentes de uso de licencias (M365, Google Workspace, Okta, Jamf) | Fuentes de uso de licencias (`/settings/alm-fuentes`) | Sí |
| Fuentes de vulnerabilidades y escáneres de la CMDB | Software y vulnerabilidades (`/settings/cmdb-software`) | Sí, por fuente y por escáner |
| Reuniones: Teams, Zoom, Meet y bot | Asistente de reuniones (`/settings/reuniones`) | Sí, por conector |
| Conectores ETL de BI | Plataforma de datos → ETL | Sí |
| Del ticket al PR (Docker, GitHub App o GitLab, IA) | Del ticket al PR (`/settings/ticket-a-pr`), ver [§40](MANUAL_FUNCIONAL.md#40-del-ticket-al-pr) | Sí, por pieza |
| Alertas de monitorización entrantes | Credenciales (`monitoring`) | Pasiva |
| SSO OIDC | Empresa: SSO, webhooks y OAuth → SSO | Sí: valida la configuración |
| SCIM 2.0 | Token de la empresa (superadmin) | No |
| Webhooks salientes | Empresa: SSO, webhooks y OAuth → Webhooks; historial en Registro de webhooks (`/settings/webhook-log`) | Sí: envía una carga de prueba |

No hay integración LDAP.

### 9.2 Cómo funcionan las pruebas de conexión

`POST /api/v1/settings/integrations/{proveedor}/test` (capacidad `org.administrar`), implementado en
`app/services/integration_test_service.py`. Los módulos con pantalla propia (Jira, IA, reuniones, CMDB, ALM,
Del ticket al PR) tienen además su ruta de prueba.

- Cada prueba hace una llamada **real** al servicio con las credenciales de la empresa. Son de solo lectura, salvo
  Slack y Teams por webhook, cuya prueba es enviar un mensaje.
- Las sondas salen por el guardia SSRF ([§8.10](#810-ssrf-y-salidas-de-red)).
- La respuesta dice qué ha comprobado de verdad (`verificado`):

  | `verificado` | Significa |
  |---|---|
  | `nada` | No se llamó al servicio: falta configuración o el fallo es previo |
  | `configuracion` | Los campos están; la credencial necesita un flujo OAuth con usuario |
  | `alcance` | El servicio responde en esa dirección; la credencial no se ha validado |
  | `credencial` | El servicio aceptó la credencial |
  | `credencial_y_uso` | Además, la operación que usa el producto funciona con esos permisos |
  | `pasivo` | Solo secretos de entrada: se verifican al llegar el primer evento |

- Nunca devuelve el cuerpo remoto: solo el estado HTTP o la clase del error.
- Un proveedor nuevo en el almacén de credenciales sin su prueba hace fallar
  `tests/test_ronda2_transversal_2026_11_23.py`.

Que cada servicio acepte la llamada solo se sabe al pulsar el botón de prueba con credenciales reales. Lo que más
conviene confirmar: los permisos de aplicación de Graph (cada función pide el suyo; un permiso que falta se ve
como 403 al usarla), la búsqueda de Jira Cloud y la versión de API de Salesforce (`SALESFORCE_API_VERSION`). Tabla
por conector en [`docs/integraciones/pruebas_de_conexion.md`](integraciones/pruebas_de_conexion.md).

### 9.3 Microsoft 365 por empresa

Cada empresa guarda su propia aplicación de Azure (`tenant_id`, `client_id`, `client_secret` cifrado) y Graph usa
siempre esa. Una credencial a medias cuenta como no configurada (503); nunca se completa con la de plataforma. Los
`AZURE_TENANT_ID`, `AZURE_CLIENT_ID` y `AZURE_CLIENT_SECRET` del entorno solo se usan para una empresa sin
credencial propia y solo con `M365_PLATFORM_CREDENTIALS_ENABLED=true` (instalación de una sola empresa).
`GET /api/v1/m365/status` dice si se usa la credencial de la `empresa` o la de `plataforma`.

### 9.4 Secretos de webhooks por empresa

- **Entrantes.** Credenciales → *Inbound webhooks* guarda por empresa el secreto de firma propio, el del relay de
  correo, el de GitHub y el de GitLab. Las variables globales (`WEBHOOK_SECRET`, `INBOUND_EMAIL_SECRET`,
  `GITHUB_WEBHOOK_SECRET`, `GITLAB_WEBHOOK_SECRET`) son el respaldo.
- **Jira.** El secreto es solo por empresa: se rota en la pantalla de Jira (o `POST /api/v1/jira/webhook-secret`).
  `JIRA_WEBHOOK_SECRET` ya no autentica nada; déjala vacía.
- **Slack y Teams.** El vínculo workspace → empresa es el ajuste en vivo `SLACK_TEAM_ID` (y `TEAMS_TENANT_ID`), no
  una variable de entorno. Sin signing secret (de la empresa o global), los eventos de Slack responden 503.
  Desde el 29-11-2026 (migración 217) estos identificadores, la dirección de soporte, los números de Twilio y
  WhatsApp y el dominio propio son únicos entre empresas y se verifican (`verificar <código>` al bot, código por
  correo, cuenta propia del proveedor o TXT); el bot de Teams solo reconoce a quien se ha vinculado con
  `vincular <código>` (código del perfil), nunca por su nombre ([docs/seguridad/multitenant.md](seguridad/multitenant.md) §6).
- **Stripe.** El secreto de firma del endpoint `https://<dominio>/api/v1/invoices/stripe/webhook`; sin él, 503.
- **Salientes.** Cada webhook saliente lleva `X-Contecflow-Event` y `X-Contecflow-Signature: sha256=<HMAC>`. Se
  entrega por Celery con reintentos y un cortacircuitos (`WEBHOOK_CB_THRESHOLD`, 5 fallos seguidos).
- Los secretos de los disparadores entrantes del CAB se guardan cifrados. Toda credencial cambiada queda en la
  auditoría de ajustes con la huella del valor cifrado, nunca con el secreto.

### 9.5 Gestor documental externo (retirado)

El conector con el gestor documental externo (panel de documentos en las fichas, búsqueda, preguntas, credencial y
prueba de conexión) **se retiró el 30-11-2026** (F0 del gestor documental, opción B, decisiones D1–D15 en
[`docs/propuestas/GESTOR_DOCUMENTAL.md`](propuestas/GESTOR_DOCUMENTAL.md)): nunca se dio de alta una aplicación
real, así que no se pierde ningún dato. Fuera sus 15 rutas `/api/v1/conectores/*`, su servicio, sus 8 ajustes
(`CONECTOR_*` y los del producto externo), la credencial, la tarea diaria de purga y su registro de llamadas; la migración
`223_retira_gestor_externo` borra las credenciales y los ajustes guardados y la tabla del registro, sin tocar la auditoría
encadenada. Documentos pasa a ser el gestor documental de contecflow (carpetas, tipos, papelera, permisos heredados e
índice con preguntas con cita): ver §18.5 y la propuesta.

---

## 10. Copias de seguridad y restauración

### 10.1 Qué hay que copiar

- La base de datos (PostgreSQL o el fichero SQLite).
- Los ficheros: el volumen `contecflow_s3_data` (Docker) o la carpeta `uploads/` (`UPLOAD_DIR`) en local.
- El `.env`: los secretos de integraciones guardados en la base se cifran con una clave derivada de `SECRET_KEY` (`app/core/encryption.py`); sin ella no se pueden leer. Guárdalo aparte y protegido. Por lo mismo, no cambies `SECRET_KEY` sin el procedimiento de rotación ([8](#8-seguridad)).

### 10.2 `scripts/backup.sh`

Para el stack Docker (usa los contenedores `postgres` y el volumen S3):

```bash
./scripts/backup.sh                       # deja la copia en ./backups/contecflow-<fecha>
BACKUP_DIR=/srv/copias BACKUP_KEEP=30 ./scripts/backup.sh
```

1. `pg_dump -Fc` desde el contenedor `postgres` y comprobación con `pg_restore --list`.
2. El volumen `S3_VOLUME` (por defecto `contecflow_s3_data`) en `ficheros.tar.gz`, comprobado con `tar tzf`.
3. `MANIFIESTO` con la fecha, la revisión de Alembic y la huella SHA-256 de cada pieza.
4. Retención: conserva las `BACKUP_KEEP` más recientes (14) y borra las demás.

Variables: `BACKUP_DIR`, `BACKUP_KEEP`, `S3_VOLUME`, `POSTGRES_USER`, `POSTGRES_DB` (del entorno o del `.env`). Si un paso falla, borra la copia a medias y sale con error. La copia **no se cifra**: guárdala en un destino con control de acceso (contiene datos personales).

**Stack Docker (por defecto)**: `./setup.sh backup` o `setup.bat backup` llaman a `scripts/copia_docker.py`
(02-12-2026), la versión en Python de `backup.sh` que funciona también en Windows: mismas piezas
(`base.dump`, `ficheros.tar.gz`, `MANIFIESTO`), carpeta `backups/contecflow-docker-<fecha>`, misma
retención. `setup update` hace una antes de actualizar (`-antes-de-actualizar`) y no actualiza si falla.

**Modo dev (PostgreSQL propio sin Docker, y `uploads/`)**: `./setup.sh dev backup`, `setup.bat dev backup` o `make backup` (los tres llaman a `scripts/copia_local.py`):

1. SQLite: copia consistente con la API de backup de `sqlite3` (vale con la app arrancada y el WAL activo) y `PRAGMA integrity_check` sobre la copia. PostgreSQL local: `pg_dump -Fc` (contraseña por `PGPASSWORD`) y `pg_restore --list`.
2. `UPLOAD_DIR` (por defecto `uploads/`) en `uploads.zip`, comprobado con `testzip`. Si hay almacenamiento S3 configurado, avisa: eso lo copia `scripts/backup.sh`.
3. `MANIFIESTO` con fecha, motor, revisión de Alembic y SHA-256 de cada pieza (mismo formato que `backup.sh`).
4. Carpeta `backups/contecflow-local-<fecha>`; retención `BACKUP_KEEP` (14). Si un paso falla, borra la copia a medias.

### 10.3 Copias automáticas

No hay ninguna tarea del worker que haga copias. Programa `scripts/backup.sh` con el cron del anfitrión, por ejemplo:

```cron
30 2 * * * cd /srv/contecflow && ./scripts/backup.sh >> /var/log/contecflow-backup.log 2>&1
```

Además: `scripts/deploy.sh` hace una copia antes de cada despliegue (y se para si falla) y `scripts/migrar.py` copia antes de las migraciones destructivas ([5.4](#54-copia-automática-antes-de-migrar)).

### 10.4 Restaurar

```bash
./scripts/restore.sh backups/contecflow-20261109-101500 --borra-lo-que-hay
```

1. Comprueba las huellas del `MANIFIESTO`: una copia dañada o alterada no se restaura.
2. Para `api`, `worker` y `beat`.
3. `pg_restore --clean --if-exists --no-owner` sobre la base.
4. Vacía el volumen S3 y descomprime los ficheros.
5. Vuelve a arrancar `api`, `worker` y `beat` e imprime la revisión de Alembic de la copia.

Sin `--borra-lo-que-hay` no hace nada. No mira `ENVIRONMENT` (es la vía de recuperación también en producción). Si el código desplegado espera una revisión más nueva que la de la copia, el servicio `migrate` la llevará a la cabeza al volver a levantar con `--profile app up -d`.

**Stack Docker (por defecto)**: `./setup.sh restore <carpeta>` o `setup.bat restore <carpeta>`
(`scripts/copia_docker.py`): verifica huellas y paquete sin tocar nada, pide escribir `RESTAURAR`,
hace una copia de lo actual (`-antes-de-restaurar`), para `api`/`worker`/`beat`, restaura base y
volumen S3 y los vuelve a arrancar.

**Modo dev**: `./setup.sh dev restore <carpeta>`, `setup.bat dev restore <carpeta>` o `make restore COPIA=<carpeta>` (vale también la ruta del `MANIFIESTO`):

1. Verifica la copia entera sin tocar nada: huellas del `MANIFIESTO`, `integrity_check` de la base y `testzip` de `uploads.zip` (rechaza rutas fuera de la carpeta). Una copia dañada no se restaura.
2. Para la app (en Windows, con la base abierta no se puede reemplazar el fichero) y pide escribir `RESTAURAR`.
3. Guarda antes lo actual en `backups/contecflow-local-<fecha>-antes-de-restaurar` (no entra en la retención).
4. Restaura la base (API de backup de SQLite sobre el fichero de `DATABASE_URL`, o `pg_restore --clean --if-exists --no-owner`) y el contenido de `uploads/`, y vuelve a comprobar la integridad. El motor de la copia tiene que coincidir con el de `DATABASE_URL`.
5. `start` aplica después las migraciones que falten.

### 10.5 Prueba de restauración

Las copias locales contienen datos personales: mismo control de acceso que la base, y bórralas cuando dejen de hacer falta (la supresión RGPD no llega a ellas).

**Automática con acta (09-12-2026, PENDIENTE 54):** `./setup.sh prueba-recuperacion [<copia>]` o `setup.bat prueba-recuperacion [<copia>]` restaura la última copia en un PostgreSQL y volúmenes desechables (no toca nada tuyo), comprueba revisión, filas, ficheros y la cadena HMAC de auditoría, mide RTO y RPO frente a `DR_RTO_OBJETIVO_MIN` / `DR_RPO_OBJETIVO_HORAS` y deja el acta con huella en `backups/actas-dr/` ([docs/seguridad/plan_de_dr.md](seguridad/plan_de_dr.md)). Hazla al menos una vez al año y adjunta el acta en Certificaciones.

A mano, en otro proyecto de compose o en otra máquina:

1. `./scripts/backup.sh` en producción y copia la carpeta a la máquina de pruebas (con su `.env`).
2. Crea los volúmenes externos y levanta `docker compose up -d` (solo infraestructura).
3. `./scripts/restore.sh <copia> --borra-lo-que-hay`.
4. Levanta `--profile app`, entra con un usuario real y abre un documento adjunto.
5. Comprueba que `python -m alembic current` coincide con la línea `alembic:` del `MANIFIESTO` (o con la cabeza, si migró).

---

## 11. Actualizar a una versión nueva

### 11.1 Instalación con el setup (stack Docker, por defecto)

```bash
./setup.sh update          # Windows: setup.bat update
```

Desde el 02-12-2026 `update` lo hace todo: controles previos, `git pull --ff-only` si no hay cambios
locales sin confirmar (si los hay, avisa y reconstruye con el código actual), copia de seguridad
previa (si falla, no actualiza), `pull` de las imágenes de terceros, reconstrucción con `--pull`,
migraciones (servicio `migrate`; si fallan la API no arranca) y espera de salud.

En el modo programador:

```bash
git pull
./setup.sh dev update      # Windows: setup.bat dev update
./setup.sh dev start       # Windows: setup.bat dev start
```

`update` reinstala dependencias de Python y npm solo si cambiaron, completa el `.env`, migra con `scripts/migrar.py` (copia previa si hay revisiones destructivas, una sola cabeza), comprueba el esquema real y prepara el rol de aplicación. `start` vuelve a aplicar las migraciones pendientes antes de arrancar, así que un `git pull` seguido de `start` tampoco deja la base atrás.

### 11.2 Docker / producción

```bash
git pull
./scripts/deploy.sh
```

`scripts/deploy.sh`: descarga las imágenes (si `CONTECFLOW_APP_IMAGE`/`CONTECFLOW_WEB_IMAGE` apuntan a un registro; con `GHCR_USER`/`GHCR_TOKEN` para ghcr.io) o las construye, hace `scripts/backup.sh` (si la base está en marcha y la copia falla, se para), `docker compose --profile app up -d` comprobando que `migrate` sale con 0, y `GET /health` por nginx. A mano: `./scripts/backup.sh && docker compose --profile app up -d --build`. Con observabilidad: `./setup.sh docker`.

### 11.3 Variables nuevas

Compara tu `.env` con `.env.example` después de cada actualización: un `.env` antiguo no tiene las variables nuevas y, en `staging`/`production`, el arranque falla diciendo cuál falta o es inválida. `tests/test_env_example_sincronizado.py` obliga a que cada campo nuevo de `Settings` esté en `.env.example` o en una familia de ajustes finos declarada fuera, y a que todo secreto esté documentado. Referencia: `docs/REFERENCIA_DE_AJUSTES.md`.

### 11.4 Antes y después

1. Copia de seguridad ([10](#10-copias-de-seguridad-y-restauración)).
2. `python -m alembic current` y `python -m alembic heads`: anota de dónde vienes.
3. Lee `CHANGELOG.md` y `docs/DESPLIEGUE.md` («B. Actualizar un entorno existente»): qué migraciones mueven o borran datos, variables nuevas y cómo volver atrás.
4. Tras el arranque: pruebas de humo de `docs/DESPLIEGUE.md` («C») y `python scripts/smoke_check.py` ([12.4](#124-comprobaciones-tras-desplegar)).
5. Para volver atrás, restaura la copia: `alembic downgrade` no recupera el estado en todas las revisiones.

### 11.5 Desde Configuración (superadministrador de plataforma)

Desde el 09-12-2026 (PENDIENTE 53) la versión también se actualiza desde **Configuración → Sistema → Actualizaciones**,
solo para el superadministrador de plataforma: muestra la versión instalada, las publicadas con sus mejoras y el plan
N-1 (nunca se salta una versión mayor); una persona propone y **otra** aprueba (SoD). Lo demás es automático: firma y
huella verificadas, copia previa, migraciones (`scripts/migrar.py`), reinicio, salud y **vuelta atrás automática**
si algo falla. Con Docker la orden aprobada la aplica el servidor:

```bash
./setup.sh actualizar          # Windows: setup.bat actualizar   (una pasada)
./setup.sh actualizar estado   # versión instalada y órdenes pendientes
python scripts/actualizar.py vigilar   # como servicio del sistema
```

La aplicación avisa cuando hay versión nueva y, si la instalación queda fuera de N-1, de que es obligatoria. Todo
queda en la cadena de auditoría de la plataforma. Detalle, ajustes y origen sin internet: `docs/DESPLIEGUE.md` («I»).

---

## 12. Despliegue en producción

Guía completa: `docs/DESPLIEGUE.md`. Esta lista sale de los validadores de `Settings` (`app/core/config.py`, `app/core/config_groups/proceso_config.py`) y de las comprobaciones de arranque de `app/main.py` y `app/core/comprobacion_de_produccion.py`: con `ENVIRONMENT=production` (o `staging`) la API **se niega a arrancar** si no se cumple lo marcado como «bloquea».

### 12.1 Lista de comprobación

**Entorno y secretos**

- [ ] `ENVIRONMENT=production` (admitidos: `development`, `test`, `staging`, `production` y sus alias, que se normalizan; otro valor no arranca). El compose lo pone por defecto si falta.
- [ ] `SECRET_KEY`: ≥ 32 caracteres, ≥ 10 distintos, no un marcador ni el valor de ejemplo (bloquea siempre). Genera con `python -c "import secrets; print(secrets.token_hex(32))"`.
- [ ] `CLIENT_PORTAL_SECRET`: ≥ 32 caracteres y ≥ 10 distintos (bloquea).
- [ ] `SUPERADMIN_PASSWORD`: no un marcador ni una contraseña conocida, ≥ 16 caracteres y ≥ 8 distintos (bloquea).
- [ ] `DEFAULT_USER_PASSWORD`: no un marcador ni `contecflow2024!` (bloquea).
- [ ] `WEBHOOK_SECRET` e `INBOUND_EMAIL_SECRET`: definidos y ≥ 24 caracteres (bloquea).
- [ ] `JWT_ALGORITHM`: `HS256`, `HS384` o `HS512` (bloquea).
- [ ] `.env` fuera del repositorio, con permisos restringidos y copia aparte.

**URLs, orígenes y proxy**

- [ ] `ALLOWED_ORIGINS`: lista explícita, sin `*` ni `localhost`/`127.0.0.1` (bloquea). Debe incluir el origen público: el middleware CSRF rechaza con 403 lo que no esté.
- [ ] `FRONTEND_URL`, `BACKEND_URL`, `BASE_URL`, `WEBAUTHN_ORIGIN` con la URL pública, no `localhost` (bloquea); `WEBAUTHN_RP_ID` con el dominio real (bloquea).
- [ ] `APP_PUBLIC_URL` vacío (usa `FRONTEND_URL`) o público; remitente de correo real (`SMTP_FROM` o `NOTIFICATION_EMAIL_FROM` sin dominios de ejemplo); sin `DOCUSIGN_DEMO=true`; `ADOBE_SIGN_BASE_URL` si hay `ADOBE_SIGN_CLIENT_ID`; buses y búsqueda (`COLLAB_*`) sin `localhost` (bloquea).
- [ ] HTTPS en el proxy de delante. En `production`/`staging` las cookies de sesión y CSRF llevan `Secure` (no funcionan por HTTP) y en `production` se envía HSTS (`max-age=31536000; includeSubDomains; preload`).
- [ ] Proxy: conserva `Host` (o envía `X-Forwarded-Host`) y envía `X-Forwarded-Proto: https`. Fuera del compose, `TRUST_PROXY_HEADERS=true` y `TRUSTED_PROXY_CIDRS` con la red del proxy; si no, la IP de cliente (limitador, riesgo de sesión) será la del proxy.
- [ ] `EXPOSE_API_DOCS` sin activar (en `production` no se publican `/api/v1/docs`, `/redoc` ni `openapi.json`).

**Base de datos, Redis y planificador**

- [ ] PostgreSQL y rol de aplicación sin propietario ni `BYPASSRLS` (`APP_DB_USER`/`APP_DB_PASSWORD`; servicio `migrate` o `scripts/rol_de_aplicacion.py`). Con `RLS_REQUIRED` sin fijar se exige en `staging`/`production` (bloquea).
- [ ] Migraciones aplicadas antes de arrancar: con `FAIL_ON_SCHEMA_DRIFT` sin fijar, la deriva bloquea. Opcional: `EXPECTED_ALEMBIC_REVISION=<cabeza actual>`.
- [ ] Redis accesible y con contraseña (`REDIS_PASSWORD`). En `production` el limitador exige Redis (`RATE_LIMIT_REQUIRE_REDIS_IN_PRODUCTION`, activo por defecto; bloquea).
- [ ] Un solo Celery beat y `ENABLE_APSCHEDULER=0`, `ENABLE_CELERY_BEAT=1`. Los dos a la vez bloquean (`FAIL_ON_DUAL_SCHEDULER`); APScheduler en producción sin beat solo avisa (tareas repetidas con varios workers).
- [ ] `DISABLE_CSRF_MIDDLEWARE` sin activar (bloquea en `staging`/`production`); `ENABLE_SUPERADMIN_BYPASS` sin activar (solo arranca con `development` + SQLite).
- [ ] `TENANT_SESION_SIN_CONTEXTO=cerrar` (por defecto); `TENANT_AUTO_FILTER_GLOBAL` y `TENANT_AUTO_STAMP_ON_INSERT` activos (apagados arrancan, pero con aviso CRITICAL).

**Operación**

- [ ] `METRICS_AUTH_TOKEN` definido (sin él `/metrics` responde 401 fuera de desarrollo y Prometheus no lee).
- [ ] Copias programadas (`scripts/backup.sh` por cron) y una prueba de restauración hecha ([10.5](#105-prueba-de-restauración)).
- [ ] Alertas con receptor (`ALERT_WEBHOOK_URL` o `ALERT_EMAIL_*` + `ALERT_SMTP_*`).
- [ ] `GRAFANA_ADMIN_PASSWORD` fuerte; puertos solo en `127.0.0.1` salvo lo que publique el proxy.
- [ ] `GEOIP_LOOKUP_ENABLED` solo con base legal y contrato (envía la IP de cada inicio de sesión a un tercero); ver [15](#15-grc-auditoría-retención-rgpd-y-cumplimiento).

### 12.2 Arranque

```bash
docker volume create contecflow_postgres_data && docker volume create contecflow_s3_data
./scripts/deploy.sh                      # o: docker compose --profile app up -d
docker compose --profile observability up -d
```

### 12.3 Primer administrador

Ni la semilla ni `reset_to_admin_only.py` corren con `ENVIRONMENT=production`. En una base **recién migrada y vacía** se puede crear el admin una sola vez forzando el entorno para ese proceso:

```bash
docker compose --profile app run --rm -e ENVIRONMENT=development api python scripts/reset_to_admin_only.py
```

**Borra todos los datos**: nunca sobre una base con datos. No verificado en ejecución. Después, entra como `admin` y crea las empresas y los usuarios desde la aplicación.

Para **crear o restablecer** el admin sin borrar nada (también en producción): `python scripts/reset_to_admin_only.py --solo-admin` (o `make init-admin`). Usa `SUPERADMIN_EMAIL` y `SUPERADMIN_PASSWORD` del `.env`, que `Settings` exige fuertes fuera de desarrollo, cierra las sesiones del admin y deja la acción en la auditoría.

### 12.4 Comprobaciones tras desplegar

1. `GET /health` → 200 y `GET /ready` → 200 con `db` y `redis` en `ok`.
2. `python -m alembic current` igual a `python -m alembic heads`.
3. `curl -H "Authorization: Bearer $METRICS_AUTH_TOKEN" http://api:8000/metrics` → 200; sin cabecera → 401.
4. `python scripts/smoke_check.py`: entra como `admin` (contraseña en `SMOKE_ADMIN_PASS` o `SUPERADMIN_PASSWORD`) y crea un ticket sin cliente. Apunta a `http://127.0.0.1:8000`: en Docker, la API no publica ese puerto; ejecútalo dentro del contenedor `api` o en local.
5. Resto (correo entrante, Stripe, Jira, Slack/Teams, Twilio, passkeys): `docs/DESPLIEGUE.md`, «C».

### 12.5 Versiones del producto: revisión independiente, SBOM y firma

A producción (SaaS) y a casa del cliente solo va una **versión etiquetada** `vX.Y.Z`, revisada por otra persona,
con SBOM, análisis de dependencias y etiqueta firmada. En el día a día se sigue en `main` sin ramas; nada corre
solo (ni hooks ni CI). Detalle: `docs/DESPLIEGUE.md` «D» y `docs/seguridad/ciclo_de_desarrollo_seguro.md`.

| Paso | Quién | Comando (Windows · Linux/macOS · make) |
|---|---|---|
| Estado y quién puede revisar | cualquiera | `setup.bat release estado` · `./setup.sh release estado` · `make release-estado` |
| Revisión independiente | otra persona (ni autora, ni coautora, ni quien confirmó commits de la versión) | `setup.bat release revisar v1.4.0 --resultado aprobada --notas "..."` · `./setup.sh release revisar ...` · `make release-revisar VERSION=v1.4.0` |
| Publicar (SBOM, pip-audit, npm audit, manifiesto, etiqueta) | quien publica | `setup.bat release v1.4.0` · `./setup.sh release v1.4.0` · `make release VERSION=v1.4.0` |
| Verificar firma y SHA-256 | cualquiera, también el cliente | `setup.bat release verificar v1.4.0` · `./setup.sh release verificar v1.4.0` |

Sin revisión aprobada, con cambios posteriores a lo revisado o con el revisor entre los autores, no hay versión.
Con vulnerabilidades (pip-audit, o críticas/altas en npm audit) tampoco, salvo `--aceptar-riesgo "motivo"`, que
queda en el manifiesto y en la etiqueta. Firmas SSH: **obligatorias en producción** (`ENVIRONMENT` fuera de
desarrollo/pruebas: `release` se niega si el commit de revisión o la etiqueta no están firmados por un firmante de
`versiones/firmantes_permitidos`) y opcionales en desarrollo, donde solo avisa; `git config gpg.format ssh` y
`user.signingkey`; `--exigir-firmas` las obliga también en desarrollo. Las evidencias quedan en `versiones/<v>/` y se suben como evidencia al programa
«contecflow como proveedor» (README §15.9). Vulnerabilidades y avisos a clientes: `SECURITY.md`.

---

## 13. Monitorización y tareas programadas

### 13.1 Sondas de salud

| Ruta | Respuesta | Uso |
|---|---|---|
| `GET /health` | `{"status": "ok", "db": "ok"\|"error"}`; en desarrollo añade `version` y `project`. Siempre 200 (el error de base va al log, no a la respuesta) | Vida del proceso; healthcheck del compose y de `deploy.sh` |
| `GET /ready` | 200 o 503 con `checks` de `db`, `redis`, `celery_broker` y `scheduler`. En `staging`/`production` solo el `status` de cada una; en desarrollo, también el modo del planificador y el entorno | Preparación: falla si la base o Redis no responden, o si hay dos planificadores en producción |
| `GET /metrics` | Formato Prometheus, con `Bearer` | [4.5](#45-prometheus-alertmanager-y-grafana) |

### 13.2 Métricas, alertas y logs

- Métricas HTTP (tasa, errores, latencia), por empresa, de negocio (con caché), de Celery, PostgreSQL, Redis y máquina. Reglas en `ops/prometheus/rules/` con severidades `critical`, `warning` e `info`: API caída, 5xx > 5 %, p95 > 2 s, worker o beat caídos, cola atascada, PostgreSQL/Redis caídos o al límite, disco/memoria, presupuesto de IA agotado, SLA incumplidos, vulnerabilidades críticas, ráfagas de logins fallidos… Lista y umbrales: `docs/OBSERVABILIDAD.md`.
- Logs: nivel con `LOG_LEVEL` (por defecto `INFO`). En local, ficheros de [3.6](#36-logs-y-pid); en Docker, `docker compose logs`. En `staging`/`production` las trazas de errores no controlados se guardan sin datos personales en el mensaje y la respuesta lleva un `request_id` para buscarlas. Opcionales: Sentry (`SENTRY_DSN`) y OpenTelemetry (`OTEL_ENABLED` + `OTEL_EXPORTER_OTLP_ENDPOINT`).

### 13.3 Planificador: Celery beat o APScheduler

| Variable | Defecto | Efecto |
|---|---|---|
| `ENABLE_CELERY_BEAT` (alias `CELERY_BEAT`) | `0` | Declara que corre un `celery beat` aparte |
| `ENABLE_APSCHEDULER` | `1` | APScheduler dentro de la API replica todo `beat_schedule` (`_replicar_celery_beat`), con almacén de trabajos en la base |
| `FAIL_ON_DUAL_SCHEDULER` | `1` | Con los dos activos, la API no arranca |

El compose usa Celery beat (`ENABLE_APSCHEDULER=0`, `ENABLE_CELERY_BEAT=1`). `setup.sh` y `setup.bat` eligen al arrancar (`scripts/modo_tareas.py`): Celery beat si hay un Redis que responda; si no, APScheduler dentro de la API (un solo proceso), con aviso y sin lanzar worker ni beat. En modo integrado lo que se encola al momento con `.delay()` no se ejecuta. APScheduler sirve para un solo proceso; con varios procesos de API repetiría tareas. Broker y resultados de Celery: `REDIS_URL`. Zona horaria del calendario: `DEFAULT_TIMEZONE` (por defecto `Europe/Madrid`).

### 13.4 Calendario

`beat_schedule` (`app/worker.py`) tiene **61 entradas** (medido el 30-11-2026, tras retirar `purgar-registro-de-conectores`; la fila de BI se volvió a contar ese día, las demás son del recuento anterior de 57). Resumen por área:

| Área | Entradas | Ejemplos (frecuencia) |
|---|---|---|
| Service Desk e ITSM | 13 | SLA/OLA (cada 5 min), lectura de buzones (2 min), eventos de ticket: avisos, correos, webhooks (cada minuto), detección de problemas, impacto de cambios, enrutado, predicción, KEDB, calidad de la KB, correlación de alertas, agente autónomo |
| Proyectos, tiempo y personas | 10 | Recordatorios de evaluación e imputaciones (15 min), ausencias, caducidad de externos, curva S de EVM, plazos de demanda, avisos y papelera del cuaderno, sondeo y retención de reuniones |
| BI, analítica y ML | 8 | Informes y entregas programados (un solo envío cada hora y, desde el 24-11-2026, una sola tabla de programas), carga del almacén analítico por empresa (sustituye al ETL OLAP nocturno, F4), instantáneas, KPI de BI, conectores ETL, reentrenos (mensual y semanal). Medido el 30-11-2026: `run-scheduled-reports`, `analitica-carga-almacen`, `analytics-snapshot`, `bi-kpi-push`, `bi-connector-sync`, `bi-ml-retrain`, `ml-model-retrain`, `semantic-retrain-profiles` |
| Seguridad, GRC y plataforma | 6 | Rotación de claves, seguridad de cuentas, cumplimiento (semanal), purga de empresas caducadas, retención de datos y caché de traducciones |
| CMDB, licencias y activos | 7 | Descubrimiento CMDB (15 min), software diario, ALM diario, caducidad de activos, uso de licencias, altas y bajas |
| Finanzas | 4 | Facturas de iguala, reconocimiento de ingresos (diario), recordatorio de presupuestos, tipos de cambio del BCE |
| Automatizaciones y aprobaciones | 4 | Eventos y escaneo de automatizaciones, temporizadores BPMN (cada minuto), vencimiento de aprobaciones (cada hora) |
| Avisos | 2 | Motor de alertas (15 min), resumen diario de avisos |
| Integraciones | 2 | Sincronización con Jira (30 min) y del ticket al PR (5 min) |

Además hay tareas bajo demanda (entrega de webhooks con reintentos, trabajo encolado, agente en segundo plano, sincronización de un conector). Tabla completa, contexto de empresa de cada tarea, límites y uso manual: `docs/WORKER_TASKS.md`.

Rutas de la API obsoletas (siguen respondiendo, fuera de OpenAPI; pasa tus integraciones a la vigente): [`docs/integraciones/RUTAS_OBSOLETAS.md`](integraciones/RUTAS_OBSOLETAS.md).

---

## 14. Resolución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| `Docker no está disponible` | Docker no está instalado o no ha arrancado | Abre Docker Desktop, espera y repite; `setup check` dice qué falta |
| `WSL2 no está disponible` | Windows sin WSL2 | `wsl --install` en una consola de administrador, reinicia y repite |
| Docker con poca memoria, o la construcción se corta con `rpc error … EOF` | Menos de 4-6 GB para Docker | Súbela en Docker Desktop, Settings, Resources; repite |
| `SELF_SIGNED_CERT_IN_CHAIN` o `CERTIFICATE_VERIFY_FAILED` al construir | Proxy de empresa cuya CA no está en el equipo | Instala la CA; [docs/DESPLIEGUE.md](DESPLIEGUE.md), «Docker detrás de un proxy» |
| La API no está sana al arrancar | Migraciones o configuración | El setup enseña su log; `docker compose logs api migrate` |
| La API no arranca: `SECRET_KEY must be at least 32 characters long`, `must be changed from the default value` o `entropy is too low` | `SECRET_KEY` corta, marcador o poco variada | `python -c "import secrets; print(secrets.token_hex(32))"` en `.env`; los setup la regeneran solos |
| `ENVIRONMENT must be one of development, test, staging, production (alias: …), got '...'` | Valor desconocido (p. ej. `desarrollo`) | Usa `development`, `test`, `staging` o `production`, o un alias (`dev`, `local`, `demo`, `testing`, `stage`, `pre`, `preprod`, `prod`, `prd`). Desde el 23-11-2026 los alias que aceptan los scripts arrancan también la API |
| `SUPERADMIN_PASSWORD is a known weak/default value`, `must be at least 16 characters`, `WEBHOOK_SECRET must be configured in production`, `ALLOWED_ORIGINS contains localhost values` | Validadores de producción | Lista de [12.1](#121-lista-de-comprobación) |
| `Configuración de desarrollo en un entorno real; no arranca:` | `localhost` o dominios de ejemplo en `APP_PUBLIC_URL`, remitente, OpenSearch, NATS, Redis del bus, DocuSign demo… | Corrige cada línea listada |
| `Schema drift detectado…` o `No existe tabla alembic_version` | Migraciones sin aplicar (deriva bloquea en `staging`/`production`) | `python scripts/migrar.py`; luego `python scripts/comprobar_esquema.py` |
| `[ERROR] La base NO tiene el esquema de los modelos aunque Alembic diga que esta al dia` | Base marcada con `alembic stamp` sin ejecutar revisiones, o copiada de otra máquina | Copia la base, `python -m alembic stamp <última revisión aplicada de verdad>` y `python -m alembic upgrade head` |
| `[ERROR] La cadena de migraciones tiene 2 cabezas` | Dos migraciones cuelgan de la misma anterior | Encadénalas (cambia `down_revision`) o `python -m alembic merge heads` |
| `[ERROR] Las migraciones han fallado: …` | Error en una revisión | Lee el error; restaura la copia de `backups/antes_de_migrar_*` ([5.4](#54-copia-automática-antes-de-migrar)) o la de `scripts/backup.sh` y corrige antes de repetir |
| `[ERROR] No se ha podido hacer la copia previa a las migraciones` | `pg_dump` falla o no hay permiso en `backups/` | Arréglalo, o con conocimiento de causa `MIGRATION_BACKUP_MODE=off` |
| `[AVISO] … no se encuentra pg_dump en el PATH` | Cliente de PostgreSQL no instalado | Instálalo o haz `./scripts/backup.sh` antes de migrar |
| `RLS_REQUIRED: aislamiento en la base (RLS) desarmado: … Conecta con APP_DB_USER` | La app conecta como dueño o superusuario en `staging`/`production` | Ejecuta `scripts/rol_de_aplicacion.py` (o el servicio `migrate`) y usa `APP_DB_USER` en `DATABASE_URL` |
| `Dual scheduler mode detected (APScheduler + Celery Beat)` | Los dos planificadores activos | `ENABLE_APSCHEDULER=0` con beat, o `ENABLE_CELERY_BEAT=0` sin él |
| `Rate limiter backend is not available. Redis is required in production` | Redis caído o `REDIS_URL` mal en producción | Levanta Redis y revisa `REDIS_URL`/`REDIS_PASSWORD` |
| `El backend no respondió…` / `El puerto 8000 sigue ocupado` (`setup dev`) | Puerto ocupado o error de Python | `lsof -i :8000` (Windows: `netstat -ano`), lee el log ([3.6](#36-logs-y-pid)); cambia `BACKEND_PORT` |
| `Celery worker no ha arrancado (¿Redis parado?)`, o tareas que no corren (SLA, buzón, avisos) | Redis parado | `setup status`; `docker compose logs worker beat`; `setup start` lo levanta |
| Worker de Celery falla en Windows | El pool por defecto no funciona en Windows | `--pool=solo` (lo pone `setup.bat`) |
| `external volume "contecflow_postgres_data" not found` | `docker compose` a mano en una máquina nueva | Usa `setup start`, que crea los volúmenes; o `docker volume create` con `contecflow_postgres_data`, `contecflow_s3_data` y `contecflow_uploads_data` |
| `define POSTGRES_PASSWORD` (u otra) al hacer `up` | `docker compose` a mano sin la variable en el `.env` | `setup start` la genera; o defínela en el `.env` |
| Grafana no arranca: `GRAFANA_ADMIN_PASSWORD vacia o 'admin'` | Contraseña de Grafana sin definir | `setup start` la genera; o defínela |
| `node-exporter/cAdvisor no arrancaron` | Algunas versiones de Docker Desktop no exponen lo que necesitan | El resto funciona; esos paneles quedan vacíos |
| `npm install falló` / `Vite no encontrado` / `Errores en JSX detectados` (`setup dev`) | Dependencias rotas o código inválido | `cd frontend && npm install --legacy-peer-deps`; borra `node_modules` si persiste; corrige lo que marque `validate.cjs` |
| Login con 403 `CSRF protection: origin not allowed` | El origen del navegador no está en `ALLOWED_ORIGINS` | Añádelo (p. ej. `http://localhost:8080` en Docker, el dominio público en producción) |
| La sesión no se mantiene por HTTP | En `staging`/`production` las cookies llevan `Secure` | Sirve por HTTPS, o usa `ENVIRONMENT=development` solo en local |
| Respuestas 429 | Limitador (`RATE_LIMIT_DEFAULT`, por defecto `200/minute`; el login tiene su propio límite por IP) | Espera o ajusta el límite; detrás de proxy, configura `TRUSTED_PROXY_CIDRS` para que no cuente a todos como la IP del proxy |
| No salen correos | Sin `SMTP_HOST` el envío se registra y no sale | Configura `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` ([9](#9-integraciones-y-pruebas-de-conexión)) |
| `ERROR: Sembrar los datos de demostración borra datos y ENVIRONMENT=…` (salida 2) | Semilla o `clean` fuera de desarrollo | Solo en desarrollo o pruebas; en producción ver [12.3](#123-primer-administrador) |
| `DEFAULT_USER_PASSWORD still has a placeholder value` | Marcador en `.env` | Pon una contraseña o ejecuta el setup |
| La siembra a mano en Windows falla con `UnicodeEncodeError` | Consola sin UTF-8 | `set PYTHONUTF8=1` antes de lanzarla (el setup ya lo hace) |
| No entra `admin` | Se usa la contraseña de los usuarios de ejemplo | La suya es `SUPERADMIN_PASSWORD` del `.env` ([3.9](#39-primer-acceso-y-usuarios-demo)) |

---

## 15. GRC: auditoría, retención, RGPD y cumplimiento

Casi todo está en **Configuración → Seguridad y GRC → GRC y segregación de funciones** (`/settings/grc`, capacidad
`org.administrar`, rol `admin`). Sus pestañas: Matriz de permisos, Segregación SoD, Violaciones, Flujos de
mitigación, Registro de auditoría, Explicar acceso, Informe de cumplimiento, Marcos y evidencias, y Retención.

| Para quién | Qué |
|---|---|
| Dirección (`admin`, `org.administrar`) | GRC, auditoría, retención y bloqueo legal, informe de cumplimiento |
| Dirección (`seguridad.administrar`) | Políticas de cuenta y campañas de recertificación |
| Responsables (`seguridad.recertificar`: admin, PM, jefe de equipo, RRHH) | Revisar los accesos que les tocan |
| Dirección (`cab.administrar`) | Solicitudes RGPD |
| Dirección (`gobierno.administrar`, `ia.administrar`) | Gobierno de IA |
| Superadmin | Baja de empresas, exportación completa, «entrar como» |

### 15.1 Registro de auditoría inmutable

- **Qué se audita.** `audit_log()` (`app/services/audit.py`) registra usuario, acción, recurso, valores anterior y
  nuevo, IP y navegador. Lo llaman los servicios en cada acción sensible: inicios de sesión (contraseña, OIDC y SAML,
  también los rechazados por SAML), cambios de contraseña y MFA, seguridad de cuentas (políticas, bloqueos,
  restablecimientos, dispositivos de confianza), ajustes y credenciales, usuarios y roles, usuarios del portal
  (alta, contraseña puesta por un gestor —nunca su valor—, archivar, restaurar y eliminar), «entrar como», RGPD,
  retención, bloqueos legales, BPM (diseño, versiones, publicación, instancias y cada paso), Mi cuaderno (altas,
  compartidos, exportaciones, papelera y acceso excepcional, nunca el texto), MCP (conexiones, escrituras,
  aprobaciones y lecturas de notas), Del ticket al PR, restablecimiento del admin desde el `.env`
  (`reset_to_admin_only.py --solo-admin`) y configuración movida a Configuración, entre otros. No es un *hook*
  global: cada sitio lo declara.
- **Encadenado y firmado.** Cada fila lleva `seq`, `prev_hash` y `entry_hash` (cadena HMAC por empresa,
  `app/db/cadena_auditoria.py`). La exportación se firma con Ed25519.
- **Solo añadir.** Triggers en PostgreSQL y SQLite (`app/db/auditoria_inmutable.py`, migración 199) niegan el
  `UPDATE` y el `DELETE` de `audit_logs`. Excepciones: `user_id` puede pasar a NULL al borrar un usuario (no entra
  en la huella), una fila antigua sin `seq` se puede encadenar una vez, y la purga de una empresa tras su
  cuarentena abre un permiso de purga dentro de la misma transacción.
- **Sin retención.** El registro no tiene tipo de retención: se conserva mientras exista la empresa (RGPD art.
  17.3.b y e) y la supresión RGPD no lo reescribe.

Dónde se consulta:

- **GRC → Registro de auditoría** y **Empresa: SSO, webhooks y OAuth → Auditoría** (`/settings/enterprise`).
- API: `GET /api/v1/enterprise/audit-log`, `…/audit-log/chain/verify` (verifica la cadena),
  `…/audit-log/chain/export` (exportación firmada, hasta `AUDIT_EXPORT_MAX_ROWS`, 100 000 filas) y
  `…/audit-log/chain/public-key` (clave pública para verificar la firma).
- Cambios de ajustes y credenciales: `GET /api/v1/settings/audit-log`.
- **Una sola bitácora de auditoría** (30-11-2026, migración 230, [docs/propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md)
  D-15): los cambios de ajustes y credenciales, los eventos GRC (permisos, SoD) y las acciones del chat del portal
  van a este mismo registro encadenado (`resource` `settings.*`, `grc` y `portal_conversation`); su histórico se
  importó como bloque marcado detrás de la cadena existente. Las pantallas y las rutas no cambian. Siguen aparte, con
  su motivo en la ficha, los registros de ejecución (cada decisión ABAC, cada evaluación de guardarraíl de IA), los
  registros de acceso con su propia cadena o de su módulo y los historiales de negocio.
- **Historiales de producto en la misma cadena** (01-12-2026, migración 256, D-15): el historial del ticket y de su
  SLA, de los elementos de la CMDB, de los activos y licencias de ALM, de los movimientos de tareas y de los niveles de
  competencia son entradas de `audit_logs` (sin duplicar lo que ya estaba: los cambios de estado, prioridad, agente y
  cola del ticket son su evento). Las pantallas de historial tienen la misma forma y ya no se pierden al borrar la
  ficha. Se quedan, con su motivo medido, las versiones de los formularios dinámicos (ahora auditadas), el control del
  escalado, el feed de actividad y las notas de versión.
- **Fusión de terceros auditada** (01-12-2026, migración 255, D-19): cada fabricante de ALM y cada empresa colaboradora
  o proveedor crítico de Certificaciones que pasó a la ficha única de tercero dejó su fila original en este registro
  (`MERGE` sobre `subcontractors`).

### 15.2 Retención y bloqueo legal

**Políticas de retención** (`app/services/retencion.py`), en **GRC → Retención**:

- Una política por empresa y tipo de registro: cuántos días se guarda. Nace apagada.
- La **vista previa** dice cuántos registros borraría hoy y cuántos salva un bloqueo, antes de activarla.
- Ninguna política puede bajar de `RETENTION_MIN_DAYS` (30).
- Tipos: los 57 de `TIPOS` en `app/db/bloqueo_legal.py` (medido el 24-11-2026, con la 211; entre ellos, del chat del portal,
  `portal_conversation_attachments`, `portal_conversation_message_versions` y `portal_conversation_calls`, y del
  chat en vivo de Soporte (migración 211) `sd_channel_attachments`, `sd_channel_message_versions` y `sd_channel_calls`,
  y de la grabación con consentimiento (migración 214) `portal_call_recording_consents`, `collaboration_recordings` y
  `collaboration_transcripts`, ver [docs/portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md)):
  - Trabajo y clientes: `tickets` (cerrados), `documents` (archivados), `client_contacts` (desactivados),
    `overtime_requests` (cerradas), `demand_requests` (cerrados), `public_form_submissions`, `meetings`,
    `bpmn_instances` (BPM), `pir_reviews`.
  - IA y comunicación: `ai_conversations`, `ai_usage_logs`, `ai_voice_commands`, `ai_client_chats`,
    `ai_action_logs`, `notifications`, `email_logs`, `sd_voice_sessions`, `sd_kb_gaps`.
  - Integraciones: `webhook_deliveries`, `jira_sync_logs`, `ticket_pr_runs` (Del ticket al PR).
  - BI: `bi_instantaneas_de_datos`, las copias de datos guardadas como JSON en `app_settings` (versiones de datasets,
    datos de conectores y, desde el 06-12-2026 con el PENDIENTE 25, el uso de Microsoft 365 por persona), desde su
    última escritura. Todos los bloques `bi.*` entran además en la copia (art. 15) y la supresión (art. 17), ver
    `app/services/bi_datos_personales.py`.
  - Personas: `absence_documents`, `expense_attachments`, `internal_satisfaction`,
    `internal_client_roles`, `internal_charges`.
  - Adjuntos y documentos de los módulos (01-12-2026, D-27, migración 257): `expense_attachments`,
    `notebook_attachments`, `portal_conversation_attachments`, `sd_channel_attachments` y `supplier_documents`
    conservan su clave (y los bloqueos y políticas guardados siguen valiendo), pero ahora alcanzan los documentos del
    gestor de su módulo; nuevos `collaboration_attachments` (adjuntos del chat interno) y `client_documents`
    (documentos del portal del cliente con su evidencia de firma). `documents` queda para los del gestor
    ([docs/DOCUMENTOS.md](DOCUMENTOS.md) §28).
  - Seguridad de cuentas: `user_sessions`, `security_events`, `security_detections`, `login_anomalies`,
    `password_history`, `trusted_devices`, `security_change_requests`, `access_review_campaigns`. Los accesos a
    documentos, el registro del chat y las consultas de externos ya no se retienen: son entradas de la auditoría
    común encadenada (evidencia; D-15, migración 243).
  - Mi cuaderno: `notebooks`, `notebook_pages`, `notebook_attachments`.
  - Proveedores y CMDB: `supplier_documents`, `supplier_access_grants`, `sw_config_snapshots`, `sw_findings`,
    `sw_risk_snapshots`, `sw_exploit_events`, `sw_risk_alert_log`.
- **No se retienen**, a propósito: el registro de auditoría y los datos financieros que la ley obliga a conservar.
- La tarea diaria `aplicar-retencion` (02:55) aplica las políticas activas y deja en la auditoría lo borrado por
  tipo. «Aplicar ahora» lo hace a mano.

**Bloqueo legal.** Lo que coincide con un bloqueo activo (un tipo o todos, más campo = valor; por ejemplo, el
cliente de un litigio) **no se borra ni por retención ni a mano**: un `before_flush` lo impide y el borrado manual
devuelve 409. Se crean y se levantan en la misma pestaña; quedan auditados.

**Otras purgas del worker** (ver [`docs/WORKER_TASKS.md`](WORKER_TASKS.md)): `purgar-empresas-caducadas`,
`purgar-cache-de-traducciones`
(`TRANSLATION_CACHE_RETENTION_DAYS`, 180) y `reuniones-retencion` (audio y transcripciones, respeta el bloqueo
legal). El chat de colaboración tiene su propia retención en **Administración del chat** (`/settings/chat-admin`).

### 15.3 RGPD

**Solicitudes de los interesados.** En **Empresa: SSO, webhooks y OAuth → RGPD** (`/settings/enterprise?tab=gdpr`,
capacidad `cab.administrar`):

| Tipo | Artículo | Qué hace al procesarla |
|---|---|---|
| Acceso | 15 | Copia de sus datos (con imputaciones y tickets), descargable en JSON |
| Rectificación | 16 | Deja constancia |
| Supresión | 17 | Ejecuta la supresión (abajo) |
| Portabilidad | 20 | La misma copia, descargable |
| Limitación | 18 | Deja vigente la limitación del tratamiento hasta que se levanta (abajo) |

- **Un solo registro (04-12-2026).** Las solicitudes de BI (`/api/v1/bi/gdpr/dsr`, por referencia de persona
  `subject_ref`) van al mismo registro `gdpr_requests`, con el mismo plazo, la misma lista y el mismo informe de
  cumplimiento (antes eran una lista aparte en ajustes que el informe contaba por separado; la migración 263 las
  traslada). La supresión de una persona de BI seudonimiza sus datos; la portabilidad pasa por la copia común.
- **Limitación (art. 18).** Al procesarla queda una limitación vigente (`rgpd_limitaciones`): el consentimiento de BI
  de esa persona sale como no dado y `restricted`. Se ven en la misma pestaña («Limitaciones vigentes») y se levantan
  con motivo (`GET /api/v1/cab/gdpr/restrictions`, `POST /api/v1/cab/gdpr/restrictions/{id}/lift`); levantarla dos
  veces da `limitacion_ya_levantada`. Todo queda en la auditoría común.
- La solicitud exige persona o correo, y la persona tiene que ser de la empresa.
- Plazo: `COMPLIANCE_GDPR_MAX_DAYS` (30). El informe de cumplimiento cuenta las vencidas.
- Se puede rechazar con motivo.
- La copia se guarda cifrada `COMPLIANCE_GDPR_EXPORT_TTL_DAYS` (30) tras completarse; después la borra el barrido
  diario.

**Autoservicio del interesado (04-12-2026).** La propia persona pide sus derechos y ve el estado, sin pasar por un
administrador (la tramitación sigue siendo de quien tenga `cab.administrar`; nada se aprueba solo):

- **Personas de la aplicación**: en el panel de perfil (nombre abajo a la izquierda) → pestaña **Seguridad** →
  «Mis datos personales (RGPD)». Pide acceso, portabilidad, rectificación (con texto de qué corregir), supresión o
  limitación, y ve cada solicitud con estado, fecha y plazo; si es de acceso o portabilidad y está completada,
  descarga la copia (la misma de la solicitud, cifrada y con caducidad). API: `GET/POST /api/v1/mis-datos-rgpd/solicitudes`
  y `GET /api/v1/mis-datos-rgpd/solicitudes/{id}/copia`.
- **Contactos del portal de clientes**: **Mi perfil → Mis datos personales (RGPD)**, en los 8 idiomas del portal.
  El interesado se identifica por su correo de sesión (`subject_email`; sin fila en `users`, sin solicitante).
  API: `/api/v1/portal/mis-datos-rgpd/solicitudes` (mismas tres rutas).
- Es el mismo registro (`gdpr_requests`) y el mismo plazo (`COMPLIANCE_GDPR_MAX_DAYS`) que el alta del administrador;
  el alta de una persona de la aplicación pasa por `create_gdpr_request`.
- Seguridad: el sujeto sale siempre de la sesión (nunca del cuerpo), cada persona solo ve y descarga lo suyo
  (404 en otro caso), todo dentro de su empresa; 5 altas por minuto; una solicitud abierta del mismo tipo impide
  duplicarla (409 `rgpd_solicitud_abierta`); la rectificación exige decir qué se corrige. El alta (`GDPR_REQUEST`)
  y la descarga (`EXPORT`) quedan en la auditoría común, marcadas `self_service`.
- Cada alta avisa a los administradores de la empresa (notificación con enlace a la pestaña RGPD), para que el plazo
  legal no corra sin que nadie lo sepa.
- Código: `app/services/rgpd_autoservicio.py`, `app/api/v1/endpoints/mis_datos_rgpd.py`; pantallas
  `frontend/src/components/security/MisDatosRgpdSection.tsx` y `frontend/src/pages/portal-client/PortalMisDatosRgpd.tsx`.

**Supresión** (`app/services/supresion_service.py`, un solo procedimiento):

1. La ficha del usuario se seudonimiza (HMAC con `SECRET_KEY`), se vacían sus datos de contacto, se desactiva y
   pierde la contraseña. Su `id` se queda: horas, gastos y facturas siguen cuadrando sin nadie identificable.
2. En las tablas de sus empresas, se borran las copias exactas de su correo (cualquier columna de texto) y de su
   nombre o usuario (solo columnas de identidad).
3. Se borran sus credenciales: sesiones, MFA, passkeys, tokens, claves de API, suscripciones push, historial de
   contraseñas y dispositivos de confianza.
4. Se borra del almacén analítico (`dim_user`); si no se puede, el informe lo dice.

Con un bloqueo legal activo sobre la persona, la supresión se rechaza (409) antes de tocar nada. El registro de
auditoría queda fuera a propósito.

**Otros puntos RGPD:**

- **Reuniones:** copia y supresión de una persona en el asistente de reuniones
  (`/meeting-assistant/gdpr/person`, auditadas).
- **BI:** consentimientos, máscaras de campos y solicitudes propias en Gobierno del dato (`/bi/gdpr/*`). Hay, por
  tanto, dos registros de solicitudes (el de Empresa y el de BI); el informe de cumplimiento cuenta los dos.
- **Portal de clientes:** no se ha encontrado una vía de autoservicio para que un cliente pida sus datos; las
  solicitudes se registran desde la pestaña RGPD. «Eliminar» un usuario del portal no es la supresión RGPD: sin
  historial lo borra y con historial lo archiva (conserva el historial); la supresión es una acción aparte para
  administradores ([29.2](MANUAL_FUNCIONAL.md#292-dar-acceso-a-un-cliente)).
- **Chat del portal** (24-11-2026): la copia de un usuario del portal incluye sus mensajes, el rastro de sus
  ediciones, sus adjuntos (metadatos y huella), reacciones y llamadas; la supresión deja «[ERASED]» en sus mensajes
  y borra versiones, adjuntos (con el fichero) y reacciones. Bajo bloqueo legal de un adjunto, 409 antes de tocar
  nada. Lo mismo para la pestaña «Chat» del portal (chat de colaboración: `portal_collaboration_chat`).
  24-11-2026 (migración 214): también sus consentimientos de grabación (`portal_call_recordings`); la supresión
  borra esos consentimientos y las grabaciones y transcripciones de las llamadas en que consintió, salvo bloqueo
  legal (409). Detalle en [docs/portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md).
- **BPM:** la copia y la supresión incluyen las variables de las instancias marcadas como dato personal.
- **Mi cuaderno:** la copia y la supresión incluyen los cuadernos; el acceso excepcional exige un bloqueo legal o
  una solicitud RGPD en curso, y queda auditado con el motivo ([19.4](MANUAL_FUNCIONAL.md#194-privacidad-baja-y-acceso-excepcional)).
- **MCP y Del ticket al PR:** de los argumentos y logs se guardan ids, estados y cifras, no texto libre; el log
  del contenedor de Del ticket al PR oculta los datos personales ([39](MANUAL_FUNCIONAL.md#39-mcp-agentes-de-código-externos),
  [40](MANUAL_FUNCIONAL.md#40-del-ticket-al-pr)).
- **Copias antes de migrar y copias locales** (`backups/`, también las de `setup backup`): contienen datos
  personales y quedan fuera de la supresión hasta que se borran. Bórralas cuando la versión nueva esté validada (ver [§10](#10-copias-de-seguridad-y-restauración)).

### 15.4 Informe de cumplimiento

**GRC → Informe de cumplimiento** (`GET /api/v1/grc/compliance-report`, firmado y exportable). Mide el sistema, no
declara: cobertura MFA (`COMPLIANCE_MFA_MIN_COVERAGE_PCT`, 100 %), fuerza de la política de contraseñas
(`COMPLIANCE_MIN_PASSWORD_LENGTH`, 12), contraseñas caducadas, cuentas bloqueadas, cuentas sin acceso en
`COMPLIANCE_STALE_ACCOUNT_DAYS` (90), cuentas privilegiadas y su MFA, límites de sesión, restricciones de acceso,
recertificación reciente, uso del bypass de superadmin, inmutabilidad del registro de auditoría, solicitudes RGPD
y estado de la cadena.

**GRC → Marcos y evidencias** (`/api/v1/governance/compliance/*`): controles de ISO 27001:2022 y SOC 2, evidencias
por control (con huella SHA-256 del fichero) y estado de cada control. Un control que el informe mide en
«atención» no pasa por tener evidencias.

**GRC → Explicar acceso** (`GET /api/v1/grc/access-explainer`): dado un usuario y un permiso (`permission`, de
`/access-explainer/permissions`; con `project_id`, también en ese proyecto), dice si puede y qué capa lo decide. Sigue
aceptando `method` y `path` para una operación concreta de la API. La pantalla enseña cada permiso por su nombre en el
idioma de quien mira (`permiso.*`).

### 15.5 Recertificación de accesos

1. El administrador abre una campaña en **Seguridad de cuentas** (`seguridad.administrar`).
2. Por cada usuario activo se crea un elemento con la foto de su acceso (rol, rol personalizado, capacidades, MFA,
   último acceso), asignado a su responsable (`manager_id`; si no tiene, a quien abre la campaña).
3. El responsable lo revisa en **Configuración → Seguridad y GRC → Recertificación de accesos**
   (`/settings/recertificacion`) y decide «mantener», «revocar» o «modificar» con un comentario obligatorio, que es
   la evidencia.
4. Al cerrar la campaña, los «revocar» desactivan la cuenta si el administrador lo pide.
5. Se exporta en CSV o JSON.

El informe de cumplimiento marca la recertificación como vencida si la última campaña cerrada tiene más de
`ACCESS_REVIEW_INTERVAL_DAYS` (90) días.

### 15.6 Segregación de funciones

Matriz de permisos, reglas SoD, violaciones y flujos de mitigación en `/settings/grc`; ver [§8.7](#87-segregación-de-funciones). En BPM, además, `BPMN_SEGREGACION_DE_FUNCIONES` (por empresa) impide que quien diseña o publica una versión apruebe en sus instancias ([34](MANUAL_FUNCIONAL.md#34-bpm-procesos)).

### 15.7 Actividad y gobierno de IA

- **Gobierno de IA por módulo** (`/settings/ai-governance`): qué módulos de IA están activos en la empresa, su uso y
  la auditoría de llamadas (`/governance/config`, `/governance/stats`, `/governance/logs`).
- **Políticas de datos personales para IA** (`/ai-governance/*`): detección y bloqueo de PII en las peticiones y
  respuestas, con su registro.
- **Registro de acciones de IA** (`ai_action_logs`): lo que ejecutan el asistente, el agente y el MCP, con su tipo de
  retención.

Detalle en [§38](MANUAL_FUNCIONAL.md#38-inteligencia-artificial).

### 15.8 Privilegios mínimos

- Cada sección de Configuración pide la capacidad que coincide con la guarda del backend: quien no puede guardar
  no ve el formulario.
- Ocultar una pestaña del menú no quita permisos; cerrar un módulo en un rol personalizado sí (403).
- Las credenciales de plataforma de la CMDB (`CMDB_DISCOVERY_ALLOW_PLATFORM_CREDENTIALS`) son opción del operador,
  no del administrador de empresa.
- El worker solo ejecuta una lista blanca de funciones en segundo plano.
- Las credenciales delegadas no gestionan credenciales ([§8.4](#84-claves-de-api-y-tokens-de-desarrollador)).
- Las métricas no llevan datos personales (etiqueta `empresa` = slug o id).

### 15.9 Certificaciones y cumplimiento continuo

**Para quién:** dirección, responsables de seguridad y cumplimiento, PM y jefes de equipo (ver, gestionar,
auditar; la configuración y el RGPD de auditores, dirección). Menú **Cumplimiento › Certificaciones**
(`/certificaciones`). Manual técnico: [docs/CERTIFICACIONES.md](CERTIFICACIONES.md); contenido:
[docs/CERTIFICACIONES_CONTENIDO.md](CERTIFICACIONES_CONTENIDO.md).

Un punto de control, como Licencias, para implantar y mantener ISO 27001, TISAX (AL2/AL3 y prototipos), NIS2,
SOX, J-SOX e IEC 62443 (y SOC 2, que viene del GRC) **sin repetir trabajo**: una biblioteca única de controles en
la que un control implantado una vez cuenta para todas las normas que lo exigen.

Paso a paso:

1. **Programa desde plantilla** (pestaña Programas › «Generar desde plantilla»): elige la plantilla (una por norma
   o el programa integrado), rellena el alcance (sedes, planta OT, dónde cotiza, nivel TISAX, protección de
   prototipos, SL objetivo, entidad NIS2, producto propio), responsable y patrocinador de la dirección. Se crean el
   programa, un **proyecto** con fases y tareas RACI (solo lo que aplica; el plan lo calcula el planificador), la
   **declaración de aplicabilidad** y las **políticas, procedimientos y registros** en Documentos con aprobación.
2. **Declaración de aplicabilidad** (pestaña Aplicabilidad): por control, si aplica (excluir exige justificación),
   estado de implantación, responsable, tareas, evidencias y pruebas. Si una sede es distinta, crea su fila.
3. **Implantar y probar**: al cerrar las tareas enlazadas se aporta su evidencia. Las pruebas de diseño y de
   eficacia operativa (población, muestra, resultado) y la eficacia las registra **otra persona**: quien implantó no
   puede (segregación de funciones).
4. **Cumplimiento continuo** (botón «Medir» o cada noche): lo que la plataforma mide (MFA, contraseñas, registro de
   auditoría, SoD, recertificación, proveedores, CMDB, vulnerabilidades, CAB, incidentes, retención, copias) se
   marca solo en verde o rojo y deja su evidencia firmada con huella.
5. **Matriz** (pestaña Matriz): control × norma × sede × estado (cumple, en curso, pendiente, no cumple, caducado,
   no aplica) con totales por norma.
6. **Evidencias**: sobre Documentos (versiones, aprobación, permisos, retención y bloqueo legal). Una evidencia no
   aprobada o caducada no cuenta; antes de caducar llega un aviso.
7. **Auditorías, hallazgos y CAPA**: planifica auditorías (internas, fase 1 y 2, seguimiento, renovación, cliente,
   regulatoria), registra hallazgos y sus acciones correctivas, que nacen como **tareas**. Quien hizo la acción no
   verifica su eficacia; quien corrigió el hallazgo no lo cierra.
8. **Auditores y empresas colaboradoras**: fichas con cualificación, independencia, conflictos y NDA. «Conceder
   acceso» da al auditor un **enlace temporal de solo lectura** a un programa (`/auditor/…`, se muestra una vez); todo
   lo que consulta queda registrado y se puede revocar. También puede descargar el **paquete firmado**.
9. **Certificados**: número, entidad, alcance, validez, ENX en TISAX; el ciclo (seguimiento año 1 y 2, renovación)
   se calcula y avisa como las licencias.
10. **NIS2**: desde un ticket del Service Desk, el incidente notificable muestra sus relojes (24 h, 72 h, 1 mes),
    propone el texto para la autoridad y registra cada comunicación.
11. **Panel y paquete del auditor**: avance por norma, carencias, hallazgos, CAPA vencidas, certificados por
    vencer, cobertura de evidencias; «Paquete del auditor» descarga todo firmado (Ed25519).
12. **contecflow como proveedor** (Programas › «contecflow como proveedor»): crea o completa nuestro propio
    programa (ISO 27001, TISAX AL2/AL3, NIS2, IEC 62443-4-1 y SOC 1 tipo II con objetivos de control propios), con
    la declaración de aplicabilidad inicial justificada, la evidencia automática de lo que el producto ya cubre
    (enlace al código o al documento con su huella) y una tarea por carencia pendiente. Se puede repetir: no
    duplica. Las versiones del producto aportan su manifiesto y SBOM (§12.5).

Configuración › Seguridad y GRC › **Certificaciones**: días de aviso, caducidad de evidencias, exigir aprobación,
duración máxima del acceso de auditores, autoridad y plazos NIS2, proyecto de las CAPA. La biblioteca (pestaña
Biblioteca) permite a la dirección importar el **texto oficial con licencia** de su empresa y corregir
identificadores sin perder los enlaces. Desde el 30-11-2026 la **Biblioteca es editable** (dirección,
`certificaciones.administrar`): «Nuevo marco» para normas propias de la empresa (se borran solo si nunca se usaron),
editar y desactivar los marcos de la plataforma (nunca se borran; lo editado ya no lo pisa la puesta al día),
«Nuevo control», editar y desactivar controles y añadir, editar o quitar sus correspondencias con cada marco y
nivel. Cada fila dice si es de la plataforma o propia, si se editó y si está desactivada; lo desactivado no se ofrece
en altas nuevas ni en «generar desde norma» de Auditorías (docs/CERTIFICACIONES.md §3.1.1). GRC: todo queda en la auditoría; retención y bloqueo legal de evidencias,
auditorías, programas, incidentes y auditores; RGPD de auditores externos. Procesos BPM: «Programa de
certificación», «Auditoría, hallazgo y acción correctiva», «Incidente notificable NIS2» y «Versión del producto».
Exportación del registro de auditoría a un SIEM: `GET /api/v1/enterprise/audit-log/siem?formato=ecs|cef`
(administración de la empresa; incremental por `seq`).

### 15.10 Auditorías de todo tipo

**Estado (30-11-2026):** fases F0 a F7 hechas y probado en la prueba general del 01-12-2026. F0: datos, migración `225_auditorias`, semillas,
capacidades, GRC y BPM base. F1: **formularios de auditoría** (`/auditorias/formularios`). F2: menú **Auditorías**
con la bandeja, la ejecución en la web, hallazgos y acciones, el informe PDF y el panel. F3: **planificación**
(programas y planes recurrentes, calendario, cumplimiento), **LPA** y **escalado**. F4: **auditorías en el móvil
sin conexión** (PWA instalable, copia cifrada en el dispositivo, sincronización al volver la red). F5: **externos que
ejecutan** (auditor externo por enlace) y **autoevaluaciones** de proveedores y clientes en sus portales. Las de Certificaciones se
siguen gestionando allí (y salen ya en la bandeja) hasta F6. Manual técnico: [docs/AUDITORIAS.md](AUDITORIAS.md); propuesta y decisiones:
[docs/propuestas/AUDITORIAS.md](propuestas/AUDITORIAS.md).

Qué cambia ya:

- **Externos y portales (F5)**: en Auditorías › **Externos y portales** se asigna un formulario publicado a
  proveedores o clientes (lo responden en su portal, con evidencias y firma; sus contactos reciben aviso y correo en
  su idioma) y se da a un **auditor externo** un enlace personal para hacer UNA auditoría: con plazo, revocable, con
  código por correo si la empresa lo pide (intentos limitados) y con el registro de todo lo que consulta y hace. Fuera
  se usa la misma pantalla y la misma nota que dentro y nadie de fuera ve otras auditorías ni otras empresas; la
  empresa lo revisa como cualquier auditoría. La autoevaluación de un proveedor puede pasar a su **evaluación de
  riesgo** de Proveedores (propuesta desde las preguntas, la confirma una persona). Detalle:
  [docs/AUDITORIAS.md](AUDITORIAS.md) §14.
- **Auditorías en el móvil sin conexión (F4)**: en Auditorías › **Sin conexión** se instala la aplicación (PWA) y se
  descargan las auditorías asignadas de los próximos días; en `/auditorias/:id/movil` se hacen con o sin red, una
  pregunta por pantalla, botones grandes, fotos con la cámara (sin metadatos), firma y, solo si el tipo la exige y la
  empresa la permite, ubicación. Todo se guarda **cifrado** en el dispositivo y se sube solo al volver la red (el
  servidor vuelve a calcular la nota). Si otra persona la tomó entretanto, lo hecho se guarda como **copia** para
  aplicarla o descartarla: no se pierde nada. La copia caduca (días por empresa) y se borra al cerrar sesión o
  cambiar de empresa (lo pendiente se conserva si se sale sin red). Configuración de la empresa en la misma pestaña
  (`auditorias.administrar`). Detalle: [docs/AUDITORIAS.md](AUDITORIAS.md) §13.
- **Un solo sitio para todas las auditorías.** Las auditorías, hallazgos, acciones correctivas y accesos de
  auditores de Certificaciones pasaron al módulo Auditorías con los **mismos identificadores y códigos**; la
  pestaña Auditorías de Certificaciones y el enlace del auditor funcionan igual. Los códigos `AUD-` y `HAL-` son
  únicos en la empresa para todos los tipos de auditoría.
- **Tipos de auditoría por empresa**: 5S, LPA, Gemba, calidad, medio ambiente, seguridad y salud, proveedor,
  cliente, inspección, autoevaluación, sistema, proceso, producto, seguridad de la información, regulatoria y los 7
  de certificación, sembrados en es/en/zh y editables. La ubicación (GPS) está apagada en todos (se activa por tipo).
- **Biblioteca de plantillas** sembrada (5S, LPA genérica con banco de preguntas, ISO 9001 interna, ISO 14001,
  ISO 45001, Gemba, proveedor, inspección de seguridad), cada una con su versión publicada y congelada.
- **Permisos nuevos**: `auditorias.ver`, `auditorias.ejecutar`, `auditorias.gestionar`, `auditorias.plantillas` y
  `auditorias.administrar` (§42).
- **GRC**: retención y bloqueo legal de auditorías, evidencias (fotos, firmas, ubicación) y consultas de externos;
  la copia RGPD incluye los papeles de la persona en auditorías y la supresión quita su ubicación.
- **BPM**: «Ciclo de una auditoría» y «Hallazgo, no conformidad y acción».

Formularios de auditoría (F1, `/auditorias/formularios`; ver `auditorias.ver`, editar `auditorias.plantillas`):

- **Biblioteca**: las plantillas de la empresa y las sembradas, con buscador y filtros. **Nueva**, **Duplicar**,
  **Exportar JSON** e **Importar** (el mismo formato que las semillas), **Retirar**/**Reactivar**, y **Borrar** solo si
  nunca se publicó.
- **Constructor**: secciones y preguntas de 17 tipos (OK/NOK/N/A, Sí/No/N/A, escala, una o varias opciones con
  puntos, número con unidad y tolerancias, textos, fecha, foto, adjunto, firma, ubicación, código, persona,
  muestreo e instrucción), con peso, obligatoria, **crítica** (si falla, semáforo rojo), N/A, evidencia exigida (y
  «solo si falla»), clasificación del hallazgo, control común, niveles LPA y **lógica** «se ve si…» / «además
  obligatoria si…». Los textos se escriben por idioma (es/en/zh).
- **Vista previa**: se rellena como lo haría el auditor y da al momento nota, semáforo, lo que falta y los
  hallazgos propuestos; «Comprobar en el servidor» confirma que el servidor calcula lo mismo.
- **Versiones**: el borrador se **publica** (queda congelado con su huella y pasa a ser el vigente); para cambiarlo
  se abre una **nueva versión** y se **comparan**. Si la empresa lo pide, quien diseña no publica.
- **Generar desde norma**: un borrador con una pregunta por control de una norma de Certificaciones, por dominios
  (sin IA; nada sale de la aplicación).
- **Traducir**: rellena los textos que faltan en inglés y chino desde el castellano con el catálogo de
  Certificaciones y, si se marca y la empresa lo tiene activo, con su servicio de traducción. Lo revisa una persona
  antes de publicar.
- **Bancos de preguntas** (pestaña): conjuntos de preguntas para las LPA o para insertar en un formulario.
- **Imagen del estándar** (F2): se sube desde la pregunta (cómo debe estar) y la ve el auditor; **etiquetas de
  riesgo** editables.

Auditorías (F2, menú **Auditorías** › `/auditorias`; ver `auditorias.ver`, hacer `auditorias.ejecutar`, gestionar
`auditorias.gestionar`; manual técnico en [docs/AUDITORIAS.md](AUDITORIAS.md) §11):

- **Mi bandeja**: todo lo pendiente de cada uno, de Auditorías y de Certificaciones en un solo sitio: auditorías por
  hacer, firmar o revisar, hallazgos por corregir o cerrar, acciones por hacer y eficacias por verificar.
- **Nueva auditoría**: tipo, formulario publicado, ámbito, auditor, auditado y fechas. Si el tipo exige
  independencia, el auditor no puede ser el responsable de lo auditado.
- **Hacer la auditoría** (`/auditorias/<id>`): «Empezar» (un auditor a la vez), responder con nota, semáforo y lo
  que falta al momento (el servidor lo vuelve a calcular), fotos con la cámara del móvil, vídeo y adjuntos (se
  guardan en Documentos, clasificados), firma en pantalla del auditor y del auditado, y «Enviar». Después, cambiar
  una respuesta pide motivo.
- **Revisar y cerrar**: otra persona revisa (cada respuesta que falla propone un hallazgo) y cierra con conclusión;
  nunca favorable con una no conformidad mayor abierta. **Informe PDF** con la marca de la empresa.
- **Hallazgos y acciones**: contención, correctiva, preventiva o de mejora, con análisis de causa (simple, 5
  porqués, Ishikawa u 8D); cada acción es una **tarea**; la eficacia se verifica pasado el plazo y por otra persona;
  un hallazgo puede ir a un **riesgo** del proyecto o a una **lección aprendida**.
- **Panel** (`auditorias.gestionar`): estados, semáforos, nota media, vencidas, hallazgos abiertos, acciones y
  eficacia.
- **Segregación de funciones**: quien hace la auditoría no la revisa ni la cierra (si el tipo lo exige), quien
  corrige no cierra y quien hace la acción no la verifica; las reglas salen en GRC › SoD y cada intento queda
  registrado.
- **BPM**: «Publicación de una plantilla de formulario». Detalle técnico: [docs/AUDITORIAS.md](AUDITORIAS.md) §10.

Planificación, LPA y escalado (F3, pestañas de **Auditorías**; manual técnico en [docs/AUDITORIAS.md](AUDITORIAS.md)
§12; migración `231_auditorias_f3`):

- **Planificación** › **Programas**: programa anual (objetivos, riesgos, alcance, responsable) que se **aprueba**
  (`borrador → aprobado → en curso → cerrado`); mientras está en borrador sus planes no generan nada.
- **Planificación** › **Planes**: tipo, formulario, ámbitos del árbol (sede › planta › área › línea › puesto),
  **recurrencia** (diaria, semanal con días, mensual, anual, cada N… o la regla RRULE escrita; «Ver fechas» enseña
  las próximas), ventana para hacerla, aviso previo y antelación en días, auditores y **asignación** (fija, rotación,
  al azar o por carga). Nunca se asigna a quien está de ausencia aprobada ni, si el tipo exige independencia, al
  responsable del ámbito. Las auditorías se generan solas cada día (o con «Generar ahora») y nunca se duplican.
- **Planificación** › **Calendario** (rejilla común persona × día, con las previstas aún sin generar) y
  **Cumplimiento** (a tiempo, tarde, vencidas y pendientes por plan, programa, tipo o nivel LPA).
- **LPA**: niveles de la empresa (rol, frecuencia, a qué nivel escalan; los edita `auditorias.administrar`), planes
  con **banco de preguntas**: cada auditoría lleva N preguntas del banco al azar o rotando, y **cobertura por capa**
  (cumplimiento, ámbitos cubiertos, % de NOK y NOK repetidos).
- **Escalado** (`auditorias.gestionar`): reglas de la empresa (auditoría vencida, acción vencida, NC mayor, nota
  roja; tras N horas; al responsable, al auditado, al nivel superior, a un rol o a una persona; proceso BPM
  opcional), registro de escalados (se resuelven solos al hacerse o cerrarse, o a mano) e interruptores del
  planificador y del escalado. Los avisos llegan por la campana común.
- **GRC**: todo queda en la auditoría encadenada (también lo que hace el planificador, como «sistema»); retención y
  bloqueo legal del registro de escalados; la copia RGPD incluye los escalados recibidos, planes y programas.
- **BPM**: «Programa anual de auditorías y planes recurrentes», «Auditoría por capas (LPA)» y «Escalado de auditorías».

Analítica, Certificaciones y restos (F6; manual técnico en [docs/AUDITORIAS.md](AUDITORIAS.md) §15; migración
`239_auditorias_f6`, solo vistas):

- **Panel con cifras del catálogo**: las teselas de la pestaña Panel (auditorías, nota media, % en rojo, vencidas,
  cumplimiento del plan y NC repetidas del año, hallazgos abiertos, acciones abiertas y vencidas, eficacia, escalados
  sin resolver) son métricas del motor analítico: las mismas cifras en BI, «Preguntar a los datos» y **Nexus**
  («¿cuál es la nota media por tipo este trimestre?», «¿cuántas NC mayores hay abiertas por ámbito?»). Llegan en
  borrador: un administrador las certifica en Analítica › Catálogo (hasta entonces la tesela enseña el dato del panel
  y lo dice). Solo con `auditorias.gestionar`.
- **Certificaciones** usa ya las rutas de Auditorías para sus auditorías, hallazgos y acciones (mismas reglas); las
  rutas antiguas siguen respondiendo para integraciones pero están marcadas obsoletas
  ([docs/integraciones/RUTAS_OBSOLETAS.md](integraciones/RUTAS_OBSOLETAS.md)).
- **Evidencia automática**: el informe de cumplimiento y Certificaciones miden solos «programa de auditoría interna
  ejecutado», «acciones correctivas cerradas a tiempo» y «LPA al día».
- **Programa**: quien lo propone no lo aprueba (se puede apagar desactivando la regla en GRC › SoD).
- **Calendario por semana** y **reprogramar arrastrando** una auditoría planificada a otro día (o con «Reprogramar» en
  la lista del día; la ventana se mueve igual).
- **Externos**: ven la imagen del estándar de cada pregunta; el enlace del auditor externo se puede conceder para un
  **plan** entero.

Un solo motor de formularios para toda la herramienta y la IA (F7, cierre del módulo; manual técnico en
[docs/AUDITORIAS.md](AUDITORIAS.md) §16; migraciones `241_formularios_comunes` y `242_formularios_comunes_datos`,
que copian los datos con los mismos ids, los comprueban fila a fila y solo entonces retiran lo antiguo):

- **Evaluaciones de desempeño, PIR, actas de ALM, formularios públicos y campos dinámicos del Service Desk** guardan
  su cuestionario y sus respuestas en el motor de formularios de Auditorías (versiones congeladas, la misma
  evaluación). Las pantallas y las rutas son las de siempre; se rellenan con la misma pieza que las auditorías. Al
  activar un ciclo de evaluación, su cuestionario queda congelado. Los **formularios públicos** pueden llevar ya
  **campos adicionales** (texto, lista, número, fecha, sí/no, con condiciones) que se comprueban al enviar. Los
  campos dinámicos del ticket entienden todas las condiciones (no solo «es» y «está en»).
- **Cierre (01-12-2026)**: el checklist de las **actas de ALM** se rellena con la misma pieza (cada elemento «OK / no
  OK» y un comentario; también al registrar la recepción de una devolución); las **plantillas de PIR** y los
  **cuestionarios de los ciclos de evaluación** se editan con el constructor común, con el texto en cada idioma y el
  botón **Traducir** (propuesta del traductor del motor; también en los campos de los formularios públicos). Las
  listas de evaluaciones cargan respuestas y notas en bloque. Detalle: [docs/AUDITORIAS.md](AUDITORIAS.md) §16.8.
- **IA en auditorías** (opcional; se activa en Auditorías › Escalado): proponer preguntas desde una norma o un texto
  en el constructor, y resumen y hallazgos con causa raíz y acción al revisar. Siempre es una propuesta: no se guarda
  nada hasta que una persona lo añade o lo crea. Va por el Hub de IA (función «Auditorías»: proveedor, límites, uso y
  coste); lo que pase del tope de clasificación de la empresa solo va a una IA local y, sin ella, no sale.

---

### 15.11 Todo módulo con su proceso BPM y su GRC (vigilantes)

Regla del producto (30-11-2026): ningún módulo o flujo, nuevo o antiguo, sin su proceso en el BPM, su GRC y su
documentación. Inventario medido y arreglos: [docs/INVENTARIO_GRC_BPM.md](INVENTARIO_GRC_BPM.md);
regla técnica: [docs/BPM.md](BPM.md) §13.

- **Módulo → proceso**: `app/core/procesos_de_modulo.py` enlaza cada módulo de la API (primer segmento bajo
  `/api/v1`, el de la matriz GRC) y cada grupo de capacidades con sus procesos del catálogo o sus flujos
  configurables; lo que no es proceso de negocio va en una lista blanca con motivo.
- **Auditoría común de las escrituras**: si una petición confirma cambios y ningún servicio los audita, queda una
  entrada `API_WRITE` en la cadena de la empresa (`app/core/auditoria_de_escrituras.py`).
- **Copia RGPD completa**: la copia de acceso y portabilidad añade `other_records`, todas las tablas con datos de la
  persona en la empresa, sin secretos (`app/services/rgpd_cobertura.py`).
- **Retención**: cada función que purga declara el tipo de bloqueo legal que respeta (`RETENCIONES` en
  `app/db/bloqueo_legal.py`); nuevos tipos bloqueables: mensajes del chat interno y accesos del superadmin.
- **Vigilantes** (`tests/test_vigilantes_grc_bpm_2026_11_30.py`): fallan con un módulo sin proceso, una tabla con
  datos personales fuera de la copia RGPD, una purga sin su tipo de bloqueo legal o sin la auditoría común.

## 16. Desarrollo

### 16.1 Backend por capas

`endpoints (app/api/v1/endpoints) → servicios (app/services) → modelos (app/models)`, con esquemas Pydantic en `app/schemas` y lo transversal en `app/core` y `app/db`. Reglas comprobadas por tests de arquitectura (`tests/test_auditoria_2026_11_arquitectura_c1.py`…`c4.py`, `tests/test_sin_commits_en_la_api.py`, `tests/test_auditoria_2026_11_capas_y_stripe.py`):

- Los servicios no conocen HTTP: lanzan `ErrorDeDominio` (`app/core/errores.py`) y devuelven datos; la API monta la respuesta.
- La API no hace `commit()`: solo los servicios.
- `app/services`, `app/core` y `app/db` no importan `app.main`, `app.api` ni `app.worker`; las tareas se encolan por nombre (`app/core/segundo_plano.py`).
- Los modelos no importan servicios; sin ciclos de import ni `except Exception` silenciosos.
- Un solo emisor de correo (`notification_service`).
- Las tareas de Celery son envoltorios finos que declaran su contexto de empresa (por organización, por sujeto, por fila o global) en `app/worker.py`.
- Los routers se agrupan en `app/api/v1/routers/` (`core`, `delivery`, `ai_domain`, `platform`, `framework` y los de autenticación).

### 16.2 Frontend

- React + TypeScript + Vite en `frontend/src`: rutas en `App.tsx`, páginas en `pages/`, cliente de API en `services/api/`, permisos de rutas y menú en `permisos/navegacion.tsx`.
- Kit de componentes en `components/ui` (`Modal`, `Drawer`, `DataTable`, `Pagination`, `DateInput`, `Input`, `Select`…): úsalo en vez de crear equivalentes. Reglas: `frontend/src/components/ui/DESIGN_SYSTEM.md` y `docs/GUIA_DE_DISENO.md`.
- **Nunca ids a la vista** (regla permanente, 30-11-2026): ninguna pantalla, aviso, correo, error, exportación, nombre de descarga ni respuesta de la IA muestra UUID, ids internos, campos `*_id` ni nombres técnicos; siempre «código · nombre», el nombre de la persona o un seudónimo. Servidor: `app/services/etiquetas_legibles.py` (campos `*_label` junto al id); pantalla: `src/lib/legible.ts` y el diccionario `legible`; IA: `app/services/ai_provider_service/sin_identificadores.py`. Vigilantes: `frontend/src/__tests__/sinIdsALaVista.test.ts` y `tests/test_sin_ids_a_la_vista.py`. Detalle en `docs/GUIA_DE_DISENO.md` §10. Tampoco códigos de enumeración en crudo (estados, prioridades, tipos, acciones: `etiquetaDeCodigo`, vigilante `sinEnumeracionesEnCrudo.test.ts`), ni ids para elegir a una persona (`UserSelect`), ni cabeceras técnicas o claves internas en las exportaciones.
- Sin `confirm`/`alert` nativos, sin `fetch` fuera de `services/api`, sin colores hex (tokens CSS), `style` solo con propiedades personalizadas. ESLint lo vigila.
- **i18n obligatorio en es, en y zh** (`frontend/src/i18n/langs/es.mjs`, `en.mjs`, `zh.mjs`): todo texto visible va por clave con `t()`. Los gates de `ci_local.sh` impiden bajar la cobertura, añadir literales fuera de `t()`, claves sin definir, duplicadas o variables `{x}` incoherentes entre idiomas.
- Las pantallas preguntan por **capacidades** (`usePermiso('x')`), no por roles ([42](MANUAL_FUNCIONAL.md#42-roles-y-capacidades)).

### 16.3 Convenciones

- **Errores con código traducible**: en la API, `error_http(status, codigo, **params)` de `app/core/codigos_de_error.py`; en servicios, `ErrorDeDominio(..., code=...)`. La respuesta lleva `detail`, `code` y `params` y la interfaz pinta el texto en el idioma del usuario. `scripts/errores_sin_codigo.py` cuenta los que aún salen sin código.
- **Textos por clave** en frontend; nada de literales visibles.
- **Textos del servidor por clave** (30-11-2026): lo que la API devuelve a una persona sale de `app/services/textos_de_salida*.py` con `texto(clave)` (idioma de la petición, `X-Idioma`) o `texto_para(db, clave, user_id=...)` (idioma del destinatario); nunca una frase fija en castellano. Vigilante: `tests/test_textos_de_salida_sin_frases_fijas.py` ([GUIA_DE_DISENO §10.2](GUIA_DE_DISENO.md)).
- **Configuración solo desde `Settings`**: no leas `os.environ` fuera de `app/core/config.py` y sus grupos (`tests/test_auditoria_2026_11_config_2.py` mantiene la lista blanca de excepciones).
- Sesiones fuera de una petición (scripts, tareas): declara el contexto con `declarar_sistema(db, "motivo")` o `fijar_contexto(db, org, "motivo")`; sin contexto fallan (`TENANT_SESION_SIN_CONTEXTO=cerrar`).
- Llamadas salientes a URLs configurables con `abrir()` o `cliente_httpx()` de `app/core/outbound_url.py`.
- **Respuestas y paginación** (PENDIENTE 149, 22-12-2026): toda ruta nueva declara `response_model`; si devuelve dicts de un serializador, con un esquema que herede de `Salida` (`app/schemas/salida.py`; dentro del sobre `APIResponse`/`APIListResponse`) o `SalidaSuelta` (sin sobre): declara los campos que siempre vienen, deja pasar el resto y no cambia el JSON. Una sola forma de paginar: `page`/`page_size` con `pagina: Paginacion = Depends(paginacion)`, `paginar(query, pagina)` en el servicio y `lista_paginada(response, pagina)` en la ruta (sobre `APIListResponse` con `items` y `meta.total/page/page_size/has_more`, cabeceras `X-Total-Count`, `X-Page`, `X-Page-Size`). `limit` solo vale para «las N primeras» de un desplegable. Para pasar una ruta antigua con `skip`/`offset`/`limit`/`per_page` sin romper a sus clientes, `Depends(paginacion_compatible)`. Vigilante: `tests/test_response_model_149.py`.
- Cada cambio: auditoría, RGPD, retención y privilegios revisados ([15](#15-grc-auditoría-retención-rgpd-y-cumplimiento)).

### 16.4 Añadir un endpoint, un servicio, una migración, un ajuste o una capacidad

1. **Servicio**: función en `app/services/<dominio>` que recibe la sesión, valida, lanza `ErrorDeDominio` con código y hace `commit()`.
2. **Endpoint**: en `app/api/v1/endpoints/`, registrado en su router de `app/api/v1/routers/`; protege con la capacidad correspondiente; errores con `error_http`; sin lógica de negocio ni `commit()`.
3. **Modelo y migración**: modelo en `app/models/` (y en `app/models/__init__`), migración nueva numerada siguiendo `alembic/NAMING_CONVENTION.md` y colgando de la cabeza actual. Comprueba que hay una sola cabeza (`python -m alembic heads`). Nunca `create_all` en arranque ni despliegue.
4. **Ajuste**: variable en `Settings` (`app/core/config.py` o un mixin de `app/core/config_groups/`), con defecto y descripción; si es editable en caliente, entrada en `app/services/settings_service/_catalogo.py`. Añádelo a `.env.example` o a una familia declarada fuera (`tests/test_env_example_sincronizado.py`) y a `docs/REFERENCIA_DE_AJUSTES.md`.
5. **Capacidad**: en `app/core/capacidades.py`, con sus roles base y una `sonda` (una llamada real de esa pantalla); `tests/test_capacidades.py` comprueba que quien la tiene no recibe 403.
6. **Pantalla**: ruta en `App.tsx`, entrada de menú en `permisos/navegacion.tsx`, textos en es/en/zh.
7. **Tarea programada**: función en `app/worker.py` con su forma de contexto y entrada en `beat_schedule`; documéntala en `docs/WORKER_TASKS.md`.

### 16.5 Pruebas

| Qué | Cómo |
|---|---|
| Backend (pytest) | `python -m pytest tests/ -n auto --tb=short` (`make test`); un módulo: `make test-module M=test_okrs`; marcadores `slow`, `smoke`, `auth`, `crud`, `integration` |
| Paridad del esquema | `tests/test_alembic_schema_parity.py` (PostgreSQL con `PARITY_POSTGRES_URL` o `scripts/paridad_postgres.py`) |
| Extremo a extremo | `tests_e2e/` (Playwright, con su `pytest.ini`) contra `./setup.sh demo`: cómo, variables y cobertura en [`tests_e2e/README.md`](../tests_e2e/README.md); `scripts/run-ui-tests-linux-mac.sh` / `run-ui-tests-windows.bat` (los de `frontend/`) |
| Frontend | `cd frontend && npm test` (Vitest), `npm run typecheck`, `npm run lint`, `npm run check:i18n` |
| Todo junto | `./scripts/ci_local.sh` (gates bloqueantes e informativos: ruff, pip-audit, pytest, tsc, vitest, build, eslint, npm audit, i18n…), `--fast` sin pytest ni cobertura, `--info` solo informativos; `make audit` |

**vitest en Windows** (10-12-2026): lanzarlo desde PowerShell o `cmd` con la ruta tal cual (`C:\...`). Desde Git Bash, o desde una carpeta abierta como `c:\...`, vitest carga dos copias de sí mismo y **todos** los ficheros fallan al cargar con «Cannot read properties of undefined (reading 'config')» sin ejecutar un solo test: no es un fallo del código.

**Lo editable tiene pantalla** (17-12-2026): `tests/test_todo_lo_editable_tiene_pantalla_2026_12.py` lee el código, sin base de datos, y falla en dos casos:

- **Un `PATCH` o `PUT` que ninguna pantalla llama.** Lo normal es hacer la pantalla. Si no toca, añade la ruta a `SIN_PANTALLA`, con el verbo y la ruta tal cual (`"PATCH /kb/{article_id}"`) y el motivo: la ruta se compone al vuelo, la llama otro sistema, otra ruta hace lo mismo o está por decidir. Si falta la pantalla, el motivo empieza por `HUECO` y la ruta se apunta en el punto 90 de `docs/auditoria/PENDIENTE.md`. Al hacer la pantalla, quita la ruta: la prueba también falla si sobra.
- **Un enlace con un parámetro que su página no lee** (`/tasks?id=`): abriría la pantalla sin abrir nada. Esto no admite excepciones.

Comprueba que el frontend llama a la ruta, no que el botón se vea: eso se mira en el navegador.

El proyecto no usa CI/CD remoto: los gates se pasan en local con `scripts/ci_local.sh` antes de publicar.

### 16.6 Calidad a mano: PostgreSQL, cobertura y stylelint

Tres comandos que **solo se ejecutan a mano**: no hay hooks de commit o push ni CI que los lancen o bloqueen, y ninguno tiene umbral. Mismo nombre en `make`, `setup.sh` y `setup.bat`; la lógica vive en un único sitio (`scripts/test_postgres.py`, `scripts/cobertura.py`, `npm run lint:css`).

| Comando | Linux / macOS | Windows |
|---|---|---|
| Tests contra PostgreSQL | `make test-postgres` o `./setup.sh test-postgres` | `setup.bat test-postgres` |
| … solo un subconjunto | `make test-postgres T="tests/test_rls_postgres.py -x"` o `./setup.sh test-postgres tests/test_rls_postgres.py -x` | `setup.bat test-postgres tests/test_rls_postgres.py -x` |
| Cobertura (backend + frontend) | `make cobertura` o `./setup.sh cobertura` | `setup.bat cobertura` |
| … solo una parte | `make cobertura PARTE=backend T=tests/test_okrs.py` o `./setup.sh cobertura --solo backend tests/test_okrs.py` | `setup.bat cobertura --solo backend tests/test_okrs.py` |
| stylelint | `make lint-css`, `./setup.sh lint-css` o `cd frontend && npm run lint:css` | `setup.bat lint-css` o `cd frontend && npm.cmd run lint:css` |

**`test-postgres`.** La suite corre sobre SQLite en memoria (`tests/conftest.py`, una base por worker de xdist) y las pruebas que solo tienen sentido en PostgreSQL se saltan si no reciben una base: RLS (`tests/test_rls_postgres.py`, `RLS_TEST_OWNER_URL` y `RLS_TEST_APP_URL`), pgvector del índice común (`tests/test_conocimiento_pgvector.py`, `KB_PGVECTOR_URL`) y paridad de Alembic (`tests/test_alembic_schema_parity.py`, `PARITY_POSTGRES_URL`). El comando:

1. comprueba que Docker responde; si no, lo dice y sale con 2 sin ejecutar nada;
2. arranca `pgvector/pgvector:pg16` (cambiable con `--imagen` o `CONTECFLOW_TEST_PG_IMAGE`) con nombre único `contecflow-test-pg-<hex>`, solo en `127.0.0.1` y en un puerto libre, con los datos en `tmpfs`. **No usa `docker compose` ni volúmenes con nombre**: los `contecflow_*` del usuario no se tocan;
3. crea la base `contecflow_rls`, la migra con `alembic upgrade head` (que aplica las políticas, unos 2 min) y crea el rol de aplicación `contecflow_app_test` con `python -m app.db.rls` (`NOSUPERUSER NOBYPASSRLS`), para que RLS actúe de verdad; y una base aparte `contecflow_kb` para pgvector (su prueba rehace el esquema). La paridad crea y borra su propia base;
4. ejecuta pytest con esas variables: sin argumentos, `tests/ -n auto --dist loadfile` (cada fichero en un worker: las pruebas de RLS siembran ids fijos y las de pgvector rehacen su base); con argumentos, se pasan tal cual. `--sin-migrar` se salta Alembic cuando no hacen falta las de RLS;
5. para y borra el contenedor (`docker rm -f -v` por su nombre) al terminar, también si falla o con Ctrl+C. Sale con el código de pytest (3 si la base no llega a arrancar).

**`cobertura`.** Backend con `pytest-cov` (`--cov=app --cov-branch`, por defecto `tests/ -n auto`) y frontend con `@vitest/coverage-v8` (`npm run test:coverage`, todo `src/`). Todo queda en `cobertura/` (en `.gitignore`): `backend/html/index.html`, `backend/informe.txt`, `frontend/index.html`, `frontend/informe.txt` (fichero a fichero) y `resumen.txt`, que también se imprime: líneas cubiertas por módulo (`app/services`, `src/pages`…; `--profundidad 3` baja un nivel). Sale con el código de los tests, nunca por un porcentaje. **Solo informe** (DECISIONES §10, 10-12-2026): cada medida se compara con la anterior (`cobertura/ultima_medida.json`) y se imprime, y se guarda en `cobertura/cambios.txt`, qué bajó (total y fichero a fichero) y la cobertura de cada fichero **nuevo** (añadido en git desde la medida anterior o aún sin añadir); no hay mínimo fijo: quien opera decide qué hacer con cada línea. `make test-coverage` y `make quality-coverage-75` siguen como estaban.

**`lint-css`.** `stylelint` con `stylelint-config-standard` y la configuración de `frontend/stylelint.config.mjs`, donde cada cambio respecto al estándar está justificado: se apagan solo las reglas de espacios en blanco (el proyecto escribe reglas compactas en una línea) y `no-descending-specificity` (73 avisos por el patrón de `:focus-visible` agrupado; reordenar movería la cascada); `selector-class-pattern` se adapta al BEM en kebab-case del proyecto y `keyframes-name-pattern` admite lowerCamelCase. Las reglas propias del kit (mayúsculas forzadas, letra monoespaciada, colores literales, altos fijos, `.ds-input`, botones de icono) **no se duplican en stylelint**: siguen en `frontend/scripts/kit/comprobarCss.mjs`, porque tienen cupos por fichero que solo pueden encoger (`kit-pendientes.json`) y stylelint no tiene ese trinquete. Se comprueban con `node scripts/kit_pendientes.mjs --comprobar` y `src/__tests__/kitCssSinRestos.test.ts`.

---
