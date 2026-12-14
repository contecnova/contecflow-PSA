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
  tarea y mes: horas, coste bruto, nº de imputaciones, también de las inactivas para la lista, y el coste ya
  convertido a la moneda de la empresa con su pareja de monedas), `resumen_imputaciones_total` (el acumulado de todos
  los meses cerrados por proyecto, persona y tarea: lo que se lee, unas 16 000 filas a ×10 en lugar de 400 000) y
  `resumen_imputaciones_estado` (la **frontera** de cada empresa: el primer mes que no está en el resumen). Índice
  `ix_imputaciones_proyecto_fecha (project_id, date)` para la parte en vivo (43 → 3 ms).
- **Lectura** (`app/services/resumen_de_imputaciones.py`): acumulado + imputaciones desde la frontera, en la misma
  consulta. La frontera se lee una vez por petición y se pasa como **valor**, no como subconsulta: con subconsulta
  PostgreSQL no estima las filas del mes y elegía planes de 375 ms (con valor, 20 ms).
- **Mantenimiento**: (1) al guardar (`app/db/resumen_de_imputaciones.py`, `after_flush`): una imputación de un mes
  cerrado rehace su mes y el acumulado de su proyecto y persona; las del mes en curso no cuestan nada. Un tipo de
  cambio con fecha anterior al mes en curso marca para reconvertir lo que convierte con esas monedas desde esa fecha
  (también la carga en bloque del histórico del BCE, `cargar_historico_bce`); lo no convertido se calcula en vivo hasta
  que se reconvierte, así la cifra nunca cambia. (2) Tarea `resumen_imputaciones_actualizar` del worker (02:45):
  avanza la frontera hasta el mes en curso y reconvierte lo marcado (a ×10: 2,8 s si está al día). (3)
  `python -m app.services.resumen_de_imputaciones actualizar|reconstruir [--empresa ID]`: `setup` lo lanza tras sembrar
  la demo y el servicio `migrate` tras migrar (si falla, avisa y sigue); `reconstruir` rehace todo (×10: ~40 s;
  ×1: 7 s).
- **Tipos de cambio** (`TablaDeTipos(desde=...)`): con resumen solo hace falta convertir desde la frontera, así que se
  cargan los tipos desde ahí más el último anterior de cada par (`LATERAL ... LIMIT 1` por par en PostgreSQL), no la
  serie entera (1,6 M filas a ×10); si luego se pide una fecha anterior, la tabla se amplía sola.
- **Menos consultas**: los KPIs (personas, sobrecargadas, horas de la semana, tareas abiertas/bloqueadas/vencidas y
  eficiencia) en una sola consulta; tareas, tareas hechas y alertas de la salud en una; los gastos conciliados con ALM
  como subconsulta de los gastos; el coste de ALM del margen sin buscar cliente, departamento ni centro de coste
  (`alm_costes.lineas(solo_importes=True)`), que no cambian el importe.
- Interruptor `RESUMEN_IMPUTACIONES_ACTIVO` (False = todo en vivo, como antes). Tests:
  `tests/test_resumen_de_imputaciones.py` (en vivo = resumen, también tras tocar un mes cerrado y un tipo antiguo;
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
