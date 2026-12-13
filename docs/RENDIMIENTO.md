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

## Pendiente medido (fuera de la plataforma)

- `GET /approvals/requests/pending-my-action` (6,9 s, 4 612 consultas de `users`; resuelto: 0,3-0,6 s, ver CHANGELOG) y `GET /dashboard/projects-health`
  (8,5 s): tratados en sus propios cambios del PENDIENTE 78.
- Diccionarios de idioma de ~440 kB gzip cada uno: trocear por módulo.
- `todasLasPaginas` sigue recorriendo todo cuando quien llama no da `page` (selectores y otras pantallas con
  `tasksApi.list` sin `page`): revisar caso por caso cuáles necesitan de verdad la lista entera.
- En Windows, con el vigía del bucle activo, el volcado de `faulthandler` (`Timeout (0:00:03)!`) terminó el proceso de
  uvicorn con código 139 durante la medición (en Linux/Docker no se ha visto). Para medir se usó
  `VIGIA_BUCLE_ACTIVO=0`.
