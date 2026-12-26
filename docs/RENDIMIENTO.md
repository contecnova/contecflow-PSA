# Rendimiento de la plataforma

PENDIENTE 78 (13-12-2026, «va muy lento» con la demo de 10 años). Este documento cubre la **plataforma**: PostgreSQL,
API (procesos, pool, compresión, caché), nginx, react-query y el bundle. Los endpoints concretos (aprobaciones, panel,
predicciones, analítica, service desk, ausencias) los tratan sus propios cambios del mismo punto. Antecedentes:
[`auditoria/55_RENDIMIENTO.md`](auditoria/55_RENDIMIENTO.md) (PENDIENTE 55) y
[`propuestas/RENDIMIENTO.md`](propuestas/RENDIMIENTO.md) (PENDIENTE 60).

## Cómo se midió

Sin tocar la base ni los contenedores del usuario: copia de la demo (`pg_dump -Fc`, 761 MB, 619 tablas; 329 322
imputaciones, 42 705 tareas) restaurada en un contenedor propio `pgvector/pgvector:pg16`, Redis propio, la API en un
worker de uvicorn contra ellos y el frontend construido (`vite build`) servido con `vite preview`. Persona: una
administradora de la empresa demo. Scripts (en el scratchpad de la sesión, no en el repo):

- **Pantallas** (Playwright, carga en frío de 12 pantallas: `/`, `/tasks`, `/projects`, `/inbox`, `/imputar`,
  `/approvals`, `/expenses`, `/absences`, `/documents`, `/clients`, `/calendar`, `/informes`): peticiones `/api/` de
  cada carga y las que se repiten dentro de la misma carga.
- **Volver a la pestaña** tras 40 s (oculta → visible, como el navegador).
- **API**: 50 GET de esas pantallas, mediana de 3 tras una de calentamiento; `pg_stat_statements` en la base.
- **PostgreSQL**: `EXPLAIN (ANALYZE, BUFFERS)` de las consultas lentas (registradas con `log_min_duration_statement`)
  con los parámetros de la imagen y con los nuevos, en la misma sesión.
- **Bundle**: `vite build` antes y después; tamaños crudos y comprimidos con gzip 1/5/9 y brotli 11.

## Resultados (antes → después)

| Qué | Antes | Después |
|---|---|---|
| Peticiones `/api/` en las 12 pantallas (carga en frío) | 461 | **247** |
| Peticiones repetidas dentro de una misma carga | 44 | **12** (las 12 son los 2 tickets de los 2 WebSocket distintos: correcto) |
| `/tasks`: peticiones al abrir | 211 (191 a `/tasks`, recorría las 42 705 tareas de 200 en 200) | **21** (una de hasta 500 y aviso «se muestran N de M») |
| `/tasks`: tiempo de servidor de `GET /tasks` | 92,9 s (191 llamadas) | **5,0 s** (8 llamadas en toda la pasada) |
| `unread-count` y `/alerts` en cada carga | 2-3 de cada uno | **1** |
| Volver a la pestaña tras 40 s en `/projects` / `/clients` | 10 / 14 peticiones | **7 / 10** (ya no se repiten los datos de la pantalla; sí los contadores, que tienen su `staleTime` corto a propósito) |
| Tablas sin estadísticas tras cargar la demo | 348 de 619 | **0** (`ANALYZE` 9,3 s) |
| Consulta 1 de `projects-health` (imputaciones agrupadas) | 75,7 ms | **54,8 ms** (-28 %) |
| Consulta 2 de `projects-health` (`count(distinct)`) | 243,6 ms, 1 293 bloques a disco temporal | **176,7 ms**, 0 a disco (-27 %) |
| `pg_stat_statements`, tiempo total de base en la pasada de 50 GET | 7,3 s, 21 632 bloques temporales (169 MB) | **5,4 s**, 0 temporales |
| JSON de `/projects?page_size=200` | 91 kB | **15,7 kB** con gzip 5 (1,5 ms) |
| JSON de `/tasks?page_size=500` (la API real, sin nginx) | 1 702 kB | **97 kB** |
| JS inicial / castellano / todo el JS servido por nginx | 298 / 517 / 4 668 kB (gzip 1 al vuelo) | **268 / 442 / 4 107 kB** (`.gz` nivel 9 precomprimido) |

Tiempo total de la pasada de 50 GET: 22,2 s con los parámetros de la imagen y 19,4 s con los nuevos (sin ANALYZE
todavía); con ANALYZE salió 24,4 s. **No es concluyente**: la máquina la compartían otros dos agentes con sus pruebas y
la variación entre pasadas es mayor que la diferencia. Lo concluyente es la base (`pg_stat_statements` y `EXPLAIN`
de arriba): el 70 % del tiempo de esa pasada está fuera de PostgreSQL, en dos endpoints que trata su propio cambio
(`GET /approvals/requests/pending-my-action` 6,9 s con 4 612 consultas de usuarios una a una; `GET
/dashboard/projects-health` 8,5 s).

El bundle no cambia (inicial 6 ficheros, 793 kB crudo / 268 kB gzip; ya troceado por ruta desde la auditoría
2026-11 #19 y el PENDIENTE 55). Lo que más pesa después de entrar es el diccionario del idioma (1,3 MB crudo,
~440 kB gzip, uno por idioma): trocearlo por módulo es la siguiente mejora del frontend (no hecha).

## 1. PostgreSQL (`docker-compose.yml`, servicio `postgres`)

Antes iban los valores de la imagen: `shared_buffers` 128 MB, `work_mem` 4 MB, `random_page_cost` 4 (disco
giratorio), JIT activo y `/dev/shm` de 64 MB. Ahora, por ajuste del `.env` (valores de fábrica para un equipo de 16 GB
que también ejecuta la API, el worker y el navegador):

| Ajuste | Fábrica | Por qué |
|---|---|---|
| `POSTGRES_SHARED_BUFFERS` | `1GB` | Caché propia de PostgreSQL; la demo son 761 MB. Servidor dedicado: ~25 % de la RAM. |
| `POSTGRES_EFFECTIVE_CACHE_SIZE` | `3GB` | Solo informa al planificador de la caché total (la del sistema incluida). Dedicado: 60-75 %. |
| `POSTGRES_WORK_MEM` | `16MB` | Por nodo de ordenación/agrupación. Con 4 MB las agregaciones de imputaciones iban a disco (medido arriba). |
| `POSTGRES_MAINTENANCE_WORK_MEM` | `256MB` | `ANALYZE`, `VACUUM`, `CREATE INDEX` de las migraciones y la siembra. |
| `POSTGRES_RANDOM_PAGE_COST` | `1.1` | Disco SSD: el acceso aleatorio cuesta casi lo mismo que el secuencial; con 4 el planificador evitaba índices. |
| `POSTGRES_EFFECTIVE_IO_CONCURRENCY` | `200` | SSD: lecturas anticipadas en los recorridos por mapa de bits. |
| `POSTGRES_MAX_WAL_SIZE` | `2GB` | Menos puntos de control durante la siembra y las migraciones grandes. |
| `POSTGRES_JIT` | `off` | El JIT compila consultas caras en tiempo de planificación: en consultas de pantalla cuesta más de lo que ahorra. |
| `POSTGRES_LOG_LENTAS_MS` | `1000` | Consultas de más de 1 s al log de PostgreSQL (`docker logs contecflow-postgres`); `-1` lo apaga. |
| `POSTGRES_SHM_SIZE` | `512mb` | `/dev/shm` del contenedor: las consultas en paralelo reservan ahí su memoria. |
| `POSTGRES_MAX_CONNECTIONS` | `200` | Ya existía (PENDIENTE 55); el presupuesto del pool cabe con margen (abajo). |

`pg_stat_statements` ya estaba activo (PENDIENTE 13); `track_io_timing=on` añade el tiempo de E/S a sus filas. Se
consultan con `make consultas-lentas` o el panel de Grafana · Plataforma.

**Al actualizar** hay que recrear el contenedor para que los tome: lo hace `setup start|update` (o
`docker compose up -d postgres`); los datos están en el volumen y no se tocan. Comprobar: `docker exec
contecflow-postgres psql -U <POSTGRES_USER> -d <POSTGRES_DB> -c "show shared_buffers"` → `1GB`.

**Estadísticas tras la siembra.** `setup demo` (y `python -m app.db.seed`) termina con un `ANALYZE` de toda la base
(`app/db/estadisticas.py::analizar_todo`, con el dueño del esquema `DATABASE_MIGRATIONS_URL`: el rol de la aplicación no
es dueño y PostgreSQL se saltaría sus tablas). El autovacuum solo analiza una tabla cuando sus cambios superan
`50 + 10 %` de sus filas, y a su ritmo: con la demo recién cargada 348 de 619 tablas no tenían estadísticas. Si
`ANALYZE` falla, la siembra sigue y lo dice.

## 2. API

- **Procesos y pool.** Sin cambios: ya eran por ajuste y coherentes (PENDIENTE 55): `API_WORKERS` (4) procesos de
  uvicorn, cada uno con `API_DB_POOL_SIZE`+`API_DB_MAX_OVERFLOW` (5+15) y el pool de analítica (2+3); worker de Celery
  `(WORKER_CONCURRENCY + 1) × 7`, beat 4. Total 139 de los 200 de `max_connections` (vigilante
  `tests/test_presupuesto_de_conexiones.py`). Con 16 GB, 4 workers de ~830 MB caben; más workers solo si hay núcleos
  y memoria (y subir `POSTGRES_MAX_CONNECTIONS` en la misma proporción).
- **Compresión** (`app/core/compresion.py`, `CompresionYCacheMiddleware`, el middleware más externo): gzip de las
  respuestas de texto desde `RESPUESTA_GZIP_MIN_BYTES` (1 024) con `RESPUESTA_GZIP_NIVEL` (5), solo tipos de
  `RESPUESTA_GZIP_TIPOS`; nunca PDF/imágenes/ZIP, respuestas 206 ni flujos con `X-Accel-Buffering: no`. **En Docker
  está apagado** (`RESPUESTA_GZIP_MIN_BYTES=0` en el servicio `api`): comprime nginx, una vez, en C y fuera del bucle
  de eventos de la API. Sirve en modo programador (uvicorn + Vite) o detrás de un proxy que no comprime.
  Medido en la API real: las 50 GET de las pantallas salen con gzip y `Cache-Control: no-store`, todas 200. Las
  respuestas llegan al middleware por trozos (las pasa un middleware interior), así que el mínimo solo aplica a las
  de un trozo: en la práctica se comprime todo lo de texto (`/auth/me` 5,5 → 1,7 kB).
- **Cabeceras de caché.** Toda respuesta de `/api/` sin `Cache-Control` propio sale con
  `RESPUESTA_API_CACHE_CONTROL` (`no-store`): son datos privados y cambian con cada escritura; antes no llevaban
  ninguna. Las que traen la suya (p. ej. `private, max-age=300` del cuaderno) se respetan.

## 3. nginx (contenedor `web`, `frontend/nginx.frontend.conf`)

- **Precomprimido**: `deploy/Dockerfile.frontend` ejecuta `frontend/scripts/comprimir_estaticos.mjs` tras el build y
  deja un `.gz` nivel 9 junto a cada estático (527 ficheros, 14 436 → 4 346 kB); `gzip_static on` lo sirve sin
  comprimir en cada petición. Lo dinámico (la API) con `gzip_comp_level 5` (antes 1).
- **Caché**: `/assets/` (con hash de Vite) `public, max-age=31536000, immutable`; los ficheros sin hash de `public/`
  (favicon, iconos, `manifest.json`) una hora y revalidación; `index.html` y `sw.js` sin caché. Antes la regla de un
  año iba por extensión y también se llevaba los ficheros sin hash (y las rutas de la API acabadas en `.png`, que
  caían en su `try_files`). Comprobado con un nginx 1.27 real sirviendo el build: `Content-Encoding: gzip` y una sola
  `Cache-Control` por respuesta.
- **Brotli: no.** Medido con el build: brotli 11 dejaría el JS en 3 381 kB (-18 % sobre gzip 9) y el castellano en
  342 kB (-23 %), pero la imagen oficial de nginx no trae el módulo; pasar a una imagen de terceros o compilarlo es una
  decisión aparte.
- **HTTP/2: no aquí.** Este nginx escucha en HTTP detrás del proxy que termina el TLS (DESPLIEGUE §A.6); es ese proxy
  quien negocia h2 con el navegador y debe tenerlo activo.

## 4. Frontend (react-query y peticiones de la barra superior)

- **Valores por defecto** (`frontend/src/lib/opcionesDeConsultas.ts`): `staleTime` 60 s (antes 30), `gcTime` 15 min
  (antes 5), `refetchOnWindowFocus` solo para lo caducado, y **sin reintentar los 4xx** (antes se repetía todo error
  una vez: un 403/404/422 se pedía dos veces). Lo que tiene que ir al segundo ya lleva su `staleTime` o sondeo propio
  (contadores, chat, cronómetro) y toda escritura refresca lo suyo (`refrescoTrasEscritura.ts`).
- **Barra superior**: `unread-count` y `/alerts` se pedían dos o tres veces en cada carga. Medido con CDP: el servidor
  saluda por el WebSocket con `{"type": "connected"}` antes de la foto inicial, así que la foto contaba como «cambio» y
  volvía a pedir los dos 0,9 s después. `useAvisosEnVivo` ya no gasta la «foto inicial» con los mensajes de control
  (`connected`, `pong`).
- **`/tasks`**: pedía `page_size=500` pero sin `page`, y `todasLasPaginas` ignoraba el tope y recorría la tabla entera.
  Ahora es una sola petición (con `page: 1`) y el aviso de «se muestran N de M» que ya existía.
- **Bundle**: sin cambios (ver resultados).

## 5. Caché común con Redis (`app/core/cache_compartida.py`)

Para cualquier servicio que quiera cachear un resultado caro. Redis si está; si no (o se cae), memoria del proceso
con tope; nunca rompe la petición.

```python
from app.core import cache_compartida as cache

datos = cache.obtener_o_calcular(
    "dashboard.kpis",            # nombre: dominio.cosa (sin * ni ?)
    current_user.organization_id,  # SIEMPRE la empresa; None = datos de plataforma
    lambda: calcular_kpis(db, ...),
    ttl_s=60,                    # opcional; por defecto CACHE_COMPARTIDA_TTL_S
    partes={"desde": desde, "hasta": hasta, "idioma": idioma, "rol": rol},  # todo lo que cambie el resultado
)
cache.obtener(nombre, org_id, partes=None)            # valor o None
cache.guardar(nombre, org_id, valor, ttl_s=None, partes=None)
cache.invalidar("dashboard", org_id)                  # todo lo que empiece por «dashboard» de esa empresa
cache.invalidar("dashboard")                          # de todas las empresas
```

- Clave `cf:cache:<empresa>:<nombre>[:<huella de partes>]`; la invalidación por prefijo usa `SCAN` + `UNLINK` (no
  bloquea Redis como `KEYS`).
- Valores en JSON: tras un acierto llegan como JSON (fechas en texto); `obtener_o_calcular` devuelve lo mismo la
  primera vez. `None` no se cachea (es «no está»).
- Siempre con TTL: Redis va con `noeviction` (es el broker de Celery) y una clave sin TTL lo llenaría.
- Sin Redis, la invalidación solo alcanza al proceso que la lanza; el TTL acota el desfase en los demás workers.
- RGPD: es una copia temporal de lo que ya se puede leer; lo que dependa de permisos o de la persona va en `partes`
  (o no se cachea). No guardar secretos.
- Ajustes: `CACHE_COMPARTIDA_ACTIVA` (1), `CACHE_COMPARTIDA_TTL_S` (60), `CACHE_COMPARTIDA_MAX_MEMORIA` (5 000).
- Las cachés anteriores (`analytics_service.cache_get/cache_set`, `cache_de_politicas`) siguen como estaban.

Pruebas: `tests/test_rendimiento_plataforma_78.py` (compresión, caché con y sin Redis, `ANALYZE`, compose y nginx);
vitest `opcionesDeConsultas.test.ts`, `useAvisosEnVivo.test.tsx`, `TasksPageKanban.test.tsx`.

## 6. Pantallas lentas del 16-12-2026 (PENDIENTE 81)

Antes: registro de la instalación con la demo de 10 años, mientras se repartían unos 75 000 avisos. Después: dentro del
contenedor `contecflow-api`, misma base en solo lectura, ya sin esa cola (primera y segunda llamada). Parte de la mejora
de **tiempo** es esa cola; la de **consultas**, del código.

| Petición | Antes | Después |
|---|---|---|
| `/internal-portal/units/{id}/summary` | 2,8 s · 472 consultas | 0,56 / 0,32 s · 45 |
| `/internal-portal/units/{id}/cost` | 4,3 s · 465 | 0,28 / 0,55 s · 37 |
| `/meeting-assistant/meetings` | 4,1 s · 956 | 0,23 / 0,09 s · 9 |
| `/lessons/pendientes` | 2,6 s | 0,17 / 0,10 s · 11 |
| Gantt, todos los proyectos | 13 páginas de `/tasks` en fila y hasta 30 `/schedule` | una petición: 0,24 / 0,15 s · 7 |
| `/planning/projects/{id}/schedule` | hasta 22 s · 1 865 | 0,6-1,0 s · 25 (fuera de Docker) |
| `/predictions/overrun-risk`, primera del proceso | 6,8-9,4 s | precarga al arrancar (sin medir en Docker) |

Por encima del objetivo (<300 ms, <30 consultas): el resumen y el coste de la unidad y el plan de un proyecto.

Pruebas: `test_el_reparto_no_consulta_unidad_a_unidad`, `test_el_plan_solo_escribe_lo_que_cambia_y_no_consulta_por_tarea`,
`test_gantt_en_una_peticion`, `test_ticket_automatico_uno_por_version_y_reutiliza_el_abierto`; vitest
`GanttPlanificado.test.tsx`, `agrupar.test.ts`.

## 7. Pantallas lentas con 10 años de datos (PENDIENTE 86, 16-12-2026)

Medido sobre una copia aislada de la demo con historia (310.000 imputaciones), Windows. **Antes**: respuesta HTTP con el
código anterior; las consultas, contadas con la misma sonda que «después» (las de presupuestos, del registro de la API). **Después**: la función, sin caché y con los ajustes ya leídos.
Cada respuesta se comparó entera con la de antes.

| Petición | Antes | Después |
|---|---|---|
| `/budgets?year=2026` | 36,7 s · 7.283 o más consultas | 1,6-1,8 s · 31 |
| `/budgets?year=2022` | 8,8 s | 2,3-2,5 s · 31 |
| `/budgets/summary?year=2026` | 85,6 s · 14.414 | 1,3-1,5 s · 27 |
| `/budgets/control-board?year=2026` | 55,5 s | 1,4-2,2 s · 28 |
| `/budgets/control-board?year=2023` | 25,2 s | 2,3-3,2 s · 28 |
| `/profitability/summary` | 29,4 s · 153 | 3,5-5,5 s · 27 |
| `/internal-clients/overview` | 4,2 s · 243 | 0,64 s · 31 |
| `/analytics/olap/margin-evolution` (12 meses) | 1,2 s · 20 | 0,89 s · 17 |
| su desglose por proyecto (365 días) | 2,5 s · 20 | 0,94 s · 17 |
| `/cmdb/software/dashboard` | 5,9 s · 1.162 | 0,25 s · 17 |
| `/cmdb/software/analysis/eol` | 5,4 s · 1.129 | 0,22 s · 10 |
| `/certificaciones/panel` | 8,6 s · 1.322 | 0,23 s · 17 |
| `/sd/changes` | 0,5 s · 209 | 0,07 s · 6 |
| `/pipeline/pipeline` y `/pipeline` | 2,6 s · 478 | 0,11 s · 2 |
| `/alm/integracion/mio` | 1,8 s · 110 | 0,08 s · 19 |
| `/skills/matrix` | 0,56 s · 1,2 MB | 0,07 s · 145 KB |
| Perfiles de habilidades | una petición por persona | una petición: 0,01 s · 1 |

**Cómo**: cada cálculo «de uno» es ahora un lote de uno, sin dos versiones de la misma cuenta.

- `app/services/presupuestos_real.py` (`RealEnLote`, `por_lotes`): imputaciones, gastos, subcontrata, uso de IA, facturas,
  pedidos y cierres se leen una vez por empresa y ejercicio, ya sumados por la base; detalle en
  [PRESUPUESTOS_Y_DIVISAS.md](PRESUPUESTOS_Y_DIVISAS.md) §1.
- `alm_costes`: `PorMesYPartida` reparte licencias y contratos por mes para todos los ámbitos; las asignaciones se leen una
  vez a objetos ligeros (`_Asignacion`), con su cargo ya resuelto.
- `clientes_internos/costes.py` (`CostesEnLote`), `cmdb_software/analisis.py` (`_Lectura`), `pir.resumenes_de_cambios`,
  `certificaciones.programas.aplicabilidad_de`, `evm_service.progresos_por_tareas` y, para las listas cuyo serializador pide
  filas sueltas, `app/db/precarga.py`.
- Caché del panel (§5) en la lista, el resumen y el cuadro de presupuestos y en la rentabilidad de la cartera, con
  invalidación por tablas (`app/core/invalidacion_por_tablas.py`).

**Por encima de 300 ms en la primera apertura**: presupuestos, rentabilidad, margen y clientes internos. Las visitas
siguientes salen de la caché mientras nada cambie («Caché hasta que cambie», PENDIENTE 87).

**Diferencias aceptadas**: en el desglose del margen, 5 proyectos con ingresos acabados en medio céntimo exacto cambian en
1 céntimo (el redondeo depende del orden en que se suman los decimales).

Pruebas (las consultas no crecen con las filas y el lote da lo mismo que uno a uno): `tests/test_rendimiento_86_*.py`.

## 8. Tiempos límite en la base y control de admisión (PENDIENTE 100 y 101, 22-12-2026)

**Por qué** (medido en la auditoría completa del 22-12-2026):

- `SHOW statement_timeout` y `SHOW idle_in_transaction_session_timeout` daban `0` en la base de Docker y nada en
  `app/db`, `app/core` ni `docker-compose.yml` los fijaba. Solo la analítica ponía el suyo por transacción
  (`app/services/analitica/sql/sesion.py`). Una consulta desbocada o una transacción olvidada retenían su conexión del
  pool **para siempre**: con el pool por proceso, cada una es un hueco menos para todas las peticiones.
- Sin control de admisión: con **60 peticiones a la vez contra un worker de uvicorn** (pool 10 + 20,
  `DB_POOL_TIMEOUT` 10 s) el **p95 fue de 19 s** y salían **500** por
  `sqlalchemy.exc.TimeoutError: QueuePool limit ... reached`. Cada petición de más entraba, ocupaba un hilo esperando
  conexión hasta 10 s y acababa en error: la API se hundía en vez de degradar.

**Qué se hizo**

| Pieza | Dónde | Valor por defecto |
|---|---|---|
| `statement_timeout` e `idle_in_transaction_session_timeout` en el arranque de cada conexión (`options` de libpq, evento `do_connect`: sin consulta de más) de los motores principal, analítica y réplica | `app/db/tiempos_limite.py`, `app/db/session.py`, `app/db/lectura.py` | API: 30 s y 5 min (`DB_STATEMENT_TIMEOUT_MS`, `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`) |
| Perfil «tareas» para el worker de Celery (señal `worker_init`: cambia el perfil y descarta las conexiones abiertas antes de crear los hijos) | `app/worker.py` | 15 min y 1 h (`DB_TAREAS_*`) |
| Tareas y `worker_db_session` que corren dentro de la API: `set_config(..., true)` con los tiempos de tareas en cada transacción (una consulta más por transacción, solo ahí) | `app/db/tiempos_limite.py` (`en_transaccion`, `como_tareas`) | los de tareas |
| La analítica sigue mandando con su `set_config('statement_timeout', ..., true)` por transacción | sin cambios | `ANALITICA_TIEMPO_MAX_MS` |
| Migraciones sin límite: Alembic (`alembic/env.py`, `scripts/migrar.py`) crea su propio motor; el servicio `migrate` pone además 0 para lo que corre tras migrar | `docker-compose.yml` | sin límite |
| Consulta cortada (SQLSTATE 57014) o sesión cerrada por transacción inactiva (25P03) → 503 `operacion_demasiado_larga` traducible, sin texto de la base | `app/core/admision.py` (`operacion_de_base`), `app/main.py` | — |
| Control de admisión: middleware ASGI puro con un semáforo por proceso; espera corta y si no hay hueco 503 `servidor_ocupado` + `Retry-After`. El hueco se suelta al empezar la respuesta (un SSE o una descarga lenta no lo retienen). Fuera: WebSocket, `/health`, `/ready`, `/metrics`, `/static/` | `app/core/admision.py` (`ControlDeAdmision`) | `DB_POOL_SIZE + DB_MAX_OVERFLOW` a la vez (Docker: 20 por worker), 2 s de espera, `Retry-After: 2` |
| Pool agotado pese a todo (`sqlalchemy.exc.TimeoutError`) → el mismo 503 con `Retry-After`, no un 500 | `app/core/admision.py` (`pool_agotado`) | — |
| Hilos del threadpool de anyio coherentes con el límite (se fija en el `lifespan`) | `app/core/admision.py` (`ajustar_hilos`) | el mayor entre 40 y el límite (`API_HILOS`) |
| Métrica `contecflow_peticiones_rechazadas_por_carga_total{motivo=admision\|pool\|tiempo_limite}` y aviso en el log agrupado (uno cada `ADMISION_AVISO_CADA_S` por motivo) | `app/core/metrics.py`, `app/core/admision.py` | 10 s |
| Pantallas: el reintento de react-query espera el `Retry-After` del 503 `servidor_ocupado` y no repite una `operacion_demasiado_larga` | `frontend/src/lib/opcionesDeConsultas.ts` | 1 reintento |
| `--limit-concurrency` de uvicorn como red de seguridad, **apagado** por defecto (`API_LIMITE_CONCURRENCIA`) | `docker-compose.yml` | 0 = no se pasa |

**Decisiones**

- **30 s por sentencia en la API**: el presupuesto de una pantalla es < 300 ms; una sentencia de 30 s ya es un fallo, y
  cortarla devuelve la conexión al pool. Lo largo de verdad (informes, exportaciones, retención, resúmenes) va al worker
  con 15 min.
- **5 min de transacción inactiva en la API**, no menos: hay peticiones que abren transacción y luego llaman a un
  modelo de IA (`AI_LOCAL_HTTP_TIMEOUT_SECONDS` 120 s). Un valor más corto cortaría la sesión a mitad de la petición.
- **Límite de admisión = conexiones del pool**: dejar entrar más peticiones que conexiones solo crea cola dentro
  (hilos esperando `DB_POOL_TIMEOUT`); fuera, la cola es del cliente y con `Retry-After`.
- **`--limit-concurrency` apagado**: uvicorn cuenta conexiones abiertas, incluidas las keep-alive de nginx y los
  WebSocket, no peticiones en curso; con un valor ajustado rechazaría WebSocket legítimos y su 503 no lleva código ni
  `Retry-After`. Si se activa, holgado (p. ej. 500 por worker).
- **PgBouncer** (modo transaction) no admite `options` en el arranque: con él, los cuatro `DB_*_TIMEOUT_MS` a 0 y
  `ALTER ROLE <rol_app> SET statement_timeout = '30s'` (y el resto) en la base.

**Pendiente de medir**: repetir la carga de la auditoría (60 a la vez, 1 worker, pool 10 + 20) con esto: lo esperado es
503 rápidos con `Retry-After` en vez de 500 y un p95 de las que entran del orden de las de sin carga. No está medido
todavía (lo mide la prueba final, no este cambio).

Pruebas: `tests/test_tiempos_y_admision_100_101.py`.

## 9. Prueba de carga reproducible (PENDIENTE 104, 22-12-2026)

Hasta ahora las medidas eran de una persona a la vez (barridos, `medir_experiencia.py`) y la de concurrencia del 55
se hizo con scripts sueltos. `scripts/prueba_de_carga.py` la deja en el repo, con la configuración en
`docs/rendimiento/carga.json` (rutas con su peso, un 10 % de escrituras —comentario en una tarea: pasa por la cadena de
auditoría—, niveles de concurrencia y umbrales). Sale con código 1 si algún nivel no cumple.

- **Aislada** (`make carga`, o `preparar` / `medir --workers N` / `limpiar`): PostgreSQL y Redis propios en los puertos
  55591/55592, migrada, rol de aplicación con RLS y datos de `datos_de_volumen.py`. Comprueba antes de empezar que los
  destinos son los suyos; nunca la base del `.env`. `limpiar` borra contenedores y volúmenes (`docker rm -fv`).
- **Contra una instalación** (`contra https://staging…`, con `CARGA_USUARIO`/`CARGA_CLAVE`): solo lectura salvo
  `--escritura`.
- Cuenta aparte los **503 del control de admisión** (rechazo ordenado, PENDIENTE 101): no son fallo, pero tienen tope.
- **Medida de partida** (auditoría del 22-12, Windows, 1 worker, sin el 100/101): 1 → 6,3 pet/s p95 407 ms;
  10 → 9,0 pet/s p95 1.685 ms; 30 → 7,9 pet/s p95 4.957 ms; 60 → 6,3 pet/s p95 19.094 ms y 3 errores 500 por pool
  agotado. Unos 10 pet/s por worker: el cuello es la CPU de Python, no la base. Con los umbrales actuales
  (p95 ≤ 1.500 ms) **no cumple** a partir de 30 a la vez con un worker; la cifra para dimensionar es la de Linux con
  varios workers (PENDIENTE 127, medida en la sección 12) y la mejora vendrá del 119 (memoria por worker), 120 (coste fijo por petición) y 128
  (candado de la cadena de auditoría).

## 10. Coste fijo por petición: índice de rutas y middlewares ASGI puros (PENDIENTE 120, 22-12-2026)

La API tiene 3 501 rutas. Antes de esta entrega cada petición buscaba su ruta hasta tres veces recorriendo la lista:
el límite de peticiones (slowapi, que recorre SIEMPRE la lista entera porque se queda con la última que casa), las
métricas y el router. Las cachés de PENDIENTE 72 usan la URL concreta como clave: con ids en la URL casi nunca
aciertan. `app/core/indice_de_rutas.py` clasifica las rutas por sus 3 primeros tramos literales (154 claves; la mayor,
432 rutas; 7 rutas «siempre») y las tres búsquedas recorren solo las candidatas, en el orden original.

| Búsqueda (una, como slowapi; Windows) | Lista entera | Índice |
|---|---|---|
| `/api/v1/tasks/{id}` | 9,7 ms | 0,08 ms |
| `/health` | 8,9 ms | 0,02 ms |
| Ruta inexistente | 10,9 ms | 0,02 ms |

Equivalencia: 2 004 casos (una de cada 7 rutas, con y sin barra final, GET y DELETE), 0 diferencias en la primera
que casa, la parcial (405) y la última. Además, `ExceptionHandlerMiddleware`, las cabeceras de seguridad y el registro
de peticiones dejan de ser `BaseHTTPMiddleware` (una tarea y un canal de memoria menos por petición cada uno). El
«rollback de más» que citaba la auditoría no existe: medido con eventos de SQLAlchemy 2.0.36, una lectura hace un
`ROLLBACK` (al cerrar) y el `reset` del pool no repite; tras un commit, psycopg2 no envía nada.

## 11. Resúmenes precalculados de presupuestos, rentabilidad y cumplimiento (PENDIENTE 147, 22-12-2026)

**Por qué** (cifras ya medidas en este documento, §7 y «Caché hasta que cambie»): la primera apertura tras un cambio
seguía en 1,1-1,3 s (`/budgets?year`, `/budgets/summary`), 6,2-9,3 s (`/budgets` sin año), 1,3-1,5 s
(`/profitability/summary` y `/projects`) y 2,8 s con 161 consultas (`/governance/compliance/controls/status`). La caché
del panel solo ayuda a la segunda visita y, pasados 60 s, cualquier imputación (que se escriben sin parar) obligaba a
recalcular.

**Qué se hizo** (`app/services/resumenes_precalculados.py`, tabla `resumenes_precalculados`, migración 385):

| Pieza | Cómo |
|---|---|
| Lo guardado | La respuesta entera, por empresa, tipo (`presupuestos.lista`, `.resumen`, `.cuadro`, `rentabilidad.cartera`, `cumplimiento.informe`) y huella de los parámetros; con `calculado_en` (inicio del cálculo), `dia`, `version` del cálculo, `tablas` leídas y `duracion_ms` |
| La ruta (`servir`) | 1 `SELECT` por clave primaria + 1 `HMGET` en Redis. Vale si es del día, de la misma versión, de menos de `RESUMENES_PRECALCULADOS_MAX_EDAD_S` (1800) y nadie ha escrito en sus tablas desde el cálculo. Si no, en vivo (el cálculo de siempre) y `INSERT … ON CONFLICT DO UPDATE` |
| Qué invalida | Las marcas por tabla y empresa que deja cada `COMMIT` (`cf:cambios:<empresa>`, §«Caché hasta que cambie»), sobre las tablas que el cálculo leyó de verdad (se apuntan solas), menos las continuas (`RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS`: imputaciones y su resumen, tareas, partes, auditoría, avisos…) |
| La tarea (`recalcular_empresa`) | Cola pesada, cada `RESUMENES_PRECALCULADOS_CADA_MIN` (10): por empresa, rehace solo lo que ya no vale o tiene más de `REFRESCO_S` (900); siembra los de por defecto; borra los no leídos en `SIN_USO_DIAS` (7). Un fallo no para a los demás (`FalloParcial`) |
| Coherencia | Cabecera `X-Calculado-En`; `calculado_en` en el estado de controles; el informe firmado, siempre en vivo; las evidencias subidas, en vivo |
| Sin Redis / apagado / vista de plataforma | La caché del panel de siempre (sin marcas no se puede saber si vale) |

**Decisiones**

- Se guarda la respuesta, no agregados intermedios: las cifras salen del mismo código que antes (comparación exacta
  posible) y no hay una segunda forma de calcular un presupuesto o un margen.
- Las tablas continuas no invalidan: si lo hicieran, en horario laboral el resumen no valdría nunca (lo que pasaba
  con la caché del panel). Su retraso tiene tope (`MAX_EDAD_S`) y la tarea lo rehace antes (`REFRESCO_S`).
- La escritura de `leido_en` es como mucho una al día por resumen (la ruta no escribe en cada lectura).

**Sin medir**: los tiempos de las rutas leyendo el resumen, el coste de la tarea por empresa en la demo de 10 años y
la comparación de respuestas antes y después. Lo esperado (de las piezas: una consulta por clave primaria y un
`HMGET`) es del orden de la caché del panel ya medida (50-165 ms), pero no está medido; va con la prueba final (62).
`/dashboard/profitability` (0,9 s) no está incluido.

Prueba: `tests/test_resumenes_precalculados_147.py`.

## 12. Capacidad medida en Linux (PENDIENTE 127, 23-12-2026)

**Cómo se midió.** Es reproducible con `scripts/prueba_de_carga.py`: primero `preparar` (datos de 3 empresas: 105.000 filas de
auditoría, 52.500 imputaciones, 3.500 tareas) y después `contra`. La API se ejecuta en Linux, en un contenedor propio
creado desde la imagen `contecflow-api:local` con el código actual, y usa la base y el Redis de la prueba. Todo corre
en la VM de Docker Desktop de un portátil con Windows 11 (12 vCPU y 15,5 GB compartidos por API, PostgreSQL, Redis y
generador).

La mezcla es la de `carga.json`: 10 rutas GET y un 10 % de comentarios. Todas las peticiones entran con **una sola
persona de una sola empresa**, que es el peor caso para la cadena de auditoría. Cada nivel dura 40 s.

**Rendimiento.** Pet/s y p95 en ms por número de peticiones a la vez:

| Servidor | 1 | 10 | 30 | 60 |
|---|---|---|---|---|
| Windows, uvicorn, 4 workers (\*) | 10,1 · 273 | 33,6 · 829 | 38,3 · 1.627 | 20,0 · 2.774 (20 errores por tiempo) |
| Linux, gunicorn con preload, 4 workers | 10,8 · 243 | 25,0 · 1.101 | 22,7 · 3.216 | 19,8 · 8.054 (2 % de 503) |
| Linux, gunicorn con preload, 8 workers | 15,6 · 175 | 27,9 · 1.184 | 25,9 · 4.582 | 28,4 · 7.773 |
| Ídem, generador dentro de la red de Docker | 13,9 · 239 | 15,7 · 1.753 | 26,8 · 3.252 | 28,0 · 5.982 (12,6 % de 503) |

(\*) Esa pasada se hizo antes de corregir la herramienta. Sin cabecera `Origin`, la defensa CSRF rechazaba los
comentarios con un 403 en 4 ms, ~10 % de las peticiones, y eso abarataba la mezcla. No es comparable con las demás.
Ya está corregido: `prueba_de_carga._cabeceras` manda el `Origin` permitido.

**Memoria del proceso de la API** (PSS = la parte de memoria que le toca a cada proceso):

| Servidor | Total del contenedor en reposo | Por worker en reposo |
|---|---|---|
| uvicorn `--workers 4` (spawn) | 2,75 GB | PSS 717–720 MB |
| gunicorn con `preload_app` (fork, PENDIENTE 119) | 1,11 GB | PSS 216–244 MB (RSS 728 MB compartidos) |

Con 8 workers y preload, el contenedor ocupa 1,54 GB en reposo. Tras la carga, la memoria compartida se va
copiando: el RSS por worker sube a 780–990 MB.

**Arranque.** Importar `app.main` tarda:

- 20 s en Linux con el código dentro de la imagen;
- 58 s en Windows;
- 80 s en Linux con el código montado desde OneDrive, por la E/S de Docker Desktop. Para medir, el código va en la
  imagen.

**Dónde está el límite** (`docker stats`, `top` y `pg_stat_activity` durante la carga):

- **Es la CPU de Python en la API, no la base.** Con 4 workers, la API va al ~420 % de CPU (cada worker con un núcleo
  lleno) y PostgreSQL al ~1,3 núcleos. Las conexiones de la base pasan el tiempo en `ClientRead`, esperando a la
  aplicación.
- **El coste por petición:** las listas de 50 filas (`/imputations`, `/tasks`, `/documents`, `/projects`) cuestan
  180–275 ms con una sola petición a la vez. Son el siguiente objetivo de optimización.
- **8 workers no doblan a 4** (28 frente a 25 pet/s). Las conexiones keep-alive del generador, 30 persistentes, se
  reparten mal entre workers: en `top` unos iban al 100 % y otros a 0 %. Un balanceador delante (nginx con
  `least_conn` y conexiones al upstream) y muchas personas distintas reparten mejor que esta prueba.
- **El control de admisión** (PENDIENTE 101) funciona: a 60 a la vez rechaza con 503 ordenado. No hay 500 ni
  agotamiento del pool.

**Para dimensionar** (estimación a partir de lo medido, no una garantía):

- Un worker con su núcleo da unos **6–7 pet/s** de esta mezcla.
- Una persona activa hace, de media, una petición cada 10–20 s.
- Por tanto, cada núcleo dedicado a la API atiende del orden de **60–130 personas activas a la vez**, con
  p95 < 1,5 s mientras la concurrencia real no pase de ~10 por worker.
- Configuración: gunicorn con preload (`API_SERVIDOR=gunicorn`), tantos workers como núcleos, y réplicas detrás de un
  balanceador cuando un nodo no baste.
- La base tiene margen: ~1,3 núcleos para ~25 pet/s.

**Sin medir aquí:**

- pgbouncer (PENDIENTE 118);
- varias réplicas detrás de un balanceador;
- un servidor Linux real, sin VM y con la base en otra máquina.

Se repite con `contra https://<instalación>` en el entorno de destino antes de comprometer cifras con un cliente.

## Pendiente medido (fuera de la plataforma)

- `GET /approvals/requests/pending-my-action` (6,9 s, 4 612 consultas de `users`; resuelto: 0,3-0,6 s, ver CHANGELOG) y `GET /dashboard/projects-health`
  (8,5 s): tratados en sus propios cambios del PENDIENTE 78.
- Diccionarios de idioma de ~440 kB gzip cada uno: trocear por módulo.
- `todasLasPaginas` sigue recorriendo todo cuando quien llama no da `page` (selectores y otras pantallas con
  `tasksApi.list` sin `page`): revisar caso por caso cuáles necesitan de verdad la lista entera.
- En Windows, con el vigía del bucle activo, el volcado de `faulthandler` (`Timeout (0:00:03)!`) terminó el proceso de
  uvicorn con código 139 durante la medición (en Linux/Docker no se ha visto). Para medir se usó
  `VIGIA_BUCLE_ACTIVO=0`.

## Prueba de volumen: 20 años y cliente ×10 (PENDIENTE 79)

Pieza 1 de [`propuestas/ESCALA_20_ANIOS.md`](propuestas/ESCALA_20_ANIOS.md): comprobar que el coste de una pantalla no
depende de cuántos años de datos hay. Una sola herramienta, `scripts/datos_de_volumen.py` (la del PENDIENTE 60, con
órdenes nuevas), y la configuración en [`rendimiento/presupuesto.json`](rendimiento/presupuesto.json): presupuesto por
defecto (**300 ms y 30 consultas** por petición), excepciones por petición (`{"ruta", "ms", "consultas", "motivo"}`),
la persona que mide, las 46 GET de las pantallas principales y el entorno (imagen, contenedores y puertos propios).

```bash
# Todo seguido: base propia, demo ×2, medida y borrado de los contenedores (sale con 1 si algo se pasa)
python scripts/datos_de_volumen.py demo --volcado demo.dump --factor 2 --salida x2.json --planes x2_planes.txt
# Por partes, o con otro presupuesto sin tocar el JSON
python scripts/datos_de_volumen.py preparar --volcado demo.dump --factor 10
python scripts/datos_de_volumen.py presupuesto --presupuesto-ms 500 --presupuesto-consultas 40
python scripts/datos_de_volumen.py limpiar
```

- **Base propia**: contenedor `volpg` (`pgvector/pgvector:pg16`, puerto 55464, con `pg_stat_statements` y
  `auto_explain`) y `volredis` (55465), contraseñas aleatorias por pasada; nunca usa `DATABASE_URL` ni el `.env` para
  la base. Restaura el volcado de la demo (`pg_dump -Fc`), migra a la cabeza y crea el rol de aplicación con RLS: la
  API se mide como en producción, sin superusuario.
- **Multiplicar** = historia en años anteriores. Cada copia va un periodo de la demo antes (3 759 días: los 10 años
  y 3 meses de la demo redondeados a semanas, para que las hojas sigan empezando en lunes) en `imputations`,
  `timesheets`, `notifications`, `audit_logs` y `exchange_rates`, con id nuevo determinista y las mismas personas,
  proyectos y tareas (ninguna clave ajena rota). Lo antiguo está cerrado: hojas e imputaciones aprobadas, avisos leídos
  y alertas resueltas (si no, las bandejas de pendientes crecerían con la historia, que no pasa en una empresa real; la
  primera versión las copiaba abiertas y `timesheets/pending` se duplicaba). La auditoría copiada se encadena con la
  huella HMAC de la aplicación: `verificar` da 0 roturas tras multiplicar. Termina con `VACUUM ANALYZE`. Proyectos,
  tareas, tickets y ausencias **no** se multiplican (códigos únicos y muchas dependencias): las listas de esas tablas
  solo crecen por lo que cuelga de ellas.
- **Medir**: la API real (uvicorn, un proceso, `VIGIA_BUCLE_ACTIVO=0`, sin planificador y **sin la caché común**,
  salvo `--con-cache`: lo que ve la primera persona que abre la pantalla), 1 petición de calentamiento y 3 medidas. Los
  ms y las consultas salen de la línea del middleware (`[N ms] · N consultas`); la tabla da mediana, máximo y p95 de ms
  y el máximo de consultas. De las que se pasan, una petición más con `pg_stat_statements` a cero y `auto_explain`
  (ANALYZE, BUFFERS) desde 20 ms: las consultas que más pesan en el informe y los planes enteros en `--planes`.
- Pruebas: `tests/test_volumen_demo_presupuesto.py` (parte pura: SQL de la copia, desplazamiento, lectura de la línea
  del registro, presupuesto y configuración).

### Resultado (13-12-2026, Windows; las tres pasadas con el mismo código, tras el PENDIENTE 78)

Demo restaurada: 329 322 imputaciones, 52 496 hojas, 32 074 avisos, 161 178 tipos de cambio, 677 filas de auditoría.

| | ×1 | ×2 (20 años) | ×10 (cliente grande) |
|---|---:|---:|---:|
| `imputations` | 329 322 | 658 644 | 3 293 220 |
| `timesheets` | 52 496 | 104 992 | 524 960 |
| `notifications` | 32 074 | 64 148 | 320 740 |
| `exchange_rates` | 161 178 | 322 356 | 1 611 780 |
| `audit_logs` | 677 | 1 354 | 6 770 |
| Base | 898 MB | 1 299 MB | 4 421 MB |
| Preparar (restaurar, migrar, rol, multiplicar, VACUUM) | ~1,2 min | ~2 min | ~5,3 min (imputaciones 168 s) |
| Medir (arranque de la API, 46 × 4 peticiones y diagnóstico) | ~3 min | ~2,6 min | ~3,2 min |
| **Cumplen 300 ms y 30 consultas** | **37 de 46** | **39 de 46** | **36 de 46** |

ms (mediana de 3) / consultas por petición; solo las que no cumplen en alguna pasada. Las otras 35 van de 16 a 290 ms
con 6 a 25 consultas en las tres pasadas; el suelo de cualquier petición es de 6-13 consultas y ~35 ms (sesión, RLS,
permisos: `auth/me` 36 / 36 / 35 ms).

| Petición | ×1 | ×2 | ×10 | ¿Crece con los años? |
|---|---:|---:|---:|---|
| `GET /dashboard/kpis` | 535 / 41 | 666 / 41 | **2 741** / 41 | **Sí** (×5,1) |
| `GET /dashboard/projects-health` | 443 / 39 | 757 / 39 | **2 213** / 39 | **Sí** (×5,0) |
| `GET /projects?page_size=200` | 172 / 16 | 239 / 16 | **833** / 16 | **Sí** (×4,8) |
| `GET /timesheets/pending` | 86 / 11 | 127 / 11 | **429** / 11 | **Sí** (×5,0) |
| `GET /tasks?page_size=500` | 340 / 25 | 348 / 25 | 484 / 28 | Algo (×1,4) |
| `GET /imputations?date_from…date_to` (mes, 200) | 412 / 26 | 286 / 26 | 437 / 26 | No: Python |
| `GET /absences/inbox` | **5 119 / 822** | 4 400 / 816 | 3 838 / 818 | No: consultas en bucle |
| `GET /predictions/portfolio-risk` | 432 / **151** | 320 / 146 | 448 / 151 | No: consultas en bucle |
| `GET /timesheets/my` | 365 / **55** | 110 / 55 | 111 / 55 | No: consultas en bucle |
| `GET /absences/my/balances` | 234 / **43** | 187 / 43 | 283 / 43 | No: consultas en bucle |
| `GET /documents/carpetas` | 303 / 15 | 211 / 15 | 167 / 15 | No |

Los ms de una petición suelta varían hasta ±30 % entre pasadas (la máquina la comparten otros agentes); lo que manda
es el tiempo de base de cada consulta (`pg_stat_statements`) y su plan. Una primera tanda (×1 antes del commit del 78,
×2 y ×10 después) se descartó para comparar: mezclaba código distinto.

### No escalan con los años (causa, del plan)

1. **`dashboard/kpis` y `dashboard/projects-health`** (los trata su propio cambio; no tocados aquí). La consulta de
   coste por proyecto y persona suma **todas** las imputaciones de la historia: 69 ms (×1) → 139 ms (×2) → **936 ms
   (×10)** en `kpis` (97 → 114 → 397 ms en `projects-health`): `Finalize HashAggregate` ← `Partial GroupAggregate` ←
   `Parallel Index Only Scan using ix_imputaciones_proyecto_persona`, 1,25 M filas (3 × 418 107) y 26 767 bloques
   leídos de disco en ×10. Además se leen enteros los tipos de cambio de cada par (`Bitmap Heap Scan on
   exchange_rates`, 10 480 filas en ×2 → **52 410-77 990 en ×10**, 100-158 ms, varias veces por petición) y
   `sum(hours)` de tareas cerradas con estimación (47 → 61 → 198 ms). Remedio de la propuesta: pieza 3 (agregados mensuales) y tipo de cambio por fecha con `LATERAL`/última fila.
2. **`GET /projects`** (`app/services/project_service.py`, totales de la lista): `sum(hours)`, `sum(cost_amount)` y
   `count(distinct user_id)` de todas las imputaciones de los 200 proyectos de la página: `GroupAggregate` ←
   `Index Only Scan using ix_imputaciones_proyecto_persona`, 285 218 filas en ×2 y **1 426 090 en ×10** (**723 ms** en
   ×10). Lineal con la historia: pieza 3 (resumen por proyecto y mes).
3. **`GET /timesheets/pending`**: recorre `timesheets` hacia atrás por `ix_timesheets_week_start` filtrando el estado
   para dar 370 hojas (`Rows Removed by Filter` 524 590 y 525 240 bloques en ×10, 220 ms) y cuenta con
   `Parallel Seq Scan` (174 863 filas descartadas por proceso); el `LIMIT 5000` no lo acota. Falta un índice parcial por empresa sobre las pendientes (`WHERE status = 'submitted'`),
   pieza 4.
4. **`GET /tasks?page_size=500`**: crece poco (la suma de horas por tarea lee las imputaciones de las 500 tareas:
   `Bitmap Heap Scan on imputations` 22 → 42 ms); el resto del tiempo es Python serializando 500 tareas.

### Se pasan del presupuesto, pero no por el volumen

- **`GET /absences/inbox`: 3,8-5,1 s y ~820 consultas, lo más grave.** Por cada ausencia pendiente
  (`_pendientes_sin_flujo` en `app/services/ausencias/consultas.py`) llama a `fuentes.estado(db, "leave", id)`:
  146 consultas a `approval_requests` sin índice por `(entity_type, entity_id)` (solo hay `organization_id, status`),
  438-709 ms de base; y luego, por cada fila, `reglas.contexto`, `_impacto_en_turnos` y la explicación de políticas
  (~5 consultas más cada una).
- **`GET /predictions/portfolio-risk`** (su propio cambio): 135 consultas a `project_risk_scores`, una por proyecto.
- **`GET /timesheets/my`**: 55 consultas; `_sync_timesheet` por cada una de las 8 semanas (lectura de la hoja, de sus
  imputaciones y del usuario, y escritura) en una GET.
- **`GET /absences/my/balances`**: 43 consultas; saldo por tipo de ausencia con sus requisitos y movimientos uno a uno.
- **`GET /imputations` del mes (200 por página)**: 26 consultas y ~60 ms de base; el resto (400-500 ms) es Python. Lee
  además las horas de **todas** las imputaciones del mes (11 662 filas) para un total.
- **`GET /documents/carpetas`**: lee las 2 002 carpetas dos veces y los `carpeta_id` distintos de los documentos para
  pintar el árbol (en el límite: 167-303 ms).

### Arreglo de las que se pasaban sin volumen (PENDIENTE 79, 13-12-2026)

Medido con `datos_de_volumen.py presupuesto` sobre la demo ×10 (base propia, API en frío, sin caché común, 1 de
calentamiento + 3; ms = mediana). Con `--estado` (fichero de credenciales propio) y un `--config` con otros puertos,
varios agentes miden a la vez sin pisarse; con `--respuestas CARPETA` guarda el cuerpo de la última respuesta de cada
GET: el JSON de las cinco ha salido **idéntico byte a byte** antes y después.

| Petición | Antes | Después | Qué se hizo |
|---|---:|---:|---|
| `GET /timesheets/my` | 246 ms / 55 | 29 ms / 11 | `sync_timesheets_of_weeks` (`psa_flows.py`): las 8 hojas y las imputaciones del rango en dos lecturas; escribe y confirma solo si una hoja es nueva o cambia (el coste se compara a 2 decimales, como se guarda). La sincronización de una semana (enviar, imputar) no cambia. |
| `GET /timesheets/pending` | 470 ms / 11 | 52 ms / 11 | Índice parcial `ix_timesheets_pendientes (organization_id, week_start, id) WHERE status = 'submitted'` (migración 370): de 290 ms y 525 240 bloques a 1,8 ms. |
| `GET /absences/my/balances` | 225 ms / 43 | 101 ms / 29 | `saldos.todos` precarga las ausencias que cuentan y los movimientos de la persona (una consulta cada uno, no una por saldo y periodo) y toma el tipo que manda de la lista de tipos ya leída. |
| `GET /predictions/portfolio-risk` | 393 ms / 158 | 59 ms / 12 | `riesgo_de_proyecto.vigentes`: la última fila de `project_risk_scores` de todos los proyectos en una consulta (`row_number`); los que no tienen fila fresca se recalculan con `vigente`, como antes. |
| `GET /absences/inbox` | 4 917 ms / 818 | 2 029 ms / 349 | Ver abajo; el 14-12 bajó a **195-200 ms / 29** («Bandeja de ausencias en lote»). |

`GET /absences/inbox` (16 filas: 5 con flujo y 11 sin él):

- «¿Tiene flujo?» de las 146 ausencias pendientes en **una** consulta (antes `fuentes.estado` una a una: 146
  consultas, 642 ms de base) y las ausencias de las solicitudes en otra; índice
  `ix_approval_requests_entity_type_entity_id` (migración 370) para el estado de la solicitud de una entidad.
- `reglas.contexto_de_bandeja`: lo que la bandeja enseña (compañeros ausentes, cobertura y saldo restantes, días para
  el impacto en turnos) con el mismo cálculo que `contexto` (comparten `_restantes` y `_dias_de_la_ausencia`) pero sin
  acumulados, tipos alrededor, grupos, documentos ni sede, que la bandeja no usa.
- El idioma de quien mira, una vez (antes dos consultas por fila), y un cálculo de saldos compartido entre filas.
- `app/core/memo_de_lectura.py`: dentro de `with leyendo(db)` (solo lectura) la lista de turnos, los festivos de un
  rango y los externos de unas personas se leen una vez (`memo`); fuera, igual que siempre.
- **Lo que queda** (medido): ~21 consultas por fila (horario efectivo y cuadrante de cada persona, solapes, saldo,
  explicación, plazas) y ~1 s de Python: la media diaria de cada saldo calcula el horario de un año entero de cada
  persona (`medias_diarias_de`, ~11 000 días). Probado en lote para todas las personas (`_personas`): 300 consultas
  pero 300 ms más (calcula el año de todas para cada periodo). Bajar de 300 ms y 30 consultas pide un contexto por
  lotes de todas las peticiones (horarios, cuadrante y saldos de todas las personas a la vez) o guardar la media
  diaria por persona y periodo en la caché común con invalidación por tablas (jornadas, turnos, festivos,
  asignaciones); resuelto el 14-12 con lo primero (abajo).

#### Bandeja de ausencias en lote (PENDIENTE 79, 14-12-2026)

Demo ×10, `datos_de_volumen.py presupuesto` (API en frío, sin caché común, rol con RLS, 1 de calentamiento + 5, tres
pasadas; ms = mediana de cada pasada). Con `--respuestas`, el JSON de las tres sale **idéntico byte a byte**.

| Petición | Antes | Después |
|---|---:|---:|
| `GET /absences/inbox` (16 filas, 15 personas) | 2 332 ms / 349 | 195 · 197 · 200 ms (máx. 242) / 29 |
| `GET /absences/my/balances` | 125 ms / 29 | 85 · 68 · 75 ms / 26 |
| `GET /absences/my` | 77 ms / 13 | 53 · 50 · 45 ms / 13 |

De las 29 consultas, 9 son de autenticación y contexto (las de toda petición); las de la bandeja ya no dependen del
número de filas (`tests/test_rendimiento_pendiente_79.py`: las mismas con 2 que con 6 peticiones).

- **Ámbito de lectura** (`app/core/memo_de_lectura.py`: `declarar_ambito` dentro de `leyendo`). La bandeja declara
  antes de calcular las personas de las peticiones y el rango de fechas que va a leer (sus días y los periodos de sus
  saldos con los anteriores de los que arrastran: `saldos.rango_de_lectura`). Dentro, las lecturas por persona y rango
  (`efectivo.personas`, festivos de `efectivo` y de `turnos`, rotaciones y cambios de turno de `turnos._del_ambito`,
  externos de `disponibilidad.ventanas`) cargan una vez lo de todo el ámbito y filtran en memoria. Lo que cae fuera se
  lee como siempre: el ámbito ahorra consultas, nunca cambia el resultado.
- **Una consulta de ausencias para la bandeja** (`consultas._pendientes`): las de las solicitudes y las pendientes, cada
  una con «tiene alguna solicitud `leave`» (`EXISTS` con la empresa explícita); y **otra** (`consultas._preparar_ambito`)
  con las que cuentan para los saldos de esas personas en el rango y las de todos que solapan con alguna petición, con
  su persona (`joinedload`) y sin precargar los requisitos documentales del tipo (`selectin` que no se usa: queda en
  `lazyload`). Antes, una consulta de solapes y otra de compañeros por fila.
- **Saldos de varias personas** (`saldos.precargar_personas`): ausencias, movimientos y fichas de vacaciones de todas en
  una consulta cada una; la media diaria de cada persona y periodo por separado (`_media_de_una_persona`: en lote
  calculaba el año de todas para cada periodo). Si un periodo cae fuera del rango precargado, se lee aparte.
- **Explicación y plazas en lote** (`politicas.servicio.ultimas_evaluaciones`, con el mismo permiso que
  `explicaciones`; `cupos.reservas_de_varias`).
- **Motor de aprobaciones**: `get_pending_for_user(db, usuario, "leave")` filtra el tipo en la consulta (antes leía
  las 1 108 solicitudes pendientes de la demo ×10, con decisiones y pasos, para quedarse con 141).
- **Horario efectivo** (para todos sus usuarios): las asignaciones de jornada que aplican a la persona se filtran una
  vez por persona y la mejor de las permanentes se calcula una vez (antes, `_aplica` 110 000 veces por bandeja); los
  tramos de cada jornada y día de la semana, una vez; jornadas y asignaciones en una consulta (antes tres, con el
  `selectin`); los grupos aprobadores solo si alguna asignación es por grupo. La media diaria reutiliza las horas de
  los días con los mismos tramos.
- **Descartado**: la caché común de la media diaria no ayuda a la medida en frío (la que cuenta: la primera persona que
  abre la pantalla) y añade invalidación por cinco tablas; la paginación cambiaría lo que ve quien aprueba (la bandeja
  se ordena entera por fecha). No hace falta índice nuevo: las consultas que quedan van por índice (la más lenta, las
  ausencias de la bandeja, 13 ms de base).
- Queda: el tiempo depende de la carga de la máquina (en la misma sesión, 154-306 ms con el mismo código); la parte
  fija es el motor de aprobaciones (las 141 solicitudes `leave` pendientes con su rama, ~40 ms) y el horario de un año
  de cada persona para su media diaria (~30-40 ms).

### Resumen mensual de imputaciones: panel y lista de proyectos (PENDIENTE 79, pieza 2, 13/14-12-2026)

Las tres peticiones que crecían con los años (arriba, «No escalan con los años», 1 y 2) leen ahora los meses cerrados
de un resumen mensual y suman en vivo solo el mes en curso. Medido con la API real (rol con RLS, sin caché común,
`VIGIA_BUCLE_ACTIVO=0`, base propia), 1 de calentamiento + 4-6; ms = rango de las calientes, consultas = las de la
petición entera (incluidas las ~13 de autenticación y contexto que toda petición hace).

| Petición | ×1 antes | ×1 después | ×10 antes | ×10 después |
|---|---:|---:|---:|---:|
| `GET /dashboard/kpis` | 549 ms / 41 | 355-409 ms / 29 | 4 191 ms / 41 | 262-307 ms / 29 |
| `GET /dashboard/projects-health` | 417 ms / 39 | 253-311 ms / 29 | 2 923 ms / 39 | 207-272 ms / 29 |
| `GET /projects?page_size=200` | 188 ms / 16 | 141-190 ms / 17 | 1 494 ms / 16 | 144-165 ms / 17 |

×10 = 3 293 220 imputaciones y 1 611 780 tipos de cambio (base de 4,4 GB). La primera petición tras arrancar hace 2
consultas más (31). **JSON**: a ×10, las tres respuestas comparadas campo a campo con las de antes del cambio (mismo
día): 0 diferencias. A ×1, con `RESUMEN_IMPUTACIONES_ACTIVO=0` (en vivo) frente a `1` el mismo día: 0 diferencias.
`kpis` a ×1 sigue algo por encima de 300 ms en este equipo (cargado con otras pruebas): no es volumen (a ×10 da lo
mismo o menos); el resto es Python de la petición y la parte en vivo del mes.

Qué se hizo:

- **Tablas** (migración `371_resumen_mensual_de_imputaciones`): `resumen_imputaciones_mes` (empresa, proyecto, persona,
  tarea y mes: horas, coste en la moneda de la empresa y nº de imputaciones, también de las inactivas para la lista), `resumen_imputaciones_total` (el acumulado de todos
  los meses cerrados por proyecto, persona y tarea: lo que se lee, unas 16 000 filas a ×10 en lugar de 400 000) y
  `resumen_imputaciones_estado` (la **frontera** de cada empresa: el primer mes que no está en el resumen). Índice
  `ix_imputaciones_proyecto_fecha (project_id, date)` para la parte en vivo (43 → 3 ms).
- **Lectura** (`app/services/resumen_de_imputaciones.py`): acumulado + imputaciones desde la frontera, en la misma
  consulta. La frontera se lee una vez por petición y se pasa como **valor**, no como subconsulta: con subconsulta
  PostgreSQL no estima las filas del mes y elegía planes de 375 ms (con valor, 20 ms).
- **Mantenimiento**: (1) al guardar (`app/db/resumen_de_imputaciones.py`, `after_flush`): una imputación de un mes
  cerrado rehace su mes y el acumulado de su proyecto y persona; las del mes en curso no cuestan nada. (2) Tarea `resumen_imputaciones_actualizar` del worker (02:45):
  avanza la frontera hasta el mes en curso (a ×10: 2,8 s si está al día). (3)
  `python -m app.services.resumen_de_imputaciones actualizar|reconstruir [--empresa ID]`: `setup` lo lanza tras sembrar
  la demo y el servicio `migrate` tras migrar (si falla, avisa y sigue); `reconstruir` rehace todo (×10: ~40 s;
  ×1: 7 s).
- **Comprobación** (15-12-2026): antes de fiarse de la frontera guardada, `actualizar` compara en SQL las imputaciones
  anteriores a ella con los meses y con el acumulado (`descuadre`: número, horas y coste); si no cuadra, rehace la
  empresa entera y lo deja en el log. La demo creaba fronteras inventadas (relleno genérico; tablas ahora en `EXENTAS`).
- **Tipo del coste** (migración `375_dinero_exacto_en_el_resumen_de_imputaciones`, 14-12-2026): `coste` y
  `coste_convertido` en `NUMERIC(18, 6)` (`Rate`), no `Float`. No `NUMERIC(18, 2)`: medido con el volcado de la demo
  (×1, 366 proyectos de la empresa principal), con 2 decimales 15 proyectos quedaban hasta 0,03 € lejos de la cifra en
  vivo (cada fila del resumen redondeaba); con 6, 0 diferencias en coste, lista y equipo. La 375 vacía las tres tablas
  y cambia el tipo con ellas vacías (sin reescribir filas); `actualizar` las rehace (×1: 9-15 s).
- **Tipos de cambio** (`TablaDeTipos(desde=...)`): con resumen solo hace falta convertir desde la frontera, así que se
  cargan los tipos desde ahí más el último anterior de cada par (`LATERAL ... LIMIT 1` por par en PostgreSQL), no la
  serie entera (1,6 M filas a ×10); si luego se pide una fecha anterior, la tabla se amplía sola.
- **Sin conversión de moneda** (PENDIENTE 172, migración `387_resumen_de_imputaciones_sin_conversion`, 25-12-2026): el
  coste se guarda ya en la moneda de la empresa y aquí se convertía otra vez por la moneda de la persona o del proyecto. Se
  quitan `coste_convertido`, `convertido`, `moneda_origen` y `moneda_destino`, y los tipos de cambio ya no tocan el resumen.
- **Menos consultas**: los KPIs (personas, sobrecargadas, horas de la semana, tareas abiertas/bloqueadas/vencidas y
  eficiencia) en una sola consulta; tareas, tareas hechas y alertas de la salud en una; los gastos conciliados con ALM
  como subconsulta de los gastos; el coste de ALM del margen sin buscar cliente, departamento ni centro de coste
  (`alm_costes.lineas(solo_importes=True)`), que no cambian el importe.
- Interruptor `RESUMEN_IMPUTACIONES_ACTIVO` (False = todo en vivo, como antes). Tests:
  `tests/test_resumen_de_imputaciones.py` (en vivo = resumen, también tras tocar un mes cerrado;
  reconstruir idempotente; la orden de setup dos veces).

Lo que **sigue creciendo** con los años en estas peticiones (no multiplicado por la prueba de volumen): gastos,
subcontrata y estados de proveedor (`costes_de_proyecto.partidas_externas`) se leen de toda la historia; con 20 años de
gastos reales harán falta su propio resumen (pieza «gasto por partida» de la propuesta).

### Particionado por tiempo de las tablas de solo añadir (PENDIENTE 79, pieza 3, 14-12-2026)

Medido en una base propia (`b73pg`, PostgreSQL 16) con la demo de 10 años tal cual (×1) y multiplicada (×10:
`scripts/datos_de_volumen.py` multiplica imputaciones, hojas, avisos, auditoría y tipos de cambio; `security_events` y
`ai_usage_logs` se multiplicaron aparte con el mismo método, 9 copias con fechas desplazadas e id `md5`). Filas/mes =
filas entre el rango de fechas de la tabla ×1.

| Tabla | ×1 | ×10 | Filas/mes | Decisión y por qué |
|---|---:|---:|---:|---|
| `security_events` | 20 128 · 11 MB | 201 280 · 115 MB | 559 | **Particionar (anual).** Solo añadir, sin claves ajenas hacia ella, sin más clave única que la primaria, retención por `occurred_at` (tipo `security_events`) y crece con personas × accesos sin techo. El SOC lee por ventana de fecha (poda). |
| `ai_usage_logs` | 9 326 · 3,6 MB | 93 260 · 32 MB | 259 | **Particionar (anual).** Igual: solo añadir, retención por `created_at` (tipo `ai_usage_logs`), crece con el uso de la IA. |
| `audit_logs` | 677 · 0,9 MB | 6 770 · 9,8 MB | (sembrada en un día) | **No.** No tiene retención (es la evidencia; `retencion.py` la excluye a propósito), así que lo que da el particionado —borrar años enteros— no aplica. La cabeza de la cadena se busca por `(organization_id, seq)` en **cada escritura** y no se puede podar por fecha: medido con una copia particionada en 23 particiones anuales, 0,03-0,05 ms → 0,20-0,35 ms de ejecución y 0,05-0,10 → 1,2-1,5 ms de planificación por escritura. Y el disparador que niega `TRUNCATE` es de sentencia: no se hereda a las particiones (habría que ponerlo en cada una). La verificación ya es incremental (punto de control, PENDIENTE 71). |
| `notifications` | 32 074 · 19 MB | 320 740 · 174 MB | 152 | **No.** La clave única de deduplicación `(organization_id, canal, clave_unica)` tendría que llevar la fecha (PostgreSQL lo exige) y dejaría duplicar avisos; la bandeja lee por persona y no leídos, sin fecha (recorrería todas las particiones); las filas cambian (leído, resuelto). Lo que toca es la pieza 4 (índices parciales de no leídos). |
| `email_logs` | 3 464 · 2 MB | igual | 29 | **No.** Volumen mínimo, y 494 filas (14 %) sin `created_at`: particionar obligaría a inventarles fecha (cambiar datos). |
| `ml_prediction_logs` | 914 · 0,8 MB | igual | 8 | **No.** Volumen mínimo, sin tipo de retención; la consulta es «la última de cada proyecto» (no poda). |
| `exchange_rates` | 161 178 · 37 MB | 1 611 780 · 464 MB | 1 337 | **No.** Es la mayor, pero el último tipo ≤ fecha de un par tarda 0,11 ms y un año de un par 1,8 ms a ×10 con el índice cubriente (`ix_tipos_de_cambio_par_fecha`); «el último anterior» no poda por fecha y no hay retención (dato financiero que se conserva). No crece con el tamaño del cliente (es por par y día). |
| Instantáneas (`resource_utilization_snapshots` 50 038 · 14 MB; `burnout_risk_snapshots` 16 795 · 5 MB; `client_health_snapshots` 8 622; `sd_itsm_metric_snapshots` 3 652; `task_state_snapshots` 3 000; `sw_risk_snapshots` 2 706; `evm_snapshots` y `project_health_snapshots` 2 630; `security_metric_snapshots` 2 073; `sw_config_snapshots` 1 545; `sd_ai_drift_snapshots` 471; `document_collab_snapshots` y `sd_ticket_hold_snapshots` 10) | ≤ 14 MB | igual | ≤ 708 | **No.** Ninguna pasa de 50 000 filas en 10 años y casi ninguna tiene retención; se leen por persona/semana o por elemento. Se revisa si la prueba de volumen las ve crecer. |

**Cómo queda** (`app/db/particiones.py`, migración `372_particionado_por_tiempo`): `PARTITION BY RANGE` por la fecha
que cuenta para la retención; clave primaria `(id, fecha)` (el ORM sigue identificando por `id`); la tabla de antes
enganchada con `ATTACH` como `<tabla>_historico` `(MINVALUE) TO (inicio del periodo siguiente)` (no copia filas;
PostgreSQL reutiliza sus índices y claves ajenas); una partición por periodo (`PARTICIONES_PERIODO`, anual por lo
medido) con `PARTICIONES_ANTELACION` periodos creados de antemano (la migración, cada `alembic upgrade` y la pasada
diaria de retención); partición por defecto (lo que caiga ahí se mueve a la suya al crearla). Sin extensiones (no hay
`pg_partman` en la imagen).

**RLS**: la política de la madre (la pone `app/db/rls.py` como a todas) se copia a cada partición; leer una partición
directamente tampoco se salta el aislamiento. Probado con el rol de aplicación (`volumen_app`, sin superusuario ni
BYPASSRLS): con la empresa propia, 201 285 eventos en la madre y 201 280 en la histórica; con otra empresa, 0 y 0
(igual en `ai_usage_logs`); `DETACH` con ese rol, denegado («must be owner»). API real (uvicorn, ese rol): un login
fallido y uno bueno escriben 2 eventos por la madre (caen en la histórica); `GET /security-observability/soc/events`
200 (96 ms), `/soc/overview` 200, `/ai-providers/stats` 200 con 93 260 llamadas por módulo (todas las de la empresa).

**Retención por particiones**: cada noche (`app.worker.aplicar_retencion`, antes de la pasada fila a fila) se separa y
borra una partición entera solo si la retención fila a fila borraría **todas** sus filas (empresa con política activa
del tipo, fecha anterior a su corte, sin bloqueo legal que la retenga), con `legal_holds` bloqueada en modo `SHARE`
durante la comprobación y el `DROP`. Solo se miran las particiones que acaban antes del corte más generoso de las
políticas activas (no se recorre cada noche una partición que no puede vencer) y nunca la vacía ni la de por defecto.
Probado (en una transacción deshecha al final, ahora = 2031): sin políticas, nada; con política de 365 días y un
bloqueo legal sobre una persona con eventos en la histórica, nada; sin el bloqueo, se borran la histórica (201 280) y
2027 (3), con una entrada `RETENTION_PARTITION_DROP` encadenada por partición y empresa; `ai_usage_logs` intacta.

**Migración a ×10** (201 285 + 93 260 filas; cuerpo de la migración, sin el arranque de Alembic ni la RLS de las
más de 600 tablas, que suman unos 7 s): subida 0,32-0,37 s + 0,16-0,23 s; bajada 0,42-0,51 s + 0,24-0,29 s. Dos
idas y vueltas (una con filas en 2027 y en la partición por defecto, que la bajada devuelve a la tabla y la subida
recoloca) con **recuento y suma de comprobación idénticos** (`security_events` 201 285 ·
115967859596148098729943; `ai_usage_logs` 93 260 · 53458106228132805720540). `scripts/paridad_postgres.py` sobre la
base migrada: 0 diferencias reales (las particiones quedan fuera de la comparación; la madre coincide con el modelo).

### Particionado de audit_logs, notifications e imputations (PENDIENTE 148, 22-12-2026)

La auditoría completa del 22-12-2026 pidió particionar también las tres tablas que la tabla de arriba dejó fuera. Cada
motivo del «no» del 14-12-2026 tiene ahora respuesta (migración `386_particionar_tablas_grandes`, `app/db/particiones.py`):

| Motivo del «no» (14-12-2026) | Ahora |
|---|---|
| `audit_logs`: la cabeza de la cadena se busca por `(organization_id, seq)` en cada escritura y no poda por fecha (0,20-0,35 ms + 1,2-1,5 ms de planificación con 23 particiones) | La cabeza vive en `audit_log_chain_heads` (una fila por cadena, la mantiene un disparador en la misma transacción y con el mismo candado). Medido con 1 M de filas y 13 particiones: **0,07 ms + 0,03 ms** (antes de particionar 0,16 + 0,05; recorriendo las particiones 0,8 + 0,31). |
| `audit_logs`: `ux_audit_logs_cadena` es único sin la fecha | El mismo disparador niega un `seq` que no sea mayor que la cabeza: más fuerte que el índice (tampoco admite huecos hacia atrás). |
| `audit_logs`: el `TRUNCATE` de sentencia no se hereda | Se pone en cada partición al crearla (`auditoria_inmutable.proteger_particion`), con DELETE/TRUNCATE revocados al rol de la aplicación. |
| `audit_logs`: sin retención | Sigue sin ella: sus particiones solo se crean. Lo que se gana es mantenimiento acotado (vacío, índices, reindexado por partición) y poda en las lecturas por fecha. |
| `notifications`: la clave única de deduplicación tendría que llevar la fecha | Disparador con candado por clave que da el mismo `unique_violation` (con el nombre de la restricción) y un índice normal para buscarla. |
| `notifications`: la bandeja lee sin fecha | El índice parcial de no leídos (373) está en cada partición y es diminuto en las viejas: contar los no leídos de una persona, 5,7 ms → 6,8 ms (mismo orden; el coste son las 30 000 filas sin leer sintéticas, no las particiones). Retención por años enteros. |
| `imputations` (no estaba en la tabla): dos claves ajenas apuntan a ella | Disparadores con la misma semántica (`FOR KEY SHARE`, `ON DELETE SET NULL`; el cambio de fecha mueve la fila y no cuenta como borrado). |

**Anual, no mensual** (medido, 1 M de imputaciones de 2016 a 2027 → 14 particiones, caché caliente): buscar por `id`
(`db.get`, sin fecha) 0,16-0,34 ms de planificación + 0,11 ms → 1,1-1,35 ms + 0,31-0,35 ms; con mensual serían 12
veces más particiones que mirar. Lo que lleva fecha gana: un proyecto en un mes 0,16 + 3,7 ms → 0,31 + 1,4 ms.

**Migración**: copia por periodos (un `INSERT ... SELECT` por partición), recuento y `sum(hashtext(id))` comprobados
antes de borrar la vieja, en la misma transacción. Medido en PostgreSQL 16 (Docker, configuración por defecto) con
datos sintéticos (1 000 001 auditoría, 300 000 avisos, 1 000 000 imputaciones): subida 45 s y 59 s en dos pasadas
(auditoría 14,7/25,2 s, avisos 8,1/11,8 s, imputaciones 22,4/21,9 s), bajada 33 s y 42 s (13,5/17,0 + 5,4/7,0 + 13,7/17,5 s). Ida, vuelta,
ida y vuelta con recuento, suma de `id`, suma de `seq`, `md5` de las huellas, fechas y horas **idénticos**. Las escrituras
quedan bloqueadas mientras dura: ventana de mantenimiento (docs/DESPLIEGUE.md §B.2).

### Migraciones seguras con volumen y mantenimiento de la base (PENDIENTE 79, piezas 6 y 7, 14-12-2026)

Medido en una base propia (`c74pg`, PostgreSQL 16 `pgvector/pgvector:pg16`, mismos parámetros que la prueba de volumen)
con la demo de 10 años restaurada **en la 340** y multiplicada ×10 **antes** de migrar (3 293 220 imputaciones,
1 611 780 tipos de cambio, 524 960 hojas, 320 740 avisos; base de 2,9 GB), con una copia plantilla para repetir.

**`alembic upgrade` de la 340 a la cabeza a ×10** (revisión a revisión, con el `lock_timeout` de `scripts/migrar.py`;
0 reintentos). Pasada 1: base recién multiplicada (caché fría), 340 → 374. Pasada 2: la misma base rehecha desde la
plantilla, `upgrade heads` (340 → 373 y 374, que cuelgan las dos de la 372):

| Revisión | Pasada 1 | Pasada 2 | Qué cuesta |
|---|---:|---:|---|
| arranque de Alembic (importar modelos, conexión) | 14,1 s | 7,3 s | fijo |
| 360 `indices_de_rendimiento_demo_10_anos` | 63,5 s | 26,4 s | índices `CONCURRENTLY` sobre `imputations`, `exchange_rates`…: **no bloquean** escrituras |
| 361 `indices_de_rendimiento` | 0,3 s | 0,2 s | índices sin `CONCURRENTLY` (congelada en el vigilante): tablas pequeñas |
| 370 `indices_bandejas_y_pendientes` | 0,7 s | 0,3 s | ídem |
| 371 `resumen_mensual_de_imputaciones` | 10,6 s | 5,7 s | índice `CONCURRENTLY` `(project_id, date)` de `imputations` |
| 372 `particionado_por_tiempo` | 1,9 s | 1,2 s | bloquea `security_events` y `ai_usage_logs` (la demo no las multiplica) |
| 374 `autovacuum_de_tablas_grandes` | 6,0 s con RLS y particiones de `env.py` | 0,04 s | catálogo (`SHARE UPDATE EXCLUSIVE`, no para nada) |
| 373 `indices_parciales_de_lo_activo` (otro agente) | — | 5,7 s con RLS y particiones | |
| **Total** | **96,9 s** | **46,8 s** | con bloqueo que pare escrituras: ~2-3 s (361, 370, 372) |

La cifra que más pesa es la de los índices concurrentes: crecen con las filas (entre 8 y 20 s por millón de
imputaciones según la caché) pero la aplicación sigue funcionando mientras tanto. Ida y vuelta de la 374 a ×10:
bajada 10-18 s y subida 15 s de orden completa (5-7 s el cuerpo con RLS y particiones), tablas con parámetros
11 → 0 → 11.

**Vigilante** (`tests/test_migraciones_seguras_con_volumen.py`, estático): índices `CONCURRENTLY` en
`autocommit_block` (salvo tabla creada en la misma migración o rama solo de SQLite), sin default volátil en columnas
nuevas (reescribe la tabla), `UPDATE`/`DELETE` con `LIMIT` sobre las tablas grandes, y ningún `lock_timeout` /
`statement_timeout` a 0 ni `lock_timeout` por encima de 60 s. Justificar con `# migracion-segura: <regla>: <motivo>`.
Las 92 migraciones anteriores que no cumplen quedan congeladas con su motivo (`CONGELADAS`); una excepción que deja de
hacer falta hace fallar el test. Límites conocidos: no sigue `sa.update()`/`table.update()` del ORM ni SQL montado
en varias variables; no sabe el tamaño real de una tabla (usa la lista `TABLAS_GRANDES`, medida en la demo).

**`lock_timeout` de las migraciones** (`scripts/migrar.py`, `MIGRATION_LOCK_TIMEOUT_MS` = 5000): se pasa con
`PGOPTIONS` a cada conexión de Alembic. Probado: con otra sesión reteniendo `imputations` 12 s y 2000 ms de límite,
la 374 falla a los 2 s, se reintenta a los 5 s y entra (1 reintento, versión 374, 11 tablas). Sin límite, la
migración se habría quedado en cola **y todas las consultas que llegaran detrás de ella también**. Ojo: el límite
también corta un `CREATE INDEX CONCURRENTLY` que espera a transacciones largas y lo deja **inválido** (probado: con
una transacción abierta y `lock_timeout` de 1 s, `c74_prueba_id` quedó con `indisvalid = false`). `migrar.py` avisa al
acabar y la tarea semanal los rehace.

**Autovacuum por tabla grande** (migración 374, `app/db/mantenimiento.py`): con 0,2 por defecto, `imputations` a ×10
esperaría ~660 000 filas muertas para limpiarse; con `AUTOVACUUM_VACUUM_SCALE_FACTOR` 0,02, ~66 000 (y ANALYZE con
0,01, ~33 000 cambios). Solo tablas normales: en PostgreSQL las particionadas no admiten estos parámetros (cada
partición es pequeña y el defecto les vale).

**ANALYZE tras cargas masivas** (`app/db/estadisticas.analizar_tablas`, desde `ANALIZAR_TRAS_CARGA_MIN_FILAS`):
además de la siembra de la demo (ya existía), la carga del histórico del BCE (`exchange_rates`, 1,6 M filas a ×10:
0,6 s) y el resumen mensual de imputaciones (sus dos tablas, tras `actualizar`/`reconstruir`: `reconstruir` a ×10
rehízo 400 685 filas en 73 s y dejó `last_analyze` puesto al acabar). La pasada nocturna del resumen (pocas filas)
no lo lanza.

**Reindexado concurrente semanal** (tarea `mantenimiento_reindexar`, domingo 04:30 por defecto, `REINDEX_*`): estima
la hinchazón de cada índice B-tree con el catálogo y `pg_stats` (sin extensiones; 3 326 índices en 0,4 s a ×10) y
rehace con `REINDEX INDEX CONCURRENTLY` los inválidos y los que pasan de 40 % y 50 MB (como mucho 10 por pasada).
Contraste con `pgstattuple` en `imputations_pkey` (ids de texto aleatorios): estimado 31 %, real 29 % (densidad de
hoja 63,6 % frente al 90 % de fillfactor). Con la deduplicación de B-tree (PostgreSQL 13+) los índices de columnas
con muchos repetidos ocupan menos de lo que calcula la fórmula: la estimación sale 0 (por lo bajo, nunca rehace de
más). Probado: índice de 84 MB con el 90 % de filas borradas → estimado 90 %, rehecho en 0,45 s a 8,5 MB; índice
inválido de un `CONCURRENTLY` cortado → rehecho y válido. En la demo ×10 recién migrada ninguno pasa del umbral.

**Alerta de crecimiento** (Ajustes → Estado del sistema, solo superadmin con empresa elegida;
`GET /settings/db-growth`): tamaño total y de las `CRECIMIENTO_TABLAS_MOSTRAR` tablas mayores (con índices y
TOAST; las particionadas suman sus particiones), con aviso si alguna pasa de `CRECIMIENTO_UMBRAL_TABLA_MB`. Nombres
traducidos (es/en/zh, `tablasDeLaBase`); las tablas sin nombre se suman en «Otras tablas», nunca el nombre técnico.
API real a ×10 con el rol de aplicación (RLS): 141-259 ms y 8 consultas en caliente (la primera petición tras
arrancar, 580 ms); un usuario normal, 403. A ×10 tras migrar avisa de `imputations` (2,7 GB > 2 GB). La tarea semanal
deja el mismo aviso en el registro. En SQLite todo esto no hace nada (el panel dice que no se mide).

### Réplica de lectura (PENDIENTE 79, pieza 8, 14-12-2026)

`DATABASE_READ_URL` opcional (`app/db/lectura.py`): las lecturas pesadas van a una réplica de PostgreSQL; sin ella,
todo a la principal como antes. La sesión de lectura es la misma `TenantSession` (filtro de empresa y RLS con la
empresa de la petición copiada), con `SET TRANSACTION READ ONLY` y corte en el flush; lo que la ruta escribe de rebote
(auditoría de la exportación de proyectos, filtro RGPD de la de recursos, recibos del motor analítico) va por la
sesión de la petición a la principal. Si la réplica no responde (`DATABASE_READ_CONNECT_TIMEOUT_S`), su pool está
lleno o su retraso pasa de `DATABASE_READ_MAX_LAG_S`, la ruta lee de la principal y deja un aviso
`contecflow.lectura`; la comprobación se guarda `DATABASE_READ_CHECK_S` por proceso. **Retraso**: 0 si no es réplica
o si ya aplicó todo lo recibido con el receptor de WAL conectado; si no, desde la última transacción aplicada (cuenta
de más tras una principal parada, nunca de menos: en caso de duda, a la principal).

**Qué rutas, medido** con `scripts/datos_de_volumen.py presupuesto` (base propia con la demo ×1, 907 MB, API real con
el rol de aplicación y RLS; Windows compartido con otros agentes: los ms varían ±30 %). Se pasan a la réplica las que
superan los 300 ms; las ligeras siguen en la principal (`analytics/query/*` 74-142 ms, `olap/pipeline-funnel` 108 ms,
`olap/utilization` 138 ms, `dashboard/productivity/team` 184 ms, `bi/export/excel` 252 ms). Vigilante de la lista:
`tests/test_replica_de_lectura_p79.py`.

| Ruta (lee en la réplica) | Antes (mediana de 2) | Sin réplica, código nuevo | Con réplica | Respuesta |
|---|---:|---:|---:|---|
| `GET /dashboard/kpis` | 3 882 ms / 31 | 5 312 / 31 | 6 624 / 34 | idéntica |
| `GET /dashboard/projects-health` | 4 079 / 31 | 5 098 / 31 | 6 233 / 34 | idéntica |
| `GET /dashboard/resource-load` | 749 / 24 | 898 / 24 | 945 / 30 | idéntica |
| `GET /dashboard/profitability` | 32 726 / 45 | 30 970 / 45 | 38 551 / 51 | idéntica |
| `GET /analytics/olap/kpis` | 9 811 / 43 | 8 594 / 42 | 11 197 / 46 | idéntica |
| `GET /analytics/olap/portfolio-health` | 1 240 / 18 | 858 / 18 | 1 532 / 20 | idéntica |
| `GET /analytics/olap/margin-evolution` | 10 672 / 88 | 11 476 / 97 | 15 974 / 97 | idéntica |
| `GET /analytics/olap/margin-evolution/breakdown` | 12 558 / 92 | 9 742 / 89 | 12 785 / 98 | idéntica |
| `GET /analytics/exports/imputations-csv` (un año) | 36 074 / 4 248 | 51 061 / 4 244 | 52 467 / 4 245 | idéntica (7 MB) |
| `GET /analytics/exports/projects-csv` | 737 / 106 | 919 / 106 | 1 554 / 108 | idéntica |
| `GET /analytics/exports/resources-csv` | 4 692 / 255 | 6 486 / 258 | 6 504 / 259 | idéntica (2,7 MB) |
| `GET /profitability/summary` | 86 038 / 1 556 (500) | 107 162 / 1 558 (500) | 64 661 / 1 559 (500) | mismo 500 |
| `GET /profitability/projects` | — | 88 428 / 1 556 (500) | 60 033 / 1 552 (500) | mismo 500 |

- **No es para ir más rápido**: es para que estas lecturas (de 1 a 100 s) no compitan con la operativa en la
  principal. Aquí la réplica está en la misma máquina y se llega a ella por un reenvío de puerto (el contenedor
  comparte la red de la principal, como en el perfil `replica`), así que cada consulta paga un salto más; en una
  réplica en otra máquina, la principal deja de hacer ese trabajo.
- **+2 a +6 consultas** por petición con réplica: `SET TRANSACTION READ ONLY` y `app.tenant` de la transacción de
  lectura (y la de la petición, que sigue abierta para la sesión y los permisos).
- **Comprobado que lee de la réplica**: durante la pasada, `pg_stat_activity` de la réplica con
  `application_name = contecflow-lectura` y el rol de aplicación, y `pg_stat_statements` de la réplica con las
  consultas de imputaciones del panel y la rentabilidad (la mayor, 15,3 s en 4 llamadas). En el registro de la API,
  ningún aviso `contecflow.lectura`. Respuestas guardadas y comparadas byte a byte (solo difieren `last_login` y la
  hora del periodo de rutas que no van a la réplica).
- **Vuelta a la principal**, con la misma base y `DATABASE_READ_MAX_LAG_S=3`: al día → lee de la réplica (puerto
  5433, `pg_is_in_recovery`, `transaction_read_only=on`, `app.tenant` = la empresa); con `pg_wal_replay_pause()` y
  una escritura en la principal → retraso 46,9 s, lee de la principal con aviso; reanudada → vuelve a la réplica con
  aviso «de nuevo en uso»; reenvío parado → «no responde (timeout expired)», a la principal. Motor analítico: a la
  réplica (`contecflow-analitica` en su `pg_stat_activity`) y, caída, a la principal con el mismo resultado.
- `profitability/summary` y `/projects` dan **500 antes y después** de este cambio, con y sin réplica:
  `evm_service._bac_de_respaldo` multiplica `float` por `Decimal` (`TypeError`) en un proyecto de la demo sin
  presupuesto. Fallo previo, fuera de esta pieza; anotado aquí para el 55. **Corregido** después (ver CHANGELOG).
- `exports/imputations-csv` hace **4 245 consultas** para un año (carga perezosa de persona, proyecto y tarea por fila):
  con réplica o sin ella; consultas en bucle, fuera de esta pieza.
  **Corregido el 14-12-2026**: `selectinload` de persona, proyecto y tarea; el número de consultas ya no depende de
  las filas (6 con 4 filas y con 52; test `tests/test_export_imputaciones_consultas.py`).
- `profitability/summary` y `/projects` hacían **1.556 consultas** (~6 por proyecto, del valor ganado). **Corregido el
  14-12-2026** con `evm_service.precargar`: número fijo (test `tests/test_rentabilidad_consultas.py`, mismas cifras).

### Caliente y frío y reglas de consulta (PENDIENTE 79, piezas 4 y 5, 14-12-2026)

Base propia (`c73pg`, PostgreSQL 16) con la demo tal cual (×1) y multiplicada (×10: `datos_de_volumen.py preparar
--factor 10`, 4,5 GB; multiplica avisos, no proyectos, tareas ni tickets), API real (uvicorn, rol con RLS, sin caché
común, `VIGIA_BUCLE_ACTIVO=0`), persona del presupuesto, 1 de calentamiento + 5; ms = mediana. «Antes» a ×1 = el código
anterior; «antes» a ×10 = `ARCHIVADO_TRAS_ANIOS=0` y la base bajada a la 372 (sin los índices). La máquina la
compartían otros agentes: a ×1 las medianas variaron hasta ±40 % entre pasadas con el mismo código.

**Qué devuelve** (lo que cambia a propósito; `ARCHIVADO_TRAS_ANIOS=3`):

| Lista | Total ×1 antes → después | Total ×10 antes → después |
|---|---:|---:|
| `GET /projects` | 366 → 244 | 366 → 244 |
| `GET /tasks` | 42 705 → 20 206 | 42 705 → 20 206 |
| `GET /sd/tickets` | 13 753 → 5 548 (la primera página, idéntica) | igual |
| `GET /enterprise/notifications` (la persona) | 91 → 26 | **910 → 26** |

Los avisos son lo que la prueba multiplica: sin archivo, la lista de la persona crece con cada año de historia; con
él, se queda en lo de los últimos N años.

**Tiempo** (ms, mediana / consultas; las consultas no cambian):

| Petición | ×1 antes | ×1 después | ×10 antes | ×10 después |
|---|---:|---:|---:|---:|
| `/projects?page=1&page_size=200` | 352 / 17 | 202 / 17 | 185 / 17 | 218 / 17 |
| `/projects?page=2&page_size=200` | 466 / 17 | 115 / 17 | 157 / 17 | 105 / 17 |
| `/tasks?page=1&page_size=500` | 560 / 25 | 410 / 25 | 408 / 25 | 350 / 25 |
| `/sd/tickets?page=1&page_size=25` | 255 / 18 | 175 / 18 | 123 / 18 | 122 / 18 |
| `/sd/tickets/my-queue` | 96 / 10 | 69 / 10 | 43 / 10 | 48 / 10 |
| `/enterprise/notifications?page_size=50` | 96 / 12 | 79 / 12 | 66 / 12 | 53 / 12 |
| `/enterprise/notifications/unread-count` | 66 / 10 | 46 / 10 | 31 / 10 | 35 / 10 |

A nivel de petición la diferencia está dentro del ruido de la máquina (salvo la segunda página de proyectos, que
ahora tiene 44 filas y no 166). Lo medible está en la base:

**Índices parciales** (migración `373_indices_parciales_de_lo_activo`, `EXPLAIN ANALYZE`, ×10, en caliente):

| Consulta | Sin índice parcial | Con él | Tamaño del índice ×1 → ×10 |
|---|---:|---:|---:|
| Avisos sin leer de una persona (la campana, en cada pantalla) | 0,33-0,40 ms (`ix_notifications_user_id`, 2,8 MB a ×10, descarta los leídos) | 0,04-0,09 ms | 176 kB → 176 kB |
| Cola de un agente (abiertos asignados; el agente con más tickets: 1 173, 4 abiertos) | 1,4-1,6 ms | 0,03-0,04 ms | 16 kB |
| Abiertas de una persona (la que más tareas tiene: 1 155, 35 abiertas) | 0,7-0,8 ms | 0,04-0,07 ms | 56 kB |

En frío (primera ejecución) 2,6 / 5,8 / 4,1 ms → 0,09 / 0,56 / 0,57 ms. El índice parcial de avisos no crece de ×1 a
×10 (el de `user_id`, ×11). Migración a ×10: subida y bajada de la 373 y la 374 juntas, 13 s cada una (con el arranque
de Alembic); 0 índices inválidos.

**Recuentos.** Los `COUNT` de las listas (`total`) se quedan exactos: el usuario los ve («N tickets», «se muestran
500 de N» en tareas) y un recuento estimado cambiaría esa cifra. Medido a ×1: `COUNT` de tareas de la empresa 10-19
ms (antes) y 14-19 ms con el filtro de archivo; de tickets 1,2-1,3 ms → 8-21 ms (deja de poder contarse solo con el
índice: tiene que mirar estado y fechas). Están lejos de pesar en la petición y, con el archivo, el número que se
cuenta deja de crecer con los años; el coste de recorrer lo archivado sí sigue creciendo (sin índice sobre la fecha
de cierre: se añadirá si la prueba de volumen multiplica tareas o tickets y el recuento pasa de unos ms). En
`/enterprise/audit-log` el total no lo enseña ninguna pantalla, pero está en el JSON: no se ha cambiado.

**Paginación por clave**: no se ha cambiado ninguna. Las pantallas de listas grandes paginan por número de página
con total (tickets, con `Pagination`) o piden una sola página (tareas, avisos, auditoría): pasar a clave cambiaría la
experiencia (saltar a la página N, el total). Con el archivo, el `OFFSET` de esas listas recorre como mucho lo de los
últimos N años.

**Tope de tamaño** (pieza 5): barrido de las rutas GET de la aplicación cargada: 176 parámetros de tamaño, 12 sin tope
(BI drilldown, `/clients?limit`, decisiones y auditoría de colaboración, `/fts/search`, registros de integraciones,
historial de predicciones, opciones de formularios dinámicos ×2, cola de revisión semántica, auditoría de ajustes,
alias `limit` de `/tasks`); ahora 0. Vigilante estático `tests/test_listas_con_tope.py` (AST de `app/api`, con la
excepción de `/portal/conocimiento/preguntas`, que pagina sin parámetro de tamaño).

### Listas con una consulta por fila (PENDIENTE 80, 15-12-2026)

Encontradas en el log de la API de la demo (aviso de «N consultas en una petición») y medidas con la base de la demo en
solo lectura, el código de antes contra el nuevo, comparando la respuesta entera:

| Cálculo | Antes | Ahora | Cómo |
|---|---:|---:|---|
| Valor ganado de la cartera (`/projects/evm/portfolio`) | 2.523 consultas, 30 s | 21, 2,2 s | `precargar` + `costes_en_bloque`; las tareas, sin sus imputaciones ni comentarios |
| Riesgo de proyectos (`/risk-scores`, alertas y BI), sin la previsión | 709, 3,7 s | 11, 1,1 s | `datos_de_riesgo` y `riesgo_de_proyecto.calcular_en_bloque` |
| Rendimiento por agente (`/sd/metrics/agent-performance`) | 196, 1,3 s | 1, 19 ms | una consulta con las columnas que se usan |
| Bandeja de procesos (`/bpmn-instances/inbox`, 162 pasos) | 103, 0,7 s | 7, 0,15 s | `_Grafos.precargar` |
| Evolución del margen (12 meses, 55.000 imputaciones) | 78, 8,3 s | 22, 2,9 s | `alm_costes.Recursos` una vez para todos los meses; tarifa por perfil y día, no por imputación |

Tiempos en la máquina de desarrollo con la API fuera de Docker: valen para comparar entre sí, no como objetivo. Las
respuestas son idénticas, salvo el valor ganado de un proyecto: la lista usa el resumen de imputaciones, que en esa base
estaba incompleto (ver «Comprobación» arriba). Pruebas: `tests/test_listas_sin_consultas_por_fila.py` y
`test_la_evolucion_no_crece_con_el_numero_de_meses`.

**Margen e ingreso sin recorrer imputaciones (16-12-2026).** `cifras_por_tramo` traía a Python cada imputación. Ahora la
base suma por proyecto, persona, facturable y mes, y baja a día solo donde el valor depende de él: el ingreso de
los proyectos en otra moneda y los meses en los que una tarifa empieza o acaba a mitad (`TarifasPrecargadas.meses_partidos`). Comparado con el código
anterior sobre la base de la demo (342 proyectos, 328.000 imputaciones): ninguna cifra difiere en más de 0,005.

| Cálculo | Antes | Ahora |
|---|---:|---:|
| Toda la historia | 15,5 s | 5,4 s |
| 12 meses, por mes | 2,6 s | 1,1 s |
| `/analytics/olap/kpis` | 3,9-6,0 s | 1,1-2,7 s |
| `/analytics/olap/margin-evolution` (y su desglose) | 2,3-4,3 s | 0,7-0,8 s |

El primer cálculo sigue por encima de 300 ms; las visitas siguientes salen de la caché del panel (`PANEL_CACHE_TTL_S`),
igual que el valor ganado de la cartera. Prueba: `test_sumar_por_mes_da_lo_mismo_que_dia_a_dia`.

### Caché hasta que cambie (PENDIENTE 87, 17-12-2026)

Los paneles guardaban su respuesta 60 s y la tiraban aunque nada hubiera cambiado: casi cada apertura pagaba el cálculo.
`app/core/cache_hasta_que_cambie.py` (lo usa `con_cache_del_panel`, así que vale para todos):

- **Lo que lee, se apunta solo.** Mientras se calcula, un enganche del motor de SQLAlchemy recoge las tablas de cada
  sentencia (ORM, SQL a mano y cargas perezosas). No hay lista que mantener.
- **Lo que se escribe, deja marca.** Al confirmar, cada transacción guarda en Redis la hora de sus tablas en
  `cf:cambios:<empresa>` (la empresa de la sesión; sin empresa cuenta para todas). Lo deshecho no deja marca, ni el
  `last_login` de quien entra.
- **Cuándo vale.** `PANEL_CACHE_TTL_S` (60 s) sin mirar nada. Después, hasta `PANEL_CACHE_SIN_CAMBIOS_S` (1 h) si ninguna de
  sus tablas tiene marca posterior al inicio del cálculo menos 10 s de margen. Nunca se ve algo más viejo que antes.
- **Sin Redis** un proceso no vería las marcas de otro: se queda en los 60 s.
- Un cambio hecho con SQL fuera de la aplicación no deja marca: se ve como mucho en una hora.

| Ruta (demo de 10 años) | Calculada antes | Calculada ahora | Guardada y sin cambios |
|---|---:|---:|---:|
| `/budgets?year=2026` | 1,33 s | 1,1–1,3 s | 80–90 ms |
| `/budgets/summary` | 1,43 s | 1,1–1,3 s | 50–80 ms |
| `/budgets` (todos los años) | 7,4 s | 6,2 s | igual que las demás |
| `/profitability/summary` (90 días) | 0,86 s | 0,72 s | 135–165 ms |
| `/analytics/olap/margin-evolution` (12 meses) | 0,70 s | 0,59–0,77 s | 55–70 ms |
| `/projects/evm/portfolio` | 0,53 s | 0,49 s | 60–80 ms |
| `/dashboard/kpis`, `/dashboard/projects-health` | 0,4–0,6 s | igual | 55–85 ms |
| `/resource-forecast/weeks` | 0,87 s | igual | 170–190 ms |
| `/resource-forecast/summary` | 0,60 s | 0,56 s | 65–80 ms |
| `/internal-clients/overview` | 0,38 s | 0,43 s | 50 ms |
| `/alm/integracion/peticiones` | 1,7 s | 80–120 ms (por páginas) | no se guarda |

**Lo que no baja de 300 ms**: el primer cálculo tras un cambio (entre 0,4 y 1,3 s). La base gasta unos 0,24 s; el resto es
Python repartido en muchos pasos pequeños, sin ninguno que quitar. El Gantt de la pantalla (su ventana de fechas) va en
270–400 ms y los partes del equipo ya iban por páginas.

En el mismo punto, el resumen mensual guarda `horas_facturables` y `horas_sin_tarifa` (migración 376): el margen ya no
vuelve a sumar lo no facturable y los presupuestos leen de él los meses cerrados (`imputaciones_de_presupuestos.py`). En vivo
quedan el mes en curso, los meses que un presupuesto empieza a medias y los presupuestos en otra moneda. Respuestas comparadas
enteras antes y después: las mismas cifras. Prueba: `tests/test_rendimiento_87.py`.

### Barrido de todas las lecturas (PENDIENTE 89, 17-12-2026)

Se llamó a las 756 rutas de lectura que no piden un registro concreto, con la demo de 10 años y sin la caché del panel:
128 pasaban de 300 ms. Para cada arreglo se guardó la respuesta anterior y se comparó entera con la nueva. «Antes» es la
medida de esa comparación; valen para comparar entre sí (API fuera de Docker, máquina compartida).

| Ruta | Antes | Ahora |
|---|---:|---:|
| `/certificaciones/evidencias` | 61,8 s, 2.790 consultas | 0,49 s, 11 |
| `/alm/uso/recuperaciones/simulacion` | 21,3 s, 4.485 | 0,52 s, 16 |
| `/bookings/conflicts` | 16,2 s, 2.100 | 0,38 s, 19 |
| `/cmdb/software/risk/controls` | 13,2 s, 3.127 | 0,31 s, 13 |
| `/sd/predictive/stats` | 12,1 s, 2.217 | 0,68 s, 33 |
| `/auditorias/hallazgos` | 9,6 s, 1.750 | 0,36 s, 10 |
| `/cmdb/software/exceptions` | 9,1 s, 2.460 | 0,44 s, 12 |
| `/sd/releases` | 5,9 s, 998 | 0,34 s, 8 |
| `/auditorias/acciones` | 5,5 s, 897 | 0,18 s, 6 |
| `/auditorias` | 5,1 s, 803 | 0,33 s, 8 |
| `/demand/requests` | 2,6 s, 367 | 0,44 s, 9 |
| `/auditorias/escalados` | 1,4 s, 193 | 0,15 s, 7 |
| `/overtime/budgets` | 1,3 s, 195 | 0,15 s, 17 |
| `/security/users` | 1,1 s, 281 | 0,28 s, 8 |
| `/expenses` | 0,73 s, 109 | 0,22 s, 7 |

**Cómo.** Las listas cargan de una vez lo que nombra cada fila (`app/db/precarga.py`) o sus columnas sueltas, y el
serializador no cambia. Los cálculos de horario guardan las horas netas y la resta de tramos ya hechas
(`horario/efectivo.py`, `horario/tramos.py`).

**Lo que cambia en la respuesta:**

- `/bookings/conflicts` sin fechas cuenta desde hoy; con `start_date` se ve el pasado. Además, el cálculo anterior
  perdía los conflictos de las personas con reservas de más de 1.100 días (tope de `horarios`): comparado desde el año
  2000 salen todos los de antes y los que faltaban.
- `/sd/releases` tiene un orden fijo cuando dos versiones coinciden en fecha.
- La previsión por Prophet de BI ajusta con L-BFGS y un límite de 10 s (`AJUSTE_DE_PROPHET`). El método que Prophet usa
  por defecto con series cortas tardaba de 30 a 40 s y calcaba la historia. La previsión cambia: con la serie de la
  demo, de 2,04 a 2,10 millones el primer mes. Solo afecta a las instalaciones con `requirements-ml.txt`.

**Paneles que se recargaban solos.** Los indicadores del catálogo se consultan con `POST …/consultar`, y
`refrescoTrasEscritura.ts` lo tomaba por una escritura: refrescaba la pantalla, que volvía a consultar. El freno solo
cortaba el bucle si el servidor contestaba en menos de 1,5 s. Ahora cuenta cuándo salió la petición, no cuándo llegó la
respuesta, y las lecturas con POST están declaradas en `SIN_REFRESCO`. En el navegador, con la copia de 10 años:

| Pantalla | Antes | Ahora |
|---|---:|---:|
| `/finance-dashboard` | más de 60 s (no paraba; 18 vueltas en un minuto) | 2,8 s |
| `/team-dashboard` | 61 s (bajaba todas las ausencias, más de 20 páginas de 200) | 5,2 s |
| `/evm` | 22 s | 4,7 s |

El servidor de desarrollo (Vite) y la primera carga pesan en esas cifras. `/evm` y los paneles de márgenes necesitan el
resumen de imputaciones construido: `setup` lo hace tras la demo y `scripts/e2e.py --historia` también desde ahora. El
panel financiero pide además los totales de facturas al servidor en vez de bajar todas las facturas.

**Peticiones de licencias y equipos** (`/alm/integracion/peticiones`). La primera apertura daba de alta las peticiones que
faltaban, ticket a ticket: 323 s y 31.569 consultas con 5.261 peticiones, y un 409 a quien entraba a la vez. Ahora van en
lotes: 10,7 s y 22 consultas esa única vez, y 1,7 s y 7 consultas después. Devuelve la lista entera: paginarla va en el 87.

**Siguen por encima de 300 ms.** Son cálculos, no consultas repetidas: cumplimiento (`/governance/compliance/controls/status`,
2,8 s y 161 consultas, un informe de todos los controles), el plan de riesgo de software (2,2 s), los saldos y horarios
de ausencias de toda la empresa (1–3 s, 0,8–2,5 MB de respuesta), el mapa de ocupación (1,1 s) y los indicadores de BI
(0,4–1,1 s).

Prueba: `tests/test_rendimiento_89_servicios.py` (el número de consultas no crece con las filas y cada fila dice lo
mismo que antes).

**Finanzas y planificación.** Mejor pasada, con la máquina tranquila:

| Ruta | Antes | Ahora |
|---|---:|---:|
| `/budgets` sin año (514 presupuestos) | 30,5 s, 296 consultas | 9,3 s, 37 |
| `/profitability/summary` | 6,7 s, 38 | 1,5 s, 34 |
| `/profitability/projects` | 6,8 s, 41 | 1,3 s, 34 |
| `/dashboard/profitability` | 4,9 s, 31 | 0,9 s, 31 |
| `/sd/cmdb/discovery/reconciliation-candidates` | 4,8 s, 7 | 0,23 s, 7 |
| `/resource-forecast/weeks` | 3,1 s, 28 | 1,1 s, 23 |
| `/timesheets/team` (2 MB de respuesta) | 3,0 s, 10 | 0,77 s, 10 |
| `/resource-forecast/utilization-trend` | 2,4 s, 24 | 0,63 s, 24 |
| `/settings/almacen` | 2,2 s, 16 | 0,27 s, 16 |
| `/projects/evm/portfolio` | 1,4 s, 28 | 0,54 s, 28 |
| `/resource-forecast/summary` | 1,3 s, 23 | 0,51 s, 23 |
| `/planning/gantt` (2 MB de respuesta) | 1,2 s, 11 | 0,72 s, 11 |

Las imputaciones las suma la base (`app/services/imputaciones_sumadas.py`). En 18 de 295 proyectos el ingreso y el margen
varían un céntimo: son empates exactos de medio céntimo, que ya dependían del orden de la suma. Almacenamiento puede
enseñar «midiendo» la primera vez en lugar de hacer esperar. Lo que falta para bajar de 300 ms pide guardar resúmenes
(horas facturables por mes y real mensual de cada presupuesto) y va en el PENDIENTE 87.
Prueba: `tests/test_rendimiento_89_finanzas.py`.

### Listas por páginas, cifras agregadas y contadores en vivo (PENDIENTE 138, 139 y 154, 22-12-2026)

**Cómo se ha medido:** contando peticiones, filas y consultas en el código con las cifras ya medidas en la demo de este
documento (366 proyectos de la empresa principal; `/projects?page_size=200` = 17 consultas; `/tasks?page_size=500` =
25 consultas y 1 702 kB sin comprimir). **No se han medido tiempos** de las rutas nuevas: queda para la pasada del 62.

| Qué | Antes | Ahora |
|---|---|---|
| Abrir `/projects` | 2 peticiones de 200 (366 filas enriquecidas, ~34 consultas) y cifras contadas en el navegador | 1 de 50 (17 consultas, ~¼ del JSON) + `/projects/summary` (3 consultas propias: recuento por estado y riesgo, proyectos con presupuesto e imputaciones agrupadas) |
| Selectores de proyecto (`useListaDeProyectos`, `ProjectSelect`, 7 pantallas) | 2 peticiones × 17 consultas, con coste, avance y equipo de cada proyecto | 1 petición a `/projects/opciones`: 2 consultas (recuento y lista con su responsable), 13 columnas por fila sin enriquecer |
| Vista «Lista» de `/tasks` | 1 petición de 500 (25 consultas, ~1,7 MB sin comprimir) ordenada en el navegador | 1 de 50 (~1/10 del JSON; mismas consultas fijas) + `/tasks/summary` (2 consultas); el resto, al bajar |
| Números de las columnas del tablero | los de las ≤ 500 cargadas | los reales (`/tasks/summary`, `count` agrupado) |
| Orden de `GET /tasks` | sin `ORDER BY` (páginas inestables) | `ORDER BY` pedido + id; el total se cuenta sin ordenar |
| Personas y saldos (Ausencias) | saldos de hasta 500 personas por apertura | los de una página de 50 (+1 consulta de recuento) |
| Contadores por pestaña con el WebSocket abierto | 5 peticiones/min (4 contadores + chat) | 0; una petición por contador cuando cambia de verdad |
| Ídem con el WebSocket caído | 5/min | 2,5/min (`POLL_CONTADORES_RESPALDO_MS` = 2 min) |

Coste en el servidor del aviso en vivo: el oyente `after_flush` recorre los objetos de cada escritura (como el del
cronómetro) y solo consulta la base cuando cambia una aprobación (paso, aprobadores y delegados: 2-3 consultas) o una
alerta de empresa (personas con alertas: 1 consulta). Un mensaje por persona y transacción.
Pruebas: `tests/test_listas_paginadas_138.py`, `tests/test_contadores_en_vivo_139.py` y los vitest
`listasPaginadas138`, `listasVirtualizadas154` y `contadoresEnVivo139`.

### Índices sin uso: revalidar con el uso real (PENDIENTE 151, 22-12-2026)

La auditoría contó 2.636 índices sin uso de 3.417, pero en una base de demostración, que no tiene el uso de producción:
retirar índices con ese dato puede romper un cierre de mes o un informe trimestral. Por eso no se retira ninguno sin el
informe de una instalación real.

- **Herramienta:** `python scripts/indices_sin_uso.py --url <postgres de producción> [--dias-minimos 30] [--csv f.csv]`.
  Solo lee (transacción de solo lectura). Lista los índices con `idx_scan = 0` que no son clave primaria, únicos, de
  exclusión, respaldo de una restricción ni de una partición, y **aparte** los que empiezan por una clave ajena (no se
  proponen: sin ellos, borrar el padre barre la tabla hija). Con menos de `--dias-minimos` de estadísticas avisa y sale
  con 2. Con réplica de lectura hay que sumar su informe.
- **Medido el 22-12-2026:** base de la demo del usuario (12,5 h de estadísticas, solo lectura): 3.417 índices, 2.607 sin
  uso, 2.013 sin contar únicos ni primarias (109 MB de 1.137 MB). Copia de la demo en la 386 (ventana 0 días, sale con
  2): 4.096 índices (las particiones suman), 462 candidatos (30 MB) y 1.963 de claves ajenas sin uso que no se proponen.
- **Proceso:** tras ≥30 días en producción (90 si hay cierres trimestrales), revisar el CSV, retirar en una migración
  con `DROP INDEX CONCURRENTLY` y `downgrade` que los recree, y quitar su `index=True` del modelo (si no, la paridad lo
  marca).
