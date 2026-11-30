# Duplicados en toda la herramienta: inventario medido (propuesta, sin implementar)

**Fecha:** 30-11-2026.

**Encargo del usuario:** «mira por toda absolutamente toda la herramienta sin adivinar, midiendo, y encuentra todo lo
que esté duplicado … primero dame el listado de cosas y luego vemos si hay que hacerlo o no uno a uno».

**Qué es este documento:** solo un inventario. No se ha cambiado código, ni migraciones, ni tests, y no se ha ejecutado
nada.

**Método:**
- `git grep` y `rg` sobre `app/`, `frontend/src`, `docs/` y `tests/`.
- `wc -l` para las líneas.
- Para saber quién usa cada pieza, se ha contado cuántos ficheros la importan. En los servicios se ha contado sobre un
  volcado de las 4 743 líneas `from app.services… import` de `app/`. En los modelos, los ficheros de `app/` (fuera de
  `app/models`) que nombran la clase como palabra completa.
- Se ha leído el código en los puntos dudosos.
- Se han comprobado contra el código los hallazgos de duplicación de la auditoría del 22-11-2026
  (`docs/auditoria/2026-11-22/02 §7` y `03 §7`). Lo que ya está arreglado aparece en §3 como descartado.

**Convenciones:**
- «N ficheros» quiere decir N ficheros que lo importan o lo nombran. Los nombres genéricos (`Webhook`, `AuditLog`)
  pueden contar de más.
- Esfuerzo: **S** = horas, **M** = 1-3 días, **L** = semana o más. «Migr.» = necesita migración de Alembic.

**Fuera de alcance, porque ya está unificado o lo lleva otro trabajo (solo se mencionan restos medidos):**
- BI dentro del motor analítico.
- Gestor documental dentro de Documentos y conocimiento (F4, otro agente).
- Certificaciones dentro de Auditorías.
- Chat común.
- Flujos en el BPM (paso 1, otro agente; el paso 2 ya está en [FLUJOS_EN_BPM.md](FLUJOS_EN_BPM.md)).

---

## 1. Tabla resumen (por valor y riesgo: arriba lo que más evita cifras o comportamientos distintos con menos coste)

| Id | Área | Qué está duplicado | Recomendación | Esfuerzo |
|---|---|---|---|---|
| D-01 | Motores | 8 motores de flujo/aprobación/estado (BPMN, aprobaciones, reglas, flujos de automatización, diseñador SD, demanda, políticas, máquinas de estado) | Unificar, ya planificado en FLUJOS_EN_BPM.md (paso 2) | L |
| D-02 | Datos | Comentarios de **tareas y tickets en dos tablas cada uno** (`task_comments`/`sd_ticket_comments` y `threaded_comments`), más otras 4 tablas de comentarios | Unificar | M, migr. |
| D-03 | Datos | Dos sistemas de campos personalizados para tareas: `custom_fields` (entity=task) y `project_custom_fields` | Unificar | S-M, migr. |
| D-04 | Datos | Calendarios SLA y festivos en 3 sitios: `sla_schedules`+`sla_holidays` (sin pantalla) frente a `sla_calendars`+`sla_calendar_holidays` (el motor SLA), más `holidays` | Unificar (retirar `sla_schedules`) | S-M, migr. |
| D-05 | Motores | Numeración de códigos por 4 caminos (`numbering`, `sla_service._siguiente_numero`, `certificaciones.siguiente_codigo` por conteo, `subcontratas.next_sub_code` por máximo) | Unificar | S |
| D-06 | Imputaciones | El importador CSV crea `Imputation` sin validar (ni topes, ni cierre, ni coste); el cronómetro tiene su propio tope diario | Unificar | S |
| D-07 | Servicios | `task_service.py` (994 l.) y `tasks/` tienen 5 funciones con el mismo nombre y cuerpo casi igual | Unificar | S |
| D-08 | API | Routers montados dos veces (`automations`, `ai_chat`, `ai_modules`) y 14 rutas `deprecated` en `advanced_config` duplicando `rate_cards` y otros | Unificar | S |
| D-09 | Esquemas | `SprintCreate/Update`, `ReorderBacklog`, `PortfolioIn`, `PortfolioProjectIn` y `NPSCreate` definidos en el endpoint y en `app/schemas`, con la copia de `schemas` muerta. `RateTableIn/RateEntryIn` repetidos en dos endpoints | Unificar | S |
| D-10 | Frontend | Dos objetos `settingsApi` con el mismo nombre (`services/settingsApi.ts` y `services/api/settings.ts`; 18 importadores del primero) | Unificar | S |
| D-11 | Motores | Nivelación de carga duplicada: `capacity_planning_service.get_gantt_leveling` (`/bookings/gantt-leveling`, 0 llamadas del frontend) frente a `planificador/nivelacion` | Unificar (retirar el viejo) | S |
| D-12 | Motores | Restos de dos programadores de informes: misma tabla y mismo beat, pero dos cálculos de «próxima ejecución», dos `_send_slack`/`_send_email` y `scheduled_reports_compat` | Unificar | S-M |
| D-13 | Integraciones | Slack/Teams: el transporte es uno (`entrega_saliente`), pero hay 7 funciones de entrada, dos con el mismo nombre `send_slack_message` y firma distinta | Unificar | S-M |
| D-14 | Service Desk | Funciones gemelas: asignación (4), auto-resolución (3 módulos, 2 364 l.), blast radius (2), RCA con IA (2), riesgo de cambio (2) | Unificar por función | M-L |
| D-15 | GRC | 10 bitácoras de auditoría o accesos además de `audit_logs` (1 con **0 usos**, 3 con 1) | Unificar en parte | M-L, migr. |
| D-16 | Integraciones | Credenciales en 6 almacenes (`integration_credentials`, `integration_configs`, `slack_configs`, `jira_configs`, `AppSetting`, `.env`) | Unificar | M, migr. |
| D-17 | Integraciones | Webhooks salientes en dos tablas (`webhooks`+`webhook_deliveries`, 28 ficheros; `collaboration_webhooks`, 1) | Unificar | M, migr. |
| D-18 | CAB y cambios | Dos CAB (`cab_votes` y `cab_service.cast_cab_vote` frente a `sd_change_approvals` y `cab_workflow_service.cast_cab_vote`) y dos dominios de «cambio» con la misma forma | Dudoso: se resuelve con FLUJOS P3 | M |
| D-19 | Datos | Proveedores: 2 maestros (`alm_vendors`, `subcontractors`) y 3 evaluaciones (`vendor_scores`, `cert_proveedores`, `supplier_risk_assessments`) | Dudoso | M, migr. |
| D-20 | Datos | Vistas guardadas en 3 tablas (`saved_filters`, `sw_saved_views`, `collaboration_saved_searches`) | Unificar | S, migr. |
| D-21 | Costes | Coste anual ALM calculado de 3 formas; la estimación para aprobaciones no convierte moneda | Unificar | S |
| D-22 | Exportación | PDF: 3 generadores sin la marca común; `report_pdf` y `report_pdf_service` se solapan. Excel/CSV: 2 libros y 5 `csv.writer` fuera del exportador único | Unificar | S-M |
| D-23 | Analítica | Restos de BI: z-score propio en `bi_smart_alerts/statistics.py` y Prophet propio en `bi_intelligence_service` | Unificar | S |
| D-24 | Planificadores | Un tercer planificador en un hilo de la API (`collaboration/_scheduler.py`) que despierta los flujos del SD y tareas diarias fuera de beat | Unificar (con FLUJOS P0) | S |
| D-25 | Servicios | Paginación: `pagination_service` (5 ficheros) frente a `app/core/paginacion` (28) | Unificar | S |
| D-26 | Datos | Etiquetas en 3 tablas (`wiki_*tags`, `notebook_tags`, `document_tags`) | Dudoso: después de F4 | M, migr. |
| D-27 | Datos | Adjuntos en 7 tablas más `client_documents` y `supplier_documents` frente al gestor documental | Dudoso: después de F4 | L, migr. |
| D-28 | Datos | Notificaciones en 3 tablas y alertas en 6 tablas `*_alerts` | Dudoso | M-L |
| D-29 | Datos | Estados de tarea: `custom_task_statuses` (empresa) y `workflow_states` (proyecto) | Dudoso | S-M |
| D-30 | IA | `ai_tools.py` tiene sus propios clientes HTTP de Anthropic, OpenAI y Gemini (para *tool use*), en paralelo a `ai_provider_service/clientes.py`; hay 2 fachadas de reexportación | Dudoso | M |
| D-31 | IA | Similitud y embeddings: 3 funciones coseno y 2 vectorizadores propios además de `conocimiento/vectores` | Dudoso: después de F4 | S-M |
| D-32 | Riesgo | Riesgo de proyecto calculado por reglas (`cab_service/riesgo`) y por ML (`ai_modules/predictions`) en la misma pantalla | Dudoso | M |
| D-33 | API | `/documents` lo sirven 3 routers sin prefijo propio; se sostiene por el orden de registro | Dejar a F4 | M |
| D-34 | Datos | Columnas redundantes: importes `Float` frente a `Money`, `created_by` frente a `created_by_user_id`, `*_name` copiados | Dejar (A-MOD2 ya planificado) o dudoso | L, migr. |
| D-35 | Frontend | 18 ficheros con descarga «a mano» en vez de `downloadBlob` | Unificar | S |
| D-36 | Frontend | ~12 diálogos propios con `role="dialog"` en vez de `ui/Modal`/`Drawer` | Unificar | M |
| D-37 | Frontend | Tipos TS declarados dos veces: `Client`, `Task`, `Sprint`, `Risk`, `Resource` | Unificar | S-M |
| D-38 | Frontend | Moneda formateada a mano (RevenuePage, DashKit, 2 de IA) | Unificar | S |
| D-39 | Frontend | Estado sin red calculado en 3 hooks (`useOnlineStatus`, `useOfflineSync`, `cuaderno/useSinRed`) | Unificar | S |
| D-40 | Frontend | 14 rutas de redirección en `App.tsx`, 2 al mismo destino | Dudoso | S |
| D-41 | Frontend | `EpicGanttPage` pinta sus barras sin `GanttChart` | Dudoso | M |
| D-42 | Frontend | `PortalUI.tsx` (487 l., 15 componentes) es un mini-kit paralelo, ya delegado a medias | Dejar o adelgazar | L |
| D-43 | Frontend | `mensajeDeError` y `errorDelOperador` repiten el mismo *cast* | Dejar | S |
| D-44 | Docs | `docs/CERTIFICACIONES.md` describe como vigentes tablas `cert_*` que la migración 225 movió a `aud_*` (se contradice dos líneas más arriba) | Unificar | S |

---

## 2. Detalle

### D-01. Motores de flujo, aprobación y estado (8)

**Qué:**
- M1 `bpmn_engine.py` (2 064 l.).
- M2 `approval_engine/` (12 módulos, 3 405 l.).
- M3 `automations_service/` (1 534 l.) más `automation_events.py` (410 l.).
- M4 `bookings_service/cola_de_flujos.py`.
- M5 `service_desk/workflow_engine.py` (`sd_workflow_*`).
- M6 `demanda/` (18 módulos, 3 576 l.).
- M7 `politicas/` (3 210 l.).
- M8 máquinas de estado (`workflow_states`, `sd_ticket_lifecycles`).

**Prueba medida:** inventario completo en [FLUJOS_EN_BPM.md](FLUJOS_EN_BPM.md) §1-§2:
- 5 relojes de espera;
- 6 lenguajes de condición;
- 5 formas de aprobar;
- acciones repetidas: avisar ×6, crear ticket ×2, webhook ×2, esperar ×3;
- 6 registros de ejecución con formas distintas.

**Impacto:**
- La segregación de funciones, la delegación y el escalado solo se aplican si el flujo pasa por M2. M5 y los votos de
  M6 no pasan.
- Los registros de ejecución, que son la auditoría GRC, tienen 6 formas distintas.

**Propuesta:** un motor de ejecución (M1) con servicios comunes: condiciones de M7, aprobaciones de M2 y un reloj.
Es el paso 2, ya planificado (P0-P4) con decisiones D1-D5 pendientes del usuario. Aquí no se repite.

**Recomendación:** unificar según FLUJOS_EN_BPM.md. No abrir otro frente.

### D-02. Comentarios

**Qué (8 tablas):**

| Tabla | Fichero:línea | Ficheros que la usan |
|---|---|---|
| `task_comments` | `models/task.py:162` | 2 |
| `sd_ticket_comments` | `models/service_desk/tickets.py:265` | 22 |
| `threaded_comments` | `models/epics.py:210`, polimórfica con `entity_type` `task`/`ticket` | 3 |
| `demand_comments` | `demanda.py:195` | 2 |
| `wiki_comments` | `epics.py:91` | 1 |
| `dashboard_comments` | `bi_collaboration.py:13` | 2 |
| `budget_variance_notes` | `mfa.py:345` | — |
| `sprint_retro_notes` | `raci.py:61` | — |

**Prueba:**
- Las tareas guardan comentarios en `task_comments` (`POST /tasks/{id}/comments`, `endpoints/tasks.py:345`) **y**
  en `threaded_comments` con `entity_type="task"` (`task_service.py:963-971`; `GET/POST /epics/comments`,
  `endpoints/epics.py:262-290`; frontend `_core.ts:1663-1666`).
- Los tickets guardan en `sd_ticket_comments` (`/sd/tickets/{id}/comments`) **y** en `threaded_comments` con
  `entity_type="ticket"` (`service_desk/ticket_read_service.py:272-275`).
- Hay 5 rutas de comentarios distintas: tareas, tickets, épicas, wiki y BI, más demanda y portal de demanda.

**Impacto:**
- Una misma tarea o ticket tiene dos hilos que no se ven entre sí.
- La retención y la supresión RGPD tienen que recorrer 8 tablas.
- `author_name` se copia en 4 de ellas (dato personal duplicado).

**Propuesta:**
- `threaded_comments` es la base, porque ya es polimórfica y tiene hilos y resuelto.
- Absorbe `task_comments`, `wiki_comments`, `dashboard_comments` y `demand_comments`. La de demanda conserva `internal`.
- `sd_ticket_comments` se queda: tiene SLA, `is_internal`, primera respuesta y 22 usos. Se retira el uso de
  `threaded_comments` con `entity_type=ticket`.
- Las notas (presupuesto, retro) no son hilos: se dejan.

**Esfuerzo y riesgo:** M, con migración y relleno de datos.

**Recomendación:** unificar, empezando por tareas, donde el doble hilo es un fallo visible.

### D-03. Campos personalizados

**Qué:**
- `custom_fields` + `custom_field_values` (`models/advanced_config.py:332/351`, `entity` = project/task/user). Lo usan
  `advanced_config_service/numeracion_y_campos.py`, `CustomFieldsPage` y `SeccionCamposDeEntidad`.
- `project_custom_fields` + `project_custom_field_values` (`models/custom_fields.py:72/89`, por proyecto, valores por
  `task_id`). Lo usan `custom_fields_service.py` y `pages/tareas/*` (AltaDeTarea, DetalleDeTarea, compartido).

**Prueba:** las columnas son las mismas (`name`, `field_key`, `field_type`, `options`, `is_required`, `sort_order`).
Las únicas diferencias: el segundo tiene `project_id` y `show_in_list`; el primero, `entity` y `visible_to_roles`.

**Impacto:** una tarea puede tener campos de empresa y campos de proyecto que se definen en dos pantallas y se guardan
en dos tablas. Los informes y el motor analítico solo verán uno de los dos.

**Propuesta:** dejar `custom_fields` añadiendo `project_id` nullable y `show_in_list`, y migrar las filas de
`project_custom_fields`.

**Esfuerzo:** S-M, con migración.

**Recomendación:** unificar.

### D-04. Calendarios SLA y festivos

**Qué:**
- `sla_schedules` + `sla_holidays` (`models/bookings.py:134/154`).
  - Solo lo usan `bookings_service/sla.py`, 5 rutas `/bookings/sla-schedules*` (`endpoints/bookings.py:130-161`),
    la semilla `seed_parts/v13.py` y `db/transactions.py`.
  - El frontend no lo llama: 0 apariciones de `sla-schedules` en `frontend/src`.
- `sla_calendars` + `sla_calendar_holidays` (`models/cmdb.py:148/168`, clase `V21SLAHoliday`).
  - Lo usan `sla_service.py`, `service_desk/sla_policy_service.py`, `cmdb_service.py`, `SLACalendarsPage` y `ConfigSla`.
  - Es el del motor SLA.
- `holidays` (`models/settings.py:223`, 7 ficheros): calendario laboral de horario, ausencias y planificador.

**Impacto:**
- Hay dos definiciones de «horario laborable 9-17» y dos listas de festivos para SLA, y una está muerta pero sembrada.
- Un festivo dado de alta en Ajustes no cuenta en el SLA.

**Propuesta:**
- Retirar `sla_schedules`, `sla_holidays`, las 5 rutas y la semilla.
- Decidir si `sla_calendar_holidays` debe heredar de `holidays`. Es una cuestión de producto.

**Esfuerzo:** S (retirar) o M (heredar festivos). Migración: sí, `DROP` con copia previa.

**Recomendación:** unificar.

### D-05. Numeración de códigos

**Qué:**
- `numbering.next_numbered_code`: 27 ficheros, con secuencia bloqueada.
- `numbering.siguiente_codigo`: segunda API en el mismo módulo, `:163`.
- `sla_service._siguiente_numero` (`:528`): máximo más bloqueo consultivo. Lo usan tickets, problemas, KB, CI y
  `public_forms_service._next_ticket_number`.
- `certificaciones/comun.siguiente_codigo` (`:207`): **cuenta filas** y prueba hasta encontrar un hueco.
- `enterprise_service/subcontratas.next_sub_code` (`:103`): `max(code)` de texto.

**Prueba:** lectura de los 5 cuerpos. Los otros 9 `_next_*` (contratos, entregables, gastos, CR, MI, CHG, facturas,
tareas recurrentes) ya delegan en `numbering`.

**Impacto:**
- El conteo y el `max(code)` tienen carrera de concurrencia y saltan o repiten códigos.
- Los formatos de relleno son distintos.

**Propuesta:** todo pasa a `numbering.next_numbered_code`, con secuencia por empresa y prefijo. `_siguiente_numero`
conserva su regla «por organización» como parámetro.

**Esfuerzo:** S. Sin migración de tablas, pero hay que sembrar las secuencias con el máximo actual, como ya se hizo
en M37.

**Recomendación:** unificar.

### D-06. Altas de imputaciones

**Qué:**
- `imputation_service/alta.py`: `_validar_tope_diario` (`:125`), `_validar_tope_semanal` (`:183`) y
  `crear_imputacion_validada`. La usan voz (`ai_modules/voice.py:145`) y bots (`collaboration/bots.py:252`).
- `cronometro.py:241` `_comprobar_cierre_y_tope_diario`: su propio cálculo del tope (24 h).
- `billing_reports_service/importacion.py:257` `_crear_imputacion`: construye `Imputation(...)` directamente.
  - No valida tope, cierre de periodo ni proyecto asignado.
  - No guarda `cost_amount` ni `hourly_rate_snapshot`.
  - Busca el usuario por email (`User.email == …`) sin filtro explícito de empresa.

**Impacto:**
- Una importación CSV puede saltarse el cierre de periodo y los topes, y deja imputaciones sin coste, lo que da margen
  inflado.
- Es GRC: entra un dato sin los controles del alta normal.

**Propuesta:** el importador llama a `crear_imputacion_validada` fila a fila. El cronómetro reutiliza el validador
del alta con el límite propio como parámetro.

**Esfuerzo:** S, sin migración.

**Recomendación:** unificar. Es el de más riesgo de los pequeños.

### D-07. `task_service.py` frente a `tasks/`

**Qué:** 5 funciones con el mismo nombre en los dos sitios: `get_project_member_ids`, `get_task_by_id`,
`get_tasks_for_project`, `project_for_user` y `task_query_for_user`. Por ejemplo, `task_service.py:182` y
`tasks/queries.py:43`, con cuerpo equivalente.

**Prueba:**
- `task_service.py` (994 l.) ya reexporta otras funciones de `tasks/` (`:74-81`), pero conserva sus copias.
- Importadores: 17 ficheros de `task_service` y 8 de `tasks`.
- Señalado en la auditoría del 22-11 (03 §7.3) y sigue igual.

**Impacto:** un arreglo de aislamiento entre empresas en una copia no llega a la otra.

**Propuesta:** dejar `tasks/` y que `task_service` reexporte. Sin migración.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-08. Routers montados dos veces y rutas obsoletas

**Qué:**

`automations.router` está montado en `/automation-workflows` y en `/automations` (`routers/core.py:71/73`). El
comentario «frontend calls /automations; tests use /automation-workflows» es inexacto:
- el frontend usa los dos: 9 llamadas a `/automations` y `_core.ts:1267` a `/automation-workflows`;
- los tests no usan `/automation-workflows` (0 apariciones en `tests/`).

`ai_chat.router` y `ai_modules.router` están montados con `prefix="/ai-chat"` / `"/ai-modules"` y con `prefix=""`
(`routers/ai_domain.py:13-14` y `:29-32`). El frontend usa los dos montajes:
- `/ai-modules/contracts-ai…`: 6 llamadas en `_core.ts:1768-1784`, más `SmartScheduleModal`;
- `/ai/…`: 14 llamadas.

`endpoints/advanced_config.py` tiene 14 rutas `deprecated=True`:
- `/task-types` (4);
- `/rate-tables` (6), gemela de `/rate-cards`, con `RateTableIn` y `RateEntryIn` copiados;
- `/vacation-policies` (4).

Hay además alias de compatibilidad:
- `service_desk/change_rollout.py:91-94`: `/change/rollout-plans` y `/changes/rollout-plans`, más 3 «(compat)»;
- `incident_assignment.py:78`;
- `bi_gdpr.py:125/225`.

**Impacto:**
- OpenAPI con rutas dobles.
- Cada montaje duplica la superficie a revisar en seguridad (guardas y rutas anónimas).

**Propuesta:**
- Un prefijo por router.
- Pasar las llamadas del frontend al que se queda: `/automations` y `/ai/…`.
- Borrar las rutas obsoletas que no tengan llamadas.

**Esfuerzo:** S, sin migración.

**Recomendación:** unificar.

### D-09. Esquemas Pydantic duplicados

**Qué:**

| Clase | En el endpoint | En `app/schemas` |
|---|---|---|
| `SprintCreate`, `SprintUpdate`, `ReorderBacklog` | `sprints.py:28/34/47` | `schemas/sprints.py:7/14/29` |
| `PortfolioIn`, `PortfolioProjectIn` | `portfolio.py:31/40` | `schemas/portfolio.py:7/16` |
| `NPSCreate` | `nps.py:33` | `schemas/nps.py:6` |

`RateTableIn` y `RateEntryIn` están en `advanced_config.py:58/64` y en `rate_cards.py:35/41`.

**Prueba:** fuera de `schemas/__init__.py`, que solo reexporta, nadie importa `schemas.sprints`, `schemas.portfolio`
ni `schemas.nps`. La copia de `app/schemas` está muerta.

**Propuesta:** los endpoints importan de `app/schemas`. Los de tarifas se van con D-08.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-10. Dos `settingsApi` en el frontend

**Qué:**
- `frontend/src/services/settingsApi.ts:38` (`settingsApi`) y `:51` (`advancedConfigApi`). Lo importan 18 ficheros.
- `frontend/src/services/api/settings.ts:135` (otro `settingsApi`).
- Los dos tocan `GET /settings/general`.
- `SettingsEstadoSistemaSections.tsx:10` lo importa con el alias `ajustesGeneralesApi` para que no choque.

**Impacto:** según el *import* se llama a uno u otro y se pueden pedir campos distintos del mismo recurso.

**Propuesta:** fusionar en `services/api/settings.ts` y borrar `services/settingsApi.ts`.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-11. Nivelación de carga

**Qué:**
- `capacity_planning_service.py` (215 l.): `get_gantt_leveling` (`:170`) y `get_booking_conflicts` (`:32`). Lo
  importa solo `endpoints/bookings.py:31` (`/bookings/gantt-leveling`).
- `planificador/nivelacion.py`: `proponer` y `aplicar` (`/planning/projects/{id}/leveling`, que el frontend usa en
  `services/api/planificacion.ts:106`).

**Prueba:** 0 llamadas del frontend a `gantt-leveling`.

**Propuesta:** retirar `get_gantt_leveling` y su ruta. Los conflictos de reservas (`get_booking_conflicts`) se pueden
quedar si tienen llamante; hay que comprobarlo al hacerlo.

**Esfuerzo:** S.

**Recomendación:** unificar (borrar lo viejo).

### D-12. Programadores de informes: lo que queda

**Ya unificado:** los dos usan la tabla `scheduled_reports` (los programas de BI tienen `report_type="informe"`,
`bi_report_delivery_service.py:192`), un único beat (`scheduled_reports._ejecutar_programas_de_informe:407`) y salen
por `entrega_saliente`.

**Queda duplicado:**
- Dos cálculos de «toca enviar»: `scheduled_reports._get_next_run` por frecuencia (`:59`) y
  `bi_report_delivery_service.programa_vencido` por cron.
- Dos `_send_slack` (`scheduled_reports.py:152`, `bi_report_delivery_service.py:439`).
- Dos `_send_email` (`:130`, `:492`).
- `scheduled_reports_compat.py` (95 l., 2 importadores), que lee columnas «que existan» para bases SQLite atrasadas
  respecto a las migraciones.

**Propuesta:**
- Un solo `programa_vencido`, con frecuencia como azúcar de cron.
- Una sola función de envío por canal.
- Borrar `_compat`: setup aplica las migraciones, así que no debería haber bases atrasadas.

**Esfuerzo:** S-M, sin migración.

**Recomendación:** unificar.

### D-13. Mensajes a Slack y Teams

**Ya unificado:** el transporte (`entrega_saliente.enviar_a_webhook`, con validación SSRF).

**Siguen 7 puntos de entrada:**
- `integrations.send_slack_message(webhook_url, text, …)` (`:36`);
- `slack_service.send_slack_message(config, text, channel)` (`:27`): **mismo nombre, otra firma**;
- `scheduled_reports._send_slack`;
- `bi_report_delivery_service._send_slack`;
- `endpoints/slack_block_kit.send_slack_block_kit` (`:20`): lógica en el endpoint;
- `service_desk/canal_slack.py`;
- Teams: `integrations.send_teams_message`, `bi_report_delivery_service._send_teams` (con su propia tarjeta) y
  `endpoints/m365.send_teams_notification`.

**Impacto:**
- Hay formatos de mensaje distintos.
- El homónimo con firma distinta es un error esperando a pasar.
- La configuración viene de 3 sitios: `slack_configs`, el `webhook_url` de cada informe e `integration_credentials`
  (ver D-16).

**Propuesta:** `integrations` como única API de mensajería (texto, bloques, tarjeta). `slack_service` queda para la
configuración y el registro. Se renombra el homónimo.

**Esfuerzo:** S-M.

**Recomendación:** unificar.

### D-14. Service Desk: funciones gemelas

**Qué (medido):**

| Función | Implementaciones |
|---|---|
| Asignación de agente | `incident_assignment_service.recommend_assignment` (396 l.), `ml_routing_service.predict_best_agent` (516 l.), `workload_service.auto_assign_ticket_ml_command` (217 l.), `ticket_creation_service._semantic_assignee_if_enabled`/`_auto_assign_ticket_on_create` con `semantic_classifier` (1 021 l.). Aparte: `routing_rule_service` (reglas) |
| Auto-resolución | `ai_auto_resolution_service.py` (983 l.), `autonomous_agent_service.py` (1 033 l.), `auto_resolucion_operaciones.py` (348 l.) |
| Blast radius | `cmdb_3d_service.calculate_blast_radius:134` y `cmdb_relation_service.get_blast_radius_summary:401` (la auditoría del 22-11 los midió con resultados opuestos) |
| RCA con IA | `problem_management_service.suggest_root_cause:56` y `problem_service.suggest_rca_from_ai:161` |
| Riesgo de un cambio | `change_impact_service/riesgo.score_change_risk:237` (reglas) y `change_management_service.assess_change_risk_ai:121` (IA) |

**Impacto:** el mismo ticket puede recibir dos asignados o dos RCA distintos según la pantalla. Cuesta mantener 2-4
copias.

**Propuesta, una por función:**
- Asignación: un orquestador (reglas → semántica → ML → carga) con los otros como estrategias.
- Blast radius: uno (`cmdb_relation_service`, que tiene el grafo).
- RCA: uno.
- Auto-resolución: decidir entre playbooks y agente.

**Esfuerzo:** M-L, sin migración.

**Recomendación:** unificar por función, de una en una. Es zona de service desk: coordinar con quien la lleve.

### D-15. Bitácoras de auditoría y accesos

**Qué:** `audit_logs` (`AuditLog`, 12 ficheros; `services/audit` importado por 165) frente a:

| Tabla | Ficheros que la usan |
|---|---|
| `grc_audit_log` | 3 |
| `settings_audit_log` | 1 |
| `policy_audit_log` | **0 usos fuera de modelos** |
| `financial_approval_audit_logs` | 4 |
| `collaboration_audit_events` | 3 |
| `ai_guardrail_audit_logs` | 1 |
| `portal_conversation_audits` | 1 |
| `aud_accesos_registro` | — |
| `document_access_logs` | — |

Historiales por entidad: `sd_ticket_history` (8) **y** `sd_ticket_events` (4) en el mismo ticket, `task_movement_logs`,
`cmdb_changelog`, `project_changelog_entries`, `alm_asset_history` y `activity_events`.

**Impacto (GRC):**
- El informe de cumplimiento tiene que unir 10 fuentes.
- La integridad no es homogénea: unas tienen cadena de hash y otras no.
- La retención es distinta en cada una.

**Propuesta:**
- `audit_logs` como bitácora única de cambios de configuración y seguridad (`entity_type`, `entity_id`, antes/después).
- Absorber `settings_audit_log`, `policy_audit_log` y `ai_guardrail_audit_logs`.
- Dejar los registros de acceso con cadena de hash (`aud_accesos_registro`, `collaboration_audit_events`) y los
  historiales de producto (ticket, CMDB, ALM).
- Revisar si `sd_ticket_history` y `sd_ticket_events` son dos vistas del mismo hecho.

**Esfuerzo:** M (las 3 pequeñas) o L (todo). Migración: sí.

**Recomendación:** unificar en parte (las de 0-1 uso).

### D-16. Credenciales de integraciones

**Qué:**
- `integration_credentials` (10 ficheros, con rotación y cifrado).
- `integration_configs` (`IntegrationConfig`, 5).
- `slack_configs` (4).
- `JiraConfig` (6).
- Blobs de `AppSetting`.
- `.env`.

Señalado en la auditoría del 22-11 (02 §7.6) y sigue igual.

**Impacto (GRC):**
- La rotación y la auditoría de credenciales solo existen en `integration_credentials`.
- Hay 4 «probar conexión».

**Propuesta:** `integration_credentials` como único almacén de secretos. Las demás tablas guardan solo la
configuración no secreta y una referencia.

**Esfuerzo:** M, con migración (copiar los secretos cifrados).

**Recomendación:** unificar.

### D-17. Webhooks

**Qué:**
- Salientes: `webhooks` + `webhook_deliveries` (`enterprise.py:151/184`, 28 ficheros) y `collaboration_webhooks`
  (`collaboration.py:674`, 1).
- Entrantes: `webhook_triggers` + `webhook_trigger_logs` (`cab.py:89/114`). No son el mismo concepto.

**Propuesta:** `collaboration_webhooks` pasa a `webhooks` con un evento `collaboration.*`. Los entrantes se quedan.

**Esfuerzo:** M, con migración.

**Recomendación:** unificar los salientes.

### D-18. CAB y cambios

**Qué:**
- CR de proyecto: `change_service.py` (186 l., tabla `change_requests`, votos `cab_votes`,
  `cab_service/cab.cast_cab_vote:70`).
- Cambio ITIL: `service_desk/change_service.py` (548 l.), `change_management_service.py` (760 l.),
  `cab_workflow_service.cast_cab_vote:154` (`sd_change_approvals`).
- El portal crea además CR con su propia numeración (`client_portal_service/peticiones._next_cr_code`).

**Impacto:** dos CAB con reglas de quórum distintas y ninguno pasa por el motor de aprobaciones (segregación de
funciones y delegación).

**Propuesta:** no fusionar los dominios (proyecto e ITIL son cosas distintas). Que los dos CAB voten en M2. Es
exactamente la fase P3 de FLUJOS_EN_BPM.md.

**Recomendación:** dudoso como tarea suelta. Se resuelve dentro de FLUJOS P3.

### D-19. Proveedores

**Qué:**
- Maestros:
  - `alm_vendors` (`alm.py:200`, `ALMVendor`, 8 ficheros), con CIF, contacto y cuenta;
  - `subcontractors` (`enterprise.py:324`, 17 ficheros), el maestro del módulo Proveedores, con
    `supplier_contracts.subcontractor_id`.
- Evaluaciones:
  - `vendor_scores` (`activity.py:159`, sobre `alm_vendors`, 1 fichero);
  - `cert_proveedores` (`certificaciones.py:413`, sobre `subcontractors`, 1);
  - `supplier_risk_assessments` (`proveedores.py:285`, 2).

**Impacto:**
- El mismo proveedor (por ejemplo, Microsoft como fabricante de licencias y como subcontrata) se da de alta dos veces,
  con su CIF dos veces.
- Hay 3 evaluaciones de riesgo de terceros que NIS2/ISO piden como una sola.

**Propuesta:**
- `subcontractors` como maestro único de terceros, con un tipo (fabricante/subcontrata), y `alm_vendors` apuntando a él.
- Una evaluación de terceros. `cert_proveedores` ya está en Auditorías F7: ver si absorbe las otras dos.

**Esfuerzo:** M, con migración.

**Recomendación:** dudoso. Necesita decisión de producto.

### D-20. Vistas guardadas

**Qué:**
- `saved_filters` (`epics.py:156`). Ya es el «modelo único» de vistas de tareas (`services/vistas_guardadas.py`, con
  `view_type`, `config` y `project_id`).
- `sw_saved_views` (`cmdb_riesgo.py:101`, 1 fichero).
- `collaboration_saved_searches` (`collaboration.py:863`, 1).

**Propuesta:** las otras dos pasan a `saved_filters` con un `scope` (`cmdb_software`, `colaboracion`).

**Esfuerzo:** S, con migración.

**Recomendación:** unificar.

### D-21. Coste anual de ALM

**Qué:**
- `alm_service.coste_anual_vigente:273`: panel, sin doble conteo contrato/licencia, convierte moneda.
- `alm_costes.lineas:359`: por periodo, para el margen.
- `alm_asignaciones._coste_anual_estimado:410`: para el `amount` del flujo de aprobación. **No convierte moneda** y
  reparte `annual_cost/total_seats` por su cuenta.

**Impacto:** el umbral de aprobación por importe se evalúa en otra moneda o con otra regla que la del panel. Es GRC,
porque la aprobación puede no saltar cuando debería.

**Propuesta:** `_coste_anual_estimado` usa la regla de `alm_costes` con conversión.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-22. Exportación PDF, Excel y CSV

**PDF:** 10 generadores con ReportLab.
- 7 usan la marca común `_pdf_marca` (13 importadores).
- **No la usan** `cuaderno/contenido.py` (509 l.), `demanda/resumen_ejecutivo.py` (205 l., que además genera PPTX) y
  `cmdb_software/riesgo/informes.py` (249 l.).
- `report_pdf.py` (287 l.) y `report_pdf_service.py` (510 l.) se solapan: el segundo declara un tipo `custom` «de
  compatibilidad con report_pdf.py».

**Excel y CSV:** existe el exportador único `analitica/salida/exportar.py` (csv/xlsx/pdf/pptx), con 4 usuarios. Fuera
de él:
- Excel: `expense_service.py:46/193` (su propio `Workbook`) y `m365_bi_embed_service.py:475-533`;
- CSV: 5 `csv.writer`, en `endpoints/analytics_extended.py` (que además usa el común), `clientes_internos/cargos.py`,
  `cmdb_software/analisis.py`, `presupuestos_seguir.py` y `seguridad_de_cuentas/recertificacion.py`.

**Impacto:**
- Cabeceras, formato de número y fecha y marca de la empresa distintos según el módulo.
- Las protecciones del común (inyección de fórmulas en CSV, idioma) no se aplican en 7 sitios.

**Propuesta:** todo CSV y Excel por `exportar.respuesta_tabular`. Los PDF sueltos usan `_pdf_marca`.
`report_pdf_service` absorbe `report_pdf`.

**Esfuerzo:** S-M, sin migración.

**Recomendación:** unificar.

### D-23. Restos de BI (comprobado, aunque BI ya está unificado)

**Qué:**
- `bi_smart_alerts/statistics.py:8` `_z_score`, más `_historical_anomaly` (z robusto propio). Lo usa
  `bi_smart_alerts_service._cond_anomalia:164`.
- `bi_intelligence_service.py:281` `ml_forecast_prophet`, con su propio Prophet.
- `docs/MOTOR_ANALITICO.md` (l. 600-606) dice que las anomalías y la previsión salen de `analitica/explicar/anomalias.py`.
  `bi_anomaly_service._zscore_anomalies` sí delega (`:45-46`); estos dos no.

**Propuesta:** que deleguen en `explicar/anomalias` y en la previsión común.

**Esfuerzo:** S.

**Recomendación:** unificar (es cerrar F5 del motor analítico).

### D-24. Tercer planificador en la API

**Qué:** `collaboration/_scheduler.py` es un bucle `asyncio` en cada proceso de la API (`while True`, cada 30 s,
`:157-164`). Hace tres cosas:
- envía mensajes programados;
- **despierta los flujos del diseñador SD** (`_tick_workflow_engine`, que llama a `workflow_engine.tick_waiting`);
- lanza `_maybe_run_daily_tasks`.

Todo lo demás corre en Celery beat (67 entradas), con APScheduler como espejo intencionado (`main.py:_replicar_celery_beat`).

**Impacto:** con varias réplicas de la API, cada una corre el tick, lo que da ejecuciones dobles. Además, queda fuera
de la observabilidad del worker.

**Propuesta:** pasar el `tick_waiting` y las tareas diarias a beat. Es el reloj de M5 en FLUJOS P0.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-25. Paginación

**Qué:** `services/pagination_service.py` (5 ficheros, entre ellos `billing_reports/history_service.py`) frente a
`app/core/paginacion.py` (28).

**Propuesta:** dejar `core/paginacion`.

**Esfuerzo:** S.

**Recomendación:** unificar.

### D-26. Etiquetas

**Qué:**
- `wiki_tags` + `wiki_page_tags` (`cmdb.py:25/40`, 1 fichero).
- `notebook_tags` (`cuaderno.py:174`, 3).
- `document_tags` (`documents.py:226`, 1).
- `endpoints/labels.py` existe, pero sin tabla propia.

**Propuesta:** una tabla `tags` más `tag_links` polimórfica.

**Recomendación:** dudoso. Wiki y documentos están en la zona del gestor documental (F4): decidirlo después de F4.

### D-27. Adjuntos

**Qué (7 tablas de metadatos de fichero):**
- `expense_attachments`
- `notebook_attachments`
- `alm_adjuntos` (1 fichero)
- `collaboration_attachments` (+ `_versions`)
- `portal_conversation_attachments`
- `sd_channel_attachments`
- `client_documents` (1 fichero)
- `supplier_documents` (2 ficheros)

Todo ello frente a `documents` + `document_versions`, que tienen permisos, etiquetas y accesos.

**Impacto:** el antivirus, la DLP, la retención y la supresión RGPD se aplican por tabla.

**Propuesta:** `documents` como almacén y tablas de enlace por entidad.

**Recomendación:** dudoso. Es justo el terreno de [GESTOR_DOCUMENTAL.md](GESTOR_DOCUMENTAL.md): no tocar hasta que
cierre F4. `alm_adjuntos` y `client_documents` (1 uso cada una) serían las primeras.

### D-28. Notificaciones y alertas (datos)

**Ya unificado:** el servicio (`services/notifications.py`, hallazgo 23).

**Datos:**
- Notificaciones: `notifications` (19 ficheros), `collaboration_notifications` (8) y `dashboard_notifications` (2).
- Alertas: `alerts` + `alert_configs`, `resource_alerts`, `imputation_alerts`, `sw_risk_alert_log`,
  `alm_renewal_alerts` y `sd_monitoring_alerts`.

**Propuesta:** las `*_alerts` generan una fila en `notifications` en vez de tener bandeja propia.
`dashboard_notifications` pasa a `notifications`.

**Recomendación:** dudoso. Algunas alertas tienen estado propio (reconocida, resuelta) que la bandeja no tiene.

### D-29. Estados de tarea

**Qué:**
- `custom_task_statuses` (`settings.py:186`, catálogo de empresa: `value`, `label`, `color`, `is_default`).
- `workflow_states` + `workflow_transitions` (`custom_fields.py:20/45`, por proyecto: `value`, `name`, transiciones).
- `custom_project_statuses` y `pipeline_stage_configs` siguen el mismo patrón para otras entidades.

**Recomendación:** dudoso. Puede ser una capa intencionada (defecto de empresa y excepción por proyecto). Si lo es,
documentarlo; si no, `workflow_states` con `project_id` nullable.

### D-30. IA: clientes y fachadas

**Ya unificado:** la llamada común `ai_provider_service.call_ai` (`despacho.py:303`), con gobernanza y gasto.
`ai_modules._base.call_ai_unified` delega en ella.

**Queda:**
- `ai_tools.py` (350 l.) tiene sus propios clientes HTTP por proveedor para *tool use* (`_turno_anthropic`,
  `_turno_openai`, `_turno_gemini`, `:225-262`), en paralelo a `ai_provider_service/clientes._call_anthropic`,
  `_call_openai_compat` y `_call_gemini`.
- Fachadas de reexportación: `ai_chat_service.py` (82 l., 2 importadores) y `ai_modules_service.py` (60 l.,
  3 importadores). La auditoría del 22-11 (§7.15) dice que existen para los *monkeypatch* de los tests.

**Recomendación:** dudoso. Unificar el transporte HTTP (cabeceras, tiempos de espera, SSRF y reintentos) en
`clientes.py` con un parámetro `tools` tiene valor. Las fachadas son de bajo valor.

### D-31. Similitud y embeddings

**Ya unificado:** el servicio de vectores `conocimiento/vectores.py` (`codificar_uno`, `coseno`).

**Queda:**
- `service_desk/incident_intelligence_service.py:54` `_cosine_similarity`, más un vectorizador de 3-gramas de respaldo.
- `semantic_classifier.py:173/195` `_vectorize` TF-IDF y `_cosine` (motor semántico propio, 1 021 l.).

**Recomendación:** dudoso. Revisarlo después de F4 del gestor documental. Los coseno sí se pueden quitar ya (S).

### D-32. Riesgo de proyecto

**Qué:**
- `cab_service/riesgo.compute_risk_score:114`: reglas de plazo, presupuesto, alcance y recursos, en
  `project_risk_scores`.
- `ai_modules/predictions.predict_overrun_ml:177` y `/predictions/portfolio-risk`.
- `RiskScoresPage` muestra los dos.

`risk_scoring.py` (probabilidad × impacto del registro de riesgos) es otra cosa y está bien.

**Recomendación:** dudoso. Dos lecturas (reglas e IA) pueden convivir si la pantalla las distingue. Revisar que no
den semáforos contradictorios.

### D-33. `/documents` con 3 routers

**Qué:** `documentos_gestor.router`, `documents.router` y `documents_collab.router`, todos con rutas `/documents…`
sin prefijo (`routers/delivery.py:98-102`). Funciona solo por el orden de registro: el comentario dice que
`GET /documents/{doc_id}` se tragaría `/documents/carpetas`.

**Recomendación:** dejar a F4 del gestor documental, que es quien lo lleva.

### D-34. Columnas redundantes

**Qué:**
- Importes: 316 columnas `Float` en 62 ficheros frente a 107 `Money` en 28.
- `created_by` (65 ficheros) frente a `created_by_user_id` (13).
- `*_name` copiado junto al id: `client_name` en 5 modelos, `author_name`/`user_name` en 6.
- No hay doble convención de empresa: `organization_id` en todo; `org_id` es un `synonym` en `abac.py` y `tenant_id`
  es el tenant de Teams.

**Recomendación:**
- Float→Money: dejar, ya planificado como A-MOD2 (auditoría 03 §7.9).
- `created_by`: dudoso (renombrar no aporta nada al usuario).
- `*_name`: dejar donde sea una foto intencionada (factura, auditoría). Revisarlo en RGPD: es dato personal duplicado
  que la supresión debe cubrir.

### D-35 a D-43. Frontend

**D-35. Descargas a mano.**
- `utils/helpers.ts:165` `downloadBlob` (19 usuarios).
- 18 ficheros crean el ancla a mano: ReciboAnalitico, BiGdprPanel, certificaciones/comun, GestionHorasExtra,
  PageHeader, SeguirPresupuesto, BIProjectDetailPage, BPMPage, ChatAdminPage, ImportPage, InvoicesPage,
  OrganizationsPage, SimuladorYCuellos, Campanas360, PortalRoadmapYDocumentosSections, RecertificacionSection,
  SettingsIdiomasSection y PanelDeReporte (×2).
- Unificar. S.

**D-36. Diálogos propios.** `ui/Modal` se usa en 223 ficheros. Diálogos propios:
- SmartScheduleModal:165
- Layout:157 (atajos)
- VoiceCommandModal:207
- GovernedConversationsPiezas:238
- EVMPage:124
- PortfolioPage:224
- WikiPage:741 (presentación)
- chat/BusquedaYEnlaces:29/102
- chat/ModalesDeConversacion:106/235
- ChangeManagementTab:126
- ResourceSchedulerPage:199 (popover)

Unificar los modales; dejar la presentación de la Wiki y el popover. M. Encaja con la memoria «diseño siempre
estándar: arreglar en el kit + vigilante».

**D-37. Tipos repetidos.**
- `Client` (`services/api/tipos.ts:15` y `ClientsPage.tsx:63`).
- `Task` (`tareas/compartido.tsx:34`).
- `Sprint` (`tipos.ts:94` y `tareas/compartido.tsx:111`).
- `Risk` (`tipos.ts:46` y `ProjectDetailPage.tsx:42`).
- `Resource` (`ResourcesPage.tsx:174`).

Pasarlos a `services/api/tipos-*`. S-M.

**D-38. Moneda a mano.** `useFormatoMoneda` lo usan 57 ficheros. A mano:
- `RevenuePage.tsx:195`
- `dashboard/DashKit.tsx:372`
- USD de IA: `AIHubPage.tsx:116` y `TraduccionSection.tsx:143`

Los dos primeros pasan a `formatearMoneda`. Para los de IA, añadir una opción de decimales. S.

**D-39. Estado sin red.**
- `hooks/useOnlineStatus.ts` (24 l., 1 usuario).
- `hooks/useOfflineSync.ts` (44 l.), que repite `useState(navigator.onLine)`.
- `cuaderno/useSinRed.ts`.

Una sola fuente. S.

**D-40. Redirecciones.** `App.tsx` tiene 14 `<Navigate>` de rutas antiguas. `/settings/workflows` y `/workflows` van
al mismo sitio. Dudoso: quitarlas rompe marcadores de los usuarios. S.

**D-41. `EpicGanttPage`.** 322 l. con barras propias. `components/GanttChart.tsx` (744 l.) lo usan `GanttPage` y
`ProjectsPage`. Dudoso: el roadmap de épicas tiene dependencias propias. M.

**D-42. `PortalUI.tsx`.**
- 487 l., 15 componentes, 18 importadores.
- `PortalTabs`, `PortalButton`, los campos y `PortalModal` ya usan el kit.
- Existe para no acoplar el portal al contexto del operador.

Dejar, o adelgazar a envoltorios. L.

**D-43. Mensajes de error.** `utils/mensajeDeError.ts` (21 l., 3 usuarios) y `utils/errorDelOperador.ts` (32 l.,
2 usuarios) repiten el *cast* de `response.data.code/params`. Uno es del portal y otro del operador. Dejar. S.

### D-44. Documentación contradictoria

- `docs/CERTIFICACIONES.md:50` dice que `cert_auditorias`, `cert_hallazgos`, `cert_acciones`, `cert_accesos` y
  `cert_accesos_registro` «ya no existen con ese nombre» (migración 225 → `aud_*`).
- Pero la tabla de `:51` y siguientes y `:202` las siguen describiendo como tablas vigentes.

Propuesta: en CERTIFICACIONES.md, que esas filas remitan a [AUDITORIAS.md](../AUDITORIAS.md) §3. Cuando llegue F7, el
manual de Certificaciones debería quedar como capítulo de Auditorías.

Las parejas «propuesta + manual» (`propuestas/X.md` y `docs/X.md` para AUDITORIAS, CERTIFICACIONES y
MOTOR_ANALITICO) **no** son duplicados: están enlazadas entre sí y cada una tiene su papel.

---

## 3. Mirado y descartado (falsos duplicados o ya unificados)

**Backend, ya unificado (comprobado en el código):**
- Correo SMTP: `notification_service` es el único que importa `smtplib` (hallazgo 20, vigilado por
  `tests/test_correo_un_solo_emisor.py`). Los `_send_email` de D-12 delegan en él.
- Notificaciones en la aplicación: un servicio (`notifications.py`; `realtime_notifications` borrado, hallazgo 23).
- Tipos de cambio: un resolutor (`currency_rates_service.tipo_de_cambio`). `exchange_rate_service.get_rate` y
  `profitability_service.get_fx_rate` delegan (A41). `exchange_rates` frente a `currency_conversion_logs` son tasas
  frente a registro.
- Margen de proyectos: un cálculo (`margen_de_proyectos.py`, §7.2). Panel, BI y EVM leen de él.
- SSRF: `automations_service._motivo_de_rechazo_ssrf` y `bookings_service._validate_provision_url` delegan en
  `core/outbound_url`.
- `log_action` duplicada en IA: ya es una. `capacity_service`: duplicado literal retirado.
- Categorías de gastos: una fuente (`gastos_avanzados`).
- Planificador APScheduler: es espejo de beat a propósito y retira sus 7 trabajos duplicados (`main.py:297`).
- Exportador único de analítica: existe y lo usan entregas de BI, `bi_export`, `alm_uso` y `analytics_extended`. Los
  restos están en D-22.

**Backend, distintos aunque se parezcan:**
- `capacity_service` (planes) frente a `capacity_planning_service` (reservas): dominios distintos. Solo la nivelación
  es gemela (D-11).
- `billing_reports/` (solo `history_service.py`) frente a `billing_reports_service/`: nombre confuso, no duplicado.
- `cmdb_service.py` (wiki, Kanban y calendarios SLA) frente a `cmdb/`: nombre engañoso, no duplicado. Su parte SLA
  está en D-04.
- Plantillas: `template_documents`/`template_roles` (marketplace) cuelgan de `project_templates`, así que es la misma
  familia. Las demás plantillas (correo, tickets, cuaderno, wiki, propuestas, PIR, RCA, prompts, presupuestos,
  formularios) son contenidos de dominios distintos.
- `client_users` (acceso al portal) frente a `client_contacts` (ficha): distintos. Convendría enlazarlos, pero no es
  duplicado.
- `resource_bookings` frente a `calendar_events`; `risks` frente a `sw_risk_snapshots`, `burnout_risk_snapshots` y
  `supplier_risk_assessments` (otros dominios); `app_settings` frente a las configuraciones tipadas por módulo:
  diseño legítimo.
- `approvals.py` frente a `approval_builder.py`: el mismo motor partido por función.
- `conocimiento` (índice y preguntas) frente a `documents` (almacén).
- `aud_*` y `cert_*`: ya unificados por la migración 225 (subclases).
- `/search`: 15 rutas en 10 endpoints, cada una sobre su dominio. Los índices (`collaboration/_search`, FTS del KB,
  pgvector de conocimiento) se tratan en D-31.
- `risk_scoring.py` (probabilidad × impacto): pieza común, bien.
- Esquemas con nombres genéricos repetidos (`DecisionIn` ×7, `ConfigIn` ×6…): tienen campos distintos.
- `WebhookCreate` (colaboración y enterprise) y `PermissionUpdate` (enterprise y grc): cada uno es de su recurso. Si
  se hace D-17, el primero se va solo.

**Frontend, comprobado:**
- `services/api.ts`: es una fachada de 16 líneas sobre `services/api/` (626 importadores).
- `collaborationApi.ts`: dominio propio.
- Llamadas directas: solo 2 `fetch` (`RouteBoundary`, el propio cliente).
- Permisos: un solo camino (`permisos/usePermiso.ts`). Las 16 apariciones de `.role ===` son roles de chat o de
  contacto, no de permiso.
- Validación: cliente (Zod) y servidor (422) en capas, no duplicada.
- Fechas: `fechas.ts`, `periodo.ts` y `helpers` son capas distintas. Solo hay 5 `toLocaleDateString` sueltos.
- Kit: `<table>` fuera de `ui/Tabla`: 0. `type="date"` crudo: 1 (`RecursosTecnicosDelProyecto.tsx`). Paginación,
  tabs, skeletons y Drawer: centralizados. CSS que redefina clases del kit: 0.
- i18n: operador (es/en/zh) y portal (8 idiomas) son dos catálogos a propósito, con puente en `useTextoUi`.
  `useTraduccion` es traducción de chat, no i18n.
- Hooks de nombre parecido con fuentes distintas: `useCatalogo`, `useListas` y `useCifraDelCatalogo`;
  `useOrgSettings` y `useUserPreferences`; `useAvisosEnVivo` (WebSocket) y `useNotificationBadges` (contadores).
- Páginas «gemelas» que en realidad son pestañas de una carcasa:
  - `TimePage` (Imputar, Timer, Timesheets);
  - `InboxPage` (Notifications, Mentions, Approvals, BPM, cuaderno, PIR);
  - `SupportDashboardPage` (envoltorio de `MetricsDashboardTab`);
  - `SettingsPage` sobre `catalogoDeAjustes`.
- Páginas distintas:
  - `ClientPortalPage`, `PortalClientePage` y `PortalPublicViewPage` (operador, portal, enlace con token);
  - `DocumentsPage`, `CuadernoPage` y `WikiPage`;
  - `WorkflowsPage`, `AutomationsPage` y `BPMPage` (sus motores están en D-01);
  - `ReportsPage`, `ReportBuilderPage` y `ExportsPage`;
  - `RisksPage` (registro) y `RiskScoresPage` (puntuación; ver D-32);
  - `CapacityPage`, `ResourceForecastPage`, `PlanificacionDeRecursosPage` y `ResourceSchedulerPage`, que llaman a
    APIs distintas (`/capacity`, `/resource-forecast`, `/resources`, `/bookings`). Solo la nivelación es gemela (D-11);
  - `ApprovalsPage` y `aprobaciones/MisPendientes` (las dos sobre `approvalsApi`; la página es la carcasa);
  - `IntakeFormPage` (formulario público con `apiPublica`) y `CarteraIntakePage` (`carteraApi`).
- Paneles: Projects, Work, Team, Finance y `MetricsDashboardTab` comparten `DashKit`.

**Documentación:** parejas propuesta + manual enlazadas (AUDITORIAS, CERTIFICACIONES, MOTOR_ANALITICO).
`CONFIGURACION.md` (mapa de pantallas) frente a `REFERENCIA_DE_AJUSTES.md` (cada ajuste, vigilado por test):
complementarios.

**No medido a fondo:**
- Los importadores: `billing_reports_service/importacion.py` (ver D-06), los de CMDB, ALM y Jira. No se ha comparado
  si comparten validación más allá de D-06.
- Las semillas: `seed_parts/*` frente a `advanced_config_service/semillas.py` frente a `seed_*.json`. Se han visto,
  pero no se han comparado fila a fila.

Ninguna de las dos cosas se da por duplicada sin medirla.
