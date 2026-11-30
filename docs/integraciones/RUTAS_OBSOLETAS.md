# Rutas de la API obsoletas

**Fecha:** 30-11-2026 (D-08 y D-11 de [DUPLICADOS.md](../propuestas/DUPLICADOS.md)).

Estas rutas **siguen respondiendo** igual que antes, pero ya no salen en OpenAPI (`include_in_schema=False`) y van
marcadas `deprecated`. El frontend no las usa. Si una integración externa las llama, debe pasarse a la ruta vigente:
se retirarán en la siguiente versión mayor.

| Ruta obsoleta | Ruta vigente | Motivo |
|---|---|---|
| `/api/v1/automation-workflows/*` | `/api/v1/automations/*` (reglas) o `/api/v1/billing-reports/automation-workflows/*` (flujos multipaso) | Segundo montaje del router de reglas. El frontend lo usaba por error para listar los flujos multipaso (salían reglas). |
| `/api/v1/ai-modules/*` | la misma ruta sin el prefijo (`/api/v1/contracts-ai`, `/api/v1/voice/command`, `/api/v1/smart-schedule`, `/api/v1/meetings`, `/api/v1/kb/search`, `/api/v1/oracle/...`) | Router montado dos veces. |
| `/api/v1/ai-chat/ai/*` | `/api/v1/ai/*` | Router montado dos veces (la URL con `/ai-chat/ai/` no la llamaba nadie). |
| `/api/v1/advanced-config/rate-tables*` | `/api/v1/rate-cards*` | Escribe la misma tabla que `/rate-cards`. |
| `/api/v1/advanced-config/task-types*` | `/api/v1/issue-types/{project_id}` (por proyecto) | `task_types` no la lee ningún servicio. |
| `/api/v1/advanced-config/vacation-policies*` | Ausencias (`/absences/...`) | `vacation_policies` no la lee nadie. |
| `GET /api/v1/sd/change/rollout-plans`, `GET /api/v1/sd/changes/rollout-plans` | `GET /api/v1/sd/changes/{cr_id}/rollout-plans` | Alias de compatibilidad. |
| `GET /api/v1/sd/incidents/assign/stats` | `GET /api/v1/sd/assignment/stats` | Alias de compatibilidad. |
| `GET /api/v1/bi/gdpr/consent?user_id=` | `GET /api/v1/bi/gdpr/consent/{user_id}/history` | Alias de compatibilidad. |
| `PATCH /api/v1/bi/gdpr/dsr/{id}` | `PATCH /api/v1/bi/gdpr/dsr/{id}/resolve` | Alias de compatibilidad. |
| `GET /api/v1/bookings/gantt-leveling` | `GET /api/v1/planning/projects/{id}/leveling` (propuesta) y `POST .../leveling/apply` | La nivelación de la herramienta es la del planificador (tareas, CPM y calendario); esta proponía mover reservas y no la llamaba nadie (D-11). |

GRC: las rutas obsoletas mantienen sus guardas de capacidad y su auditoría; ocultarlas de OpenAPI no cambia quién
puede llamarlas.
