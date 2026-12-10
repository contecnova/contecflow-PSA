# PENDIENTE 55 [A1] — Rendimiento a fondo (09-12-2026)

Parte de rendimiento de la auditoría final (agente A1). Todo lo de aquí está **medido** con los comandos que se citan;
lo que no se corrigió está en «Aceptado» con su motivo. Commits: `PENDIENTE 55 [A1]: …` en `git log`.

## 1. Cómo se midió

- **Base:** PostgreSQL 16 (pgvector) y Redis **en Docker** (`docker compose up postgres redis`), esquema con
  `scripts/migrar.py` + `python -m app.db.rls`, datos demo (`python -m app.db.seed`) y volumen de
  `scripts/datos_de_volumen.py sembrar --empresas 3 --escala 1.0` (empresa 1: 25 personas, 40 proyectos, 2.000 tareas,
  30.000 imputaciones, 400 documentos, 60.000 filas de auditoría encadenadas; las otras dos, la mitad y la cuarta parte).
  Las imágenes de la app no se pudieron construir en este entorno (el build de Docker no tiene DNS para `apt`), así que
  API, worker y beat corrieron **en local** contra ese PostgreSQL/Redis con los mismos ajustes que el compose
  (`API_WORKERS=4`, `WORKER_CONCURRENCY=4`, `ENABLE_APSCHEDULER=0`).
- **Backend:** orden nueva `python scripts/datos_de_volumen.py barrido --repeticiones 5 --salida barrido.json`: **todas**
  las rutas GET sin parámetros, como administrador de la empresa 1, con consultas, objetos cargados, p50/p95 y bytes.
  Igualdad de respuestas antes/después: volcado JSON sin campos volátiles comparado byte a byte (`git stash` del cambio).
- **Conexiones:** carga concurrente (N hilos × S segundos sobre 10 rutas de lista) y muestreo de `pg_stat_activity`
  cada 0,5 s, agrupado por `application_name` (nuevo ajuste `DB_APPLICATION_NAME`).
- **Índices:** EXPLAIN (JSON) de cada SELECT que lanzan las 812 rutas GET, buscando `Seq Scan` sobre tablas de más de
  5.000 filas.
- **Frontend:** `vite build` (tamaños de chunk) y Playwright contra el build servido con `vite preview` y proxy a la API:
  peticiones `/api` al cargar cada pantalla y repetidas.
- **Arranque y memoria:** `python -X importtime`, cProfile de la importación, `tracemalloc` y RSS por worker (`ps`).

## 2. Antes y después

### 2.1 Barrido de todas las rutas GET (PostgreSQL, empresa de volumen)

| Medida | Antes | Después |
|---|---|---|
| Rutas GET medidas | 813 | 812 (A2 pasó una a POST) |
| Consultas totales (una pasada por ruta) | 11.198 | **9.005** (−19,6 %) |
| Rutas con más de 100 consultas | 10 | **2** (las dos de cumplimiento, aceptadas) |
| Respuestas 5xx | 0 | 0 |
| p50 / p95 de las medianas por ruta | 22,9 / 93,2 ms | 27,7 / 87,2 ms (ver nota) |

Nota: la mediana del tiempo subió por igual en casi todas las rutas (incluidas las no tocadas) entre dos pasadas en una
máquina compartida. La dependencia global que se cambió (`bind_request_timezone`) se midió aparte alternando versiones
(`/auth/me`: 27,1–31,6 ms la nueva frente a 27,5–29,2 ms la antigua): diferencia dentro del ruido. Lo fiable es el
recuento de consultas, que es lo que vigilan los tests.

### 2.2 Rutas corregidas (consultas con 25 personas / 40 proyectos; p50 y p95 de 5 repeticiones)

| Ruta | Consultas | p50 (ms) | p95 (ms) |
|---|---|---|---|
| `/absences/balances` | 414 → 29 | 1.189,5 → 133,2 | 1.228,1 → 1.647,0 * |
| `/resources/availability-matrix` | 412 → 28 | 1.132,3 → 83,9 | 1.284,7 → 85,3 |
| `/resources/forecast` | 412 → 28 | 1.125,1 → 87,8 | 1.142,7 → 94,6 |
| `/resources/burnout-risk` | 376 → 14 | 979,2 → 57,7 | 996,9 → 61,7 |
| `/users/load` | 293 → 29 | 1.135,2 → 97,6 | 1.193,3 → 98,7 |
| `/analytics/olap/portfolio-health` | 133 → 16 | 315,0 → 82,0 | 325,0 → 82,4 |
| `/resources/load-scoring` | 112 → 16 | 311,9 → 52,4 | 347,2 → 65,0 |
| `/resources/team-health` | 112 → 16 | 317,1 → 51,0 | 324,5 → 54,0 |
| `/advanced-config/vacation-balances` | 84 → 12 | 195,0 → ~46 | 199,9 → — ** |
| `/users` | 60 → 12 | 137,4 → 42,7 | 139,9 → 61,3 |
| `/users/with-rates` | 59 → 11 | 126,3 → 40,7 | 137,2 → 44,0 |

\* Con 5 repeticiones el p95 es la peor; la primera tras calentar calculó el horario de un periodo nuevo.
\** Corregida después del barrido final: medida con el perfilador (12 consultas, 46 ms, respuesta idéntica).

Cómo: cálculos compartidos y consultas agrupadas por persona/proyecto (`IN (...)` + `GROUP BY`) en vez de una por
fila; `selectinload` de empresas y pertenencias al serializar `UserPublic`; precarga ya existente
(`precargar_horas_semanas`) usada en el mapa de carga; idiomas de salida en lote (`idiomas_de_salida`). Todas con la
respuesta **idéntica byte a byte** a la anterior (salvo `computed_at`). Tests:
`tests/test_rendimiento_consultas_2026_12_09.py` (las consultas no crecen al añadir personas o proyectos; el lote da lo
mismo que de uno en uno; fallan con el código anterior: 122→250, 119→247, 63→127…).

### 2.3 Conexiones a PostgreSQL («too many clients» del 06-12)

| Medida (4 workers de API) | Antes | Después |
|---|---|---|
| Máximo teórico del stack (API + analítica + worker + beat) | 4×(10+20) + 4×(5+5) + 5×30 + 30 ≈ **340** contra `max_connections` 100 | 100 + 35 + 4 = **139** contra 200 (vigilante) |
| Pico con 80 clientes (solo API) | **89 de 100** | ≤ 60 de la API (pool 5+15 por worker) |
| Conexiones ociosas retenidas tras la carga | 40 | 20 |
| Pool pequeño (5+10) con 80 clientes | **bloqueo**: 42 de 80 peticiones a 60 s, 30 conexiones «idle in transaction» colgadas | todas 200, sin conexiones colgadas |
| 20 clientes: peticiones/s · p95 | 30,8 · 1.250 ms (pool 10+20) | **41,8 · 829 ms** (pool 5+15) |

Causa raíz de la fuga: `bind_request_timezone`, la dependencia global de todas las rutas, es `async def` (lo exige su
`ContextVar`) y consultaba la base **dentro del bucle de eventos**. Con el pool lleno esperaba la conexión hasta
`DB_POOL_TIMEOUT` bloqueando el worker entero; las peticiones que ya habían terminado no podían devolver la suya
(«idle in transaction») y el bloqueo se encadenaba. Ahora lee en el threadpool y fija la zona en la tarea de la
petición. Además: pool **por servicio** en el compose (`API_DB_*`, `WORKER_DB_*`, `BEAT_DB_*` y sus `*_ANALITICA_*`),
`max_connections=${POSTGRES_MAX_CONNECTIONS:-200}`, `application_name` por servicio y `DB_POOL_RECYCLE` (antes 3600 fijo
en el código). Vigilante: `tests/test_presupuesto_de_conexiones.py` (suma del compose ≤ `max_connections` con margen;
la dependencia no consulta la base en el bucle). En reposo, con todo arrancado: api 8, worker 4.

### 2.4 Hallazgo de corrección encontrado midiendo: login 500 en PostgreSQL

El primer login desde una IP nueva respondía **500**: la alerta de seguridad (`security_alert`) no estaba en el enum
`notificationtype` y el INSERT fallido dejaba la sesión inservible. Seis tipos más igual. Migración **304** (ida y
vuelta probada en PostgreSQL, también con un aviso del tipo nuevo: la bajada lo pasa a `system`) y vigilante por AST
`tests/test_tipos_de_aviso_en_el_enum.py`. En SQLite no se veía nunca.

### 2.5 Índices (EXPLAIN de las 812 rutas)

Tablas de más de 5.000 filas: `audit_logs` (105.172), `imputations` (52.724), `threaded_comments` (7.000). Solo dos
`Seq Scan` sobre ellas: `/analytics/olap/kpis` (agrega todas las imputaciones de la empresa: el 57 % de la tabla, el
escaneo es lo correcto) y `/enterprise/audit-log/siem` (exportación por lotes; ver «Aceptado»). **No falta ningún
índice** a este volumen. Las tablas con muchos escaneos secuenciales (`grc_role_permissions`, `etiquetas_enlaces`)
tienen menos de 3.000 filas: ahí el escaneo es más barato que el índice.

### 2.6 Arranque y memoria de la API

| Medida | Antes | Después |
|---|---|---|
| Arranque con 4 workers (hasta `/health` 200) | 26,9 s | **21,9 s** |
| RSS por worker tras arrancar | 1.061 MB | **827 MB** (−936 MB los cuatro) |
| `import app.main` (un proceso) | 24,5 s · 1.024 MB | 17,2 s · 793 MB |
| Análisis de dependencias de FastAPI al importar | 26.676 para 3.241 rutas | una construcción por nivel menos |

Causa: `include_router` anidado (endpoint → dominio → `api_router` → app) reconstruye cada `APIRoute` en cada nivel y
las copias intermedias quedan vivas. Los routers de dominio pasan a ser `RouterAgregado`
(`app/api/v1/routers/_agregado.py`): la app incluye cada router de endpoint una sola vez, en el mismo orden, con el
prefijo y las etiquetas compuestos. **Mismas 3.241 rutas y OpenAPI idéntica byte a byte** (comparadas antes/después);
`tests/test_router_agregado.py`.

### 2.7 Frontend

| Medida | Antes | Después |
|---|---|---|
| Chunk de entrada (`index-*.js`) | 1.927,65 kB (604,45 kB gzip) | **644,98 kB (197,03 kB gzip)** |
| JS inicial de un usuario en inglés/chino (entrada + su idioma) | 3.132 kB (1.001 kB gzip) | 1.850 kB (594 kB gzip) |
| Peticiones `/api` al abrir `/projects` (40 proyectos) | 62 (40 `POST /predictions/overrun-risk`) | **26** (el riesgo, en 1) |
| Páginas con carga perezosa | 116 de 116 (`lazy()` en `App.tsx`) | sin cambios |

- El castellano (1,4 MB de fuente) iba siempre en el chunk de entrada; el idioma por defecto es el inglés. Ahora se
  carga con `import()` como los demás; el último respaldo castellano, mientras no está, es el módulo virtual
  `virtual:i18n-respaldo-es` (solo lo que el inglés no resuelve). Test `src/i18n/__tests__/castellanoBajoDemanda.test.ts`.
- Riesgo de proyectos: cada insignia sigue con su `useQuery`, pero las del mismo instante viajan juntas
  (`src/services/riesgoDeProyectoEnLote.ts`; el servidor acepta `project_ids` con tope `PREDICTIONS_BATCH_MAX`; lo que
  no devuelva se pide suelto). Tests `src/__tests__/riesgoDeProyectoEnLote.test.ts` y backend (aislamiento por empresa).

### 2.8 Tareas programadas

74 tareas, unas 10.068 ejecuciones al día. Medida una ejecución de las 14 más frecuentes con los datos de volumen: las
cuatro de cada minuto hacen 2–9 consultas y tardan 2–10 ms; la más cara es `bi_kpi_push` (cada 5 min, 767 ms y 26
consultas). El planificador de mensajes programados del chat (en cada worker de la API, cada 30 s) leía **todos** los
mensajes programados de la historia; ahora solo los que vencen.

## 3. Aceptado (con motivo)

| Qué | Medido | Motivo |
|---|---|---|
| ~~Informe de cumplimiento (`/grc/compliance-report`, `/governance/compliance/controls/status`)~~ **Resuelto (10-12-2026, PENDIENTE 71, DECISIONES §11)** | 154 consultas, ~1,7 s; 2,1 s de 3,1 s (cProfile) era verificar la cadena HMAC entera (60.067 filas, ~35 µs/fila) | Punto de control verificado por el beat cada noche (`audit_chain_checkpoints`, migración 309) y al abrir el informe solo el tramo nuevo, enlazado con la huella guardada; la evidencia lo dice. Truncamiento (cadena más corta que el punto) = rotura. Medido: SQLite, 60.067 filas en la cadena de una empresa y 500 nuevas tras el punto, en esta máquina compartida con otros agentes (dos pasadas, mínimo de 3 y 2 repeticiones): verificación de la cadena del informe **5,0 s → 0,063 s** y **13,8 s → 0,141 s**; informe completo (`generar`) **9,2 s → 1,45 s** y **18,2 s → 3,6 s**. La verificación completa programada (beat) tarda lo que antes el informe (12,4-14,1 s), una vez por noche y fuera de la petición. Tests: `tests/test_punto_de_control_cadena_p71.py`. |
| `/enterprise/audit-log/siem` | 1,8–3,5 s, 115 ms de SQL | Exportación por lotes para el colector (hasta `AUDIT_EXPORT_MAX_ROWS`): el coste es serializar las filas; el colector la llama incremental (`desde_seq`). |
| `/analytics/olap/margin-evolution` | p50 0,5 s, p95 2,2 s (primera llamada) | Agrega meses de imputaciones; no es un bucle (59 consultas fijas). |
| ~~24 endpoints `async def` con base síncrona (m365, ticket_a_pr, expenses…)~~ **Corregido (10-12-2026, PENDIENTE 67)** | bloquean el bucle mientras consultan | Revisadas una a una por AST el 10-12-2026: las 24 rutas `async def` con `Depends(get_db)` ya usan la sesión solo en el pool de hilos (17 dentro de `run_db`; 7 —m365 ×6 y el calendario de colaboración— se la pasan a funciones `async` que consultan con `run_db`: `get_graph_token`, `_webhook_de_teams`, `eventos_de_calendario`). Lo que sí consultaba en el bucle era el planificador de mensajes programados (6 llamadas, cada 30 s en cada worker), corregido. Vigilantes en `tests/test_bucle_de_eventos_p67.py` (sesión síncrona en `async def`, sesión pasada a código síncrono sin `await`/`run_db`, y estas rutas) para que no vuelvan. |
| ~~`unread-count` y `alerts` dos veces al cargar~~ **Corregido (10-12-2026, PENDIENTE 70)** | 1 petición extra cada una por carga completa → 0 | La foto que el WebSocket de avisos manda al conectar ya no invalida lo recién pedido: solo lo caducado y sin cancelar la petición en vuelo (`refrescarAvisos(qc, soloCaducadas)`, `DetalleDelMensaje.primeroDeLaConexion`). Test en `CampanaDeAvisos.test.tsx`. |
| Dos `GET /ws/ticket` por carga | — | Son dos sockets distintos (avisos y chat). |
| Memoria por worker (827 MB) | `tracemalloc`: FastAPI 134 MB, SQLAlchemy 118 MB, `functools` 131 MB (dependencias) | Lo restante es la construcción de las 3.241 rutas a nivel de endpoint y de app; bajarlo más exige cambiar cómo se declaran las rutas. |
| Tablas pequeñas con escaneo secuencial | `grc_role_permissions` 2.844 filas, `etiquetas_enlaces` 1.400 | Más barato que un índice a ese tamaño. |

## 4. Tests previos que fallan (no son de A1; se comprobaron con el código anterior)

- `tests/test_ausencias_reglas.py`: `test_el_cupo_cuenta_las_ausencias_que_ya_existian_y_es_idempotente`,
  `test_cupo_al_aprobar_gana_quien_se_aprueba_antes`, `test_flujo_multinivel_responsable_luego_rrhh_e_informa`
  (fallan igual sin los cambios de A1).
- `tests/test_alembic_schema_parity.py::test_alembic_upgrade_head_crea_todas_las_tablas_de_los_modelos`: falla en SQLite
  en un índice de `task_types` (`no such column: organization_id`), también sin la migración 304.
- `tests/test_sin_hardcode.py::test_sin_idioma_de_respaldo_literal` (`app/services/auditorias/in_situ.py:90`),
  `tests/test_textos_de_salida_sin_frases_fijas.py` y `tests/test_motor_analitico_f5.py::test_el_data_explorer_se_retiro_y_redirige`:
  ficheros que A1 no tocó (área de A3/48).
