# Rutas de la API obsoletas

**Fecha:** 30-11-2026, retiradas el 08-12-2026 (D-08 y D-11 de [DUPLICADOS.md](../propuestas/DUPLICADOS.md); Auditorías F6, D2 de
[AUDITORIAS.md](../propuestas/AUDITORIAS.md): las 14 rutas de auditorías, hallazgos y acciones de Certificaciones).

Hoy **no queda ninguna ruta obsoleta** viva: las que se avisaron una versión (30-11-2026, `deprecated` y fuera de
OpenAPI) se retiraron el 08-12-2026 (PENDIENTE 33) y están abajo, en «Rutas retiradas». Si se marca otra como obsoleta,
se apunta aquí con su ruta vigente y se retira en la versión siguiente, midiendo antes que no la llama nadie.

## Rutas retiradas

Ya no existen (responden 404). Se retiran solo si, medido, no las llama nadie.

| Ruta retirada | Fecha | Ruta vigente | Medición |
|---|---|---|---|
| `GET /api/v1/bookings/gantt-leveling` | 01-12-2026 (D-11 de [DUPLICADOS.md](../propuestas/DUPLICADOS.md)) | `GET /api/v1/planning/projects/{id}/leveling` (propuesta) y `POST .../leveling/apply` | 0 llamadas en el frontend, el portal, los SDK, el MCP, los scripts y la documentación de integraciones (solo la nombraban sus propios tests); fuera de OpenAPI desde el 30-11-2026. Proponía mover *reservas*; la nivelación de la herramienta es la del planificador (tareas, CPM y calendario). Se retiran también `capacity_planning_service.get_gantt_leveling` y sus ayudas, y el texto `gantt_leveling` de es/en/zh, que no usaba ninguna pantalla. |
| `/api/v1/automation-workflows/*` | 08-12-2026 (PENDIENTE 33) | `/api/v1/automations/*` (reglas) o `/api/v1/billing-reports/automation-workflows/*` (flujos multipaso) | Segundo montaje del router de reglas. El frontend lo usaba por error para listar los flujos multipaso (salían reglas). 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `/api/v1/ai-modules/*` | 08-12-2026 (PENDIENTE 33) | la misma ruta sin el prefijo (`/api/v1/contracts-ai`, `/api/v1/voice/command`, `/api/v1/smart-schedule`, `/api/v1/meetings`, `/api/v1/kb/search`, `/api/v1/oracle/...`) | Router montado dos veces. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `/api/v1/ai-chat/ai/*` | 08-12-2026 (PENDIENTE 33) | `/api/v1/ai/*` | Router montado dos veces (la URL con `/ai-chat/ai/` no la llamaba nadie). 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `/api/v1/advanced-config/rate-tables*` | 08-12-2026 (PENDIENTE 33) | `/api/v1/rate-cards*` | Escribe la misma tabla que `/rate-cards`. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `/api/v1/advanced-config/task-types*` | 08-12-2026 (PENDIENTE 33) | `/api/v1/issue-types/{project_id}` (por proyecto) | `task_types` no la lee ningún servicio. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `/api/v1/advanced-config/vacation-policies*` | 08-12-2026 (PENDIENTE 33) | Ausencias (`/absences/...`) | `vacation_policies` no la lee nadie. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET /api/v1/sd/change/rollout-plans`, `GET /api/v1/sd/changes/rollout-plans` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/sd/changes/{cr_id}/rollout-plans` | Alias de compatibilidad. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET /api/v1/sd/incidents/assign/stats` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/sd/assignment/stats` | Alias de compatibilidad. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET /api/v1/bi/gdpr/consent?user_id=` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/bi/gdpr/consent/{user_id}/history` | Alias de compatibilidad. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `PATCH /api/v1/bi/gdpr/dsr/{id}` | 08-12-2026 (PENDIENTE 33) | `PATCH /api/v1/bi/gdpr/dsr/{id}/resolve` | Alias de compatibilidad. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET`/`POST /api/v1/certificaciones/auditorias` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/auditorias?ficha=certificacion&programa_cert_id=` / `POST /api/v1/auditorias` con `programa_cert_id` | Auditorías F6 (30-11-2026, D2): las auditorías de Certificaciones son filas del módulo de Auditorías desde la migración 225; misma fachada y mismas reglas. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET`/`PATCH /api/v1/certificaciones/auditorias/{id}`, `POST …/auditorias/{id}/hallazgos` | 08-12-2026 (PENDIENTE 33) | `GET`/`PATCH /api/v1/auditorias/{id}`, `POST /api/v1/auditorias/{id}/hallazgos` | Ídem (la ficha del módulo enseña los hallazgos; `GET ?ficha=certificacion` da la de Certificaciones). 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET /api/v1/certificaciones/hallazgos`, `PATCH …/hallazgos/{id}`, `POST …/hallazgos/{id}/corregido`, `/cerrar`, `/acciones` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/auditorias/hallazgos?ficha=certificacion&programa_cert_id=`, `PATCH /api/v1/auditorias/hallazgos/{id}`, `POST /api/v1/auditorias/hallazgos/{id}/corregido`, `/cerrar`, `/acciones` | Ídem. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET /api/v1/certificaciones/acciones`, `PATCH …/acciones/{id}`, `POST …/acciones/{id}/hecha`, `/verificar` | 08-12-2026 (PENDIENTE 33) | `GET /api/v1/auditorias/acciones?origen=certificacion`, `PATCH /api/v1/auditorias/acciones/{id}`, `POST /api/v1/auditorias/acciones/{id}/hecha`, `/verificar` | Ídem. 0 llamadas medidas en frontend, portal, scripts, ops, deploy, e2e, docs de integraciones y MCP. |
| `GET`/`POST /api/v1/bookings/sla-schedules`, `POST …/calculate-deadline`, `POST …/{id}/holidays`, `DELETE …/{id}/holidays/{holiday_id}` | 08-12-2026 (PENDIENTE 33) | `/api/v1/cmdb/sla-calendars*` | Alias D-04 sobre los calendarios del motor SLA. 0 llamadas medidas (ídem). |
| `POST /api/v1/analytics/ask` | 08-12-2026 (PENDIENTE 33) | `POST /api/v1/analitica/preguntar` | Alias de Ask-the-Data sobre el motor analítico (F4, una versión con `Deprecation`). 0 llamadas medidas (ídem). |

Avisos fuera de la API retirados el mismo día: la tarea de worker `app.worker.bi_scheduled_delivery_run` (sin entrada en el beat desde F5; las entregas las despacha `run_scheduled_reports`) y las redirecciones de pantalla `/report-builder` → `/informes` y `/data-explorer` → `/preguntar`.
