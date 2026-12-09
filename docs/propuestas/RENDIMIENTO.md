# Plan de rendimiento (03-12-2026)

Inventario medido de los problemas de rendimiento que quedan tras los arreglos del 02-12-2026 (filtro de empresa,
precarga de horas por persona y semana, caché de ajustes por empresa, mapa de calor). Fuentes: el contador de
consultas por petición (`app/core/consultas_por_peticion.py`, 24 h de uso real del stack Docker), `pg_stat_user_tables`,
el sondeo del frontend y una revisión del código; cada hallazgo del código se midió antes de incluirlo.

## Reglas para cada caso (cómo se hace sin romper nada)

1. **Medir antes**: consultas y tiempo de la ruta con el contador (registro «· N consultas» o un script con
   `before_cursor_execute`), con un usuario normal de empresa (no el superadmin) y la caché fría.
2. **Mismo resultado**: guardar la respuesta antes y después y compararla byte a byte (como el mapa de calor:
   «resultado idéntico»). Si cambia algo, no se sube.
3. **Tests de la zona** en una pasada (`-n` según memoria); si se toca la sesión, la autenticación o el filtro de
   empresa, además los **764 tests de aislamiento entre empresas**.
4. **Patrones pactados**, nada de atajos: lotes con `IN` + diccionario, `GROUP BY` en SQL, precarga solo en caminos
   de lectura (como `precargar_horas_semanas`), cachés solo con invalidación entre procesos (`settings_pubsub`), nunca
   saltarse el filtro de empresa ni RLS, nunca caché de lo que decide seguridad sin invalidación inmediata.
5. **Un commit por caso**, con la medida antes/después en el mensaje, CHANGELOG y, si cambia la operación, DESPLIEGUE.
6. **Vigilante de regresión** (caso 9): cada ruta arreglada queda con su tope de consultas en un test.

## Inventario por impacto y esfuerzo

Esfuerzo: S < 1 h · M 1–3 h · L > 3 h. Impacto: lo que gana el usuario en conjunto (frecuencia × coste).

| # | Problema | Medido | Solución | Impacto | Esfuerzo |
|---|---|---|---|---|---|
| 1 | **Coste fijo de cada petición** (autenticación, sesión, permisos, RLS) | 8–14 consultas antes de la lógica; una petición sencilla: 14 consultas, 1 útil. Usuario y empresa cargados dos veces; `set_config('app.tenant')` 6 veces | (a) una sola sesión por petición, compartida por la autenticación y el endpoint; (b) `set_config` una vez por transacción, entendiendo antes por qué hoy se repite; (c) caché corta de rol y permisos invalidada por pub/sub al cambiarlos. La validez de la sesión NO se cachea (revocación inmediata) | **Muy alto**: toda petición | L (3–4 h) |
| 2 | **Sondeo del navegador** | Notificaciones 653 llamadas/día, temporizador cada **5 s** (169), no leídas, alertas, aprobaciones, menciones: cada una 8–18 consultas | Empujar por el WebSocket de avisos que ya existe (`useAvisosEnVivo`) y dejar un único sondeo de respaldo `/me/estado` (temporizador, contadores, aprobaciones, menciones) cada 60 s; el temporizador se calcula en el navegador desde su hora de inicio | **Alto** | M (2–3 h) |
| 3 | **Motor analítico: coste por métrica** | 35–49 consultas y 0,4–0,8 s por métrica; un panel pide 4–8 | Medir de dónde salen las ~40 consultas (rol, coste, ajustes, recibo, auditoría); pedir las métricas de un panel en una sola llamada por lotes; caché corta del resultado por (empresa, métrica, ventana, filtros) invalidada por la frescura que ya calcula el motor. Sin saltarse coste, solo lectura ni recibo | **Alto** en paneles | M |
| 4 | **Pantallas pesadas concretas** | Asistente del portal 74–90 consultas; catálogo de servicio 65; ingresos de cartera 73; panel del portal 29; indicadores del panel 23–38; salud de proyectos 22–34; ficha de cliente 26 | Una a una con el contador: localizar el bucle y pasarlo a lotes. Ficha de cliente: licencias y contratos enlazados uno a uno (`client_service.py:262,280,390,933,992`) → `IN` + diccionario | **Medio-alto** | S–M cada una |
| 5 | **Módulos de IA con 1 + N** | `ai_modules/oracle.py:49,196,200,252`, `client_portal.py:50`, `voice.py:234`, `ai_chat/tool_execution/projects.py:20`, `resources.py:38-42` | Una consulta `GROUP BY project_id`/`user_id` con diccionario, como ya hacen margen, costes y alertas | Medio | M |
| 6 | **Relaciones `selectin` de modelo** | Tarea → imputaciones y comentarios; Proyecto → fases → tareas; Documento → versiones, permisos, etiquetas. Son 1–2 consultas fijas por lote (no por fila), pero cargan TODO aunque no se use | Pasar a carga explícita (`selectinload`) solo donde se serializa; primero medir con volumen de producción y revisar cada consumidor, porque quitarlo sin más crea N+1 en otros sitios | Medio en producción | L |
| 7 | **Agregados en Python o por mes** | Ingresos ASC 606: 12 consultas (una por mes, `revenue_service.py:757`); horas por semana: una por semana (`analytics_service.py:189`); informes de SLA y pipeline cargan todos los tickets (`billing_reports_service/sla.py:55,78`, `bookings_service/pipeline_e_informes.py:109,151`); imputaciones de proyecto completas (`ai_modules/_base.py:296`) | `GROUP BY` en SQL (`date_trunc`, `count`, `sum`) | Medio, crece con los datos | S cada uno |
| 8 | **Capacidad recalculada dentro del bucle** | `capacity.py:78,85`: la capacidad del usuario se recalcula por cada semana | Calcularla una vez por persona fuera del bucle | Bajo | S |
| 9 | **Vigilancia** | Hoy los problemas se ven cuando una pantalla ya va lenta | (a) test con tope de consultas para las rutas clave (las de este plan); (b) panel de Grafana con `contecflow_http_db_queries`; (c) `pg_stat_statements` en el PostgreSQL del stack para ver las consultas más caras | **Alto** a largo plazo | M |
| 10 | `audit_logs` con lecturas completas | 373 lecturas completas (1 899 filas hoy); índices correctos; casi seguro la verificación de la cadena, que la recorre a propósito | Vigilar en producción con `pg_stat_statements` (caso 9); sin cambios ahora | Bajo hoy | — |

## Orden recomendado

1. **Caso 9 (a, c)** primero, en pequeño: el tope de consultas por ruta y `pg_stat_statements` dan la medida de todo
   lo demás y evitan que lo arreglado vuelva.
2. **Casos 1 y 2** juntos: son el coste que se paga en cada clic y en cada sondeo (la mayor ganancia global).
3. **Caso 3** (paneles), **4** (pantallas concretas), **8** y **7** (rápidos), **5** (IA).
4. **Caso 6** al final, con datos de volumen real, porque es el que más consumidores toca.

Estimación total: **3–4 jornadas**, cada caso medido, comparado y con sus tests.

## Resultado del punto 41 (09-12-2026): casos 3, 4, 7, 8 y 5

Método: el de arriba. Consultas contadas con `before_cursor_execute` sobre el motor de la suite (SQLite, usuario
administrador de empresa, cachés de ajustes calientes) con datos sembrados deterministas a dos volúmenes: 2 y 8 de
cada cosa (personas, proyectos con 8 tareas y 64 imputaciones cada uno, tickets, contratos de ingresos con 6 meses,
reservas, planes, licencias y contratos enlazados). Respuesta guardada antes y después y comparada byte a byte
(sin marcas de tiempo ni ids aleatorios): **idéntica** en todos los casos salvo donde se dice. Vigilante:
`tests/test_rendimiento_punto_41.py` (el número de consultas no crece con los datos y no pasa de su techo).

| Caso | Ruta o función | Antes (2 → 8) | Después (2 → 8) | Arreglo |
|---|---|---|---|---|
| 8 | `GET /analytics/utilization/advanced` | 48 → 84 consultas, 176 → 289 ms | 8 → 8, 31 → 39 ms | Horas imputadas con un `GROUP BY user_id` y reservas firmes de toda la ventana en una consulta; el solapamiento por semana se calcula en memoria |
| 8 | `GET /capacity/overview` | 7 → 7 | 7 → 7 | La capacidad se calculaba por semana (sin consulta: sale de la caché de ajustes); ahora una vez por persona |
| 8 | `GET /capacity/availability` | 6 → 6 | 6 → 6 | Ya estaba bien; queda vigilada |
| 7 | `GET /analytics/hours_by_week?weeks=12` | 16 → 16 (una consulta por semana) | 5 → 5 | La semana como `CASE` y `GROUP BY`: una consulta |
| 7 | `GET /revenue-recognition/dashboard` (ASC 606) | 18 → 18 (una por mes) | 7 → 7 | `GROUP BY period_month` |
| 7 | `GET /bookings/itsm/wallboard` | 8 → 10 (el asignado, uno por agente) | 7 → 7 | Asignado en la misma consulta; los de hoy, contados con `count` |
| 7 | `GET /billing-reports/itsm-metrics/sla-dashboard` | 6 → 6, filas enteras | 6 → 6, 5–7 columnas | Solo las columnas que usa el panel (`load_only`) |
| 7 | `GET /bookings/itsm/aging` | 5 → 5, filas enteras con el usuario | 5 → 5, 7 columnas y el nombre | Igual |
| 4 | `GET /clients/{id}` (ficha de cliente) | 22 → 34 | 20 → 20 | Licencias y contratos enlazados con `IN` + diccionario (`_por_id`), también en sus listados y en la 360 |
| 4 | `GET /clients/{id}/licenses` · `/contracts` · `/360` | 7 → 13 · 8 → 14 · 15 → 21 | 6 · 7 · 14 fijas | Igual |
| 4 | `GET /activity/projects/health/portfolio` (salud de la cartera) | 28 → 94, 84 → 246 ms | 11 → 11, 50 → 42 ms | Tareas, horas, presupuestos y NPS de todos los proyectos con `GROUP BY project_id`; un solo cálculo para un proyecto y para la cartera |
| 4 | `GET /activity/projects/{id}/health` | 20 → 20 | 14 → 14 | El mismo cálculo (el proyecto se leía tres veces) |
| 4 | `POST /portal/ai-chat` (asistente del portal) | 42 → 51 | 36 → 36 | Proyectos por columnas y tareas contadas con `GROUP BY` (antes, tareas enteras con imputaciones y comentarios por proyecto) |
| 4 | `GET /dashboard/kpis` (en frío) · `/dashboard/projects-health` · `/enterprise/revenue-forecast/portfolio` · `GET /sd/catalog` · `GET /portal/dashboard` | 15 · 5 · 6 · 25 · 7, sin crecer | igual | No crecen con los datos sembrados; quedan vigiladas. Las cifras de producción del inventario (23–73) incluyen el coste fijo de la petición (caso 1) y monedas distintas en la cartera, que aquí no se siembran |
| 3 | `POST /analitica/metricas/{clave}/consultar` (coste por métrica de un panel) | 24 → 24 | 17 → 17 | El catálogo de etiquetas y el enrutador reutilizan las filas que ya leyó `esquema_de` (antes, entidades y columnas otra vez); la siembra se comprueba con la misma lectura; la respuesta se monta antes de confirmar (antes se releían pregunta, recibo y métrica caducados, y en PostgreSQL con una transacción nueva y su contexto de empresa) |
| 3 | `GET /analytics/query/load_by_week` · `productivity_by_person` (sin caché) | 9 · 19, sin crecer | igual | Lecturas en lote; quedan vigiladas |
| 5 | Oracle (`run_oracle_analysis`) | 62 → 163, 256 → 602 ms | 14 → 14, 47 → 56 ms | Tareas (por columnas), horas y coste interno de todos los proyectos en lote (antes, dos veces por proyecto), horas de 4 semanas por persona con `CASE` + `GROUP BY`, predicciones vigentes en una consulta y el idioma de la empresa una vez por pasada |
| 5 | Coste interno de proyecto (`_project_internal_cost`, también el caso 7 `_base.py:296`) | imputaciones enteras por proyecto | solo 5 columnas, todos los proyectos a la vez (`_costes_internos`) | Mismo cálculo |
| 5 | Nexus `_get_resource_availability` | 9 → 15 | 3 → 3 | Horas con `GROUP BY user_id` |
| 5 | Nexus `_get_project_status` · resumen por voz | 9 · 8, tareas enteras con imputaciones y comentarios | 7 · 6 | Tareas contadas en SQL (`project_service.contar_tareas`, también en el asistente del portal) |

Después del 41 (medido el 09-12-2026 al relevar): el PENDIENTE 7b (`app/api/v1/ruta_rgpd.py`, limitación y consentimiento del RGPD en la analítica y la IA) añade **2 consultas fijas** a la capacidad (vista y disponibilidad), la utilización avanzada, las horas por semana, el panel (indicadores y salud de proyectos), el asistente del portal y el motor (consultar, carga semanal y productividad): quién está fuera del tratamiento y el ajuste de consentimiento expreso. No crecen con los datos (2 → 8 iguales); los techos del vigilante las incluyen.

Caso 7, además: el panel SLA, la antigüedad y el wallboard daban **500 en SQLite** con cualquier ticket con
vencimiento (fecha guardada sin zona comparada con la hora con zona). Arreglado (las fechas sin zona se leen como
UTC, `timeutil.as_utc`) antes de medir; en PostgreSQL no cambia nada. En esas tres respuestas solo cambian, entre
la pasada de antes y la de después, los campos que dependen de la hora de la siembra (`sla_due`, edades y minutos).

Caso 3, lo que **no** se hizo y por qué (medido): de las 17 consultas de una métrica gobernada, 5 son el coste fijo
de la petición (autenticación y sesión, caso 1), 1 es la propia consulta de la métrica (más 2 `PRAGMA` en SQLite) y 5
son el rastro obligatorio (pregunta, recibo, auditoría encadenada). Una caché del resultado ahorraría solo la
consulta de la métrica y no puede saltarse el rastro; la llamada por lotes de un panel ahorraría las 5 fijas por
métrica, que es el caso 1 (una sola sesión por petición) y un cambio del frontend (`useCifraDelCatalogo`): queda
para el caso 1.

