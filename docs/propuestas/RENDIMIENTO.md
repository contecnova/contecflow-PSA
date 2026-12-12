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

10-12-2026 (PENDIENTE 62), asistente del portal **38 → 32**: sin proveedor de IA, `call_ai` consultaba `ai_providers` 6 veces y `app_settings` 2 (ruta por función, empresa y global); ahora 1 y 1 (`ai_provider_service.proveedores_disponibles`, una vez por llamada para el proveedor por defecto y el respaldo; `rutas_por_modulo` con empresa y global juntas). La cifra era 38 o 39 según lo que hubiera corrido antes en el proceso: la 39 es la búsqueda por vector del índice (`conocimiento/buscar.py::_por_vector`, `SELECT conocimiento_fragmentos.id, .embedding, .modelo_vector …`), que solo se hace si el proceso tiene cargado el modelo local de texto para imágenes (caché por proceso). Medido con el modelo real: 33; sin él: 32. El vigilante lo quita (test y `tests/conftest.py`) y la fixture `db` vacía la caché de credenciales de integración; se mide en caliente.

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


## Resultado del punto 60 (09-12-2026): casos 6 y 10

Método: el de arriba, con **datos de volumen** en vez de 2 → 8. `scripts/datos_de_volumen.py sembrar` (semilla 60)
crea tres empresas con volúmenes distintos (escala 1, ½ y ¼; la mayor: 25 personas, 40 proyectos con 4 fases y 2 000
tareas, 30 000 imputaciones, 4 000 comentarios, 400 documentos con 3 versiones, 2 permisos, 2 etiquetas y un enlace,
y 60 000 filas de auditoría; en total 3 500 tareas, 52 500 imputaciones y 105 000 filas de auditoría). La auditoría
lleva la cadena HMAC válida y las filas de las tres empresas intercaladas por fecha, como quedan en uso real (con
cada empresa en bloque el planificador elegía otros planes). Las fechas son relativas al día de la siembra.
`scripts/datos_de_volumen.py medir` entra como el administrador de cada empresa y cuenta por ruta consultas, objetos
cargados por el ORM (`loaded_as_persistent`), mediana de 3 peticiones con las cachés calientes, tamaño y huella de la
respuesta sin campos volátiles, y el `EXPLAIN ANALYZE` de lo que toca `audit_logs`. **PostgreSQL 16.15 local**
(esquema de `scripts/migrar.py`, como el setup; dueño de la base, sin RLS: el filtro de empresa de la sesión sí
actúa). Antes y después sobre la misma base copiada de una plantilla (`CREATE DATABASE … TEMPLATE`).

Respuestas: **idénticas** en todas las rutas del caso 6 y en la lista filtrada y las estadísticas de 30 días; donde
cambian es por campos que dependen de la hora (los enlaces de descarga firmados con su caducidad, las entradas de
auditoría que escribe la propia pasada, el borde de la ventana de 365 días). La exportación, comparada por
estructura: mismas filas, misma primera huella, cadena válida. Cada empresa cuenta solo lo suyo (60 004 / 30 004 /
15 004 filas verificadas: las sembradas más las 4 que escribe la medida). Vigilante: `tests/test_rendimiento_punto_60.py`.

| Caso | Ruta (empresa mayor) | Antes | Después | Arreglo |
|---|---|---|---|---|
| 6 | `GET /projects?page_size=50` | 25 consultas, 36 227 objetos, 730 ms | 15, 227, 78 ms | `ProjectPhase.tasks` sin `selectin`: nadie lo serializa (el `sum(len(p.tasks))` que lo justificaba es de `TemplatePhase`) y arrastraba tareas → imputaciones y comentarios |
| 6 | `GET /projects/{id}` | 19, 931 objetos, 91 ms | 15, 8, 48 ms | Igual |
| 6 | `GET /tasks?project_id=…` | 64 (crece con las personas: 38 y 26 en las otras), 927 objetos, 187 ms | 19 fijas, 177, 86 ms | Personas con sus empresas y pertenencias en lote (`UserPublic.organizations` y `organization_ids` hacían 2 consultas por persona); horas reales con una consulta de dos columnas (`anotar_horas_reales`) en vez de cargar las imputaciones |
| 6 | `GET /imputations?page_size=50` | 68 (41, 28), 4 327 objetos, 335 ms | 21 fijas, 339, 137 ms | Igual; antes `selectinload(Task.imputations)` traía todas las imputaciones de cada tarea de la página |
| 6 | `GET /documents?page_size=50` | 443 (433, 427), 1 773 ms | 20, 85 ms | La marca de agua construía el mapa de carpetas (4 consultas) por documento y dos veces; ahora usa el del listado (la clasificación no depende de quién pregunta), un solo mapa para filtrar y serializar, y autor y quien subió cada versión en lote |
| 6 | `GET /tasks/{id}` | 19, 23 objetos | igual | Ya estaba bien |
| 10 | `GET /enterprise/audit-log/stats?days=365` | 9, 59 836 objetos, 3 300 ms | 12, 3, 94 ms | `GROUP BY` en SQL (total, acción, recurso, persona) |
| 10 | `GET /enterprise/audit-log/stats?days=30` | 9, 4 931 objetos, 80 ms | 12, 3, 38 ms | Igual |
| 10 | `GET /enterprise/audit-log/chain/export` | 16, 120 011 objetos (dos pasadas), 5 619 ms | 16, una pasada por columnas, 2 261 ms | Verifica y se queda con las últimas `AUDIT_EXPORT_MAX_ROWS` en la misma pasada (`deque`) |
| 10 | `GET /enterprise/audit-log/chain/verify` | 11, 60 004 objetos, 1 366 ms; plan: lectura entera y ordenación **en disco** (`seq NULLS FIRST` no usa el índice) | 9, tuplas, 1 152 ms; orden del índice `(organization_id, seq)` | Primero las filas sin encadenar y luego por `seq` (mismo orden), solo columnas. El resto es la huella HMAC de cada fila (perfilado: ~1,2 s de 2,2 s en `huella` y JSON): es lo que la verificación hace a propósito |
| 10 | `GET /enterprise/audit-log?resource=tasks` (y historiales, ABAC, guardarraíles, BI por recurso) | recuento 5,1 ms (dos índices cruzados), página con `offset` 4,8 ms (31 441 filas descartadas) | 0,4 ms (solo índice) y 0,6 ms (0 descartadas) | Migración 287: `ix_audit_logs_org_resource_created` (empresa, recurso, fecha); creación medida en 0,11 s con 105 000 filas |
| 10 | `GET /enterprise/audit-log` | 10, 36 ms | igual | Ya usaba el índice por fecha. `(organization_id, created_at)` se probó y el planificador no lo elige con estos datos: no se crea |

Lo que **no** se hizo y por qué (medido): `Task.imputations` y `Task.comments` siguen con `selectin` en el modelo:
los usan `TaskOut` en muchas rutas de una tarea o de listas (kanban, sprint, épicas) y quitarlo crearía 1+N en ellas;
en los dos listados medidos se anulan con `lazyload` y se sustituyen por la suma en lote. `Document.versions` y
`permissions` siguen con `selectin`: el listado los usa (versión vigente, número de versiones) y son 1 consulta por
página. La verificación de la cadena sigue leyendo la cadena entera: es su función; cuesta ~19 µs por fila en Python.

## Punto 72 (11-12-2026): experiencia lenta en el navegador

**Cómo se mide** (repetible): pila Docker del setup arriba, sin pruebas ni agentes, y
`BASE_URL=http://localhost:8080 ADMIN_USER=admin ADMIN_PASS=… E2E_ORG=contecflow-demo python scripts/medir_experiencia.py
--repeticiones 3 --json salida.json`. Abre cada pantalla en frío dentro de la sesión y apunta el tiempo hasta ver el
`<main>` con contenido, el LCP, las peticiones a la API (p50/p95/máx y las 3 más lentas) y el JavaScript.

**Qué se encontró** (16 pantallas):
1. Cada pantalla abierta en frío lanza ~20 peticiones (marco: avisos, menciones, cronómetro, aprobaciones, menú,
   preferencias, marca, actualizaciones… y las suyas). Solas tardan 30-70 ms; juntas, 300-500 ms: se encolaban por CPU
   fija por petición con el GIL tomado (perfil: dos recorridos de todas las rutas y el registro de modelos rehecho en
   cada sentencia).
2. Cascada de arranque: JS → `auth/me` (~400 ms) → código de la pantalla → sus datos.
3. El menú compilaba expresiones regulares en cada render (`matchPath` por entrada y patrón).
4. N+1 en `GET /alerts` (usuario, pertenencias y empresas por alerta).
5. JavaScript: 2,4 MB sin comprimir por carga (gzip activo: ~0,8 MB por la red), de ellos 1,25 MB el diccionario del
   idioma y 632 KB el `index`; compilarlo es ~0,9 s de CPU del navegador en cada carga completa. La navegación dentro
   de la aplicación ya era rápida (40-500 ms por pantalla).

**Resultado** (mediana de 16 pantallas): contenido 1 493 → 1 184 ms, LCP 1 572 → 1 208 ms, peticiones p50 364 → 239
ms y p95 734 → 467 ms. Detalle en CHANGELOG 11-12-2026.

**Segunda parte (12-12-2026)** — detalle y cifras en CHANGELOG 12-12-2026:
- Cascada medida (`--cascada`) en `/tasks`: JS listo a los 240 ms, `auth/me` a los 408 (esperaba al diccionario y al
  montaje), 244 ms de CPU del primer render y 22 peticiones juntas compitiendo por 6 conexiones. Arreglos: `auth/me` al
  cargar y lo accesorio del marco tras la primera carga (`lib/marcoDiferido.ts`).
- A/B intercalado (30 tomas por versión): peticiones p50 227 → 116 ms y p95 434 → 234 ms; contenido 1 080 → 1 050 ms.
- Perfil de CPU (`/tasks`, caché caliente, ~620-770 ms hasta el contenido): ~200 ms de JS propio (React, router, el
  `index`), ~120-135 ms de estilo y maquetación (CSS común de 259 KB), diccionario 8 ms. Lo que queda está en la CPU
  del navegador, no en la red ni en el servidor.
- Memoria: 771 → 679 MB por worker (librerías opcionales al usarlas); ~530 MB son la propia aplicación.
- Descartado con medida: diccionario como `JSON.parse` (peor con caché).

**Cierre (12-12-2026)** — análisis en [docs/auditoria/72_CHUNK_INDEX.md](../auditoria/72_CHUNK_INDEX.md), detalle en
CHANGELOG 12-12-2026 «cierre»:
- Chunk de entrada 647 375 → 310 796 B (gzip 196 214 → 98 931): Dexie y las auditorías sin conexión por `import()`
  (ámbito en `services/ambitoSinConexion.ts`), los 8 paneles de la barra perezosos con precarga tras la primera carga,
  fecha relativa con `Intl.RelativeTimeFormat` (fuera `date-fns`) y `services/api/_core.ts` partido por dominio.
- A/B intercalado (30 tomas por versión, caché caliente): contenido 927 → 923 ms, LCP 908 → 938 ms; sin mejora medible
  en local con caché. La ganancia es en primera carga y equipos lentos (mitad de JS antes de pintar).
- No hechas por poco ahorro: C, H, D y E del informe (3-15 KiB cada una).
- Vigilante: `frontend/src/lib/__tests__/arranqueLigero.test.ts`.

