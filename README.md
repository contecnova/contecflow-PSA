# contecflow PSA

**contecflow** es una plataforma multiempresa de *Professional Services Automation* (PSA) e ITSM: proyectos y entrega, tiempo y recursos, CRM y finanzas, Service Desk (incidencias, peticiones, problemas, cambios, CMDB, activos, SLA/OLA/UC), BI e inteligencia artificial, portales para clientes y proveedores, y administración de varias empresas en una sola instalación, con auditoría y cumplimiento (GRC) de serie.

Este README es el **manual completo** de la solución:

- **Parte A — Implantación y configuración**, para quien instala, configura, opera y mantiene la plataforma.
- **Parte B — Uso de la aplicación**, para usuarios finales y responsables de cada área: qué es cada módulo, para quién es, cómo se usa paso a paso y consejos.
- **Común**: roles y capacidades, glosario, preguntas frecuentes e índice de la documentación.

Todo lo que aquí se describe está comprobado en el código. Las referencias largas (lista completa de ajustes, manuales detallados por módulo) están en `docs/` y se enlazan desde cada sección; el [índice de la documentación](#45-índice-de-la-documentación) las reúne.

| Dato | Valor |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, Alembic, Celery + Redis |
| Frontend | React + TypeScript + Vite |
| Base de datos | PostgreSQL (producción, con RLS) o SQLite (desarrollo) |
| Migraciones | 207 revisiones en una sola cadena; cabeza `260_ip_de_accesos_externos` (medida el 01-12-2026 con `ScriptDirectory.walk_revisions`) |
| Idiomas | Aplicación: español, inglés y chino. Portal de clientes: más idiomas (ver [§17](#17-primeros-pasos-entrar-navegar-menú-e-idiomas)) |
| Arranque | `setup.bat` (Windows) y `setup.sh` (Linux/macOS), también todo en Docker con observabilidad |

## Cómo leer este manual

- **Vas a instalarlo**: [Inicio rápido](#inicio-rápido) → [§2 Requisitos](#2-requisitos) → [§3 Instalación](#3-instalación-y-arranque-setupsh-y-setupbat) → [§6 Configuración](#6-configuración-y-variables-de-entorno).
- **Vas a ponerlo en producción**: [§12 Despliegue en producción](#12-despliegue-en-producción) (lista de comprobación), [§8 Seguridad](#8-seguridad), [§10 Copias](#10-copias-de-seguridad-y-restauración) y [§13 Monitorización](#13-monitorización-y-tareas-programadas).
- **Vas a usarlo**: empieza por [§17 Primeros pasos](#17-primeros-pasos-entrar-navegar-menú-e-idiomas) y ve al módulo que te toque. Si no ves una pantalla, mira [§42 Roles y capacidades](#42-roles-y-capacidades).
- **Algo falla**: [§14 Resolución de problemas](#14-resolución-de-problemas) y [§44 Preguntas frecuentes](#44-preguntas-frecuentes).

Convenciones: las pantallas se nombran como aparecen en español y con su ruta (`/service-desk`); las variables de entorno y ajustes en `MAYÚSCULAS`; las capacidades como `sd.ver`.

## Índice

- [Inicio rápido](#inicio-rápido)
- [Cómo leer este manual](#cómo-leer-este-manual)
- **Parte A — Implantación y configuración**
  - [1. Qué es contecflow y cómo está construido](#1-qué-es-contecflow-y-cómo-está-construido)
  - [2. Requisitos](#2-requisitos)
  - [3. Instalación y arranque (setup.sh y setup.bat)](#3-instalación-y-arranque-setupsh-y-setupbat)
  - [4. Docker y observabilidad](#4-docker-y-observabilidad)
  - [5. Base de datos y migraciones](#5-base-de-datos-y-migraciones)
  - [6. Configuración y variables de entorno](#6-configuración-y-variables-de-entorno)
  - [7. Multiempresa y aislamiento de datos](#7-multiempresa-y-aislamiento-de-datos)
  - [8. Seguridad](#8-seguridad)
  - [9. Integraciones y pruebas de conexión](#9-integraciones-y-pruebas-de-conexión)
  - [10. Copias de seguridad y restauración](#10-copias-de-seguridad-y-restauración)
  - [11. Actualizar a una versión nueva](#11-actualizar-a-una-versión-nueva)
  - [12. Despliegue en producción](#12-despliegue-en-producción)
    - [12.5 Versiones del producto: revisión independiente, SBOM y firma](#125-versiones-del-producto-revisión-independiente-sbom-y-firma)
  - [13. Monitorización y tareas programadas](#13-monitorización-y-tareas-programadas)
  - [14. Resolución de problemas](#14-resolución-de-problemas)
  - [15. GRC: auditoría, retención, RGPD y cumplimiento](#15-grc-auditoría-retención-rgpd-y-cumplimiento)
    - [15.11 Todo módulo con su proceso BPM y su GRC (vigilantes)](#1511-todo-módulo-con-su-proceso-bpm-y-su-grc-vigilantes)
  - [16. Desarrollo](#16-desarrollo)
- **Parte B — Uso de la aplicación**
  - [17. Primeros pasos: entrar, navegar, menú e idiomas](#17-primeros-pasos-entrar-navegar-menú-e-idiomas)
  - [18. Mi trabajo y Mi día](#18-mi-trabajo-y-mi-día)
    - [18.5 Documentos (gestor documental: explorador, ficha, papelera, preguntar con cita)](#185-documentos)
  - [19. Mi cuaderno](#19-mi-cuaderno)
  - [20. Proyectos y planificación](#20-proyectos-y-planificación)
  - [21. Imputaciones y partes de horas](#21-imputaciones-y-partes-de-horas)
  - [22. Ausencias](#22-ausencias)
  - [23. Personas y recursos](#23-personas-y-recursos)
  - [24. Service Desk](#24-service-desk)
  - [25. CMDB, software y vulnerabilidades](#25-cmdb-software-y-vulnerabilidades)
  - [26. Licencias y activos (ALM)](#26-licencias-y-activos-alm)
  - [27. Clientes, CRM y pipeline](#27-clientes-crm-y-pipeline)
  - [28. Clientes internos](#28-clientes-internos)
  - [29. Portal de clientes](#29-portal-de-clientes)
  - [30. Proveedores y portal de proveedores](#30-proveedores-y-portal-de-proveedores)
  - [31. Flujo de demanda](#31-flujo-de-demanda)
  - [32. Finanzas: facturación, gastos, rentabilidad y presupuestos](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos)
  - [33. BI y analítica](#33-bi-y-analítica)
    - [33.10 Motor analítico: preguntar a los datos, métricas y capa semántica](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)
  - [34. BPM: procesos](#34-bpm-procesos)
    - [34.1 Flujos de otros editores en el BPM](#341-flujos-de-otros-editores-en-el-bpm)
  - [35. Automatizaciones](#35-automatizaciones)
  - [36. Aprobaciones](#36-aprobaciones)
  - [37. Colaboración: chat, llamadas y reuniones](#37-colaboración-chat-llamadas-y-reuniones)
  - [38. Inteligencia artificial](#38-inteligencia-artificial)
  - [39. MCP: agentes de código externos](#39-mcp-agentes-de-código-externos)
  - [40. Del ticket al PR](#40-del-ticket-al-pr)
  - [41. Configuración: mapa de secciones](#41-configuración-mapa-de-secciones)
- **Común**
  - [42. Roles y capacidades](#42-roles-y-capacidades)
  - [43. Glosario](#43-glosario)
  - [44. Preguntas frecuentes](#44-preguntas-frecuentes)
  - [45. Índice de la documentación](#45-índice-de-la-documentación)

## Inicio rápido

Desde el 02-12-2026 el setup levanta **todo en Docker, igual que en producción** (PostgreSQL, Redis,
almacén S3, migraciones, API, worker, beat, web y observabilidad), con controles previos del equipo,
copias y actualización. Necesita Docker Desktop (en Windows, si falta, el setup lo instala con winget).

```bash
./setup.sh install     # Linux / macOS (o Git Bash): controles, construye y arranca; base vacía: pregunta demo/clean
./setup.sh demo        # base NUEVA desde cero (copia previa de la actual) + demo de 10 años
./setup.sh clean       # borra todos los datos salvo el usuario admin (sin copia previa)
./setup.sh start       # arranques siguientes (conserva la base)
./setup.sh stop        # para los contenedores (conserva los datos)
./setup.sh update      # git pull, copia previa, imágenes nuevas, migraciones y salud
./setup.sh status | check | backup | restore <carpeta>
```

```bat
rem Windows, en la carpeta del repositorio (en PowerShell: .\setup.bat demo)
setup.bat install
setup.bat start
setup.bat stop
setup.bat update
```

**Modo programador** (`setup dev ...`): la API y la web corren en el equipo con recarga en caliente
para programar; PostgreSQL y Redis siguen en Docker (ya no hay SQLite). Mismos subcomandos:
`setup dev install|demo|clean|start|stop|update|backup|restore`. No es «la versión de pruebas»: las
pruebas y la demo van con el stack Docker.

| Qué | URL con `setup dev` | URL con el stack Docker (por defecto) |
|---|---|---|
| Aplicación web | <http://localhost:3000> | <http://localhost:8080> |
| API | <http://localhost:8000/api/v1> | <http://localhost:8080/api/v1> (por nginx) |
| Documentación OpenAPI | <http://localhost:8000/api/v1/docs> | <http://localhost:8080/api/v1/docs> |
| Portal de clientes | <http://localhost:3000/portal> | <http://localhost:8080/portal> |

**Primer acceso.** Usuario `admin` (o su correo, `admin@company.com`) con la contraseña `SUPERADMIN_PASSWORD` del `.env`. El setup la genera al azar si falta o es débil, y la semilla la vuelve a aplicar al superadmin en cada ejecución. Los demás usuarios demo (`ana.torres`, `luis.vega`, `rrhh`…) entran con `DEFAULT_USER_PASSWORD`. El resumen final del setup muestra la de cada usuario (la de `admin` es `SUPERADMIN_PASSWORD`) y solo de los que existen; fuera de `development`/`test` no imprime contraseñas (detalle en [3.9](#39-primer-acceso-y-usuarios-demo)). La documentación OpenAPI no se publica con `ENVIRONMENT=production` salvo `EXPOSE_API_DOCS=1`.

---

# Parte A — Implantación y configuración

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
- **Almacén analítico**: un fichero DuckDB por empresa (`ANALITICA_ALMACEN_DIR`) que carga cada hora la tarea `analitica-carga-almacen` del motor analítico; el OLAP compartido entre empresas y su carga nocturna se retiraron el 29-11-2026 ([§33.10](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)).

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
| `migrar-almacen-s3 [--simular\|--sin-borrar\|--limite N\|--prefijos a,b]` | Pasa los ficheros de `uploads/` al almacén S3 ([docs/ALMACENAMIENTO.md](docs/ALMACENAMIENTO.md)) |
| `docker-clean` | Borra los volúmenes regenerables; conserva PostgreSQL y S3. Solo en desarrollo o pruebas |
| `dev [install\|demo\|clean\|start\|stop\|update\|backup\|restore <carpeta>]` | Modo programador: API y web en el equipo, con recarga en caliente; PostgreSQL y Redis en Docker |
| `test-postgres`, `e2e`, `cobertura`, `lint-css` | Pruebas y calidad a mano ([16.6](#166-calidad-a-mano-postgresql-cobertura-y-stylelint)) |
| `release …` | Proceso de versión ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md)) |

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
celery -A app.worker.celery_app worker --loglevel=info  # Windows: añade --pool=solo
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

- Cadena lineal de 207 revisiones; cabeza actual **`260_ip_de_accesos_externos`** (01-12-2026; la tabla de [DESPLIEGUE.md](docs/DESPLIEGUE.md) §B.2 recoge cada revisión desde la 214 —y muchas anteriores— con las destructivas). La fuente de verdad es `python -m alembic heads`.
- **`scripts/migrar.py`** (lo usan `setup.sh`, `setup.bat` y `update`): se niega si hay dos cabezas (y dice cómo arreglarlo), hace la copia previa si toca (conserva las `MIGRATION_BACKUP_KEEP` más recientes, 3), aplica `upgrade head` y asigna a su empresa las filas globales antiguas de `app_settings` ([multitenant §6.6](docs/seguridad/multitenant.md); idempotente). Sale siempre con 0 o 1.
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
completa (704 campos de `Settings` y 440 claves en vivo, con su defecto y su significado) está en
[`docs/REFERENCIA_DE_AJUSTES.md`](docs/REFERENCIA_DE_AJUSTES.md). El mapa de la pantalla de Configuración está en
[§41](#41-configuración-mapa-de-secciones) y en [`docs/CONFIGURACION.md`](docs/CONFIGURACION.md).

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

**Ajustes en vivo.** El catálogo es `RUNTIME_FLAG_GROUPS` (`app/services/settings_service/_catalogo.py`): 440 claves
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
rotación de clave y la misma auditoría (01-12-2026, migración 253, [DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-16).
Desde la migración 258 (01-12-2026) **ningún secreto de integración vive fuera de ese almacén**: también la clave de
los proveedores de IA, el secreto OIDC del SSO, el de firma de los webhooks salientes, la configuración del discovery
de la CMDB, los secretos de los conectores de BI y del asistente de reuniones, las credenciales y tokens de e-firma
(los mismos que ves en Credenciales) y el secreto del webhook de Jira. Borrar una conexión borra sus secretos. Un
secreto ya no se puede guardar como ajuste general (va aquí); ver [entrada_y_salida.md](docs/seguridad/entrada_y_salida.md).

**Webhooks entrantes.** Todo lo que empuja un sistema externo (disparadores de flujos, canales del chat, GitHub,
GitLab, Stripe, Jira, firma electrónica, Slack, WhatsApp, Twilio, alertas, correo, reuniones) se verifica, se registra,
se audita y, si falla, se reintenta en un solo sitio (01-12-2026, migración 251):
[docs/integraciones/WEBHOOKS_ENTRANTES.md](docs/integraciones/WEBHOOKS_ENTRANTES.md).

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
| (imagen de PostgreSQL) | `pgvector/pgvector:pg16` | D3 (30-11-2026): la del compose trae pgvector para el índice de documentos; la activa `python -m app.db.rls` y `scripts/estado_pgvector.py` (que llaman los `setup`) dice si está. Sin ella, búsqueda por texto completo. Al pasar de `postgres:16-alpine`: `REINDEX DATABASE` ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md)) |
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
| `DEFAULT_TIMEZONE`, `DEFAULT_LANGUAGE`, `DEFAULT_CURRENCY` | `Europe/Madrid`, `en`, `EUR` | Valores por defecto de empresa. La zona es también la de los planificadores. `DEFAULT_LANGUAGE` es el último eslabón de la cadena del idioma (elegido a mano → navegador → empresa → instalación, [§17.9](#179-idiomas)); de fábrica `en` desde el 10-12-2026: para castellano, `es` |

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

**Métricas y observabilidad** (detalle en [§4](#4-docker-y-observabilidad) y [`docs/OBSERVABILIDAD.md`](docs/OBSERVABILIDAD.md))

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

**Inteligencia artificial** (detalle en [§38](#38-inteligencia-artificial))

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
punta a punta del 29-11-2026 están en [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md).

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
  [docs/seguridad/empresa_obligatoria.md](docs/seguridad/empresa_obligatoria.md).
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
  [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §7 (30-11-2026, migración 220). Sus conexiones en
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
[`docs/seguridad/rutas_anonimas.md`](docs/seguridad/rutas_anonimas.md).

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

**Pruebas de intrusión automáticas (09-12-2026, PENDIENTE 54):** `./setup.sh pruebas-intrusion <url>` o `setup.bat pruebas-intrusion <url>` lanza nuclei (plantillas del producto) y OWASP ZAP (pasivo y activo sobre todo el OpenAPI) en Docker contra tu instalación y deja un informe con huella en `informes/intrusion/`; los hallazgos de media en adelante se tratan como CAPA ([docs/seguridad/pruebas_de_intrusion.md](docs/seguridad/pruebas_de_intrusion.md)). Solo contra instalaciones propias o con permiso.

Aislamiento entre empresas (todas las capas y la revisión del 29-11-2026):
[`docs/seguridad/multitenant.md`](docs/seguridad/multitenant.md) y [§7](#7-multiempresa-y-aislamiento-de-datos).

Ciclo de desarrollo seguro y versiones firmadas (IEC 62443-4-1, ISO 27001 A.8.25-A.8.32, cambios SOX):
[`docs/seguridad/ciclo_de_desarrollo_seguro.md`](docs/seguridad/ciclo_de_desarrollo_seguro.md) (§12.5). Notificar una
vulnerabilidad y avisos a clientes: [`SECURITY.md`](SECURITY.md).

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
SP 800-63B, ISO 27001, CIS) en [`docs/seguridad/politicas_de_cuenta.md`](docs/seguridad/politicas_de_cuenta.md).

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
`MCP_RATE_LIMIT_PER_MINUTE` (60). Detalle en [§39](#39-mcp-agentes-de-código-externos) y
[`docs/integraciones/MCP.md`](docs/integraciones/MCP.md).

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

Matriz de capacidades por rol: [§42](#42-roles-y-capacidades) y
[`docs/seguridad/guardas_por_capacidad.md`](docs/seguridad/guardas_por_capacidad.md).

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

Detalle en [`docs/seguridad/entrada_y_salida.md`](docs/seguridad/entrada_y_salida.md).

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
| Del ticket al PR (Docker, GitHub App o GitLab, IA) | Del ticket al PR (`/settings/ticket-a-pr`), ver [§40](#40-del-ticket-al-pr) | Sí, por pieza |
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
por conector en [`docs/integraciones/pruebas_de_conexion.md`](docs/integraciones/pruebas_de_conexion.md).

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
  `vincular <código>` (código del perfil), nunca por su nombre ([docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §6).
- **Stripe.** El secreto de firma del endpoint `https://<dominio>/api/v1/invoices/stripe/webhook`; sin él, 503.
- **Salientes.** Cada webhook saliente lleva `X-Contecflow-Event` y `X-Contecflow-Signature: sha256=<HMAC>`. Se
  entrega por Celery con reintentos y un cortacircuitos (`WEBHOOK_CB_THRESHOLD`, 5 fallos seguidos).
- Los secretos de los disparadores entrantes del CAB se guardan cifrados. Toda credencial cambiada queda en la
  auditoría de ajustes con la huella del valor cifrado, nunca con el secreto.

### 9.5 Gestor documental externo (retirado)

El conector con el gestor documental externo (panel de documentos en las fichas, búsqueda, preguntas, credencial y
prueba de conexión) **se retiró el 30-11-2026** (F0 del gestor documental, opción B, decisiones D1–D15 en
[`docs/propuestas/GESTOR_DOCUMENTAL.md`](docs/propuestas/GESTOR_DOCUMENTAL.md)): nunca se dio de alta una aplicación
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

**Automática con acta (09-12-2026, PENDIENTE 54):** `./setup.sh prueba-recuperacion [<copia>]` o `setup.bat prueba-recuperacion [<copia>]` restaura la última copia en un PostgreSQL y volúmenes desechables (no toca nada tuyo), comprueba revisión, filas, ficheros y la cadena HMAC de auditoría, mide RTO y RPO frente a `DR_RTO_OBJETIVO_MIN` / `DR_RPO_OBJETIVO_HORAS` y deja el acta con huella en `backups/actas-dr/` ([docs/seguridad/plan_de_dr.md](docs/seguridad/plan_de_dr.md)). Hazla al menos una vez al año y adjunta el acta en Certificaciones.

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

Rutas de la API obsoletas (siguen respondiendo, fuera de OpenAPI; pasa tus integraciones a la vigente): [`docs/integraciones/RUTAS_OBSOLETAS.md`](docs/integraciones/RUTAS_OBSOLETAS.md).

---

## 14. Resolución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| `Docker no está disponible` | Docker no está instalado o no ha arrancado | Abre Docker Desktop, espera y repite; `setup check` dice qué falta |
| `WSL2 no está disponible` | Windows sin WSL2 | `wsl --install` en una consola de administrador, reinicia y repite |
| Docker con poca memoria, o la construcción se corta con `rpc error … EOF` | Menos de 4-6 GB para Docker | Súbela en Docker Desktop, Settings, Resources; repite |
| `SELF_SIGNED_CERT_IN_CHAIN` o `CERTIFICATE_VERIFY_FAILED` al construir | Proxy de empresa cuya CA no está en el equipo | Instala la CA; [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md), «Docker detrás de un proxy» |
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
- **Una sola bitácora de auditoría** (30-11-2026, migración 230, [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)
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
  `collaboration_transcripts`, ver [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md)):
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
    ([docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §28).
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

**Otras purgas del worker** (ver [`docs/WORKER_TASKS.md`](docs/WORKER_TASKS.md)): `purgar-empresas-caducadas`,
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
  administradores ([29.2](#292-dar-acceso-a-un-cliente)).
- **Chat del portal** (24-11-2026): la copia de un usuario del portal incluye sus mensajes, el rastro de sus
  ediciones, sus adjuntos (metadatos y huella), reacciones y llamadas; la supresión deja «[ERASED]» en sus mensajes
  y borra versiones, adjuntos (con el fichero) y reacciones. Bajo bloqueo legal de un adjunto, 409 antes de tocar
  nada. Lo mismo para la pestaña «Chat» del portal (chat de colaboración: `portal_collaboration_chat`).
  24-11-2026 (migración 214): también sus consentimientos de grabación (`portal_call_recordings`); la supresión
  borra esos consentimientos y las grabaciones y transcripciones de las llamadas en que consintió, salvo bloqueo
  legal (409). Detalle en [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md).
- **BPM:** la copia y la supresión incluyen las variables de las instancias marcadas como dato personal.
- **Mi cuaderno:** la copia y la supresión incluyen los cuadernos; el acceso excepcional exige un bloqueo legal o
  una solicitud RGPD en curso, y queda auditado con el motivo ([19.4](#194-privacidad-baja-y-acceso-excepcional)).
- **MCP y Del ticket al PR:** de los argumentos y logs se guardan ids, estados y cifras, no texto libre; el log
  del contenedor de Del ticket al PR oculta los datos personales ([39](#39-mcp-agentes-de-código-externos),
  [40](#40-del-ticket-al-pr)).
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

Matriz de permisos, reglas SoD, violaciones y flujos de mitigación en `/settings/grc`; ver [§8.7](#87-segregación-de-funciones). En BPM, además, `BPMN_SEGREGACION_DE_FUNCIONES` (por empresa) impide que quien diseña o publica una versión apruebe en sus instancias ([34](#34-bpm-procesos)).

### 15.7 Actividad y gobierno de IA

- **Gobierno de IA por módulo** (`/settings/ai-governance`): qué módulos de IA están activos en la empresa, su uso y
  la auditoría de llamadas (`/governance/config`, `/governance/stats`, `/governance/logs`).
- **Políticas de datos personales para IA** (`/ai-governance/*`): detección y bloqueo de PII en las peticiones y
  respuestas, con su registro.
- **Registro de acciones de IA** (`ai_action_logs`): lo que ejecutan el asistente, el agente y el MCP, con su tipo de
  retención.

Detalle en [§38](#38-inteligencia-artificial).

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
(`/certificaciones`). Manual técnico: [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md); contenido:
[docs/CERTIFICACIONES_CONTENIDO.md](docs/CERTIFICACIONES_CONTENIDO.md).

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
siguen gestionando allí (y salen ya en la bandeja) hasta F6. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md); propuesta y decisiones:
[docs/propuestas/AUDITORIAS.md](docs/propuestas/AUDITORIAS.md).

Qué cambia ya:

- **Externos y portales (F5)**: en Auditorías › **Externos y portales** se asigna un formulario publicado a
  proveedores o clientes (lo responden en su portal, con evidencias y firma; sus contactos reciben aviso y correo en
  su idioma) y se da a un **auditor externo** un enlace personal para hacer UNA auditoría: con plazo, revocable, con
  código por correo si la empresa lo pide (intentos limitados) y con el registro de todo lo que consulta y hace. Fuera
  se usa la misma pantalla y la misma nota que dentro y nadie de fuera ve otras auditorías ni otras empresas; la
  empresa lo revisa como cualquier auditoría. La autoevaluación de un proveedor puede pasar a su **evaluación de
  riesgo** de Proveedores (propuesta desde las preguntas, la confirma una persona). Detalle:
  [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §14.
- **Auditorías en el móvil sin conexión (F4)**: en Auditorías › **Sin conexión** se instala la aplicación (PWA) y se
  descargan las auditorías asignadas de los próximos días; en `/auditorias/:id/movil` se hacen con o sin red, una
  pregunta por pantalla, botones grandes, fotos con la cámara (sin metadatos), firma y, solo si el tipo la exige y la
  empresa la permite, ubicación. Todo se guarda **cifrado** en el dispositivo y se sube solo al volver la red (el
  servidor vuelve a calcular la nota). Si otra persona la tomó entretanto, lo hecho se guarda como **copia** para
  aplicarla o descartarla: no se pierde nada. La copia caduca (días por empresa) y se borra al cerrar sesión o
  cambiar de empresa (lo pendiente se conserva si se sale sin red). Configuración de la empresa en la misma pestaña
  (`auditorias.administrar`). Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §13.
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
`auditorias.gestionar`; manual técnico en [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §11):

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
- **BPM**: «Publicación de una plantilla de formulario». Detalle técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §10.

Planificación, LPA y escalado (F3, pestañas de **Auditorías**; manual técnico en [docs/AUDITORIAS.md](docs/AUDITORIAS.md)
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

Analítica, Certificaciones y restos (F6; manual técnico en [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §15; migración
`239_auditorias_f6`, solo vistas):

- **Panel con cifras del catálogo**: las teselas de la pestaña Panel (auditorías, nota media, % en rojo, vencidas,
  cumplimiento del plan y NC repetidas del año, hallazgos abiertos, acciones abiertas y vencidas, eficacia, escalados
  sin resolver) son métricas del motor analítico: las mismas cifras en BI, «Preguntar a los datos» y **Nexus**
  («¿cuál es la nota media por tipo este trimestre?», «¿cuántas NC mayores hay abiertas por ámbito?»). Llegan en
  borrador: un administrador las certifica en Analítica › Catálogo (hasta entonces la tesela enseña el dato del panel
  y lo dice). Solo con `auditorias.gestionar`.
- **Certificaciones** usa ya las rutas de Auditorías para sus auditorías, hallazgos y acciones (mismas reglas); las
  rutas antiguas siguen respondiendo para integraciones pero están marcadas obsoletas
  ([docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md)).
- **Evidencia automática**: el informe de cumplimiento y Certificaciones miden solos «programa de auditoría interna
  ejecutado», «acciones correctivas cerradas a tiempo» y «LPA al día».
- **Programa**: quien lo propone no lo aprueba (se puede apagar desactivando la regla en GRC › SoD).
- **Calendario por semana** y **reprogramar arrastrando** una auditoría planificada a otro día (o con «Reprogramar» en
  la lista del día; la ventana se mueve igual).
- **Externos**: ven la imagen del estándar de cada pregunta; el enlace del auditor externo se puede conceder para un
  **plan** entero.

Un solo motor de formularios para toda la herramienta y la IA (F7, cierre del módulo; manual técnico en
[docs/AUDITORIAS.md](docs/AUDITORIAS.md) §16; migraciones `241_formularios_comunes` y `242_formularios_comunes_datos`,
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
  listas de evaluaciones cargan respuestas y notas en bloque. Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §16.8.
- **IA en auditorías** (opcional; se activa en Auditorías › Escalado): proponer preguntas desde una norma o un texto
  en el constructor, y resumen y hallazgos con causa raíz y acción al revisar. Siempre es una propuesta: no se guarda
  nada hasta que una persona lo añade o lo crea. Va por el Hub de IA (función «Auditorías»: proveedor, límites, uso y
  coste); lo que pase del tope de clasificación de la empresa solo va a una IA local y, sin ella, no sale.

---

### 15.11 Todo módulo con su proceso BPM y su GRC (vigilantes)

Regla del producto (30-11-2026): ningún módulo o flujo, nuevo o antiguo, sin su proceso en el BPM, su GRC y su
documentación. Inventario medido y arreglos: [docs/INVENTARIO_GRC_BPM.md](docs/INVENTARIO_GRC_BPM.md);
regla técnica: [docs/BPM.md](docs/BPM.md) §13.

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
- Las pantallas preguntan por **capacidades** (`usePermiso('x')`), no por roles ([42](#42-roles-y-capacidades)).

### 16.3 Convenciones

- **Errores con código traducible**: en la API, `error_http(status, codigo, **params)` de `app/core/codigos_de_error.py`; en servicios, `ErrorDeDominio(..., code=...)`. La respuesta lleva `detail`, `code` y `params` y la interfaz pinta el texto en el idioma del usuario. `scripts/errores_sin_codigo.py` cuenta los que aún salen sin código.
- **Textos por clave** en frontend; nada de literales visibles.
- **Textos del servidor por clave** (30-11-2026): lo que la API devuelve a una persona sale de `app/services/textos_de_salida*.py` con `texto(clave)` (idioma de la petición, `X-Idioma`) o `texto_para(db, clave, user_id=...)` (idioma del destinatario); nunca una frase fija en castellano. Vigilante: `tests/test_textos_de_salida_sin_frases_fijas.py` ([GUIA_DE_DISENO §10.2](docs/GUIA_DE_DISENO.md)).
- **Configuración solo desde `Settings`**: no leas `os.environ` fuera de `app/core/config.py` y sus grupos (`tests/test_auditoria_2026_11_config_2.py` mantiene la lista blanca de excepciones).
- Sesiones fuera de una petición (scripts, tareas): declara el contexto con `declarar_sistema(db, "motivo")` o `fijar_contexto(db, org, "motivo")`; sin contexto fallan (`TENANT_SESION_SIN_CONTEXTO=cerrar`).
- Llamadas salientes a URLs configurables con `abrir()` o `cliente_httpx()` de `app/core/outbound_url.py`.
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
| Extremo a extremo | `tests_e2e/` (Playwright, con su `pytest.ini`) contra `./setup.sh demo`: cómo, variables y cobertura en [`tests_e2e/README.md`](tests_e2e/README.md); `scripts/run-ui-tests-linux-mac.sh` / `run-ui-tests-windows.bat` (los de `frontend/`) |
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

# Parte B — Uso de la aplicación

---

## 17. Primeros pasos: entrar, navegar, menú e idiomas

Esta sección es para cualquier persona que use la aplicación de gestión (la de los operadores). El portal de clientes tiene su propia entrada y sus propios idiomas: ver [29. Portal de clientes](#29-portal-de-clientes).

En este manual se usan los nombres de los roles base: administración (`admin`), PM (`pm`), jefe de equipo (`team_lead`), RR. HH. (`hr`), empleado (`employee`) y externo (`subcontractor`). Lo que abre cada uno está en [42. Roles y capacidades](#42-roles-y-capacidades).

### 17.1 Iniciar sesión

**Qué es.** La pantalla de entrada (`/login`). Admite usuario y contraseña, verificación en dos pasos (MFA), passkey y, si la empresa lo tiene configurado, inicio de sesión único (SSO).

**Para quién.** Todas las personas con cuenta de operador.

**Cómo se usa.**

1. Escribe tu **Usuario o correo electrónico** y la contraseña, y pulsa el botón **Acceder a …** (lleva el nombre de la aplicación).
2. Si la empresa tiene SSO, verás botones **Continuar con …** (uno por proveedor) encima de «o con credenciales». Con SSO la contraseña la gestiona tu proveedor, no la aplicación.
3. Si tienes passkey, puedes usar **Entrar con passkey** en lugar de la contraseña.
4. Si tu cuenta pide un segundo paso, introduce el código de 6 dígitos del autenticador (o uno de tus códigos de respaldo, de 8 caracteres) y pulsa **Verificar código**. Puedes marcar **Recordar este dispositivo**. Desde ese paso también se puede **Usar mi passkey**.
5. Tras entrar, la aplicación te lleva a tu página de inicio:
   - **Panel de proyectos** (`/projects-dashboard`) si puedes ver la salud del portfolio (administración, PM, jefe de equipo);
   - si no, **Panel de equipo** (`/team-dashboard`) si gestionas personas (RR. HH.);
   - si no, **Mi panel de trabajo** («Mi día», `/work-dashboard`).

**Olvidé la contraseña.** Pulsa **¿Olvidaste tu contraseña?**, escribe tu correo o usuario y pulsa **Enviar enlace**. Si la cuenta existe, llega un correo con un enlace que abre `/reset-password`. La respuesta es la misma exista o no la cuenta, para no revelar quién tiene acceso.

**Consejos.**

- Activa MFA desde tu perfil: **Perfil › Seguridad › Activar MFA** (lleva a Configuración › «Mi verificación en dos pasos», `/settings/mfa`). Las passkeys se gestionan en la misma pestaña.
- Las reglas de contraseña, bloqueo y caducidad de sesión las fija la empresa: [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md).

### 17.2 Elegir la empresa activa

La forma de elegir empresa depende de cómo esté instalada la aplicación (ajuste de instalación `TENANT_ENTRY_MODE`, ver [7. Multiempresa y aislamiento de datos](#7-multiempresa-y-aislamiento-de-datos)):

| Modo | Qué ve la persona |
|---|---|
| `email_selector` (por defecto) | Correo y contraseña. Si perteneces a varias empresas, la entrada pregunta «¿En cuál quieres entrar?». Después puedes cambiar desde el **selector de empresa** de la barra superior. |
| `subdomain` | La dirección web decide la empresa. No hay selector. |
| `org_field` | La pantalla de entrada pide el código de la **Empresa**. No hay selector. |

El selector de la barra superior solo aparece en el modo `email_selector` y si perteneces a dos o más empresas activas. Cambiar de empresa abre una sesión nueva y recarga la página: no queda nada de la empresa anterior en pantalla.

### 17.3 La pantalla: barra superior y menú lateral

**Barra superior** (de izquierda a derecha):

| Elemento | Para qué |
|---|---|
| Miga de pan | Dónde estás: categoría › pantalla › detalle (en una ficha de proyecto, su nombre). |
| **Buscar...** (`Ctrl+K`, `⌘K` en Mac) | Búsqueda global (ver 17.5). |
| **+** («Crear nuevo») | Alta rápida: tarea, horas, ticket, factura, cliente, contrato, riesgo, gasto, proyecto. Solo salen las opciones que tu rol puede abrir. |
| **Nexus** | Asistente de IA en un panel lateral (`Ctrl+I`). Ver [38. Inteligencia artificial](#38-inteligencia-artificial). |
| Micrófono | Comando de voz: imputar, crear ticket o tarea, consultar. |
| Chat | Panel flotante del chat, con contador de no leídos. Ver [37](#37-colaboración-chat-llamadas-y-reuniones). |
| Campana | Avisos sin leer (ver 17.6). |
| Calendario | Abre `/calendar` (si tu rol lo abre). |
| Cuaderno | Notas rápidas de «Mi cuaderno» desde cualquier pantalla (ver [19](#19-mi-cuaderno)). |
| Cronómetro | Solo si tienes uno en marcha: tiempo transcurrido, proyecto y tarea; lleva a `/timer`. |
| Bandeja | Solo si hay pendientes: suma de alertas y aprobaciones; lleva a `/inbox`. |
| Selector de empresa | Ver 17.2. |
| Tu nombre | Abre tu perfil (ver 17.7). El icono de al lado cierra la sesión. |

Solo hay un panel de la barra abierto a la vez: abrir uno (búsqueda, IA, chat, perfil…) cierra el anterior.

**Menú lateral.** Agrupa las pantallas en categorías:

| Categoría | Panel al que lleva su nombre |
|---|---|
| Mi trabajo | Mi panel de trabajo (`/work-dashboard`) |
| Proyectos y planificación | Panel de proyectos (`/projects-dashboard`) |
| Equipo y personas | Panel de equipo (`/team-dashboard`) |
| Clientes y finanzas | Resumen financiero (`/finance-dashboard`) |
| Soporte e ITSM | Estado del soporte (`/support-dashboard`) |
| Analítica y BI | Executive Dashboard (`/executive`) |
| IA y Automatización | (sin panel: el nombre despliega la lista) |
| Configuración | Configuración (`/settings`) |

- Pulsar el nombre o el icono de una categoría abre su panel; la flecha despliega o pliega sus pestañas. Si tu rol no abre el panel, el nombre solo despliega.
- Solo se abre una categoría a la vez (acordeón).
- Arriba del menú, **Espacio de trabajo** filtra las categorías: Todo, Trabajo, Proyectos, Equipo, Finanzas, Soporte, Analítica, IA, Config. Se recuerda en ese navegador.
- Cada persona solo ve las pantallas que su rol permite. La misma regla protege la ruta: pedir por URL una pantalla no permitida lleva a `/403`.
- `Ctrl+B` (`⌘B` en Mac) pliega o despliega el menú. Por debajo de 1280 px se pliega solo; por debajo de 1024 px se abre con el botón de menú o deslizando el dedo a la derecha.
- Toda la configuración está en una sola entrada, **Configuración** (`/settings/<sección>`), con buscador propio. Mapa completo en [41. Configuración: mapa de secciones](#41-configuración-mapa-de-secciones).

### 17.4 Menú personalizable

**Qué es.** Cada persona puede ordenar las categorías del menú, ordenar las pestañas de cada categoría y ocultar las que no usa. El administrador fija el menú de partida de cada rol.

**Para quién.** Personalizar el propio menú: cualquiera con sesión. Menú por defecto de los roles: administración (capacidad `org.administrar`).

**Cómo se usa (tu menú).**

1. Pulsa **Personalizar menú** al pie del menú lateral, o **Perfil › Apariencia › Menú lateral › Personalizar menú**.
2. Reordena las categorías arrastrándolas o con los botones subir y bajar.
3. Abre una categoría para ver sus pestañas: la casilla oculta o muestra cada una, y subir/bajar cambia su orden (las pestañas no se arrastran, a propósito: así funciona igual con teclado y en pantallas táctiles).
4. Los cambios se guardan al momento en el servidor y te siguen en cualquier equipo. Pulsa **Hecho** para salir.
5. **Restablecer** borra tu menú y vuelves al de tu rol. El pie indica si usas «tu propio menú» o «el menú de tu rol».

**Cómo se usa (menú por defecto de un rol).**

1. Ve a **Configuración › Personas y jornada › Menú por defecto** (`/settings/menu-por-defecto`).
2. Elige el rol, ordena y oculta como arriba, y pulsa **Guardar**.
3. **Volver al de fábrica** quita el menú propio del rol.

Cada cambio queda en la auditoría (antes y después, IP y navegador).

**Consejos.**

- Ocultar no quita permisos: lo oculto se sigue abriendo por URL, desde la miga de pan y con la búsqueda `Ctrl+K`. Y ocultar nunca da acceso a nada que tu rol no tenga.
- Las pantallas nuevas que lleguen con una actualización salen al final y visibles.
- Si ocultas todas las pestañas de una categoría, la categoría desaparece; se recupera desde **Personalizar menú**.

**Más detalle.** [docs/CONFIGURACION.md](docs/CONFIGURACION.md) (apartado «Menú lateral personalizable»).

### 17.5 Búsqueda global y atajos de teclado

**Búsqueda global.** `Ctrl+K` (`⌘K` en Mac) o el cuadro **Buscar...** de la barra superior.

- Busca proyectos, tareas, tickets, personas, facturas, oportunidades y páginas de tu cuaderno (solo las tuyas o las compartidas contigo).
- Sin texto, muestra accesos rápidos (nueva tarea, imputar horas, nuevo ticket, proyectos, cronómetro, calendario, gastos, configuración), filtrados por lo que tu rol puede abrir.
- Flechas arriba/abajo para moverte, `Intro` para abrir, `Esc` para cerrar. Con dos o más letras, `Intro` sin elegir resultado abre la página completa de búsqueda (`/search`, «Buscar»).

**Atajos de teclado** (pulsa `?` fuera de un campo de texto para verlos en pantalla):

| Atajo | Qué hace |
|---|---|
| `Ctrl+K` / `⌘K` | Búsqueda global |
| `Ctrl+I` / `⌘I` | Asistente de IA (Nexus) |
| `Ctrl+B` / `⌘B` | Mostrar u ocultar el menú lateral |
| `?` | Ver los atajos |
| `Esc` | Cerrar la ventana o el panel abierto |
| `G` y luego `T` | Ir a Tareas (`/tasks`) |
| `G` y luego `P` | Ir a Proyectos (`/projects`) |
| `G` y luego `I` | Ir a Imputar horas (`/imputar`) |
| `G` y luego `S` | Ir a Service Desk (`/service-desk`) |

Los atajos `G` + letra funcionan fuera de los campos de texto, sin `Ctrl`/`Alt`, con la segunda tecla en menos de 1,5 s, y solo llevan a páginas que tu rol puede abrir; la ventana de atajos solo muestra esas (`components/layout/atajosDeTeclado.ts`; hasta el 23-11-2026 se anunciaban y no hacían nada). Algunas pantallas tienen atajos propios: en el tablero de **Tareas**, `/` lleva al buscador; en el **Planificador visual**, `Esc` cancela y `Supr` borra la reserva elegida.

**Teclado y accesibilidad.** `Tab` recorre la pantalla y un contorno del color de acento marca dónde estás. En una fila de pestañas, las flechas cambian de pestaña e `Inicio`/`Fin` van a la primera y la última. Al principio de cada página hay un enlace oculto **Ir al contenido**. Con el menú plegado, las flechas entran en el desplegable de cada categoría y `Esc` vuelve al icono.

### 17.6 Campana de avisos y bandeja

- La **campana** cuenta los avisos sin leer (y, para administración, PM y RR. HH., las alertas sin leer). Al abrirla muestra los últimos 8, con **Marcar todas** y **Ver todas** (lleva a **Bandeja de entrada › Notificaciones**).
- Se actualiza en tiempo real; si la conexión en vivo no está disponible, consulta cada poco.
- Qué avisos recibes y por qué canal (aplicación o correo) se elige en **Perfil › Avisos**, con la opción de recibir cada día un resumen por correo de los avisos sin leer.
- La bandeja completa se describe en [18.2](#182-bandeja-de-entrada).

### 17.7 Perfil de usuario

Se abre pulsando tu nombre en la barra superior. Tiene cinco pestañas:

| Pestaña | Qué contiene |
|---|---|
| **Perfil** | Correo, nombre, apellidos, cargo, teléfono y URL del avatar. **Guardar perfil**. |
| **Apariencia** | Tema, color de acento, densidad y menú lateral (ver 17.8). **Guardar apariencia**. |
| **Idioma** | Idioma de la interfaz (ver 17.9). **Guardar idioma**. |
| **Seguridad** | Último acceso, estado de MFA, cambio de contraseña (no con SSO), MFA y passkeys. |
| **Avisos** | Cada tipo de aviso por aplicación y por correo, y resumen diario. |

La nueva contraseña debe tener al menos 8 caracteres y coincidir en los dos campos; la empresa puede exigir más (ver [8. Seguridad](#8-seguridad)).

### 17.8 Apariencia y accesibilidad

En **Perfil › Apariencia**:

- **Tema de color:** Freight Pro (el principal), Oscuro clásico, Midnight, Slate, Claro, **Alto contraste** o **Sistema** (sigue al sistema operativo). Se aplica al pulsarlo.
- **Color de acento:** el del tema («Acento del tema»), uno de los predefinidos o uno a medida.
- **Densidad:** Compacta, Normal o Confortable.
- Pulsa **Guardar apariencia** para que se conserve en el servidor; si no, se pierde al recargar.

La guía de diseño, con el contraste medido de cada tema, está en [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md).

### 17.9 Idiomas

**Idiomas de la aplicación de gestión:** español, inglés y chino (`es`, `en`, `zh`). Son los únicos que se ofrecen a los operadores, completos y mantenidos.

**Idiomas del portal de clientes:** ocho (español, inglés, francés, alemán, portugués, italiano, polaco y chino). Ver [29. Portal de clientes](#29-portal-de-clientes).

**Cómo se cambia el idioma.**

1. **Perfil › Idioma**, elige el idioma y pulsa **Guardar idioma**.
2. Se guarda en el servidor (te sigue en otros equipos) y en el navegador. La navegación cambia al instante; el contenido de las páginas se traduce según se carga.

**Qué idioma se usa (una sola cadena, igual en la aplicación, el portal y el servidor; 10-12-2026).**
1. El que **elegiste a mano** en Perfil › Idioma: siempre manda y siempre lo puedes cambiar.
2. Si no elegiste, el de tu **navegador**, si es uno de los que se ofrecen (por ejemplo: la empresa está en España
   pero tu navegador en inglés → inglés).
3. Si tampoco, el **de la empresa** (**Configuración › Empresa y marca › General**, idioma por defecto).
4. Y si no, el **de la instalación** (`DEFAULT_LANGUAGE`, de fábrica inglés).

**Idioma de correos, PDF y textos generados.** Lo que el servidor genera para ti mientras usas la aplicación sale en
el idioma de tu interfaz. Lo que escribe a otra persona (avisos, correos) sale en el idioma explícito del
destinatario (por ejemplo, el del cliente o del ticket) o en el de su cadena: lo que eligió, el de su empresa y el de
la instalación (el navegador de quien escribe no cuenta).

**Fechas.** Siguen el idioma de la interfaz: `02/11/2026` en español, `11/02/2026` en inglés, `2026/11/02` en chino.

**Para administración.**

- **Configuración › IA e idiomas › Idiomas**: idiomas activos del operador y del portal, y textos de la interfaz personalizados por la empresa (se aplican a todos sus usuarios).
- **Configuración › IA e idiomas › Traducción**: traducción automática de mensajes entre personas que escriben en idiomas distintos (tickets, chat, base de conocimiento). Ver [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md).

### 17.10 Exportar a Excel

En las pantallas con una lista (tareas, proyectos, facturas, aprobaciones, tickets…) la cabecera tiene el botón **Exportar Excel** («Exportar la lista a Excel»). Descarga en formato `.xls` lo que se ve en ese momento, con los filtros aplicados. Si la lista está vacía, el fichero trae solo las cabeceras. Los paneles, el Gantt, los tableros y los formularios no tienen este botón.

Para exportaciones de datos completas (no solo lo visible) está **Exportación de datos** (`/exports`), ver [33. BI y analítica](#33-bi-y-analítica).

---

## 18. Mi trabajo y Mi día

La categoría **Mi trabajo** del menú reúne lo del día a día de cada persona: Mi panel de trabajo, Bandeja de entrada, Tareas, Tiempo, Asistente de reuniones, Mi cuaderno, Ausencias, Horas extra, Documentos, Gastos, Aprobaciones y Mis equipos y licencias (más los portales de proveedor y de departamento para quien los tiene). Esta sección cubre el panel, la bandeja, las tareas, el calendario y los documentos. El resto:

| Pantalla | Dónde se explica |
|---|---|
| Tiempo (`/time`) | [21. Imputaciones y partes de horas](#21-imputaciones-y-partes-de-horas) |
| Ausencias (`/absences`), Horas extra (`/overtime`) | [22. Ausencias](#22-ausencias), [21.5](#215-horas-extra-y-trabajo-fuera-de-horario) |
| Mi cuaderno (`/notebook`) | [19. Mi cuaderno](#19-mi-cuaderno) |
| Asistente de reuniones (`/meetings-ai`) | [37.3](#373-asistente-de-reuniones) |
| Gastos (`/expenses`) | [32. Finanzas](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos) |
| Aprobaciones (`/approvals`) | [36. Aprobaciones](#36-aprobaciones) |
| Mis equipos y licencias (`/my-equipment`) | [26. Licencias y activos (ALM)](#26-licencias-y-activos-alm) |

### 18.1 Mi día (Mi panel de trabajo)

**Qué es.** El resumen personal del día (`/work-dashboard`): tareas abiertas y vencidas, horas de la semana y del mes, aprobaciones que esperan tu decisión, gastos y ausencias pendientes. Solo lectura.

**Para quién.** Cualquiera con sesión. Es la página de inicio de empleados y externos.

**Cómo se usa.**

1. Revisa las tarjetas: **tareas abiertas**, **tareas vencidas**, **horas esta semana**, **horas este mes**, **aprobaciones** que te esperan y **gastos pendientes**. Cada tarjeta lleva a la lista filtrada (por ejemplo, tus tareas abiertas en `/tasks`).
2. Los dos indicadores muestran tus horas de la semana frente a tu objetivo (tu capacidad semanal; 40 h si no tienes) y el porcentaje de tareas terminadas.
3. Debajo: resumen de actividad, tendencia mensual de horas y el bloque **Pendiente en mis notas** (casillas abiertas de tu cuaderno).
4. Accesos rápidos: **Imputar horas** (`/imputar`), **Nueva tarea** (`/tasks`), **Nuevo ticket** (`/service-desk`) y **Cronómetro** (`/time`).

**Consejos.** El acceso **Cronómetro** abre `/time` en la pestaña **Registrar**; para ir directo al cronómetro usa `/timer` o el cronómetro de la barra superior.

### 18.2 Bandeja de entrada

**Qué es.** Un único sitio para lo que te llega (`/inbox`). La pestaña activa queda en la URL (`/inbox?tab=…`).

**Para quién.** Cualquiera con sesión.

| Pestaña | Contenido |
|---|---|
| **Notificaciones** | Avisos de la aplicación y alertas del sistema. Cada uno abre su origen; las cifras filtran. Marcar uno o todos como leídos. |
| **Menciones** | Donde te han mencionado con `@`, con el texto entero y el enlace a la conversación. Marcar como leídas. |
| **Aprobaciones** | Lo que espera tu decisión (lo mismo que `/approvals`, ver [36](#36-aprobaciones)). |
| **Procesos** | Tus tareas de procesos BPM (si tienes la bandeja de procesos, ver [34](#34-bpm-procesos)). |
| **Mi cuaderno** | Casillas pendientes y etiquetas de tus notas (ver [19](#19-mi-cuaderno)). |

Los contadores de las pestañas usan la misma fuente que la campana, así que no discrepan. Las rutas antiguas `/notifications` y `/mentions` llevan a su pestaña.

**Una sola bandeja por dentro** (01-12-2026, migración 252, [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-28):
los avisos de la campana, los del chat y del portal de clientes y las alertas (de proyecto, de recursos, de
imputación, de riesgo de software, de renovaciones del ALM y de monitorización) son filas de la misma tabla
(`notifications`) con su tipo (`canal`), su destinatario (persona interna o usuario del portal) y, en las alertas, su
estado (reconocida, resuelta) como atributos. Cada pantalla y cada ruta siguen enseñando solo lo suyo y con la misma
forma; la retención y el bloqueo legal de la campana no cambian de alcance.

### 18.3 Tareas

**Qué es.** La lista y el tablero de tareas de todos tus proyectos (`/tasks`), con filtros, edición en bloque, detalle, comentarios, documentos, campos personalizados y ayudas de IA. Desde el 30-11-2026 cada tarea tiene **un solo hilo de comentarios** (el de su ficha es el mismo que el de Menciones) y sus campos personalizados son los del proyecto más los de tarea de la empresa, en un solo sistema ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-02 y D-03).

**Para quién.** Cualquiera con sesión ve sus tareas. Editar: administración, PM, jefe de equipo y empleado. Crear: administración, PM y jefe de equipo. Borrar y configurar el tablero (carriles, límites WIP): administración y PM.

**Vistas** (selector de la cabecera; la elegida queda en la URL, `?view=`):

| Vista | Para qué |
|---|---|
| **Kanban** (por defecto) | Columnas por estado; arrastrar una tarjeta cambia su estado. Carriles por persona o prioridad, límite WIP por columna, alta rápida por columna y filtro por sprint (con proyecto elegido). Las tareas canceladas no salen en el tablero. |
| **Lista** | Tabla con selección múltiple y edición en bloque (estado, persona, prioridad). |
| **Tabla** | Tabla editable en línea (título, estado, persona, prioridad, horas, avance, fechas); columnas a elegir. |
| **Línea temporal** | Barras por fechas, con la ruta crítica y la línea base. |
| **Calendario** | Las tareas en un mes. |
| **Carga por persona** | Horas asignadas frente al horario de cada persona (con proyecto elegido). |

Las vistas de tabla, línea temporal, calendario y carga se pueden **guardar** con sus filtros; las guardadas pueden ser personales o compartidas (compartir es de administración y PM). Cada persona renombra, comparte y borra las suyas.

**Cómo se usa.**

1. Filtra por proyecto, estado, prioridad, persona, texto, «mías» o «vencidas». Los filtros van a la URL: puedes guardar el enlace.
2. **Nueva tarea**: título, proyecto, persona, prioridad (crítica, alta, media, baja), fechas, horas estimadas, etiquetas y descripción (con editor de IA).
3. Abre una tarea para editarla. Pestañas del detalle: detalle, comentarios (cada uno edita los suyos), documentos e **Historial** (movimientos entre columnas). El detalle enlaza proyecto, épica y sprint, y deja cambiar fase, avance y restricción de fechas. Los estados disponibles son los del flujo del proyecto. **Sugerir persona** y **Estimar esfuerzo** usan la IA.
4. **Auto-planificar** (administración y PM) propone fechas a las tareas sin planificar y las aplica si aceptas.

**Estados y transiciones permitidas.**

| Desde | Puede pasar a |
|---|---|
| Backlog | Por hacer, Cancelada |
| Por hacer | En curso, Hecha, Backlog, Cancelada |
| En curso | En revisión, Por hacer, Hecha, Bloqueada, Cancelada |
| En revisión | Hecha, En curso, Cancelada |
| Bloqueada | En curso, Por hacer, Cancelada |
| Hecha | En curso (reabrir) |
| Cancelada | (estado final) |

**Consejos.**

- Lista y tablero muestran las mismas tareas, hasta 500; si hay más, un aviso dice cuántas se ven («Se muestran N de M»). Filtra por proyecto para trabajar con listas grandes.
- En la edición en bloque, las tareas cuyo salto de estado no está permitido se saltan y el aviso las cuenta.
- `/` lleva al buscador del tablero.
- Los flujos de estados, tipos y campos de cada proyecto se configuran en **Configuración › Proyectos y trabajo** (`/settings/project-workflows`, `/settings/custom-fields`).

### 18.4 Calendario

**Qué es.** Vista mensual (`/calendar`) con vencimientos de tareas, hitos de proyecto, inicio y fin de sprints y ausencias. Se abre desde el icono de calendario de la barra superior.

**Para quién.** Personal interno (capacidad `colaboracion.ver`).

**Cómo se usa.** Cambia de mes con las flechas y filtra por tipo (todo, tarea, hito, sprint, ausencia). Cada evento abre su tarea, hito, sprint o ausencia, y «+N» enseña el día entero. No se crean ni editan eventos desde aquí.

**Consejos.** Carga como mucho 100 tareas por mes y los 20 sprints más recientes de la empresa. El calendario del chat (Google Calendar o Microsoft 365) es otro: ver [37](#37-colaboración-chat-llamadas-y-reuniones).

### 18.5 Documentos

**Qué es.** El gestor documental (`/documents`, nombre visible «Documentos»): árbol de carpetas con permisos que se heredan (y excepciones), tipos documentales con metadatos propios de la empresa, versiones con estado (borrador, en aprobación, vigente, obsoleta), clasificación de la información, papelera, retención y bloqueo legal, enlaces con fichas, aprobación, reserva para editar y resumen con IA. Desde el 30-11-2026 el backend está hecho (F1, migración `222_gestor_documental`) con su **índice y las preguntas con cita** (F2, migración `224_indice_de_conocimiento`) y sus **pantallas** (F3, sin migración). Manual técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) (pantallas: §25).

**Para quién.** Personal interno (`documentos.ver`). Dirección y PM gestionan los tipos documentales y crean carpetas en cualquier sitio (`documentos.gestionar`); la dirección pone permisos en cualquier carpeta, ve y purga la papelera de la empresa y decide qué se hace con lo que vence (`documentos.administrar`). Dentro de cada carpeta y documento manda tu nivel: lector, editor o administrador.

**Cómo funciona.**

1. **Carpetas.** Cada empresa tiene su carpeta raíz y, dentro, «Proyectos» y «Clientes» con una carpeta por ficha. Un documento que subes sin carpeta va a la de su proyecto, a la de su cliente o a la raíz. Para subir a una carpeta concreta tienes que poder editarla.
2. **Permisos que se heredan.** Lo que se concede en una carpeta vale para todo lo que cuelga de ella (subcarpetas y documentos), a una persona, un rol, un departamento o un equipo. La carpeta más cercana manda. **Excepciones**: denegar a alguien en una subcarpeta, o cortar la herencia («no heredar»: desde ahí solo cuenta lo suyo). Lo que se concede o deniega en un documento gana a lo heredado. El autor de un documento siempre lo administra. La dirección y los miembros del proyecto lo ven sin concesión, salvo que sea **restringido**.
3. **Tipos documentales** (Contrato, Entregable, Propuesta, Procedimiento, Requisitos, Acta de reunión, Legal, Otro, y los que cree la empresa): nombre en castellano, inglés y chino, campos propios (texto, número, fecha, sí/no, lista, persona, enlace) con obligatorios, clasificación mínima, retención, qué hacer al vencer, si requieren aprobación (y con qué flujo) y cada cuántos meses se revisan.
4. **Versiones.** Si el documento o su tipo no piden aprobación, la versión que subes es la vigente y la anterior queda obsoleta. Si la piden, nace en borrador y va a aprobación (al flujo del tipo, o a quien administra el documento si no hay flujo); **quien la subió o la envió no la aprueba**. Aprobada, pasa a vigente; rechazada, vuelve a borrador. Cada versión guarda su huella SHA-256.
5. **Clasificación**: público, interno (por defecto), confidencial o restringido. Vale la más alta de la del documento, la de su carpeta y la mínima de su tipo. Lo que está por encima de «interno» no se manda a un proveedor de IA externo (el resumen con IA lo rechaza). Restringido: solo el autor y quien tenga concesión expresa.
6. **Papelera.** Borrar a la papelera (también una carpeta entera) no pierde nada: se restaura con lo que se tiró junto. Pasados 30 días (`DOCUMENTOS_PAPELERA_DIAS`) se purga sola, **salvo lo que tenga un bloqueo legal** (también por carpeta, que cubre toda su rama). **Archivar** sigue siendo otra cosa: el documento se conserva fuera de la lista.
7. **Retención y revisión.** Al vencer la retención (la mayor de la de su tipo y su carpeta), según el tipo el documento va a la papelera, queda pendiente de que la dirección decida (eliminar o conservar más días) o se conserva. Si el tipo pide revisión periódica, el autor recibe un aviso al vencer y marca «Revisado».
8. **Enlaces**: un documento se enlaza con proyectos, clientes, hitos, tareas, tickets, contratos, lecciones, gastos, presupuestos o artículos.
9. **Reservar** bloquea el documento para ti: nadie más puede subir versión, cambiar sus datos, moverlo, mandarlo a la papelera ni archivarlo hasta que lo **Liberes** o caduque la reserva (24 h por defecto, `DOCUMENT_CHECKOUT_HOURS`). Quien administra el documento puede **Forzar liberación**.
10. **Resumen con IA**: solo con texto extraíble y un proveedor configurado, y si la clasificación lo permite.
11. **Buscar y preguntar a los documentos (F2, 30-11-2026).** Cada versión vigente (o la última) se indexa sola al subirla: texto de PDF (y OCR de páginas escaneadas), Word, Excel, PowerPoint, OpenDocument, HTML y texto, en fragmentos que saben su página, párrafo u hoja. `GET /api/v1/conocimiento/buscar` busca por palabras y por significado **solo en lo que puedes leer** (el permiso se aplica antes de ordenar); `POST /api/v1/conocimiento/preguntar` responde **con cita exacta** (documento, versión, página o párrafo) o dice que no tiene información suficiente. Lo **confidencial o restringido nunca va a un proveedor de IA externo**: se responde con una IA local (Ollama) o se dan solo los extractos con su cita. Capacidad `conocimiento.preguntar` (personal interno). «Por significado» son vectores: los del modelo local (`requirements-ml.txt`, que instala `setup`; la imagen Docker no lo trae) o los del proveedor de IA que elija la empresa (`CONOCIMIENTO_VECTORES_PROVEEDOR`); sin pgvector se comparan en Python, y sin ningún modelo de vectores la búsqueda queda en texto completo y la respuesta lo dice (`modo: "texto"`). Detalle: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §15-§24.

**F4 (30-11-2026): una sola búsqueda para todo el conocimiento.**

- **Qué entra en «Buscar y preguntar»**: además de los documentos, los artículos de la base de conocimiento del Service Desk, las páginas de la wiki, las lecciones aprendidas y, **solo si tú lo activas en cada cuaderno**, tus páginas de «Mi cuaderno». Cada resultado respeta el permiso de su pantalla: si no puedes abrir un artículo, una página o una lección, tampoco aparece ni se cita.
- **Papelera de carpetas**: la papelera tiene ahora *Documentos* y *Carpetas*. Si restauras un documento cuya carpeta sigue en la papelera, eliges **restaurar también la carpeta** o **dejarlo en la raíz**.
- **Valorar respuestas**: bajo cada respuesta, *Útil* / *No útil* (con un comentario si quieres). Una respuesta no útil, o una pregunta sin respuesta, queda como pregunta pendiente en la calidad de la base de conocimiento ([24.10](#2410-base-de-conocimiento-y-su-bucle-de-calidad)).
- **Marca de agua**: lo confidencial o superior (ajuste *Marca de agua desde* en Configuración › Documentos) se ve con tu nombre, correo, fecha y clasificación encima de la vista previa y se descarga en PDF con esa marca en cada página.
- **Configuración › Documentos** (dirección): *Salud del índice* (qué hay indexado, pendiente o fallido) y *Reindexar todo*.
- **Búsqueda general** (`/search`): grupo *Documentos* con lo del índice común; **Nexus Agent**: las citas se pulsan y abren el documento, el artículo, la página o la lección.
- Las fichas (proyecto, cliente, ticket, tarea) leen sus documentos por los **enlaces** del documento: un documento puede estar enlazado con varias fichas.

**F5 (30-11-2026): portal, vídeo y audio, y más protección.**

- **Vídeo y audio**: al subir una grabación se transcribe sola (con el reconocimiento de voz propio; lo confidencial, solo en un servidor de la empresa). Mientras tanto, la ficha dice *Transcripción pendiente*. Las respuestas citan el **minuto exacto** y, al pulsar la cita, el reproductor salta ahí. En la ficha ves la transcripción por fragmentos (pulsa uno para ir a ese momento), puedes pedir *Transcribir de nuevo* (si editas el documento) o *Borrar* la transcripción (si lo administras; la voz es un dato personal).
- **Marca de agua también en imágenes y documentos de Office** (estos bajan como PDF marcado). Lo confidencial o superior ya no tiene enlace directo de descarga: se baja desde la ficha, con tu sesión.
- **Portal de clientes**: en *Wiki y conocimiento*, pestaña **Preguntar**: el cliente pregunta en su idioma sobre lo que tiene publicado (base de conocimiento pública, wiki del portal y documentos del portal de sus proyectos) y la respuesta trae citas que se abren en el portal. Se activa o desactiva en Configuración › Documentos.
- **Nexus** numera todas las citas de una respuesta en una sola serie; **NexusAssist** (el panel lateral) cita también documentos, wiki, lecciones y cuaderno con [1], [2]… y abre el artículo de la KB que cita.
- **Hitos**: botón **Documentos** en cada hito, con su pestaña de documentos y subida directa.
- Detalle técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.

**Pantallas (F3, 30-11-2026).**

- **Explorador** (pestaña por defecto de `/documents`): árbol de carpetas a la izquierda («Todos los documentos» arriba; el candado marca una carpeta que corta la herencia). Sobre la lista: la ruta de la carpeta, su clasificación y sus acciones (**Nueva carpeta**; con nivel de administrador, **Ajustes** —nombre, tipo por defecto, clasificación, retención, heredar o no—, **Permisos**, **Mover** y **A la papelera**; las carpetas del sistema no se mueven ni se tiran). «Vinculado con» enseña los documentos de un proyecto o de un cliente. Filtros: buscador (título y etiquetas; con 3 letras o más, también **en el contenido** con la búsqueda híbrida, y cada resultado abre el documento en la página citada), tipo, clasificación, estado de la versión, etiquetas y vista lista o rejilla. Con documentos marcados: **Mover**, **Clasificar** y **A la papelera** (dice cuántos fueron bien y cuántos no).
- **Subir** (botón de la cabecera): fichero, título, carpeta, tipo (los campos de metadatos salen del tipo, con sus obligatorios), clasificación, etiquetas y aprobación. Si eliges confidencial o estrictamente confidencial, avisa de que no irá a una IA externa.
- **Ficha del documento** (panel lateral al pulsar uno): tipo, carpeta, clasificación efectiva, estado y reserva; **Descargar**, **Reservar/Liberar** (forzar, quien lo administra), **Resumen con IA** (desactivado si la clasificación no lo permite, con el aviso), **Mover** y **A la papelera**. Pestañas: **Vista previa** (un PDF abre la página citada), **Versiones** (estados; **Enviar a aprobación**, **Aprobar/Rechazar** —desactivado para quien subió la versión: separación de funciones— o el paso del flujo, **Retirar** la vigente, subir versión con nota), **Metadatos** (título, descripción, tipo y su formulario, clasificación propia frente a la efectiva, etiquetas, resumen con IA), **Acceso** («quién puede ver esto y por qué»: tu nivel y su motivo, el autor, las concesiones del documento —se dan y quitan aquí, con «denegar» y caducidad—, las de cada carpeta del camino hasta la que corta la herencia y los accesos implícitos), **Enlaces** (proyecto, cliente, ticket, tarea…), **Ciclo de vida** (revisión periódica y «Marcar como revisado», retención y, para la dirección, la disposición: eliminar o conservar N días; estado en el índice y **Reindexar**), **Historial** (la auditoría del documento; con `empresa.administrar`) y **Preguntar** (solo sobre ese documento).
- **Papelera**: la mía y, con `documentos.administrar`, la de la empresa (con **Vaciar**), de documentos y (F4) de carpetas. **Restaurar** devuelve el documento a su carpeta; si la carpeta sigue en la papelera, preguntas si se restaura con ella o va a la raíz. **Borrar del todo** respeta el bloqueo legal.
- **Preguntar** (capacidad `conocimiento.preguntar`): un chat como los demás (tus preguntas a la derecha); cada respuesta lleva sus citas (documento, versión, página, párrafo, clasificación y extracto) y al pulsarlas se abre el documento en ese sitio. Si no hay información suficiente lo dice; si lo encontrado pasa del tope de IA externa y no hay IA local, da solo los extractos con su aviso. A la izquierda, tus preguntas anteriores.
- **Pestaña Documentos de proyecto, cliente, ticket y tarea**: el mismo explorador, sin árbol, con los documentos de la ficha (la carpeta del cliente; los del proyecto, ticket o tarea), y **Subir** los deja en su carpeta.
- **Configuración › Empresa y marca › Documentos** (`documentos.gestionar`): días en la papelera, clasificación por defecto y tope para la IA externa (los cambia quien administra la empresa); **tipos documentales** (nombres y descripciones en castellano, inglés y chino, campos de metadatos con sus etiquetas en los tres idiomas, clasificación mínima, retención, disposición, aprobación con su flujo y revisión periódica; borrar uno con documentos lo desactiva) y el **tipo por defecto de cada carpeta**.

**GRC.** Todo queda en la auditoría encadenada (altas, cambios, permisos, clasificación, estados de versión, papelera, purga, disposición, revisión y, desde F2, cada búsqueda y cada pregunta con sus citas, sin el texto). La copia RGPD de una persona incluye los documentos que creó, las versiones que subió, sus permisos, sus accesos y sus preguntas a los documentos; la supresión quita sus permisos personales y sus preguntas. Retención y bloqueo legal también para fragmentos del índice y preguntas. Procesos BPM: «Aprobación de documento», «Revisión periódica de documento» y «Disposición al fin de la retención» ([docs/BPM.md](docs/BPM.md) §10).

**Consejos.** Los justificantes de ausencias no aparecen aquí: viven en la propia ausencia, con su acceso restringido (ver [22](#22-ausencias)). Tras actualizar, nadie ve más que antes: los permisos por carpeta los decide la empresa.

**Adjuntos de los módulos (01-12-2026, D-27, migración 257).** Los justificantes de gasto, los adjuntos del cuaderno, del chat interno, del chat del portal y del chat en vivo, los documentos publicados en el portal del cliente y los documentos de proveedor son documentos del gestor **propiedad de su módulo** (mismos ids; los ficheros siguen donde estaban, sin copiarse). No aparecen aquí (ni en la búsqueda, el índice o la papelera): los ve cada módulo con su permiso de siempre y sus pantallas no cambian. Sí comparten con el gestor la clasificación y la marca de agua al descargarlos, la retención y el bloqueo legal por tipo, y el borrado de sus ficheros al confirmar ([docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §28).

---

## 19. Mi cuaderno

**Qué es.** Un cuaderno de notas tipo OneNote dentro de la aplicación (`/notebook`): cuadernos, secciones de colores, páginas y subpáginas, con texto rico, casillas de tarea, etiquetas, enlaces vivos a tareas y tickets, dibujo, voz, IA opcional y edición compartida. **Privado por defecto.**

**Para quién.** Toda persona con sesión de operador, internos y externos (capacidad `cuaderno.usar`). No es para los usuarios del portal de clientes. Configurarlo: administración (`cuaderno.config`).

### 19.1 Dónde está

- Página completa: **Mi trabajo › Mi cuaderno** (`/notebook`), con el árbol a la izquierda y el editor a la derecha.
- **Panel rápido**: icono de cuaderno de la barra superior. Notas rápidas y páginas recientes desde cualquier pantalla.
- Casillas y etiquetas pendientes: pestaña **Tareas y etiquetas** del cuaderno, pestaña **Mi cuaderno** de la bandeja y bloque **Pendiente en mis notas** de Mi día.

### 19.2 Cómo se usa

1. Crea un **cuaderno**, dentro **secciones** (pestañas de color) y en ellas **páginas**. Una página puede tener subpáginas.
2. Ordena arrastrando, o con el menú de cada elemento: Subir, Bajar, Convertir en subpágina, Sacar de la subpágina, Mover a otro cuaderno.
3. Escribe: títulos, listas, tablas, resaltado, enlaces, **casillas de tarea** (con fecha y aviso opcionales) y **etiquetas** (Pendiente, Importante, Pregunta, Idea, Llamar a…, Crítico, y las tuyas propias).
4. Se **guarda solo** a los 1,2 s de dejar de escribir. El indicador dice «Guardado · hora», «Guardando…», «Sin conexión: guardado en este equipo» o «No se pudo guardar».
5. **Enlaces vivos**: `#` busca tareas, tickets, proyectos y clientes; `@` busca personas. El enlace muestra el estado actual. Quien no tenga permiso para ver el objeto ve «Sin acceso».
6. **De nota a acción**: selecciona texto (o pon el cursor en una casilla) y pulsa el rayo. Puedes crear una tarea, un ticket, una solicitud de demanda, una idea de cartera o un recordatorio de calendario. El objeto creado enlaza a la nota y la nota al objeto. Solo salen las opciones que tu rol permite.
7. **Plantillas**: cuatro de fábrica (acta de reunión, seguimiento de cliente, 1:1, lluvia de ideas) y las que añada la empresa.
8. **Adjuntos, imágenes y dibujo** a mano alzada o con lápiz.
9. **Voz**: graba y transcribe (si la empresa lo permite). El audio no se guarda salvo que lo pidas.
10. **IA** (si la empresa la activa): resumir, extraer tareas y ordenar ideas. Solo se envía el texto de esa página y tú decides si insertas la respuesta.
11. **Desde una reunión**: en el detalle de una reunión, **Enviar a mi cuaderno** crea una página con asistentes, resumen, decisiones, preguntas y acciones como casillas.
12. **Exportar** una página, sección o cuaderno a Markdown o PDF.
13. **Papelera**: borrar manda a la papelera; desde ahí se restaura o se borra del todo. Se vacía sola pasados los días que fije la empresa (salvo bloqueo legal).

### 19.3 Compartir

- Solo el dueño comparte. Se comparte un **cuaderno entero o una sección** con una persona, un equipo o un departamento, en **lectura** o **edición**. Las notas rápidas no se comparten.
- La persona recibe un aviso. Varios pueden editar la misma página a la vez.
- Configuración decide con qué tipos de destinatario se puede compartir. No se puede compartir con otra empresa.
- El dueño puede compartir un cuaderno, en lectura, con **sus propios agentes de código** (MCP), si la empresa lo permite: ver [39. MCP](#39-mcp-agentes-de-código-externos).

| | Dueño | Compartido en edición | Compartido en lectura | Cualquier otro |
|---|---|---|---|---|
| Ver y buscar | sí | sí | sí | no |
| Escribir, adjuntar, dibujar, voz, nota→acción | sí | sí | no | no |
| Compartir, renombrar o borrar el cuaderno | sí | no | no | no |
| Exportar | sí | sí | sí | no |
| Papelera | sí | no | no | no |

### 19.4 Privacidad, baja y acceso excepcional

- **Nadie más** ve un cuaderno: ni la dirección, ni el superadministrador. Lo que no puedes ver responde como si no existiera.
- **Índice de búsqueda** (F4 del gestor documental, 30-11-2026): en el menú de cada cuaderno tuyo, *Índice de búsqueda* → *Incluir en el índice de búsqueda*. Está **apagado** por defecto. Encendido, sus páginas salen en la búsqueda común de Documentos y en sus preguntas, **solo para quien ya puede leerlas** (tú y con quien lo compartas). Al apagarlo salen del índice. Solo lo cambia el dueño y queda en la auditoría.
- **Sin conexión**: el navegador guarda las últimas páginas abiertas y los cambios pendientes, en una base propia de cada persona y empresa. Si al volver la red la página cambió, lo escrito sin red se guarda como página nueva «(copia sin conexión)»: no se pierde nada.
- **Baja de una persona** (política en **Configuración › Personas y jornada › Mi cuaderno**, `/settings/cuaderno`): `transfer` (por defecto, pasan a su responsable con la marca «transferido de»), `trash` (a la papelera) o `keep` (se conservan). Lo compartido con ella se quita siempre.
- **Acceso excepcional** (administración, `cuaderno.acceso_excepcional`): descargar los cuadernos de una persona solo con un bloqueo legal activo que la identifique o una solicitud RGPD suya en curso, más una justificación. Queda auditado con el motivo.
- La auditoría registra altas, compartidos, exportaciones, papelera y accesos, **nunca** el texto de las notas. Copia y supresión RGPD incluyen los cuadernos. Ver [15. GRC](#15-grc-auditoría-retención-rgpd-y-cumplimiento).

**Configuración** (administración): etiquetas por defecto, plantillas, política de baja, días de papelera, IA, voz y con quién se puede compartir, en `/settings/cuaderno`.

**Más detalle.** [docs/CUADERNO.md](docs/CUADERNO.md).

---

## 20. Proyectos y planificación

La categoría **Proyectos y planificación** del menú reúne la cartera, los proyectos y todo lo que se planifica y controla en ellos. Algunas pantallas de análisis (valor ganado, cartera, burnup) están en **Analítica y BI**. Esta sección las agrupa por lo que se hace con ellas.

**Para quién**, en general:

| Capacidad | Roles | Qué abre |
|---|---|---|
| `proyectos.ver` | todos | Proyectos (`/projects`, cada uno los suyos) |
| `proyectos.trabajo` | personal interno | Sprints, RACI, Registro de cambios, UAT, Gantt, Gantt de épicas, Épicas, Dependencias, Lecciones aprendidas |
| `proyectos.panel` | administración, PM, jefe de equipo | Panel de proyectos (salud del portfolio) |
| `proyectos.gobierno` | administración, PM | Riesgos, Control de cambios, Entregables, Integración Git, Firma electrónica |
| `analitica.ver` | administración, PM | EVM — Valor ganado, Cartera de proyectos, Burnup y velocidad, Flujo acumulado, Riesgo del proyecto |
| `cartera.usar` / `cartera.gestionar` | interno / administración, PM | Proponer / decidir en Propuestas de cartera |
| `ia.ver` | administración, PM | IA de planificación de sprint |

Abrir una pantalla no siempre permite escribir en ella: crear y editar proyectos, épicas, dependencias o mover barras del Gantt es de administración y PM; sprints, RACI, UAT y registro de cambios, de los responsables (administración, PM, jefe de equipo, RR. HH.).

### 20.1 Cartera: de la idea al proyecto

**Panel de proyectos** («Salud del portfolio», `/projects-dashboard`). KPIs de la cartera: total y activos, críticos y en riesgo, riesgos abiertos, tareas vencidas, % a tiempo, consumo de presupuesto, proyectos por tipo y estado, y la lista de críticos. Cada proyecto abre su ficha y las cifras y los estados llevan a su lista; las barras por tipo son informativas.

**Propuestas de cartera** (`/portfolio/intake`): entrada de ideas a la cartera con puntuación y fases (stage-gate).

1. Cualquier interno **propone** una iniciativa (también desde una nota del cuaderno). Cada propuesta abre su ficha, donde se edita mientras no esté en revisión, aprobada o convertida.
2. Se **puntúa** con los criterios ponderados de la empresa.
3. Pasa por **fases**; cada fase la decide el motor de aprobaciones con su flujo (o administración/PM en pantalla si no hay flujo). Hace falta la puntuación mínima de la fase (o `PORTFOLIO_MIN_SCORE_TO_ADVANCE`).
4. Aprobada, se **convierte en proyecto** (con su plantilla si la tiene), eligiendo el nombre y el jefe de proyecto. La pantalla compara las horas pedidas por rol con las libres del equipo.

Criterios y fases: **Configuración › Proyectos y trabajo › Entrada a la cartera** (`/settings/cartera`).

**Cartera de proyectos** (`/portfolio`, en Analítica y BI): la vista de análisis de la cartera.

**Demanda** (`/demand`): el flujo de demanda configurable tiene su propia sección, [31. Flujo de demanda](#31-flujo-de-demanda).

### 20.2 Proyectos y ficha de proyecto

**Lista de proyectos** (`/projects`). Vistas: Tarjetas (por defecto), Lista (columnas ordenables), Gantt (de la cartera o de un proyecto) y Plantillas. Filtros por texto y estado.

**Crear un proyecto** (administración y PM): nombre, código, tipo, cliente, PM, fechas, presupuesto, tipo de facturación (la cuota recurrente pide día de facturación de 1 a 28) y departamento. Al elegir cliente o tipo aparecen las **lecciones aprendidas** que aplican.

**Ficha de proyecto** (`/projects/:id`): es el centro del proyecto. Pestañas:

| Pestaña | Qué contiene |
|---|---|
| Resumen | Datos del proyecto. **Editar** abre el formulario completo: jefe de proyecto, horas, tarifa, etiquetas y fin real incluidos |
| Tareas | Las vistas de trabajo de [18.3](#183-tareas), fijas en el proyecto |
| Gantt | El Gantt del proyecto con sus paneles (ver 20.3) |
| Sprints | Los sprints del proyecto |
| Presupuesto y finanzas | Solo quien gestiona el proyecto |
| Valor ganado | KPIs y curva S (solo gestión) |
| Hitos y facturación | Hitos facturables (solo gestión) |
| Equipo | Miembros: añadir, editar (papel, dedicación, fechas y notas) y quitar (administración y PM) |
| Riesgos | Riesgos del proyecto: abrir, crear y editar |
| RACI, UAT | Las pantallas globales, fijas en el proyecto |
| IA | Salud y riesgo de retraso, simulación, estimación de horas, persona sugerida |
| Documentos | Documentos del proyecto |
| Lecciones | Lecciones que aplican y las propias |
| Recursos técnicos | Licencias y equipos del proyecto |

**Plantillas.** **Guardar como plantilla** en la ficha crea una plantilla desde el proyecto (fases, tareas con rol y duración, dependencias, riesgos, entregables). Al aplicarla, el proyecto nuevo sale ya planificado. Se gestionan en **Configuración › Proyectos y trabajo › Plantillas de proyecto** (`/settings/project-templates`) y en la vista Plantillas de `/projects`. Cada plantilla se abre entera y se edita o borra; los proyectos ya creados con ella no cambian. El detalle de un proyecto en `/projects` permite crear y editar sus **fases**.

**Estados de proyecto:** planificación, activo, en espera, pausado, completado, cerrado, cancelado, archivado. Un proyecto completado, cerrado, cancelado o archivado no admite horas nuevas.

### 20.3 Planificar: Gantt, dependencias, épicas, sprints

**Gantt** (`/gantt`). Elige un proyecto (o todos; se cargan hasta 300 tareas).

1. Arrastra una barra para cambiar fechas; `Mayús`+arrastrar de una barra a otra crea una dependencia fin-inicio (administración y PM).
2. Con un proyecto elegido, debajo del gráfico:
   - **Camino crítico**: fechas tempranas y tardías, holgura total y libre, restricciones y **Replanificar**.
   - **Dependencias**: fin-inicio, inicio-inicio, fin-fin e inicio-fin, con desfase, más vínculos informativos.
   - **Líneas base**: congelar el plan, elegir la vigente y comparar con hoy o entre dos.
   - **Nivelación** (administración y PM): propone retrasar tareas no críticas dentro de su holgura para no sobrecargar a nadie; nunca alarga el proyecto.
3. **Auto-planificar** propone fechas con IA.

El calendario de cada persona sale de su horario efectivo (turnos, jornadas, festivos y ausencias, ver [22.3](#223-turnos-jornadas-y-horario-efectivo)). Días laborables de la empresa, holguras y recálculo automático: **Configuración**, grupo de proyectos (`PLANNING_WORKDAYS`, `PLANNING_CRITICAL_FLOAT_DAYS`, `PLANNING_AUTO_RECALCULATE`).

**Dependencias** (`/dependencies`): crear, editar (tipo y desfase) y borrar dependencias entre tareas de un proyecto con tipo y desfase; marca las tareas bloqueadas. Una dependencia que cerraría un ciclo se rechaza.

**Épicas** (`/epics`, «Épicas»): épicas por proyecto (título, color, prioridad, fechas, estado), vista de roadmap y ficha con el avance y sus tareas, que se abren desde ella.
**Gantt de épicas** (`/epic-gantt`): el roadmap como línea temporal, con dependencias entre épicas (FS, SS, FF o «relacionada», con desfase), que se editan sin borrarlas.

**Sprints** (`/sprints`):

1. Elige proyecto y crea un sprint (nombre, objetivo, fechas).
2. Añade tareas del backlog.
3. **Iniciar** (solo uno activo por proyecto; guarda los puntos planificados).
4. **Cerrar**: cuenta los puntos hechos, calcula la velocidad y devuelve al backlog lo no terminado.
5. Anota la **retrospectiva**. Los sprints terminados se abren con ella y con sus tareas; los demás se editan.

**IA de planificación de sprint** (`/sprint-planning`): propone el contenido de un sprint con las tareas «por hacer» del proyecto y una capacidad en puntos (prioridad primero, tareas pequeñas antes). Aceptar el plan añade sus tareas al sprint elegido. Los planes guardados conservan su razonamiento y sus tareas.

**Burnup y velocidad** (`/sprint-charts`) y **Flujo acumulado** (`/cumulative-flow`), en Analítica y BI, muestran la evolución de los sprints y del flujo.

### 20.4 Ejecutar: hitos, entregables, RACI, UAT, registro de cambios, wiki, Git

- **Entregables** (`/deliverables`): entregables formales por proyecto (o vista de todos), con fecha, responsable, contacto del cliente y criterios de aceptación. Estados: planificado, en curso, en revisión, entregado, aceptado, rechazado. **Aceptar** y **Rechazar** solo sobre uno entregado. Su ficha lleva el enlace al documento. La descripción la ve el cliente en el portal.
- **Hitos y facturación**: pestaña de la ficha de proyecto y `/milestone-billing` (ver [32](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos)).
- **Matriz RACI** (`/raci`): por proyecto, elemento (entregable, hito, fase o libre) × persona × papel (R, A, C, I). El papel se cambia en la celda, sin quitar a la persona. Es documental: no da permisos ni dispara avisos.
- **UAT — Aceptación de usuario** (`/uat`): casos de prueba por proyecto (pasos, resultado esperado, prioridad, tarea, persona) y su ejecución (pendiente, superado, fallido, bloqueado, omitido). **Exportar para el cliente** genera el informe.
- **Registro de cambios** (`/changelog`): notas de versión por proyecto, a mano o **Generar** desde las tareas terminadas en un periodo.
- **Wiki** (`/wiki`): espacios y páginas por bloques, versiones (se leen antes de restaurarlas), comentarios, etiquetas, búsqueda y edición simultánea. Leer y buscar: personal interno; crear y editar espacios y páginas: administración y PM. Un espacio con páginas no se elimina.
  Las etiquetas de la wiki, las propias del cuaderno y las de los documentos son un solo modelo con su ámbito
  (catálogo del espacio, privadas de una persona, texto libre) y se pintan con la misma pieza (01-12-2026, migración
  244, [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-26).
  Desde el 30-11-2026 sus páginas están en la búsqueda común de Documentos (con el permiso del espacio) y `/wiki?page=<id>` abre una página.
- **Integración Git** (`/git`): pull/merge requests y despliegues que llegan de GitHub y GitLab por webhook. Un PR se enlaza a la tarea cuyo código (`PROY-123`) lleva en la rama o el título; al fusionarse, la tarea pasa a hecha si su estado lo permite. Webhooks y secreto: **Configuración › Integraciones › Git** (`/settings/git`). El flujo completo de ticket a PR está en [40. Del ticket al PR](#40-del-ticket-al-pr).
- **Firma electrónica** (`/esign`): ver [9. Integraciones](#9-integraciones-y-pruebas-de-conexión).

### 20.5 Controlar: riesgos, cambios, valor ganado, lecciones

- **Riesgos** (`/risks`): registro por proyecto y vista de cartera. Cada riesgo abre su ficha; la matriz y las cifras filtran. Probabilidad (muy baja a muy alta) × impacto (despreciable a crítico) dan la puntuación y el nivel. Respuesta, plan de mitigación y contingencia, responsable, fecha de revisión, coste e impacto en plazo. Estados: identificado, en análisis, mitigando, en seguimiento, cerrado, materializado. **Riesgo del proyecto** (`/risk-scores`, Analítica y BI) da la puntuación por proyecto: una sola, con dos componentes (estado actual por reglas y previsión de desvío) y un solo semáforo, el peor de los dos; la leen también el panel de BI, Nexus y la alerta **Riesgo de proyecto** (umbral por empresa en Configuración › Alertas) (01-12-2026, migración 254, [DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-32).
- **Control de cambios** (`/changes`): peticiones de cambio de alcance, coste o plazo. Borrador → **Enviar** → revisión (aprobada o rechazada) → **Implementar**. Pestaña de pendientes (administración y PM) y pestaña **CAB y ventanas**: los miembros leen la ficha del cambio y votan, y administración cierra (una decisión contra la mayoría o con empate pide motivo, que queda en la auditoría). Administración crea, edita y borra las **ventanas** y programa en ellas los cambios aprobados; con cambios programados, una ventana no se borra. Los impactos son informativos: aprobar no cambia presupuesto ni fechas.
- **EVM — Valor ganado** (`/evm` y pestaña de la ficha): presupuesto a la conclusión de la línea base vigente (o del presupuesto), valor planificado, valor ganado por el avance real de cada tarea, índices y curva S diaria (`EVM_SNAPSHOTS_ENABLED`).
- **Lecciones aprendidas** (`/lessons`):
  1. **Pendientes de capturar**: proyectos, problemas, incidentes graves y sprints cerrados sin lección. **Capturar lección** abre el formulario con los hechos medidos y, si está activa, una propuesta de la IA.
  2. Un validador la **valida** o la **archiva**.
  3. Las lecciones validadas se recomiendan donde se actúa (al crear un proyecto, en su pestaña Lecciones y en el ticket) con el motivo.
  4. Cada recomendación se valora: **Útil**, **Aplicada**, **No aplica**; la pestaña de indicadores lo mide.
  5. **Acciones de mejora** con responsable y fecha.
- **PIR del proyecto** (pestaña *PIR* de la ficha): la revisión posterior a la implantación (PMBOK). Se programa
  sola al completar el hito marcado como **puesta en marcha** (go-live) y/o al cerrar el proyecto, si es obligatoria
  para su tipo (por defecto, opcional). Compara los beneficios conseguidos con los previstos (los del caso de
  negocio), recoge la satisfacción de los interesados y crea acciones (tareas) y lecciones. Ver
  [24.8](#248-cambios-rfc-cab-y-cambios-estándar) y [docs/PIR.md](docs/PIR.md).

### 20.6 Recursos del proyecto

La planificación de personas (capacidad, previsión, planificador visual, nivelación entre proyectos) se explica en [23. Personas y recursos](#23-personas-y-recursos). Lo que mira un proyecto: la pestaña Equipo de la ficha, la vista **Carga por persona** de Tareas y la
**Nivelación** del Gantt.

**Consejos.**

- Trabaja desde la ficha del proyecto: Gantt, sprints, RACI y UAT ya vienen filtrados.
- Congela una línea base antes de replanificar; así el valor ganado y la línea temporal comparan contra lo acordado.
- Ajustes del grupo de proyectos (holguras, nivelación, valor ganado, cartera): lista completa en [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md).

---

## 21. Imputaciones y partes de horas

**Qué es.** El registro de horas trabajadas por proyecto y tarea, el cronómetro y el parte semanal que se envía a aprobar. Pantalla **Tiempo** (`/time`) con tres pestañas.

**Para quién.** Imputar y enviar el parte: cualquiera con sesión. Ver y aprobar los partes del equipo: responsables (administración, PM, RR. HH.; la revisión la puede hacer también un jefe de equipo).

| Pestaña | También en | Para qué |
|---|---|---|
| **Registrar** | `/imputar` | Imputar, editar y borrar horas |
| **Cronómetro** | `/timer` | Medir el tiempo y crear la imputación al parar |
| **Semana** | `/timesheets` | Parte semanal: enviar, y aprobar, rechazar o devolver (responsables) |

La pestaña elegida no queda en la URL: para enlazar directamente usa `/timer` o `/timesheets`.

### 21.1 Imputar horas

1. Abre **Tiempo › Registrar** (o **Imputar horas** en Mi día, o **+ › horas** en la barra).
2. Elige proyecto, tarea, fecha y horas, y guarda.
3. La rejilla de la semana muestra lo imputado; cada entrada se puede editar o borrar. Al pulsar un día se ven y se corrigen las suyas.

**Reglas que aplica el servidor.**

- Solo se imputa en proyectos donde eres PM, miembro o persona asignada a la tarea.
- Como mucho 24 h por día.
- No en proyectos completados, cerrados, cancelados o archivados.
- No en fechas anteriores al **bloqueo de periodo**: los días que fija `DEFAULT_IMPUTATION_LOCKOUT_DAYS` (14 por defecto, por empresa).
- Hace falta una tarifa o perfil de coste vigente (salvo externos): sin ella el aviso es «sin tarifa horaria». La pone RR. HH. en **Configuración › Finanzas › Estructura de coste** (ver [23](#23-personas-y-recursos)).
- Una entrada aprobada, o de un parte enviado o aprobado, solo la cambia administración.

Cada hora guarda su coste del día (tarifa × horas, en la moneda de la empresa): cambios de salario posteriores no recalculan lo ya imputado.

### 21.2 Cronómetro

**Iniciar**, **Pausar**, **Reanudar**, **Parar** (crea la imputación) o **Cancelar** (no la crea). Mientras corre, la barra superior muestra el tiempo, el proyecto y la tarea en cualquier pantalla.

### 21.3 Parte semanal y aprobación

1. En **Semana**, revisa la semana y pulsa enviar. Una semana vacía no se envía.
2. El responsable la ve en sus pendientes, la revisa línea a línea y la **aprueba**, la **rechaza** o la **devuelve** con
   lo que hay que cambiar. Los partes ya resueltos se abren en solo lectura.
3. Un parte rechazado o devuelto se corrige y se reenvía (los dos quedan como «rechazado»; las notas dicen cuál).

Estados: borrador → enviado → aprobado o rechazado; rechazado → enviado. Aprobar marca como aprobadas las horas de esa semana.

**Recordatorio.** Cada día, a la hora local de la empresa (`NOTIFICATIONS_MISSING_IMPUTATIONS_TIME`, 18:00 por defecto), se avisa a quien no ha imputado y tenía trabajo ese día según su horario.

### 21.4 Horas desde tickets

Las horas que un agente registra en un ticket del Service Desk que pertenece a un proyecto pasan a su parte si está activo el ajuste `SD_TIME_TO_TIMESHEET`. Ver [24. Service Desk](#24-service-desk).

### 21.5 Horas extra y trabajo fuera de horario

**Qué es.** Peticiones de horas extra con reglas y aprobación (`/overtime`, «Horas extra», en Mi trabajo). El módulo está **activo por defecto** con control «avisar» al imputar.

**Para quién.** Pedir: cualquiera con sesión. Pedir para el equipo, gestión y resumen: responsables (`horas_extra.gestionar`). Configurar y liquidar: administración y RR. HH. (`horas_extra.config`).

**Cómo se usa.**

1. **Pedir horas extra**: antes de hacerlas (petición previa) o después (declaración). Fecha, franja u horas, motivo, proyecto y ticket opcionales, sustituto y tipo de día (laborable, fuera de franja, festivo, no laborable, guardia). La vista previa dice qué reglas aplican.
2. Elige la compensación entre las que permita la empresa: pago, bolsa de horas o ninguna.
3. Se aprueba con el flujo configurado; sin flujo, decide su responsable, RR. HH. o administración. Quien aprueba puede autorizar menos horas de las pedidas. Nadie decide lo suyo.
4. Pestañas: **Mis horas extra**, **Por aprobar** y, para responsables, **Gestión** y **Resumen** (frente a umbrales y presupuestos).

**Control al imputar** (si imputas más que tu horario sin autorización): `ninguno`, `avisar` (aviso a ti y a tu responsable), `regularizar` (crea una declaración pendiente) o `bloquear` (no deja guardar).

Configuración: **Configuración › Personas y jornada › Horas extra** (`/settings/horas-extra`). Los límites (por ejemplo, máximo anual, diario, descanso entre jornadas) son reglas del motor de políticas; **Cargar ejemplos** crea borradores con el máximo legal español de 80 h/año pagadas.

**Consejos.** Las horas extra con compensación en bolsa alimentan la bolsa de horas de [22.2](#222-saldos-y-bolsa-de-horas).

---

## 22. Ausencias

**Qué es.** Vacaciones, permisos y bajas gobernados por reglas (`/absences`, «Ausencias»): tipos configurables, por días, medios días u horas, saldos y bolsa de horas, turnos y cupos con lista de espera, aprobación por niveles y documentos (por ejemplo, el parte de baja).

**Para quién.**

| Qué | Quién |
|---|---|
| Pedir y ver las propias | Cualquiera con sesión |
| Decidir (**Por decidir**) | Responsables: administración, PM, jefe de equipo, RR. HH. (y quien tenga un paso en el flujo, desde [Aprobaciones](#36-aprobaciones)) |
| Cuadrante y cobertura | Administración y RR. HH. (`ausencias.config`) |
| Configurar tipos, turnos, jornadas, festivos | Administración y RR. HH., en Configuración |

Pestañas de `/absences`: **Mis ausencias**, **Calendario y cobertura**, **Por decidir** y, para quien planifica, **Cuadrante** y **Cobertura**.

### 22.1 Pedir una ausencia

1. Pulsa **Pedir ausencia**.
2. Elige el tipo, las fechas y el modo que el tipo permita: **días**, **medios días** u **horas** (por horas, una franja de inicio y fin válida para cada día del rango). Añade turno, sustituto, motivo y los documentos que tengas.
3. La columna de la derecha es una **vista previa en vivo**: días u horas que cuentan con su turno, saldo antes y después, plazas libres por día y turno (y tu puesto en la lista de espera), aprobaciones necesarias, documentos que se pedirán con su plazo, cobertura y avisos o bloqueos.
4. Pulsa **Pedir** (o **Pedir y entrar en lista de espera** si no hay plaza).

**Qué puede pasar.**

- Un bloqueo de una regla, falta de sustituto obligatorio, ningún día laborable, saldo negativo o solape con otra ausencia: error y no se guarda.
- Sin plaza en el cupo: queda **en lista de espera** (o rechazada, si la regla bloquea). Al liberarse una plaza, la primera petición que cabe entera sube sola.
- Con plaza: **pendiente** y se abre la aprobación. Si el tipo no requiere aprobación, queda aprobada al momento.

**Seguimiento.** En **Mis ausencias**: estado (pendiente, aprobada, rechazada, cancelada, en espera con puesto), línea de tiempo, documentos con versiones, lo que falta entregar y su plazo.
**Editar** mientras está pendiente o en espera; **Cancelar** hasta que se rechace (una aprobada que ya empezó no se cancela).

### 22.2 Saldos y bolsa de horas

- Cada tipo descuenta de las **vacaciones**, de un **cupo propio** o de la **bolsa de horas**, en días u horas, por periodo (año, semestre, trimestre, mes o ninguno), con **arrastre** limitado, **caducidad** y **prorrateo** por fecha de alta. Se consume primero lo que caduca antes.
- Un día de vacaciones vale las horas del turno de **esa persona** ese día, no 8 fijas.
- La **bolsa de horas** se alimenta del exceso imputado sobre el horario (con factores por tipo de día, umbral y topes). Se recalcula cada día (`HOUR_BANK_RECALC_DAYS`) o con **Recalcular**.
- RR. HH. ajusta cualquier saldo con un motivo (queda auditado).

### 22.3 Turnos, jornadas y horario efectivo

El **horario efectivo** de cada persona y día es la única fuente para ausencias, capacidad, planificador y recordatorios. Se decide así, de mayor a menor prioridad:

1. un cambio puntual de ese día en el cuadrante (turno o libre);
2. su rotación de turnos;
3. la **jornada** que tenga asignada (por día de la semana, con tramos y pausa; asignable a la empresa, una sede, un departamento, un equipo, un grupo o la persona; permanente, entre fechas o cada año, como la jornada de verano);
4. la jornada de la empresa (`PLANNING_WORKDAYS`, `DEFAULT_WORKDAY_START` y sus horas semanales).

De ahí se quitan los festivos de la empresa y de **su sede** (salvo turnos que trabajan festivos), los días fuera de contrato de un externo y sus ausencias. Un turno puede ser partido y cruzar la medianoche. **La semana laboral es configurable**: no se supone de lunes a viernes.

### 22.4 Decidir

1. **Por decidir** lista las peticiones en las que te toca: con el **porqué** (las reglas que se cumplieron), el impacto en la cobertura por día y turno, quién más falta, el saldo tras la ausencia y las plazas.
2. Aprobar o rechazar es un voto en la solicitud de aprobación (varios niveles, paralelo, delegación y escalado del motor de aprobaciones).
3. Un responsable, RR. HH. o administración puede, desde el detalle: pedir otro documento con plazo, eximir de uno, **ampliar** una ausencia aprobada o **dar plaza** a una en espera.

### 22.5 Configuración y reglas (administración y RR. HH.)

En **Configuración › Personas y jornada › Ausencias** (`/settings/ausencias`):

| Pestaña | Qué se configura |
|---|---|
| Tipos | Nombre en es/en/zh, color, icono, modos (días, medios días, horas), saldo, periodo, arrastre, caducidad, visibilidad (todos, equipo o privada), flujo de aprobación, sustituto, datos de salud y documentos requeridos |
| Documentos | Tipos de documento |
| Turnos | Horario, tramos, días, equipo, sede, personas mínimas, si trabaja festivos |
| Jornadas | Jornadas laborales y a quién se aplican |
| Festivos | Festivos de la empresa y por sede |
| Personas | Ficha laboral, saldos en días y horas, ajustes, recalcular bolsa (RR. HH.) |
| Horario | Rejilla persona × día con el horario efectivo |
| Acceso especial | Quién más puede abrir documentos de categoría especial (salud) |
| Ejemplos | **Cargar ejemplo**: tres turnos, una política en borrador y un flujo inactivo |

Los días de vacaciones de cada persona están en **Configuración › Personas y jornada › Vacaciones**.

**Reglas** (motor de políticas, **Configuración › Aprobaciones y políticas › Políticas y reglas**, `/settings/policies?dominio=ausencias`): periodos bloqueados, antelación mínima, máximo de días seguidos, cobertura mínima, sustituto obligatorio, saldo, documento obligatorio, avisar, lista de espera, **cupo** (máximo N por empresa, equipo, departamento, sede, rol, turno o grupo; la plaza se asigna al pedir o al aprobar), saldo negativo permitido y redondeo de horas. Todo se elige en pantalla y se prueba con el simulador; nada se escribe a mano. Ver [36](#36-aprobaciones).

**Consejos.**

- Un tipo **privado** se ve como «Ausencia» en el calendario del equipo; el motivo y los documentos solo los ven la persona, RR. HH. y el acceso especial.
- Los documentos no frenan la ausencia: si faltan, se recuerdan, se marcan vencidos y se escalan.
- Nada de **Cargar ejemplo** se aplica hasta publicar la política, activar el flujo y elegirlo en el tipo.
- Los justificantes de salud son datos de categoría especial (RGPD art. 9): retención y bloqueo legal en [15. GRC](#15-grc-auditoría-retención-rgpd-y-cumplimiento).

---

## 23. Personas y recursos

La categoría **Equipo y personas** del menú. Las pantallas de capacidad y planificación leen el horario efectivo ([22.3](#223-turnos-jornadas-y-horario-efectivo)): capacidad = horas de su horario − ausencias − festivos.

| Pantalla | Ruta | Quién la abre |
|---|---|---|
| Panel de equipo («Capacidad del equipo») | `/team-dashboard` | responsables (`equipo.ver`) |
| Recursos | `/resources` | administración, PM, RR. HH. (`recursos.ver`) |
| Planificación de recursos | `/resources/planning` | responsables (`equipo.ver`) |
| Capacidad | `/capacity` | `recursos.ver` |
| Previsión de recursos | `/resource-forecast` | administración, PM, jefe de equipo (`recursos.prevision`) |
| Planificador visual | `/resource-scheduler` | `recursos.prevision` |
| Habilidades | `/skills` | personal interno |
| Organigrama | `/org-chart` | `recursos.ver` |
| OKRs | `/okrs` | `recursos.ver` |
| Evaluaciones de desempeño | `/performance-reviews` | `recursos.ver` |
| Formación y certificaciones | `/training` | personal interno |
| Estructura de coste | `/settings/user-costs` | administración y RR. HH. (`costes.config`) |

### 23.1 Ver al equipo

- **Panel de equipo** (`/team-dashboard`): plantilla, OKR, evaluaciones que te tocan, formación, ausentes hoy y ausencias pendientes; utilización de la semana; plantilla por departamento y rol. Las cifras llevan a su pantalla y el departamento filtra Recursos; los roles son informativos. Es la página de inicio de RR. HH.
- **Recursos** (`/resources`), cuatro pestañas:
  1. **Equipo**: tarjetas con la carga de la semana; cada persona abre su ficha (contacto, proyectos, habilidades y, con permiso, carga). Administración edita datos, departamento, capacidad semanal y tarifa.
  2. **Heatmap**: personas × semanas (4 a 12). **+ Reserva** crea una reserva de persona en un proyecto: firme (cuenta contra la capacidad) o tentativa (solo se muestra).
  3. **SmartMatch**: busca quién encaja por habilidades, rol, horas, fechas y tarifa máxima.
  4. **Burnout Monitor**: riesgo de agotamiento por las horas de las últimas 8 semanas.
- **Organigrama** (`/org-chart`): árbol jerárquico, posiciones y **cadenas de aprobación** (de cada persona hacia arriba por su responsable). Editar responsable, cargo y departamento: administración.

### 23.2 Planificar capacidad

- **Capacidad** (`/capacity`): horas planificadas por persona, proyecto y semana (4 a 26 semanas). Clic en una celda o **Nueva asignación**; una celda admite varias y cada una se abre y se edita. Se arrastra para mover. El servidor rechaza lo que supera la capacidad de la semana o choca con una ausencia aprobada.
- **Planificación de recursos** (`/resources/planning`): disponibilidad por semana, habilidades del equipo y quién está libre por habilidad, alertas, histórico de utilización y nivelación.
- **Previsión de recursos** (`/resource-forecast`): carga futura por persona y semana (hasta 52) y resumen ejecutivo. Las reservas tentativas se muestran aparte y no ocupan capacidad.
- **Planificador visual** (`/resource-scheduler`): crear y mover reservas con el ratón (8 a 24 semanas). Arrastra en una fila para crear; arrastra una barra para moverla; modo **Asignar**: suelta una persona en un proyecto. Una reserva firme no puede superar la capacidad. Solo con ratón (no táctil).

### 23.3 Habilidades, objetivos y desarrollo

- **Habilidades** (`/skills`): catálogo (administración y RR. HH.), perfil de cada persona (nivel básico a experto, años, certificado, historial), matriz del equipo, quién tiene cada habilidad y búsqueda para staffing. Cada persona puede añadir o mejorar sus propias habilidades.
- **OKRs** (`/okrs`): objetivos por año y periodo (T1–T4, S1, S2, anual), resultados clave medibles y **check-ins**. Cada resultado clave se edita. El avance del objetivo es la media de sus resultados clave.
- **Evaluaciones de desempeño** (`/performance-reviews`): ciclos con cuestionario, evaluaciones individuales y 360° (autoevaluación, pares, responsable, ascendente) con umbral de anonimato, panel por campaña con PDF y **planes de desarrollo**. Ciclos (hasta cerrarlos), planes y objetivos se editan, y la 360° se cierra en pantalla. Los ciclos los gestionan administración y RR. HH.; los recordatorios salen cada día a `NOTIFICATIONS_PERF_REMINDERS_TIME`. El cuestionario de cada ciclo se edita con el constructor común de formularios (texto por idioma, Traducir; solo con el ciclo en borrador; al activarlo queda congelado; docs/AUDITORIAS.md §16.8.3).
- **Formación y certificaciones** (`/training`): catálogo de cursos, inscripciones y certificaciones con aviso de las caducadas o que caducan en 60 días. Cada persona registra las suyas; administración y RR. HH., las de cualquiera. Las inscripciones se editan (estado, nota, fechas) y se quitan.

### 23.4 Estructura de coste

**Configuración › Finanzas › Estructura de coste** (`/settings/user-costs`; antes `/user-costs`). El coste real por hora de cada persona, con versiones en el tiempo: salario bruto anual, % de coste de empresa, otros costes y horas productivas al año (con valores por país cargables). Es la tarifa con la que se costea cada hora imputada. Sin perfil ni tarifa, la persona no puede imputar (salvo externos).

**Consejos.**

- Las reservas viven en Recursos y en el Planificador visual; las asignaciones de Capacidad son otra cosa y no salen en el heatmap ni en el planificador.
- Alta de externos (proveedor, responsable interno, fin de acceso): **Recursos › Nuevo externo**. Ver [30. Proveedores](#30-proveedores-y-portal-de-proveedores).

---

## 24. Service Desk

**Qué es.** La mesa de servicio de contecflow: incidencias, peticiones de servicio, cambios, problemas, errores
conocidos, incidentes mayores y base de conocimiento, con SLA, OLA y UC, canales de entrada (correo, SMS, Slack,
Teams, WhatsApp, chat del portal, monitorización) y avisos automáticos. El manual detallado, con todas las reglas,
ajustes y límites, es [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md); esta sección es el recorrido de uso.

### 24.1 Roles y navegación

Todo está en el grupo **Soporte e ITSM** del menú lateral.

| Pantalla | Ruta | Capacidad que la abre | Quién la tiene por defecto |
|---|---|---|---|
| Panel de soporte | `/support-dashboard` | `soporte.panel` | Personal interno |
| Service Desk | `/service-desk` | `sd.ver` | Todos; el externo (subcontratista) solo ve sus tickets |
| CMDB | `/cmdb` | `cmdb.ver` | Dirección y PM |
| Licencias y activos | `/alm` | `alm.ver` | Dirección y PM |
| Altas y bajas de equipos | `/alm/altas-y-bajas` | `equipo.ver` | Dirección, PM, jefes de equipo y RRHH |
| Panel del agente | `/agent-dashboard` | `cmdb.gestionar` | Dirección y PM |
| Diseñador de flujos de soporte | `/sd/workflow-designer` | `sd.disenar_flujos` | Dirección y PM |

Otras capacidades del módulo: `sd.completo` (todas las pestañas y aprobaciones; personal interno), `sd.gestionar`
(análisis de cambios, colas, escalados y guardias; responsables), `sd.config` (leer la configuración y escribir
respuestas rápidas; responsables) y `sd.administrar` (canales, SLA, plantillas, agente; dirección). La lista
completa está en [42. Roles y capacidades](#42-roles-y-capacidades).

**Pestañas de Service Desk** (`/service-desk`), en este orden: **Mi cola**, **Todos** (lista o tablero Kanban),
**Mi panel**, **Conversaciones**, **Por aprobar** (solo aparece si tienes algo que aprobar), **Cambios**,
**Incidentes mayores**, **Problemas**, **Errores conocidos**, **Base de conocimiento** y **Herramientas**. El
externo ve solo *Mi cola*, *Todos* y *Por aprobar*.

**La configuración no está en el módulo**: vive en **Configuración → Service desk** (`/settings/sd`), con estas
subpestañas: Catálogo, Políticas SLA, SLA condicionales y OLA, Ciclos de vida, Canales, Grupos, Enrutamiento,
Escalado, Avisos, Correo entrante, Monitorización, Guardias, Página de estado, Plantillas, Respuestas rápidas y
Anuncios. Un responsable sin `sd.administrar` solo ve *Respuestas rápidas*. En el mismo grupo de Configuración
están además *Calendarios de SLA* (`/settings/sla-calendars`), *Agente autónomo*, *Autorresolución*, *Agente de
voz*, *Cambios estándar* y *Software y vulnerabilidades*. Los enlaces antiguos `/service-desk?tab=config`
redirigen allí.

### 24.2 El ticket: tipos, estados, prioridad y asignación

- **Tipos**: incidencia, petición de servicio, cambio, problema y consulta.
- **Estados base**: nuevo, asignado, en curso, pendiente del cliente, pendiente de un tercero, resuelto, cerrado y
  cancelado. Los dos «pendiente» paran el reloj del SLA.
- **Estados propios** (*Configuración → Service desk → Ciclos de vida*): cada tipo de ticket puede tener sus estados
  («Esperando pieza»…) apoyados en un estado base, con estado inicial y, si se quiere, solo los pasos permitidos. El
  SLA, los avisos, el portal y los informes siguen trabajando con el estado base.
- **Prioridad** (P1 crítica a P4 baja): sale de la matriz urgencia × impacto. Cambiar la urgencia o el impacto la
  recalcula, y cualquier cambio de prioridad recalcula los vencimientos del SLA desde la apertura.
- **Asignación**: a una cola (*grupo*) y, dentro de ella, a un agente. Las reglas de *Enrutamiento* asignan cola,
  prioridad o agente al entrar el ticket (solo con reglas y agentes de la empresa del ticket; las franjas horarias
  usan la zona horaria de la empresa).

#### Cómo se usa

1. **Abrir un ticket.** Botón *Nuevo ticket* en la cabecera. El formulario sugiere servicios del catálogo según lo
   que escribes (*Sugerir servicio*, *Rellenar*) y muestra los más pedidos.
2. **Trabajar tu cola.** *Mi cola* muestra lo que tienes asignado y abierto, por prioridad, de 50 en 50. *Todos*
   busca en el servidor (título, número, solicitante…) y se puede ver como lista o como tablero Kanban (el tablero
   carga como mucho 200 tickets vivos y avisa si hay más).
3. **Abrir el detalle.** Al pulsar un ticket se abre el panel lateral con:
   - acciones rápidas: *Empezar*, *Resolver* (pide el texto de resolución, que es lo que recibe el cliente),
     *Escalar*, *Pausar/Reanudar SLA*, *Dividir*, *Volver al estado anterior* (desde un «pendiente») y *Cerrar*
     (desde resuelto);
   - bloque **SLA / OLA / UC** con vencimientos y su estado (*En plazo*, *En riesgo*, *Incumplido*, *En pausa*);
   - comentarios, con la casilla **Nota interna** para escribir algo que solo ven los agentes;
   - *Sugerir respuesta* (borrador con IA y artículos relacionados), *Respuestas rápidas*, registro de tiempo,
     *Seguir* (te apunta como observador), vínculos entre tickets, documentos y tareas de cumplimiento;
   - el bloque **IA del ticket**: riesgo de incumplir el SLA, triaje propuesto (*Aplicar* / *Descartar*), posibles
     duplicados con *Fusionar en…*, propuesta de resolución y asignación inteligente (*Asignar al mejor*).
     Desde el 30-11-2026 la asignación sigue un solo criterio en todas partes (reglas, motor semántico si la empresa
     lo activa, y enrutado por disponibilidad, historial y CSAT), la IA nunca resuelve sola un P1 ni un posible
     incidente de seguridad y el riesgo de un cambio es una sola cifra ([docs/SERVICE_DESK.md](docs/SERVICE_DESK.md)
     «Una función por capacidad»).
4. **Resolver y cerrar.** *Resolver* avisa al solicitante con la resolución. Al **cerrar**, el portal le pide la
   valoración (CSAT).

#### Colisión de agentes, notas internas, plantillas y fusión

- **Aviso de colisión**: en el ticket ves en tiempo real quién más lo está mirando o escribiendo.
- **Contexto del cliente**: solicitante, cliente, contrato, tickets abiertos y recientes, satisfacción y, con ALM,
  sus equipos y licencias.
- **Notas internas**: un comentario con *Nota interna* marcado nunca llega al solicitante ni al portal; avisa al
  agente y a los observadores.
- **Plantillas y respuestas rápidas**: las plantillas de ticket se definen en *Configuración → Service desk →
  Plantillas*; las respuestas rápidas, en *Respuestas rápidas* (las puede mantener cualquier responsable).
- **Fusionar**: desde *Posibles duplicados* o la acción de fusión. Solo une tickets de la misma empresa y cliente.
- **Traducción**: los mensajes del cliente se ven en tu idioma con la marca «Traducido automáticamente» y *Ver
  original*; la *Vista previa en el idioma del cliente* enseña lo que recibirá. Se activa en *Configuración →
  Traducción*.

### 24.3 Avisos

Cada cambio de un ticket avisa a quien corresponde, venga de la pantalla, el portal, el correo, un canal, un flujo,
el escalado o la monitorización:

| Momento | Quién recibe aviso |
|---|---|
| Se abre | El solicitante (acuse con el número) y el agente; sin agente, la cola |
| Se asigna / entra en una cola sin agente | El agente nuevo / los miembros de la cola |
| Respuesta pública de un agente | El solicitante, por correo |
| Respuesta del solicitante o nota interna | El agente y los observadores |
| Se resuelve | El solicitante, con el texto de la resolución |
| SLA en riesgo o incumplido, OLA o UC incumplido | El agente (o la cola) y los responsables de la cola |
| P1/P2 nuevo, SLA incumplido o escalado | Además, quien esté de guardia en la cola (también por SMS) |

Nadie recibe aviso de su propio cambio. El asunto lleva siempre el número entre corchetes (`[INC-0042]`): es lo que
hace que la respuesta del cliente vuelva al mismo ticket. Los textos se editan por idioma (español e inglés) en
*Configuración → Service desk → Avisos*, con vista previa; cada aviso se puede apagar o devolver a su texto por
defecto. Cada persona elige además qué avisos quiere en su perfil.

### 24.4 SLA, OLA, UC, calendarios y escalado

- **SLA** (*Políticas SLA*): horas de respuesta y de resolución por prioridad, y cuándo corre el reloj: 24x7, un
  calendario de servicio o un horario propio de la política. Se aplica la política del contrato; si no hay, la del
  cliente; si no, la de por defecto.
- **SLA condicionales** (*SLA condicionales y OLA*): reglas en orden por servicio, tipo, cliente, contrato y
  prioridad; la primera que encaja fija las horas y, si se quiere, el calendario.
- **Calendarios de SLA** (`/settings/sla-calendars`): jornada, zona horaria, días laborables y festivos. Varios
  clientes pueden compartir uno. Los festivos generales de la empresa cuentan en todos sus SLA. Es el único
  calendario SLA desde el 30-11-2026 (D-04): los antiguos «SLA schedules» se copiaron aquí y
  `/bookings/sla-schedules*` queda como alias.
- **En riesgo** quiere decir que se ha consumido el porcentaje de aviso (70 % por defecto) **en horas del
  calendario**. El estado se revisa cada 5 minutos y cada paso avisa una sola vez.
- **OLA**: lo que tarda cada cola con el ticket. Se fija en *Grupos* (campo *OLA (horas)*) o por prioridad. El reloj
  arranca al entrar en la cola y vuelve a empezar al cambiar de cola.
- **UC** (contrato de soporte del proveedor): corre mientras el ticket está *pendiente de un tercero*. El plazo se
  pone en el contrato de **Licencias y activos → Contratos** (*Plazo del proveedor (UC, horas)* y, opcional,
  *Respuesta del proveedor*). En el ticket se elige el contrato y se pulsa *El proveedor ha respondido*.
- **Escalado** (*Escalado*): cada regla dice cuándo (SLA en riesgo o incumplido, horas sin moverse, sin agente,
  reabierto) y qué hacer (avisar al jefe del agente, a los responsables de la cola o a unas personas, mover de cola,
  subir la prioridad). Salta una vez por ticket.

### 24.5 Buzón de entrada y canales

- **Correo entrante** (*Correo entrante*): buzón IMAP o Microsoft 365 (Graph, con permiso de aplicación
  *Mail.ReadWrite*), o una pasarela de correo por webhook. Cada correo abre un ticket; una respuesta con
  `[INC-0042]` se añade como comentario (y reabre un ticket resuelto). Las respuestas automáticas se descartan y los
  adjuntos se guardan en el ticket. La pantalla tiene *Probar conexión*, *Leer ahora* y los últimos correos
  procesados. Un remitente solo actúa como él mismo si su correo pasa SPF/DKIM/DMARC.
- **SMS** (Twilio): un SMS abre o sigue un ticket; la firma de Twilio es obligatoria. También se usa para avisar a la
  guardia.
- **Slack**: comandos (`ticket <asunto>`, `ver`, `comentar`, `asignarme`, `encurso`, `resolver`) y tarjeta con
  botones; un hilo de Slack queda atado al ticket y lo que se escribe en él entra como comentario público.
- **Microsoft Teams**: los mismos comandos que Slack.
- **WhatsApp Business**: cada conversación abre o sigue su ticket; las respuestas del agente salen por WhatsApp
  (fuera de la ventana de 24 h, solo con plantilla aprobada).
- **Chat del portal**: el asistente contesta con la base de conocimiento; *Hablar con una persona* crea el ticket y
  la conversación espera en la pestaña **Conversaciones**, donde el agente la atiende, contesta y cierra.

Las credenciales de cada canal se dan de alta en *Configuración → Integraciones*; el detalle técnico de cada uno
está en [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) (apartados 4, 16 y «Canales en tiempo real»). Slack, Teams y
WhatsApp solo se han probado con dobles, no contra los servicios reales.

### 24.6 Monitorización, correlación y guardias

- **Alertas → incidencias** (*Monitorización*): cada alerta del sistema de monitorización (Alertmanager o formato
  genérico, con token por empresa) abre una incidencia con la prioridad de su gravedad, enlazada a su CI. Si se
  repite, suma avisos en vez de abrir otra; al recuperarse se anota y, si nadie la tocó, se resuelve sola.
- **Correlación de alertas** (*Herramientas*): agrupa tickets abiertos y busca el CI raíz usando las relaciones de
  la CMDB.
- **Guardias** (*Guardias*): calendarios por cola con turnos (se introducen a mano). Arriba se ve quién está de
  guardia ahora. La guardia recibe los P1/P2 nuevos, los incumplimientos y los escalados.

### 24.7 Catálogo de servicios, aprobaciones y tareas de cumplimiento

1. En *Configuración → Service desk → Catálogo* se crean categorías y servicios. Cada servicio puede pedir
   aprobación: *Un aprobador* o *Flujo de aprobaciones* (bandeja común de Aprobaciones, con niveles y condiciones;
   ver [36. Aprobaciones](#36-aprobaciones)).
2. La petición nace *pendiente de aprobación* y no se puede empezar ni resolver hasta que se decide. El aprobador la
   ve en **Por aprobar**. Quien pidió el servicio nunca decide sobre su propia petición. Rechazar pide motivo y
   cancela el ticket.
3. Al aprobarse nacen las **tareas de cumplimiento**: cada una con su cola, persona, SLA propio y etapa. Las de la
   misma etapa nacen a la vez; las de la siguiente, al terminar la anterior. Al acabar la última, la petición se
   resuelve sola (salvo que alguna tarea se haya cancelado: entonces decide el agente).

### 24.8 Cambios (RFC), CAB y cambios estándar

Pestaña **Cambios** de Service Desk, con las vistas **Lista**, **Calendario**, **Versiones**, **Congelaciones** y
**Panel del CAB**. No confundir con **Control de cambios** (`/changes`), que son los cambios de alcance de un
proyecto (ver [20. Proyectos y planificación](#20-proyectos-y-planificación)).

1. **Crear el cambio** (*Nuevo*): tipo normal, estándar o de emergencia, CIs afectados, fechas, planes.
2. **Analizar** (panel del cambio → *Análisis del cambio*): impacto y radio de impacto en la CMDB (incluido el
   software de los CIs), matriz de riesgo, planes de vuelta atrás, pruebas y comunicaciones (*Generar*), y la
   simulación *¿Y si…?*.
3. **Enviar al CAB.** El CAB son los miembros de la cola configurada como tal (`SD_CAB_GROUP_ID`); en emergencia,
   solo sus responsables. Cada miembro vota en el panel; votar en contra pide motivo. Se aprueba al llegar al quórum
   (mayoría por defecto). El solicitante no vota su propio cambio.
4. **Vías directas** (pestaña *Aprobación*): la aprobación directa de un administrador fuera del CAB y la vía rápida
   de emergencia (responsables, con aprobadores y justificación). Ninguna la puede usar quien pidió el cambio.
5. **Programar**: solo un cambio aprobado, con inicio y fin y fuera de las congelaciones (salvo emergencia). El
   calendario marca los choques (dos cambios a la vez sobre el mismo CI): avisa, no bloquea.
6. **Implantar y cerrar**: el cambio sigue borrador → enviado → aprobado → programado → en curso → implantado →
   revisión → cerrado (con éxito o fallido). Las **versiones** agrupan cambios que salen juntos.

**Cambios estándar.** Un cambio solo es estándar si usa un **modelo preaprobado** del catálogo (*Configuración →
Service desk → Cambios estándar*, `/settings/sd-cambios-estandar`, capacidad `sd.gestionar`):

- El modelo lleva procedimiento, vuelta atrás, prueba, riesgo máximo y alcance (CIs, tipos de CI, servicios).
- Lo aprueba un miembro del CAB o un administrador que no lo haya propuesto. Editar un modelo aprobado lo devuelve
  a «propuesto».
- La aprobación caduca en la revisión periódica (365 días por defecto). Si la tasa de fallo supera el umbral (20 %
  tras 5 cierres), el modelo se suspende solo y sus cambios vuelven al CAB.
- En el alta del cambio, al elegir «Estándar» aparece el selector de modelos vigentes; sin modelo no se puede crear.
  Un estándar de bajo riesgo que encaja en su modelo se aprueba solo.

**Revisión posterior a la implantación (PIR).** Detalle en [docs/PIR.md](docs/PIR.md).

- Al implantar (o cerrar, según la configuración) un cambio normal o de emergencia se programa sola su PIR, con
  fecha de hoy + 7 días. En los estándar es opcional: se programa a mano desde la sección *PIR* del panel del cambio.
- La PIR es un cuestionario guiado por la plantilla: criterios de éxito (sí / no / parcial), resultado global,
  incidencias provocadas, marcha atrás, KPIs antes y después, acciones de mejora (nacen como tareas) y lecciones
  (van a `/lessons`). Se envía, la aprueba otra persona (quien implantó o gestionó no puede si la empresa lo exige)
  y se cierra.
- El **Panel del CAB** muestra las PIR pendientes y vencidas. Un cambio cerrado con la PIR obligatoria sin aprobar
  no cuenta como «cerrado del todo».
- En un cambio estándar, una PIR «fallo» aprobada suma un fallo a su modelo y puede suspenderlo.
- Las PIR asignadas salen en la **Bandeja** (pestaña *PIR*) y en **Mi trabajo → Revisiones PIR** (`/pir`), que
  también tiene los informes de tasa de éxito y de cumplimiento. Configuración: `/settings/pir`.

### 24.9 Problemas y errores conocidos (KEDB)

1. En **Problemas**, *Gestionar* abre el ciclo del problema: incidentes vinculados (y buscar más), causa raíz con el
   asistente y sus plantillas, *Aprobar el análisis* (administrador, con causa escrita) y crear el cambio que la
   elimina.
2. Desde el problema se publica el **error conocido** con su solución temporal, los días hasta su revisión y un
   artículo de la base. El artículo que nace así queda **en revisión** e interno.
3. **Errores conocidos** lista la KEDB, con *Marcar como revisado* y la efectividad de cada solución temporal. Los
   errores caducados se revisan solos cada día.

El sistema propone problemas a partir de incidentes repetidos (cada hora). Las plantillas de causa raíz propias se
gestionan desde la misma pestaña (administrador).

### 24.10 Base de conocimiento y su bucle de calidad

- **Una sola base** (30-11-2026, migración 226): los artículos que generaba la IA desde tickets resueltos están aquí (marcados como generados por IA; nacen en borrador y se publican con la revisión de siempre). La búsqueda por significado de la base (sugerencias al agente y al portal, contexto de Nexus) sale del índice común de Documentos con el permiso de quien pregunta; sin modelo de frases busca por palabras. Las preguntas a Documentos sin respuesta y las respuestas valoradas como no útiles se suman a las **preguntas sin respuesta**.

- **Artículos** (pestaña **Base de conocimiento**): borrador, en revisión, publicado y archivado. Con la revisión
  activada (`SD_KB_REQUIRE_REVIEW`), el autor *envía a revisión* y un revisor publica o devuelve con comentarios.
  Cada artículo guarda versiones y se puede volver a una anterior. Un ticket se puede convertir en artículo.
- **Portal**: mientras el cliente escribe su petición ve artículos que podrían resolverla; *Me lo ha resuelto* no
  abre el ticket y cuenta un ticket evitado.
- **Idiomas**: el panel «Versiones en otros idiomas» genera las versiones del portal; cada una queda en revisión.
- **Vista Calidad** (selector *Artículos / Calidad* de la pestaña):
  - respuestas del asistente con **citas** a artículos (`[KB-0001]`);
  - **correcciones de experto** (*Corregir* / *Responder*), que se aplican enseguida a preguntas parecidas;
  - **preguntas sin respuesta** de clientes, agrupadas, con *Responder*, *Crear artículo* o *Descartar*. Desde el
    23-11-2026 son trabajo con dueño: **Seguimiento** (responsable, plazo y estado pendiente / en curso / hecho, con
    aviso al responsable), **Convertir en tarea** (una tarea en el proyecto que elijas, asignada al responsable) y
    **Artículo que la responde**: al **publicar** ese artículo la pregunta pasa a respondida y su tarea a hecha, con
    aviso. *Crear artículo* desde la pregunta la enlaza al artículo nuevo (si se crea en borrador, se cierra al
    publicarlo). Endpoints `PATCH /sd/kb/gaps/{id}/seguimiento`, `POST …/tarea`, `PUT …/articulo` (`sd.completo`;
    la tarea, además, con las reglas de `POST /tasks`); todo auditado. Retención: tipo `sd_kb_gaps`, ahora
    bloqueable también por responsable y tarea;
  - **alertas** de artículos viejos y de artículos contradictorios (pasada diaria a las 03:10 o *Revisar ahora*).
- Cada respuesta del asistente y del chat del portal se puede valorar con pulgar arriba o abajo; un pulgar abajo
  registra la pregunta como sin respuesta.

### 24.11 Página de estado, CSAT y tiempo

- **Página de estado** (*Configuración → Service desk → Página de estado*): componentes con su estado e incidentes
  declarados con actualizaciones. La página pública es `/status?org=<slug>` (anónima, en el idioma de la empresa) y
  hay un fragmento para insertarla en una web. Cada empresa ve solo la suya.
- **CSAT**: al cerrar un ticket, el portal pide al solicitante una valoración de 1 a 5. No se envía encuesta por
  correo: un ticket que se queda en *resuelto* sin cerrar no la pide.
- **Tiempo a partes de horas**: al registrar tiempo en un ticket se puede marcar *facturable*. Si el ticket tiene
  proyecto, pasa a tus partes con las reglas de siempre (pertenecer al proyecto, tener tarifa, fecha no bloqueada,
  topes, medias horas). Si una regla lo impide, el tiempo se queda en el ticket y la pantalla dice por qué. Ver
  [21. Imputaciones y partes de horas](#21-imputaciones-y-partes-de-horas).

### 24.12 Diseñador de flujos, herramientas y paneles

- **Diseñador de flujos de soporte** (`/sd/workflow-designer`, también desde *Configuración → Service desk*): grafos
  con nodos de inicio, fin, estado, decisión, aprobación, espera, aviso, llamada HTTP y crear ticket. Se valida, se
  guardan versiones y se publica una. El nodo de inicio puede declarar *Arranca solo cuando* (se crea, cambia de
  estado, se incumple el SLA…) y una condición (`priority == p1_critical`). Un flujo no arranca dos veces sobre el
  mismo ticket.
- **Herramientas**: asignación recomendada (reglas ponderadas, sin modelo entrenado), resolución automática,
  correlación de alertas, despliegue de cambios, asistente de llamadas (clasifica turnos ya transcritos; no hay
  telefonía), cola por riesgo y agente autónomo.
- **Agente autónomo**: apagado por defecto; se enciende por empresa en *Configuración → Service desk → Agente
  autónomo*, en modo **sugerir** (deja la propuesta para *Aplicar* o *Descartar*) o **ejecutar**. Prueba primero los
  playbooks de la empresa. Un ticket que habla de seguridad siempre va a una persona.
- **Mi panel**: widgets por vista (operación, responsable, dirección). Cada persona guarda el suyo; un administrador
  puede guardar el de la empresa.
- **Panel de soporte** (`/support-dashboard`): métricas ITIL (MTTR, FCR…) y rendimiento de agentes de los últimos N
  días.
- **Panel del agente** (`/agent-dashboard`): eliges persona y periodo (7–90 días) y ves abiertos, resueltos, tiempo
  medio, cumplimiento del SLA y CSAT. El mérito es del agente asignado **ahora**.
- **Asistente del portal**: en el portal, *Autoservicio → Asistente y chat*. El cliente pregunta por sus tickets,
  busca en la base de conocimiento o pide algo del catálogo; las peticiones (y el restablecimiento de contraseña, si
  la empresa tiene ese servicio) solo se **proponen** y se crean cuando el cliente confirma. Sin IA disponible,
  funciona por palabras clave y lo dice.

#### Consejos

- El solicitante, el agente, el proyecto, el cliente y el CI del ticket son enlaces, y la dirección guarda la pestaña, los
  filtros y lo que tengas abierto: cópiala para enseñárselo a otra persona.
- Cada apunte de **tiempo** lo corrige su autor o la administración, mientras no haya pasado a los partes de horas.
- *Convertir en artículo*, en la resolución, crea un borrador con el problema y la solución. Los tickets relacionados se
  unen con *Vincular*.
- El **incidente mayor** se abre desde su lista. Lo corrige, resuelve, cierra o reabre la administración; para resolverlo
  hay que explicar cómo.
- Un artículo guarda sus versiones: se leen y se recuperan sin perder la actual. Un cambio se **cancela**, no se borra.
- Abre un ticket concreto con `/service-desk?ticket=<id>`: es el enlace de cada aviso.
- Antes de responder, mira el bloque *Posibles duplicados*: fusionar a tiempo ahorra dos conversaciones.
- Usa *Pendiente del cliente* en vez de dejar el ticket en curso: para el SLA y la respuesta del cliente lo
  reanuda sola.
- Si un cambio «estándar» te da error al crearlo, el modelo está suspendido, caducado o no cubre tus CIs: el
  mensaje dice el motivo.
- Los ajustes `SD_*` y `SLA_*` se cambian en caliente por empresa; la lista está en
  [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md).

#### Más detalle

[docs/SERVICE_DESK.md](docs/SERVICE_DESK.md): ciclo de vida y avisos, SLA/OLA/UC, escalado, correo, catálogo,
cambios estándar, monitorización, KB, tareas de fondo, credenciales, ajustes y límites conocidos.

---

## 25. CMDB, software y vulnerabilidades

**Qué es.** La base de datos de configuración (CMDB): los elementos de configuración (CI), sus relaciones y su
impacto; y, encima, qué software corre en cada CI, con qué está hecho (SBOM), qué vulnerabilidades le afectan, cómo
se remedian y cuál es el índice de riesgo. Hay **una sola CMDB**: la misma que se elige en un ticket, un problema o
un cambio.

**Para quién.** `/cmdb` con `cmdb.ver` (dirección y PM). Las pestañas de software y riesgo, con `software.ver`
(dirección y PM); escribir en ellas, `software.gestionar`; aprobar excepciones y líneas base, `software.aprobar`
(dirección). Agentes, clases y descubrimiento, solo administración.

**Pestañas de la CMDB**: **Inventario**, **Topología**, **3D e impacto**, **Impacto**, **Software**, **Dónde se
usa**, **Por máquina**, **Vulnerabilidades**, **Riesgo** y, para administración, **Agentes**, **Clases**, **Clases
propias** y **Descubrimiento**.

### 25.1 CIs y relaciones

1. *Nuevo CI*: código automático (`CI-0001`), clase (servidor, base de datos, aplicación, contenedor…), estado
   (operativo, degradado, mantenimiento, retirado), entorno, criticidad, host, IP, versión y los **datos propios de
   su clase** (sistema operativo y RAM de un servidor, motor y puerto de una base de datos…).
2. **Relaciones** (icono de enlace): *depende de*, *aloja a*, *conecta con*, *tiene copia en*, *lo monitoriza*,
   *forma parte de*. Se leen desde el CI que las tiene («web-01 aloja a Portal»).
3. **Historial** (icono de lista): cada campo que cambia, quién y cuándo; lo que cambia el descubrimiento sale como
   «por el descubrimiento».
4. **Impacto**: radio de impacto de un CI y qué se rompe si se retira. Alimenta el análisis de impacto de los
   cambios, la topología, el grafo 3D y la correlación de alertas.
5. **Borrar** un CI lo oculta del inventario; los tickets, problemas y cambios que lo citan lo conservan.

En *Clases* se decide qué datos pide cada clase base; en *Clases propias*, cada empresa crea sus clases sobre una
clase base.

### 25.2 Descubrimiento y agentes

- **Descubrimiento**: proveedores AWS, Azure, GCP, Kubernetes, vSphere y SNMP, con su configuración guardada
  cifrada, lanzar uno o todos, ver sus ejecuciones y *Aprobar línea base*. Un escaneo completo retira lo que el
  proveedor ya no encuentra. Si cambia la configuración de un CI, se marca **deriva** hasta que se aprueba la línea
  base. Hay reconciliación de duplicados con *Fusionar duplicados*.
- **Agentes**: se registra un agente por servidor y se copia su token (solo se enseña una vez). Cada envío actualiza
  su CI y, si trae inventario, su software y su activo en ALM. Revocar un agente rechaza sus envíos.
- **Escaneos de software** (SSH en Linux, WinRM en Windows, API de un EDR/RMM): se configuran en *Configuración →
  Service desk → Software y vulnerabilidades* (`/settings/cmdb-software`) y se lanzan con *Escanear ahora* desde la
  pestaña Software.

Ninguno de estos conectores se ha probado contra un proveedor real: solo con respuestas simuladas.

### 25.3 Inventario de software y composición (SBOM)

1. **Software**: cuadro de mando y catálogo de productos con filtros. La ficha de un producto enseña versiones con
   fin de soporte, composición en árbol, instancias desplegadas, vulnerabilidades, licencias de ALM y grafo.
2. **Importar** sobre una versión: SBOM CycloneDX o SPDX, ficheros de dependencias (`package-lock.json`,
   `composer.lock`, `requirements.txt`, `poetry.lock`, `pom.xml`, `go.mod`, `Cargo.lock`…, también varios a la vez o
   en un zip), CSV, informes de Trivy o Grype, o *desde Activos* (las instalaciones de ALM).
3. **Dónde se usa**: buscador del tipo «nginx», «php < 8.2» o `pkg:npm/lodash`.
4. **Por máquina**: el software de un CI, sus versiones, configuración, deriva, hallazgos, activo y licencias.

Una versión que no se puede fijar queda como **versión desconocida** y sus avisos salen como «posible afectado».
Los secretos de las configuraciones leídas nunca se guardan: se enmascaran.

### 25.4 Vulnerabilidades e índice de riesgo

- **Fuentes de avisos** (todas opcionales): OSV.dev, NVD, GitHub Advisories, EPSS, KEV y endoflife.date, o un
  fichero importado si no hay red.
- **Hallazgos**: cada aviso que casa con un paquete o CPE en una versión afectada. La **prioridad** (0-100) combina
  CVSS, KEV, EPSS, criticidad, exposición y entorno, y guarda su desglose. Cada severidad tiene su **plazo de
  remediación** (15/30/90/180 días; 7 si está en KEV).
- **Gestión** (*Vulnerabilidades*): triaje, en curso, resuelto (verificado al reevaluar), mitigado, falso positivo o
  aceptado. Desde el hallazgo se abre un **ticket**, un **cambio** o una **tarea**. Una **excepción** lleva motivo,
  controles y caducidad, y la aprueba la bandeja o un administrador, nunca quien la pide.
- **Riesgo**: índice 0-100 de la empresa, un cliente (o unidad interna), un servicio, una máquina o una aplicación,
  con sus factores, tendencia y comparación; **plan de reducción** de X a Y; métricas (MTTP, densidad, SO sin
  soporte); superficies (Internet, contenedores, nube); controles compensatorios; intentos de explotación; informes
  programados.

#### Consejos

- Empieza por *Dónde se usa* cuando llega un CVE: te dice software, máquinas, servicios y clientes en una búsqueda.
- La CMDB avisa con un enlace cuando falta configuración (sin fuentes de avisos, sin conexiones de escaneo); el
  enlace solo lo ve quien tiene `software.config`.
- El análisis de impacto de un cambio ya incluye el software y los hallazgos de los CIs afectados.

#### Fichas y duplicados

- Pulsa un CI en cualquier pantalla (`/cmdb?id=`) para ver sus datos, atributos, zona, relaciones y tickets. Se edita ahí
  mismo con `cmdb.gestionar`.
- Donde antes se escribía el código del CI, ahora se busca por código, nombre, host o IP.
- **Fusionar duplicados** (solo administración, en el informe de duplicados): tickets, relaciones y activos pasan al que se
  conserva y el otro queda retirado, con constancia en el historial de los dos.

#### Más detalle

[docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md) (modelo, fuentes, fórmulas
de prioridad y de riesgo, importación, escaneos, GRC y límites) y el apartado 13 de
[docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) (CMDB y descubrimiento).

---

## 26. Licencias y activos (ALM)

**Qué es.** El inventario único de lo que la empresa **posee**: licencias, equipos, proveedores y contratos; quién
tiene qué y desde cuándo; lo que cuesta y a quién se imputa; si se usa de verdad; y si se cumple lo contratado. La
CMDB responde a «qué se ejecuta»; ALM, a «qué se ha comprado y quién lo tiene».

**Para quién.**

| Pantalla | Ruta | Capacidad |
|---|---|---|
| Licencias y activos | `/alm` | `alm.ver` (dirección y PM); escribir y ver lo económico, `alm.gestionar` (responsables) |
| Altas y bajas de equipos | `/alm/altas-y-bajas` | `equipo.ver`; bajas y kits, `alm.personas` (dirección, PM, RRHH) |
| Mis equipos y licencias | `/my-equipment` (menú *Mi trabajo*) | Cualquiera con sesión, cada uno lo suyo |
| Fuentes de uso de licencias | `/settings/alm-fuentes` | Administración |

### 26.1 Pestañas de `/alm`

| Grupo | Pestañas |
|---|---|
| Inventario | Resumen, Licencias, Activos, Proveedores, Contratos |
| Quién tiene qué | Asignaciones, Préstamos, Actas, Historial |
| Costes y contratos | Costes, Renovaciones, Conciliación, Centros de coste, Cumplimiento |
| Uso real | Uso, Recuperación, Ajuste de nivel, Cumplimiento, Software no controlado |

`/alm?tab=<pestaña>` abre una directamente.

Cada activo, licencia, contrato y proveedor tiene su **ficha**, con dirección propia (`/alm?id=`, `?licencia=`, `?contrato=`,
`?proveedor=`). Desde ella se va al titular, al CI, al cliente y al resto de lo contratado, y se edita con `alm.gestionar`.

### 26.2 Activos y hardware

1. **Alta del activo** (*Activos*): tipo (portátil, sobremesa, servidor, móvil, monitor, VM…), número de serie,
   precio, vida útil y, en *Ciclo de vida y CMDB*, el CI que sostiene, garantía, fin de vida, fin de leasing y
   próximo mantenimiento.
2. **Ciclo de vida**: pedido → en almacén → asignado o prestado (con fecha de devolución) → reparación → baja →
   reciclaje; también perdido o robado. El estado y el titular **no se editan**: cambian con las acciones (asignar,
   prestar, devolver, reparar, dar de baja).
3. **Actas**: al entregar o devolver un equipo a una persona se genera el acta con checklist, estado físico, fotos y
   PDF, y se firma (en la propia aplicación o con el proveedor de firma configurado). El checklist (elementos de
   `ALM_HANDOVER_CHECKLIST`) es un formulario del motor común: cada elemento «OK / no OK» con comentario
   (docs/AUDITORIAS.md §16.8.1).
4. **Vencen pronto**: arriba de *Activos*, lo que vence en 30, 60, 90 o 180 días. El botón de renovación abre una
   petición de servicio con el CI del activo (y cada día se abre sola para lo que vence en `SD_ASSET_REFRESH_DAYS`).

### 26.3 Licencias y asignaciones

- **Métricas de licencia**: por usuario nominal, por dispositivo, concurrente (por pico medido), por volumen y de
  sitio. Niveles (`tier`) y SKU para comparar ediciones.
- **Asignación universal**: una licencia o un equipo se asigna a una persona, un proyecto, un departamento, un
  cliente o un equipo; en modo asignación, préstamo o **bolsa** (un proyecto recibe asientos y los reparte). Nada se
  borra: se cierra, y el *Historial* dice quién tuvo qué, cuándo y por qué.
- Si la empresa tiene un flujo de aprobación para asignaciones, la asignación nace pendiente y se decide en la
  bandeja de Aprobaciones.
- La clave de licencia se guarda cifrada; verla queda en auditoría.

### 26.4 Costes, renovaciones y conciliación

- **Costes**: coste por titular y día (suscripciones repartidas por día, perpetuas y equipos amortizados, asientos
  ociosos aparte), imputado a proyecto, centro de coste y cliente. Suma en la rentabilidad del proyecto y en el EVM,
  y hay informe de refacturación con margen (es un informe: no emite facturas).
- **Renovaciones**: avisos antes del fin del preaviso; decisión de renovar, reducir o cancelar con el uso real a la
  vista. Sin decisión, una renovación automática prorroga un periodo.
- **Conciliación**: factura del proveedor frente a lo que dice el contrato y frente al gasto que la paga, con
  tolerancia; las discrepancias revisadas se aceptan con nota.

### 26.5 Uso real, conectores y recuperación

1. **Conectar fuentes** (`/settings/alm-fuentes`): Microsoft 365 / Entra ID, Intune, Google Workspace, Okta, Jamf
   Pro, los accesos y el SSO de contecflow, y el agente de inventario de la CMDB. Cada una con credenciales de la
   propia empresa, *probar*, sincronización manual o cada hora, y mapeo de productos a licencias.
2. **Uso**: cada asignación sale *en uso*, *infrautilizada*, *sin uso* o *sin datos*. Los días de ausencia aprobada
   se descuentan, e «instalado» no cuenta como «usado».
3. **Recuperación** (*harvesting*): con una política del dominio «licencias» se avisa a la persona, luego a su
   responsable, y se libera la licencia (o se pide aprobación). Se protege a quien está ausente, a la asignación
   reciente y a lo que no tiene datos. La persona puede pulsar *La sigo necesitando* en *Mis equipos y licencias*.
4. **Ajuste de nivel**: propone bajar de edición a quien no usa los servicios que justifican la superior, con el
   ahorro calculado.
5. **Cumplimiento**: posición de cada licencia según su métrica (déficit, excedente, conforme), exposición y coste
   ocioso; exportable a CSV o Excel para una auditoría.
6. **Software no controlado**: gastos de software, productos de las fuentes y aplicaciones SSO/OAuth sin licencia en
   ALM. *Alta* crea la licencia; *Descartar* lo marca como no controlado.

Ningún conector se ha probado contra un tenant real: solo con dobles.

### 26.6 Altas y bajas de equipos

`/alm/altas-y-bajas`, pestañas **Bajas**, **Devoluciones**, **Kits propuestos**, **Kits de alta**, **Peticiones** y
**Catálogo**:

- **Bajas**: al desactivar a una persona (a mano, por SCIM o por fin de contrato) se abre su expediente: se liberan
  sus licencias (al momento o N días después) y se abre una devolución con ticket por cada equipo.
- **Kits de alta**: qué licencias y equipos recibe cada perfil; al dar de alta a alguien se propone el kit y su
  responsable lo confirma con un clic. Lo que no hay en almacén se pide por compra.
- **Catálogo**: los servicios «Pedir licencia» y «Pedir equipo» del catálogo del Service Desk, con aprobación de
  varios niveles; al aprobarse, la petición da el alta en ALM o abre la compra.

#### Consejos

- Enlaza cada activo físico con su CI: así el análisis de impacto de la CMDB enseña los equipos afectados.
- Para un contrato de soporte, rellena el *Plazo del proveedor (UC, horas)*: es lo que activa el reloj UC en los
  tickets (ver [24.4](#244-sla-ola-uc-calendarios-y-escalado)).
- Antes de renovar, mira la pestaña *Uso*: la decisión de renovación guarda una foto del uso que había.

#### Más detalle

No hay documento propio en `docs/`. El enlace con el Service Desk está en el apartado 14 de
[docs/SERVICE_DESK.md](docs/SERVICE_DESK.md); los ajustes del grupo `alm`, `licencias_uso` y
`licencias_integracion`, en [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md).

---

## 27. Clientes, CRM y pipeline

**Qué es.** La ficha maestra de cada cliente (de la que cuelgan proyectos, contratos, licencias, tickets y accesos
al portal), el embudo comercial de oportunidades, los contratos comerciales y el NPS con la salud del cliente.

**Para quién.** Las pantallas `/clients`, `/pipeline`, `/contracts` y `/nps` se abren con `finanzas.ver` (dirección
y PM), en el grupo **Clientes y finanzas** del menú. Gestionar el cliente y su portal pide `clientes.gestionar`;
calcular la salud, `clientes.dirigir`. Contratos con IA (`/contracts-ai`) pide `ia.ver`.

### 27.1 Clientes (`/clients`)

1. *Nuevo cliente*: nombre, nombre corto, NIF, sector, estado (en captación, activo, inactivo, perdido), datos de
   contacto y el contacto principal (elegido o nuevo). El tipo distingue **externos** de **unidades internas** (ver
   [28. Clientes internos](#28-clientes-internos)).
2. Busca y filtra por estado; cambia entre vista de lista y de tarjetas.
3. Abre un cliente. Pestañas: **Contactos** (principal, facturación, técnico, dirección, soporte…), **Proyectos**
   (vincular y desvincular), **Contratos**, **Licencias**, **Facturas** (en una unidad interna, *Coste y
   presupuesto*), **Tickets SD** y **Portal**. Cada fila abre su ficha en su pantalla.
4. **Portal** tiene sus subpestañas: **Accesos** (usuarios del portal), **UAT**, **Solicitudes**, **Mensajes**,
   **Documentos** y **Configuración** (idioma por defecto del portal, máximo de usuarios, si el cliente puede editar
   su perfil y cambiar la contraseña, nivel de SLA…). Ver [29. Portal de clientes](#29-portal-de-clientes).
5. *Editar* abre la ficha. No hay botón de borrar cliente.

Las actividades comerciales (notas, llamadas, correos, reuniones) se apuntan en la ficha de cada oportunidad del pipeline.

### 27.2 Pipeline comercial (`/pipeline`)

1. *Nueva oportunidad*: nombre, cliente existente (o nombre de uno nuevo), valor, probabilidad, tipo de contrato,
   tarifa, inicio previsto, duración y cierre previsto.
2. **Etapas**: Lead → Cualificado → Propuesta → Negociación → Ganado; además Perdido y Cancelada. Se cambia la etapa
   desde la tarjeta; solo se ofrecen los pasos permitidos (Ganado y Cancelada son finales; una perdida puede volver
   a Lead).
3. En el detalle (también desde la tarjeta del tablero): **Actividades**, *Generar propuesta* (rellena la plantilla
   elegida de *Configuración → Finanzas → Plantillas de propuesta* o la de serie; no usa IA), *Ver propuesta* y *Marcar enviada* (anota
   la fecha; no envía nada).
4. *Convertir a proyecto*: crea el proyecto en planificación con el presupuesto y la tarifa de la oportunidad, su
   contrato de ingresos y marca la oportunidad como ganada. Desde entonces se edita el proyecto, no la oportunidad.

**Regla de totales** (la misma en la pantalla, la API, BI, informes y el asistente):

| Concepto | Qué cuenta |
|---|---|
| Valor del pipeline abierto | Lead, Cualificado, Propuesta y Negociación |
| Previsión ponderada (importe × probabilidad) | Solo las abiertas |
| Tasa de éxito | Ganadas / (ganadas + perdidas) |
| Sin decisión (canceladas) | Fuera del pipeline y de la tasa; se dan aparte |

Una perdida o cancelada no suma aunque conserve una probabilidad. Las ganadas no son pipeline: son contratación. El
filtro de estado (Todas, Abiertas, Ganadas, Perdidas, Canceladas) filtra el tablero y la lista, no los KPI. Detalle
en [docs/PIPELINE_COMERCIAL.md](docs/PIPELINE_COMERCIAL.md).

### 27.3 Contratos y contratos con IA

- **Contratos** (`/contracts`): contrato comercial por proyecto. El tipo decide el dato obligatorio: precio cerrado
  (importe total), tiempo y materiales (tarifa), bolsa de horas (horas) o cuota mensual (importe mensual). Estados:
  borrador, activo, vencido, cancelado. Dentro, **órdenes de trabajo** (abierta, en curso, completada, facturada).
  Cliente, tipo e inicio solo se cambian en borrador; un contrato con órdenes no se elimina.
  Las horas consumidas de una bolsa son las imputadas en el proyecto entre las fechas del contrato. Ningún contrato
  vence solo, y «facturada» en una orden es una etiqueta: no crea factura.
- **Contratos con IA** (`/contracts-ai`): se abre desde el enlace de la cabecera de la ficha del proyecto. Analiza el
  texto o el PDF de un contrato con el proveedor de IA y guarda los análisis por proyecto. Necesita un proveedor de
  IA configurado (ver [38. Inteligencia artificial](#38-inteligencia-artificial)).

### 27.4 NPS y salud del cliente (`/nps`)

1. Elige un cliente y registra una respuesta de 0 a 10; se clasifica como promotor, pasivo o detractor.
2. Consulta el resumen de NPS de N días, lee cada respuesta (filtra por categoría) y el histórico de salud.
3. *Calcular salud* guarda una foto con sus componentes; la clasificación ordena a los clientes **activos** por su
   última foto (una por cliente; no entran los desactivados, inactivos ni perdidos).

**Cómo se calcula la salud** (24-11-2026; un único cálculo, `customer_health_service.compute_composite_health`,
el mismo para *Calcular salud* y para `GET /clients/{id}/health-composite`). Cinco componentes 0-100 con los pesos
`HEALTH_WEIGHT_*` (ajustes en vivo por empresa; se normalizan si no suman 1):

| Componente | Medida |
|---|---|
| NPS | NPS clásico (% 9-10 − % 0-6) de las respuestas NPS de `HEALTH_NPS_LOOKBACK_DAYS`, llevado a 0-100. Las valoraciones CSAT 1-5 del portal interno no cuentan. |
| Entrega | Hitos a tiempo / hitos evaluables de los proyectos vivos del cliente: vencidos o completados en la misma ventana; a tiempo = completado en o antes de `due_date`; vencido sin completar = tarde. |
| Presupuesto | % de proyectos en curso con presupuesto cuyo coste real (el cálculo único de margen, el del panel) no supera `budget_amount`. |
| Tickets | Resueltos en `HEALTH_TICKET_LOOKBACK_DAYS` sin incumplir el SLA de resolución, frente a esos más los abiertos que ya lo incumplieron. |
| Portal | `HEALTH_PORTAL_BASE_SCORE` + `HEALTH_PORTAL_SCORE_PER_SESSION` × sesiones de sus usuarios del portal (tope 100). Sin usuarios del portal: sin datos. |

**Sin datos** (estándar Gainsight / ChurnZero): el componente no puntúa y su peso se reparte proporcionalmente entre
los que tienen datos; la pantalla lo muestra con «—». Si no hay ningún dato, la salud es `HEALTH_DEFAULT_NO_DATA` y la
categoría `no_data` (`data_coverage` = parte del peso medida). La foto guarda NPS, entrega y presupuesto en su
columna y tickets + portal combinados por sus pesos en `activity_component` (el desglose, en `note`). Cada foto
(automática o manual) queda en el registro de auditoría con quién la hizo. Retención configurable en GRC:
`client_health_snapshots` (fotos) y `client_nps_responses` (respuestas NPS de clientes externos: nombre y comentario
son datos personales). Las encuestas del portal de clientes no alimentan el NPS.

**Métricas BI** `nps_by_client` y `nps_trend` (24-11-2026): dan el NPS real (−100 a 100, % promotores − %
detractores), no la media de la nota 0-10 que daban antes con la etiqueta «NPS medio»; la media sigue en `avg_score`.
Los informes guardados con estas métricas cambian de escala.

#### Consejos

- Crea primero el cliente y luego la oportunidad eligiéndolo de la lista: la conversión a proyecto lleva cliente,
  tarifa y fechas.
- Una oportunidad perdida o cancelada no se convierte en proyecto.

#### Más detalle

[docs/PIPELINE_COMERCIAL.md](docs/PIPELINE_COMERCIAL.md). Facturación y rentabilidad, en
[32. Finanzas](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos).

---

## 28. Clientes internos

**Qué es.** Las unidades de la propia compañía (departamentos, unidades de negocio, filiales, centros de coste)
gestionadas con el mismo modelo de cliente: se les informa lo que cuestan (**showback**), se les carga sin factura
legal (**chargeback**) o se les factura con precio de transferencia (**intercompañía**), y entran con su login a un
portal interno, **Mi departamento**.

**Para quién.**

| Capacidad | Quién | Qué abre |
|---|---|---|
| `interno.portal` | Personal interno | Mi departamento (`/mi-departamento`), solo sus unidades |
| `interno.gestionar` | Dirección y PM | Clientes internos (`/internal-clients`): cuadro, costes, borradores de cargo, beneficios, adopción, papeles |
| `interno.cargos` | Dirección | Emitir, exportar y anular cargos; servicios compartidos y su reparto |

### 28.1 Dar de alta una unidad

1. En **Clientes** (`/clients`), *Nuevo cliente* con tipo **interno**: subtipo, departamento, área, centro de coste,
   empresa del grupo (para intercompañía), responsable de negocio y finanzas (modo, método de coste, tabla de
   tarifas, margen, cuenta contable).
2. **Quién es de la unidad** se deduce solo: las personas cuyo departamento coincide con el de la unidad, su centro
   de coste o su área, más el responsable y las personas designadas. No hay altas manuales.
3. Designa papeles en la ficha de la unidad: **delegado** (actúa como responsable), **finanzas** (ve costes) y
   **usuario clave** (firma UAT).

### 28.2 Coste, cargos y presupuesto

- **Coste** de la unidad por fuente: horas (a coste o a tarifa interna), proyectos a precio cerrado, peticiones del
  catálogo con precio interno, licencias y equipos (de ALM), aplicaciones propias y el **reparto de servicios
  compartidos** (por usuarios, tickets, licencias, software o porcentaje fijo).
- **Cargos** (pestaña *Cargos*): *Generar* crea el borrador del mes; luego se emite, se exporta o se anula.
  Showback: es un informe. Chargeback: nota de cargo interna sin IVA, exportable a CSV de asientos. Intercompañía:
  al emitir crea una factura real.
- **Presupuesto**: el presupuesto aprobado del año con la unidad como cliente. Un cargo que deja el consumo por
  encima del 100 % pasa a *por aprobar*; lo aprueba el responsable de la unidad (o la bandeja), nunca quien lo generó
  ni quien lo emitió.
- **Servicios compartidos** y la cuenta contable de TI: *Configuración → Finanzas → Clientes internos*
  (`/settings/clientes-internos`). Sin cuenta de TI, la exportación se niega y el cuadro avisa.

### 28.3 Pantallas

- **Clientes internos** (`/internal-clients`): pestañas **Cuadro de dirección** (coste por unidad y por fuente,
  presupuesto frente a real con semáforo, cartera), **Cargos**, **Unidad** y **Beneficios**.
- **Mi departamento** (`/mi-departamento`, menú *Mi trabajo*): **Resumen**, **Proyectos**, **Hitos** (el responsable
  firma o rechaza), **Pruebas de aceptación** (firma el usuario clave o el responsable), **Tickets y SLA**, **Coste y
  presupuesto** (solo responsable y finanzas), **Peticiones** (pedir proyecto o servicio por el
  [31. Flujo de demanda](#31-flujo-de-demanda); sin flujo configurado, va a la cartera) y **Adopción y beneficios**.
  La satisfacción (NPS o CSAT) admite una respuesta por persona y mes.
- Cartera, Rentabilidad y los paneles de proyectos tienen un filtro **externos / internos**.

#### Consejos

- Pon siempre un responsable de negocio: sin él, nadie puede aprobar un exceso de presupuesto y el informe de
  cumplimiento lo marca.
- Con método «tarifa interna», asigna la tabla de tarifas; sin ella la ficha avisa.

#### Más detalle

[docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md): modelo, papeles, fórmulas de coste, cargos, portal interno,
GRC, API y pruebas.

---

## 29. Portal de clientes

**Qué es.** Una aplicación aparte, sin el menú de contecflow, en la que los contactos de un cliente entran con su
correo y contraseña para seguir sus proyectos, probar, pedir, abrir tickets, hablar con el equipo y aprobar facturas.
Los usuarios del portal no son usuarios de la aplicación.

**Para quién.** Los contactos del cliente con acceso al portal (`/portal`). Lo administran quienes tienen
`clientes.gestionar` (ficha del cliente) y `finanzas.ver` (`/client-portal`).

### 29.1 Qué ve el cliente (`/portal`)

| Grupo | Sección | Qué hace |
|---|---|---|
| Resumen | Inicio | Panel de sus proyectos |
| Entrega | Hoja de ruta | Avance, hitos y entregables, con sus fechas y la descripción de cada entregable |
| Entrega | Pruebas UAT | Sesiones de aceptación: enviar resultados y reportar fallos |
| Entrega | Solicitudes | Pestaña *Demandas* (el [31. Flujo de demanda](#31-flujo-de-demanda)) y las peticiones de cambio clásicas (crear, decidir el presupuesto, retirar) |
| Soporte | Autoservicio | Sus tickets, nuevo ticket desde el catálogo público o formularios, comentarios, valoración CSAT, base de conocimiento y *Asistente y chat* |
| Soporte | Mensajes | Chat con el equipo y conversaciones formales. Las formales (24-11-2026) tienen imágenes y adjuntos, emojis y reacciones, responder citando, editar y borrar el propio mensaje (con rastro), enlaces, «escribiendo…», leído, tiempo real y llamadas/videollamadas que **solo inicia el equipo** (el cliente acepta, rechaza o cuelga). La pestaña «Chat» (conversaciones del chat interno con el cliente, migración 210) tiene lo mismo. Ver [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md) |

> **Grabación de llamadas con clientes** (24-11-2026, migración 214): si la empresa lo activa (Configuración › Portal › Chat del portal, apagado por defecto), el operador puede proponer grabar una llamada; el cliente ve un aviso y decide; solo se graba si todos los clientes consienten, todos ven «Grabando» y el cliente puede retirar el consentimiento en cualquier momento (la grabación se para). Cada consentimiento queda como evidencia (quién, cuándo, texto, IP). Los tres chats del portal tienen además conversaciones de ejemplo en los datos demo. [docs/portal/CHAT_DEL_PORTAL.md §12–13](docs/portal/CHAT_DEL_PORTAL.md)

| Documentación | Documentos | Ver y firmar con un clic (registro de firma, no firma electrónica cualificada) |
| Documentación | Wiki | Páginas publicadas para el portal |
| Documentación | Facturas | Facturas emitidas (solo con permiso de ver presupuesto); aprobar o rechazar |
| Cuenta | Notificaciones, Encuestas, Mi perfil | Avisos, encuestas, perfil, apariencia, idioma y contraseña |

Además hay un chat con IA en cada página, que solo ve los proyectos asignados al cliente. Aprobar una factura anota
la decisión del cliente y avisa al equipo; no cambia el estado de la factura.

### 29.2 Dar acceso a un cliente

1. **Clientes** → ficha del cliente → **Portal** → **Accesos**.
2. Crea el usuario: nombre, correo, contraseña (o generada por el sistema), proyectos que verá y permisos. Se aplica
   el máximo de usuarios del portal del cliente. Las credenciales se muestran una sola vez.
3. *Reenviar acceso* genera una contraseña nueva y la envía. Una contraseña generada por el sistema obliga al
   cliente a cambiarla al entrar: hasta entonces solo ve la pantalla de cambio.
4. *Forzar restablecimiento* (con motivo) cierra sus sesiones, le obliga a cambiar la contraseña y, si se pide, le
   manda el enlace.

El usuario del portal hereda la empresa de su cliente: ve solo los proyectos que se le asignan.

**Un correo en varias empresas** (migración 208). El correo del usuario del portal es único **dentro de cada
empresa** (sin distinguir mayúsculas), no en toda la instalación: la misma persona puede tener acceso al portal de
dos empresas, con contraseñas propias. Al entrar:

- Si la empresa se sabe por el **código de acceso del portal** (`/portal?empresa=<código>`, el código de la empresa)
  o por el **dominio propio** con el portal activado, se entra en esa sin preguntar.
- Si no, y la contraseña vale en varias empresas, el portal pide **elegir la empresa**. La lista solo muestra
  aquellas en las que esa contraseña vale; las demás no se revelan.
- La elección queda en la auditoría (`PORTAL_LOGIN_EMPRESA_ELEGIDA`, con la vía: elección, código o host).

**Contraseña, eliminar y archivar** (`clientes.gestionar`):

- **Al dar acceso**, la contraseña se genera y se envía por correo (por defecto) o se pone a mano: mostrar u
  ocultar, generar una aleatoria, *Obligar a cambiarla en el primer acceso* (marcada por defecto) y envío opcional
  por correo al titular. Después se cambia con **Establecer contraseña**.
- Cumple la política de contraseñas de la empresa, solo se guarda con hash, nunca vuelve en la API ni queda en la
  auditoría, y al ponerla se cierran las sesiones del usuario.
- **Eliminar** lo decide el servidor: sin historial, se borra; con historial, se **archiva** (no entra, sale de las
  listas salvo con *Ver archivados*, conserva su historial y se puede **Restaurar**).
- Todo queda en `audit_log`. La supresión RGPD es una acción aparte, para administradores ([15.3](#153-rgpd)).
  Detalle en [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md) §3 ter.

### 29.3 Contraseña olvidada

En la entrada del portal, *¿Olvidaste tu contraseña?* pide el correo y envía un enlace (la respuesta es la misma
exista o no la cuenta). Con el mismo correo en varias empresas llega un enlace por cada una, con la marca de su
empresa, y cada enlace cambia solo la contraseña de esa empresa; con código de acceso o dominio propio, solo el de
esa empresa. La pantalla del enlace dice de qué empresa es la cuenta. El enlace lleva a `/portal/reset-password`, vale 30 minutos y una sola vez, aplica la
política de contraseñas de la empresa y, al guardar, cierra todas las sesiones del portal de ese cliente. Detalle
en [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md).

### 29.4 Idiomas del portal

El portal está en ocho idiomas: español, inglés, francés, alemán, italiano, portugués, polaco y chino. El idioma se
elige con la misma cadena que la aplicación ([§17.9](#179-idiomas)) con sus ocho idiomas: el que eligió a mano el
usuario del portal (Mi perfil, el selector o el enlace de un correo), si no el de su navegador, si no el idioma por
defecto del portal de su cliente (ficha → Portal → Configuración) o el de la empresa proveedora, y si no el de la
instalación (`DEFAULT_LANGUAGE`). Las traducciones
del contenido (artículos de la base de conocimiento, por ejemplo) se revisan en *Configuración → Portal de clientes
→ Traducciones del portal*.

### 29.5 Estado público de un proyecto (`/portal/view/:token`)

Página de solo lectura, sin login, con el estado, los hitos y los entregables de un proyecto, a la que se llega por
un enlace firmado que caduca (`PORTAL_SHARE_LINK_EXPIRE_HOURS`, 72 h por defecto). Se crea, se copia y
se revoca en **Portal de clientes › Enlaces de seguimiento** (o por API: `POST /api/v1/portal/share-link/{project_id}`);
la dirección solo se enseña al crearlo.

### 29.6 Administración del portal (`/client-portal`)

En **Clientes y finanzas → Portal de clientes**, la gestión del portal **por proyecto** (la ficha del cliente la hace
por cliente): pestañas **Contactos**, **UAT** (crear y editar sesiones y casos, gestionar y reabrir fallos),
**Solicitudes** (responder, y corregir la respuesta mientras el cliente no decida), **Mensajes**, **Documentos**
(publicar, corregir, retirar), **Wiki** (páginas visibles en el portal) y **Enlaces de seguimiento**. Lo que el cliente
ya firmó no se edita.

### 29.7 Formularios públicos

*Configuración → Portal de clientes → Formularios públicos* (`/settings/public-forms`, capacidad
`portal.formularios`, dirección y PM):

1. Crea el formulario: tipo (ticket o tarea), proyecto de destino (obligatorio para tareas), cola, prioridad y
   categoría por defecto, mensaje de éxito y correos a avisar.
2. *Copiar enlace*: página propia sin login en `/intake/:token`.
3. *Copiar código para tu web*: un `<script>` que dibuja el formulario en cualquier web, en el idioma de la empresa.
4. Revisa los envíos de cada formulario: cada uno enseña sus respuestas y enlaza con lo que creó. Cada envío crea el ticket o la tarea en la empresa del formulario.

#### Consejos

- Asigna al usuario del portal solo los proyectos que debe ver: el portal no muestra nada fuera de ellos.
- Las secciones del portal no se ocultan con los módulos marcados en la configuración del portal del cliente (no
  comprobado que tengan efecto).
- Las encuestas del portal solo se crean por API: sin ellas la sección *Encuestas* queda vacía.
- **Autoevaluaciones** (30-11-2026): la empresa asigna desde Auditorías un formulario a la empresa cliente; cualquier
  usuario activo de esa empresa cliente lo responde en la sección *Autoevaluaciones* (en su idioma, con evidencias y
  firma) y lo envía; recibe aviso en la campana y por correo. Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §14.

#### Más detalle

El autoservicio, el CSAT y el asistente del portal se describen en [24. Service Desk](#24-service-desk) y en
[docs/SERVICE_DESK.md](docs/SERVICE_DESK.md). Seguridad del acceso: [8. Seguridad](#8-seguridad) y
[docs/seguridad/rutas_anonimas.md](docs/seguridad/rutas_anonimas.md).

---

## 30. Proveedores y portal de proveedores

**Qué es.** La gestión de terceros: freelances, empresas que aportan personas, empresas a las que se externaliza
trabajo y empresas que prestan un servicio gestionado (SOC, service desk externo, nóminas…). Cada caso se asigna, se
mide y se paga de forma distinta, y todos pasan por su control de riesgo (GRC). Las personas de un proveedor tienen
además su propio **Portal del proveedor**.

**Para quién.**

| Pantalla | Ruta | Capacidad |
|---|---|---|
| Subcontratistas | `/subcontractors` (*Clientes y finanzas*) | `proveedores.ver` (responsables); escribir y finanzas, `proveedores.gestionar` (dirección y PM) |
| Portal del proveedor | `/supplier-portal` (*Mi trabajo*) | `proveedores.portal`: solo personas externas marcadas como contacto del portal |
| Configuración de proveedores | `/settings/proveedores` | `proveedores.config` (dirección y PM) |

### 30.1 Tipos de proveedor y cómo se asignan

- **Freelance**: persona física. Su alta crea a la vez el proveedor, su persona y su usuario externo. Es un recurso
  más: capacidad, calendario, tarifas, tareas.
- **Empresa**, con uno o varios **modos**:
  - *aporta personas* (staff augmentation): la empresa no es asignable; sus personas sí;
  - *externalización* (outsourcing): la empresa se asigna como unidad mediante **paquetes de trabajo** (proyecto,
    fase, hito, entregable o tareas) con precio cerrado, criterios de aceptación y UAT;
  - *servicio gestionado*: servicios contratados con alcance, SLA, KPI, su cola del Service Desk e informes.
- En **Tareas**, *Externalizar a* asigna la tarea a un proveedor de outsourcing; es excluyente con el responsable.
- Ciclo de vida: alta → activo ⇄ suspendido → baja. Suspender bloquea trabajo nuevo y quita el acceso a sus personas.

### 30.2 Contratos, precios y SLA

1. En la ficha del proveedor, **Contratos y precios**: tipo de contrato, modos que cubre, fechas, renovación,
   mínimo comprometido, tope, pedido de compra, presupuesto o centro de coste.
2. Líneas de precio combinables: por recurso (hora, día, mes), precio cerrado, por unidad (ticket, dispositivo/mes,
   usuario/mes…), suscripción con exceso, gastos repercutidos y bonus; con escalados por volumen, mínimos y topes.
3. **Servicios**: SLA de respuesta y resolución y objetivo de cumplimiento. Los tickets de su cola son su consumo y
   su SLA; por debajo del objetivo se aplican **créditos** y por encima, **bonus**.
4. **Consumo y facturación**: medición (automática y manual) → previsión del periodo → **estado de cuenta** →
   conciliación con la factura del proveedor (dentro de la tolerancia, conciliado; fuera, en disputa) →
   **aprobación**. Las líneas aprobadas con proyecto suman en su coste.

### 30.3 Aprobación por importe

Con un flujo de la bandeja para el tipo «Estado de cuenta de proveedor» (*Configuración → Aprobaciones y políticas →
Flujos*, condiciones por importe en la moneda de la empresa), *Aprobar* envía el estado de cuenta a la bandeja de
Aprobaciones. Sin flujo, se aprueba directamente. En los dos casos no aprueba quien cerró el periodo ni quien
registró la factura.

### 30.4 Fuentes de medición

Para servicios cobrados por dispositivo/mes o usuario/mes, el recuento puede venir de:

- **manual**: consumo registrado o importado;
- **CMDB**: cuenta CIs con filtros (tipos, clases, entorno, fabricante, software instalado…), cada día o con
  *Medir ahora*; *Vista previa* dice cuántos contaría hoy;
- **externo**: un sistema (SIEM, consola del proveedor, MDM) manda el recuento por API o se importa.

Solo se guarda el número; un mes ya cerrado en un estado de cuenta no se toca.

### 30.5 Riesgo y cumplimiento del proveedor

Pestaña **Cumplimiento**: evaluación de riesgo (con próxima revisión), documentos con caducidad (encargado de
tratamiento RGPD, NDA, ISO 27001, SOC 2, ENS, seguros…), registro de accesos concedidos, suspender y dar de baja.
Activar un contrato sin los documentos exigidos se niega y dice qué falta. La pestaña **Rendimiento** da una
puntuación 0-100 (SLA, entregas a tiempo, rechazos, desviación de factura, documentos, riesgo).

### 30.6 Portal del proveedor (`/supplier-portal`)

1. **Dar acceso**: ficha del proveedor → **Cumplimiento** → «Portal del proveedor», marca a la persona como contacto
   del portal (necesita usuario con acceso vigente y proveedor activo).
2. **Qué ve la persona externa**: sus paquetes de trabajo, sus servicios con el SLA medido, sus informes, el consumo
   del periodo y sus estados de cuenta.
3. **Qué puede hacer**: subir informes de avance, periódicos, partes de servicio o evidencias de SLA, con ficheros
   adjuntos (pasan antivirus). Llegan a la ficha marcados «Desde el portal» y avisan al responsable interno. Hasta que
   se revisan, puede corregirlos o retirarlos.

Solo ve lo de su proveedor; nunca datos internos ni personas de la empresa. Con el proveedor suspendido, el portal
queda en solo lectura; con el acceso caducado, no entra.

#### Consejos

- Configura antes los catálogos (tipos de servicio, unidades de cobro, plantillas de contrato) en
  `/settings/proveedores`: si falta alguno, la acción avisa y enlaza allí.
- Enlaza cada servicio gestionado a su cola del Service Desk: sin cola no hay medición de SLA.

#### Un tercero, una ficha (01-12-2026)

Cada tercero es **una sola ficha** con sus **roles**: subcontrata, fabricante (lo que vende licencias, equipos o SaaS:
aparece en Licencias y equipos → Proveedores y en el catálogo de software), entidad de certificación (Certificaciones →
Externos) u otro proveedor (por ejemplo, uno crítico de NIS2). Los roles y los datos de fabricante (categoría, nº de
cliente, gestor de la cuenta, correo, teléfono y web de soporte) se editan en **Editar clasificación**. Dar de alta en
ALM o en Certificaciones con el nombre de un tercero que ya existe le añade el rol: no se repite la ficha ni el NIF. El
**Resumen** muestra juntas sus evaluaciones: riesgo y diligencia debida, certificación / NIS2 y desempeño como
fabricante (migración 255, [DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-19).

#### Más detalle

[docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md): modelo, reglas de asignación,
modelos de cobro, GRC de terceros, API, portal, aprobación por importe, fuentes de medición y ficha única de tercero
(§18).

---

## 31. Flujo de demanda

**Qué es.** Un motor de flujos configurable por empresa para que un cliente (portal de clientes), una unidad interna
(Mi departamento) o un empleado pidan un cambio en un proyecto, una funcionalidad nueva fuera de todo proyecto o un
servicio, y la solicitud recorra las fases que la empresa defina, con responsables, decisiones, plazos, avisos y un
historial que no se puede alterar.

**Para quién.**

| Capacidad | Quién | Qué permite |
|---|---|---|
| (ninguna) | Cualquiera con sesión | `/demand`, vista *Mis solicitudes* |
| `demanda.ver` | Personal interno | Las solicitudes y decisiones de las que es responsable (*Todas las solicitudes*) |
| `demanda.gestionar` | Dirección y PM | Agendar comités, ejecutar y crear en nombre de otro |
| `demanda.config` | Dirección | *Configuración → Aprobaciones y políticas → Flujos de demanda* (`/settings/demanda`) |

### 31.1 Configurar (administración)

1. En `/settings/demanda`, pestaña **Tipos**: crea los tipos de solicitud (nombre, quién puede crearla —portal de
   clientes, portal interno, empleado, portal del proveedor—, sobre qué —proyecto, servicio, activo o nada— y qué
   flujo sigue).
2. Pestaña **Flujos**: crea un flujo o instala una **plantilla** (nueva funcionalidad con CAB y comité, cambio ITIL,
   alta de proveedor, compra por importe, acceso o permisos, iniciativa de cartera, petición a RR. HH.). El editor
   tiene: *General*, *Campos*, *Fases*, *Cierre*, *Simulador*, *Diagrama* y *JSON*.
3. **Fases y pasos**: en serie o en paralelo, condicionales, de tipo entrada, trabajo, revisión, aprobación, puerta o
   comité. El responsable de cada paso puede ser un rol, un grupo, una persona, un departamento, un comité con
   quórum, un flujo de la bandeja de Aprobaciones, el propio solicitante o un responsable dinámico (PM del proyecto,
   gestor de la cuenta, responsable de quien pide…).
4. **Al terminar**: acciones automáticas (crear proyecto, petición de cambio, propuesta de cartera, tarea, ticket,
   cambio ITSM, compra, Executive Summary en PDF y PPTX).
5. Prueba el recorrido con el **Simulador** antes de activarlo. Cada cambio sube la versión del flujo; una solicitud
   en curso sigue con la versión con la que empezó.

### 31.2 Pedir y decidir

1. **Pedir**: en `/demand` (*Nueva*), en el portal de clientes (*Solicitudes → Demandas*) o en Mi departamento
   (*Peticiones*). Se rellena el formulario del tipo y se *Envía*.
2. **Expediente**: cabecera con código, tipo, proyecto o «iniciativa independiente», estado, plazo y fase actual, y
   la línea de fases. Pestañas: ficha, historial, versiones, documentos, comentarios, comité y ejecutar.
3. **Decidir** el paso que te toca: aprobar o completar, rechazar, devolver a una fase, pedir información (vuelve al
   cliente y **para el reloj**), saltar, poner en espera; en una puerta, vía rápida o a comité. Todo menos aprobar
   exige justificación.
4. **Reglas fijas**: quien pide no decide ningún paso; se puede impedir que quien estudió vote en el comité; desde la
   fase que bloquea la ficha, el cliente solo añade comentarios y anexos; los campos críticos guardan cada versión
   (el original del cliente nunca se pierde).
5. **Plazos**: cada fase tiene sus horas; se avisa al porcentaje de aviso y al vencer, y el escalado añade otro
   decisor.

### 31.3 Métricas

La cabecera de `/demand` muestra: total, abiertas, pendientes de información, estancadas, en riesgo, vías rápidas
con umbral superado (*bypass*), horas efectivas medias, pendientes para mí, y reparto por estado y por fase. Las
horas en «pendiente de información» no cuentan.

#### Consejos

- Empieza instalando una plantilla y adáptala: los grupos que crea nacen sin miembros y hay que rellenarlos.
- Si un tipo no aparece en el portal, revisa sus canales: decide quién puede crearlo.
- El portal interno, sin ningún tipo activo en su canal, manda las peticiones a la cartera.

#### Más detalle

[docs/FLUJO_DE_DEMANDA.md](docs/FLUJO_DE_DEMANDA.md): definición del flujo en JSON, decisiones, plantillas, modelo de
datos, API, GRC y pendientes.

---

## 32. Finanzas: facturación, gastos, rentabilidad y presupuestos

Todo lo económico vive en la categoría del menú **Clientes y finanzas**, salvo **Gastos**, que está en **Mi trabajo** porque cada persona registra los suyos. Las pantallas de esta sección (salvo Gastos y Subcontratistas) las abre la capacidad `finanzas.ver`, que por defecto tienen **Dirección** (`admin`) y **Project Manager** (`pm`). Ver [§42](#42-roles-y-capacidades).

Valores comunes a todo el módulo:

- **Moneda e impuestos.** La moneda de la empresa es `DEFAULT_CURRENCY` (por defecto `EUR`) y el IVA por defecto `DEFAULT_TAX_RATE` (21). Las monedas admitidas, `SUPPORTED_CURRENCIES`. Se cambian en Configuración › General y Config. dinámica (ver [§41](#41-configuración-mapa-de-secciones)).
- **Tipos de cambio.** Las cifras en otra moneda se convierten con el tipo de su fecha. Si falta un tipo, la pantalla lo dice y esa cifra no se suma (no se convierte 1:1 en silencio).
- **Numeración.** Todo código numerado (proyectos, tareas, facturas, contratos, oportunidades, órdenes de trabajo, tickets, problemas, KB, CI, subcontratas, sprints, peticiones del portal, Certificaciones…) sale de una sola secuencia por empresa y entidad: Configuración › **Numeración** (`/settings/numbering`). Al crearse arranca en el mayor código que ya tenga la empresa y salta los ocupados (altas a mano, semillas, importaciones), así que nunca repite. Detalle: [`docs/NUMERACION.md`](docs/NUMERACION.md).
- **Datos del emisor.** Razón social, NIF, domicilio fiscal e IBAN que salen en la factura: ajustes `INVOICE_ISSUER_NAME`, `INVOICE_ISSUER_TAX_ID`, `INVOICE_ISSUER_ADDRESS`, `INVOICE_ISSUER_IBAN`.

### 32.1 Panel financiero

**Qué es.** Resumen en una página: ingresos, costes, margen, clientes activos, pipeline, facturas pendientes, coste por hora y tipos de cambio. Es el panel de la categoría: al pulsar «Clientes y finanzas» en el menú se abre aquí (`/finance-dashboard`).

**Para quién.** `finanzas.ver` (Dirección y PM). Las tarjetas de coste por hora solo las ven Dirección y RRHH (`costes.ver`); añadir un tipo de cambio, solo Dirección.

**Cómo se usa.**

1. Elige el periodo (por defecto, 90 días).
2. Lee las tarjetas. Clientes, pipeline y facturas pendientes son cifras **de hoy**, no del periodo; la tarjeta lo indica.
3. En **Tipos de cambio** puedes añadir uno (moneda origen, moneda destino y tipo) o corregirlo en su fila, con su fecha. Los que has puesto tú se pueden borrar; los oficiales, no.

**Consejos.** Si quieres que los tipos se descarguen solos del BCE cada día, activa `EXCHANGE_RATES_AUTO_UPDATE` (Config. dinámica). El color del margen sigue los umbrales de semáforo de la empresa (ver [§33.9](#339-umbrales-de-semáforo)).

### 32.2 Facturación (`/invoices`)

**Qué es.** Crear facturas a partir de las horas aprobadas y facturables, seguir su estado, descargar el PDF y enviarlas a la contabilidad (Xero o QuickBooks).

**Para quién.** La pantalla, `finanzas.ver`. La API de facturas la usan los responsables (`facturacion.gestionar`: Dirección, PM, jefe de equipo y RRHH); editar o borrar un borrador, Dirección o PM.

**Cómo se usa.**

1. **Nueva factura.** Elige proyecto y cliente, fechas de emisión y vencimiento, IVA (propone el de la empresa), referencia del pedido del cliente (PO) y periodo.
2. Pulsa **Generar líneas**. Se crean líneas con las imputaciones del periodo que son facturables, están aprobadas y no se han facturado todavía. La tarifa sale de las tablas de tarifas (ver [§32.8](#328-tarifas-estructura-de-coste-y-subcontratistas)), si no de la tarifa del proyecto y, si no, de la de la persona.
3. Guarda. La factura nace en **borrador** y sus horas quedan marcadas como facturadas.
4. Abre la factura (su número). Un borrador se puede **Editar** (cabecera y líneas: cantidad, unidad, precio, descuento) y **Borrar borrador** (sus horas vuelven a quedar libres). Los totales los calcula el servidor al guardar.
5. Cambia el estado: **Enviar** (borrador → enviada) y **Marcar como pagada** (enviada → pagada). Desde la ficha también se puede **Anular**.
6. **Descargar PDF** desde la fila o la ficha.
7. **Sincronización contable**: elige Xero o QuickBooks y envía en lote las facturas enviadas (hasta 100 por vez).

| Estado | Puede pasar a |
|---|---|
| Borrador | Enviada, Anulada |
| Enviada | Pagada, Vencida, Anulada |
| Vencida | Pagada, Anulada |

**Facturas que se crean solas.** Los proyectos con iguala mensual (`recurring_retainer`) generan su factura mensual en borrador el día configurado (tarea diaria del worker).

**Cobro con Stripe.** Si la empresa configura Stripe (`STRIPE_*`), la ficha de una factura ofrece **Enlace de pago** y el webhook `POST /api/v1/invoices/stripe/webhook` la marca como pagada al completarse el cobro (exige `STRIPE_WEBHOOK_SECRET` y la firma de Stripe). Al volver de pagar se abre esa factura.

**Consejos.**

- Una factura emitida **no se modifica**: se anula y se hace otra. Al anular o borrar, sus horas y sus hitos vuelven a estar disponibles para facturar.
- Nada marca una factura como «vencida» por sí solo: el panel calcula las vencidas al vuelo y las pinta en rojo. La automatización `invoice_overdue` sirve para avisar (ver [§35](#35-automatizaciones)).
- Los totales de arriba suman cada factura convertida a la moneda de la empresa; si falta un tipo de cambio, la pantalla avisa y la deja fuera.
- Xero y QuickBooks necesitan su integración activa (Configuración › Credenciales de integraciones). La sincronización depende del servicio externo: no se ha probado contra cuentas reales.

### 32.3 Facturación por hito (`/milestone-billing`)

**Qué es.** Flujo de hitos de un proyecto: hito → completado → aprobado → factura en borrador.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Elige el proyecto y crea un hito: nombre, fecha y **importe** o **porcentaje** (del total de los contratos del proyecto o, sin contratos, de su presupuesto).
2. **Completar** (y **Deshacer** si te equivocas) → **Solicitar aprobación** → **Aprobar** o **Rechazar** (con motivo).
3. **Generar factura**: crea una factura en borrador con una línea, que se gestiona en Facturación.
4. Edita o borra un hito desde su fila. El importe y el porcentaje no cambian desde que se pide la aprobación: para
   corregirlos, se rechaza antes. Cada cambio queda en la auditoría.

**Consejos.** Quien pide la aprobación de un hito no puede aprobarla ni rechazarla (segregación de funciones). Completar un hito reconoce ingresos si el contrato de ingresos usa el método «por hito». Desde Rentabilidad también se editan hitos, pero se facturan siempre aquí.

### 32.4 Gastos (`/expenses`)

**Qué es.** Registrar gastos contra proyectos con sus justificantes, repartirlos entre proyectos, aplicar las políticas de gastos de la empresa y llevarlos a aprobación y reembolso.

**Para quién.** Cada persona interna, sus propios gastos (`gastos.ver`). Las pestañas de pendientes y equipo, Dirección, PM y RRHH (`gastos.gestionar`); la API de revisión y reembolso admite también al jefe de equipo. Ver justificantes, reparto y vista previa de políticas de los gastos de otros: `EXPENSE_MANAGER_ROLES` (por defecto `admin,pm`).

**Cómo se usa.**

1. **Mis gastos → Nuevo.** Categoría (catálogo de la empresa, editable en Configuración › Catálogos), descripción, importe, moneda, fecha, facturable, país y ciudad, asistentes (comidas), viaje y notas.
   - **Kilometraje.** En lugar del importe, indica los **kilómetros**: el servidor calcula km × tarifa del país (y ciudad) de la tabla de referencia de uso «tarifa de kilometraje» (Políticas › Tablas de referencia) o, sin tabla, `EXPENSE_MILEAGE_RATE` (0,26 por defecto). El importe no se teclea.
   - **Subir justificante** lee la imagen o el PDF con IA (OCR) y rellena importe, moneda, comercio, fecha y categoría. Necesita un proveedor de IA (ver [§38](#38-inteligencia-artificial)); sin él, rellénalo a mano.
2. **Detalle del gasto** (pulsa su descripción): justificantes (varios, con su **tipo de documento**), **reparto entre proyectos** por porcentaje (debe sumar 100 %) y **Políticas**: qué pasará al enviarlo o, ya enviado, por qué pasó. Cada justificante es un documento del gestor del módulo de gastos (01-12-2026, D-27): si la clasificación de la empresa pide marca de agua, **Ver** lo descarga por la aplicación ya marcado.
3. **Enviar.** Antes de guardar, una confirmación enseña qué políticas aplican: quién aprobará (los pasos del flujo más los niveles que añade cada exceso), cuánto se excede cada límite, avisos y documentos exigidos. Si una política bloquea o falta un requisito, no se puede confirmar.
4. El responsable **aprueba o rechaza** (con motivo) y después **marca como reembolsado**.

| Estado | Acción | Pasa a | Quién |
|---|---|---|---|
| Borrador | Enviar | Enviado | dueño |
| Enviado | Retirar | Borrador | dueño |
| Enviado | Aprobar / Rechazar | Aprobado / Rechazado | responsable |
| Rechazado | Editar | Borrador | dueño |
| Aprobado | Marcar reembolsado | Reembolsado | responsable |

**Políticas de gastos.** Son políticas del motor común, dominio «Gastos», en Configuración › **Políticas y reglas** (ver [§36.3](#363-motor-de-políticas-y-reglas-settingspolicies)). Pueden mirar país, ciudad, categoría, importe (convertido), importe por asistente, total del día o del viaje, kilómetros, fin de semana, festivo, proyecto, cliente, rol, departamento, equipo y grado de quien gasta. Un exceso **no bloquea por sí solo**: pide más niveles de aprobación, avisa, exige un documento o una justificación, informa a alguien o bloquea solo si la política lo dice. **Cargar ejemplos** crea políticas y tablas de muestra en borrador; nada aplica hasta publicarlas.

**Consejos.**

- **Nadie aprueba ni reembolsa su propio gasto** (segregación de funciones); el servidor responde 403.
- Si una política añadió niveles, el gasto se decide en la **bandeja de Aprobaciones**, no en la pantalla de Gastos (aquí respondería 409).
- Al aprobar se comprueba el presupuesto: con `BUDGET_CONTROL_POLICY = bloquear` un gasto que supera lo disponible no se aprueba (ver [§32.7](#327-presupuestos-budgets)).
- Un gasto facturable solo se admite en proyectos activos o en planificación.
- **Exportar** lista los gastos en Excel.

### 32.5 Rentabilidad (`/profitability`)

**Qué es.** Margen y valor ganado por proyecto: ingresos, coste, CPI/SPI, coste al terminar y una bandera de riesgo.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Filtra la cartera por estado y abre un proyecto.
2. Lee las cifras y las personas del proyecto; **Abrir el proyecto** lleva a su ficha:
   - **Ingresos** = tarifa × horas facturables (con tablas de tarifas, la tarifa de cada imputación). En precio cerrado sin tarifa, la suma de los hitos facturados.
   - **Coste** = personal (coste de las imputaciones) + gastos del proyecto (aprobados o reembolsados, su parte del reparto) + horas de subcontratistas, todo en la moneda de la empresa. La ficha enseña las tres partes.
   - CPI, SPI, EAC, margen al terminar y bandera de riesgo (crítico, aviso, bien).
3. Gestiona hitos desde el detalle; para facturarlos, **Facturar en Hitos** abre [Facturación por hito](#323-facturación-por-hito-milestone-billing).

**Consejos.** El CPI/SPI de esta pantalla se calcula sobre el periodo elegido y puede diferir del de EVM ([§33.6](#336-evm-cartera-burnup-flujo-acumulado-y-riesgo)). Los umbrales del semáforo son los de la empresa.

### 32.6 Reconocimiento de ingresos (`/revenue`)

**Qué es.** Ingresos reconocidos y diferidos según ASC 606 / IFRS 15, por contrato de ingresos y obligaciones de desempeño.

**Para quién.** `finanzas.ver`.

**Cómo se usa.** Tres pestañas: **Contratos ASC 606**, **Entradas contables** y una ayuda.

1. Crea un contrato de ingresos para un proyecto (valor y método) y añádele obligaciones, que se marcan como cumplidas. Contratos y obligaciones se editan con rastro
   en la auditoría. Métodos:

   | Método | Cómo reconoce |
   |---|---|
   | `over_time` (tiempo y materiales) y `consumption` (bolsa de horas) | horas aprobadas × tarifa |
   | `straight_line` | 1/N cada mes de la duración |
   | `milestone` | al completar los hitos enlazados |
   | `percentage_complete` | valor × tareas hechas / tareas |
   | `completed_contract` | todo el resto el mes en que cierra el proyecto |

2. **Ejecutar mes** reconoce el último mes terminado del año elegido. Además, una tarea del worker lo hace sola el día 1 de cada mes (sin repetir lo ya reconocido).
3. **Cerrar** o **reabrir** periodos: un periodo cerrado no se toca. Cada cierre enseña quién lo hizo, cuándo y sus notas.
4. **Revertir** una entrada (no se deshace).

**Consejos.** Sin tarifa, los métodos por horas no reconocen nada (queda un aviso en el registro). Convertir una oportunidad del pipeline en proyecto crea su contrato de ingresos. Las entradas contables se listan pero **no se exportan** todavía. Este contrato no es el de la pantalla Contratos: son tablas distintas.

### 32.7 Presupuestos (`/budgets`)

**Qué es.** El presupuesto es la base económica de proyectos, departamentos y áreas: se prepara por partidas, se aprueba, y luego se sigue mes a mes contra el real, con comprometido, cierres, previsión y traspasos.

**Para quién.** La pantalla, `finanzas.ver`. Crear y editar: `BUDGET_MANAGER_ROLES` (por defecto `admin,pm,hr`). Aprobar sin flujo, abrir y cerrar campañas, reabrir un mes cerrado: `BUDGET_APPROVER_ROLES` (por defecto `admin`).

**Cómo se usa (preparar).**

1. **Nuevo presupuesto** (pestañas **Presupuestos · Campañas · Plantillas**): nombre, ámbito (proyecto, proyecto previsto, departamento o área), periodo, moneda, inflación anual, responsable y campaña. Puede partir de vacío, de una **plantilla** o de **otro presupuesto** (su plan o su real, con un ajuste %).
2. **Partidas**: cada una es un coste o un ingreso, calculado por importe, unidades × precio (con recurrencia), persona por coste cargado, horas × coste/hora o vacante. Un coste puede ser CAPEX con vida útil. Las partidas por encima de `BUDGET_JUSTIFICATION_MIN_AMOUNT` piden justificación.
3. **Estructura**: área > departamento > proyecto. Un área o departamento puede fijar un **techo** para sus hijos; con `BUDGET_CEILING_POLICY = bloquear`, un hijo que lo supera no se envía.
4. **Enviar a aprobación**. Con un flujo de aprobación de tipo `budget`, la decisión se toma en la bandeja de Aprobaciones; sin flujo, la toman `BUDGET_APPROVER_ROLES` en el propio presupuesto.
5. **Escenarios y versiones**: **Nueva versión** (reprevisión) y escenarios (optimista, pesimista…) con sus supuestos; **Comparar** dos versiones o escenarios.
6. **Supuestos**: inflación y notas; al cambiarlos se recalculan las partidas calculadas.
7. **Editar datos** cambia la cabecera en borrador o rechazado. Las campañas se corrigen y se amplía su plazo, y las
   plantillas se abren y se editan con sus partidas.

**Cómo se usa (seguir un presupuesto aprobado).** Aparecen tres pestañas más:

- **Control**: por tipo de partida, plan, real, comprometido, **disponible** (plan − real − comprometido), previsión al terminar y una barra de consumo. La previsión puede ser «según plan», «al ritmo real» o manual.
- **Cierre y detalle**: cierre mensual (congela el real del mes). Las desviaciones de al menos `BUDGET_VARIANCE_EXPLAIN_PCT` % y `BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT` exigen explicación antes de cerrar. Detalle de cada imputación, gasto y pedido que compone el real, y **CSV**.
- **Pedidos y traspasos**: pedidos (comprometido hasta que se facturan), **traspasos** entre partidas y **ampliaciones**. Con un flujo de tipo `budget_transfer` se aprueban en la bandeja; quien los pide no los aprueba.

El real se calcula solo, nunca se teclea: coste de las imputaciones, horas de subcontratistas, gastos aprobados o reembolsados y, como ingreso, las facturas emitidas del proyecto. El comprometido suma los pedidos y los contratos y licencias de ALM del ámbito.

**Cuadro de control** (pestaña de la página): una fila por presupuesto del año, con semáforo: rojo si consume el 100 % o la previsión supera el plan; ámbar desde el 85 %, con meses sin cerrar o desviaciones sin explicar; verde el resto.

**Consejos.**

- **El presupuesto aprobado manda**: al aprobar uno de proyecto, el presupuesto y las horas del proyecto pasan a ser los suyos, y eso es lo que usan EVM, rentabilidad y salud.
- **Control al gastar** (`BUDGET_CONTROL_POLICY`): `avisar` (por defecto) aprueba y avisa; `bloquear` responde 409; `no` no comprueba.
- Las campañas avisan cada día a los responsables con presupuestos en borrador cuando faltan `BUDGET_CAMPAIGN_REMINDER_DAYS` días o menos.
- Las alertas `budget_exceeded`, `budget_critical` y `budget_forecast_overrun` usan los umbrales de Configuración › **Alertas**.
- Todos los ajustes `BUDGET_*` están en Config. dinámica, grupo «presupuestos» (lista completa en `docs/REFERENCIA_DE_AJUSTES.md`).

### 32.8 Tarifas, estructura de coste y subcontratistas

**Tarifas** (Configuración › Finanzas › **Tarifas**, `/settings/rates`; capacidad `tarifas.config`, Dirección y PM). Tablas de tarifa de venta y de coste por perfil, con subida anual y fechas de validez. Se crean tablas, se añaden entradas (perfil, tarifa de venta, tarifa de coste, subida %, desde, hasta), se duplican y se borran. Se aplican en las líneas de factura generadas desde horas, en los ingresos de Rentabilidad y en el reconocimiento de ingresos por horas. El perfil de cada imputación es el puesto de la persona; orden de búsqueda: excepción de proyecto, excepción de cliente, tabla del cliente, tabla por defecto, tarifa del proyecto y tarifa de la persona. Las excepciones por cliente o proyecto no tienen pantalla (solo API).

**Estructura de coste** (Configuración › Finanzas › **Estructura de coste**, `/settings/user-costs`; `costes.config`, Dirección y RRHH). Perfiles de coste de cada persona con fecha de validez y costes de empresa por país. Los usan los presupuestos (partidas de persona y vacantes) y el coste por hora.

**Subcontratistas** (`/subcontractors`; `proveedores.ver`, gestores). Ficha de cada proveedor externo con sus personas, asignaciones a proyectos, horas y facturas recibidas (recibida → aprobada → pagada). El coste de sus horas cuenta en Rentabilidad, en el AC de EVM y en el real de los presupuestos. El detalle completo de proveedores, contratos y portal del proveedor está en [§30](#30-proveedores-y-portal-de-proveedores).

### 32.9 Escenarios what-if (`/scenarios`)

**Qué es.** Comprueba si la capacidad del equipo absorbe un conjunto de proyectos hipotéticos. Pese a estar en finanzas, es un modelo de **capacidad**, no económico.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Crea o edita un escenario: nombre, horizonte en semanas (12 por defecto) y proyectos (nombre, inicio, fin, horas
   totales). Al editarlo se borra su resultado.
2. **Calcular**: demanda total, capacidad semanal, pico y media de utilización y semanas sobrecargadas.

**Consejos.** La capacidad suma las horas semanales de las personas activas de los roles de `SCENARIO_CAPACITY_ROLES` (`DEFAULT_WEEKLY_CAPACITY_HOURS`, 40, si la persona no tiene las suyas). **No descuenta ausencias.** La demanda suma las reservas firmes del equipo en el horizonte.

**Más detalle.** Clientes, pipeline y contratos: [§27](#27-clientes-crm-y-pipeline) y `docs/PIPELINE_COMERCIAL.md`. Clientes internos (showback y chargeback): [§28](#28-clientes-internos) y `docs/CLIENTES_INTERNOS.md`. Flujos de aprobación de gastos, facturas y presupuestos: [§36](#36-aprobaciones).

---

## 33. BI y analítica

La categoría **Analítica y BI** reúne los cuadros e informes. Al pulsar la categoría se abre el **Panel ejecutivo** (`/executive`). Casi todas las pantallas piden `analitica.ver` (Dirección y PM); las excepciones se indican en cada una.

**Qué es IA y qué no aquí.** La narrativa del panel y «Preguntar a los datos» usan un modelo de lenguaje; las predicciones, anomalías y riesgo ML son estadística o aprendizaje automático local; alertas, Oracle y semáforos son reglas. Detalle en [§38.1](#381-qué-es-ia-real-y-qué-funciona-sin-ia).

**Almacén analítico.** Los KPI de los paneles van en directo a la base de datos. El motor analítico decide en cada pregunta si lee en directo o del almacén DuckDB **de la empresa** (cada empresa el suyo, cargado cada hora) y lo dice en la respuesta; la frescura se ve en `/metricas/catalogo`. El almacén compartido entre empresas y su carga nocturna se retiraron el 29-11-2026.

**Periodos libres.** Los informes que lo admiten tienen un selector de periodo común: accesos rápidos (hoy, 24 h, 7, 30 y 90 días, mes, trimestre, año) o un rango libre, con granularidad automática (hora, día, semana, mes) y comparación con el periodo anterior. Las fechas se pintan en la zona horaria del navegador.

### 33.1 Panel ejecutivo (`/executive`)

**Qué es.** Una página para la dirección: tarjetas de KPI, una narrativa escrita por IA, preguntas en lenguaje natural y la tabla de estado de los proyectos.

**Cómo se usa.**

1. Lee las tarjetas: **coste del mes**, **horas del mes** (con % facturable), **margen medio** de los proyectos activos, **pipeline ponderado** y **proyectos activos** (con los de riesgo alto).
2. Despliega la narrativa; el icono de refresco la regenera.
3. Escribe una pregunta en «Preguntar a los datos» (responde el motor analítico, con métrica, motor, frescura y recibo) o abre las preguntas de ejemplo.
4. Baja a la tabla de proyectos (estado, riesgo, presupuesto consumido, progreso).

**Consejos.** No hay KPI de ingresos aquí: están en el [Panel financiero](#321-panel-financiero). Sin proveedor de IA, la narrativa se escribe con una plantilla a partir de los KPI.

### 33.2 Explorador de datos (retirado)

**Retirado el 29-11-2026 (F4 del motor analítico).** «Preguntar a los datos» del explorador (Ask-the-Data), su banco de preguntas, sus conversaciones y los dos constructores visuales de consultas se sustituyen por el motor analítico ([§33.10](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)): preguntar en `/preguntar` (las conversaciones de antes siguen ahí), consultar métricas con dimensiones y filtros en `/metricas` y la frescura del almacén en `/metricas/catalogo`. `/data-explorer` lleva a `/preguntar`. Para integraciones, `POST /api/v1/analytics/ask` sigue una versión más como alias (responde el motor, con la cabecera `Deprecation`). Las consultas y plantillas guardadas en los constructores retirados se borran con la migración 218.

### 33.3 Informes y constructor de informes

**Informes** (`/reports`; cualquier persona interna, `colaboracion.ver`). Catálogo de métricas y explorador de gráficos.

1. **Métricas**: navega por categoría y abre una en el **Explorador**.
2. **Explorador**: métrica, periodo, tipo de gráfico (diez), filtros por proyecto, persona, departamento o top N. **Guardar**, **CSV** o **PNG**. Compara con el periodo anterior.
3. **Plantillas**: informes predefinidos. **Guardados**: los tuyos (se guardan en el servidor y te siguen a otro equipo).
4. **Programados** (solo responsables, `informes.programar`): nombre, métrica, frecuencia (diaria, semanal, mensual), destinatarios y «adjuntar PDF». Cada fila: **Pausar/Activar**, **Enviar ahora**, **PDF**, editar (también el día y la hora) y borrar; si el último envío falló, dice por qué. Se envían por correo; sin SMTP configurado el envío falla y lo dice.

**Constructor de informes** (`/informes`; `informes.usar` y `analitica.metricas`; `/report-builder` lleva aquí durante una versión). Desde el 24-11-2026 es el **único generador de informes**: sustituye al constructor de entidades, a los presets de BI («Report Builder v2» y «avanzado») y al catálogo de informes de facturación. Un informe es una lista de **métricas del catálogo** del motor analítico ([§33.10](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)), así que sus cifras son las mismas que en BI, Nexus, alertas y paneles.

1. Elige un informe de la lista (de sistema, personalizados por la empresa, propios o compartidos). Los que vienen de un constructor retirado llevan la marca **Revisar**: su forma original (entidad y columnas) no tiene equivalente exacto en métricas.
2. **Ejecutar**: cada métrica sale con su tabla o gráfico, la versión de la métrica, el motor y el recibo. Una métrica que no puedes ver (sin certificar, datos salariales o personales) dice por qué y el resto del informe sale igual.
3. **Exportar** CSV, XLSX o PDF (`exportar.usar`).
4. Con `informes.gestionar` (dirección y PM): **Nuevo**, **Editar** (métrica, dimensiones, filtros, periodo, grano y límite; hasta 12 métricas), **Personalizar** un informe de sistema para toda la empresa y **Borrar** (o volver al de serie).

**Programarlo**: las entregas de BI (`/api/v1/bi/delivery/schedules`) envían un informe de esta lista por correo, Slack o Teams, en XLSX, CSV, JSON o PDF, con «enviar solo si cambia». Todos los programas (estos y los de **Programados**) se guardan en la misma tabla y los envía el mismo proceso cada hora.

**Consejos.** Cada ejecución queda en la auditoría del motor (canal `informe`) con su recibo. Un envío programado lo ejecuta la **identidad de sistema** de la empresa: solo métricas certificadas y nunca datos salariales ni personales.

### 33.4 Predicciones (`/predictions`)

**Qué es.** Previsión estadística de métricas, detección de anomalías y una calculadora de abandono (churn). **No usa modelos de lenguaje.** El «envío condicional de informes» se retiró el 29-11-2026 (F5 del motor analítico): guardaba reglas que ningún proceso enviaba; «enviar solo si cambia» es una opción de las entregas programadas de BI.

**Cómo se usa.**

- **Previsión**: métrica, método (tendencia lineal, Holt, ARIMA, Prophet), periodos (1-24) y **Calcular**. Se dibujan bandas de confianza.
- **Anomalías**: elige la métrica y **Detectar** (IsolationForest o, sin la librería, z-score).
- **Predicción de churn**: escribe las siete cifras del cliente y **Predecir**. No lee datos de la base: usa lo que tecleas.

**Consejos.** Prophet y ARIMA necesitan las dependencias de `requirements-ml.txt`; sin ellas el cálculo cae a Holt. La imagen Docker no incluye las librerías de ML opcionales.

### 33.5 Alertas (`/alerts`)

**Qué es.** Alertas operativas de un motor de reglas, más alertas «inteligentes» sobre métricas de BI. Sin IA. Desde el 24-11-2026 una regla inteligente puede vigilar también una **métrica declarativa certificada** del catálogo (p. ej. horas imputadas): la evalúa el motor analítico con la identidad de sistema de la empresa, y cada evaluación queda en su auditoría (canal `alertas`).

**Para quién.** `alertas.ver` (Dirección, PM y RRHH). Ejecutar el motor a mano, Dirección.

**Cómo se usa.**

- **Operativas**: cada alerta tiene **Ver origen**, marcar como leída y **Resolver**; las resueltas se consultan aparte y las cifras filtran. El motor corre cada día a las 08:00 (`NOTIFICATIONS_ALERTS_TIME`).

  | Regla | Salta cuando |
  |---|---|
  | Sobrecarga | la carga semanal supera el umbral de capacidad |
  | Presupuesto (aviso / crítico / previsión) | el coste o la previsión llega al % del presupuesto |
  | Tarea bloqueada | lleva bloqueada más de N días |
  | Sin imputar | una persona lleva N días sin imputar |
  | Riesgo de plazo | un proyecto activo vence en N días |
  | Riesgo de proyecto | el semáforo único del proyecto (estado actual y previsión) llega al nivel N o peor (1 bajo … 4 crítico; 3 por defecto). Una sola alerta abierta por proyecto: se pone al día si cambia y se resuelve sola si baja (01-12-2026, D-32) |

- **Inteligentes**: crea reglas sobre una métrica (umbral, tendencia, anomalía), edita su nombre, umbral, gravedad y espera entre avisos (la métrica y la condición no) y pulsa **Evaluar ahora**. Revisa el historial y reconoce entradas. Desde el 29-11-2026 las 133 métricas de alerta son métricas de serie del **catálogo único** del motor analítico (`serie_<clave>` en `/metricas`, misma cifra que la alerta): si tu empresa **retira** una en el catálogo, deja de poder elegirse y sus reglas dejan de evaluarse; las de costes por persona solo las ve quien tiene `costes.ver`.

**Consejos.** Cada alerta se activa, se le pone umbral y gravedad en Configuración › **Alertas** (`/settings/alert-config`). Las alertas inteligentes **solo se evalúan al pulsar** «Evaluar ahora». El motor crea las alertas en la aplicación; no manda correo.

### 33.6 EVM, cartera, burnup, flujo acumulado y riesgo

**EVM — Valor ganado** (`/evm`). Cuatro tarjetas (proyectos activos y en riesgo, CPI y SPI medios, presupuesto y gastado) y una tabla por proyecto (% hecho, BAC, EV, AC, CPI, SPI, EAC). Al pulsar una fila, el detalle: PV, CV, SV, ETC, VAC, TCPI. El PV usa la **línea base vigente** del plan. Semáforo con `EVM_INDEX_GREEN_MIN` y `EVM_INDEX_RED_BELOW` (0,90 / 0,85).

**Cartera de proyectos** (`/portfolio`). Agrupa proyectos en carteras con presupuesto y fechas. **Ver dashboard**: presupuesto y gastado, en riesgo, en control, y una tabla con RAG, CPI, SPI y próximo hito. Se refresca cada minuto. No prioriza ni puntúa (eso es la entrada a la cartera, [§20](#20-proyectos-y-planificación)).

**Burnup y velocidad** (`/sprint-charts`). Elige el proyecto (velocidad: puntos planificados y completados por sprint) y un sprint (burnup: alcance, completado y objetivo). La velocidad es en puntos por semana. El alcance se muestra constante: no hay historial de cambios de alcance.

**Flujo acumulado** (`/cumulative-flow`). Diagrama de tareas por estado en el tiempo. Elige proyecto y periodo (7 a 90 días) y pulsa **Foto de hoy** para registrar el día. **Ningún proceso hace la foto solo**: el gráfico tiene solo los días en que alguien la tomó.

**Riesgo del proyecto** (`/risk-scores`). Dos vistas:

- **Riesgo basado en señales**: puntuación de 0 a 100 por proyecto (cronograma 40 %, presupuesto 30 %, alcance 15 %, recursos 15 %), niveles crítico ≥ 75, alto ≥ 50, medio ≥ 25. **Recalcular todo** la refresca. Es una heurística, no IA.
- **Predicciones ML**: modelo entrenado por empresa con sus proyectos terminados (al menos 5). **Entrenar ahora**, versiones del modelo e historial. Se reentrena el día 1 de cada mes.

Los pesos y niveles se ajustan en Config. dinámica, grupo «Riesgo del proyecto». Un proyecto sin datos no cuenta como «riesgo bajo»: se informa aparte.

**Análisis de un proyecto** (`/projects/:id/analytics`), desde la ficha del proyecto.

### 33.7 Exportación de datos y Exportar Excel

**Exportación de datos** (`/exports`; `exportar.ver`: Dirección, PM y RRHH).

1. **Imputaciones**: desde, hasta, XLSX o CSV, **Descargar**. Dirección y RRHH exportan las de todos (`exportar.todo`); el resto, las suyas.
2. **Proyectos**: XLSX o CSV; «incluir costes» solo Dirección y RRHH, importes de proyecto solo Dirección.
3. **Jira**: elige proyecto y **Sincronizar** (importa incidencias como tareas).

**Un solo exportador** (29-11-2026): todas las descargas de tablas (Exportación de datos, Constructor de informes, recursos, entregas programadas de BI y la nueva exportación de una métrica del motor) salen del mismo generador: CSV con BOM para que Excel abra bien los acentos, XLSX con números como números y cabecera fija, PDF con la marca de la empresa, y fórmulas neutralizadas siempre.

**Botón Exportar Excel.** En la cabecera de casi todas las listas. Descarga lo que se ve en pantalla (la tabla visible) como fichero `.xls`. Ojo: es una tabla HTML con extensión `.xls`, Excel avisa del formato y solo incluye las filas visibles (no las de otras páginas). Para datos completos usa Exportación de datos, el CSV del Constructor de informes o la exportación de cada módulo.

### 33.8 Plataforma y gobierno de datos

**Plataforma de datos** (`/data-platform`; `datos.plataforma`, Dirección).

- **Conectores ETL**: conectores predefinidos (Salesforce, HubSpot, Jira, Stripe, Xero, Google Analytics…) y **Nueva fuente REST** para cualquier API JSON. **Configurar** (secretos cifrados, nunca se vuelven a mostrar), **Probar** (extrae sin guardar), **Activar** y **Sincronizar**; **Ver registro** con cada ejecución. Un trabajo horario sincroniza los activos. Algunos conectores necesitan instalar su SDK y la pantalla dice cuál.
- **Microsoft 365**: informes de uso y adopción (la configuración está en Configuración › Informes de Microsoft 365).
- **Informes predefinidos**, **Tiempo real** (KPI en directo) y **Linaje y versiones**.

**Gobierno del dato** (`/data-governance`; Dirección). Solicitudes RGPD de BI (acceso, supresión, portabilidad), consentimientos, **máscaras** de campos (hash, ocultar, suprimir, seudonimizar), políticas, auditoría de accesos a BI (quién leyó qué y desde qué IP), linaje, clasificación de campos y **Ejecutar checks** de gobierno (almacén sin cargar o con más de 26 h, informes programados con error, sin programaciones activas). Incluye el panel de **colaboración en paneles**: comentarios, vistas compartidas, accesos, versiones y notificaciones.

**BI en Teams y SharePoint.** Una página de indicadores (ingresos, coste y horas del mes pasado, anomalías, previsión, proyectos en riesgo) se puede incrustar como pestaña de Teams o web part de SharePoint, con un token de incrustación revocable por cuadro y empresa. La configuran Dirección (API `/api/v1/m365/bi/*` y `/api/v1/bi/embed/*`); los dominios que pueden incrustarla, `BI_EMBED_FRAME_ANCESTORS` más los de la empresa. Ver [§9](#9-integraciones-y-pruebas-de-conexión).

**Consejos.** El RGPD de la plataforma (bloqueos legales, retención, supresión completa) está en [§15](#15-grc-auditoría-retención-rgpd-y-cumplimiento). La supresión sustituye las copias exactas del nombre o el correo; no reescribe menciones dentro de textos libres.

### 33.9 Umbrales de semáforo

Cada métrica con semáforo (verde, ámbar, rojo) tiene **una sola definición por empresa**, que usan igual el servidor, las pantallas y el portal. Se editan en Configuración › Config. dinámica › **Semáforos** (Dirección); riesgo, salud y EVM en sus grupos. Al guardar se valida el rango y el orden del par.

| Métrica | Aviso / crítico por defecto | Sentido |
|---|---|---|
| Presupuesto consumido | 70 % / 90 % | más es peor |
| Carga de una persona | 85 % / 100 % (infrautilizada < 50 %) | más es peor |
| Semana sobrecargada | 42 h | más es peor |
| Cumplimiento de SLA | 90 % / 75 % | menos es peor |
| Progreso de OKR | 60 % / 30 % | menos es peor |
| NPS | 50 / 0 | menos es peor |
| Margen | 50 % / 30 % | menos es peor |
| Sprint: completitud / velocidad | 80 / 50 %; 85 / 50 % | menos es peor |
| Días que faltan (contratos, licencias) | 30 / 14 días (horizonte 90) | menos es peor |
| Riesgo (0-100) | alto 50 / crítico 75 | más es peor |
| Salud de proyecto | 70 / 45 | menos es peor |
| Índices EVM (CPI/SPI) | 0,90 / 0,85 | menos es peor |

Los cambios de umbral quedan en el registro de cambios de ajustes (quién, cuándo, antes y después).

### 33.10 Motor analítico: preguntar a los datos, métricas y capa semántica

**Qué es.** El motor analítico propio de contecflow (29-11-2026). Contesta con **cifras gobernadas**: salen de la capa semántica de tu empresa (qué tablas y columnas existen, qué significan y quién puede verlas), de métricas certificadas que compila el sistema (el modelo de lenguaje nunca escribe el SQL de una métrica) y de una consulta de solo lectura. Cada respuesta dice **de dónde sale el dato** (PostgreSQL en directo o el almacén analítico de tu empresa, por qué ese motor y hasta cuándo está al día) y trae un **recibo verificable** firmado. Manual técnico: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) (§12, pantallas).

Tres pantallas en la categoría **Analítica y BI**:

| Pantalla | Ruta | Capacidad | Para qué |
|---|---|---|---|
| Preguntar a los datos | `/preguntar` | `analitica.preguntar` (internos) | Conversación en lenguaje natural con el motor |
| Métricas | `/metricas` | `analitica.metricas` (internos) | Catálogo de métricas, ficha y consulta gobernada; crear, certificar y retirar con más permisos |
| Capa semántica | `/metricas/catalogo` | `analitica.catalogo` (Dirección y PM) | Entidades, columnas y su sensibilidad, relaciones, glosario, frescura del almacén y ejemplos validados |

`/ask-company` y `/data-explorer` llevan a `/preguntar` (el explorador antiguo se retiró en la fase F4). Nexus (asistente y agente) y MCP responden las cifras con este mismo motor: ver [§38.2](#382-nexusassist-el-asistente), [§38.3](#383-nexusagent-el-agente-con-aprobación-humana) y [§39](#39-mcp-agentes-de-código-externos).

**Preguntar a los datos (`/preguntar`).** Es un chat como el resto: tus preguntas a la derecha, las respuestas del motor a la izquierda; a la izquierda de la pantalla, tus conversaciones (buscar, abrir, **Nueva conversación**, borrar desde la cabecera).

1. Escribe la pregunta (Intro envía; Mayús+Intro, nueva línea) o pulsa un ejemplo. Mientras responde verás la fase (entendiendo, consultando, verificando, dibujando, redactando); **Detener** la corta.
2. Si la pregunta se puede entender de varias formas (año natural o fiscal, con o sin IVA…), el motor **pregunta antes de dar un número**: pulsa las opciones que apliquen (puedes contestar solo una) y **Preguntar con esto**, o **Contesta igual** para que use la interpretación más probable y la diga.
3. La respuesta trae: el texto, el **gráfico** (barras, líneas, áreas, tarta, dispersión, embudo, combinado o cifra; si los datos no encajan en ninguno, solo tabla), la **tabla** (ordenable; en la burbuja, las primeras 200 filas), **de dónde sale el dato** y la **confianza** (alta, media o baja, con «este número es frágil» cuando tiene poco respaldo). La confianza mide cuánto respaldo tiene la cifra (métrica certificada, comprobaciones superadas, correcciones), no si es correcta.
4. **Cómo se ha calculado** despliega el modo (métrica compilada o SQL validado), la métrica y su versión, las uniones, el alcance de datos aplicado, el tiempo y la **verificación** (ventana temporal, serie, desglose, ranking, frescura, resultado vacío o recortado…). El **SQL ejecutado** solo se ve con `analitica.catalogo` o `analitica.auditar`.
5. **Recibo** abre el recibo: firmado o no, clave (`kid`), contenido; **Verificar firma** lo comprueba contra la clave del despliegue y **Descargar JSON** lo guarda para verificarlo fuera. El recibo acredita **cómo** se obtuvo la cifra, no que sea correcta.
6. Pulgar arriba o abajo para **valorar** (abajo pide un comentario opcional): alimenta la corrección del motor.
   - **¿Por qué ha cambiado?** (`analitica.metricas`, también en la ficha de una métrica certificada): elige el periodo anterior y el reciente (por defecto, 30 días y los 30 anteriores) y, si quieres, una dimensión; sale el total de cada periodo, la diferencia y la variación, un gráfico de barras con la diferencia por valor y la tabla con el **aporte** de cada valor al cambio. En medias y ratios el cambio no se puede repartir: se avisa y no hay aporte. Cada periodo queda auditado y con recibo.
   - **Guardar como ejemplo** (`analitica.catalogo`): confirma y el motor reutilizará esa pregunta y su plan como ejemplo validado en preguntas parecidas (auditado).
7. **Motor de consulta** (arriba): Automático (recomendado), PostgreSQL en directo o Almacén analítico.

**Lo que nunca verás en una respuesta** (30-11-2026). Ni ids técnicos ni nombres de vistas, tablas o columnas: un proyecto, cliente, tarea, ticket o persona sale por su **código y nombre** (si no puedes ver el nombre de una persona, como «Persona 1»), las columnas de la tabla y los ejes del gráfico llevan su nombre de negocio y su unidad (h), y la respuesta dice el **periodo**, la unidad y los **totales**. Las aclaraciones hablan en el mismo lenguaje y sus opciones son valores reales (p. ej. los roles de la empresa), nunca «X, Y, Z». Para preguntar por **personal interno o externo** existe el dato «Tipo de personal» (externo = rol Externo o persona dada de alta en un proveedor; interno, el resto): «horas de internos y externos por proyecto» se contesta sin preguntar. Lo mismo vale para **todo** lo que sale del motor (consulta de una métrica, paneles, informes, exportaciones Excel/CSV/PDF, Nexus): cabeceras con su nombre de negocio en tu idioma y su unidad, nunca un id. Las personas dadas de baja salen con su nombre en sus horas (y no cuentan como «personas activas»); con alcance propio, las demás personas salen como «Persona 1». Tras actualizar, «Horas imputadas» y «Horas facturables» siguen certificadas (solo ganan dimensiones; si ya habían pasado a borrador, un administrador las **certifica**) y **«Personas activas» vuelve a borrador: un administrador tiene que certificarla**; mientras, su tesela enseña el dato del panel con el motivo. Detalle técnico: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §18 y §18.7.

**Métricas (`/metricas`).** Lista con métrica, categoría, tipo (declarativa o calculada), entidad base, estado (borrador, certificada, retirada) y versión (huella de lo que se calcula). Quien solo tiene `analitica.metricas` ve las **certificadas**; con `analitica.catalogo`, todas y el filtro de estado.

1. Pulsa una fila para abrir su **ficha** (definición, versión, certificación, propietario; con `analitica.catalogo`, también la expresión, quién la creó y el último ensayo).
2. **Consultar**: marca dimensiones, añade filtros (columna, condición, valor; varios valores separados por comas), acota el periodo con el selector de periodo común (y, si quieres, **Serie temporal** por día, semana o mes) y elige motor. El resultado es una respuesta completa (gráfico, tabla, origen del dato, recibo). Nunca se escribe SQL: la pantalla arma la intención y el servidor compila.
3. **Nueva métrica** / **Editar** (`analitica.catalogo`): clave, categoría, tipo, etiqueta y descripción en castellano, inglés y chino, entidad base y expresión (`SUM(horas)`) o implementación del registro (calculada), dimensiones, grano y gráfico por defecto. Se guarda en **borrador**; editar la definición de una certificada la devuelve a borrador.
4. **Ensayar** compila y ejecuta la métrica sin leer datos (obligatorio antes de certificar).
5. **Certificar** (`analitica.certificar`, administración) la convierte en la cifra oficial. **Nunca la certifica quien la creó** (lo hace otro administrador) y la versión actual tiene que estar ensayada; la ficha explica por qué el botón está desactivado.
6. **Retirar** (`analitica.certificar`): deja de poder consultarse y de usarse en respuestas.
7. Pestaña **Auditoría** (`analitica.auditar`): todas las preguntas y consultas de la empresa con fecha, canal, métrica, motor, estado (respondida, sin filas, pidió aclaración, con error, rechazada), filas y tiempo; pulsar una fila abre su recibo.

**Capa semántica (`/metricas/catalogo`).**

- **Entidades**: etiqueta, vista, columna de fecha, columnas y origen (producto o empresa); el interruptor oculta o muestra la entidad al motor. Pulsa una para ver sus **columnas** con su **sensibilidad** (pública, interna, personal, salarial), capacidad requerida, unidad, sinónimos y visibilidad. Editar una columna: etiquetas en tres idiomas, sensibilidad, capacidad, unidad, sinónimos y visible. **Bajar la sensibilidad o quitar la capacidad es desclasificar**: solo lo hace quien certifica (`analitica.certificar`).
- **Relaciones**: n:1 entre entidades (de claves ajenas, medidas o manuales); activar o desactivar y **Nueva relación**.
- **Glosario**: término, definición en tres idiomas, alias y la entidad o métrica a la que apunta; el motor lo usa para entender las preguntas.
- **Frescura del almacén**: si el almacén está activado, su tamaño, si falta el motor del almacén o el rol de solo lectura, y por entidad el estado, filas, última carga, última carga completa, antigüedad y error. **Cargar cambios** (incremental) y **Carga completa** se hacen en segundo plano.
- **Ejemplos validados** (30-11-2026): el banco de ejemplos que el motor reutiliza sin preguntar al modelo y que le enseña en preguntas parecidas. Busca por texto y filtra por estado (activos por defecto), tipo (validada, corrección, certificada) y origen (motor o banco anterior migrado). Cada fila dice el plan (la métrica o «SQL»), los usos, quién lo validó y cuándo. Pulsa una fila para ver el plan completo. **Retirar ejemplo** (con confirmación) hace que el motor deje de usarlo, sin borrarlo; **Volver a activar** lo recupera. Los del banco anterior sin plan no se reactivan: guarda la pregunta otra vez como ejemplo. Todo queda en la auditoría.

**Catálogo único de métricas (29-11-2026, F5).** Las cifras de BI, de las alertas, del motor y de Nexus salen de **un solo catálogo por empresa** (`/metricas`): las declarativas del motor, las **110 métricas** del explorador de Informes (tipo calculada, con su ficha en castellano, inglés y chino) y las **133 series** de las alertas inteligentes (`serie_<clave>`). Todas llegan en borrador y se certifican igual; si la empresa retira una, desaparece también del explorador de Informes y de las alertas. Las de datos salariales (coste por persona, perfiles de coste) exigen `costes.ver` y las de datos personales (ausencias por persona, sobrecarga, evaluaciones) `analitica.datos_personales`. **Exportar** en una consulta (`POST /api/v1/analitica/metricas/{clave}/exportar?formato=csv|xlsx|pdf`, con `exportar.usar`) descarga el mismo resultado con su recibo (cabecera `X-Recibo`) y deja la exportación en la auditoría. La **sensibilidad de campo** de Gobierno del dato es la de la capa semántica (`/metricas/catalogo`). Manual: [docs/MOTOR_ANALITICO.md §14](docs/MOTOR_ANALITICO.md).

**Paneles que leen del catálogo (30-11-2026).** Las teselas de los paneles de Finanzas (ingresos, costes, margen bruto, clientes activos, pipeline sin ponderar, facturas pendientes), Métricas del service desk (abiertos, resueltos, MTTR, brechas e indicador de cumplimiento del SLA) y Equipo (tamaño, OKR, ausencias de hoy y pendientes) muestran la cifra del catálogo —la misma que BI, «Preguntar a los datos» y Nexus— con su origen debajo («Catálogo: clave vX · motor · frescura»); si la métrica aún no está certificada o no tienes permiso, la tesela enseña el dato del panel y el motivo. Cada lectura queda en la auditoría del motor con el canal **Panel**. El pipeline y las oportunidades abiertas del panel de Finanzas ya no cuentan las canceladas. En NexusAssist, al volver a una conversación de «Preguntar a los datos» se recuperan también las respuestas del motor (tablas, gráficos y recibos) y se sigue en la misma conversación. El Excel y el PowerPoint del panel de BI salen en tu idioma, y la narrativa ejecutiva vuelve a hablar de margen medio, oportunidades abiertas y proyectos en riesgo alto. Manual: [docs/MOTOR_ANALITICO.md §17](docs/MOTOR_ANALITICO.md).

**Consejos.** Pregunta por una cosa cada vez y di el periodo («el mes pasado», «en 2026»). Si la cifra se usará fuera, abre el recibo y descárgalo. Sin proveedor de IA configurado, «Preguntar a los datos» lo dice y las métricas se siguen consultando. Las columnas personales y salariales solo salen a quien tiene su capacidad; el resto ve lo de sus proyectos si no tiene `analitica.ver`. GRC: cada pregunta y consulta queda auditada con su recibo; retención y bloqueo legal de preguntas, conversaciones y valoraciones; la copia y la supresión RGPD las incluyen ([docs/MOTOR_ANALITICO.md §7](docs/MOTOR_ANALITICO.md)). Desde el 30-11-2026 la copia y la supresión RGPD también recorren los comentarios y reacciones en paneles de BI, y las instantáneas de datos de BI tienen su tipo de retención («Instantáneas de datos de BI», con bloqueo legal).

**Procesos, cumplimiento y despliegue (30-11-2026, cierre del motor).** En BPM hay dos procesos del motor: «Certificación de métricas» (propuesta, ensayo, revisión de negocio, certificación por un administrador distinto del autor, publicación, revisión periódica y retirada) y «Revisión de preguntas analíticas» (una pregunta valorada en negativo o con confianza frágil se corrige en el catálogo o se valida como ejemplo). El informe de cumplimiento de GRC mide la analítica conversacional con tres controles (`analytics_signed_receipts`, `analytics_metric_certification_sod` y `analytics_question_audit_and_spend`: recibos firmados, certificación con separación de funciones, auditoría de preguntas, columnas sensibles y tope de gasto de IA) y Certificaciones los usa para medir «Enmascaramiento de datos». Para implantarlo: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §E (rol de solo lectura `contecflow_analitica`, clave de firma de los recibos `ANALITICA_CLAVE_FIRMA` y su rotación, almacén DuckDB por empresa y su copia); `setup.sh`, `setup.bat` y `setup docker` generan la clave si falta. Manual técnico: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md).

---

## 34. BPM: procesos

**Qué es.** Diseñar, publicar y ejecutar procesos de negocio en BPMN 2.0 (`/bpm`, menú **IA y automatización → BPM Procesos**). Guía completa: [docs/BPM.md](docs/BPM.md).

**Para quién.** Todo el personal interno usa los procesos y completa sus pasos (`bpm.usar`). Quien los diseña, publica y gobierna tiene `bpm.gestionar`. Cada empresa ve solo los suyos.

**Cómo se usa.**

1. **Modelar.** Editor gráfico con panel de propiedades, o importa un `.bpmn` (sin DTD ni entidades: sin XXE). Tareas de usuario y de servicio, compuertas exclusivas, inclusivas y paralelas, subprocesos, llamadas a otros procesos, temporizadores, mensajes, errores y eventos de borde.
2. **Asignar y fijar plazos.** A una persona, a quien inició, a roles, a grupos de aprobación o a colas; plazo por tarea con aviso y escalado; formularios tipados; variables con tipo y marca de dato personal.
3. **Versionar.** Borrador → publicada → retirada. Solo se publica lo ejecutable; las instancias en curso siguen en su versión (con migración opcional). **Probar** simula sin escribir nada. Los datos del proceso (nombre, responsable, SLA) se editan y el proceso se puede **duplicar**.
4. **Ejecutar.** Bandeja (también en **Bandeja de entrada** `/inbox`, pestaña **Procesos**), instancias con su diagrama e historial; suspender, reanudar, cancelar, reasignar y reintentar. Las instancias atascadas y las de los subprocesos se abren con sus datos. Mensajes por API con clave de negocio.

**Tareas automáticas.** Lista cerrada, sin código: ticket, cambio, demanda, aprobación, políticas, aviso y variables, con reintentos e incidentes.

**Métricas.** Duración (media, p50, p90), cuellos de botella, instancias atascadas y fuera de plazo.

**GRC.** Auditoría de cada acción; retención y bloqueo legal (tipo `bpmn_instances`); RGPD (copia y supresión de las variables marcadas como personales); segregación de funciones opcional (`BPMN_SEGREGACION_DE_FUNCIONES`: quien diseña o publica una versión no aprueba en sus instancias). Ver [15](#15-grc-auditoría-retención-rgpd-y-cumplimiento).

**Ajustes** (Configuración → Config. dinámica → Automatizaciones, por empresa): `BPMN_MAX_AUTOMATIC_STEPS` (500), `BPMN_MAX_XML_BYTES` (2.000.000), `BPMN_MAX_VARIABLES_BYTES` (65.536), `BPMN_SERVICE_RETRIES` (3), `BPMN_STUCK_HOURS` (72) y `BPMN_SEGREGACION_DE_FUNCIONES` (apagado). Migración `204_bpm`.

**Consejo.** Para reacciones automáticas a eventos (crear tareas, avisar, cambiar estados) usa [Automatizaciones](#35-automatizaciones); el BPM ordena el trabajo de las personas de principio a fin.

### 34.1 Flujos de otros editores en el BPM

**Qué es (30-11-2026, migración `227_flujos_en_bpm`).** Todo flujo definido en otro editor aparece solo en el BPM como proceso, siempre sincronizado: flujos de aprobación, reglas y flujos de automatización, flujos de demanda, estados de proyecto, flujos del diseñador del service desk, políticas y ciclos de vida de ticket. Cada uno sigue ejecutándose en su motor; el BPM los documenta. Manual: [docs/BPM.md](docs/BPM.md) §12.

**Cómo se ve.** En el catálogo, cada uno lleva la etiqueta de su origen y se filtra con **Origen** (barra lateral). El detalle es de solo lectura: el botón **Abrir en su editor** lleva a donde se cambia (si tienes permiso), y al guardar allí el BPM crea una versión nueva sola. Muestra el responsable y las **cifras de uso medidas** de los últimos 90 días: ejecuciones, duración media y p90 y el paso donde más se atasca; lo que su motor no registra sale como «Sin datos», nunca como 0. Se puede duplicar para modelar una variante propia.

**Sincronización.** Al guardar en el editor (tras confirmar), al arrancar la aplicación (todas las empresas) y cada noche (`bpm_flujos_reconciliar`). Con huella: sin cambios no hay versiones nuevas. Si el origen se borra o se desactiva, el proceso se archiva con sus versiones. Quien tiene `bpm.gestionar` puede forzarlo: `POST /api/v1/bpmn-processes/flujos/sincronizar`.

**GRC.** Auditoría encadenada de cada alta, versión, archivado y reactivación; las versiones y el responsable son evidencia de la medida `procesos_documentados` de Certificaciones (control «Procedimientos de operación documentados»). No entran en la retención (son documentación de procesos). Excluido a propósito y por qué: [docs/BPM.md](docs/BPM.md) §12.1.


### 34.2 Núcleo común de los motores de flujo

**Qué es (30-11-2026, migración `238_flujos_motor_comun`; [docs/propuestas/FLUJOS_EN_BPM.md](docs/propuestas/FLUJOS_EN_BPM.md)).** BPMN, aprobaciones, reglas y flujos de automatización, diseñador del Service Desk y demanda comparten un núcleo (`app/services/flujos_comunes/`): un lenguaje de condiciones (el de políticas, con traza), un reloj (la tarea `flujos-reloj`, cada minuto, despierta lo que vence en todos), la misma segregación de funciones y el mismo quórum al decidir (también en los dos comités de cambios, cuyos votos están en una tabla), un catálogo de acciones (webhook, ticket, tarea…) y un historial de ejecución con duración. Las pantallas y los editores no cambian.

**Ajuste.** `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` (Configuración, por empresa; apagado de serie): los plazos de los pasos de aprobación y de las fases de demanda cuentan horas laborables del calendario SLA de la empresa.

**GRC.** Quien pidió un cambio de proyecto ya no puede votarlo en el CAB, y quien lanza un flujo del diseñador no aprueba su nodo de aprobación: 403 y queda en el registro SoD. Proceso BPM *Núcleo común de los flujos*.

**Flujos de automatización y diseñador del Service Desk en el motor BPMN (30-11-2026, migración `240_flujos_en_motor_bpmn`; [docs/BPM.md](docs/BPM.md) §15).** Al guardar, cada flujo de automatización y cada blueprint publicado se traduce a un proceso BPMN ejecutable (su proceso en el BPM) y sus ejecuciones nuevas corren en el motor BPMN común. Los editores, el historial de ejecuciones, las ejecuciones del diseñador, «Reanudar» y «Cancelar» se ven y funcionan igual; además salen en «Ejecución» del BPM y las aprobaciones del diseñador se pueden decidir desde su bandeja (con la misma segregación). Lo que ya estaba en curso termina en el motor de antes, y este se retira solo (copia comprobada a las instancias del BPM, con los mismos ids) cuando ya no le queda nada en curso. **Ajuste** `FLUJOS_EN_MOTOR_BPMN` (Configuración › Automatizaciones, por empresa; encendido de serie): apagado, lo nuevo de esa empresa vuelve al motor de antes mientras no se haya retirado.

**Códigos de cambio.** Los `CR-` de las peticiones de cambio salen ya de una sola secuencia por empresa (antes el portal tenía la suya y podía repetir un código): [docs/NUMERACION.md](docs/NUMERACION.md) §1.1.

---

## 35. Automatizaciones

**Qué es.** Reglas «si pasa esto (disparador), y se cumple esto (condiciones), entonces haz esto (acciones)» que corren solas dentro de la empresa. Pantalla **Automatizaciones** (`/automations`), en el menú **IA y Automatización**. **No usan IA.**

**Para quién.** La pantalla, `ia.ver` (Dirección y PM). La API de reglas, los responsables (`automatizacion.gestionar`).

**Cómo se usa.**

1. Pulsa **Nueva regla**. Nombre, descripción y proyecto (vacío = todos los de la empresa).
2. Elige el **disparador**. Solo se ofrecen los que algo emite de verdad.
3. Opcional: **Añadir condición** (campo, operador, valor). Con dos o más, **Se cumplen todas** o **Basta con una**; se pueden anidar grupos. Operadores: igual, distinto, mayor que, menor que, contiene. Una condición que no se puede evaluar cuenta como falsa.
4. Con el disparador **Programada**, aparece **Cuándo**: cinco campos (minuto, hora, día, mes, día de la semana) en la zona de la empresa, con plantillas (cada día a las 9:00, laborables a las 9:00, lunes a las 8:00, día 1 del mes, cada hora). La tarjeta enseña la próxima ejecución.
5. Añade una o más **acciones** (los parámetros obligatorios llevan `*`) y guarda.
6. En cada tarjeta: **Pausar/Activar**, **Probar** (simulación: dice qué haría cada acción, sin ejecutar nada), **Historial** (ejecuciones reales y el resultado de cada acción) y borrar.

**Ver plantillas** ofrece siete reglas de ejemplo listas para usar.

**Disparadores** (36):

| Área | Disparadores |
|---|---|
| Tareas | creada, cambio de estado, asignada, completada, bloqueada; vencida y fecha cercana (barrido periódico) |
| Proyectos | creado, cambio de estado, riesgo alto; umbral de presupuesto (barrido) |
| Sprints | iniciado, terminado |
| Horas y equipo | parte enviado, parte rechazado; parte no enviado (barrido, desde `AUTOMATIONS_TIMESHEET_WEEKDAY`); ausencia pedida, aprobada, rechazada |
| Service desk | ticket creado, resuelto, reabierto, escalado, SLA en riesgo, SLA incumplido |
| Finanzas y CRM | gasto enviado, aprobado, rechazado; cambio de etapa de oportunidad; factura enviada, pagada; factura vencida (barrido) |
| Aprobaciones | pedida, aprobada, rechazada |
| Calendario | programada (cron) |

**Acciones** (16): crear alerta; notificar a la persona del evento; notificar a un rol; enviar correo; llamar a un webhook (HTTPS, sirve para RPA: Power Automate, Zapier, Make, n8n, UiPath); mensaje a Slack o a Teams; cambiar estado o prioridad de la tarea; crear tarea; cambiar estado del proyecto; escalar ticket; cambiar estado del ticket; asignar (a una persona o al miembro de un rol con menos carga); actualizar un campo permitido (fechas admiten `+N`/`-N` días); abrir una aprobación sobre el registro del evento.

**Ejemplos.**

- «Si un ticket incumple el SLA, escálalo y avisa al rol PM».
- «Si una factura está vencida, manda un correo a administración».
- «Los lunes a las 8:00, crea una alerta de revisión semanal en el proyecto X».
- «Si un gasto supera 1 000 € (condición sobre el importe), abre una aprobación».

**Límites y comportamiento.**

- Las acciones corren **después** de guardar el cambio, en el worker: una regla nunca bloquea ni deshace el cambio que la disparó. El efecto llega en menos de un minuto.
- Los disparadores por barrido actúan **una vez por regla y elemento** (una tarea vencida avisa una vez por fecha de vencimiento).
- Una acción que falla queda registrada y las siguientes siguen. Correos, webhooks y mensajes no se pueden deshacer.
- Una acción puede disparar otra regla; la cadena se corta en `AUTOMATIONS_MAX_CHAIN_DEPTH` (3).
- Las reglas programadas tienen la precisión del barrido (`AUTOMATIONS_SCAN_MINUTES`, 15 min; solo entorno).

**Configuración** (Config. dinámica, grupo «Automatizaciones», por empresa): `AUTOMATIONS_ENABLED` (apagado: no corren, Probar sigue simulando), `AUTOMATIONS_MAX_CHAIN_DEPTH`, `AUTOMATIONS_DEADLINE_DAYS` (2), `AUTOMATIONS_TIMESHEET_WEEKDAY` (5 = viernes), `AUTOMATIONS_WEBHOOK_TIMEOUT_SECONDS` (10). El correo usa `SMTP_*`; Slack y Teams, la URL de la regla o la integración activa de la empresa.

**Consejos.** Prueba siempre con **Probar** antes de activar. Para procesos con varios pasos humanos usa BPM ([§34](#34-bpm-procesos)), no automatizaciones.

---

## 36. Aprobaciones

Contecflow tiene **un solo motor de aprobaciones** para gastos, partes de horas, ausencias, cambios de proyecto, facturas, presupuestos, traspasos de presupuesto, documentos y acciones de agentes externos (MCP). Las reglas de negocio (bloquear, pedir más niveles, avisar, exigir documentos) son **políticas**; el motor ejecuta los pasos que resultan.

### 36.1 Bandeja de aprobaciones (`/approvals`)

**Qué es.** Las solicitudes en las que te toca decidir el paso actual. También aparece dentro de la **Bandeja de entrada** (`/inbox`).

**Para quién.** Cualquier persona interna (`colaboracion.ver`): cualquiera puede ser aprobador.

**Cómo se usa.**

1. Filtra por tipo.
2. Abre una solicitud. Verás el resumen y, si viene de una política, el exceso, los niveles añadidos («paso añadido por política») y **Ver por qué**.
3. **Aprobar** o **Rechazar** con una nota (el rechazo pide motivo). Si el paso exige adjunto, súbelo.
4. Para varias a la vez, selecciónalas y apruébalas en bloque. La pestaña **Historial** guarda las ya resueltas.
5. **Fuera de la oficina**: indica un delegado y las fechas. Mientras dure, tu delegado (de la misma empresa y activo) recibe y puede decidir tus aprobaciones.

**Aprobar por correo.** Cada aprobador recibe un correo con un enlace firmado para él y ese paso, válido `APPROVAL_EMAIL_LINK_HOURS` (72 h). Abre `/approvals/decide`, una página sin login con el resumen; la decisión se toma con un botón (abrir el enlace no decide nada, porque los antivirus de correo abren enlaces solos). Pasa las mismas comprobaciones que la bandeja. Si ya se decidió o el paso cambió, el enlace responde que ya no vale.

**Consejos.** **Nadie aprueba lo suyo** (segregación de funciones), sea cual sea el flujo. Los recordatorios y vencimientos los procesa una tarea cada hora.

### 36.2 Motor de aprobaciones

| Pieza | Qué hace |
|---|---|
| **Flujo** | Por tipo de entidad, con condiciones de uso (importe mayor o hasta, departamento, categoría, proyecto, excede una política). Se elige el flujo activo más específico que encaja; si no, el predeterminado. |
| **Paso** | Aprobador: persona, rol, responsable, N-ésimo responsable, cualquiera del departamento o **grupo**. Puede ser opcional, de **informar** (avisa y sigue) o con condición propia. Varios pasos con el mismo orden forman una etapa **en paralelo**. |
| **Quórum** | Un paso en paralelo avanza al alcanzar el número de aprobaciones exigido; no se vota dos veces. |
| **Auto-aprobación** | Reglas del flujo (importe, departamento, categoría) que aprueban al crear la solicitud, salvo que una política haya añadido niveles. |
| **Encadenamiento** | Al aprobarse, abre una solicitud en otro flujo. |
| **Vencimiento** | Cada paso tiene horas límite (72 por defecto) y una acción al vencer: escalar a una persona, auto-aprobar o rechazar. Antes avisa con recordatorios cada N horas. |
| **Delegación** | Un aprobador puede delegar su paso; queda registrado. |

Estados de una solicitud: **pendiente**, **aprobada**, **rechazada**, **cancelada**. Un rechazo la cierra; la decisión final se aplica a la entidad (el gasto pasa a aprobado, la ausencia se concede…).

Tipos que se abren y se aplican solos: documentos (por categoría), gastos, partes de horas, ausencias, cambios de proyecto, facturas, presupuestos, traspasos y acciones MCP. El diseñador ofrece otros tipos (hito, compra, contrato, entregable…), pero para esos la solicitud se crea a mano o por una automatización y aprobarla **no cambia nada** en la entidad.

### 36.3 Motor de políticas y reglas (`/settings/policies`)

**Qué es.** Configuración › Aprobaciones y políticas › **Políticas y reglas**. Un motor común de políticas: cada proceso registra un *dominio* (hoy **Gastos** y **Ausencias**). Una política dice a quién aplica, cuándo está en vigor y, regla a regla, qué pasa si se cumple una condición. Todo se edita en pantalla, sin JSON.

**Para quién.** Dirección (`org.administrar`).

**Cómo se usa.**

1. Pestaña **Políticas**: elige el dominio y **Nueva política**.
2. **Definición y ámbito**: nombre, prioridad, fechas y ámbito (departamentos, equipos, roles, ubicaciones, personas; vacío = toda la empresa).
3. **Reglas**: *Si se cumple* (árbol de grupos **Todas/Alguna** con condiciones del dominio) → *Entonces* (resultados) → opcional **bandas por exceso** sobre una referencia (valor fijo, otro campo o una **tabla de referencia** por país, ciudad y categoría), p. ej. «hasta 20 % → +1 nivel; más → +2».
4. **Resultados posibles**: permitir, auto-aprobar, avisar, exigir justificación, exigir adjunto, añadir aprobación (niveles o pasos concretos), notificar, bloquear, fijar un campo, etiquetar; y los propios del dominio (ausencias: cupo y lista de espera).
5. **Validar**, **Guardar borrador**, **Simulador** (reaplica la política a las últimas N entidades y enseña qué cambiaría frente a lo publicado, sin guardar ni avisar), **Publicar**, **Nueva versión**, **Versiones** y **Desactivar**.
6. **Tablas de referencia**: rejilla de valores por país, ciudad y categoría con moneda y vigencia; **Importar CSV/XLSX** solo rellena la rejilla para revisarla.
7. **Tipos de documento**: la lista de tipos de justificante de la empresa.

**Cómo se resuelven los conflictos.** Bloquear gana a todo. De los niveles pedidos, el **máximo** (no la suma). Requisitos, avisos y notificaciones se suman. Auto-aprobar solo si no hay nada más. Una condición que no se puede evaluar (p. ej., falta el tipo de cambio) no dispara la regla y añade un aviso: falla hacia la revisión humana, nunca hacia aprobar o bloquear.

**Consejos.** Carga los ejemplos del dominio (**Cargar ejemplos**) para partir de algo realista; quedan en borrador. Usa el simulador antes de publicar.

### 36.4 Configuración de flujos (`/settings/approval-workflows`)

**Qué es.** Configuración › Aprobaciones y políticas › **Flujos de aprobación**. Para Dirección (`org.administrar`).

**Pestañas.**

| Pestaña | Para qué |
|---|---|
| **Flujos** | Crear un flujo: tipo de entidad, categoría (documentos), predeterminado, flujo encadenado, condiciones de uso y reglas de auto-aprobación (con controles, sin JSON). Añadir pasos y editar su nombre y descripción. **Validar** y **Publicar**; **Clonar versión** para cambiar uno publicado. **Diseñar gráficamente** abre un lienzo con nodos de aprobar, informar, condición (ramas Sí/No), paralelo y fin; al guardar se compila en pasos. |
| **Plantillas** | Crear un flujo desde una plantilla. |
| **Simulador** | Qué flujo y qué ruta tomaría una solicitud (eliges al solicitante en el selector de personas). |
| **Cuellos de botella** | Tiempo medio, rechazo, pendientes y riesgo de SLA por paso, con recomendaciones. |
| **Grupos** | Grupos de aprobadores. |
| **Carga** | Pendientes y tiempo de respuesta por aprobador; marca sobrecargados. |
| **Matriz** | Qué flujo está activo para cada tipo de entidad. |

**Consejos.**

- Crea un flujo **predeterminado** por cada tipo que uses y flujos más específicos con condiciones para los casos especiales.
- Guardar un diagrama sustituye los pasos del flujo también para las solicitudes pendientes en él (el diseñador dice cuántas).
- Para que los agentes externos puedan escribir con aprobación humana, crea un flujo de tipo «Acción de agente externo (MCP)» (ver [§39](#39-mcp-agentes-de-código-externos)).
- El bloqueo por incumplimiento de SLA del flujo se guarda pero hoy no se aplica.

**Más detalle.** `docs/APPROVAL_ENGINE.md` (modelo, ciclo de vida y vencimientos). Ausencias gobernadas por reglas: [§22](#22-ausencias).

---

## 37. Colaboración: chat, llamadas y reuniones

### 37.1 Chat

**Qué es.** Chat interno al estilo Teams (`/chat`): espacios, equipos y canales, conversaciones directas y de grupo, hilos, reacciones, mensajes fijados y guardados, borradores, búsqueda, presencia, adjuntos, llamadas y comandos.

**Para quién.** Personal interno (`colaboracion.ver`). La administración del chat (retención, cumplimiento, webhooks) es de administración: **Configuración › Seguridad y GRC › Administración del chat** (`/settings/chat-admin`). Las políticas de retención y los webhooks se editan, se apagan y se borran; una política por equipo o canal pide elegir cuál.

**Cómo se usa.**

1. **Nueva conversación** (botón de la cabecera) crea un canal o un grupo; desde una persona se abre un mensaje directo.
2. Escribe `@` para mencionar (le llega a su bandeja, pestaña Menciones).
3. Adjunta ficheros con el clip. Pasan por la validación de subidas y el antivirus si está activo. Cada adjunto (con sus versiones, su miniatura y su texto para la búsqueda) es un documento del gestor propiedad del chat (01-12-2026, D-27): solo lo ven los participantes de la conversación y no sale en Documentos ([docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §28).
4. Menú de cada mensaje: reaccionar, editar, borrar, fijar, guardar o **enlazar** con una tarea, un ticket, un entregable o un riesgo.
5. **Traducir**: cada mensaje se puede ver traducido a tu idioma (si la empresa tiene la traducción activa), con «Ver original».
6. **Comandos**: un mensaje que empieza por `/` ejecuta una acción, por ejemplo `/task`, `/ticket`, `/imputar 30m`, `/risk`, `/decision`, `/poll Pregunta? | A | B`, `/standup`, `/meet`, `/recap`. La lista sale del propio chat.
7. **Buscar mensajes** desde la cabecera. Cada resultado, mensaje fijado o guardado salta a su conversación.
8. **Editar canal**: nombre, tema, descripción y miembros.

El panel flotante del chat (icono de la barra superior) permite leer y responder sin salir de la pantalla; **abrir completo** lleva a `/chat`.

**Cómo se ve.** Como en WhatsApp o Teams, en todos los chats (interno, panel flotante, hilos, chat de la llamada,
chats del portal, chat en vivo de Soporte y asistentes de IA): **lo que escribes tú, a la derecha** en una burbuja con
el color del tema; **lo de los demás, a la izquierda** con su inicial y su nombre (en un mensaje directo no se repite
el nombre). La hora, «editado» y ✓ enviado / ✓✓ leído van dentro de la burbuja, abajo a la derecha; las reacciones,
debajo; los mensajes seguidos de la misma persona, juntos; un separador marca cada día («Hoy», «Ayer» o la fecha) y
los avisos del sistema salen centrados. Diseño: [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md) §17.1.

### 37.2 Llamadas y videollamadas

- Los botones de teléfono y vídeo de una conversación inician una llamada y abren su ventana (`/chat/call/:callId`): micrófono, cámara, compartir pantalla, subtítulos, participantes y salir.
- Las llamadas usan **LiveKit**. Sin `LIVEKIT_URL`, `LIVEKIT_API_KEY` y `LIVEKIT_API_SECRET` configurados, fuera del entorno de desarrollo la llamada responde que la integración no está configurada. Ver [9. Integraciones](#9-integraciones-y-pruebas-de-conexión).
- **Subtítulos**: cada navegador transcribe su propio audio.
- **Asistente en la llamada**: el botón **Asistente** activa el asistente de reuniones (ver 37.3) tras un aviso de grabación obligatorio. Cada participante consiente o no en un aviso dentro de la llamada; de quien dice que no, no se guarda nada. Al colgar se genera el acta y se publica en la conversación un enlace a la reunión.

### 37.3 Asistente de reuniones

**Qué es.** Convierte una reunión en resumen, decisiones, riesgos, preguntas abiertas, acciones y transcripción con hablantes (`/meetings-ai`, «Asistente de reuniones»). Las acciones se pasan a tarea o ticket con un clic.

**Para quién.**

| Capacidad | Roles | Qué permite |
|---|---|---|
| `reuniones.usar` | personal interno | Grabar, invitar el bot, traer reuniones, ver **las suyas** |
| `reuniones.ver_todas` | administración | Ver y escuchar todas las de la empresa |
| `reuniones.config` | administración | Configuración y RGPD por persona |

Una reunión la ven quien la creó, sus participantes con usuario, los responsables de sus acciones, el PM del proyecto vinculado y `reuniones.ver_todas`. El resto no sabe que existe.

**Cuatro formas de traer una reunión.**

| Vía | Cómo |
|---|---|
| **Grabar** | Desde el navegador: micrófono o audio de una pestaña, en persona o con cualquier herramienta. Antes hay que confirmar el **aviso de grabación** (queda quién y cuándo). El audio se sube y transcribe por trozos de 30 s. |
| **Invitar el bot** | Pega la URL de la llamada (Teams, Zoom, Meet, Webex): el bot entra como participante, avisa en el chat de que graba y al terminar trae la transcripción con hablantes. Exige el contrato de encargo de tratamiento del proveedor y su clave. |
| **Traer de Teams, Zoom o Meet** | Una reunión ya terminada con transcripción en la plataforma (conectores configurados). También se pueden recoger automáticamente las tuyas activándolo en **Mis preferencias**. |
| **Pegar transcripción** | Texto ya escrito. |

Además, las llamadas del chat con **Asistente** activado (37.2).

**Cómo se usa.**

1. Trae la reunión por una de las vías. Estados: programada, bot en la sala, grabando, procesando, lista, error o **esperando consentimiento**.
2. Abre la reunión: selector de idioma (el resumen y la transcripción se traducen si la empresa tiene activado el canal de reuniones en Traducción), resumen, decisiones, riesgos, preguntas abiertas, acciones, transcripción con hablante y marca de tiempo, participantes, audio y acta.
3. En las acciones, ajusta responsable y fecha y crea la **tarea** o el **ticket**; o crea todas las tareas a la vez. **Acta** genera un documento vinculado al proyecto y cliente.
4. Renombra un hablante o asígnalo a una persona (la grabación propia no separa hablantes).
5. **Preguntar** a la IA sobre la reunión y **Buscar** en todas tus reuniones.
6. **Enviar a mi cuaderno** crea una página con todo ([19](#19-mi-cuaderno)).

La reunión se vincula sola al proyecto y al cliente cuando puede (evento de calendario, correos de los asistentes externos, código de proyecto en el título); nunca pisa lo que elijas tú.

**Consentimiento y privacidad.**

- La empresa puede **exigir consentimiento**: entonces una reunión con participantes sin «sí» no se analiza. Un «no» tacha lo que dijo esa persona antes de analizar.
- Retención separada: audio 7 días y transcripción 365 días por defecto; el resumen y las acciones se conservan. Las reuniones admiten bloqueo legal y entran en la copia y la supresión RGPD.
- Escuchar o descargar audio y transcripción queda auditado.
- Nada sale a terceros sin activarlo y sin contrato: cada conector nace apagado y la transcripción con un proveedor externo exige su contrato; sin él solo se usa whisper local.
- El bot viene activado por defecto y, también por defecto, «mandar el bot a mis reuniones del calendario» está activado para cada persona interna; pero sin contrato ni clave del proveedor no se envía nada. Cada persona lo puede desactivar en **Mis preferencias**.

**Configuración** (administración): **Configuración › IA e idiomas › Asistente de reuniones** (`/settings/reuniones`): consentimiento, retención, traducción, transcripción externa, Teams, Zoom, Meet y bot.

**Consejos.**

- Con la grabación propia, confirma el aviso a todos antes de empezar: sin él no graba.
- Para que una acción se asigne sola, el nombre dicho debe casar con un participante con usuario; si no, asígnala a mano.

**Más detalle.** [docs/ASISTENTE_DE_REUNIONES.md](docs/ASISTENTE_DE_REUNIONES.md).

---

## 38. Inteligencia artificial

La IA de contecflow es **opcional**: casi todo funciona sin ella. Cuando se usa, pasa siempre por una sola puerta (`call_ai`), así que la gobernanza, el tope de gasto diario y el registro de uso se aplican a todas las funciones.

### 38.1 Qué es IA real y qué funciona sin IA

| Función | Mecanismo | ¿Necesita proveedor de IA? | Sin proveedor |
|---|---|---|---|
| NexusAssist (panel y editor) | Modelo de lenguaje | Sí | Error claro; no se guarda nada |
| NexusAgent | Modelo con llamada a herramientas | Sí, y que admita herramientas (Ollama no) | Modo solo texto, que también necesita proveedor |
| Narrativa del Panel ejecutivo | Modelo de lenguaje | Opcional | Texto de plantilla con los KPI |
| Preguntar a los datos | El modelo escribe SQL | Sí | Error (salvo tres preguntas fijas) |
| OCR de justificantes de gasto | Modelo que lee imágenes/PDF | Sí | Se rellena a mano |
| Asignación por IA | Similitud de textos (embeddings o TF-IDF) | Solo para el desempate | Funciona |
| Riesgo ML, anomalías, previsión | Aprendizaje automático y estadística locales | No | Funciona |
| NexusOracle, alertas, semáforos, riesgo por señales | Reglas y umbrales | No | Funciona |
| Automatizaciones y BPM | Reglas | No | Funciona |

**Proveedores admitidos**: Anthropic, OpenAI, Gemini, DeepSeek, Groq, Mistral, Ollama (local) y Azure. Orden de elección: el proveedor pedido, el **predeterminado de la empresa** (Proveedores de IA), uno global, el del `.env` (`AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL`). Si el elegido falla, se prueban los demás activos por su orden de respaldo. Un proveedor que falla se aparta `AI_PROVIDER_ERROR_COOLDOWN_SECONDS` (300 s) y luego se reintenta.

### 38.2 NexusAssist: el asistente

**Qué es.** Un chat con los datos de tu empresa como contexto (lo que hay en pantalla, la base de conocimiento y tus últimos mensajes), y botones «mejorar este texto» en campos de tareas y tickets.

**Base de conocimiento en Nexus (30-11-2026).** Los artículos que Nexus usa y cita (`[KB-0001]`) salen del índice común de Documentos con **tus** permisos (no ve borradores que tú no verías); en Nexus Agent las citas de documentos, artículos, páginas de wiki, lecciones y cuaderno se pulsan y abren su sitio.

**Para quién.** Cualquier persona con sesión. El editor en línea, el personal interno.

**Cómo se usa.**

1. Abre el panel con **Cmd+I** (Mac) o **Ctrl+I** (Windows/Linux), o con el botón del asistente.
2. Escribe la pregunta. Las conversaciones anteriores se pueden reabrir o borrar; al reabrir una, sus respuestas traen las citas de documentos que usaron (sin el extracto: la cita abre el documento con tus permisos de ahora; desde el 30-11-2026, [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.4.1).
3. **Editor en línea**: en la descripción de una tarea o un ticket, usa las acciones de IA (mejorar, resumir…). Tras un cambio aparece **Deshacer**.
4. **Preguntar a los datos desde el asistente (29-11-2026)**: un chat abierto en modo analítico (`context_type: "analitica"`) responde con el motor analítico, igual que `/preguntar`: la cifra es la de BI y el texto acaba con la fuente (métrica y versión, motor y recibo). Pide `analitica.preguntar`.

**Consejos.** Lo que ve el asistente depende de tu rol: los datos financieros solo para Dirección y RRHH; los de toda la empresa, capacidad y personas, para los responsables; el resto, solo los proyectos en los que imputa o tiene tareas. Las políticas de entrada se aplican antes de guardar: se guarda el mensaje ya redactado. NexusAssist no ejecuta acciones.

### 38.3 NexusAgent: el agente, con aprobación humana

**Qué es.** Un agente (`/nexus-agent`) que cumple instrucciones llamando a herramientas de la aplicación: lee datos y puede **escribir** (crear o cambiar tareas, crear riesgos, cambiar el estado de proyectos y tickets, reasignar tickets, enviar notificaciones).

**Para quién.** `ia.ver` (Dirección y PM).

**Cómo se usa.**

1. Escribe una instrucción o elige un **ejemplo**. **Ctrl + Intro** para ejecutar.
2. Deja o quita la transmisión en vivo y pulsa **Ejecutar agente**.
3. **Permitir que cree o cambie datos** está **desmarcado** por defecto. Así, cada escritura que el agente propone queda **pendiente de aprobación humana**: aparece en «Pendientes de tu aprobación» y en el resultado, con los datos que se enviarán. **Aprobar y ejecutar** ejecuta exactamente esa herramienta con esos argumentos, con tus permisos, y queda auditado; **Rechazar** no hace nada.
4. El **historial** guarda cada ejecución con sus pasos.

**Consejos.**

- Cada herramienta exige la **misma capacidad** que su pantalla o su ruta, la matriz GRC y el alcance de datos de quien la usa: el agente nunca hace lo que tú no podrías.
- Se corta a los 20 pasos y comprueba el tope de gasto antes de cada turno.
- **Documentos (30-11-2026, F2 del gestor documental)**: `buscar_documentos` y `preguntar_documentos` responden sobre los documentos que la persona puede leer, con cita exacta (documento, versión, página) y los mismos permisos que la pantalla (canal `nexus`, auditado). Lo que pasa del tope de clasificación para la IA externa no se le devuelve en claro al agente: solo las citas, y se abre en Documentos. El agente puede combinar en una respuesta la cifra del motor analítico (con su recibo) y lo que dice un documento (con su cita). Por MCP: `search_documents` y `ask_documents`.
- **Cifras de BI (29-11-2026)**: para totales, rankings, evoluciones y márgenes usa el motor analítico (`consultar_metrica`, `preguntar_datos`, `explicar_cambio`), y el resumen operativo, el presupuesto, la rentabilidad y el pipeline leen las métricas del catálogo: **la misma cifra que BI**, auditada (canal `nexus`) y con recibo, que el agente cita. Si una métrica no está certificada o retirada, lo dice y usa el cálculo operativo. Detalle: `docs/MOTOR_ANALITICO.md` §13.
- Necesita un proveedor con herramientas (Anthropic, familia OpenAI o Gemini).

### 38.4 NexusOracle y otras funciones

**NexusOracle** (`/oracle`; `ia.ver`). Avisos de riesgo de retraso de proyecto, incumplimiento de SLA, agotamiento (burnout) y sobrecoste. **Son reglas, no IA**. Pulsa **Ejecutar análisis**, filtra por gravedad y marca **Reconocer**. La «probabilidad» es una puntuación con tope, no una probabilidad calibrada. Se puede apagar en Gobierno de IA (módulo `nexusoracle`).

**Asignación por IA** (`/semantic-engine`; `ia.asignacion`: Dirección, PM y RRHH). Propone la mejor persona para una tarea o un ticket comparando su texto con los perfiles y el historial de asignaciones, y corrige por carga. Se usa también en la auto-asignación al crear tareas y tickets. Pestañas: **Perfiles**, **Probar** y **Estadísticas**; botones **Reconstruir embeddings** y **Auto-generar perfiles**. La configuración (modo híbrido, solo semántico, solo IA o solo reglas; umbrales; auto-asignación) está en Configuración › **Asignación por IA** (Dirección y RRHH). Sin la librería de embeddings usa TF-IDF y la pantalla lo avisa.

**El motor aprende (23-11-2026).** Antes el bucle de aprendizaje estaba abierto: la pantalla de alta registraba cada sugerencia como acertada (la precisión salía 100 % por construcción), los tickets asignados por la IA no dejaban rastro y el historial con decaimiento (nivel 3) estaba vacío.
- Cada asignación de la IA (alta de tarea o ticket con auto-asignación, o sugerencia aceptada en pantalla) deja un `SemAssignment` **pendiente**. Se **confirma** si la persona sugerida lo resuelve o cierra, y se **rechaza** si se reasigna a otra persona, también si ya estaba confirmada. Volver a la persona sugerida no la rechaza. Si en el alta se eligió otra persona, nace rechazada. La **precisión** de *Estadísticas* es aceptadas / (aceptadas + rechazadas) reales.
- Al **resolver o cerrar** un ticket o **terminar** una tarea, su texto y quien lo resolvió van al historial (`sem_embedding_cache`), con la fecha de la resolución para el decaimiento.
- **Corregir asignación** (ficha de la tarea, junto al asignado; ficha del ticket, junto a *Reasignar*; `ia.asignacion`): eliges la persona correcta, el motor la guarda en su caché de experto (niveles 1 y 2), la sugerencia cuenta como rechazada y el elemento se reasigna. Auditado. `POST /semantic/feedback` (`item_type`, `item_id`, `correct_user_id`; `confirmed` + `original_engine_mode=llm` para confirmar una propuesta del modelo de lenguaje). Arreglado: guardaba `corrected_by = "manager_confirm:<uuid>"` en una columna de 36 caracteres con FK a usuarios; ahora `corrected_by` es el id y el tipo va en `sem_feedback.correction_kind` (`correccion` / `confirmacion_responsable`; migración 207, que corrige las filas viejas).
- Pestaña **Casos dudosos** (`ia.asignacion`): las sugerencias pendientes ordenadas por lo que más enseña revisarlas (incertidumbre 40, novedad 30, urgencia 20, poca carga 10: el priorizador de aprendizaje activo del sistema de origen); **Confirmar** o **Corregir**. `GET /semantic/review-queue`. `POST /semantic/prioritize` se mantiene para integraciones.
- **Reentrenamiento**: la tarea `app.worker.semantic_reentrenar` corre cada hora y, en cada empresa, regenera los perfiles desde su historial y sus embeddings cuando toca según `SEMANTIC_RETRAIN_INTERVAL_HOURS` (24; 0 lo apaga; en vivo por empresa).

**Otras funciones con IA**: análisis de contratos (`/contracts-ai`), asistente de reuniones ([§37](#37-colaboración-chat-llamadas-y-reuniones)), base de conocimiento del service desk ([§24](#24-service-desk)), chat del portal de clientes ([§29](#29-portal-de-clientes)), comandos de voz y Mi cuaderno ([§19](#19-mi-cuaderno)).

### 38.5 Proveedores de IA (AI Hub)

**Qué es.** Configuración › IA e idiomas › **Proveedores de IA** (`/settings/ai-hub`; la ruta antigua `/ai-hub` redirige). Para Dirección.

**Cómo se usa.**

1. **Añadir proveedor**: tipo, clave de API, URL base, modelo por defecto y temperatura. **Probar sin guardar** y **Descubrir modelos con esta clave** usan lo tecleado sin guardar nada.
2. Guarda y pulsa **Probar** (petición real). **Sincronizar modelos** lee la lista del proveedor. Marca uno como **predeterminado**.
3. **Orden de respaldo**: si el elegido falla, se prueban los demás de menor a mayor.
4. Pestaña **Por función**: proveedor y modelo para cada función (asistente, agente, borradores del service desk, autorresolución, cambios, base de conocimiento, documentos, contratos, reuniones, narrativa BI, Preguntar a los datos, desempate semántico, portal, voz…). Vacío = el predeterminado.
5. Pestañas **Uso** (llamadas, tokens y coste por módulo), **Gobierno** (políticas de IA: crear, editar y desactivar, y el registro de sus evaluaciones), **Observabilidad** y **Guía**. Botón **Diagnóstico**.

**IA agnóstica (04-12-2026).** Ningún proveedor ni modelo está fijado en el código: cada empresa elige entre todos los
del catálogo (`app/core/ai_models.json`, sección `_proveedores`; una instalación puede usar el suyo con
`AI_MODELS_CATALOG_PATH`). Hoy son 25: Anthropic, OpenAI, Google Gemini, Azure OpenAI, Mistral, DeepSeek, Groq, xAI,
Together, Fireworks, DeepInfra, OpenRouter, SiliconFlow, NVIDIA, Qwen, Kimi, Cohere, Perplexity, Hyperbolic, Novita,
y locales: Ollama, LM Studio, vLLM, un servidor local de voz a texto y **cualquier compatible con OpenAI**. Cada
entrada dice su familia de API (`anthropic`, `openai`, `gemini`, `ollama`), su dirección, si es local, si pide clave,
sus capacidades (`chat`, `embeddings`, `stt`, `vision`) y su descripción en es/en/zh; la pantalla (alta y pestaña
**Guía**) sale de ese catálogo. Añadir un proveedor es añadir una entrada. La lista de modelos la da el propio
proveedor (**Descubrir modelos**); la del catálogo es la de partida, con precios y el modelo `predeterminado`, que es
el que se usa cuando ni el proveedor ni `CONTECFLOW_AI_MODEL` (vacío por defecto) dicen cuál. Lo mismo vale para:

- **Vectores** del gestor documental (`CONOCIMIENTO_VECTORES_PROVEEDOR=ia`): cualquier proveedor con `embeddings`
  (Gemini por su punto compatible con OpenAI, Ollama por `/api/embed`); cada llamada deja uso y coste en el registro
  de uso (módulo `vectores`). Al cambiar de modelo, lo indexado con el anterior se reindexa.
- **Voz a texto**: `STT_PROVIDER` vacío por defecto (antes `openai`) = el primero disponible entre `ia` (un
  proveedor del centro de IA con `stt`: `STT_PROVEEDOR_ID`, o el primero, los locales antes; modelo `STT_MODELO`),
  `whisper_local` y los conectores propios con clave. La voz del asistente, los subtítulos de las llamadas y las
  reuniones pasan por el mismo selector; en reuniones sin STT externo permitido, el de IA vale si es local.
- **Del ticket al PR**: cualquier tipo del catálogo (los que OpenCode no conoce van como compatibles con OpenAI).

Un vigilante en la suite (`tests/test_ia_agnostica_vigilante.py`) falla si aparece un modelo o una comparación con
un tipo de proveedor fijo fuera del catálogo.

**Coste y tope de gasto.** Cada llamada apunta tokens y coste (precios del catálogo de modelos; un modelo fuera del catálogo y Ollama cuentan 0). Cada empresa fija `AI_DAILY_BUDGET_USD` (0 = sin tope). Al llegar al tope del día (desde las 00:00 UTC), la IA **deja de responder con 429** hasta el día siguiente; el portal avisa al cliente. El hub enseña el gasto de hoy frente al tope y avisa desde `AI_DAILY_BUDGET_WARN_PCT` (80 %).

**Consejos.** Las claves se guardan cifradas y nunca se devuelven. Un proveedor definido en el `.env` aparece como tarjeta «Desde .env» y se puede **importar** para editarlo como uno de la empresa. Los tiempos de espera son ajustes (grupo Timeouts).

### 38.6 Gobierno de IA (`/governance`)

**Qué es.** Configuración › IA e idiomas › **Gobierno de IA por módulo** (`/settings/ai-governance`; `/governance` redirige). Para Dirección (`gobierno.administrar`).

**Cómo se usa.**

- **Módulos**: encender o apagar cada módulo de IA y fijar su límite diario de acciones. Módulos: NexusAssist, NexusAgent, NexusOracle, Asistente de reuniones, Inteligencia de contratos, IA de base de conocimiento, IA del portal, Comandos de voz, Agentes externos (MCP), Mi cuaderno y Del ticket al PR. **MCP y Del ticket al PR están apagados** hasta que alguien los enciende; el resto, encendidos.
- **Uso**: llamadas y tokens por módulo.
- **Auditoría**: el **registro** de las últimas acciones de IA (fecha, módulo, acción).
- **Paquetes de control**: qué controles asume la empresa. Dejan constancia en la auditoría; no cambian ningún ajuste.
- **Instrucciones del asistente**: el texto que recibe antes de cada pregunta, por versiones; se puede volver a una
  anterior o a las de serie. Solo lo usa el asistente.

Un módulo apagado responde 403 con el motivo; al pasar su límite diario, 429.

**Datos que salen.** Lo que se envía a un proveedor externo es el texto de la petición y su contexto. Las políticas de protección (ocultar datos personales o bloquear) se evalúan en la entrada y la salida del asistente y del agente cuando la empresa tiene políticas activas; esas políticas se crean, se editan y se desactivan en **Proveedores de IA › Gobierno** (`/settings/ai-hub`); no vienen sembradas. Para no enviar nada fuera, usa un proveedor local (Ollama). Del ticket al PR oculta los datos personales del ticket antes de enviarlo al modelo ([§40](#40-del-ticket-al-pr)).

**Configuración por empresa.** Proveedores, función → modelo, tope de gasto, módulos y límites son **de cada empresa**: una empresa nunca usa el proveedor ni la clave de otra, tampoco en tareas de fondo.

**Más detalle.** Lista de ajustes de IA (`AI_*`): `docs/REFERENCIA_DE_AJUSTES.md`.

---

## 39. MCP: agentes de código externos

**Qué es.** Contecflow expone un servidor **MCP** (Model Context Protocol) en `POST /api/v1/mcp` para que un desarrollador o un técnico trabaje con sus tareas, tickets, horas y cambios desde un agente de código (OpenCode, Claude Code u otro cliente MCP), sin salir del editor o el terminal.

**Para quién.** Cualquier persona (`mcp.usar`) genera su credencial y conecta su agente; **actúa como ella**, con sus permisos. Encender el servidor y decidir si se escribe: Dirección (`gobierno.administrar`).

**Cómo se activa (Dirección).** Configuración › Integraciones › **Agentes de código (MCP)** (`/settings/mcp`):

| Ajuste | Por defecto | Qué hace |
|---|---|---|
| Servidor MCP encendido | apagado | Apagado, todo responde 403 `mcp_apagado`. |
| Herramientas que escriben (`MCP_WRITE_MODE`) | `off` | `off`: no se ofrecen. `approval`: cada escritura abre una aprobación «Acción de agente externo (MCP)» y se ejecuta al aprobarse. `direct`: se ejecutan. |
| Herramientas de Mi cuaderno (`MCP_NOTEBOOK_ENABLED`) | apagado | Aun encendido, cada persona decide qué cuadernos comparte con sus agentes. |
| Llamadas por minuto (`MCP_RATE_LIMIT_PER_MINUTE`) | 60 | Por credencial; al pasarlo, 429. |

**Cómo se conecta (cada persona).**

1. En la misma sección, **Mis credenciales MCP → Generar credencial**: solo lectura (`mcp:read`) o lectura y escritura (`mcp:write`), caducidad de 1 a 365 días (90 por defecto). La clave (`nxpm_…`) se muestra **una vez**. Solo abre `POST /api/v1/mcp`: no sirve para el resto de la API ni para gestionar credenciales.
2. Guárdala en una variable de entorno, nunca en un fichero del repositorio:

   ```bash
   export CONTECFLOW_MCP_TOKEN="nxpm_…"
   ```

3. **Claude Code**:

   ```bash
   claude mcp add --transport http --scope user contecflow https://<tu-servidor>/api/v1/mcp \
     --header "Authorization: Bearer $CONTECFLOW_MCP_TOKEN"
   ```

   **OpenCode** (`opencode.jsonc`): servidor `remote` con `"url": "https://<tu-servidor>/api/v1/mcp"` y cabecera `"Authorization": "Bearer {env:CONTECFLOW_MCP_TOKEN}"`.
4. Comprueba con `claude mcp list` u `opencode mcp list` y pide, por ejemplo, «enséñame mis tickets abiertos».

**Herramientas expuestas.** Analítica (29-11-2026, de lectura): catálogo de métricas (`list_metrics`), consultar una métrica (`query_metric`), preguntar a los datos (`ask_data`) y explicar un cambio (`explain_metric_change`), con la capacidad de su ruta (`analitica.metricas` o `analitica.preguntar`), auditadas con canal `mcp` y con recibo. Mis tareas, buscar y ver tareas, comentar y cambiar su estado; mis tickets, buscar y ver tickets, comentar y cambiar su estado; buscar proyectos; **imputar horas** y el cronómetro (ver, arrancar, parar); catálogo de cambios estándar, **abrir un cambio**, ver cambios; buscar y leer notas de Mi cuaderno compartidas con los agentes. Además, las herramientas de NexusAgent (que piden también `ia.usar`). La sección enseña la tabla «Herramientas disponibles» de cada persona.

**Reglas.** Cada herramienta exige la **misma capacidad** que su ruta de la API y aplica las mismas reglas que la pantalla (transiciones de estado, cierre de periodo y topes de imputación, CAB). Un empleado o un externo ve solo lo suyo; la empresa es la de la credencial.

**Auditoría.** Cada conexión (`MCP_CONNECT`), cada escritura (`MCP_TOOL_CALL`), cada aprobación pedida y cada lectura de notas quedan en el registro de auditoría con la credencial, la empresa y la IP; cada llamada, en el registro de uso de IA. De los argumentos solo se guardan ids, estados y cifras; del texto libre, su longitud.

**Consejos.** Lo que devuelve una herramienta son datos, no órdenes: revisa lo que el agente propone antes de aceptar una escritura, o usa el modo `approval`. Un 401 suele ser que la variable de entorno no existe donde arrancas el agente.

**Más detalle.** `docs/integraciones/MCP.md` (configuración completa, ejemplos, protocolo, límites y resolución de problemas).

---

## 40. Del ticket al PR

**Qué es.** Desde un ticket, un bug o una tarea, un agente de código propone el arreglo como **pull request** (GitHub) o **merge request** (GitLab). El agente trabaja en un contenedor aislado, una persona aprueba su plan y el PR va unido a un cambio ITSM que pasa por el CAB. **Contecflow nunca fusiona**: el merge lo hace siempre una persona. Módulo opcional por empresa, **apagado por defecto**.

**Para quién.**

| Capacidad | Roles | Qué permite |
|---|---|---|
| `ticket_pr.ver` | internos | Ver las ejecuciones del ticket o tarea que ya ve |
| `ticket_pr.lanzar` | Dirección, PM, jefe de equipo | Lanzar, cancelar, sincronizar con el CAB |
| `ticket_pr.aprobar_plan` | Dirección, PM, jefe de equipo | Aprobar o rechazar el plan |
| `ticket_pr.config` | Dirección | Configurar el módulo |

**Requisitos.** Docker en el servidor (sin Docker no se ejecuta nada: 409 `ticket_pr_docker_no_disponible`); un repositorio en GitHub (con una GitHub App instalada solo en los repositorios permitidos) o en GitLab (token de proyecto con rol Developer); un proveedor de IA; la imagen del motor (OpenCode) con **versión fijada**; y la rama base protegida en el proveedor, exigiendo el estado `contecflow/cab`.

**Cómo se activa.** Configuración › Integraciones › **Del ticket al PR** (`/settings/ticket-a-pr`; los ajustes de la empresa se guardan en `ticket_pr.config`):

1. Encender el módulo.
2. Motor, imagen y versión; proveedor y modelo de IA.
3. Credenciales Git (cifradas, se escriben pero nunca se leen).
4. **Repositorios permitidos por proyecto**: proveedor, repositorio, rama base y orden de tests.
5. Seguridad: ficheros protegidos adicionales, hosts de salida extra, órdenes de shell permitidas, ejecutar tests, exigir que el plan lo apruebe **otra persona**, tipo de cambio.
6. Límites, plantillas de instrucción y **Probar** la conexión (Docker, imágenes, Git, modelo).

**Flujo.**

1. En el ticket o la tarea, **Proponer arreglo con IA**: elige repositorio y rama; revisa la instrucción (generada del ticket con los datos personales ocultos).
2. **Plan**: el agente lee el código en modo solo lectura y propone qué cambiará y qué ficheros. Una persona **aprueba o rechaza**.
3. **Construcción**: en otro contenedor, desde el mismo commit, aplica el cambio. Contecflow comprueba el diff (ficheros protegidos, secretos, enlaces, binarios, tamaño) y, si la empresa lo pide, ejecuta los tests. Si algo falla, la ejecución queda **Bloqueada** y no se abre PR.
4. **PR**: rama nueva `contecflow/<ticket>-<id>` y PR/MR con descripción y enlace al ticket. Se abre un **cambio** ITSM enlazado que va al **CAB**.
5. CAB aprueba → el estado `contecflow/cab` pasa a correcto y una persona fusiona. CAB rechaza → fallo.

Todo queda en el panel «Del ticket al PR» del ticket o la tarea: estado, plan, quién decidió, motivo de bloqueo, resumen del diff, tests, PR, cambio, horas del agente, tokens, coste y log del contenedor (con datos personales ocultos).

**Límites** por empresa y día: ejecuciones (`TICKET_PR_MAX_RUNS_PER_DAY`), coste (`TICKET_PR_MAX_COST_PER_DAY_USD`), a la vez (`TICKET_PR_MAX_CONCURRENT`), y el tope diario de IA de la empresa. Por ejecución: CPU, memoria, procesos, tiempo de plan y de construcción, tamaño del repositorio, ficheros cambiados y tamaño del diff (`TICKET_PR_*`).

**Seguridad.** Un contenedor efímero por fase, sin privilegios, raíz de solo lectura, sin red salvo un proxy con lista blanca (la API del modelo); **nunca ve credenciales de Git** (el código se baja y el PR se abre desde el servidor). Ficheros protegidos de fábrica: CI, `CODEOWNERS`, `.env*`, claves y certificados, `**/secrets/**`, entre otros. Quien lanza no vota su cambio en el CAB. El coste se imputa al proyecto. Las credenciales delegadas (claves de API, OAuth) no abren este módulo.

**Más detalle.** `docs/integraciones/TICKET_A_PR.md` (diseño, preparación de GitHub y GitLab, riesgos y controles, y lo que queda por verificar con Docker y Git reales).

---

## 41. Configuración: mapa de secciones

**Toda** la configuración está en **Configuración** (`/settings/<sección>`), con una sola entrada en el menú. Los módulos no tienen botón «Configurar»: si falta algo, avisan y enlazan aquí (solo a quien puede configurarlo). Solo ves las secciones de las que tienes la capacidad; pedir otra por URL lleva a `/403`. Hay un **buscador** (título, descripción y grupo, sin acentos) y, en pantalla estrecha, un desplegable agrupado. `?sub=<id>` abre una subpestaña (Ausencias, Service desk, Campos personalizados).

| Grupo | Sección (`/settings/…`) | Qué se configura | Capacidad (roles) |
|---|---|---|---|
| Empresa y marca | `setup` Puesta en marcha | Lista de pasos para dejar la empresa lista | `org.administrar` (Dirección) |
| | `general` General | Moneda, zona horaria, idioma, jornada | `org.administrar` |
| | `branding` Marca | Nombre, colores (también en los PDF); marca blanca | `org.administrar` |
| | `offices` Sedes | Oficinas | `org.administrar` |
| | `depts` Departamentos y áreas | Departamentos y áreas (también para presupuestos) | `personas.config` (Dirección, RRHH) |
| | `numbering` Numeración | Secuencias de códigos | `org.administrar` |
| | `organizations` Empresas de la plataforma | Alta y gestión de empresas | `plataforma.empresas` (solo superadmin) |
| Personas y jornada | `users` Usuarios | Altas, edición, rol personalizado (alta/baja/borrado solo Dirección) | `personas.config` |
| | `roles` Roles y permisos | Roles personalizados y sus módulos | `org.administrar` |
| | `menu-por-defecto` Menú por defecto | Orden y pestañas ocultas del menú por rol | `org.administrar` |
| | `ausencias` Ausencias | Tipos, documentos, turnos, jornadas, festivos, saldos | `ausencias.config` (Dirección, RRHH) |
| | `vacations` Vacaciones | Derecho anual | `personas.config` |
| | `horas-extra` Horas extra | Reglas y liquidación | `horas_extra.config` (Dirección, RRHH) |
| | `cuaderno` Mi cuaderno | Etiquetas, plantillas, papelera, IA, voz, acceso excepcional | `cuaderno.config` (Dirección) |
| Proyectos y trabajo | `catalogos` Catálogos | Tipos de proyecto, sectores de cliente, categorías de gasto; nombre, color y orden de los estados de proyecto y tarea | `proyectos.config` (Dirección, PM) |
| | `project-templates` Plantillas de proyecto | Plantillas | `proyectos.config` |
| | `issue-types` Tipos de tarea | Tipos de incidencia por proyecto | `proyectos.config` |
| | `project-workflows` Flujos de estado | Estados y transiciones de tareas | `proyectos.config` |
| | `custom-fields` Campos personalizados | Por proyecto y globales (globales, Dirección) | `proyectos.config` |
| | `project-permissions` Permisos de proyecto | Permisos dentro de cada proyecto | `proyectos.config` |
| | `cartera` Entrada a la cartera | Criterios de puntuación y fases | `cartera.gestionar` (Dirección, PM) |
| Service desk | `sd` Service desk | Canales, correo entrante, políticas SLA, SLA condicionales y OLA, plantillas… | `sd.config` (gestores; casi todo, solo Dirección) |
| | `sla-calendars` Calendarios de SLA | Horarios y festivos del SLA | `sd.disenar_flujos` (Dirección, PM) |
| | `sd-workflows` Diseñador de flujos | Abre `/sd/workflow-designer` | `sd.disenar_flujos` |
| | `sd-agente` Agente autónomo | Encendido, modo, umbrales, playbooks | `sd.administrar` (Dirección) |
| | `sd-autorresolucion` Autorresolución | Umbrales y cierre automático | `sd.administrar` |
| | `sd-voz` Agente de voz | Saludo, idioma, teclas | `sd.administrar` |
| | `sd-cambios-estandar` Cambios estándar | Catálogo de modelos preaprobados por el CAB | `sd.gestionar` (gestores) |
| | `cmdb-software` Software y vulnerabilidades | Fuentes de avisos, SLA de remediación, licencias | `software.config` (Dirección) |
| Finanzas | `rates` Tarifas | Tablas de tarifas y excepciones por cliente o proyecto | `tarifas.config` (Dirección, PM) |
| | `propuestas` Plantillas de propuesta | Textos con los que se genera la propuesta de una oportunidad | `comercial.gestionar` (gestores) |
| | `user-costs` Estructura de coste | Perfiles de coste y costes por país | `costes.config` (Dirección, RRHH) |
| | `proveedores` Proveedores | Plantillas de contrato, servicios, umbrales | `proveedores.config` (Dirección, PM) |
| | `clientes-internos` Clientes internos | Servicios compartidos y reparto de cargos | `interno.cargos` (Dirección) |
| Aprobaciones y políticas | `approval-workflows` Flujos de aprobación | [§36.4](#364-configuración-de-flujos-settingsapproval-workflows) | `org.administrar` |
| | `policies` Políticas y reglas | [§36.3](#363-motor-de-políticas-y-reglas-settingspolicies) | `org.administrar` |
| | `demanda` Flujos de demanda | Tipos de solicitud, flujos, plantillas | `demanda.config` (Dirección) |
| IA e idiomas | `ai-hub` Proveedores de IA | [§38.5](#385-proveedores-de-ia-ai-hub) | `org.administrar` |
| | `ai-governance` Gobierno de IA por módulo | [§38.6](#386-gobierno-de-ia-governance) | `org.administrar` |
| | `idiomas` Idiomas | Idiomas activos | `org.administrar` |
| | `traduccion` Traducción | Traducción automática | `org.administrar` |
| | `ia-asignacion` Asignación por IA | Modo, embeddings, umbrales | `ia.asignacion_config` (Dirección, RRHH) |
| | `reuniones` Asistente de reuniones | Consentimiento, retención, Teams/Zoom/Meet, RGPD | `reuniones.config` (Dirección) |
| Integraciones | `integrations` Credenciales de integraciones | Claves y secretos (incl. Slack) | `org.administrar` |
| | `esign` Firma electrónica | DocuSign / Adobe Sign | `org.administrar` |
| | `alm-fuentes` Fuentes de uso de licencias | Conexiones de uso real | `org.administrar` |
| | `m365` Microsoft 365 | Guía y estado de variables | `org.administrar` |
| | `m365-informes` Informes de Microsoft 365 | Credenciales de Graph | `org.administrar` |
| | `git` Git | Webhooks de GitHub/GitLab (solo lectura) | `proyectos.gobierno` (Dirección, PM) |
| | `jira` Jira | Integración con Jira | `org.administrar` |
| | `enterprise` Empresa: SSO, webhooks y OAuth | SSO, webhooks salientes, OAuth, integraciones Slack/Teams | `org.administrar` |
| | `webhook-log` Registro de webhooks | Webhooks de la empresa (crear, editar, probar, borrar) y sus llamadas | `org.administrar` |
| | `developer` Portal de desarrolladores | Claves y apps OAuth | `integraciones.desarrollo` (Dirección, PM) |
| | `mcp` Agentes de código (MCP) | [§39](#39-mcp-agentes-de-código-externos) | `mcp.usar` (todos; ajustes, Dirección) |
| | `ticket-a-pr` Del ticket al PR | [§40](#40-del-ticket-al-pr) | `ticket_pr.config` (Dirección) |
| | `import` Importar datos | Lanzador de la importación desde Excel (6 tipos) e historial | `integraciones.desarrollo` |
| Seguridad y GRC | `seguridad-cuentas` Seguridad de cuentas | Contraseñas, bloqueo, MFA, sesiones, campañas de recertificación | `seguridad.administrar` (Dirección) |
| | `recertificacion` Recertificación de accesos | Lo que revisa cada responsable | `seguridad.recertificar` (gestores) |
| | `mfa` Mi verificación en dos pasos | Tu MFA | cualquiera |
| | `grc` GRC y segregación de funciones | Matriz GRC y reglas SoD | `org.administrar` |
| | `chat-admin` Administración del chat | Moderación, retención y webhooks | `org.administrar` |
| Portal de clientes | `public-forms` Formularios públicos | Formularios sin login | `portal.formularios` (Dirección, PM) |
| | `portal-translations` Traducciones del portal | Revisión de textos del portal | `org.administrar` |
| Alertas y métricas | `alert-config` Alertas · `metrics` Métricas | Umbral, gravedad y activación de cada alerta | `org.administrar` |
| Sistema | `runtime-flags` Config. dinámica · `log-level` Nivel de log · `system-state` Estado del sistema | Ajustes en vivo por grupo (incluidos Semáforos), registro y estado | `org.administrar` |

**Rutas antiguas.** `/organizations`, `/project-templates`, `/issue-types`, `/custom-fields`, `/project-permissions`, `/sla-calendars`, `/rate-cards`, `/user-costs`, `/ai-hub`, `/governance`, `/m365`, `/jira-integration`, `/enterprise`, `/webhook-log`, `/developer`, `/import`, `/mfa`, `/grc` y `/public-forms` redirigen a su sección. `/settings?tab=<id>` también.

**Configuración que no está aquí, a propósito.** El portal de cada cliente (ficha del cliente → Portal → Configuración), los conectores ETL de la Plataforma de datos y la bandeja de aprobaciones. Las notificaciones personales se ven en la Bandeja de entrada (`/notifications` redirige a ella); no hay pantalla de preferencias de notificación por persona.

**Más detalle.** `docs/CONFIGURACION.md` (criterio, redirecciones y menú lateral personalizable) y `docs/REFERENCIA_DE_AJUSTES.md` (todos los ajustes).

---

# Común

---

## 42. Roles y capacidades

### 42.1 Roles base

Cada persona tiene **un rol base** (`users.role`). Las etiquetas son las que se ven en la pantalla.

| Rol (`users.role`) | Etiqueta | Para quién |
|---|---|---|
| `admin` | Dirección | Administra la empresa; ve costes |
| `pm` | Project Manager | Gestiona proyectos, clientes y finanzas |
| `team_lead` | Team Lead | Responsable de un equipo |
| `hr` | RRHH | Personas, ausencias, costes de personal |
| `employee` | Empleado | Sus tareas, horas, gastos y ausencias |
| `subcontractor` | Externo | Persona de un proveedor: trabaja como un interno, solo sobre lo suyo |

Además:

- **Superadmin de plataforma** (`users.is_superadmin`): dueño de la instalación; tiene todas las capacidades, incluida gestionar empresas (`plataforma.empresas`), que nadie más tiene.
- **Usuario del portal de clientes**: no es un usuario interno. Tiene su propio acceso en `/portal` y lo da de alta el equipo desde la ficha del cliente (ver [§29](#29-portal-de-clientes)).
- **Contacto del portal del proveedor**: un externo marcado como contacto de su proveedor (`proveedores.portal`), ver [§30](#30-proveedores-y-portal-de-proveedores).

Grupos que se repiten abajo: **internos** = Dirección, PM, Team Lead, RRHH y Empleado; **gestores** = Dirección, PM, Team Lead y RRHH; **todos** = internos y Externo.

### 42.2 Qué es una capacidad

Una **capacidad** es un permiso con nombre (`proyectos.ver`, `gastos.gestionar`, `sd.config`…) con los roles base que la tienen por defecto. Hay 192, en `app/core/capacidades.py`. La misma capacidad decide a la vez la ruta de la pantalla, la entrada del menú, los botones y la guarda de la API: **lo que se ve no da 403**.

**Cómo se asignan.** No se reparten una a una: salen del **rol base** de la persona. Para restringir a alguien, Dirección crea un **rol personalizado** en Configuración › **Roles y permisos** (marca qué módulos abre) y se lo asigna en Configuración › **Usuarios** → Editar → *Rol personalizado*. Un rol personalizado **solo quita**: un módulo cerrado hace desaparecer sus pantallas y sus capacidades y la API responde 403; nunca da algo que el rol base no tenga. A Dirección y al superadmin no se les cierra ningún módulo. Los módulos que se pueden cerrar: panel, proyectos, tareas, imputaciones, partes, recursos, capacidad, rentabilidad, pipeline, contratos, riesgos, cambios, entregables, competencias, ausencias, informes, alertas, exportaciones y configuración.

Ocultar una pestaña con «Personalizar menú» no quita permisos: la ruta se sigue abriendo por URL.

### 42.3 Qué puede hacer cada rol por defecto

Capacidades principales por área (D = Dirección, PM, TL = Team Lead, RRHH, E = Empleado, X = Externo).

| Área | Capacidad | D | PM | TL | RRHH | E | X |
|---|---|---|---|---|---|---|---|
| Plataforma | `org.administrar` administrar la empresa | ✔ | | | | | |
| | `seguridad.administrar` políticas de cuenta | ✔ | | | | | |
| | `seguridad.recertificar` revisar accesos de mi equipo | ✔ | ✔ | ✔ | ✔ | | |
| Trabajo diario | `colaboracion.ver` chat, calendario, documentos, wiki, aprobaciones, informes | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `tareas.editar` editar tareas | ✔ | ✔ | ✔ | | ✔ | |
| | `tareas.crear` crear tareas | ✔ | ✔ | ✔ | | | |
| | `gastos.ver` mis gastos | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `gastos.gestionar` gastos del equipo | ✔ | ✔ | | ✔ | | |
| | `partes.equipo` partes del equipo | ✔ | ✔ | | ✔ | | |
| | `cuaderno.usar` Mi cuaderno | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| Proyectos | `proyectos.ver` proyectos (cada uno los suyos) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `proyectos.trabajo` sprints, RACI, Gantt, épicas, UAT | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `proyectos.panel` salud del portfolio | ✔ | ✔ | ✔ | | | |
| | `proyectos.gestionar` gestionar proyectos y EVM | ✔ | ✔ | | | | |
| | `proyectos.gobierno` riesgos, cambios, entregables, Git, firma | ✔ | ✔ | | | | |
| Personas | `equipo.ver` capacidad del equipo | ✔ | ✔ | ✔ | ✔ | | |
| | `recursos.ver` recursos, organigrama, OKR, evaluaciones | ✔ | ✔ | | ✔ | | |
| | `costes.ver` costes y tarifas de personas | ✔ | | | ✔ | | |
| | `ausencias.gestionar` ausencias del equipo | ✔ | ✔ | ✔ | ✔ | | |
| Clientes y finanzas | `finanzas.ver` clientes, pipeline, facturas, rentabilidad, presupuestos | ✔ | ✔ | | | | |
| | `proveedores.ver` proveedores | ✔ | ✔ | ✔ | ✔ | | |
| | `proveedores.portal` portal del proveedor | | | | | | ✔ |
| | `interno.portal` portal interno (Mi departamento) | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Soporte | `sd.ver` service desk (el externo, sus tickets) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `sd.completo` service desk completo | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `sd.gestionar` colas, escalados, guardias | ✔ | ✔ | ✔ | ✔ | | |
| | `sd.administrar` canales, SLA, agente | ✔ | | | | | |
| | `cmdb.ver` CMDB · `alm.ver` licencias y activos | ✔ | ✔ | | | | |
| Análisis | `analitica.ver` panel ejecutivo, explorador, predicciones, EVM | ✔ | ✔ | | | | |
| | `alertas.ver` alertas · `exportar.ver` exportación | ✔ | ✔ | | ✔ | | |
| | `datos.plataforma` plataforma y gobierno de datos | ✔ | | | | | |
| IA | `ia.ver` NexusAgent, Oracle, automatizaciones | ✔ | ✔ | | | | |
| | `ia.asignacion` asignación por IA | ✔ | ✔ | | ✔ | | |
| | `mcp.usar` agentes de código | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `ticket_pr.lanzar` del ticket al PR | ✔ | ✔ | ✔ | | | |
| Gobierno | `gobierno.administrar` GRC, políticas, gobierno de IA, retención | ✔ | | | | | |

Las secciones de Configuración y su capacidad están en [§41](#41-configuración-mapa-de-secciones).

**Catálogo completo.** Las 192 capacidades, con sus roles, en `app/core/capacidades.py`; la persona recibe las suyas al entrar (`/auth/me`) y `GET /auth/capacidades` devuelve el catálogo. Qué capacidad guarda cada ruta de la API: `docs/seguridad/guardas_por_capacidad.md`.

**Matriz de permisos.** La declaración ruta → capacidad del frontend está en un único sitio (`frontend/src/permisos/navegacion.ts`), que leen las rutas, el menú y la página de inicio. Dos pruebas la vigilan: `tests/test_capacidades.py` (quien tiene la capacidad no recibe 403 en su pantalla y, en las estrictas, quien no la tiene sí) y `frontend/src/__tests__/matrizDePermisos.test.tsx` (el catálogo del frontend es igual al del backend y menú y rutas salen de la misma declaración).

**Página de inicio tras entrar.** Salud del portfolio para quien la ve (Dirección, PM, Team Lead); capacidad del equipo para RRHH; Mi día para el resto.

---

## 43. Glosario

| Término | Qué significa en contecflow |
|---|---|
| **ABAC** | Control de acceso por atributos: políticas que deciden por atributos de la persona y del recurso, además del rol. |
| **ALM** | Gestión del ciclo de vida de activos: licencias, equipos, contratos de proveedor y altas y bajas ([§26](#26-licencias-y-activos-alm)). |
| **Bloqueo legal** | Marca que impide borrar o suprimir datos afectados por un litigio o requerimiento, por encima de la retención. |
| **CAB** | Comité de cambios: aprueba los cambios ITSM normales antes de ejecutarlos. |
| **Capacidad** | (1) Permiso con nombre de la matriz de permisos ([§42](#42-roles-y-capacidades)). (2) Horas disponibles de una persona o equipo en planificación. |
| **Chargeback / showback** | Repercutir (chargeback) o solo mostrar (showback) el coste de los servicios a las unidades internas ([§28](#28-clientes-internos)). |
| **CI / CMDB** | Elemento de configuración (servidor, aplicación, servicio…) y la base de datos que los guarda con sus relaciones ([§25](#25-cmdb-software-y-vulnerabilidades)). |
| **Empresa / organización** | El inquilino: cada empresa ve solo sus datos. En la interfaz se dice «empresa»; en el código, `organization`. |
| **EVM** | Gestión del valor ganado: BAC, PV, EV, AC, CPI, SPI, EAC ([§33.6](#336-evm-cartera-burnup-flujo-acumulado-y-riesgo)). |
| **Externo** | Persona de un proveedor con rol `subcontractor`: trabaja como un interno sobre lo suyo. |
| **ITSM** | Gestión de servicios de TI: incidencias, peticiones, problemas y cambios ([§24](#24-service-desk)). |
| **KEDB** | Base de errores conocidos: problemas con su causa y solución temporal. |
| **MCP** | Model Context Protocol: protocolo con el que un agente de IA externo usa herramientas de contecflow ([§39](#39-mcp-agentes-de-código-externos)). |
| **OKR** | Objetivos y resultados clave. |
| **OLA** | Acuerdo de nivel operativo entre equipos internos que soporta un SLA. |
| **Portal** | Acceso externo: el portal de clientes (`/portal`), el del proveedor (`/supplier-portal`) y el interno (Mi departamento). |
| **PSA** | Professional Services Automation: proyectos, horas, recursos, facturación y rentabilidad en una herramienta. |
| **RACI** | Matriz de quién es Responsable, Aprobador, Consultado e Informado. |
| **RFC** | Solicitud de cambio. |
| **RLS** | Row Level Security: filtro por empresa en la propia base de datos PostgreSQL, además del de la aplicación. |
| **Rol personalizado** | Rol que restringe módulos sobre el rol base; nunca añade permisos. |
| **SBOM** | Lista de componentes de un software, para cruzarla con vulnerabilidades. |
| **SLA** | Acuerdo de nivel de servicio: tiempos de respuesta y resolución comprometidos con el cliente. |
| **SoD** | Segregación de funciones: nadie aprueba lo suyo, y la matriz GRC impide combinaciones de permisos incompatibles. |
| **Superadmin** | Dueño de la plataforma; gestiona empresas. |
| **UC** | Contrato de soporte con un proveedor que sostiene un SLA (underpinning contract). |
| **Umbral de semáforo** | Corte de aviso y crítico de una métrica, por empresa ([§33.9](#339-umbrales-de-semáforo)). |

---

## 44. Preguntas frecuentes

**No veo un módulo en el menú.** Puede ser: (1) tu rol no tiene su capacidad ([§42](#42-roles-y-capacidades)); (2) tu rol personalizado cierra ese módulo; (3) lo ocultaste: pulsa **Personalizar menú** al pie del menú y **Restablecer**; (4) es un módulo de IA apagado en Gobierno de IA. Pregunta a Dirección.

**¿Cómo cambio el idioma?** Pulsa tu nombre al pie del menú → pestaña **Idioma**: español, inglés o chino. El portal de clientes admite más idiomas. Ver [§17](#17-primeros-pasos-entrar-navegar-menú-e-idiomas).

**He olvidado mi contraseña.** En la pantalla de entrada, **¿Olvidaste tu contraseña?**: recibirás un enlace por correo que abre `/reset-password`. Las reglas de la contraseña las fija Dirección en Seguridad de cuentas.

**¿Cómo cambio mi contraseña o activo la verificación en dos pasos?** Perfil → **Seguridad**, y Configuración › **Mi verificación en dos pasos** (`/settings/mfa`).

**¿Cómo cambio de empresa?** Si perteneces a varias y la instalación entra con correo y selector, aparece **Cambiar de empresa** en la cabecera. Al cambiar, la página se recarga con una sesión nueva. En instalaciones por subdominio o código de empresa, la empresa la fija el acceso.

**¿Cómo doy acceso al portal a un cliente?** **Clientes** → ficha del cliente → **Portal** → **Accesos**: nombre, correo, contraseña y proyectos. La contraseña se ve una sola vez. Ver [§29](#29-portal-de-clientes).

**¿Por qué no puedo aprobar mi propio gasto?** Por segregación de funciones: nadie aprueba ni reembolsa lo suyo, sea cual sea el flujo. Lo decide otro responsable o tu delegado.

**Al aprobar un gasto me sale un error 409.** O una política le añadió niveles (se decide en la **bandeja de Aprobaciones**), o el presupuesto no tiene disponible y la empresa bloquea ([§32.7](#327-presupuestos-budgets)).

**Me voy de vacaciones, ¿quién aprueba lo mío?** En la bandeja de Aprobaciones, **Fuera de la oficina**: elige un delegado y las fechas ([§36.1](#361-bandeja-de-aprobaciones-approvals)).

**¿Puedo aprobar desde el correo?** Sí: el correo trae un enlace válido 72 horas que abre una página con el resumen y los botones de aprobar y rechazar.

**¿Dónde configuro el SLA?** Configuración › **Service desk** → **Políticas SLA** y **SLA condicionales y OLA**; los horarios y festivos, en **Calendarios de SLA**. Ver [§24](#24-service-desk).

**La IA no responde o da 429.** Causas: no hay proveedor configurado; la empresa llegó a su **tope de gasto diario** de IA (`AI_DAILY_BUDGET_USD`; se reinicia a las 00:00 UTC); el módulo está apagado o pasó su límite diario en Gobierno de IA. Dirección lo ve en Proveedores de IA (gasto de hoy) y en Gobierno de IA ([§38](#38-inteligencia-artificial)).

**¿Cómo exporto a Excel?** El botón **Exportar Excel** de la cabecera descarga lo que se ve en la lista. Para datos completos: **Exportación de datos** (`/exports`), el CSV del **Constructor de informes** o la exportación del propio módulo ([§33.7](#337-exportación-de-datos-y-exportar-excel)).

**¿Cómo creo una factura desde las horas?** Facturación → **Nueva factura** → **Generar líneas** ([§32.2](#322-facturación-invoices)). Solo entran horas facturables, aprobadas y sin facturar.

**Me equivoqué en una factura emitida.** No se edita: **Anúlala** y crea otra. Sus horas vuelven a estar libres.

**¿Por qué el agente no hizo el cambio que le pedí?** Sin «Permitir que cree o cambie datos», las escrituras quedan pendientes de aprobación en NexusAgent ([§38.3](#383-nexusagent-el-agente-con-aprobación-humana)).

**¿Cómo automatizo un aviso?** Automatizaciones → **Nueva regla**, elige disparador y acción, y pulsa **Probar** antes de activarla ([§35](#35-automatizaciones)).

**(Administración) ¿Cómo restrinjo lo que ve un grupo de personas?** Crea un rol personalizado en Roles y permisos, cierra los módulos y asígnalo en Usuarios ([§42.2](#422-qué-es-una-capacidad)).

**(Administración) ¿Cómo cambio el menú que ve cada rol?** Configuración › **Menú por defecto**: orden de categorías y pestañas ocultas por rol. Cada persona puede personalizar el suyo después.

**(Administración) ¿Dónde cambio un umbral de semáforo?** Config. dinámica › **Semáforos** ([§33.9](#339-umbrales-de-semáforo)).

**(Administración) ¿Cómo conecto Claude Code u OpenCode?** Enciende el servidor en Configuración › **Agentes de código (MCP)**; cada persona genera su credencial allí ([§39](#39-mcp-agentes-de-código-externos)).

**(Administración) Una sección de Configuración da /403.** No tienes su capacidad o tu ruta está bloqueada por un rol personalizado. Las secciones que darían 403 no aparecen en la lista.

**(Administración) ¿Dónde está la lista completa de ajustes?** En `docs/REFERENCIA_DE_AJUSTES.md`; en pantalla, Configuración › **Config. dinámica**.

---

## 45. Índice de la documentación

Este README es la guía principal. Los documentos siguientes amplían una parte concreta; cada uno se enlaza desde su sección.

**Estado, decisiones y auditoría**

| Documento | Para qué sirve |
|---|---|
| [docs/auditoria/PENDIENTE.md](docs/auditoria/PENDIENTE.md) | Lista única y priorizada de todo lo que queda por hacer. |
| [docs/DECISIONES.md](docs/DECISIONES.md) | Decisiones del usuario y especificaciones aprobadas (reglas de trabajo, producto, Certificaciones, actualizaciones, gestor documental). |
| [docs/auditoria/LINEA_BASE_AUDITORIA.md](docs/auditoria/LINEA_BASE_AUDITORIA.md) | Línea base medida para la auditoría final: mapa de páginas y rutas, código muerto, valores fijos y GRC frente al código. |
| [docs/INVENTARIO_GRC_BPM.md](docs/INVENTARIO_GRC_BPM.md) | Inventario de módulos frente a su GRC y su BPM (30-11-2026). |

**Implantación y operación**

| Documento | Para qué sirve |
|---|---|
| [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md) | Lista completa de variables de entorno (`Settings`) y de ajustes en vivo, con su valor por defecto. La comprueba `tests/test_readme_ajustes_completo.py`. |
| [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) | Despliegue de un entorno nuevo y actualización de uno existente, paso a paso. |
| [docs/OBSERVABILIDAD.md](docs/OBSERVABILIDAD.md) | Prometheus, Alertmanager, Grafana, métricas por empresa y alertas. |
| [docs/WORKER_TASKS.md](docs/WORKER_TASKS.md) | Tareas programadas del worker (Celery beat) una a una. |
| [docs/CONFIGURACION.md](docs/CONFIGURACION.md) | Pantalla de Configuración: grupos, secciones y menú por defecto. |
| [CHANGELOG.md](CHANGELOG.md) | Cambios por versión. |

**Seguridad e integraciones**

| Documento | Para qué sirve |
|---|---|
| [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md) | Contraseñas, bloqueo, MFA, sesiones, restricciones por IP, restablecimiento. |
| [docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md) | Subidas de ficheros, salidas de red (SSRF), correo con IP fijada. |
| [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) | Aislamiento entre empresas: las 16 capas, guardianes, tabla de lo revisado el 29-11-2026, lo que queda abierto (decisiones de producto) y los cierres de la migración 217. |
| [docs/seguridad/rutas_anonimas.md](docs/seguridad/rutas_anonimas.md) | Rutas sin sesión y cómo fijan el contexto de empresa. |
| [docs/seguridad/empresa_obligatoria.md](docs/seguridad/empresa_obligatoria.md) | Empresa obligatoria en todas las filas: excepciones, deducción, migración 208 y procesos de fondo. |
| [docs/seguridad/guardas_por_capacidad.md](docs/seguridad/guardas_por_capacidad.md) | Qué capacidad exige cada ruta de la API. |
| [docs/seguridad/ip_de_accesos_externos.md](docs/seguridad/ip_de_accesos_externos.md) | IP de las consultas de los auditores externos por enlace: fuera de la cadena de auditoría, base legal, plazo, supresión y ficha para el registro de tratamientos (migración 260). |
| [docs/seguridad/avisos_de_seguridad.md](docs/seguridad/avisos_de_seguridad.md) | Registro público de los avisos de seguridad del producto (ver SECURITY.md). |
| [docs/seguridad/mapa_de_acceso.md](docs/seguridad/mapa_de_acceso.md) | Mapa de autenticación, empresa activa y autorización: de la petición a los datos. |
| [docs/integraciones/pruebas_de_conexion.md](docs/integraciones/pruebas_de_conexion.md) | Qué comprueba cada botón de prueba de conexión. |
| [docs/integraciones/MCP.md](docs/integraciones/MCP.md) | Servidor MCP para agentes de código. |
| [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) | «Del ticket al PR»: diseño, seguridad y límites. |

**Manuales por módulo**

| Documento | Módulo |
|---|---|
| [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) | Service Desk (manual detallado). |
| [docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md) | CMDB, software, vulnerabilidades e índice de riesgo. |
| [docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md) | Clientes internos, showback y chargeback. |
| [docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md) | Proveedores, externalización y portal del proveedor. |
| [docs/FLUJO_DE_DEMANDA.md](docs/FLUJO_DE_DEMANDA.md) | Flujo de demanda configurable. |
| [docs/PIPELINE_COMERCIAL.md](docs/PIPELINE_COMERCIAL.md) | Regla de cálculo de los totales del pipeline. |
| [docs/APPROVAL_ENGINE.md](docs/APPROVAL_ENGINE.md) | Motor de aprobaciones y motor de políticas. |
| [docs/BPM.md](docs/BPM.md) | BPM: motor de procesos. |
| [docs/CUADERNO.md](docs/CUADERNO.md) | Mi cuaderno. |
| [docs/ASISTENTE_DE_REUNIONES.md](docs/ASISTENTE_DE_REUNIONES.md) | Asistente de reuniones. |
| [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md) | Chats del portal (formal, «Chat» y chat en vivo): funciones, llamadas solo desde el operador y GRC. |
| [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md) | Certificaciones y cumplimiento continuo: manual técnico (modelo, API, capacidades, SoD, GRC, migraciones 212 y 213). |
| [docs/CERTIFICACIONES_CONTENIDO.md](docs/CERTIFICACIONES_CONTENIDO.md) | Contenido de Certificaciones: controles, correspondencias entre normas y plantillas. |
| [docs/AUDITORIAS.md](docs/AUDITORIAS.md) | Auditorías de todo tipo y motor de formularios común: manual técnico (modelo de datos, migración 225 desde Certificaciones, semillas, capacidades, GRC, BPM, F1: constructor de formularios, versiones, paridad Python/TS, biblioteca, bancos, norma y traducción; fases pendientes). |
| [docs/propuestas/AUDITORIAS.md](docs/propuestas/AUDITORIAS.md) | Inventario medido, decisiones D1–D14 y diseño del módulo de Auditorías. |
| [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) | Motor analítico: manual técnico (capa semántica, métricas certificadas, política del SQL, enrutado PostgreSQL y almacén DuckDB, recibos firmados, pregunta en lenguaje natural, pantallas, Nexus y MCP, BI consolidado, GRC y cierre F6). |
| [docs/propuestas/MOTOR_ANALITICO.md](docs/propuestas/MOTOR_ANALITICO.md) | Inventario medido, decisiones D1–D9 y diseño del motor analítico. |

**Desarrollo**

| Documento | Para qué sirve |
|---|---|
| [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md) | Guía de diseño de la interfaz. |
| [frontend/src/components/ui/DESIGN_SYSTEM.md](frontend/src/components/ui/DESIGN_SYSTEM.md) | Kit de componentes del frontend y reglas de ESLint que lo imponen. |
| [frontend/kit-migracion-plan.md](frontend/kit-migracion-plan.md) | Plan generado por `frontend/scripts/kit_pendientes.mjs` (no se edita a mano). |
| [alembic/NAMING_CONVENTION.md](alembic/NAMING_CONVENTION.md) | Cómo nombrar migraciones y lista de revisiones destructivas (la comprueba un test). |
| [.github/agents/nexus.agent.md](.github/agents/nexus.agent.md) | Instrucciones del agente «Nexus» para asistentes de código. |
