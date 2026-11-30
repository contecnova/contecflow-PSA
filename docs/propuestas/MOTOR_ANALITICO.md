# Propuesta: motor analítico propio (capa semántica, pregunta→SQL, métricas certificadas, recibos)

**Estado:** decisiones tomadas (§7) y fases F1, F2, F3, F4 y F5 escritas (29-11-2026, sin probar; F5 en §8). Redactada el 29-11-2026, con mediciones hechas ese mismo día.
**Decisión del usuario que la origina:** traer a contecflow el núcleo analítico del producto hermano de analítica
conversacional. Se hace como **módulo propio** sobre las tablas de contecflow, adaptado a su multitenant
(`organization_id` NOT NULL más RLS), a sus capacidades y a su orquestación (Celery más el planificador espejo).
Lo nuevo sustituye a lo viejo cuando hagan lo mismo. **Nexus** responde las preguntas de BI con este motor. Al
terminar, **nada del producto hermano** debe quedar en la solución: ni nombre, ni conector, ni credenciales, ni
textos, ni docs, ni tests.

> En este documento, al producto de origen se le llama **«el origen»**. Su nombre ya no aparece (F0, 29-11-2026).

Cómo se ha medido:
- Líneas: `wc -l`. Endpoints: decoradores `@router.<método>(`. Referencias: `git grep -n -i`.
- El origen se leyó donde está (`c:\Users\f80ova0\OneDrive\Code\producto de origen`), sin copiarlo.
- No se ha ejecutado ninguna prueba.
- Los permisos por endpoint de contecflow salen de leer las 25 líneas siguientes a cada decorador. Son
  orientativos y se confirman al construir.

---

## Resumen

| Cifra | Valor |
|---|---|
| Backend del origen | 368 ficheros `.py`, **61.945 líneas** (`backend/app`). 245 endpoints. 46 tablas. 51 migraciones |
| Núcleo analítico del origen que se trae (backend) | unos 80 ficheros, **≈ 16.200 líneas** (26 % del backend) |
| Núcleo del origen que se trae (frontend) | 17 componentes (3.125 líneas) más 4 pantallas de referencia (chat, catálogo, paneles, información; 3.051 líneas). Next.js 16 / React 19 / Recharts 3; contecflow usa Vite / React 18 / Recharts 2, así que se **reescribe** con el kit |
| Lo que **no** se trae del origen | conectores a fuentes externas (5.142 líneas), multitenant y autenticación propios (1.709), pasarela de modelos (1.435), sandbox (472), A2A y MCP (768), ingesta y RAG documental (594), SDK, aplicaciones anfitrionas, SCIM y SSO |
| BI y analítica de contecflow hoy | 95 ficheros de servicio, **29.321 líneas**. ≈ 247 endpoints de BI. 110 métricas de catálogo más 133 de alertas. 18 tablas BI más 9 DuckDB. ≈ 40 pantallas. 10 tareas programadas |
| Vías distintas para «preguntar a los datos» en contecflow | **4**: Ask-the-Data (DuckDB), catálogo `/analytics/query/{id}`, «Preguntar a la empresa» (externo) y Nexus (consultas ORM fijas) |
| Restos del origen en contecflow | **238 apariciones en 64 ficheros** (§4) |
| Capa semántica de BI en contecflow | **No existe.** `semantic_*` es el motor de asignación de tickets. Ask-the-Data usa un `_SCHEMA_HINT` fijo de 9 tablas OLAP |

---

## 1. Inventario medido del origen

Raíz: `producto de origen/backend/app`. Columnas: líneas (`wc -l`) y decisión **T** (se trae), **A** (se adapta, la
idea se trae pero la pieza se reescribe sobre contecflow) o **N** (no se trae).

### 1.1 Flujo de una pregunta (el corazón)

El grafo está en `agents/graph.py` (1.883 líneas, LangGraph):

```
router → planner_analyst → execute → guardrail → (bucle de corrección acotado) → visualizer → augment → FIN
       ↘ rag (documental) → FIN
```

Modos del planificador (`services/prompts.py:218`): `metric` (métrica certificada compilada), `sql` (SQL libre
validado), `explain` (descomposición del cambio), `pandas` y `cruce` (entre fuentes). La proyección se pide dentro
de la conversación (`proyectar_metodo`: `tendencia` o `media_movil`).

| Pieza | Fichero(s) | Líneas | Qué hace | Decisión |
|---|---|---|---|---|
| Grafo | `agents/graph.py`, `state.py`, `router.py` | 2.111 | Orquesta la pregunta con presupuesto de reintentos, tokens y plazo, y da un error honesto si se agota | **A**: máquina de estados propia y síncrona, **sin LangGraph** (contecflow no lo tiene y el grafo es lineal con un bucle) |
| Guardarraíl | `agents/guardrail/deterministic.py`, `critic.py`, `node.py` | 619 | Chequeos técnicos baratos primero; después un crítico LLM con salida estructurada | **T** (crítico por `call_ai`) |
| Entradas del planificador | `services/ask.py` | 780 | Monta las entradas y ejecuta sin cabeza (lo usan chat, MCP y benchmark) | **A** |
| Prompts | `services/prompts.py`, `structured_output.py`, `core/llm_json.py` | 983 | Prompts con salida estructurada que vale para cualquier proveedor | **T** (`call_ai` devuelve texto, así que hace falta `llm_json`) |
| Contexto de negocio | `services/context_builder.py` | 97 | Bloque de contexto determinista (estable byte a byte para la caché de prompts) | **T** |
| Selección de esquema | `services/schema_select.py` | 111 | RAG de esquema cuando no cabe en el prompt | **T** |
| Límites | `services/limits.py`, `core/tope_de_consulta.py`, `core/presupuesto.py` | 223 | Reintentos, tokens, plazo y tiempo máximo de base de datos por pregunta | **T** |
| Aclarar antes de contestar | `services/aclarar.py` | 205 | Si la pregunta es ambigua (año natural o fiscal, con o sin IVA…), pregunta antes de contestar | **T** |

### 1.2 Capa semántica y métricas certificadas

| Pieza | Fichero(s) | Líneas | Qué hace | Decisión |
|---|---|---|---|---|
| Modelo del catálogo | `models/catalog.py` | 85 | `semantic_rules` (significado por columna o tabla, `value_map`, unidad), `glossary` (término y alias), `metrics` (expresión, tabla base, dimensiones, filtros por defecto, grano, `validated_at`, `version`) | **A**: tablas `analitica_*` con `organization_id` |
| Compilador de métricas | `services/metrics/compiler.py` | 684 | De una intención estructurada (`MetricQuery`: métrica, dimensiones, filtros, ventana temporal, granularidad) a SQL con sqlglot. **El modelo no escribe SQL** | **T** (es el núcleo del determinismo) |
| Uniones seguras | `services/metrics/joins.py` | 122 | Cómo llegar a otra tabla sin falsear el número (sin multiplicar filas) | **T** |
| Validación y ensayo | `services/metrics/validator.py` | 123 | Ensayo (dry-run) de la expresión antes de guardarla; misma métrica, mismo SQL | **T** |
| Ejecutar una métrica certificada | `services/metrics/ejecutar.py` | 168 | Nombre y dimensiones dentro, número gobernado fuera | **T** (Nexus lo usará) |
| Versión por huella | `services/metrics/version.py` | 64 | Huella de lo que se calcula; viaja en el recibo | **T** |
| Repositorio | `services/catalog/repository.py`, `dto.py`, `confirm.py` | 316 | Acceso al catálogo acotado al tenant | **A** (síncrono) |
| Curador | `services/catalog/curator.py` | 551 | De una frase libre a una propuesta de catálogo, sin guardarla | **T** |
| Relaciones medidas | `services/relaciones.py` | 323 | Relaciones candidatas medidas contra los datos | **A**: en contecflow salen de las claves ajenas de los modelos; la medición queda para vistas sin FK |
| Perfilado de valores | `services/perfilar_valores.py`, `valores_reales.py`, `discovery.py` | 406 | Qué valores guarda cada columna; si un filtro no da filas, los valores reales | **T** (sustituye `ask_valores_reales.py`) |
| Importar y exportar modelo | `services/catalog/osi.py`, `dbt.py`, `lookml.py`, `powerbi.py` | 1.222 | Intercambio OSI, dbt, LookML y Power BI | **N** en la primera entrega (el catálogo describe tablas propias). Opcional después: solo OSI (515) |

### 1.3 Ejecución segura y verificación

| Pieza | Fichero(s) | Líneas | Qué hace | Decisión |
|---|---|---|---|---|
| Validar SQL contra el esquema | `services/sql_validate.py` | 259 | Tablas y columnas existen; repara identificadores y alias | **T** |
| Verificación tras generar | `services/verification.py`, `verification_idiomas.py` | 1.060 | ¿Responde a **esta** pregunta? Comprueba ventana temporal, grano, población, unidades, ranking, distinct, desglose, frescura, integridad e intención. Patrones por idioma como datos | **T** (sustituye `ask_verificacion.py`, 172) |
| Confianza | `services/trust.py`, `confidence_audit.py` | 258 | Puntuación 0..1 explicable y lo que falta por verificar | **T** |
| Enmascarado de PII | `services/masking.py` | 201 | Por rol y nombre de columna | **A**: por capacidad y por la sensibilidad declarada en el catálogo |
| Filtro de filas por usuario | `core/filtro_filas.py`, `services/filtro_filas.py` | 510 | Qué filas ve cada persona dentro de la empresa | **A**: con las reglas de visibilidad de contecflow (proyectos del usuario, ABAC) |
| Sandbox y conectores | `runtime/*`, `connectors/*` | 5.614 | Ejecutar en Docker o en endurecido; 12 tipos de fuente | **N**: se consulta solo PostgreSQL de contecflow, con sesión de solo lectura (§5.4) |

### 1.4 Salida, explicabilidad y mejora

| Pieza | Fichero(s) | Líneas | Qué hace | Decisión |
|---|---|---|---|---|
| Gráficos con lista blanca | `services/charts.py` | 246 | 12 tipos (`table`, `bar_chart`, `line_chart`, `timeseries_line`, `area_chart`, `pie_chart`, `scatter_chart`, `heatmap`, `funnel_chart`, `combo_chart`, `kpi_card`, `map_points`); «si el modelo no sabe dibujar, tabla» | **T** |
| Recibo firmado | `services/receipts.py`, `receipts_repo.py`, `models/receipt.py` | 471 | Documento Ed25519: SQL, métrica y versión, uniones recorridas, huella SHA-256 de los datos, verificación. `signature: null` explícito si no hay clave | **T** (`cryptography` ya está en contecflow) |
| Reproducir y explicar diferencias | `services/replay.py` | 223 | Por qué el número del trimestre pasado ya no cuadra | **T** (fase 2) |
| Causa raíz | `services/rootcause.py` | 395 | Qué explica que la métrica se haya movido | **T** (modo `explain`) |
| Proyección, anomalías, previsión | `services/proyeccion.py`, `anomalias.py`, `forecast.py` | 416 | Tendencia y media móvil; anomalías sin umbral manual | **T**, y **sustituye** a las implementaciones duplicadas de contecflow (§3) |
| Narrativa | `services/narrative.py` | 39 | Resumen ejecutivo en el idioma de la pregunta | **Fusionar** con `bi_storytelling.py` |
| Respuestas validadas | `services/answers.py`, `query_examples.py`, `corrections.py`, `saved_search.py` | 603 | Reutiliza respuestas certificadas, correcciones y ejemplos | **T** (sustituye `ask_banco.py`) |
| Deriva de calidad y benchmark | `services/drift.py`, `quality_metrics.py`, `benchmark.py` | 465 | Calidad medida con los datos del cliente | **T** (fase 2) |
| Conversación | `services/conversation_repo.py`, `models/conversation.py` | 221 | Historial y contexto heredado | **A** (sustituye `ask_memoria.py`) |
| Paneles y teselas | `services/dashboards_repo.py`, `models/dashboard.py` | 413 | Una respuesta fijada como tesela | **Fusionar** con los paneles de contecflow (§3) |
| Consultas programadas y monitores | `services/scheduled_query.py`, `monitors.py`, `scheduler.py` | 1.064 | Re-ejecutar y avisar | **Fusionar** con `scheduled_reports` y alertas (§3) |
| Pre-agregados | `services/preagregados.py` | 481 | Responder desde un resumen | **A** (fase 2; sustituye al ETL a DuckDB si se decide, D1) |
| Elegir fuente y cruzar fuentes | `services/elegir_fuente.py`, `motor_cruce.py`, `cruces_guardados.py` | 997 | Varias fuentes | **N**: contecflow tiene una sola fuente |

### 1.5 Dependencias externas del núcleo

- **Ya están en contecflow:** `fastapi`, `sqlalchemy`, `pandas`, `numpy`, `duckdb`, `cryptography` y `openpyxl`.
- **Nueva imprescindible:** `sqlglot` (compilador, validador y verificación).
- **No se traen:**
  - `langgraph`: se sustituye por una máquina de estados propia.
  - `anthropic`: se usa el `call_ai` agnóstico de contecflow.
  - `asyncpg`: contecflow es síncrono.
  - `polars`, `oracledb`, `pymysql`, `duckdb-engine`, `pymupdf` y `langgraph`: solo las usan conectores o RAG.

### 1.6 API y pantallas del origen (referencia)

**API.** Rutas del núcleo por fichero de `api/`:

| Fichero | Rutas | Fichero | Rutas |
|---|---|---|---|
| `catalog.py` | 20 | `ask.py` | 3 (más WebSocket `/api/chat`) |
| `receipts.py` | 6 | `dashboards.py` | 14 |
| `rootcause.py` | 7 | `analytics_extra.py` | 7 |
| `schedules.py` | 14 | `monitors.py` | 6 |
| `feedback.py` | 5 | `conversations.py` | 4 |
| `benchmark.py` | 6 | `governance.py` | 25 (casi todo autenticación y organización: **N**) |

**Pantallas.** `/chat`, `/catalog`, `/dashboards`, `/insights`, `/reports`, `/narrate`, `/benchmark` y
`/governance`. Componentes con la anatomía de una respuesta: `AssistantMessage`, `ChartRenderer` (604), `Receipt`
(222), `HowPanel` («cómo se ha calculado», 257), `Explicacion`, `Aclaracion`, `FollowUps`, `Feedback`, `Proyeccion`,
`Fallo` y `Vacio`.

### 1.7 Lo que depende del multitenant, la autenticación o las fuentes propias del origen (no se trae)

| Pieza | Fichero(s) | Motivo |
|---|---|---|
| Tenancy | `security/tenancy.py` (362), `TenantMixin.tenant_id` sin FK | Su multitenant. Contecflow tiene `organization_id` con FK, `TenantSession` y RLS (`app/db/rls.py`) |
| Autenticación y tokens | `security/*` (1.709: SSO, SCIM, TOTP, sesiones, scopes, modo federado) | Contecflow tiene la suya |
| Aplicaciones anfitrionas | `services/apps.py`, `models/application.py`, `instancias.py`, `tenant_router.py` | Solo servían para incrustar el origen en otros productos |
| Fuentes y acceso a fuentes | `models/source.py`, `source_access.py`, `services/sources_repo.py`, `acceso_fuentes.py` | En contecflow la única fuente es su propia base |
| Pasarela de modelos | `models_llm/*` (1.435) | Se usa `ai_provider_service` (tope de gasto y guardarraíles incluidos) |
| Medición y plazas | `services/metering.py`, `seats.py`, `limits` de facturación | Contecflow ya mide el gasto de IA (`ai_provider_service/gasto.py`) |
| RAG documental, referencias externas, buscadores | `retrieval.py`, `rag_answer.py`, `reordenar.py`, `corpus.py`, `referencias_externas.py`, `buscadores.py`, `indice_propio.py`, `ingestion/*`, `stores/pgvector.py` | Fuera del núcleo de BI. Nexus ya tiene su base de conocimiento |
| Integraciones salientes | `webhooks.py`, `slack.py`, `teams.py`, `correo.py`, `avisos_push.py`, `complemento_excel.py`, A2A, MCP, SDK | Contecflow tiene `entrega_saliente`, MCP propio (21 herramientas) y Teams |
| Acciones con aprobación | `services/actions.py`, `aprobaciones.py`, `agent_policy.py` | Contecflow tiene su motor de aprobaciones y los pasos aprobables de Nexus |
| Cumplimiento y auditoría propios | `services/compliance.py` (1.313), `audit.py`, `audit_archive.py`, `retention.py`, `core/hashchain.py` | Contecflow ya los tiene: cadena de auditoría, `retencion.py` con bloqueo legal, informe de cumplimiento, RGPD |

---

## 2. Inventario medido del BI y la analítica de contecflow

### 2.1 Servicios

| Grupo | Ficheros | Líneas | Qué hace |
|---|---|---|---|
| `app/services/metrics/` | 21 | 5.375 | Catálogo de **110 métricas** en Python (`@register_metric`). Hay 114 decoradores: 4 ids registrados dos veces (`absences_by_type`, `absences_by_person`, `sprint_completion_rate`, `tasks_by_status`). La ficha de cada métrica (`CATALOGUE`, 26 categorías) vive en el endpoint (`analytics.py:47-790`). Sin LLM |
| `app/services/olap/` | 4 | 1.203 | Estrella DuckDB: 5 dimensiones, 4 hechos y `etl_runs`. ETL nocturno global a las 01:00. `query_engine` (699) tiene respaldo en PostgreSQL |
| `bi_*` (raíz) | 20 | 7.819 | Inteligencia (ML, presets, plantillas), entrega programada, constructor v2, RGPD de BI, constructor de consultas, exportación, incrustado, plataforma, tokens, ETL, O365, gobierno, marcadores, versionado, colaboración, narrativa LLM (`bi_storytelling`), anomalías, entrega condicional y previsión |
| `bi_collaboration_service/` | 7 | 1.197 | Comentarios, compartir, versiones y avisos de paneles |
| `bi_smart_alerts/` | 15 | 2.622 | 133 métricas de alerta y sus resolutores |
| Ask-the-Data | `ask_the_data.py` 704, `ask_memoria.py` 152, `ask_banco.py` 113, `ask_verificacion.py` 172, `ask_valores_reales.py` 172 | 1.313 | Pregunta→SQL→DuckDB con `_SCHEMA_HINT` fijo, `validate_sql` (solo SELECT, `ALLOWED_TABLES`, LIMIT 200), vistas temporales filtradas por empresa, verificación, banco de ejemplos y un `_fallback_sql_for_question` escrito a mano |
| Analítica general | `analytics_service.py` 464, `adhoc_analytics_service.py` 404 | 868 | Caché Redis con respaldo en memoria, ad-hoc, drilldown y filtro cruzado |
| Informes y paneles | `scheduled_reports.py` 447 (más `_compat` 95), `report_builder_service.py` 875, `report_pdf_service.py` 510, `dashboard_service.py` 483, `exportador_tabular.py` 151, `m365_bi_embed_service.py` 757, `billing_reports_service/` 2.162, `billing_reports/` 406 | ≈ 5.900 | Informes programados, constructores, PDF, KPIs, exportación y M365 |
| Analítica de dominio | `resource_analytics` 621, `customer_health` 299, `evm` 299, `profitability` 425, `evolucion_del_margen` 159, `margen_de_proyectos` 204, ML 1.007, `trabajos_de_fondo` 440 | ≈ 3.450 | Cálculos de dominio. **Se mantienen**: son la fuente de verdad que el catálogo expone |
| Motor semántico (`semantic_engine_service` 720, `semantic_classifier` 1.021) | 2 | 1.741 | **Asignación de tickets y tareas**, no BI. **Fuera de alcance** |
| Nexus | `ai_chat/` 26 ficheros 3.933, `ai_tools.py` 350 | 4.283 | Chat y agente. 39 herramientas, 28 de lectura con consultas ORM fijas. **No usa** Ask-the-Data, OLAP ni el catálogo |
| Conectores | `app/services/conectores/` | 1.075 | `anfitrion` 422 (común), `gestor documental externo (retirado)` 284, el del origen 180, `fichas` 113, `estado` 75 |

### 2.2 Endpoints

| Fichero | Rutas | Capacidad dominante |
|---|---|---|
| `analytics.py` | 23 | `analitica.usar`, `.ver` y `.gestionar`; superadmin para `olap/refresh` |
| `analytics_extended.py` | 9 | `analitica.ver` y `.responsables` |
| `dashboard.py` | 8 | `panel.*` |
| `report_builder.py` | 6 | `informes.gestionar` |
| `billing_reports.py` | 10 de informes (de 35) | `facturacion.gestionar` |
| `bi_*` (19 ficheros) | 176 | `bi.usar`, `.gestionar` y `.administrar` |
| `predictions.py`, `predictive_observability.py`, `m365_bi.py`, `resource_forecast.py` | 20 | varias |
| `conectores.py` | 11 del origen más 2 comunes | `integraciones.usar` |
| `ai_chat.py` (Nexus) | 14 | `ia.usar` e `ia.gestionar`; montado dos veces en `ai_domain.py` |

Total de BI y analítica estricta: **≈ 247 rutas**.

Capacidades (`app/core/capacidades.py`, 452 líneas): `analitica.ver`, `.gestionar`, `.responsables` y `.usar`;
`bi.administrar`, `.gestionar` y `.usar`; `informes.programar`, `.gestionar` y `.usar`; `panel.administrar` y
`.gestionar`; `datos.plataforma`; `exportar.*`.

### 2.3 Tablas

- **BI (ORM, todas con `organization_id` NOT NULL):**
  - `dashboard_comments`, `dashboard_versions`, `dashboard_shares`, `dashboard_notifications`, `dashboard_widgets`.
  - `bi_tokens`.
  - `ask_data_examples` (migración 139), `ask_data_conversations` y `ask_data_turns` (migración 207).
  - `report_definitions` y `scheduled_reports`.
  - `ml_models` y `ml_prediction_logs`.
  - `saved_filters`.
- **Instantáneas:** 9 tablas.
- **DuckDB:** 9 tablas.
- **JSON en `app_settings`:** ≈ 15 claves `bi.*`.
- **Retención ya existente:** `ask_data_conversations` (`app/db/bloqueo_legal.py:492`), `ai_conversations` (368) y
  `connector_calls` (372).

### 2.4 Pantallas

**Núcleo de BI e IA:**

| Pantalla | Ruta | Líneas |
|---|---|---|
| `BIPage` | `/executive` | 172 |
| `DataExplorerPage` | `/data-explorer` | 41 |
| `PreguntarALaEmpresaPage` | `/ask-company` | 352 (origen) |
| `NexusAgentPage` | | 514 |
| `NexusAssistPanel` | | 308 |
| `AskDataWidget` | | 249 |
| `BIProjectDetailPage` | | 413 |
| `DataPlatformPage` | | 188 |
| `DataGovernancePage` | | 483 |
| `PredictionsPage` | | 48 |
| `ReportsPage` más `reportes/*` | | 1.186 |
| `ReportBuilderPage` | | 620 |
| `ExportsPage` | | 180 |

**Paneles de dominio:** 19 más (finanzas, proyectos, equipo, trabajo, soporte, EVM, rentabilidad…).

**Componentes:** `components/bi/` tiene 16 `.tsx` (3.499 líneas).

**i18n:** ≈ 2.100 líneas por idioma en los grupos de BI, con deriva entre idiomas medida: `bi` tiene 122 claves en
es y 143 en en/zh; `reports` 31 frente a 40.

### 2.5 Tareas programadas y caché

| Tarea | Cuándo |
|---|---|
| `olap-nightly-etl` | 01:00 |
| `run-scheduled-reports` | cada hora |
| `bi-scheduled-delivery` | cada hora, :45 |
| `bi-kpi-push` | cada 5 minutos |
| `bi-ml-retrain` | |
| `ml-model-retrain` | |
| `predictive-model-eval-retrain` | |
| `analytics-snapshot` | |
| `semantic-retrain-profiles` | |
| `sincronizar_conectores_etl` | |

Caché: Redis con respaldo en memoria (`analytics_service`) y una caché de 1 h en `bi_storytelling`.

### 2.6 Duplicidades internas que ya existen (medidas)

| Qué se repite | Cuántas veces |
|---|---|
| Vías de pregunta | 4 |
| Catálogos de métricas | 4 (110, 133, 7 y las del origen) |
| Motores de informes programados | 3 |
| Constructores de informes | 4 |
| Constructores visuales de consultas | 2 |
| Gobierno de datos | 2 claves para el mismo linaje |
| Versionado de datasets | 2 |
| Colaboración en paneles | 2 |
| Rutas de conectores ETL | 3 |
| Previsión | **6 implementaciones** |
| Anomalías | 2 |
| Motores de alertas | 3 |
| Exportadores | 6 |
| Formas de incrustar | 3 |
| Caminos de KPIs | 3 |

---

## 3. Matriz de solapes y decisión

S = sustituir (lo viejo se borra), F = fusionar (queda uno, con lo mejor de ambos), M = mantener.

| Pieza de contecflow | Pieza del núcleo del origen | Decisión | Motivo |
|---|---|---|---|
| Ask-the-Data: `ask_the_data.py` y su widget `AskDataWidget` | Flujo de pregunta (§1.1), compilador y verificación | **S** | El de contecflow tiene un esquema fijo de 9 tablas, un `_fallback_sql` escrito a mano y depende del OLAP. El nuevo trabaja sobre la capa semántica por empresa y añade aclarar, recibo, confianza y gráfico con lista blanca. Las rutas `/analytics/ask*` se reapuntan al motor durante una versión y después se borran |
| `ask_memoria.py` más `ask_data_conversations` y `ask_data_turns` | `conversation_repo` | **S** con migración de datos | Las conversaciones existentes pasan a `analitica_conversaciones` y `analitica_preguntas` |
| `ask_banco.py` más `ask_data_examples` | `answers`, `query_examples` y `corrections` | **S** con migración de datos | El banco pasa a `analitica_ejemplos` (validadas, correcciones y certificadas) |
| `ask_verificacion.py` | `verification.py` más `verification_idiomas` | **S** | El nuevo cubre 10 comprobaciones frente a 5, y los patrones van por idioma como datos (es/en/zh) |
| `ask_valores_reales.py` | `valores_reales` más `perfilar_valores` | **S** | |
| «Preguntar a la empresa» (`/ask-company`, conector externo) | Pantalla nativa del motor | **S** | Se borra el conector (§4). La ruta pasa a la pantalla nueva (D7) |
| Catálogo de 110 métricas en Python más `CATALOGUE` en el endpoint | Métricas certificadas (`analitica_metricas`, compilador) | **F** | Un solo catálogo por empresa con dos tipos: **declarativa** (expresión sobre una entidad semántica, compilada, con huella) y **calculada** (el handler Python registrado, para las que no caben en una expresión: burnout, previsión, margen). Las fichas salen del endpoint a datos (YAML de semilla, es/en/zh). Se arreglan los 4 ids duplicados. `GET /analytics/query/{id}` se conserva como alias de `POST /analitica/metricas/{id}/consultar` |
| 133 métricas de `bi_smart_alerts` | Catálogo único y monitores | **F** | Las alertas eligen métrica del catálogo único. Los resolutores que repiten métricas del catálogo se borran y los que no, pasan a métricas calculadas |
| OLAP DuckDB más ETL nocturno | Vistas semánticas en PostgreSQL más pre-agregados | **S** (recomendado, **D1**) | Una sola copia de los datos, RLS real, sin el desfase de hasta 24 h y sin un fichero compartido entre empresas. Los pre-agregados (tablas PostgreSQL con `organization_id`) cubren el rendimiento. `query_engine` ya tiene respaldo PostgreSQL (`_pg_*`). Si D1 = mantener, el motor puede ejecutar contra DuckDB con el mismo aislamiento que hoy |
| `DataExplorerPage` (Ask-the-Data, constructor visual, estado del almacén) | Pantallas de preguntar y catálogo | **S** | El explorador pasa a ser la pantalla del motor: preguntar, catálogo y métricas |
| `bi_query_builder_service` más plantillas de `bi_intelligence` (2 constructores visuales) | Compilador de métricas (intención estructurada) | **S** | El constructor visual pasa a ser un formulario que arma una `MetricQuery` y la compila. Quedan cero constructores con SQL propio |
| `semantic_engine_service` y `semantic_classifier` | — | **M** | Es la asignación de tickets, no BI. Se cambia su texto de menú para no confundirlo con la capa semántica |
| `bi_storytelling.py` | `narrative.py` | **F** | Una narrativa que recibe filas del motor (y no KPIs OLAP), en el idioma de quien pregunta |
| `scheduled_reports`, `bi_report_delivery_service` y `bi_conditional_delivery` | `scheduled_query` más `monitors` | **F** en uno | Queda la tabla `scheduled_reports` como única, ampliada para ejecutar una pregunta guardada o una métrica. «Solo si cambia» es una opción de la entrega, no otro motor |
| 4 constructores de informes (`report_builder`, `bi_report_builder_v2`, presets de `bi_intelligence`, `report-catalog` de facturación) | Respuestas fijadas y exportación del motor | **F** (fase F5) | Un generador de informes sobre métricas del catálogo. Los presets pasan a ser métricas y preguntas guardadas |
| Paneles: `dashboard_service`, `dashboard_widgets`, layout de v2 | Paneles y teselas | **F** | La tesela puede ser una métrica del catálogo o una respuesta fijada (con su recibo). Las tablas `dashboard_*` de colaboración **se mantienen** |
| `bi_collaboration_service` y `bi_dashboard_collab_service` | — | **F** (F5, interna) | Duplicidad propia, no del origen. Se resuelve en la misma ronda porque toca los paneles |
| `bi_governance` y `bi_platform` (gobierno y versionado), `bi_data_versioning` | Huella de versión, linaje del catálogo (`discovery`) | **F** | Linaje y sensibilidad de campo pasan a vivir en el catálogo (`analitica_columnas.sensibilidad`). Desaparecen las claves `bi.governance.*` y `bi.phase3.governance.*` |
| Previsión (6) y anomalías (2) | `proyeccion`, `anomalias` y `forecast` | **F** en un servicio | Queda `analitica/proyeccion.py` (tendencia, media móvil, Prophet si está instalado) y `analitica/anomalias.py`. `ml_trainer` (sobrecoste) **se mantiene**: es un modelo de dominio, no una previsión de serie |
| `bi_export_service`, `exportador_tabular`, CSV de `report_builder`, CSV de `analytics_extended` | `export.py` | **F** | Un exportador (CSV, XLSX, PDF, PPTX). `m365_bi` y `pdf_export_service` lo usan |
| `bi_embed_service`, `bi_tokens_service` y `m365_bi_embed` | — | **M** (revisar en F5) | Sin equivalente en el núcleo traído |
| `bi_gdpr_service` | GRC del motor | **F** | El RGPD de BI se une al RGPD general (copia y supresión incluyen las preguntas) |
| Nexus: 28 herramientas de lectura con consultas ORM fijas | `ejecutar` más pregunta→SQL | **F** | Nexus gana 3 herramientas: `consultar_metrica`, `preguntar_datos` y `explicar_cambio` (§5.9). Las herramientas de lectura **operativa** (estado de un proyecto, tareas vencidas…) se mantienen. Las agregadas (`get_dashboard_summary`, `get_profitability`, `get_pipeline`, `get_budget_status`) se reapuntan al catálogo, para que Nexus y BI den **la misma cifra** |
| `analytics_service` (caché) | Caché por empresa del motor | **F** | Una caché (Redis con respaldo en memoria) con clave `org:huella_métrica:filtros` |
| Paneles de dominio (finanzas, EVM, rentabilidad…) | — | **M** | Son pantallas de dominio. En F5 se cambian para leer del catálogo cuando la métrica exista |

---

## 4. Restos del origen en contecflow (para eliminar)

**Estado: hecho el 29-11-2026 (fase F0).** Conector, rutas, ajustes, credencial, CSP, pantalla `/ask-company` (redirige a `/preguntar` desde F3), i18n, docs y tests retirados; migración `216_retira_conector_ext`; test estructural `tests/test_sin_producto_de_origen.py`. Lo que sigue es el inventario de lo que se borró.

Medido con `git grep -n -i "producto de origen"`: **238 apariciones en 64 ficheros**. Se borra todo, salvo lo que es
común con gestor documental externo (retirado), que se recorta.

### 4.1 Código backend

| Fichero:línea | Qué es | Acción |
|---|---|---|
| `app/services/conectores/producto de origen.py` (180 líneas, 24 apariciones) | Cliente del conector | **Borrar fichero** |
| `app/services/conectores/anfitrion.py:1,18,92,95,103,105,244` | Producto `producto de origen` y su rol de analista | Quitar el producto y sus textos; el cliente común se queda para gestor documental externo (retirado) |
| `app/services/conectores/__init__.py:1` | Docstring | Texto |
| `app/api/v1/endpoints/conectores.py:1,23,182,222-298` | 11 rutas `/conectores/producto de origen/*` | Borrar las rutas |
| `app/api/v1/routers/platform.py:61` | Etiqueta OpenAPI | Texto |
| `app/core/config.py:615,625-628,632` | `producto de origen_ANALYST_ROLES`, `_ASK_TIMEOUT_SECONDS`, `_HANDOFF_ENABLED`, `_EMBED_ORIGINS` | Borrar los ajustes |
| `app/services/settings_service/_catalogo.py:345,353,354,360` | Ajustes en el catálogo de Configuración | Borrar las filas y el texto de `CONECTOR_TIMEOUT_SECONDS` |
| `app/main.py:917-919` | CSP: orígenes incrustables | Borrar |
| `app/services/integration_credentials_service.py:77-78` | Credencial `producto de origen` | Borrar la entrada, más una migración que borre las credenciales guardadas con esa clave |
| `app/services/integration_test_service.py:353,358,384` | Prueba de conexión | Borrar |
| `app/models/conectores.py:1,29` | Comentario `producto` | Texto. Una migración borra las filas de `conector_llamadas` con `producto='producto de origen'` (D5) |
| `app/core/abac_registry.py:196` | Comentario | Texto |
| `app/worker.py:271` | Comentario | Texto |
| Comentarios «lo que el origen tenía»: `app/db/cadena_auditoria.py:1`, `app/services/retencion.py:1`, `informe_de_cumplimiento.py:3`, `ask_banco.py:1`, `ask_memoria.py:3`, `ask_the_data.py:493`, `ask_valores_reales.py:3`, `ask_verificacion.py:3`, `mcp_service.py:3,16`, `ai_provider_service/gasto.py:103`, `auth_service/sso.py:159,184`, `api/v1/routers/auth_sso.py:394`, `models/ai_chat.py:492` | Atribución en comentarios | Reescribir neutro (los `ask_*` se borran en F4) |
| `alembic/versions/137_*:3`, `139_*:3`, `140_*:3`, `141_*:1`, `207_*:3,4` | Docstrings de migraciones ya aplicadas | Cambiar solo el docstring. No cambia el esquema ni la cabeza; es seguro |

### 4.2 Frontend

| Fichero:línea | Qué es | Acción |
|---|---|---|
| `frontend/src/pages/PreguntarALaEmpresaPage.tsx` (352 líneas; 2,6,11,104,175,176) | Pantalla del conector | **Borrar.** La sustituye la pantalla del motor |
| `frontend/src/components/conectores/MetricasIncrustadas.tsx` (90) y `AnomaliasDeMetrica.tsx` (86) | Métricas y anomalías incrustadas | **Borrar.** Las sustituyen las teselas de métrica del motor |
| `frontend/src/components/conectores/EstadoDeConectores.tsx:2` | Estado común | Quitar el producto |
| `frontend/src/components/bi/AskDataWidget.tsx:229,235-244` | Botón «Pasar a…» | Borrar (y el widget entero en F4) |
| `frontend/src/pages/BIPage.tsx:122` | Bloque de métricas incrustadas | Borrar |
| `frontend/src/services/api/conectores.ts:2,31,45,59,85-100` | Cliente API | Borrar las funciones |
| `frontend/src/services/api/_core.ts:38` | `RUTAS_DE_IA` | Quitar `producto de origen` y añadir `analitica` |
| `frontend/src/services/api/settings.ts:62` | Tipo de credencial | Borrar |
| `frontend/src/pages/settings-sections/SettingsAdvancedSections.tsx:80` | Etiqueta de la sección | Texto |
| `frontend/vite.config.js:81-82` | CSP `connect-src` con `producto de origen_EMBED_ORIGINS` | Borrar |
| `frontend/src/App.tsx:125,150,184,606`, `components/layout/menuLateral.tsx:58,185`, `permisos/navegacion.ts:39` | Ruta `/ask-company` | Reapuntar a la pantalla nueva o renombrar la ruta (D7) |
| `frontend/src/__tests__/chatEnVivoYChatUnico.test.ts:81`, `disenoSinEmojis.test.ts:30` | Listas que nombran la pantalla | Actualizar |
| `frontend/src/__tests__/BIPage.test.tsx:32` | Test | Ajustar |

**i18n**, en los tres idiomas (15 líneas en cada uno):

| Idioma | Líneas |
|---|---|
| `es.mjs` | 13573, 17076-17112, 25121-25136, 25507-25511 |
| `en.mjs` | 14136, 17569-17605, 25614-25629, 26000-26004 |
| `zh.mjs` | 14147, 17580-17616, 25621-25636, 26007-26011 |

Afecta a los grupos `rt_conectores`, la pantalla «preguntar a la empresa», los ajustes y las métricas incrustadas.
Acción: borrar las claves y crear las del motor (§5.11).

### 4.3 Documentación, tests y configuración

| Fichero:línea | Acción |
|---|---|
| `README.md:631,1272,1337-1441` (§9.5 «Conectores con gestor documental externo (retirado) y …»), `3976` | Reescribir §9.5 solo con gestor documental externo (retirado) y añadir la sección del motor analítico |
| `docs/REFERENCIA_DE_AJUSTES.md:596,604-607,1113,1121,1122,1136` | Borrar las filas |
| `docs/seguridad/entrada_y_salida.md:39` | Quitar el producto |
| `docs/integraciones/pruebas_de_conexion.md:51` | Quitar el producto |
| `docs/auditoria/2026-11-22/02_servicios_a_l.md:177`, `04_frontend_paginas_ux.md:121`, `04b_frontend_paginas_f_z.md:82`, `05_frontend_componentes_docs_tests.md:210`, `ESTADO_Y_COLA.md:46` | Informes históricos de auditoría. Reescribir la mención como «conector externo de analítica (retirado)» (D6) |
| `.env.example:821` | Quitar `producto de origen_*` |
| `tests/test_conectores_contec_2026_11.py` (436 líneas; 16 apariciones) | Quitar los casos del origen y conservar los de gestor documental externo (retirado) |
| `tests/test_conectores_y_semantico_2026_11_23.py` (505; 9 apariciones en 275-333) | Quitar los casos del origen |
| `tests/test_env_example_sincronizado.py:27`, `test_guardas_deniegan.py:286`, `test_mcp_2026_11.py:1`, `test_sso_oidc_y_passkeys.py:3`, `test_tope_de_gasto_ia_2026_11.py:1` | Ajustar o quitar la mención |

### 4.4 BPM y GRC

- **BPM:** `docs/BPM.md` no lo menciona (0 apariciones). El catálogo `bpmn_process_service.py` tampoco.
- **GRC:**
  - Retención: tipo `connector_calls` (`app/db/bloqueo_legal.py:372`). Se queda para origen.
  - Datos ya guardados: filas de `conector_llamadas` y credenciales en `integration_configs`. Se borran con la
    migración de F0 (D5).
  - **Registro de auditoría:** las entradas pasadas que nombran al origen **no se tocan**, porque romperían la
    cadena de huellas (`app/db/cadena_auditoria.py`). Ver D5.

---

## 5. Diseño del módulo en contecflow

### 5.1 Nombre y ubicación

Nombre funcional: **Motor analítico** (`analitica`). En la interfaz: «Preguntar a los datos» y «Métricas». Nada
lleva el nombre del origen.

| Capa | Ubicación |
|---|---|
| Backend | `app/services/analitica/` (paquete) |
| Modelos | `app/models/analitica.py` |
| Router | `app/api/v1/endpoints/analitica.py`, montado en `routers/delivery.py` con prefijo `/analitica` |
| Semilla | `app/data/analitica/` (entidades, columnas, métricas, glosario y patrones de verificación; YAML con textos es/en/zh) |
| Frontend | `frontend/src/pages/analitica/` y `frontend/src/components/analitica/` |

Paquete backend (estimación ≈ 9.500 líneas, frente a las ≈ 16.200 del origen, sin multitenant, fuentes ni async):

```
analitica/
  catalogo/      repositorio.py, semilla.py (sincroniza YAML→empresa), curador.py, relaciones.py, perfilado.py
  metricas/      compilador.py, uniones.py, validador.py, version.py, ejecutar.py, calculadas.py (puente al registro Python)
  sql/           politica.py (AST: solo SELECT, entidades permitidas, filtro de empresa), validar.py, sesion.py (solo lectura), coste.py
  pregunta/      flujo.py (máquina de estados), planificador.py, prompts.py, contexto.py, esquema.py, aclarar.py,
                 guardarrail.py, verificacion.py, valores_reales.py, limites.py, llm_json.py
  salida/        graficos.py (lista blanca), recibos.py (Ed25519), confianza.py, narrativa.py, exportar.py
  explicar/      causa_raiz.py, proyeccion.py, anomalias.py, repeticion.py
  mejora/        ejemplos.py (validadas/correcciones/certificadas), valoraciones.py, deriva.py, banco_pruebas.py
  servicio.py    fachada única: preguntar(), consultar_metrica(), explicar_cambio(), catálogo() — la usan API, Nexus, MCP, informes y alertas
```

### 5.2 Modelo de datos

Todas las tablas llevan `organization_id String(36) FK organizations CASCADE NOT NULL, index`. La política RLS se
genera sola (`app/db/rls.py::aplicar` se ejecuta en cada `upgrade`).

Migración: **una**, `215_motor_analitico` (o la siguiente libre al empezar; una sola cabeza de Alembic).

| Tabla | Contenido clave | Sustituye a |
|---|---|---|
| `analitica_entidades` | `clave` (p. ej. `imputaciones`), `vista` (nombre de la vista semántica), `etiqueta_i18n` (JSON es/en/zh), `descripcion_i18n`, `columna_fecha`, `activa`, `origen` (`semilla` o `empresa`), `version_semilla` | `_SCHEMA_HINT` y `ALLOWED_TABLES` |
| `analitica_columnas` | `entidad_id`, `columna`, `tipo`, `descripcion_i18n`, `value_map` (JSON), `unidad`, `sinonimos`, **`sensibilidad`** (`publica`, `interna`, `personal` o `salarial`), `capacidad_requerida` (opcional), `valores_perfilados` (JSON, con fecha) | `semantic_rules` del origen y la sensibilidad de `bi_governance` |
| `analitica_relaciones` | `entidad_origen`, `columna_origen`, `entidad_destino`, `columna_destino`, `cardinalidad`, `origen` (`fk`, `medida` o `manual`) | relaciones del origen |
| `analitica_glosario` | `termino`, `definicion_i18n`, `alias`, `entidad_id` (opcional) | `glossary` |
| `analitica_metricas` | `clave`, `etiqueta_i18n`, `descripcion_i18n`, `categoria`, `tipo` (`declarativa` o `calculada`), `expresion`, `entidad_base`, `dimensiones`, `filtros_defecto`, `grano`, `grafico_defecto`, `handler` (si es calculada), `estado` (`borrador`, `certificada` o `retirada`), `version` (huella), `certificada_por`, `certificada_en`, `validada_en`, `propietario_id`, `origen` | `CATALOGUE`, `METRICS_OWNERSHIP`, `metrics` del origen |
| `analitica_conversaciones` | `user_id`, `titulo`, `canal` (`pantalla`, `nexus`, `mcp` o `informe`), `idioma` | `ask_data_conversations` |
| `analitica_preguntas` | `conversacion_id`, `user_id`, `pregunta`, `modo`, `plan` (JSON), `sql`, `metrica_id` y `metrica_version`, `filas`, `estado` (`ok`, `vacio`, `aclarar`, `error` o `rechazada`), `motivo_rechazo`, `verificacion` (JSON), `confianza`, `grafico` (JSON), `tokens`, `coste`, `ms`, `recibo_id` | `ask_data_turns` |
| `analitica_recibos` | `pregunta_id`, `payload` (JSON canónico), `firma`, `formato`, `huella_datos` | recibos del origen |
| `analitica_ejemplos` | `pregunta`, `plan` o `sql`, `tipo` (`validada`, `correccion` o `certificada`), `validada_por`, `activa` | `ask_data_examples` |
| `analitica_valoraciones` | `pregunta_id`, `user_id`, `valor` (+1 o −1), `comentario` | `answer_feedback` del origen |
| `analitica_preagregados` (fase 2) | `metrica_id`, `grano`, `dimensiones`, `tabla` (física, por empresa vía columna), `actualizado_en` | ETL a DuckDB (si D1) |

**Migración de datos** (en la misma 215, idempotente):
- `ask_data_examples` pasa a `analitica_ejemplos`.
- `ask_data_conversations` y `ask_data_turns` pasan a `analitica_conversaciones` y `analitica_preguntas`.

Las tablas viejas se borran en F4, con una migración posterior y cuando el código ya no las use.

**Vistas semánticas.** Son vistas PostgreSQL `ana_v_<entidad>`, definidas en la migración, con
`security_invoker = true` (PostgreSQL 15 o superior) para que la RLS de las tablas base actúe.
- Exponen **solo** columnas descritas, con nombres de negocio estables. Si el modelo cambia, la vista absorbe el
  cambio.
- Siempre llevan `organization_id`.
- La lista de vistas sale de la semilla, no del código.

### 5.3 Capa semántica por empresa, sin código fijo

1. **Semilla de producto** (`app/data/analitica/*.yaml`): entidades, columnas, relaciones (generadas desde las FK
   de los modelos con un script, y revisadas), glosario base y las métricas declarativas equivalentes a las del
   catálogo actual. Los textos van en es/en/zh.
2. **Sincronización por empresa:** al crear la empresa y en el arranque, con el mismo patrón que
   `_sincronizar_catalogo_bpm`.
   - Inserta o actualiza las filas con `origen='semilla'` y respeta las que la empresa ha cambiado (`origen='empresa'`).
   - `version_semilla` permite saber qué empresa va atrasada.
3. **La empresa** (capacidad `analitica.catalogo`) puede:
   - renombrar y describir;
   - añadir sinónimos y `value_map`;
   - ocultar columnas o entidades;
   - definir métricas declarativas nuevas (validadas con ensayo antes de guardarse);
   - certificarlas (`analitica.certificar`).
   - El curador propone desde una frase libre. Nada se guarda sin confirmación.
4. **Métricas calculadas:** el registro Python actual (`@register_metric`) se mantiene como implementación de las
   que no caben en una expresión. La fila de `analitica_metricas` las describe y gobierna (estado, propietario,
   certificación). Las ids duplicadas se arreglan.
5. **Parámetros** (umbral de frescura, filas máximas, tiempo máximo, coste máximo, reintentos, modelo por tarea):
   ajustes por empresa en el grupo `analitica` del catálogo de Configuración, con valor por defecto en `config.py`.
   Ninguno está escrito en el código.

### 5.4 Seguridad del SQL generado

La defensa va en capas. Ninguna depende de que el modelo se porte bien.

1. **Preferir métrica a SQL.** Si la pregunta cabe en una métrica certificada, el modelo devuelve una intención
   (`MetricQuery`) y el **compilador** genera el SQL. El modelo no escribe SQL.
2. **SQL libre (modo `sql`):** solo si la empresa lo permite (ajuste `ANALITICA_SQL_LIBRE`, encendido por defecto)
   y el usuario tiene `analitica.preguntar`. La política AST (sqlglot):
   - una única sentencia `SELECT` o `WITH … SELECT`;
   - sin DDL ni DML, sin `INTO`, sin funciones de una lista de denegación (`pg_*`, `dblink`, `lo_*`, `copy`,
     `set_config`, `current_setting`…) ni comentarios;
   - **solo** las vistas `ana_v_*` activas para la empresa y columnas visibles para quien pregunta;
   - la política **reescribe el árbol** para añadir `organization_id = :org` a cada referencia de vista (defensa por
     si la RLS no está armada: `rls.estado()`);
   - `LIMIT` forzado a `ANALITICA_FILAS_MAX`.
3. **Sesión de ejecución** (`sql/sesion.py`), en conexión propia por pregunta:
   - `SET TRANSACTION READ ONLY`;
   - `SET LOCAL statement_timeout` (ajuste por empresa);
   - `SET LOCAL app.tenant = :org` (RLS);
   - `SET LOCAL ROLE contecflow_analitica`: rol sin login, con `SELECT` **solo** sobre `ana_v_*`, creado en la
     migración igual que `rls.crear_rol`. Si el despliegue no tiene el rol, se ejecuta igual con las capas 2 y 3 y
     Admin muestra el aviso.
4. **Coste:** `EXPLAIN (FORMAT JSON)` antes de ejecutar. Si `Total Cost` supera `ANALITICA_COSTE_MAX`, se rechaza
   con un motivo legible. Cada pregunta pasa por el tope de gasto de IA de la empresa (`ai_provider_service/gasto.py`)
   y por un límite de preguntas por usuario y minuto.
5. **Columnas y filas por persona:**
   - Las columnas `personal` y `salarial` solo salen con la capacidad correspondiente (`analitica.datos_personales`;
     para costes salariales, la misma que `UserCostsPage`). Si no, se enmascaran o se rechaza la pregunta.
   - Las filas se acotan con las reglas ABAC existentes (`app/core/abac_registry.py`). Un usuario sin `analitica.ver`
     ve solo sus proyectos, igual que hoy los handlers con `project_ids` y `user_id`. El alcance aplicado va en el
     recibo.
6. **Contenido no confiable:** los valores de las filas que vuelven al modelo (para la narrativa) se envuelven como
   datos y no como instrucciones, y pasan por los guardarraíles de `call_ai`.

### 5.5 Capacidades

Se añaden en `app/core/capacidades.py`, con sonda y módulo `reports`:

| Capacidad | Roles por defecto | Para qué |
|---|---|---|
| `analitica.preguntar` | INTERNOS | Preguntar en lenguaje natural (pantalla y Nexus) |
| `analitica.metricas` | INTERNOS | Consultar métricas certificadas |
| `analitica.catalogo` | ADMIN_PM | Editar la capa semántica y crear métricas en borrador |
| `analitica.certificar` | ADMIN | Certificar y retirar métricas. SoD: no puede certificar quien la creó, si `grc_sod` lo exige |
| `analitica.datos_personales` | ADMIN_RRHH | Ver columnas `personal` y `salarial` |
| `analitica.auditar` | ADMIN | Ver todas las preguntas y recibos de la empresa |

`analitica.usar` y `bi.usar` se mantienen como alias durante una versión. Las guardas viejas de `/analytics/ask*`
pasan a `analitica.preguntar`.

### 5.6 Orquestación, colas y caché

- **Síncrono para preguntar** (con streaming SSE de las fases: entendiendo, consultando, verificando, dibujando).
  Contecflow ya hace SSE en `/ai/agent/stream`.
- **Celery** (con espejo en APScheduler, como el resto) para:
  - `analitica_perfilar` (valores de columna, diaria por empresa);
  - `analitica_preagregados` (fase 2);
  - `analitica_deriva` (semanal);
  - `analitica_banco_pruebas` (bajo demanda).
  - Se despacha con `app/core/segundo_plano.py`.
- **Retiradas:** `olap-nightly-etl` (si D1); `bi-scheduled-delivery` (fusión en `run-scheduled-reports`).
- **Caché por empresa:** Redis con respaldo en memoria. Clave `ana:{org}:{huella_métrica}:{hash(filtros, alcance)}`;
  TTL por métrica (`grano`), invalidada al cambiar la versión de la métrica. Sustituye a la de `analytics_service`.

### 5.7 API (`/api/v1/analitica`)

| Método y ruta | Capacidad | Qué hace |
|---|---|---|
| `POST /preguntar` (y `/preguntar/stream` SSE) | `analitica.preguntar` | Pregunta, con conversación opcional. Devuelve texto, gráfico, tabla, verificación, confianza y recibo, o una aclaración |
| `GET /conversaciones`, `GET /conversaciones/{id}`, `DELETE /conversaciones/{id}` | propio | Historial; el borrado respeta el bloqueo legal |
| `GET /metricas`, `GET /metricas/{clave}` | `analitica.metricas` | Catálogo (filtrado por capacidades) |
| `POST /metricas/{clave}/consultar` | `analitica.metricas` | Ejecución gobernada (sustituye `/analytics/query/{id}`) |
| `POST /metricas/{clave}/explicar` | `analitica.metricas` | Causa raíz del cambio |
| `POST /metricas/{clave}/proyectar`, `/anomalias` | `analitica.metricas` | Proyección y anomalías |
| `POST/PUT /metricas`, `POST /metricas/{clave}/certificar`, `/retirar` | `analitica.catalogo` y `analitica.certificar` | Gobierno de métricas |
| `GET/PUT /catalogo/entidades`, `/columnas`, `/glosario`, `/relaciones`; `POST /catalogo/curar` | `analitica.catalogo` | Capa semántica y curador |
| `GET /recibos/{id}`, `POST /recibos/{id}/verificar`, `GET /recibos/clave-publica` | propio o `analitica.auditar` | Recibo y verificación |
| `POST /preguntas/{id}/valorar`, `/corregir`, `/certificar` | propio y `analitica.catalogo` | Mejora continua |
| `POST /preguntas/{id}/repetir` | propio | Reproducir y explicar diferencias |
| `GET /auditoria` | `analitica.auditar` | Preguntas de la empresa con filtros |

Unas 30 rutas nuevas. A cambio se borran ≈ 40: `/analytics/ask*`, `/analytics/olap/*` (si D1), `/bi/query-builder`,
las rutas del conector y los duplicados de F5. Se actualiza `tests/test_guardas_de_rol.py`.

### 5.8 Pantallas (kit y diseño estándar)

Todo con el kit: `Button`, `Select`, `Input` con `label`, `SelectorDeContexto`, `FilaDeMensaje` y `EditorDeChat`
(chat único), `DashKit`, `useChartTheme`. Sin CSS propio nuevo. Pasa los vigilantes `scripts/kit_pendientes.mjs`,
`comprobarChatUnico`, `check_i18n_traducido.mjs` y la regla sin emojis.

| Pantalla o pieza | Ruta | Sustituye a |
|---|---|---|
| **Preguntar a los datos** (conversación con burbujas) | `/preguntar` (D7) | `/ask-company`, `AskDataWidget` y `DataExplorerPage` |
| Pieza `RespuestaAnalitica` | | Anatomía de una respuesta: texto; `GraficoAnalitico` (los 12 tipos de la lista blanca sobre Recharts 2 y `useChartTheme`) o tabla; «Cómo se ha calculado» (SQL o métrica, versión, uniones, alcance); verificación; confianza; «este número es frágil»; botón del recibo; seguimiento; valorar o corregir; fijar en panel; exportar |
| **Métricas** (catálogo con ficha, estado, propietario, versión, historial y consultar) | `/metricas` | Selector de métricas de `ReportsPage` y categorías del `CATALOGUE` |
| **Capa semántica** (entidades, columnas, glosario, relaciones y curador) | `/metricas/catalogo` | `DataGovernancePage` en lo de linaje y sensibilidad |
| **Auditoría de preguntas** | pestaña en `/metricas` | Nada (nuevo) |
| Tesela de métrica en paneles | `DashKit` | `MetricasIncrustadas` y los widgets KPI duplicados |
| Panel de Nexus | | Cuando la respuesta viene del motor, muestra `RespuestaAnalitica` compacta |

### 5.9 Cómo lo usa Nexus

- **Herramientas nuevas** en `app/services/ai_chat/tool_execution/schema.py` (de solo lectura, sin aprobación):
  - `consultar_metrica(clave, dimensiones, filtros, periodo, granularidad)`;
  - `preguntar_datos(pregunta)`, que ejecuta el flujo completo con el usuario y la empresa de Nexus;
  - `explicar_cambio(clave, periodo_a, periodo_b)`.
  - Ejecutor nuevo: `tool_execution/analitica.py`, que llama a `analitica.servicio` (nunca a la API por HTTP).
  - Traducción de dialectos en `ai_tools.py`.
- **Prompt** (`tool_execution/prompt.py`): para cualquier cifra agregada (totales, rankings, evolución, márgenes), la
  herramienta preferente es `consultar_metrica` o `preguntar_datos`. La respuesta de Nexus cita la métrica y la
  versión, y enlaza al recibo.
- **Reapuntar** `get_dashboard_summary`, `get_profitability`, `get_pipeline` y `get_budget_status` al catálogo. Así,
  Nexus y BI dan la misma cifra.
- **Canal `nexus`** en `analitica_conversaciones`: las preguntas de Nexus quedan auditadas igual que las de la
  pantalla.
- **MCP** (`mcp_herramientas.py`): las mismas dos herramientas de lectura, con la capacidad del token.

### 5.10 GRC

- **Auditoría:** cada pregunta deja fila en `analitica_preguntas` (pregunta, plan, SQL, alcance, resultado, coste) y
  un evento en el registro de auditoría encadenado (`analitica.preguntar`, `.consultar`, `.certificar`, `.retirar`,
  `.catalogo.cambiar`, `.rechazo`).
  - Los rechazos por la política SQL se registran con su motivo.
  - Las certificaciones guardan quién y cuándo, con SoD.
- **Recibos:**
  - Firmados con Ed25519. Clave por despliegue en el almacén de secretos; ajuste `ANALITICA_CLAVE_FIRMA`, sin valor
    fijo y con `signature: null` explícito si falta.
  - Clave pública publicada; la verificación también se puede hacer fuera.
  - Rotación de clave documentada: los recibos guardan el `kid`.
- **Retención y bloqueo legal:** tipos nuevos en `app/db/bloqueo_legal.py`:
  - `analitica_preguntas` (con sus recibos) y `analitica_conversaciones`, que sustituye a `ask_data_conversations`;
  - `analitica_valoraciones`;
  - política por empresa con vista previa, como el resto.
  - Las métricas y el catálogo **no** se retienen: son configuración.
- **RGPD:**
  - La copia de datos del interesado incluye sus preguntas, conversaciones y valoraciones.
  - La supresión las borra o anonimiza (`user_id` a NULL), salvo bloqueo legal.
  - Los recibos guardan la huella de los datos, nunca filas con datos personales.
  - Se registra el tratamiento «analítica conversacional» en el informe de cumplimiento (`informe_de_cumplimiento.py`).
- **Privilegios:** las capacidades de §5.5, la revisión de accesos (quién tiene `analitica.datos_personales` y
  `analitica.certificar`) y la SoD de certificación.
- **IA:** tope de gasto, guardarraíles y registro de uso existentes. Proveedor agnóstico.

### 5.11 i18n (es/en/zh obligatorios)

- **Grupo nuevo `analitica`** en `es.mjs`, `en.mjs` y `zh.mjs` (≈ 250 claves): pantalla, respuesta, verificación (10
  comprobaciones), confianza, recibo, aclarar, catálogo, auditoría y errores con código.
- **Fichas de métricas y entidades:** en la semilla YAML (`etiqueta_i18n`), no en el diccionario del frontend. Se
  sustituye `frontend/src/i18n/catalogoMetricas.ts`.
- **Patrones de intención de la verificación:** datos por idioma (`app/data/analitica/verificacion/{es,en,zh}.yaml`).
- **Respuesta del modelo:** en el idioma de quien pregunta (`X-Idioma`).
- **Claves que se borran:** las del origen (§4.2), `askdatawidget`, `dataexplorer` y `ask_memoria`.

### 5.12 BPM

| Proceso | Cambio |
|---|---|
| **Nuevo** `metric_certification` (categoría `admin`; es/en/zh) | Pasos: Propuesta, Ensayo y validación, Revisión de negocio, Certificación (SoD), Publicada, Revisión periódica, Retirada |
| **Nuevo** `analytics_question_review` | Pasos: Valoración negativa o corrección, Triaje, Corrección o ejemplo validado, Publicado en el banco, Deriva vigilada |
| **Ajustado** `data_governance_review` (`bpmn_process_service.py:277`) | Catalogar y clasificar incluye la sensibilidad de columnas de la capa semántica |
| `docs/BPM.md` | Contadores (procesos y pasos) y las dos fichas nuevas |

### 5.13 Documentación que hay que actualizar

| Documento | Cambio |
|---|---|
| `README.md` | §9.5 (solo gestor documental externo (retirado)); sección nueva «Motor analítico: preguntar a los datos y métricas certificadas» (uso, anatomía de la respuesta, cómo preguntar bien, límites honestos); CHANGELOG |
| Nuevo `docs/MOTOR_ANALITICO.md` (manual técnico) | Capa semántica, compilador, política SQL, sesión de solo lectura, recibos, Nexus |
| `docs/REFERENCIA_DE_AJUSTES.md` | Grupo `analitica`; quitar los ajustes del origen y `BI_*` retirados |
| `docs/seguridad/guardas_por_capacidad.md`, `empresa_obligatoria.md` (tablas nuevas), `entrada_y_salida.md`, `rutas_anonimas.md` | Capacidades, tablas y rutas nuevas o retiradas |
| `docs/WORKER_TASKS.md` | Tareas nuevas y retiradas |
| `docs/DESPLIEGUE.md` | PostgreSQL 15 o superior para `security_invoker`; rol `contecflow_analitica`; clave de firma |
| `docs/CONFIGURACION.md`, `docs/GUIA_DE_DISENO.md` | `RespuestaAnalitica` y `GraficoAnalitico` como piezas del kit |
| `docs/integraciones/MCP.md` | Herramientas nuevas |
| `setup.bat` y `setup.sh` | `sqlglot` en `requirements.txt`, rol de solo lectura y migración |

---

## 6. Plan de construcción

Las fases se ordenan para 1 a 3 agentes **sin pisarse**: cada fase tiene su lista de ficheros propios, y lo
compartido (`capacidades.py`, `es/en/zh.mjs`, `schema.py` de Nexus, `requirements.txt`, migración) lo toca un solo
agente por fase. Como pide el usuario, no hay pruebas mientras se trabaja: se escriben los tests y la **prueba
general** va al final, obligatoria.

| Fase | Contenido | Ficheros (est.) | Tablas | Agentes | Depende de |
|---|---|---|---|---|---|
| **F0 Limpieza del origen** | Todo §4: borrar el conector, rutas, ajustes, credenciales, CSP, pantalla, componentes, i18n, docs y tests. Migración de datos (credenciales y `conector_llamadas` del producto), dentro de la misma migración 215 o en una propia previa. `/ask-company` queda redirigida temporalmente a `/data-explorer` | ≈ 45 tocados, 5 borrados | 0 (borrado de filas) | **1** (Sonnet, mecánico) | nada; **en paralelo con F1** |
| **F1 Núcleo backend** | `models/analitica.py`, migración 215 (tablas, vistas `ana_v_*`, rol, migración de datos de `ask_data_*`), `catalogo/`, `metricas/`, `sql/`, semilla YAML (entidades, columnas, relaciones, glosario, métricas), sincronización por empresa, capacidades, ajustes, `sqlglot` | ≈ 30 nuevos, ≈ 3.800 líneas; 6 YAML | 10 | **1** (Opus) | — |
| **F2 Flujo de pregunta y salida** | `pregunta/`, `salida/`, `explicar/`, `mejora/`, `servicio.py`, router `/analitica`, SSE, retención, RGPD, auditoría, tests escritos | ≈ 30 nuevos, ≈ 5.000 líneas | 0 | **1** | F1 (contratos de `servicio.py` fijados al acabar F1) |
| **F3 Frontend** | Pantallas `/preguntar`, `/metricas` y `/metricas/catalogo`, `RespuestaAnalitica`, `GraficoAnalitico`, tesela de métrica, cliente `analiticaApi`, i18n `analitica` es/en/zh, rutas y menú | ≈ 18 nuevos, ≈ 3.000 líneas | 0 | **1** | Contrato de API de F2 (puede empezar con F2 si el contrato se escribe primero en `docs/MOTOR_ANALITICO.md`) |
| **F4 Sustitución e integración con Nexus** | Herramientas de Nexus y MCP; reapuntar las 4 herramientas agregadas; borrar `ask_the_data`, `ask_*`, `AskDataWidget`, `DataExplorerPage`, constructores visuales y el OLAP con su ETL (si D1); alias `/analytics/query` y `/analytics/ask`; migración que borra `ask_data_*`; previsión y anomalías unificadas; narrativa fusionada | ≈ 35 tocados, ≈ 20 borrados (≈ 4.500 líneas fuera) | −3 (más 9 DuckDB) | **1–2** (Nexus y borrados por separado) | F2 y F3 |
| **F5 Consolidar el resto del BI** | Informes programados en uno (más «solo si cambia»), constructores de informes en uno, colaboración de paneles en uno, gobierno y versionado al catálogo, exportador único, alertas sobre el catálogo único, 4 ids duplicados | ≈ 40 tocados, ≈ 12 borrados (≈ 5.000 líneas fuera) | 0 (claves `bi.*` de `app_settings` migradas) | **2** (informes y alertas / colaboración y gobierno) | F4 |
| **F6 Cierre** | BPM (2 procesos nuevos y 1 ajustado, es/en/zh), docs §5.13, `setup.*`, vigilantes, README y CHANGELOG, **prueba general obligatoria**, verificación de que `git grep -i` del origen da 0 | ≈ 15 | 0 | 1 | todas |

**Tamaño total estimado:**
- Código nuevo: ≈ 80 ficheros y ≈ 12.000 líneas.
- Código borrado: ≈ 40 ficheros y ≈ 10.000 líneas.
- Tablas: 10 nuevas, 3 borradas y 9 DuckDB fuera (si D1).
- Una migración principal más una de borrado.

Orden de agentes (máximo 3 a la vez): primero F0 y F1 en paralelo; después F2 y F3; después F4; después F5 (2
agentes); por último F6.

### Riesgos

| Riesgo | Mitigación |
|---|---|
| La RLS no está armada en algunos despliegues (la app conecta como superusuario, según la medición de `rls.py`) | Filtro de empresa reescrito en el AST, más `SET LOCAL app.tenant` y el rol de solo lectura. El aviso en Admin ya existe |
| `security_invoker` necesita PostgreSQL 15 o superior | Comprobar la versión en el arranque. Si es menor, vistas con `security_barrier` más el filtro del AST (y documentarlo) |
| Tests y desarrollo en SQLite | El motor necesita PostgreSQL para ejecutar. En SQLite, `servicio.py` solo responde con métricas calculadas (handlers Python) y los tests de la política SQL son puros (sqlglot) |
| Las 110 métricas no caben todas como declarativas | Tipo `calculada`: no se reescribe lo que funciona |
| Diferencias de cifra al pasar del OLAP a PostgreSQL | Test de equivalencia por métrica (ya existe `test_bi_metrics_equivalencia.py`) ampliado a las vistas |
| Coste y latencia del LLM | Primero métrica compilada (sin SQL generado), caché por huella, presupuesto de reintentos y tope de gasto existente |
| Tamaño de F5 (reescribe mucho BI de dominio) | F5 va separada y después de F4. Si se queda corta, lo que no esté duplicado con el motor se puede aplazar sin bloquear |
| Conflictos en ficheros compartidos (`es/en/zh.mjs`, `capacidades.py`, `schema.py`) | Un dueño por fase, y bloques nuevos al final del grupo, no intercalados |
| Restos del nombre del origen en datos históricos de auditoría | No se tocan para no romper la cadena (D5) |

---

## 7. Decisiones del usuario (tomadas el 29-11-2026)

| # | Decisión tomada |
|---|---|
| **D1** | **Híbrido.** PostgreSQL en directo por defecto (vistas `ana_v_*`, solo lectura, RLS) y el almacén analítico DuckDB que ya existe para los análisis pesados de histórico. El motor **enruta solo** cada pregunta según frescura requerida, volumen, ventana temporal y disponibilidad y antigüedad de la carga del almacén; si el almacén no está al día para lo pedido, PostgreSQL. Aislamiento: en PostgreSQL, filtro obligatorio más RLS; en DuckDB, **fichero de almacén por empresa** además del filtro reescrito. La respuesta indica motor y frescura del dato. Panel o estado de frescura por empresa. Misma capa semántica ⇒ misma cifra en los dos motores. (Sustituye la recomendación «solo PostgreSQL»: el OLAP compartido entre empresas y su ETL nocturno global se retiran en F4, pero DuckDB se queda como almacén por empresa.) |
| **D2** | Se añade `sqlglot` a `requirements.txt`. **No** se añade LangGraph |
| **D3** | SQL libre **activado por defecto**, apagable por empresa (`ANALITICA_SQL_LIBRE`), siempre con todas las defensas de §5.4 |
| **D4** | Se consolida **todo** el BI duplicado (informes, colaboración, gobierno, exportadores, alertas…), en F5 |
| **D5** | Se borran las credenciales y el registro de llamadas del origen; **no** se toca el registro de auditoría encadenado |
| **D6** | En los informes históricos de auditoría, la mención pasa a «conector externo de analítica (retirado)» |
| **D7** | Pantalla `/preguntar`, con redirección desde `/ask-company` y `/data-explorer` |
| **D8** | **Una** clave de firma de recibos (Ed25519) **por despliegue**, con `kid` y rotación |
| **D9** | Solo un **administrador** certifica métricas, y **nunca quien la creó** |

**Estado final (30-11-2026): todas las fases del plan (F0 a F6) están escritas; nada se ha probado hasta la prueba general obligatoria.** Lo hecho está en `docs/MOTOR_ANALITICO.md` (F1 §1–§10, F2 §11, F3 §12, F4 §13, F5 §14 y §15, F6 §16) y la comparación antes → después, en §8 de este documento. F6 añadió los procesos BPM `metric_certification` y `analytics_question_review` (§5.12), los controles `analytics_*` del informe de cumplimiento, `docs/DESPLIEGUE.md` §E, la clave de recibos en `setup.*` y los vigilantes. Abierto: «¿por qué ha cambiado?» y «guardar como ejemplo» sin pintar en pantalla, y teselas sin métrica equivalente. El historial de la construcción, fase a fase, sigue debajo.

Historial: estado de la construcción: **F1, F2, F3 y la parte backend de F4 escritas** (29-11-2026, sin probar; manual técnico en `docs/MOTOR_ANALITICO.md`, F2 en su §11, las pantallas de F3 en su §12 y F4 en su §13: Nexus y MCP sobre el motor, las 4 herramientas agregadas al catálogo, Ask-the-Data, OLAP compartido y constructores visuales retirados, alias de una versión, previsión y anomalías unificadas y migración 218; la narrativa fusionada pasa a F5 con informes y paneles, y la retirada de pantallas de F4 la cierra el frontend). Diferencias de F2 frente al diseño de §5: sin paquete `salida/exportar.py` ni `explicar/` de proyección, anomalías y repetición (fase 2); `mejora/` solo con ejemplos y valoraciones (deriva y banco de pruebas, fase 2); rutas `/preguntar` y `/preguntar/stream`, `/conversaciones` (sin `/corregir` ni `/certificar` de pregunta: un único `POST /preguntas/{id}/ejemplo` con `tipo`); la columna `respuesta` se añadió a `analitica_preguntas` en la migración 215 (aún sin aplicar en ningún sitio).
Diferencias de F1 frente al diseño de §5, decididas al construir:

- Las vistas en PostgreSQL son `security_barrier` y filtran por `app.tenant` (fallo en cerrado) en vez de
  `security_invoker`: con `security_invoker` el rol de solo lectura necesitaría SELECT sobre las tablas base,
  y así el aislamiento actúa aunque la aplicación conecte con un rol que se salte la RLS.
- El estado de la carga del almacén vive en `analitica_entidades` (`almacen_*`), para enrutar y pintar el
  panel de frescura sin abrir el fichero. `analitica_preagregados` sigue en fase 2: el almacén por empresa
  cubre de momento el rendimiento.
- Los ids de persona de las vistas son `interna` (seudónimos: dejan unir y agrupar); lo que identifica
  (nombre, fecha de alta) es `personal` y los costes `salarial` (con `costes.ver`).

Diferencias de F3 frente al diseño de §5.8, decididas al construir: la auditoría de preguntas es una pestaña de
`/metricas` (con `analitica.auditar`); la tesela de métrica en `DashKit`, el panel de Nexus con la respuesta
compacta, «¿por qué ha cambiado?» y «guardar como ejemplo» pasan a F4; `/data-explorer` queda con la
redirección preparada (`DATA_EXPLORER_RETIRADO`) hasta que F4 retire el explorador.

---

## 8. F5: piezas antes → después (29-11-2026, sin probar)

Manual técnico: `docs/MOTOR_ANALITICO.md` §14. Migración `219_catalogo_unico_bi`.

| Función | Antes | Después | Estado |
|---|---|---|---|
| Catálogo de métricas | 4: 14 del motor, 110 del registro Python (ficha `CATALOGUE` en `analytics.py`), 133 de alertas (`SUPPORTED_METRICS`), textos en/zh solo en el frontend | 1 por empresa (`analitica_metricas`), semilla en 3 YAML (14 + 108 + 133 = 255) con es/en/zh; `CATALOGUE` y `SUPPORTED_METRICS` se leen de ahí | Hecho |
| Ids de métrica duplicados | 4 (114 decoradores) | 0 (110) | Hecho |
| Alertas | Catálogo propio, sin gobierno | Métricas de serie del catálogo (`serie_<clave>`, mismo resolutor) y, desde el cierre, declarativas certificadas por el motor con la identidad de sistema; respetan retiradas y capacidad | Hecho |
| Capacidad por métrica | Ninguna (cualquiera veía coste por persona en Informes) | `capacidad_requerida` (salarial / personal) en motor, Informes, `/analytics/query` y alertas | Hecho |
| Exportadores | 6 (tabular, CSV del constructor, CSV de recursos, Excel y PDF de entregas, exportador de BI) | 1 (`salida/exportar.py`, CSV/XLSX/PDF y paneles XLSX/PPTX con gráficos, auditoría) + `POST /analitica/metricas/{clave}/exportar` e `/informes/{clave}/exportar` | Hecho |
| Motores de envíos programados | 3 motores (informes :00, entregas BI :45, entrega condicional sin ejecutor) y 2 almacenamientos (tabla y JSON en `app_settings`) | 1 beat (`run-scheduled-reports`) y 1 tabla (`scheduled_reports`, migración 221); entrega condicional y sus reglas borradas | Hecho |
| Previsión y anomalías | 6 y 2 | 1 y 1 (F4, `explicar/`) | Hecho en F4 |
| Gobierno (sensibilidad de campo) | 2 claves (`bi.governance.*` y capa semántica) | Capa semántica (`analitica_columnas.sensibilidad`), datos migrados | Hecho |
| Versionado | 2 versionados de datasets (`/bi/platform/versioning`, `/bi/versioning`) + huella del motor | Métricas: huella e historial del catálogo; datos: `/bi/versioning` (copias de lo traído por ETL; no es una definición, justificado en el manual §15.5) | Hecho |
| Narrativa | `bi_storytelling` (KPI propios) + narrativa del motor | KPI del catálogo (informe `exec_kpi_summary`, identidad de sistema, con recibo por KPI) | Hecho |
| Constructores de informes | 4 (entidades, presets v2, presets avanzados, catálogo de facturación) | 1 generador sobre métricas del catálogo (`/informes`, 24 informes de sistema con los ids y alias de siempre); plantillas y presets migrados en la 221 | Hecho |
| Colaboración de paneles | 2 | 1 (`bi_collaboration_service`, con las reacciones de la otra) | Hecho |
| Data Explorer y sus widgets | Pantalla + 5 widgets | Retirados; `/data-explorer`, `/bi/explore` y `/bi/analytics` → `/preguntar` (una versión) | Hecho |
| Identidad de los procesos sin persona | Ninguna (alertas y envíos no podían usar el motor) | `identidad_de_sistema` (alertas, informes, narrativa): sin persona, alcance de empresa, 2 capacidades fijas, auditada | Hecho (cierre) |
| Teselas de los paneles | Endpoints de cada panel | `useCifraDelCatalogo` en 6 teselas con métrica equivalente; el resto, dato del panel (falta métrica) | Parcial (cierre) |
| Nexus «Preguntar a los datos» | Solo por API (`context_type: "analitica"`) | Conmutador en NexusAssist con las piezas del chat | Hecho (cierre) |

Rutas (medido con `@router.<método>(`): −5 (`/bi/delivery/rules*`) y +1 (`/analitica/metricas/{clave}/exportar`);
total en `app/api/v1/endpoints`: 2.960 al cerrar F5. Tareas del beat: −1 (`bi-scheduled-delivery`).

**Cierre de F5 (30-11-2026, versión 24-11-2026, sin probar).** Manual: `docs/MOTOR_ANALITICO.md` §15. Migración
`221_informes_y_programas_unicos` (tras `220_acceso_de_superadmin`). Rutas: −42 retiradas (6 `/reports/*`, 18
`/bi/reports/v2/*`, 2 `/bi/intelligence/reports/*`, 5 `/billing-reports/report-catalog/*`, 8 `/bi/collab/*`, 3
`/bi/platform/versioning/*`) y +9 (7 `/analitica/informes*`, 2 `/bi/collaboration/reactions`) = −33; total medido
2.931. Tareas del beat: sin cambios (62 entradas; 8 de BI).

**F6, cierre (30-11-2026, sin probar).** Manual: `docs/MOTOR_ANALITICO.md` §16.

| Función | Antes | Después | Estado |
|---|---|---|---|
| Certificar una métrica | Sin proceso (solo la acción de la pantalla) | BPM `metric_certification` (administrador distinto del autor) | Hecho |
| Mejora a partir de valoraciones | Sin proceso | BPM `analytics_question_review` | Hecho |
| GRC | Informe de cumplimiento sin analítica | 3 controles `analytics_*` y medida `analitica_gobernada` en Certificaciones | Hecho |
| Despliegue | Rol, clave y almacén sin documentar; almacén en carpeta temporal en Docker | `docs/DESPLIEGUE.md` §E, clave generada por `setup.*`, volumen `contecflow_analitica_data` | Hecho |
| Vigilantes | Por fase | `test_motor_analitico_f6.py` y `comprobarChatUnico` ampliado | Hecho |
| Prueba general | — | Obligatoria, pendiente | Pendiente |
