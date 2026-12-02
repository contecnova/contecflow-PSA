# Duplicados en toda la herramienta: inventario medido

**Fecha:** 30-11-2026. **D-01 y D-18 hechos el 30-11-2026** (paso 2 de FLUJOS_EN_BPM.md; migración `238_flujos_motor_comun`).

**Estado de las pruebas (01-12-2026):** las fichas de abajo dicen «sin probar» con la fecha en que se escribieron. Todo lo hecho hasta el 01-12-2026 entró en la prueba general de ese día (commit `c2eebd3f`, tests de lo tocado en verde; ver `docs/auditoria/2026-11-22/ESTADO_Y_COLA.md` §8, 3s). Lo pendiente de cada ficha sigue siendo pendiente.

**Encargo del usuario:** «mira por toda absolutamente toda la herramienta sin adivinar, midiendo, y encuentra todo lo
que esté duplicado … primero dame el listado de cosas y luego vemos si hay que hacerlo o no uno a uno».

**Qué es este documento:** el inventario medido. **30-11-2026:** los bloques 1 y 2 aprobados por el usuario están
hechos (sin probar todavía): cada ficha lleva su «✅ hecho» con lo que se hizo, o el motivo si al medirla no era un
duplicado. El bloque 3 (los que necesitan migración: D-02, D-03, D-04, D-16, D-17, D-20) también: D-02, D-03, D-04 y
D-20 hechos con la migración `229_duplicados_con_migracion`; D-16 y D-17 medidos de nuevo y no forzados (⏸, con el
motivo en su ficha). El bloque 4 (D-14, D-15, D-36, D-37) también, con la migración
`230_bitacoras_en_auditoria_comun` para D-15. **Dudosos (30-11-2026, misma ronda):** D-19, D-26 a D-32, D-40 y D-41 medidos de nuevo con el
estado actual (bloques 1-3, gestor documental F0-F5 y Auditorías F0-F2 hechos). Hechos: D-28 (en parte), D-30, D-31 y
D-41, más los restos D-04 (festivos de la empresa en el SLA, decidido) y D-16 (secretos de Slack), con la migración
`232_duplicados_dudosos`. No se fuerzan, con el motivo medido en su ficha: D-19, D-26, D-27, D-29, D-32 y D-40.
El resto sigue como propuesta.

**Ronda del 01-12-2026 (punto 8b de ESTADO_Y_COLA §8; orden del usuario: «nada nunca ha de ser parcial»).**
- **D-26 ✅ hecho completo** (sin probar): etiquetas en un solo modelo (`etiquetas` + `etiquetas_enlaces`), un solo
  servicio (`app/services/etiquetas.py`) y una sola pieza del kit (`Etiqueta`); migración `244_etiquetas_comunes`.
- **D-28 resto ✅ hecho completo** (sin probar): `notifications` es la bandeja común de avisos y alertas (chat,
  portal y las seis tablas de alertas); migración `252_bandeja_comun_de_avisos`.
- ~~**D-27 ⏸ NO hecho** en esta ronda~~: **✅ hecho completo el 01-12-2026** (sin probar), migración
  `257_adjuntos_en_el_gestor`: los adjuntos de los módulos son documentos del gestor propiedad de su módulo
  (`documents.modulo`), con su almacén (`document_versions.almacen`, sin copiar bytes); ver su ficha.

**Ronda «nada parcial» (30-11-2026, por la noche; orden del usuario: «esto a medias se ha de hacer completo»).** Hechos
completos, sin probar: D-15 resto (las seis bitácoras que quedaban, más lo auditable de la bandeja de eventos del
ticket, a la cadena común; migración `243_bitacoras_restantes_en_cadena`), D-30 (fachadas retiradas) y D-40 (tabla
única de redirecciones). D-29: hecha la parte duplicada (el flujo nuevo parte del catálogo de la empresa); la fusión
de tablas, no. **NO hechos en esta ronda (siguen ⏸, con lo que hay que hacer):**
- ~~**D-26 etiquetas**~~: ✅ hecho el 01-12-2026 (ver arriba y su ficha).
- ~~**D-27 adjuntos**~~: ✅ hecho completo el 01-12-2026 (ver su ficha; migración `257_adjuntos_en_el_gestor`).
- ~~**D-28 resto**~~: ✅ hecho el 01-12-2026 (ver arriba y su ficha).
- **D-19 maestros**: `alm_vendors` y `subcontractors` sobre un maestro de terceros único con tipo; `vendor_scores` y
  `cert_proveedores` sobre la evaluación de terceros común.
- ~~**D-16 resto**~~: ✅ hecho completo el 01-12-2026 (migraciones 253 y 258; ver su ficha).
- **D-17**: webhooks entrantes del chat (`collaboration_webhooks`) y `webhook_triggers` en un solo almacén de
  entrantes con destino (canal del chat o flujo).
- **D-32**: una sola puntuación de riesgo de proyecto con dos componentes (reglas y previsión) y un solo semáforo.
- **D-11**: retirar la ruta obsoleta `/bookings/gantt-leveling` y su cálculo (hoy alias fuera de OpenAPI).
- **D-29 resto**: `workflow_states` con `project_id` opcional como catálogo de la empresa y retirar
  `custom_task_statuses`.
- **Historiales de producto** (`sd_ticket_history`, CMDB, ALM) a la cadena común, medido en D-15.
Motivo: el tamaño (cada uno es una migración con datos, varios servicios y pantallas) no cabía con garantías en la
misma ronda que D-15; se dejan escritos aquí en vez de darlos por hechos.

**Lote B (01-12-2026, orden «nada parcial»; sin probar todavía: va en la prueba general).** Migraciones
`250_estados_de_tarea_un_modelo`, `251_webhooks_entrantes_comunes`, `253_secretos_de_conexiones_en_almacen_comun`
y `254_riesgo_de_proyecto_unico` (la 252 es del lote A). Tests: `tests/test_duplicados_lote_b.py` y adaptados.
- **D-11 ✅ hecho completo**: ruta `/bookings/gantt-leveling` y su cálculo retirados (medido: 0 llamantes).
- **D-29 ✅ hecho completo**: un solo modelo de estados (`workflow_states`: catálogo sin proyecto + flujo por
  proyecto enlazado al catálogo); `custom_task_statuses` retirada.
- **D-17 ✅ hecho completo**: webhooks entrantes en un solo sitio (registro, firma, recepción, reintentos y
  auditoría), con los del chat y los de los 17 proveedores ([WEBHOOKS_ENTRANTES.md](../integraciones/WEBHOOKS_ENTRANTES.md)).
- **D-16 ✅ hecho completo** (01-12-2026): las integraciones con varias conexiones por empresa (253) y, con la
  migración `258_secretos_restantes_en_almacen_comun`, todo lo demás que quedaba fuera: blobs de `AppSetting` (BI ETL,
  BI O365, asistente de reuniones), `ai_providers.api_key`, `cmdb_discovery_providers.config_json`,
  `sso_configs.oidc_client_secret`, `webhooks.secret`, e-firma, el webhook de Jira y los ajustes de respaldo con
  secretos. Ningún secreto de integración vive ya fuera de `integration_credentials` (ver ficha).
- **D-32 ✅ hecho completo**: pantallas, BI y Nexus (254) y, desde el 01-12-2026, la alerta de riesgo de proyecto
  sobre la fuente única (umbral por empresa, una alerta abierta por proyecto en la bandeja común; ver ficha).
- **D-19 ✅ hecho completo (01-12-2026, migración `255_terceros_maestro_unico`)**: maestro único de terceros con
  roles; `alm_vendors` retirada y fusionada; evaluaciones sobre el tercero único (ver ficha).
- **Historiales de producto ✅ hecho completo (01-12-2026, migración `256_historiales_de_producto_en_cadena`)**: ver
  D-15.
- **Barrido de «salidas con cabeceras técnicas o enumeraciones en crudo» ✅ hecho (01-12-2026)** con el cierre del
  punto 12d (textos del servidor): ver docs/GUIA_DE_DISENO.md §10.2 y `tests/test_salidas_legibles_2026_12_01.py`.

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

## 1. Tabla resumen (por valor y riesgo: arriba lo que más evita cifras o comportamientos distintos con menos coste; ✅ = hecho el 30-11-2026, sin probar)

| Id | Área | Qué está duplicado | Recomendación | Esfuerzo |
|---|---|---|---|---|
| D-01 ✅ | Motores | 8 motores de flujo/aprobación/estado (BPMN, aprobaciones, reglas, flujos de automatización, diseñador SD, demanda, políticas, máquinas de estado) | Unificar, ya planificado en FLUJOS_EN_BPM.md (paso 2): hecho P0-P6 (P4 y P6 completa en la segunda ronda del 30-11-2026) | L, migr. |
| D-02 ✅ | Datos | Comentarios de **tareas y tickets en dos tablas cada uno** (`task_comments`/`sd_ticket_comments` y `threaded_comments`), más otras 4 tablas de comentarios | Unificar | M, migr. |
| D-03 ✅ | Datos | Dos sistemas de campos personalizados para tareas: `custom_fields` (entity=task) y `project_custom_fields` | Unificar | S-M, migr. |
| D-04 ✅ | Datos | Calendarios SLA y festivos en 3 sitios: `sla_schedules`+`sla_holidays` (sin pantalla) frente a `sla_calendars`+`sla_calendar_holidays` (el motor SLA), más `holidays` | Unificar (retirar `sla_schedules`) | S-M, migr. |
| D-05 ✅ | Motores | Numeración de códigos por 4 caminos (`numbering`, `sla_service._siguiente_numero`, `certificaciones.siguiente_codigo` por conteo, `subcontratas.next_sub_code` por máximo) | Unificar | S |
| D-06 ✅ | Imputaciones | El importador CSV crea `Imputation` sin validar (ni topes, ni cierre, ni coste); el cronómetro tiene su propio tope diario | Unificar | S |
| D-07 ✅ | Servicios | `task_service.py` (994 l.) y `tasks/` tienen 5 funciones con el mismo nombre y cuerpo casi igual | Unificar | S |
| D-08 ✅ | API | Routers montados dos veces (`automations`, `ai_chat`, `ai_modules`) y 14 rutas `deprecated` en `advanced_config` duplicando `rate_cards` y otros | Unificar | S |
| D-09 ✅ | Esquemas | `SprintCreate/Update`, `ReorderBacklog`, `PortfolioIn`, `PortfolioProjectIn` y `NPSCreate` definidos en el endpoint y en `app/schemas`, con la copia de `schemas` muerta. `RateTableIn/RateEntryIn` repetidos en dos endpoints | Unificar | S |
| D-10 ✅ | Frontend | Dos objetos `settingsApi` con el mismo nombre (`services/settingsApi.ts` y `services/api/settings.ts`; 18 importadores del primero) | Unificar | S |
| D-11 ✅ | Motores | Nivelación de carga duplicada: `capacity_planning_service.get_gantt_leveling` (`/bookings/gantt-leveling`, 0 llamadas del frontend) frente a `planificador/nivelacion` | Unificar (retirar el viejo) | S |
| D-12 | Motores | Restos de dos programadores de informes: misma tabla y mismo beat, pero dos cálculos de «próxima ejecución», dos `_send_slack`/`_send_email` y `scheduled_reports_compat` | Unificar | S-M |
| D-13 ✅ | Integraciones | Slack/Teams: el transporte es uno (`entrega_saliente`), pero hay 7 funciones de entrada, dos con el mismo nombre `send_slack_message` y firma distinta | Unificar | S-M |
| D-14 ✅ | Service Desk | Funciones gemelas: asignación (4), auto-resolución (3 módulos, 2 364 l.), blast radius (2), RCA con IA (2), riesgo de cambio (2) | Unificar por función | M-L |
| D-15 ✅ (resto ✅ 243) | GRC | 10 bitácoras de auditoría o accesos además de `audit_logs` (1 con **0 usos**, 3 con 1) | Unificar en parte | M-L, migr. |
| D-16 ✅ hecho completo (253 y 258) | Integraciones | Credenciales en 6 almacenes (`integration_credentials`, `integration_configs`, `slack_configs`, `jira_configs`, `AppSetting`, `.env`) | Unificar | M, migr. |
| D-17 ✅ (251) | Integraciones | Webhooks salientes en dos tablas (`webhooks`+`webhook_deliveries`, 28 ficheros; `collaboration_webhooks`, 1) | Unificar | M, migr. |
| D-18 ✅ | CAB y cambios | Dos CAB (`cab_votes` y `cab_service.cast_cab_vote` frente a `sd_change_approvals` y `cab_workflow_service.cast_cab_vote`) y dos dominios de «cambio» con la misma forma | Dudoso: se resuelve con FLUJOS P3 (hecho: votos en `votos_de_comite`, quórum y segregación comunes) | M, migr. |
| D-19 ✅ (255) | Datos | Proveedores: 2 maestros (`alm_vendors`, `subcontractors`) y 3 evaluaciones (`vendor_scores`, `cert_proveedores`, `supplier_risk_assessments`) | Hecho completo: ficha única de tercero con roles (01-12-2026) | M, migr. |
| D-20 ✅ | Datos | Vistas guardadas en 3 tablas (`saved_filters`, `sw_saved_views`, `collaboration_saved_searches`) | Unificar | S, migr. |
| D-21 ✅ | Costes | Coste anual ALM calculado de 3 formas; la estimación para aprobaciones no convierte moneda | Unificar | S |
| D-22 ✅ | Exportación | PDF: 3 generadores sin la marca común; `report_pdf` y `report_pdf_service` se solapan. Excel/CSV: 2 libros y 5 `csv.writer` fuera del exportador único | Unificar | S-M |
| D-23 ✅ | Analítica | Restos de BI: z-score propio en `bi_smart_alerts/statistics.py` y Prophet propio en `bi_intelligence_service` | Unificar | S |
| D-24 ✅ | Planificadores | Un tercer planificador en un hilo de la API (`collaboration/_scheduler.py`) que despierta los flujos del SD y tareas diarias fuera de beat | Unificar (con FLUJOS P0) | S |
| D-25 ✅ | Servicios | Paginación: `pagination_service` (5 ficheros) frente a `app/core/paginacion` (28) | Unificar | S |
| D-26 ✅ | Datos | Etiquetas en 3 tablas (`wiki_*tags`, `notebook_tags`, `document_tags`) | Hecho completo (01-12-2026, migr. 244) | M, migr. |
| D-27 ✅ | Datos | Adjuntos en 7 tablas más `client_documents` y `supplier_documents` frente al gestor documental | ✅ hecho completo (01-12-2026, migración 257; sin probar) | L, migr. |
| D-28 ✅ | Datos | Notificaciones en 3 tablas y alertas en 6 tablas `*_alerts` | Hecho completo (232 y 01-12-2026, migr. 252) | M-L |
| D-29 ✅ (250) | Datos | Estados de tarea: `custom_task_statuses` (empresa) y `workflow_states` (proyecto) | Dudoso | S-M |
| D-30 ✅ | IA | `ai_tools.py` tiene sus propios clientes HTTP de Anthropic, OpenAI y Gemini (para *tool use*), en paralelo a `ai_provider_service/clientes.py`; hay 2 fachadas de reexportación | Dudoso | M |
| D-31 ✅ | IA | Similitud y embeddings: 3 funciones coseno y 2 vectorizadores propios además de `conocimiento/vectores` | Dudoso: después de F4 | S-M |
| D-32 ✅ (254; alerta 01-12-2026) | Riesgo | Riesgo de proyecto calculado por reglas (`cab_service/riesgo`) y por ML (`ai_modules/predictions`) en la misma pantalla | Dudoso | M |
| D-33 | API | `/documents` lo sirven 3 routers sin prefijo propio; se sostiene por el orden de registro | Dejar a F4 | M |
| D-34 | Datos | Columnas redundantes: importes `Float` frente a `Money`, `created_by` frente a `created_by_user_id`, `*_name` copiados | Dejar (A-MOD2 ya planificado) o dudoso | L, migr. |
| D-35 ✅ | Frontend | 18 ficheros con descarga «a mano» en vez de `downloadBlob` | Unificar | S |
| D-36 ✅ | Frontend | ~12 diálogos propios con `role="dialog"` en vez de `ui/Modal`/`Drawer` | Unificar | M |
| D-37 ✅ | Frontend | Tipos TS declarados dos veces: `Client`, `Task`, `Sprint`, `Risk`, `Resource` | Unificar | S-M |
| D-38 ✅ | Frontend | Moneda formateada a mano (RevenuePage, DashKit, 2 de IA) | Unificar | S |
| D-39 ✅ | Frontend | Estado sin red calculado en 3 hooks (`useOnlineStatus`, `useOfflineSync`, `cuaderno/useSinRed`) | Unificar | S |
| D-40 ✅ | Frontend | 14 rutas de redirección en `App.tsx`, 2 al mismo destino | Dudoso | S |
| D-41 ✅ | Frontend | `EpicGanttPage` pinta sus barras sin `GanttChart` | Dudoso | M |
| D-42 | Frontend | `PortalUI.tsx` (487 l., 15 componentes) es un mini-kit paralelo, ya delegado a medias | Dejar o adelgazar | L |
| D-43 | Frontend | `mensajeDeError` y `errorDelOperador` repiten el mismo *cast* | Dejar | S |
| D-44 ✅ | Docs | `docs/CERTIFICACIONES.md` describe como vigentes tablas `cert_*` que la migración 225 movió a `aud_*` (se contradice dos líneas más arriba) | Unificar | S |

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

**✅ hecho (30-11-2026, sin probar todavía)** — paso 2 de [FLUJOS_EN_BPM.md](FLUJOS_EN_BPM.md) (plan y estado
en su §3, detalle en §6). Núcleo común `app/services/flujos_comunes/`:
- **Un lenguaje de condiciones** (`condiciones.py`): el árbol de políticas con traza y tres valores; los 6
  evaluadores de M1-M6 se retiran y sus formas se leen con adaptadores (paridad antes/después en
  `tests/test_flujos_comunes_paridad.py`, diferencias de borde en FLUJOS §6.2).
- **Un reloj** (`reloj.py`): beat `flujos-reloj` sustituye a 5 entradas; plazos de aprobación y demanda en
  horas de reloj o laborables del motor SLA (`FLUJOS_PLAZOS_EN_HORARIO_LABORAL`); `vencimientos()` sin copiar.
- **Una forma de aprobar** (`aprobaciones.py`): segregación (también en el CAB de proyecto y en el nodo del
  diseñador, que no la tenían) y quórum comunes; ver D-18.
- **Acciones comunes** (`acciones.py`): webhook ×3, ticket ×2 y tarea ×2 → 1 cada una; catálogo único.
- **Un registro con duración**: `workflow_executions` ya mide (abre, espera, cierra); `ejecuciones.py` lee
  todos los motores en una forma común.
- **P4 hecha en la segunda ronda (30-11-2026, sin probar todavía)**: M4 y M5 ejecutan en el motor BPMN común
  (M1). Acciones BPMN `flujo_paso` y `sd_nodo` (la misma función de paso de M4 y el mismo ejecutor de nodo de
  M5), traducción de cada definición a proceso ejecutable regenerada al guardar (con huella), convivencia con
  lo que está en curso en el motor viejo, interruptor por empresa `FLUJOS_EN_MOTOR_BPMN` y uso/duración del
  BPM leídos de las instancias. **P6 completa**: el motor viejo de M4 y M5 se retira solo cuando se vacía
  (copia a `bpmn_instances` con los mismos ids, comprobación fila a fila, histórico de solo lectura y vuelta
  atrás). Detalle en FLUJOS §6.4. Se sigue sin mover el almacenamiento de votos de demanda/diseñador a M2
  (FLUJOS §6.3). Políticas (M7) es el lenguaje común; las máquinas de estado (M8) no son un motor de pasos y
  siguen en el BPM como en el paso 1.
- Migraciones `238_flujos_motor_comun` (D-18) y `240_flujos_en_motor_bpmn` (P4/P6). Tests:
  `tests/test_flujos_comunes.py`, `tests/test_flujos_comunes_paridad.py`, `tests/test_flujos_p4_paridad.py`.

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

**✅ hecho (30-11-2026, sin probar).** Medido de nuevo antes de tocar: igual que arriba (`task_comments` 2 ficheros,
`threaded_comments` 3 más la semilla, `wiki_comments` 1; el detalle del ticket mezclaba los hilos de `threaded_comments`
como **públicos** y con autor «Usuario»). Hecho:
- **Tareas**: un solo hilo, `threaded_comments` (`entity_type = "task"`). `POST /tasks/{id}/comments` escribe ahí (con
  sus menciones, como el hilo) y `Task.comments` (lo que devuelve `TaskOut`) lo lee; `/epics/comments` ve lo mismo.
  `TaskComment` retirado; `ThreadedComment` gana `author`, `task_id`/`author_id` de lectura y `origen`.
- **Wiki**: `wiki_comments` → hilo `"wiki_page"` (mismos ids, con respuestas). Las rutas `/epics/wiki/pages/{id}/comments`
  y `/epics/wiki/comments/{id}/resolve` no cambian; ahora exigen ver la página (antes, comentar o resolver no la miraba).
- **Tickets**: el hilo es solo `sd_ticket_comments`. Las filas de ticket de `threaded_comments` pasan allí como **notas
  internas** (las borradas, retiradas); `/epics/comments` con `entity_type=ticket` lee y escribe notas internas (sin
  respuestas: 422 `hilo_ticket_sin_respuestas`); `ticket_read_service` ya no mezcla nada. La semilla ya no crea hilos de
  ticket.
- Borrar de verdad una tarea, página, épica o proyecto borra su hilo (escucha `after_delete`; antes había clave ajena
  en `task_comments`/`wiki_comments`).
- **No se fuerzan** (medido): `demand_comments` (autor del portal de clientes `author_client_id` → `client_users`, fase
  del expediente y `internal`: meterlo en el hilo exige tres columnas que solo usa la demanda) y `dashboard_comments`
  (se ancla a un `dashboard_key` + `widget_id` de texto, no a una fila, y lleva `resolved_at/resolved_by` propios, con
  su RGPD en `bi_collaboration_service/rgpd.py`). Las notas de presupuesto y de retro no son hilos (como decía la ficha).
- Migración 229 (copia con los mismos ids, comprobación fila a fila, borra `task_comments` y `wiki_comments`; deshacer
  real). GRC: auditoría y supresión RGPD sin cambios (la supresión es genérica por columnas de identidad; el autor sigue
  siendo un id de `users`); ni `task_comments` ni `wiki_comments` tenían retención ni bloqueo legal propios; el ámbito de
  lectura de cada hilo es el de su entidad (`exigir_lectura_de_hilo`). BPM: sin cambio de proceso.
- Tests: `tests/test_duplicados_bloque_3.py`.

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

**✅ hecho (30-11-2026, sin probar).** Medido de nuevo: igual. Se queda `custom_fields` (+ `project_id` con FK a
`projects` y `show_in_list`); `project_custom_fields`/`project_custom_field_values` → `custom_fields` (`entity = "task"`)
/ `custom_field_values` (`entity_id` = la tarea) con los mismos ids (migración 229). `custom_fields_service` (rutas
`/custom-fields/{project_id}…`, sin cambios) trabaja sobre la tabla única: la lista del proyecto trae también los
campos de tarea **de la empresa** (`de_empresa`, de solo lectura en la pantalla del proyecto, etiqueta «De la
empresa»), la clave no puede chocar con ellos, guardar valores solo acepta campos que valen en ese proyecto y borrar es
baja lógica (antes se perdían los valores). Ajustes (`/advanced-config/custom-fields`) solo ve y toca los de la
empresa. Así los informes y el motor analítico leen un solo sitio. GRC: sin datos personales nuevos; privilegios sin
cambios (proyecto: `proyectos.dirigir`; empresa: `org.administrar`). BPM: sin cambio. Tests:
`tests/test_duplicados_bloque_3.py`.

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

**✅ hecho (30-11-2026, sin probar).** Medido de nuevo: `sla_schedules` sigue sin pantalla (0 usos en `frontend/src`).
`sla_schedules`/`sla_holidays` → `sla_calendars`/`sla_calendar_holidays` con los mismos ids (migración 229; `work_days`
JSON → CSV, horas → «HH:MM», sin horas 09:00-17:00 que era lo que calculaba; columnas nuevas `is_default`, `origen` y
`country`). Las 5 rutas `/bookings/sla-schedules*` quedan como **alias documentados** (`deprecated`) sobre los
calendarios del motor, con la misma respuesta; el vencimiento lo calcula ya el motor SLA (`sumar_horas_sla`: zona y
minutos, que el cálculo propio ignoraba). Semilla `v13` sin `sla_schedules`. Borrar un festivo por el alias es baja
lógica, como en la pantalla. **Pendiente de producto (no se fuerza):** si los festivos de `holidays` (Ajustes →
calendario laboral) deben contar en el SLA; hoy el SLA cuenta los de los calendarios SLA y los «festivos generales»
(`applies_to_all`). GRC: sin datos personales; privilegios de las rutas sin cambios. Tests:
`tests/test_duplicados_bloque_3.py`.

**✅ resto hecho (30-11-2026, sin probar; decidido por el usuario).** Los festivos de la empresa (`holidays`, Ajustes ›
calendario laboral, los de toda ella: sin sede ni `applies_to`) cuentan como no laborables en el SLA **por defecto**:
`sla_service.festivos_de_empresa`, el mismo criterio que el calendario de empresa del planificador. Cada calendario SLA
tiene la opción **Contar los festivos de la empresa** (`sla_calendars.cuenta_festivos_empresa`, `NOT NULL`, por
defecto verdadero; migración 232) para no contarlos. Con horario propio o sin política cuentan siempre. La
comprobación de un día de la pantalla usa el mismo criterio (devuelve `company_holiday`). Nunca se mezclan los de otra
empresa. **Cambio visible:** un vencimiento que cruce un festivo de Ajustes se alarga ese día. GRC: sin datos
personales; privilegios de la pantalla sin cambios (`sd.disenar_flujos`). Tests: `tests/test_duplicados_dudosos.py`.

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


**✅ hecho (30-11-2026, sin probar).** Una sola función de numeración, `numbering._numerar`, con dos envoltorios (`next_numbered_code` y
`siguiente_codigo`). Secuencia por (empresa, entidad) bloqueada hasta el commit, que **arranca en el mayor número ya
usado** de la entidad en la empresa y **salta cualquier código ocupado** (filas a mano, semillas, importaciones);
respeta la configuración de la empresa (prefijo, relleno, año, reinicio anual). Registro de la tabla de cada entidad
en `CODIGO_DE_ENTIDAD`. Arregla el **500 de «Certificaciones › contecflow como proveedor»** (PRJ-0001 sembrado y
secuencia nueva en 0), que afectaba a todas las altas de proyecto.
- Pasan a la común: tickets, problemas, KB y CI (`sla_service._siguiente_numero`), subcontratas (`next_sub_code`,
  antes `max(code)` de texto), sprints (antes `max(number)+1`), proyectos al convertir una oportunidad
  (`bookings_service/pipeline_e_informes.py`, antes «último + 1» con 3 cifras), proyectos sin código del importador
  CSV (antes `IMP-{posición}`), tareas creadas desde el chat (antes `CHAT-` al azar) y Certificaciones (CERT, NIS2, y
  AUD/HAL por la de Auditorías: la copia de Certificaciones contaba solo su subclase y podía repetir códigos).
- Entidades cubiertas (medidas): proyecto, tarea, factura, CR de proyecto, entregable, contrato, orden de trabajo,
  oportunidad, riesgo, gasto, demanda, cambio ITIL, incidente mayor, lección, PIR, ticket, problema, KB, CI,
  subcontrata, peticiones del portal (FR, CR, UAT), cargo interno, sprint, programa y NIS2 de Certificaciones.
- **No hecho:** `auditorias/datos.siguiente_codigo` (AUD, HAL, PRA, PLA) sigue con `count()+1`: es zona de Auditorías
  F1 en curso y el cambio se denegó. Queda anotado como excepción en el vigilante; son pocas líneas (ver
  [NUMERACION.md](../NUMERACION.md) §5).
- Sin migración: la regla «arranca en el mayor» siembra cada secuencia la primera vez.
- Doc: [NUMERACION.md](../NUMERACION.md). Tests: `tests/test_duplicados_bloques_1_y_2.py` (PRJ-0001 sin secuencia →
  PRJ-0002, ocupado → se salta, dos empresas, `siguiente_codigo`, y el vigilante de `max()+1`/`count()+1`/
  `PREFIJO-{n:04d}` fuera de `numbering`).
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


**✅ hecho (30-11-2026, sin probar).** El importador CSV de imputaciones pasa cada fila por `crear_imputacion_validada` (la misma puerta que el
formulario, el cronómetro, Slack, bots y voz), validada como la persona dueña de las horas: cierre de periodo, fecha
futura, pertenencia al proyecto, tarifa, topes diario y semanal, duplicados, horas extra, `cost_amount` y
`hourly_rate_snapshot`, y la hoja semanal que va a aprobación. Una regla incumplida rechaza solo esa fila (con su
`code` en el detalle del trabajo). Usuario y proyecto se buscan acotados a la empresa de quien importa. El tope diario
es uno: `alta.comprobar_tope_diario` (`TOPE_DIARIO_HORAS = 24`), que usan el alta y el cronómetro (antes copia propia).
`crear_imputacion_validada` acepta `work_type`. **Cambio visible (es el arreglo):** filas que antes entraban sin
control ahora se rechazan. Tests en `tests/test_duplicados_bloques_1_y_2.py`.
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


**✅ hecho (30-11-2026, sin probar).** Las cinco consultas viven solo en `tasks/queries.py`; `task_service` las reexporta (mismo objeto, lo
vigila `tests/test_dominio_de_tareas_una_sola_vez.py`). Había una **tercera copia** de `get_project_member_ids` en
`semantic_engine_service`, que ahora delega. La firma que queda es `(db, project_id)` (el endpoint de tareas que usaba
`(project_id, db)` se ajustó) y conserva el filtro de miembros activos, que solo tenía una de las copias:
`semantic_engine` ya no propone a miembros dados de baja. `get_task_by_id` conserva el acotado por empresa como
parámetro. De paso: `task_service` usaba `logger` sin definirlo en `_registrar_sugerencia_de_alta`.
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


**✅ hecho (30-11-2026, sin probar).** Un prefijo por router: `/automations` y los montajes sin prefijo de IA (`/ai/…`, `/contracts-ai`,
`/voice/…`, `/smart-schedule`…). El frontend dejó de llamar a `/ai-modules/…` (7 llamadas) y **se arregló un fallo**:
`autoWorkflowsApi.list` pedía `/automation-workflows`, que era el segundo montaje de las *reglas*, y la lista de
flujos de Enterprise salía con reglas; ahora pide `/billing-reports/automation-workflows`. `/automation-workflows`,
`/ai-modules`, `/ai-chat`, las 14 rutas `deprecated` de `advanced_config` y los alias «compat» de `change_rollout`,
`incident_assignment` y `bi_gdpr` quedan como **alias obsoletos fuera de OpenAPI** (siguen respondiendo, por si los
usa un integrador externo): [RUTAS_OBSOLETAS.md](../integraciones/RUTAS_OBSOLETAS.md). Fuera del frontend los
métodos muertos de `advancedConfigApi` para esas rutas. `RateTableIn/RateEntryIn` de `advanced_config` no son copia
exacta (moneda frente a escalado y notas): se van cuando se retire el alias.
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


**✅ hecho (30-11-2026, sin probar).** `sprints.py`, `portfolio.py` y `nps.py` importan sus esquemas de `app/schemas` (también
`AddTasksToSprint` y `HealthSnapshotCreate`, que estaban igual de repetidos). Mismos campos; OpenAPI gana las
descripciones. `RateTableIn/RateEntryIn`: ver D-08.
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


**✅ hecho (30-11-2026, sin probar).** Un solo módulo, `services/api/settings.ts`, con `settingsApi` y `advancedConfigApi` (no compartían
nombres de método); `services/settingsApi.ts` borrado y sus 18 importadores pasados; fuera el alias
`ajustesGeneralesApi`.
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


**✅ hecho (30-11-2026, sin probar).** **Medido al hacerlo: no es el mismo cálculo.** `/bookings/gantt-leveling` propone mover *reservas*
(`Booking`); el planificador mueve *tareas* dentro de su holgura con CPM y calendario. No se puede delegar uno en el
otro. Como la ruta vieja no la llama nadie, queda **obsoleta y fuera de OpenAPI** (alias por si la usa un externo,
[RUTAS_OBSOLETAS.md](../integraciones/RUTAS_OBSOLETAS.md)); la nivelación de la herramienta es la del planificador.
`get_booking_conflicts` tiene llamante (`/bookings/conflicts`) y se queda.

**✅ hecho completo (01-12-2026, lote B, sin probar).** Medido el uso: 0 llamadas en el frontend, el portal, los
SDK, el MCP, los scripts y la documentación de integraciones (solo la nombraban sus propios tests), y fuera de
OpenAPI desde el 30-11. Retirados la ruta, `capacity_planning_service.get_gantt_leveling` con sus ayudas
(`_dias_de`, `_dias_sobrecargados`, `_propuestas_para`) y el texto `gantt_leveling` de es/en/zh (sin pantalla).
Nota en [RUTAS_OBSOLETAS.md](../integraciones/RUTAS_OBSOLETAS.md) («Rutas retiradas»). Responde 404.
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


**✅ hecho (30-11-2026, sin probar).** `integrations` es la única API de mensajería: `send_slack_message`, `send_slack_payload` (Block Kit
montado), `send_slack_with_config` (la de `SlackConfig`, antes `slack_service.send_slack_message`: **el homónimo con
otra firma ya no existe**), `send_teams_message` y `send_teams_card` (tarjeta montada). Pasan por ella los informes
programados, las entregas de BI (Slack y la Adaptive Card de Teams), el endpoint de Block Kit y los dos avisos de
Teams de M365 (antes `cliente_httpx` propio). `slack_service` queda para configuración y registro. Mismos cuerpos de
mensaje. `service_desk/canal_slack.py` **no es duplicado**: es la Web API del bot (hilos, `ts`, interacciones), no
un webhook de entrada. Vigilante en `tests/test_duplicados_bloques_1_y_2.py`.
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

**✅ hecho (30-11-2026, sin probar; sin migración).** Medido otra vez antes de tocar:
- **Asignación: un orquestador** (`service_desk/asignacion.py`: `candidatos`, `elegir`, `mejor_del_ranking`). Orden:
  reglas (ya corrían antes, en el alta) → semántico si la empresa lo activa → enrutado por datos
  (`ml_routing_service`, que incluye la carga). Lo usan el alta, «Auto-asignar»/«Asignación inteligente», la
  recomendación y la explicación de la IA. **Arreglos:** el botón y la recomendación no miraban el semántico (el mismo
  ticket podía ir a dos agentes); la recomendación sin grupo leía los agentes de **todas** las empresas; la
  explicación usaba un cuarto puntuador (`workload_service.score_agent_for_ticket`, 40/30/30, borrado) que ordenaba
  distinto. `routing_rule_service` (reglas) se queda: es la estrategia 1, no un duplicado.
- **Auto-resolución: una confianza** (`ai_auto_resolution_service.confianza_de_auto_resolucion`: KB 60 % + éxito
  histórico 40 %) y **una guarda** (`bloqueo_de_auto_resolucion`: P1 o posible incidente de seguridad).
  `incident_intelligence_service.score_auto_resolution` delega (mismo umbral de la empresa, `threshold_auto`), así que
  el agente de playbooks y la explicación ven la cifra con la que decide la IA. **Arreglo:** la IA podía resolver sola
  un P1 o un posible phishing. **Cambio visible:** la confianza del agente de playbooks ya no suma un 30 % por
  prioridad (era otra fórmula), así que resolverá solo algo menos; la explicación enseña el umbral de la empresa (antes
  85 fijo). IA (texto propuesto) y playbooks (pasos deterministas) **siguen siendo dos estrategias**: unirlas en una
  sería peor (no hacen lo mismo). `auto_resolucion_operaciones.py` **no era duplicado**: es la capa de transacción
  del endpoint (auditoría #21).
- **Blast radius: un recorrido** (`cmdb_relation_service.get_ci_impact_payload`, acotado al usuario).
  `cmdb_3d_service.calculate_blast_radius` solo da la forma 3D. **Arreglo:** recorría un grafo de 200 CI por nombre
  (con más CI, los de detrás no salían) y un CI inexistente daba vacío; ahora 404 y resultado completo.
- **RCA: ya era una.** `problem_management_service.suggest_root_cause` delega en
  `problem_service.suggest_rca_from_ai`; las ayudas del asistente RCA (`rca_wizard_service`) piden otra cosa (pista
  por paso y clasificación de lo respondido). No se toca.
- **Riesgo de un cambio: una puntuación** (`change_impact_service.riesgo.score_change_risk`). `/changes/{id}/assess-risk`
  guarda con `score_and_persist` (puntuación, informe de impacto y ventana, como el CAB) y la IA añade su lectura en
  `impact_analysis_json.ai_assessment`; su `risk_score` es el de reglas (`ai_risk_score` queda de referencia).
  **Arreglo:** la IA escribía su cifra en `auto_risk_score` y machacaba el informe de impacto del CAB.
- Tests: `tests/test_duplicados_bloque_4.py` (D-14). Doc: [SERVICE_DESK.md](../SERVICE_DESK.md) §«Una función por
  capacidad». BPM: descripciones de *Gestión de incidentes* y *Gestión de cambios* (es/en/zh).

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

**✅ hecho (30-11-2026, sin probar; migración `230_bitacoras_en_auditoria_comun`).** Medido otra vez, tabla a tabla
(el conteo de la ficha contaba por nombre de tabla; por clase sale distinto):

| Tabla | Qué es de verdad | Decisión |
|---|---|---|
| `settings_audit_log` | Quién cambió qué ajuste o credencial (con huella de los secretos) | **A `audit_logs`** (`settings.runtime`/`settings.integration`) |
| `grc_audit_log` | Cambios de permisos, SoD, aprobaciones críticas | **A `audit_logs`** (`grc`, gravedad en `metadata`) |
| `portal_conversation_audits` | Acciones del chat del portal (descargas, ediciones, llamadas) | **A `audit_logs`** (`portal_conversation`). Además se **borraba en cascada** con la conversación |
| `policy_audit_log` | **No tenía 0 usos**: la clase `PolicyAudit` la usa `services/abac.py` (15 sitios). Es el registro de **cada decisión** ABAC (permitir/denegar) con sus estadísticas | Se queda: registro de ejecución de alto volumen; meterlo en la cadena serializaría cada comprobación de acceso con el candado por empresa |
| `ai_guardrail_audit_logs` | Una fila por **cada evaluación** de guardarraíl de cada llamada a la IA, con métricas | Se queda: registro de ejecución (mismo motivo); no guarda contenido |
| `financial_approval_audit_logs` | Línea de tiempo de cada solicitud de aprobación (paso, decisión), que leen la analítica y horas extra | Se queda: historial de negocio de la solicitud; va con D-01 (motores al BPM) |
| `collaboration_audit_events` | Accesos y acciones del chat interno, **con su propia cadena de hash** | Se queda (ya íntegra) |
| `aud_accesos_registro` | Accesos de externos a una auditoría (módulo Auditorías) | Se queda (registro de acceso; zona de Auditorías) |
| `document_access_logs` | Accesos a documentos (gestor documental) | Se queda (registro de acceso; zona del gestor) |
| `sd_ticket_history` / `sd_ticket_events` | Historial del ticket / **bandeja de salida** de avisos (outbox con `processed_at`) | No es el mismo hecho: se quedan |

La migración copia el histórico como **bloque marcado** (`metadata.importado_de`, `id_original`, `bloque`; id uuid5
determinista, idempotente), lo encadena **detrás** de la cabeza de cada empresa sin reescribir la cadena (comprueba que
la cabeza previa sigue igual y que el bloque cuelga de ella), compara fila a fila y solo entonces borra las tres
tablas; si algo no cuadra para (`MigracionNoCuadra`) sin borrar. Deshacer real: recrea las tablas y copia de vuelta
todo lo de esos `resource` (las filas de `audit_logs` se quedan: son de solo añadir). **RGPD y retención:** lo movido
pasa a la regla de `audit_logs` (evidencia: fuera de la retención, triggers de solo añadir, solo se borra en la purga
de la empresa); no se copian nombres (el actor va por `user_id`, que se anula al borrar el usuario; del cliente del
portal solo su id seudónimo). **Cambios visibles:** ninguno en las pantallas (misma forma en `/settings/audit-log` y
`/grc/audit-log`); el rastro del chat del portal ya no desaparece al borrar la conversación. Tests:
`tests/test_duplicados_bloque_4.py` (D-15) y los ajustados de GRC y del chat del portal.

**✅ resto hecho completo (30-11-2026, sin probar; migración `243_bitacoras_restantes_en_cadena`, detrás de la 242).**
El usuario no acepta «se queda»: lo que la tabla de arriba dejaba aparte pasa a la auditoría común encadenada. Donde la
tabla era además un registro operativo, la escritura de auditoría va a la cadena y lo operativo se queda solo con lo
operativo. Medido tabla a tabla:

| Tabla | Antes | Ahora |
|---|---|---|
| `policy_audit_log` | Cada decisión ABAC (permitir/denegar) con sus estadísticas, tabla propia | Entrada de `audit_logs` (`abac.decision`, acción `access_allowed`/`access_denied`, `resource_name` = tipo de recurso, políticas y contexto en `metadata`). El panel ABAC (resumen, eficacia por política, patrones, perfil, registro, estadísticas) lee de ahí con `abac.DecisionABAC` (misma forma). **Tabla retirada** |
| `ai_guardrail_audit_logs` | Cada evaluación de guardarraíl, tabla propia | Entrada de `audit_logs` (`ai.guardrail`, acción = la tomada, `resource_name` = módulo, `resource_id` = política; ámbito, PII, métricas en `metadata`; nunca el texto). Registro y estadísticas del gobierno de IA leen de ahí (`EvaluacionDeGuardarrail`). **Retirada** |
| `financial_approval_audit_logs` | Línea de tiempo SOX de cada solicitud con impacto financiero | Entradas de `audit_logs` (`approval.financial`, `resource_id` = solicitud). `/approvals/requests/{id}/financial-audit` y el ciclo de horas extra leen con `approval_engine._base.entradas_financieras`. Arreglo: antes se borraba en cascada con la solicitud. **Retirada** |
| `document_access_logs` | Vistas y descargas de documentos; la descarga del gestor, el parte médico de una ausencia y el adjunto del portal de proveedores escribían **además** su entrada de auditoría (dos registros del mismo hecho) | Una sola entrada (`documents` VIEW/DOWNLOAD; `absence_document`; `supplier_reports`) con la marca `registro_de_acceso` (`audit.registros_de_acceso`). La copia RGPD lee de ahí. **Retirada** |
| `collaboration_audit_events` | Registro del chat con **otra** cadena de hash, otra clave (llavero), otro verificador y cerrojos propios | `_audit.write` (misma firma, 50 llamantes) escribe en `audit_logs` (`collaboration`); `verify_chain` verifica la cadena común con la respuesta de siempre; decisiones y registro del chat leen con `EventoDeColaboracion`. La huella, el HMAC y el enlace originales de cada fila se copian en `metadata.cadena_original`. **Retirada** |
| `aud_accesos_registro` | Consultas de externos (Auditorías y Certificaciones), escritas **a la vez** que su entrada de auditoría | Una sola entrada (`auditorias`/`EXTERNAL_READ`, `certificaciones`/`AUDITOR_READ`) marcada `registro_de_acceso`, con recurso, detalle e IP. Los registros de los accesos y la copia RGPD del auditor leen de ahí. **Retirada** |
| `sd_ticket_events` | Bandeja de salida de avisos (outbox) que además guardaba para siempre quién hizo qué | **Se queda como bandeja.** Lo auditable de cada evento va a `audit_logs` (`sd_ticket.event`, acción = tipo, `resource_id` = ticket) desde `ticket_events.registrar`; la bandeja purga lo ya entregado tras `SD_EVENT_KEEP_DAYS` (30 por defecto; Ajustes; registrado en `RETENCIONES`) |

Migración 243: como la 230 (bloque marcado `importado_de`/`id_original`/`bloque`, id uuid5, encadenado DETRÁS de la
cabeza sin reescribir la cadena, comprobación de la cabeza y fila a fila; si no cuadra, `MigracionNoCuadra` y no borra);
copia también todos los eventos de `sd_ticket_events` (la tabla se queda). Deshacer real (recrea las seis tablas, copia
de vuelta y repone en la bandeja lo purgado como entregado). En el histórico, para los accesos que ya tenían su entrada
doble antes de unificar, quedan las dos en la cadena (la importada lleva la marca y es la que leen las pantallas).

**GRC.** Integridad: todo en una cadena HMAC con triggers de solo añadir, un verificador y una exportación firmada.
Retención: `audit_logs` es evidencia (RGPD art. 17.3.b/e); dejan de ser tipos de retención `document_access_logs`,
`collaboration_audit_events`, `auditoria_accesos_registro` y `cert_accesos_registro` (las políticas y bloqueos ya
guardados con esas claves quedan inertes; las etiquetas `retencion_tipo_*` se conservan para nombrarlos). **Cambio de
RGPD a conocer:** la supresión de un auditor externo ya no vaciaba la IP de cada consulta (no se puede tocar la cadena;
esa misma IP ya estaba en `audit_logs` desde antes). **Resuelto el 01-12-2026 (migración 260):** la IP vive en
`ip_de_accesos_externos` (plazo, supresión y bloqueo legal) y la cadena guarda referencia y huella (docs/seguridad/ip_de_accesos_externos.md) y las vistas de documentos de una persona borrada ya no se borran
en cascada (queda el id anulado). Cerrojos: el de la cadena común (por empresa y transacción). **Cambios visibles:**
ninguno en las pantallas (mismas respuestas); las solicitudes financieras conservan su línea de tiempo aunque se
borren. Tests: `tests/test_duplicados_d15_resto.py` y adaptados los de ABAC, IA, aprobaciones, ausencias,
Certificaciones, Auditorías, chat y migraciones 196/201.

**✅ historiales de producto: hecho completo (01-12-2026, sin probar; migración `256_historiales_de_producto_en_cadena`,
detrás de la 255).** El historial que pinta cada ficha (la línea de tiempo del ticket, del CI, del activo…) vivía en
una tabla propia por ficha, fuera de la cadena (sin huella ni triggers de solo añadir, borrada en cascada con la
ficha) y, en el ticket, **solapado** con su evento de la cadena. Medido tabla a tabla (todas las tablas de historial
por entidad del esquema):

| Tabla | Qué es de verdad (medido) | Decisión |
|---|---|---|
| `sd_ticket_history` | Cada cambio de campo del ticket y las notas del sistema (posible duplicado, autorresolución, aprovisionamiento, voz, agente autónomo); 12 escritores, 4 lectores (detalle, escalado «reabierto», validación de la autorresolución). Estado, prioridad, agente y cola estaban **dos veces** en la cadena y aquí (`sd_ticket.event` de la 243) | **A `audit_logs`** (`sd_ticket.history`). **Sin duplicar:** para estado, prioridad, agente y cola la entrada `sd_ticket.event` lleva `metadata.campo` y ES la línea del historial (`log_history` ya no escribe otra; le pasa el valor anterior por si el atributo caducó). Lectura: `services/service_desk/historial_del_ticket.py` (misma forma en el detalle y en el portal). **Retirada** |
| `sd_sla_events` | Línea del SLA del ticket: pausa y reanudación (quién, nota por clave) y avisos/incumplimientos de SLA, OLA y UC; los avisos e incumplimientos estaban **dos veces** (fila aquí + evento `sla_warning`/`sla_breached`/`ola_breached`/`uc_breached` en la cadena) | **A `audit_logs`**: pausa/reanudación como `sd_ticket.sla`; avisos e incumplimientos = su evento de ticket con `metadata.linea_sla` (una sola entrada). `GET /tickets/{id}/sla-events` lee con la misma forma (`linea_del_sla`). **Retirada** |
| `cmdb_changelog` | Historial del CI: alta, cambios de campo, baja, software instalado/retirado/no informado y cambios del descubrimiento; resúmenes escritos en castellano fijo | **A `audit_logs`** (`cmdb.ci.history`), resumen **por clave** del catálogo de textos de salida (`historial.ci_*`, `historial.sw_*`, es/en/zh) pintado en el idioma de quien mira. Lectura: `services/service_desk/historial_del_ci.py` (changelog del CI, deriva del descubrimiento, vista por máquina del software). **Retirada** |
| `alm_asset_history` | Cada cambio de campo de un activo de ALM (estado, titular, ubicación, CI, fechas; también lo que trae el inventario) | **A `audit_logs`** (`alm.asset.history`). Lectura: `services/alm_historial.py` (`GET /alm/assets/{id}/history`, misma forma). **Retirada** |
| `alm_eventos` | «Quién tuvo qué, cuándo y por qué»: los pasos de licencias y activos, inmutable solo por un escuchador del ORM | **A `audit_logs`** (`alm.event`; inmutable de verdad por los triggers). `GET /alm/history` con los mismos filtros (licencia, activo, contrato, titular) y la misma forma. **Retirada** |
| `task_movement_logs` | Quién movió la tarea, desde qué estado, a cuál y por qué (solo lo lee `GET /tasks/{id}/movement-log`) | **A `audit_logs`** (`task.movement`), misma forma (`TaskMovementLogOut`). **Retirada** |
| `skill_history` | Cambios de nivel de competencia de una persona (quién evaluó, nota) | **A `audit_logs`** (`skill.level`; las notas del sistema por clave `historial.competencia_*`). `GET /skills/users/{id}/history` misma forma. **Retirada** |
| `sd_dynamic_form_rule_history` | Las últimas 30 **versiones** de las reglas de formularios del SD, para restaurar (se podan) | **Se queda** como almacén de versiones (lo lee la restauración; podarlo es su función). Lo auditable del cambio (quién, por qué, de qué versión a cuál) **no estaba en ninguna parte**: ahora cada guardado deja su entrada `sd.dynamic_forms` en la cadena (b) |
| `sd_escalation_logs` | Control del motor de escalado: «última vez que la regla X disparó en el ticket Y» (agrupado por regla y ticket en cada pasada) y contador de BI | **Se queda** como control operativo (consulta indexada por regla en cada pasada; sobre la cadena sería un LIKE sobre JSON por evaluación). Lo auditable ya estaba en la cadena (evento `escalated`); ahora lleva además el id de la regla (b) |
| `activity_events` | El **feed** de actividad de la aplicación (novedades por proyecto, tarea o ticket; el sondeo de «hay novedades»), con foto del nombre del actor | **Se queda**: es una vista de producto con su propio tipo de retención (`activity_events` en `RETENCIONES`/bloqueo legal, se purga); meterlo en la cadena lo haría evidencia imborrable. No es el registro de auditoría de nada |
| `project_changelog_entries` | Notas de versión del proyecto (release notes): se crean a mano o desde tareas, se editan y se borran | **Se queda**: es contenido editable, no un registro |
| `sd_ticket_events` | Bandeja de salida de avisos | Ya resuelto en la 243 (bandeja operativa; lo auditable, en la cadena) |

Otras tablas con «log» o «events» en el nombre medidas y que no son historial de una ficha: `sd_ticket_time_logs`
(partes de horas que se facturan), `sla_breach_logs` (penalizaciones de facturación), `automation_events` (cola de
disparadores), `ml_prediction_logs`, `ai_usage_logs`, `currency_conversion_logs` (cálculos y costes),
`email_logs`, `slack_notification_logs`, `sd_jira_sync_log` (entregas a terceros), `security_events`,
`password_history` (controles de seguridad), `sw_exploit_events` (inteligencia de amenazas), `kb_article_versions`
(versiones de contenido): se quedan, son datos operativos o de cálculo, no la línea de tiempo de una ficha.

Migración 256: como la 243 (bloque marcado, id uuid5, encadenado DETRÁS de la cabeza sin reescribir la cadena,
comprobación de la cabeza y fila a fila de valores antes/después y metadata; `MigracionNoCuadra` sin borrar) y
deshacer real (recrea las siete tablas y devuelve lo importado con su id original, lo escrito después y los eventos
marcados como línea del historial o del SLA). Las pantallas enseñan el id original de lo importado
(`historiales.id_visible`). **Cambios visibles:** el historial del ticket muestra también los cambios de estado,
prioridad, agente y cola hechos por el portal, los flujos o el correo (antes solo los que pasaban por `log_history`);
los resúmenes del historial del CI y las notas de competencias salen en el idioma de quien mira; el historial ya no
desaparece al borrar el ticket, el CI, el activo, la tarea o la persona. **GRC:** todo en la cadena HMAC con triggers;
ninguna de las siete era tipo de retención ni de bloqueo legal; la copia del art. 15/20 deja de incluir estas filas
(van en la exportación firmada de la auditoría, como desde la 243); **minimización:** el nombre del titular de un
paso de ALM (`holder_name`) cuando es una persona NO entra en la cadena (la supresión lo borraba en `alm_eventos` y en
la cadena no se podría): queda su id y la pantalla pinta el nombre desde su ficha, seudonimizada si se suprimió (el
nombre «de ese momento» de una persona renombrada no se conserva, a propósito; el deshacer lo repone desde `users`);
los valores de campos que cambian (título, descripción, resolución del ticket…) quedan en la cadena como evidencia
(RGPD art. 17.3.b/e, como el resto de `audit_logs`). **Medido y no unificado, a sabiendas:** el cambio de
software de una máquina deja la entrada de la instancia (`sw_instance`) y la del CI anfitrión (dos sujetos; la
importación por agente no audita la instancia), y un paso del ciclo de vida de un activo deja su paso (`alm.event`:
acción, motivo, datos) y el cambio de campo `status` (`alm.asset.history`): el campo cuenta qué valor cambió y el
paso, la acción. Tests: `tests/test_historiales_de_producto_en_cadena.py` y adaptados los de SD (avisos y SLA, OLA,
UC, ronda 2), ALM fases 1 y 3, CMDB única y catálogo inteligente.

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

**⏸ no se fuerza (30-11-2026).** Medido de nuevo antes de tocar:
- El cifrado y la **rotación de la clave** ya son comunes: `key_management._secretos_a_recifrar` recorre 20 almacenes
  (`integration_credentials`, `integration_configs.access_token/refresh_token/config`, `slack_configs.bot_token`,
  `sd_jira_configs.jira_api_token_enc`, `app_settings` sensibles, `collaboration_integrations`, …). La premisa «la
  rotación solo existe en `integration_credentials`» ya no es cierta.
- `integration_credentials` es una fila por (empresa, proveedor, campo); `sd_jira_configs` e `integration_configs`
  admiten **varias conexiones por empresa** (por nombre o tipo). Mover sus secretos exige inventar claves por
  instancia y tocar ~25 ficheros y sus tests sin ganar seguridad (los secretos ya están cifrados y rotan).
- Jira ya es una sola configuración (`jira_service`, migraciones 159 y 161).
- Lo que sí es duplicado real: Slack guarda el token del bot y la URL del webhook en `slack_configs` **y** en la
  credencial `slack.*`. Está en la zona de D-13 (Slack/Teams, otro trabajo en curso): se hace junto con él, no aquí.

**✅ resto Slack hecho (30-11-2026, sin probar).** Una sola fuente para los secretos de Slack/Teams: la credencial
cifrada de la empresa (`integration_credentials`: `slack.bot_token`, `slack.webhook_url` y, para Teams,
`microsoft.teams_webhook`), la que ya leían el canal de Slack del service desk y los avisos de cambios. `slack_configs`
se queda con lo no secreto (plataforma, espacio, canal por defecto, suscripciones). El formulario
(`POST /slack/config`) escribe en la credencial con `set_credential` (auditoría del cambio y guardia SSRF de la URL al
guardar, que antes no había); el envío (`integrations.send_slack_with_config`) y `get_slack_webhook_url` leen
`slack_service.secreto_de` (la de SU empresa, sin caer a otra). Migración 232: copia y comprueba; si la empresa ya
tenía la credencial con **otro** valor, no la pisa y **no borra** las columnas (queda en el registro). La rotación de
clave ya no recorre `slack_configs.bot_token` (no existe). **Cambio visible:** `GET /slack/config` añade
`has_webhook`. Tests: `tests/test_duplicados_dudosos.py` (y adaptados los de rotación, ámbito y cifrado).

**✅ resto hecho en las integraciones con varias conexiones (01-12-2026, lote B, migración
`253_secretos_de_conexiones_en_almacen_comun`, sin probar).** `integration_credentials` admite varias conexiones
por empresa con `conexion_id` (id de la fila de la conexión; NULL = credencial de la empresa, como antes; índices
únicos parciales). API común en `integration_credentials_service`: `secreto_de_conexion`, `secretos_de_conexion`,
`guardar_secreto_de_conexion` (con la auditoría común `record_change`, en la transacción),
`borrar_secretos_de_conexion`, `config_de_conexion`/`guardar_config_de_conexion`. Movidos, con comprobación valor a
valor y vuelta atrás real: tokens y secretos de `config` de `integration_configs` (proveedor `conexion.integracion`),
token de `sd_jira_configs` (`conexion.jira`), tokens OAuth de `collaboration_integrations` (`conexion.colaboracion`,
que además tenían un cifrado propio MultiFernet: ahora el común), configuración de `integration_instances`
(`conexion.marketplace`) y claves NVD/GHSA de `sw_config` (`conexion.cmdb_software`). La rotación de clave ya solo
recorre `integration_credentials` para todos ellos. Sin cambio visible.

**✅ hecho completo (01-12-2026, migración `258_secretos_restantes_en_almacen_comun`, sin probar).** Medido de nuevo
todo lo que el código cifra (`encrypt_value`) o guarda como secreto en `app_settings`, salía fuera del almacén común:
- columnas: `ai_providers.api_key` (10 lectores), `sso_configs.oidc_client_secret`, `webhooks.secret` (la semilla lo
  dejaba **en claro**) y `cmdb_discovery_providers.config_json` (la configuración entera con credenciales);
- blobs JSON de `app_settings`: `bi.phase2.connector_configs` (BI ETL), `bi.o365.config` y `reuniones.config`;
- ajustes sueltos: los 8 de e-firma (credenciales de DocuSign/Adobe **duplicadas** con las del registro `docusign` /
  `adobe_sign` de la pantalla de credenciales, que solo usaba «probar conexión», y sus tokens OAuth), el secreto del
  webhook de Jira, el `jira_api_token` que la migración 159 no pudo mover y los ajustes por empresa que
  `secreto_propio_de_la_organizacion` leía como respaldo (`SLACK_BOT_TOKEN`, `SLACK_WEBHOOK_URL`,
  `SLACK_SIGNING_SECRET`, `TEAMS_WEBHOOK_URL`, `AZURE_CLIENT_SECRET`, `TWILIO_AUTH_TOKEN`, `WHATSAPP_*`, `STRIPE_*`;
  el superadmin podía escribirlos **en claro** por la API de ajustes generales).

Ahora:
- **Columnas** → atributo de solo lectura `SecretoDeConexion` (`app/models/_secreto_de_conexion.py`): `p.api_key`,
  `cfg.oidc_client_secret`, `hook.secret` y `prov.config_json` devuelven lo mismo que antes (el texto cifrado), leído
  del almacén común (`conexion.ia`, `conexion.sso`, `conexion.webhook`, `conexion.cmdb_discovery`); escribirlos es un
  error a propósito: se guarda con `guardar_secreto_de_conexion` (auditoría común en la transacción).
- **Blobs** → `ajuste.bi_etl` / `ajuste.bi_o365` / `ajuste.reuniones` con `conexion_id` = id de la fila del ajuste y la
  ruta como clave (`<conector>.<campo>`, `<bloque>.<campo>`); el JSON se queda con lo no secreto.
- **E-firma** → una sola fuente: la credencial del registro (`docusign.integration_key`/`secret_key`,
  `adobe_sign.client_id`/`client_secret`) y los tokens OAuth como secretos internos de la empresa (`interno.docusign`,
  `interno.adobe_sign`; API `secreto_interno` / `guardar_secreto_interno`); lo propio y, si no, lo global, como antes.
- **Webhook de Jira** → `interno.jira` / `webhook_secret`.
- **Respaldos** → la credencial de la empresa; `secreto_propio_de_la_organizacion` ya no cae a un ajuste para un campo
  secreto (sí para lo no secreto: id de tenant, sitio de SharePoint), y la API de ajustes generales rechaza un ajuste
  que es un secreto de integración (422 `ajuste_secreto_en_credenciales`, también al superadmin).
- **Conflictos** (el destino ya existía con otro valor): gana el que la aplicación usaba; el otro se conserva cifrado e
  inerte en `interno.heredado` (nada se pierde; el deshacer lo devuelve).
- **GRC**: una sola rotación (`key_management._secretos_a_recifrar` ya solo recorre `IntegrationCredential` para las
  integraciones; retirados el modo «json» y `SENSITIVE_APP_SETTING_KEYS`), auditoría de cada cambio (`record_change`) y,
  medido de paso, **los secretos de una conexión borrada se quedaban huérfanos** (nadie llamaba a
  `borrar_secretos_de_conexion`): ahora lo hacen los servicios que borran (SSO, webhook, escaneo) y, de red, un oyente
  tras el borrado físico de cualquier fila de conexión o ajuste (`app/db/secretos_de_conexiones.py`).
  `scripts/audit_secrets_encryption.py` audita un solo sitio.
**Medido y fuera (no es una credencial de integración):** el llavero JWT (`security.jwt_keyring`, material de clave de
la plataforma con su propio cifrado y rotación) y los enlaces públicos de marcadores de BI (`bi.bookmarks.share_tokens`:
tokens de un enlace compartido, con caducidad y revocación; no son secretos de un tercero). Los datos no secretos de
e-firma (`account_id`, `base_url`, modo demo) siguen en `app_settings`; la pantalla de credenciales tiene también
`docusign.account_id`/`base_url` sin uso por la e-firma: es configuración duplicada, no un secreto (anotado aquí).
Tests: `tests/test_d16_secretos_restantes.py` y adaptados (rotación, e-firma, IA, Twilio, respaldos por empresa).

### D-17. Webhooks

**Qué:**
- Salientes: `webhooks` + `webhook_deliveries` (`enterprise.py:151/184`, 28 ficheros) y `collaboration_webhooks`
  (`collaboration.py:674`, 1).
- Entrantes: `webhook_triggers` + `webhook_trigger_logs` (`cab.py:89/114`). No son el mismo concepto.

**Propuesta:** `collaboration_webhooks` pasa a `webhooks` con un evento `collaboration.*`. Los entrantes se quedan.

**Esfuerzo:** M, con migración.

**Recomendación:** unificar los salientes.

**⏸ no se fuerza (30-11-2026).** Medido de nuevo: los webhooks **salientes** del chat ya se retiraron el 22-11-2026
(A23, «fantasma 3»): `collaboration/webhooks.create_webhook` rechaza `direction != "incoming"` con 422
`webhook_saliente_no_disponible` y nada los entregaba nunca. `collaboration_webhooks` guarda hoy solo webhooks
**entrantes** a un canal del chat (secreto por huella SHA-256, cuota, bot puente): otro concepto, como
`webhook_triggers`. El saliente ya es uno (`webhooks` + `webhook_deliveries`, con reintentos y cortacircuitos). Pasar las
filas salientes antiguas a `webhooks` exigiría eventos `collaboration.*` que no existen ni emite nadie y activaría
envíos de mensajes del chat a URLs externas que nunca se enviaron (RGPD): peor que dejarlas inertes.

**✅ hecho completo (01-12-2026, lote B, migración `251_webhooks_entrantes_comunes`, sin probar).** Re-medido para
el encargo («webhooks entrantes en un solo sitio, incluidos los de colaboración»): había **dos registros**
(`webhook_triggers` de CAB y `collaboration_webhooks` del chat), **un registro de llamadas propio**
(`webhook_trigger_logs`, sin retención) y **17 rutas de proveedores** (GitHub, GitLab, Stripe, dos de Jira,
DocuSign, Adobe Sign, Slack eventos y comandos, WhatsApp, SMS y voz de Twilio, alertas, correo entrante, Recall,
Zoom, Teams/Graph), cada una con su comparación de firma escrita a mano. Ahora:
- **Registro único** `webhooks_entrantes` (`destino` flujo | canal_chat), con los mismos ids.
- **Verificación de firma única** `app/services/webhooks_entrantes/firma.py`; todas las verificaciones (registro y proveedores) la usan.
- **Recepción común** `webhooks_entrantes_recepciones` (todas las llamadas con empresa conocida; cabeceras sin
  credenciales; reenvíos reconocidos por el id de entrega del emisor) y **auditoría** en `audit_logs`
  (`webhook.entrante`).
- **Reintentos**: los del registro se reprocesan desde el beat con espera doble (`WEBHOOK_ENTRANTE_REINTENTOS_MAX`,
  `WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS`); los de proveedores los reenvía el emisor y no se duplican.
- **GRC**: tipo de retención y bloqueo legal `webhooks_entrantes_recepciones` (antes sin retención); rotación de
  clave sobre `webhooks_entrantes.secret`; minimización (correo, comandos y voz sin cuerpo).
Detalle: [WEBHOOKS_ENTRANTES.md](../integraciones/WEBHOOKS_ENTRANTES.md). **Cambios visibles:** estados nuevos en
el historial de un disparador; `pendiente: true` si la publicación en el canal falla (antes 500); cabecera opcional
`X-Contecflow-Delivery`. No es webhook entrante (no se toca): `/m365/teams/webhooks/incoming`, autenticado por sesión.

### D-18. CAB y cambios

**Qué:**
- CR de proyecto: `change_service.py` (186 l., tabla `change_requests`, votos `cab_votes`,
  `cab_service/cab.cast_cab_vote:70`).
- Cambio ITIL: `service_desk/change_service.py` (548 l.), `change_management_service.py` (760 l.),
  `cab_workflow_service.cast_cab_vote:154` (`sd_change_approvals`).
- El portal crea además CR con su propia numeración (`client_portal_service/peticiones._next_cr_code`)
  — ✅ 30-11-2026: ya con la secuencia común de cambios (ver abajo).

**Impacto:** dos CAB con reglas de quórum distintas y ninguno pasa por el motor de aprobaciones (segregación de
funciones y delegación).

**Propuesta:** no fusionar los dominios (proyecto e ITIL son cosas distintas). Que los dos CAB voten en M2. Es
exactamente la fase P3 de FLUJOS_EN_BPM.md.

**Recomendación:** dudoso como tarea suelta. Se resuelve dentro de FLUJOS P3.

**✅ hecho (30-11-2026, sin probar todavía)** dentro de FLUJOS P3. Los dominios no se fusionan (proyecto e
ITIL son cosas distintas). Los dos CAB:
- guardan sus votos en **una tabla**, `votos_de_comite` (`comite` proyecto/itil, cada voto con la clave
  ajena de SU cambio), migración `238_flujos_motor_comun` (mismos ids, comprobación fila a fila, borra
  `cab_votes` y `sd_change_approvals`; vuelta atrás real);
- cuentan con el **mismo quórum** (`flujos_comunes.aprobaciones`: any/all/mayoría o número; se rechaza en
  cuanto ya no se puede llegar) y la misma mayoría al cerrar;
- aplican la **misma segregación de funciones**: el CAB de proyecto no la tenía (quien pedía el cambio
  podía votarlo); ahora 403 y registro SoD, como el ITIL.
No pasan a `approval_requests` (motivo en FLUJOS §6.3). Los códigos `CR-` salían de dos secuencias
(`portal_change_request` del portal y `change_request` de `change_service._next_code`) y podían repetirse:
**✅ arreglado el 30-11-2026** — una sola secuencia por empresa (`change_request`): el portal, Cambios, BPMN y
demanda llaman a `change_service._next_code(db, org_id=…)`; la migración 240 une las dos secuencias en la
mayor (comprobación fila a fila) y borra la del portal (docs/NUMERACION.md; test
`tests/test_codigos_de_cambio_una_secuencia.py`).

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

**⏸ no se unifica (30-11-2026).** Medido de nuevo:
- **Maestros: ya están enlazados.** `subcontractors.alm_vendor_id` (migración 189) se elige en la ficha del proveedor
  (Clasificación) y lo usan `proveedores/referencias.py` y el catálogo de software (`sw_products.alm_vendor_id`). Son
  conceptos distintos: `alm_vendors` es el fabricante o vendedor de licencias y activos (categoría, soporte, nº de
  cliente; de él cuelgan contratos, licencias y activos, 8 ficheros) y `subcontractors` es el tercero que trabaja para
  la empresa (personas, tarifas, asignaciones, portal, ciclo de vida, 17 ficheros). Fusionarlos mueve 3 claves ajenas
  de ALM y ~25 ficheros sin dar nada que el enlace no dé ya (el CIF duplicado se evita enlazando).
- **Evaluaciones: tres preguntas distintas.** `vendor_scores`: desempeño periódico del fabricante (SLA, calidad,
  precio; 1 fichero). `supplier_risk_assessments`: riesgo y diligencia debida del proveedor (criterios 1-5, nivel en la
  ficha, avisos y controles GRC). `cert_proveedores`: si el proveedor entra en el alcance de un programa de
  certificación (criticidad, resultado), que su propio servicio declara enlazado a la evaluación de Proveedores.
- La convergencia ya está planificada en [AUDITORIAS.md](AUDITORIAS.md): la nota de la auditoría de proveedor alimenta
  `supplier_risk_assessments` (F5) y el formulario de riesgo de proveedor pasa al motor común (F7). Hacerlo aquí
  pisaría ese plan.

**✅ evaluaciones: hecho en Auditorías F5 (30-11-2026, sin probar; migración `236_auditorias_f5`).** Medido de nuevo:
`supplier_risk_assessments` es la misma cosa que la autoevaluación de riesgo del proveedor; ahora la autoevaluación
(o la auditoría) del proveedor va por ESE camino (`proveedores.grc.evaluar`: misma puntuación, nivel y próxima
revisión) con `supplier_risk_assessments.auditoria_id` y criterios propuestos desde las `etiquetas_riesgo` de las
preguntas, que confirma una persona; no nace una cuarta evaluación ni se migra nada (ninguna fila existente se mueve).
`vendor_scores` (desempeño del fabricante de ALM) y `cert_proveedores` (alcance en un programa de certificación) siguen:
responden otras preguntas. Los maestros siguen enlazados como se midió. Detalle: [../AUDITORIAS.md](../AUDITORIAS.md) §14.4.

**✅ hecho completo (01-12-2026, sin probar; migración `255_terceros_maestro_unico`, destructiva).** El usuario no
acepta «ya están enlazados»: un tercero, una ficha. Medido de nuevo, había **cuatro** sitios con datos de terceros:

| Antes | Qué era | Ahora |
|---|---|---|
| `alm_vendors` (8 ficheros) | Fabricante o vendedor de licencias, activos y SaaS, con CIF, soporte y cuenta | Retirada. Cada fila es un tercero de `subcontractors` con el rol `fabricante` y sus datos (`category`, `support_email`, `support_phone`, `support_url`, `account_manager`, `account_number`). Sin enlace: **mismo id**. Enlazada por `alm_vendor_id`: **fusionada** en la subcontrata más antigua que la enlazaba (sus claves pasan al id de la subcontrata, comprobado fila a fila; la subcontrata conserva sus datos y gana los que no tenía) |
| `subcontractors.alm_vendor_id` | El enlace entre los dos maestros | Retirada: es la misma fila |
| `cert_entidades.nombre`/`contacto_email`/`web` | Empresas colaboradoras de Certificaciones (certificadora, consultora, laboratorio…) con enlace OPCIONAL a Proveedores | El tercero (rol `certificacion`, nombre, correo y web en la ficha); la tabla queda con los atributos del papel (tipo, acreditaciones, notas, activo) y `subcontractor_id` obligatorio. Lo único pasa de «nombre» a «(tercero, tipo)» |
| `cert_proveedores.nombre` | Proveedores críticos de NIS2, con enlace OPCIONAL | Evaluación sobre el tercero (`subcontractor_id` obligatorio; sin enlace: el tercero de la empresa con ese nombre o uno nuevo con el rol `proveedor`) |

Evaluaciones, todas sobre el tercero único y juntas en su ficha (`proveedores.terceros.evaluaciones`, bloque
«Evaluaciones del tercero» del Resumen): `supplier_risk_assessments` (riesgo y diligencia debida, incluida la
autoevaluación o auditoría de Auditorías F5 con su `auditoria_id`), `cert_proveedores` (alcance en certificación /
NIS2) y `vendor_scores` (desempeño como fabricante; `vendor_id` → `subcontractor_id`). Siguen siendo tres preguntas
distintas, pero ya no tres fichas.

**Una forma en pantallas y API.** `/alm/vendors` es la vista de los terceros con el rol `fabricante` y devuelve la
MISMA forma que `/enterprise/subcontractors` (`serialize_subcontractor` + `contracts_count`); dar de alta uno con el
nombre de un tercero que ya existe le añade el rol (no repite la ficha); «eliminar» quita el rol y, si no le queda
ninguno, lo desactiva. La clasificación de la ficha de Proveedores edita los roles y los datos de fabricante (fuera
el selector «Mismo proveedor en ALM»). Certificaciones elige el tercero (o escribe el nombre) en empresas
colaboradoras y proveedores críticos; las respuestas mantienen `nombre`, `contacto_email` y `web` (leídos de la
ficha). `sw_products.alm_vendor_id` → `vendor_id`; contratos, licencias y activos de ALM validan que el `vendor_id`
es un tercero de la empresa (antes no se validaba). `/enterprise/subcontractors?role=` filtra por rol.

**Migración 255.** Patrón de la 243: cada fila de origen (`alm_vendors`, `cert_entidades`, `cert_proveedores`) deja
en `audit_logs` una entrada `MERGE` sobre `subcontractors` con la fila completa en `old_values` y cómo se enlazó
(`modo`: fusion | alta | existente | por_nombre, campos rellenados, otros enlaces); bloque marcado, id uuid5,
encadenado detrás de la cabeza sin reescribirla. Comprueba fila a fila terceros, claves movidas, evaluaciones y copias;
si no cuadra, `MigracionNoCuadra` y no borra. Deshacer real: recrea `alm_vendors` (fusionados con su id y datos
originales; el resto con el id del tercero), devuelve claves, enlaces, nombres y columnas, vacía lo que la fusión
rellenó si nadie lo cambió y retira los terceros creados por la migración que nada usa.

**Medido y fuera (no son maestros de terceros):** `budget_commitments.proveedor` (texto libre del pedido
comprometido contra un presupuesto: puede ser una compra puntual a cualquiera), `sd_configuration_items.vendor` (marca
del equipo que trae el descubrimiento), `training_courses.provider` (quién imparte un curso) y los «proveedores»
técnicos (IA, Git, firma, traducción, descubrimiento de CMDB, uso de licencias): son etiquetas o integraciones, no
terceros con ficha.

**GRC.** Auditoría: altas, roles y cambios de la ficha (también desde ALM y Certificaciones) y cada evaluación de
desempeño van a `audit_logs` (antes el alta de un proveedor de ALM y sus puntuaciones no dejaban rastro). RGPD: el
contacto de soporte y de cuenta de un freelance entra en su copia (art. 15/20) y en su supresión. Retención y bloqueo
legal: sin tipos nuevos (la ficha ya era de Proveedores). SoD y vigilantes: sin cambios (mismas capacidades:
`alm.gestionar` en la vista de ALM, `proveedores.gestionar` en la ficha, `certificaciones.gestionar` en
Certificaciones). BPM: el alta de personas externas sigue con `subcontractor_onboarding`; ver
[../PROVEEDORES_Y_EXTERNALIZACION.md](../PROVEEDORES_Y_EXTERNALIZACION.md). Tests (sin ejecutar):
`tests/test_terceros_unicos_y_alerta_de_riesgo.py` (incluye la 255 de ida y vuelta en SQLite) y adaptados
(`test_alm_busqueda_servidor_2026_11`, `test_contratos_backend_2026_11`, `test_listados_paginados_y_sin_n_mas_1_2026_11`,
`test_sd_uc_contratos_de_soporte`, `test_v24_features`).

### D-20. Vistas guardadas

**Qué:**
- `saved_filters` (`epics.py:156`). Ya es el «modelo único» de vistas de tareas (`services/vistas_guardadas.py`, con
  `view_type`, `config` y `project_id`).
- `sw_saved_views` (`cmdb_riesgo.py:101`, 1 fichero).
- `collaboration_saved_searches` (`collaboration.py:863`, 1).

**Propuesta:** las otras dos pasan a `saved_filters` con un `scope` (`cmdb_software`, `colaboracion`).

**Esfuerzo:** S, con migración.

**Recomendación:** unificar.

**✅ hecho (30-11-2026, sin probar).** Medido de nuevo: igual (`SavedVulnView` 1 fichero, `CollaborationSavedSearch` 1).
`saved_filters` es la tabla única; el ámbito es su `entity_type` (`cmdb_software`, `colaboracion`), sin columna nueva.
`sw_saved_views` → `config` {`surface`, `group_by`, `filters`, `columns`}, `owner_user_id` → `created_by`, `shared` →
`is_shared`; `collaboration_saved_searches` → `nql_query` = texto y `config` {`parsed`, `is_pinned`, `use_count`,
`last_used_at`}, siempre privadas (migración 229, mismos ids). Misma API y misma respuesta (`/risk/views`,
`/collaboration/search/saved`); `/epics/filters` y las vistas de Tareas no ven esos ámbitos (ni se pueden crear desde
allí). Borrado físico en los dos, como antes (minimización). GRC: la auditoría de las vistas compartidas de
vulnerabilidades sigue igual (`sw_saved_view`); al borrar de verdad a una persona sus vistas quedan con `created_by`
NULL (antes `CASCADE`), invisibles salvo las compartidas. Tests: `tests/test_duplicados_bloque_3.py`.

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


**✅ hecho (30-11-2026, sin probar).** Un cálculo: `alm_costes.coste_anual_estimado` (regla de `alm_costes`: cuota o parte del contrato,
amortización de perpetuas, reparto por asientos; activos por amortización anual y renting) **convertido a la moneda de
la empresa** con la conversión común `alm_costes.en_moneda_de_empresa`, que también usa el panel
(`alm_service.coste_anual_vigente`). `alm_asignaciones._coste_anual_estimado` delega. **Cambio visible (es el
arreglo):** el `amount` del flujo de aprobación va en la moneda de la empresa, así que el umbral salta cuando debe.
El panel (total vigente) y `lineas` (por periodo) responden a otra pregunta y comparten ya la regla y la conversión.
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


**✅ hecho (30-11-2026, sin probar).** Todo `csv.writer` y `Workbook(` de exportación pasan por `analitica/salida/exportar.py`
(`csv_texto`, `libro_xlsx`, `a_bytes`): cargos internos (`;`), presupuestos (comillas), CMDB de software,
recertificación, Excel de gastos y de BI. Los PDF del cuaderno y del resumen ejecutivo de demanda llevan la marca
común (`_pdf_marca.marco_de_marca`). `report_pdf_service` absorbe `report_pdf` (queda como reexportación).
`cmdb_software/riesgo/informes.py` **no era duplicado** (sus bloques los maqueta `report_pdf_service`, que ya lleva la
marca). **Cambios visibles:** cabeceras de Excel de gastos y BI con el estilo común; PDF de cuaderno y resumen
ejecutivo con cabecera y pie de marca. Vigilante: `tests/test_exportacion_unica.py`.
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


**✅ hecho (30-11-2026, sin probar).** `bi_intelligence_service.ml_forecast_prophet` usa la previsión única
(`explicar/proyeccion.proyectar_serie`, Prophet si está; si no, Holt) con sus bandas comunes; el motor se informa como
`prophet` o `<método>_fallback`. Las alertas inteligentes (`bi_smart_alerts/statistics`) toman el z y el z robusto de
`explicar/anomalias` (`z_frente_a`, `z_robusto_frente_a`, nuevos y con la misma aritmética). **Cambio visible:** la
previsión de series de BI usa estacionalidad aditiva y bandas ±1,96·σ (antes multiplicativa y bandas del modelo; sin
Prophet, Holt en vez de regresión con ±15 %).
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


**✅ hecho (30-11-2026, sin probar).** El tick de los flujos del diseñador SD (`workflow_engine.tick_waiting`) y la purga diaria de
suscripciones push salen del bucle de la API y pasan al planificador común (beat, o el integrado sin Redis, que
replica beat): `sd-flujos-esperas` y `colaboracion-purgar-suscripciones-push`. Nuevo
`automatizaciones-cola-de-flujos` (cada minuto): **arregla** que los pasos siguientes a un `wait` de los flujos de
automatización solo avanzaban al pulsar «procesar cola». En la API solo queda lo que es del proceso: publicar los
mensajes programados en el bus de tiempo real de esa réplica y purgar su caché en memoria de URLs firmadas. Doc:
[WORKER_TASKS.md](../WORKER_TASKS.md).
### D-25. Paginación

**Qué:** `services/pagination_service.py` (5 ficheros, entre ellos `billing_reports/history_service.py`) frente a
`app/core/paginacion.py` (28).

**Propuesta:** dejar `core/paginacion`.

**Esfuerzo:** S.

**Recomendación:** unificar.


**✅ hecho (30-11-2026, sin probar).** `pagination_service.py` borrado. Sus 5 usuarios (alertas, Jira, historial de importaciones y flujos,
avisos y KB del SD) usan `core/paginacion.paginar_y_exponer` (nuevo: `paginar` + `exponer` con `page`/`page_size`
fijos; `ConCabeceras` vive ahí). Mismas cabeceras salvo `X-Total-Pages`, que no leía nadie.
### D-26. Etiquetas

**Qué:**
- `wiki_tags` + `wiki_page_tags` (`cmdb.py:25/40`, 1 fichero).
- `notebook_tags` (`cuaderno.py:174`, 3).
- `document_tags` (`documents.py:226`, 1).
- `endpoints/labels.py` existe, pero sin tabla propia.

**Propuesta:** una tabla `tags` más `tag_links` polimórfica.

**Recomendación:** dudoso. Wiki y documentos están en la zona del gestor documental (F4): decidirlo después de F4.

**⏸ no se unifica (30-11-2026).** Medido de nuevo (9 ficheros): tres semánticas distintas. `notebook_tags` son
etiquetas **personales y privadas** del cuaderno (dueño, clave, icono; las cubren su RGPD y su baja:
`cuaderno/rgpd.py`, `db/cuaderno_baja.py`). `wiki_tags` + `wiki_page_tags` es un catálogo por espacio con color.
`document_tags` es texto libre por documento (filtro del gestor). Una tabla polimórfica mezclaría etiquetas privadas
con catálogos compartidos y obligaría a filtrar por dueño en cada lectura. Ninguna pantalla busca por etiqueta entre
módulos y el índice común de conocimiento no usa etiquetas. El coste supera al beneficio.

**✅ hecho completo (01-12-2026, sin probar; orden del usuario: «nada nunca ha de ser parcial»).** La decisión de
arriba se revierte: las tres semánticas pasan a ser **atributos** de una sola fila, sin mezclar permisos.
- **Modelo** (`app/models/etiquetas.py`): `etiquetas` (`ambito` = `privada` | `espacio` | `libre`; `contexto` =
  `cuaderno` | `wiki` | `documentos`; `owner_id` para las privadas, `space_id` para las de espacio; `clave`, `nombre`,
  `color`, `icono`, `is_active`) y `etiquetas_enlaces` (`objeto_tipo` + una clave ajena por tipo de objeto, en cascada:
  `wiki_page_id`, `documento_id`; borrar el objeto borra sus enlaces en la base, como antes).
- **Servicio único** (`app/services/etiquetas.py`): alta, cambio, baja lógica de catálogo (400 `etiqueta_en_uso` si
  algún objeto la lleva), borrado de privadas, enlazar/desenlazar, libres por nombre (una fila por empresa, contexto y
  nombre; se borra al quitar la última aplicación y tras purgar documentos), filtro por libres para el gestor y
  supresión de las privadas de una persona. Lo usan `cmdb_service` (wiki), `cuaderno/servicio.py`,
  `cuaderno/rgpd.py`, `documents_service.py`, la ruta `POST /documents/{id}/tags` y la purga de la papelera.
- **Mismas rutas y respuestas**: `/cmdb/wiki-tags/*`, `/cmdb/wiki-pages/{id}/tags/*`, `/notebook/tags`,
  `/documents/{id}/tags`, el filtro `?tags=` del gestor y `tags` en la ficha y en la lista. **Arreglo:** enlazar una
  etiqueta o una página de la wiki que no existe da 404 (antes, un 500 de la base).
- **Pieza única del kit** (`frontend/src/components/ui/Etiqueta.tsx`, sobre `Chip`; paleta con nombre o color CSS;
  `compacta` dentro de texto): la usan la lista de etiquetas de la wiki (antes, punto de color a mano), la ficha del
  documento (antes `Chip` suelto), la nota del cuaderno, «Todas mis tareas y etiquetas» y Configuración › Mi cuaderno
  (antes `cdn-etiqueta` a mano). Visible: las etiquetas del cuaderno y la wiki se pintan como la pastilla común.
- **GRC**: las privadas siguen siendo datos de su dueña (copia RGPD con la clave de siempre `notebook_tags`,
  supresión y baja: `cuaderno/rgpd.py`, `db/cuaderno_baja.py`); la copia genérica recorre las tablas nuevas por
  `owner_id`/`created_by`. Ninguna de las tablas tenía retención ni bloqueo legal. Auditoría: las rutas escriben por la
  auditoría común del router, como antes.
- **Migración `244_etiquetas_comunes`**: mismos ids (privadas y de espacio, y cada enlace), libres con id uuid5 de
  empresa y nombre, comprobación fila a fila (para sin borrar si no cuadra), borra las cuatro tablas y se deshace de
  verdad. Destructiva.
- **Medido y fuera (no son tablas de etiquetas):** las columnas de texto `tags`/`etiquetas` de tareas, proyectos,
  tickets, artículos de la KB, ALM, lecciones, tipos de incidencia, software y detecciones de seguridad son un campo
  de la propia ficha (se importan, exportan, buscan con `LIKE` y van en su historial); no duplican un almacén de
  etiquetas. Las etiquetas por defecto del cuaderno de la empresa son configuración con valores de fábrica
  (`cuaderno.config`), como los demás catálogos de Ajustes.
- Tests: `tests/test_duplicados_d26_d28.py`.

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

**⏸ no se unifica (30-11-2026).** Medido de nuevo, con el gestor documental F0-F5 terminado; la premisa ya no se
cumple:
- `alm_adjuntos` ya **es** una tabla de enlace al gestor (`document_id NOT NULL` → `documents`).
- Lo que llega por los canales del service desk se guarda como documento del ticket (`adjuntos_de_canal`).
- Validación de contenido, antivirus, DLP y almacén son comunes (`app/core/uploads.py`, `collaboration.files.escanear`,
  `collaboration._storage`). La retención y el bloqueo legal se declaran por tipo en el registro común
  (`app/db/bloqueo_legal.py`: justificantes de gasto, documentos de proveedor, adjuntos del cuaderno y del chat del
  portal).
- Lo que queda son metadatos con semántica propia: el justificante de gasto (tipo para la política de gastos), el
  adjunto privado del cuaderno, el de un mensaje de chat (solo lo ven los participantes; cuarentena), el certificado de
  proveedor (caducidad, cobertura, verificación; `document_url` es una referencia, no un fichero) y `client_documents`,
  publicación al cliente con evidencia de firma (IP, PDF firmado y su huella) y fuente propia del índice
  (`conocimiento/fuentes/portal_documento.py`).
- Pasarlos a `documents` cambiaría los permisos de datos sensibles (los de carpeta, heredados) sin ganar ningún
  control.

**⏸ NO hecho el 01-12-2026 (encargado en el punto 8b; se dice tal cual).** En la misma ronda se hicieron D-26 y D-28
completos; D-27 no se empezó para no dejarlo a medias: es el más grande (L) y no cabía completo con garantías.
Medido: 280 apariciones de los modelos en 47 ficheros; el chat interno solo (`collaboration/files.py`, versiones,
miniaturas, vista previa, texto para la búsqueda, antivirus, DLP, cuarentena, bots, cumplimiento y retención) son
~15 ficheros. **Plan exacto** para hacerlo de una vez:
1. Gestor: columna `documents.modulo` (documento propiedad de un módulo: fuera de las listas, la búsqueda, el índice
   de conocimiento, la papelera y las carpetas del gestor; su permiso lo decide el módulo) y
   `document_versions.almacen` (en qué almacén está la clave: el de documentos o el del chat), para no copiar bytes.
2. Cada adjunto pasa a `documents` (mismo id) + `document_versions` (misma clave de fichero, tamaño, tipo, huella) +
   `documentos_enlaces` (gasto, página del cuaderno, mensaje del chat, conversación del portal, conversación del chat
   en vivo, proyecto del cliente, proveedor); lo propio en `metadatos` y en un tipo documental de sistema por módulo
   (tipo de justificante; dibujo y transcripción del cuaderno; antivirus, DLP, cuarentena y vista previa del chat;
   firma del cliente con IP, PDF y huella; caducidad, cobertura y verificación del certificado de proveedor).
3. Reescribir los servicios y rutas de cada módulo sobre el gestor con las mismas respuestas; retención y bloqueo
   legal por los tipos comunes; RGPD y bajas.
4. Migración con los mismos ids, comprobación fila a fila, sin borrar si no cuadra y deshacer real.

**✅ hecho completo (01-12-2026, sin probar todavía: va en la prueba general).** Los cuatro pasos del plan, de una vez:
1. **Gestor** (`app/models/documents.py`): `documents.modulo` (documento propiedad de un módulo: fuera de las listas,
   la búsqueda, el índice de conocimiento, la papelera, las carpetas, la disposición, la revisión periódica, la
   analítica, la firma y `GET /documents/{id}`; `permisos.legibles` y `nivel_en_documento` lo excluyen y
   `enlaces.de_la_ficha` también), `document_versions.almacen` (`documentos` o `chat`: los bytes siguen donde estaban),
   `documents.caduca_en`, `documentos_tipos.modulo` (tipo de sistema `sistema_…`, reservado, fuera de la lista del
   gestor) y `documentos_enlaces.rol`. `created_by` admite vacío (subidas de clientes del portal).
2. **Cada adjunto es un documento del gestor con el mismo id** (`app/services/documentos/adjuntos.py`; vista por
   módulo con los nombres de siempre): gastos (`Justificante`), cuaderno (`AdjuntoDelCuaderno`, enlaces página y
   dueña), chat interno (`AdjuntoDelChat`, con versiones, miniatura, texto para la búsqueda, antivirus, DLP,
   cuarentena, bots y retención), chat del portal (`AdjuntoDelPortal`), chat en vivo (`AdjuntoDelChatEnVivo`),
   portal del cliente (`DocumentoDelPortal`: firma con IP, PDF y huella como metadatos; índice propio
   `portal_documento`) y proveedores (`DocumentoDeProveedor`: caducidad en `caduca_en`, cobertura y verificación);
   ALM, enlaces `alm_asset`/`alm_acta`/`alm_factura` con la clase en `rol`.
3. **Servicios y rutas** reescritos sobre el gestor con las mismas respuestas (pantallas sin cambios, con sus piezas
   del kit). Ruta nueva `GET /expenses/attachments/{id}/file` (descarga con la marca de agua del gestor cuando la
   clasificación la pide; la URL firmada del almacén solo si no hace falta). Marca de agua también en las descargas
   del cuaderno y de los tres chats. **GRC**: cascada al borrar la ficha dueña y ficheros fuera del almacén al
   confirmar (`app/db/adjuntos_de_modulo.py`, sustituye a `portal_chat_borrado.py`), barrido diario de huérfanos
   (`documentos-purgar-adjuntos-huerfanos`, con bloqueo legal), retención y bloqueo legal por los tipos de siempre
   sobre los documentos de su módulo (`Tipo.modulo`/`traduccion`) más `collaboration_attachments` y
   `client_documents`; RGPD y bajas de cada módulo sobre el gestor.
4. **Migración `257_adjuntos_en_el_gestor`** (detrás de la 256; la 255 es la de D-19): mismos ids, sin copiar bytes,
   comprobación fila a fila, `MigracionNoCuadra` sin borrar, borra las nueve tablas y deshacer real. Destructiva
   (alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md B.2).

Docs: [DOCUMENTOS.md](../DOCUMENTOS.md) §28, CUADERNO, CHAT_DEL_PORTAL, PROVEEDORES_Y_EXTERNALIZACION, APPROVAL_ENGINE,
WORKER_TASKS, README y CHANGELOG. Tests: `tests/test_d27_adjuntos_en_el_gestor.py` (y adaptados los del chat, gastos,
gestor F5, migraciones 196 y únicos). **Para la prueba general:** ejecutar todo lo anterior; regenerar
`scripts/tenant_audit_baseline.txt` si el auditor estático de empresa (`--strict`) marca como nuevas las consultas
reescritas (todas van por la sesión con filtro de empresa). **Medido y fuera del encargo:** `demand_documents`
(documentos de la demanda) guarda aún su propio `file_key` (o un enlace a `documents`); no estaba en la lista medida
de D-27 y sigue en su módulo. Los documentos de ausencia (`documentos_de_ausencia`) ya guardaban su fichero en el
gestor (tabla con su semántica, como era `alm_adjuntos`).

### D-28. Notificaciones y alertas (datos)

**Ya unificado:** el servicio (`services/notifications.py`, hallazgo 23).

**Datos:**
- Notificaciones: `notifications` (19 ficheros), `collaboration_notifications` (8) y `dashboard_notifications` (2).
- Alertas: `alerts` + `alert_configs`, `resource_alerts`, `imputation_alerts`, `sw_risk_alert_log`,
  `alm_renewal_alerts` y `sd_monitoring_alerts`.

**Propuesta:** las `*_alerts` generan una fila en `notifications` en vez de tener bandeja propia.
`dashboard_notifications` pasa a `notifications`.

**Recomendación:** dudoso. Algunas alertas tienen estado propio (reconocida, resuelta) que la bandeja no tiene.

**✅ en parte (30-11-2026, sin probar).** Medido de nuevo:
- **`dashboard_notifications` → `notifications`: hecho.** Era una bandeja paralela que solo pintaba la pestaña
  «Avisos» de un panel de BI y nunca la campana. Además, los eventos sin destinatario (comentario, versión, comentario
  resuelto) se escribían pero **nadie los veía**: la lista filtraba siempre por destinatario. Ahora compartir o
  retirar un panel a alguien avisa en la bandeja común (`notify_user`: campana, preferencias de aviso, WebSocket; título
  traducible `bi_panel.aviso.*`; `resource = "bi_dashboard.<evento>"`, `resource_id` = clave del panel, que pasa de
  36 a 120). La pestaña del panel y `/bi/collaboration/notifications` leen esas filas con la misma respuesta. Los
  eventos sin destinatario ya no se escriben. Migración 232: mismos ids, comprobados; las filas sin destinatario no
  caben en la bandeja y, si quedan, la tabla no se borra. GRC: la supresión RGPD y la retención de `notifications` ya
  las cubren. Tests: `tests/test_duplicados_dudosos.py`.
- **`collaboration_notifications` se queda:** también es la bandeja de los **clientes del portal**
  (`avisos_del_portal`, campana del portal, `client_users`), y `notifications.user_id` es solo de personas internas.
- **Las 6 tablas de alertas se quedan:** son registros con ciclo propio (reconocida, resuelta, deduplicación,
  umbrales y escalado) que la bandeja no tiene; la bandeja es el aviso, no el registro de la alerta.

**✅ resto hecho completo (01-12-2026, sin probar; orden del usuario: «nada nunca ha de ser parcial»).** Las dos
decisiones de arriba se revierten: lo que la bandeja «no tenía» pasa a ser atributo suyo.
- **Una sola tabla, `notifications`** (`app/models/avisos.py`, herencia de una sola tabla con `canal` como
  discriminador, como las auditorías de Certificaciones sobre `aud_*`). `Aviso` es la fila común; cada tipo es una
  subclase que filtra sus filas sola: `Notification` (`general`, la campana), `CollaborationNotification` (`chat`,
  también la bandeja del portal), `Alert` (`alerta`), `ResourceAlert` (`alerta_recurso`), `ImputationAlert`
  (`alerta_imputacion`), `RiskAlertLog` (`aviso_riesgo_sw`), `ALMRenewalAlert` (`aviso_renovacion_alm`) y
  `MonitoringAlert` (`alerta_monitorizacion`).
- **Destinatario de dos tipos**: `user_id` (persona interna) o `client_user_id` (usuario del portal); los dos admiten
  nulo (alertas sin persona). **Estados de alerta como atributos**: `resuelta`, `resuelta_en/por`,
  `reconocida_en/por`, `estado` (monitorización); también `subtipo`, `severidad`, `valor`, `umbral`, `contador`,
  `dias`, `fecha`, `fecha_referencia`, `clave_dedup`, entrega (`delivered_email/push/slack`, `enviada`,
  `enviado_en`) y referencias (`project_id`, `task_id`, `ticket_id`, `ci_id`, `conversation_id`, `message_id`).
  `clave_unica` + `uq_notifications_clave_unica` sustituyen a las restricciones únicas de los avisos ya mandados.
- **Pantallas, API y servicios igual**: los nombres de siempre de cada tipo son sinónimos (`kind`, `alert_type`,
  `acknowledged_at`, `dedupe_key`, `entity_id`, `sent_at`…). Al leer, los tipos llegan como texto (antes, miembro del
  enum): se arregló la única lectura con `.value` (`GET /resources/alerts`). **Arreglos documentados:** el
  asistente de IA recibe `overload` y no `AlertType.overload`; los títulos de las alertas pasan por el mismo filtro
  sin emojis que la campana; la acción «crear alerta» de los flujos de reservas (tipo `workflow`, que no estaba en
  el ENUM de PostgreSQL `alerttype` y fallaba allí) ya se guarda, porque el tipo es texto.
- **GRC**: RGPD con la copia genérica por `user_id`/`client_user_id` (antes, por tabla); la baja de un usuario del
  portal borra sus avisos de la bandeja (`client_portal_service/usuarios.py`). Retención y bloqueo legal por tipo sin
  cambio de alcance (`notifications` sigue siendo solo la campana; `sw_risk_alert_log`, sus filas). Cambio medido:
  el aviso de renovación del ALM se borra si se borra de verdad a su destinatario (la clave ajena común es en
  cascada; antes, se quedaba sin destinatario).
- **Migración `252_bandeja_comun_de_avisos`**: amplía `notifications`, copia las siete tablas con los mismos ids,
  comprueba fila a fila, para sin borrar si no cuadra, deja en su tabla (sin borrarla) lo que no cabe (filas sin
  empresa), borra las tablas y los ENUM de PostgreSQL que ya no usa nadie, y se deshace de verdad. Destructiva.
- Tests: `tests/test_duplicados_d26_d28.py`.

### D-29. Estados de tarea

**Qué:**
- `custom_task_statuses` (`settings.py:186`, catálogo de empresa: `value`, `label`, `color`, `is_default`).
- `workflow_states` + `workflow_transitions` (`custom_fields.py:20/45`, por proyecto: `value`, `name`, transiciones).
- `custom_project_statuses` y `pipeline_stage_configs` siguen el mismo patrón para otras entidades.

**Recomendación:** dudoso. Puede ser una capa intencionada (defecto de empresa y excepción por proyecto). Si lo es,
documentarlo; si no, `workflow_states` con `project_id` nullable.

**⏸ no se unifica (30-11-2026): es una capa intencionada.** Medido: `custom_task_statuses` es el catálogo de la
empresa (valor, etiqueta, color, orden, por defecto; Ajustes; `settings_service/catalogos.py`) para listas y tablero de
todos los proyectos. `workflow_states` + `workflow_transitions` es el flujo **opcional** de un proyecto: transiciones
permitidas, rol requerido y comentario obligatorio (`custom_fields_service`, 34 usos; también lo lee el BPM en
`bpm/flujos/adaptadores.py`). Uno es la lista de estados; el otro, la máquina de estados de la excepción. Como en
`custom_project_statuses` y `pipeline_stage_configs`. Anotado, no duplicado: `init_default_workflow` siembra 5 estados
fijos (`todo`, `in_progress`, `in_review`, `done`, `blocked`, con textos traducidos) en vez de partir del catálogo de
la empresa.

**✅ lo duplicado, hecho (30-11-2026, sin probar; sin migración).** La segunda lista fija de estados desaparece:
`init_default_workflow` siembra el flujo del proyecto **desde el catálogo de la empresa** (valor, color, orden; inicial =
el «por defecto»; final = `done`; los de fábrica con su nombre traducido, los propios con su etiqueta) y solo crea las
transiciones de fábrica cuyos dos estados existen. **Cambio visible:** el flujo nuevo trae los estados del catálogo de
Ajustes en su orden (antes 5 fijos aunque la empresa tuviera otros). **No hecho:** fundir `workflow_states` y
`custom_task_statuses` en una sola tabla con `project_id` opcional (lista frente a máquina de estados: la tabla del flujo
lleva transiciones, rol y comentario obligatorio; la fusión toca catálogos, tablero, BPM y migración). Sigue pendiente.

**✅ hecho completo (01-12-2026, lote B, migración `250_estados_de_tarea_un_modelo`, sin probar).** Un solo modelo
de estados de tarea: `WorkflowState` (`workflow_states`). El catálogo de la empresa son las filas **sin
proyecto** (`project_id` NULL; las de fábrica, también sin empresa: `_tenant_filter_include_global`), con
`is_default`; el flujo opcional de un proyecto son las filas con proyecto, con sus transiciones, y cada estado
enlaza con el del catálogo del que sale (`catalogo_id`, relación). `label` es sinónimo de `name` (la API de
Ajustes `/settings/task-statuses` no cambia de forma). Migración con los **mismos ids**, comprobación fila a fila,
índice único parcial del catálogo (`uq_workflow_states_catalogo_valor`, el de antes), retirada de
`custom_task_statuses` y vuelta atrás real. Ajustado: el adaptador BPM no toma el catálogo por un flujo; la
siembra de fábrica cuenta solo el catálogo (`sembrar_globales_si_faltan(filtro=)`); lista de tablas con empresa
vacía permitida (`workflow_states`). Sin cambio visible.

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

**✅ hecho (30-11-2026, sin probar).** Medido de nuevo: `ai_tools._post` ya pasaba por la puerta común (`clientes._http`,
SSRF) y por `espera_de_ia`, pero repetía URL y cabeceras de las tres familias (versión de la API de Anthropic, clave de
Gemini en cabecera, ruta `/chat/completions`), y la prueba de conexión (`integration_test_service`) tenía una cuarta
copia de las de Anthropic. Ahora salen de un sitio: `clientes.destino_de`, `cabeceras_de`, `post_json` y
`VERSION_API_ANTHROPIC`; los `_call_*`, los listados de modelos, el *tool use* del agente y la prueba los usan. Mismas
peticiones; el error HTTP es `ConnectionError` (subclase de `Exception`) con el mismo texto. **Fachadas
(`ai_chat_service`, `ai_modules_service`): ⏸ no se tocan**: 2 y 3 importadores y las sostienen los *monkeypatch* de
los tests (auditoría 22-11 §7.15); quitarlas no cambia nada para el usuario. **✅ fachadas retiradas (30-11-2026,
sin probar):** medido de nuevo, ningún test hacía *monkeypatch* sobre ellas. `ai_chat_service.py` y
`ai_modules_service.py` borrados; `endpoints/ai_chat.py` llama a cada submódulo de `services/ai_chat/`, y `ai_modules`,
`client_portal`, `ml_trainer` y los tests importan del paquete `app.services.ai_modules` (que ya exportaba todo).
Vigilantes:
`test_ESTRUCTURAL_ai_tools_sin_urls_ni_cabeceras_propias`, `test_ESTRUCTURAL_nadie_mas_escribe_la_version_de_anthropic`
y el de `test_ia_una_puerta_2026_11.py` (ya sin `ai_tools` permitido).

### D-31. Similitud y embeddings

**Ya unificado:** el servicio de vectores `conocimiento/vectores.py` (`codificar_uno`, `coseno`).

**Queda:**
- `service_desk/incident_intelligence_service.py:54` `_cosine_similarity`, más un vectorizador de 3-gramas de respaldo.
- `semantic_classifier.py:173/195` `_vectorize` TF-IDF y `_cosine` (motor semántico propio, 1 021 l.).

**Recomendación:** dudoso. Revisarlo después de F4 del gestor documental. Los coseno sí se pueden quitar ya (S).

**✅ hecho (30-11-2026, sin probar).** Una similitud coseno: `conocimiento/vectores.coseno`
(`semantic_classifier._cosine` e `incident_intelligence_service._cosine_similarity` delegan, misma aritmética; el
nombre se queda porque lo usan el motor y sus tests). El respaldo de trigramas de la inteligencia de incidentes pasa al
servicio de vectores (`vectores.trigramas`, `codificar_uno_o_trigramas`): determinista entre procesos, solo para
comparar textos entre sí. **No era duplicado:** el TF-IDF de `semantic_classifier` es el modelo local de respaldo del
propio servicio de vectores (`vectores.modelo_local` → `_get_model`). Vigilante:
`test_ESTRUCTURAL_un_solo_coseno_en_la_app`. Doc: [DOCUMENTOS.md](../DOCUMENTOS.md) §22.

### D-32. Riesgo de proyecto

**Qué:**
- `cab_service/riesgo.compute_risk_score:114`: reglas de plazo, presupuesto, alcance y recursos, en
  `project_risk_scores`.
- `ai_modules/predictions.predict_overrun_ml:177` y `/predictions/portfolio-risk`.
- `RiskScoresPage` muestra los dos.

`risk_scoring.py` (probabilidad × impacto del registro de riesgos) es otra cosa y está bien.

**Recomendación:** dudoso. Dos lecturas (reglas e IA) pueden convivir si la pantalla las distingue. Revisar que no
den semáforos contradictorios.

**⏸ no se unifica (30-11-2026).** Medido: son dos preguntas distintas y la pantalla ya las separa en dos pestañas
rotuladas: «Riesgo basado en señales» (reglas de plazo, presupuesto, alcance y recursos sobre 0-100 con los umbrales
`RISK_LEVEL_*` de la empresa) y «Predicciones de IA» (probabilidad de desvío de coste y plazo aprendida del histórico,
niveles por la escala común `app.core.escalas`, etiquetas propias `ml_nivel_*`). Que discrepen es información (estado
actual frente a previsión), no incoherencia: fusionarlas quitaría una de las dos lecturas.

**✅ hecho en pantallas, BI y Nexus (01-12-2026, lote B, migración `254_riesgo_de_proyecto_unico`, sin probar).**
Re-medido para el encargo: había **tres** previsiones de riesgo de proyecto (reglas en `cab_service/riesgo`, ML o
heurística en `ml_trainer.predict_project` y una tercera LightGBM entrenada en cada petición en
`bi_intelligence_service.ml_predict_project_overrun_lgbm`). Ahora un solo servicio, `app/services/riesgo_de_proyecto.py`,
con **dos componentes** (`estado_actual`: reglas; `prevision`: modelo de la empresa o heurística) y **un semáforo**
(`nivel` = el peor de los dos), guardados juntos en `project_risk_scores` (columnas nuevas, aditiva). **Una sola
fuente** (`vigente`): la leen `/risk-scores` (lista, resumen y detalle, que pintan el semáforo único y la previsión),
`/predictions/portfolio-risk` (pestaña de previsión, misma fila), el panel de BI (`bi/ml/overrun`, que deja su
LightGBM propio) y Nexus (`get_project_status`: `calculated_risk`, `_current`, `_forecast`). **Cambio visible:** el
semáforo de la lista es el único (antes, solo reglas); BI muestra la previsión común (motor `modelo`/`heuristica`).

**✅ alerta: hecho completo (01-12-2026, sin probar; sin migración).** Nuevo tipo `project_risk` en el motor de alertas
(`alert_service._check_project_risk`), que **lee la fuente única** (`riesgo_de_proyecto.vigente`: el semáforo de
`project_risk_scores`, peor de estado actual y previsión) en vez de calcular su propio riesgo. Umbral por empresa en
Ajustes → Alertas (`alert_configs`: nivel mínimo 1 bajo · 2 medio · 3 alto · 4 crítico; 3 por defecto); un semáforo
crítico sale con gravedad crítica. **Sin duplicar:** una sola alerta abierta por proyecto en la bandeja común
(`notifications`, `canal = "alerta"`): si el nivel cambia, se pone al día la misma fila; si baja del umbral, se
resuelve sola. Textos por clave (`alerta.riesgo_proyecto.*`, es/en/zh, en el idioma de la empresa). De paso, las
alertas de fábrica que una empresa no tenía (por ejemplo, esta o `budget_forecast_overrun`) se añaden al abrir
Ajustes → Alertas (antes solo se sembraban si no había ninguna). Tests: `tests/test_terceros_unicos_y_alerta_de_riesgo.py`.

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

**✅ hecho (30-11-2026, sin probar).** Los 17 sitios con ancla y `createObjectURL` usan `downloadBlob`, que ahora revoca la URL en
el siguiente ciclo (en el mismo instante algunos navegadores cancelaban la descarga; el portal ya lo hacía). **No
eran descargas de blob** (se quedan): `PanelDeReporte` (×2, `data:` de un `canvas`), la vista previa de
`AdjuntoDelChat` y el `src` de audio de `AudioDeReunion` y `VoiceCommandModal`.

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

**✅ hecho (30-11-2026, sin probar).** Al `Modal` del kit (título, subtítulo, X, Esc, foco, aviso de cambios sin
guardar y pie con `footer`/`PieDeModal`): SmartScheduleModal (`lg`), atajos de Layout (`sm`), VoiceCommandModal
(`sm`), nueva conversación del portal (GovernedConversationsPiezas), detalle EVM (`lg`), panel de cartera
(PortfolioPage, `lg`: era 960 px; la tabla se desplaza en horizontal, sin subir el cupo de `xl`), búsqueda y enlace
del chat (BusquedaYEnlaces) y nueva conversación / añadir miembros del chat (ModalesDeConversacion). El detalle de un
cambio (ChangeManagementTab) pasa al `Drawer` del kit (`lg`): antes no tenía Esc ni trampa de foco. Fuera 16 reglas
CSS de capas y cajas propias. **Vigilante:** `dialogoPropio` en `frontend/scripts/kit/comprobarModales.mjs` (cupo
`{}` en `kit-pendientes.json`): un `role="dialog"` nuevo fuera del kit falla. Se quedan, con su motivo en
`DIALOGOS_PROPIOS_PERMITIDOS`: presentación de la Wiki, popover del planificador de recursos, bandeja de avisos
(desplegable), panel flotante del chat, paleta ⌘K (GlobalSearch), menú de creación del portal y el propio
`PortalModal` (kit del portal). Cuotas: ninguna sube.

**D-37. Tipos repetidos.**
- `Client` (`services/api/tipos.ts:15` y `ClientsPage.tsx:63`).
- `Task` (`tareas/compartido.tsx:34`).
- `Sprint` (`tipos.ts:94` y `tareas/compartido.tsx:111`).
- `Risk` (`tipos.ts:46` y `ProjectDetailPage.tsx:42`).
- `Resource` (`ResourcesPage.tsx:174`).

Pasarlos a `services/api/tipos-*`. S-M.

**✅ hecho (30-11-2026, sin probar; `tsc --noEmit` sin errores).** Una definición por tipo:
`services/api/tipos.ts` tiene el `Client` completo (lista y ficha; `ClientsPage` solo exige `name`), `Resource` y
`ResourceUser` (antes en `ResourcesPage`) y `Risk` (ProjectDetailPage usaba uno propio con un `severity` que el servidor
no envía nunca: fuera). `tareas/compartido.tsx` deriva `Task` de `TaskListItem` (services/api/tasks.ts, el `TaskOut`
del servidor) relajando solo lo que la pantalla maneja como texto, y `Sprint` es `Pick` del de `tipos.ts`. Los alias de
`SprintsPage` (`TareaDeSprint`, `SprintDelProyecto`) **no eran duplicados**: son otra respuesta del servidor
(`sprint_service.serialize_*`).

**D-38. Moneda a mano.** `useFormatoMoneda` lo usan 57 ficheros. A mano:
- `RevenuePage.tsx:195`
- `dashboard/DashKit.tsx:372`
- USD de IA: `AIHubPage.tsx:116` y `TraduccionSection.tsx:143`

Los dos primeros pasan a `formatearMoneda`. Para los de IA, añadir una opción de decimales. S.

**✅ hecho (30-11-2026, sin probar).** `RevenuePage` y `DashKit` delegan en `fmtCurrency`; los de IA usan
`formatearMoneda(n, 'USD', { decimales: 4 })` (la opción ya existía). Diferencia mínima: `TraduccionSection` mostraba
de 2 a 4 decimales y ahora 4 fijos, como `AIHubPage`. Ya no queda `Intl.NumberFormat` con moneda fuera de
`utils/helpers.ts`.

**D-39. Estado sin red.**
- `hooks/useOnlineStatus.ts` (24 l., 1 usuario).
- `hooks/useOfflineSync.ts` (44 l.), que repite `useState(navigator.onLine)`.
- `cuaderno/useSinRed.ts`.

Una sola fuente. S.

**✅ hecho (30-11-2026, sin probar).** `useOnlineStatus` es la fuente única de `navigator.onLine` y sus eventos;
`useOfflineSync` y `cuaderno/useSinRed` la leen y conservan su API (el segundo mantiene sus escuchas solo para
sincronizar al volver la red). Tests: `__tests__/hooks/useOnlineStatus.test.tsx`.

**D-40. Redirecciones.** `App.tsx` tiene 14 `<Navigate>` de rutas antiguas. `/settings/workflows` y `/workflows` van
al mismo sitio. Dudoso: quitarlas rompe marcadores de los usuarios. S.

**⏸ no se unifica (30-11-2026).** Medido: 14 (12 `<Navigate>` en rutas y 2 componentes con parámetro, `/bi/:section` y
`/bi/project/:projectId`). Todas llevan a una pantalla viva; quitarlas rompe marcadores y enlaces de correos antiguos.
Las dos que van a `/settings/project-workflows` son dos rutas antiguas distintas, no un duplicado. No caben en una
tabla única sin perder lo que hacen: unas piden sesión (`ProtectedRoute`), otra conserva la query (`RedirigirAAjustes`),
dos llevan parámetro, y las de D7 ya tienen su tabla y sus tests (`pages/analitica/rutas.ts`). Las demás tienen su
comentario con el motivo.

**✅ hecho (30-11-2026, sin probar).** Una tabla: `frontend/src/rutasAntiguas.ts` (`RUTAS_ANTIGUAS`: desde, hasta,
`conSesion`, motivo) con las 12 redirecciones simples, incluidas las tres de D7 leyendo su destino de
`pages/analitica/rutas.ts`; `App.tsx` las pinta con un solo `map`. Quedan fuera, por llevar lógica, las de Ajustes
(`RedirigirAAjustes`, con su propia lista) y las dos de BI con parámetro. Ninguna se quita. Tests adaptados:
`constructorDeInformes.test.tsx` y `motorAnaliticoPantallas.test.ts`.

**D-41. `EpicGanttPage`.** 322 l. con barras propias. `components/GanttChart.tsx` (744 l.) lo usan `GanttPage` y
`ProjectsPage`. Dudoso: el roadmap de épicas tiene dependencias propias. M.

**✅ hecho (30-11-2026, sin probar).** Medido: `GanttChart` ya pinta dependencias con su tipo, progreso, hoy, retraso y
zoom; las «dependencias propias» del roadmap son las mismas cuatro (FS, SS, FF, relacionada). `EpicGanttPage` pinta
ahora el Gantt común en solo lectura: cada épica es una fila (fechas, estado, progreso) y cada dependencia «B depende
de A» es una flecha A → B con su símbolo. Se quedan el formulario y la lista de dependencias. Fuera las barras y
flechas propias (que calculaban la altura de fila «aproximada») y 20 reglas CSS muertas (`kit_pendientes`:
`espacioLiteral` baja de 8 a 7). **Cambio visible:** las barras van con el color del estado (el estándar), no con el
color de la épica, que sigue en la lista de Épicas.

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

**✅ hecho (30-11-2026, sin probar).** En `docs/CERTIFICACIONES.md` las cinco filas pasan a `aud_*` («antes `cert_*`», clase `Cert*`,
`origen = 'certificacion'`), la nota de la migración 225 sale de en medio de la tabla y la retención y el registro de
accesos nombran las tablas vigentes.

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
