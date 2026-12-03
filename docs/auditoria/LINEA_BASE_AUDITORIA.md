# Línea base para la auditoría final (PENDIENTE 55)

Referencia única de lo medido en la auditoría del 22-11-2026 sobre el frontend y la documentación: mapa de páginas y rutas, código muerto, valores fijos y tabla de GRC frente al código. Es un punto de partida medido el 22-11-2026 (puede haber cambiado): la auditoría final lo vuelve a medir y lo sustituye. Lo que falta por hacer está en [`PENDIENTE.md`](PENDIENTE.md); las decisiones, en [`../DECISIONES.md`](../DECISIONES.md).

## 1. Mapa de páginas y rutas

### 1.1 Páginas A–E (informe 04)


Generado de `App.tsx` + `permisos/navegacion.ts` + `NAV_GROUPS` + métricas por fichero (117 rutas; 100 protegidas, todas declaradas; las 17 no declaradas son públicas o redirecciones). «catch vacíos» = errores tragados medidos. Las páginas montadas solo dentro de Configuración están en «Código muerto» (no lo son).

| Ruta | Página | Capacidad | En menú | Líneas | catch vacíos | Qué hace (cabecera del fichero) | Estado |
|---|---|---|---|---|---|---|---|
| /login | LoginPage | pública/sin declarar | no | 724 | 2 | Una respuesta de login (contraseña, SSO, passkey o empresa elegida): sesión, segundo factor o selector. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /reset-password | ResetPasswordPage | pública/sin declarar | no | 185 | 0 | Logo } | completa (métricas; detalle sin verificar salvo lote A–E) |
| /approvals/decide | AprobacionPorCorreoPage | pública/sin declarar | no | 70 | 0 | Aprobar o rechazar desde el enlace del correo, sin entrar (revisión 2026-11). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /403 | ForbiddenPage | (sesión) | no | 44 | 0 |  | completa (métricas; detalle sin verificar salvo lote A–E) |
| / | (redirección) | (sesión) | no |  | 0 |  | redirección |
| /work-dashboard | WorkDashboardPage | (sesión) | sí | 420 | 0 | 16-11-2026: cabecera con el nombre del menú (nav.work_dashboard); fecha con el | completa (métricas; detalle sin verificar salvo lote A–E) |
| /projects | ProjectsPage | proyectos.ver | sí | 1227 | 0 | Cambio de un campo de texto, select, textarea o DateInput. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /projects/:id | ProjectDetailPage | proyectos.ver | no | 534 | 0 | ProjectOut (app/schemas/projects.py), tal como lo tipa el slice de proyectos. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /projects-dashboard | ProjectsDashboardPage | proyectos.panel | sí | 234 | 2 | ProjectsDashboardPage — panel de proyectos (/projects-dashboard). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /tasks | TasksPage | (sesión) | sí | 1817 | 6 | TasksPage — tareas: tablero, lista y vistas del planificador. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /time | TimePage | (sesión) | sí | 66 | 0 | 16-11-2026: la cabecera de la página ("Tiempo", como el menú) va arriba y a | completa (métricas; detalle sin verificar salvo lote A–E) |
| /imputar | ImputarPage | (sesión) | no | 643 | 1 | Horas escritas a mano: «2,25», «2.25» o «2». Devuelve null si no es un número entre 0 y 24. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /resources | ResourcesPage | recursos.ver | sí | 603 | 0 | 16-11-2026: pasada de diseño. KPIs con KpiCard (antes cifra monoespaciada | completa (métricas; detalle sin verificar salvo lote A–E) |
| /alerts | AlertsPage | alertas.ver | sí | 202 | 0 | Summary cards } | completa (métricas; detalle sin verificar salvo lote A–E) |
| /exports | ExportsPage | exportar.ver | sí | 202 | 0 | Auditoría 2026-09: la etiqueta dice el formato que de verdad se descarga. } | completa (métricas; detalle sin verificar salvo lote A–E) |
| /reports | ReportsPage | colaboracion.ver | sí | 1233 | 6 | ReportsPage — informes (/reports): métricas, explorador, plantillas, | completa (métricas; detalle sin verificar salvo lote A–E) |
| /settings | SettingsPage | (sesión) | sí | 152 | 0 | Configuración: una sola entrada para toda la configuración del operador | completa (métricas; detalle sin verificar salvo lote A–E) |
| /settings/:seccion | SettingsPage | (sesión) | no | 152 | 0 | Configuración: una sola entrada para toda la configuración del operador | completa (métricas; detalle sin verificar salvo lote A–E) |
| /timesheets | TimesheetsPage | (sesión) | no | 498 | 0 | ── Modo edición inline ── | completa (métricas; detalle sin verificar salvo lote A–E) |
| /capacity | CapacityPage | recursos.ver | sí | 435 | 0 | CapacityPage — Planificador visual de recursos con drag-and-drop | completa (métricas; detalle sin verificar salvo lote A–E) |
| /profitability | ProfitabilityPage | finanzas.ver | sí | 388 | 0 | ProfitabilityPage — rentabilidad por proyecto (/profitability). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /pipeline | PipelinePage | finanzas.ver | sí | 719 | 0 | PipelinePage — embudo comercial (oportunidades por etapa). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /contracts | ContractsPage | finanzas.ver | sí | 599 | 0 | Color de datos → custom property que consumen las clases .ctr-*. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /risks | RisksPage | proyectos.gobierno | sí | 454 | 0 | RisksPage — registro y matriz de riesgos. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /skills | SkillsPage | colaboracion.ver | sí | 566 | 0 | SkillsPage — habilidades del equipo: matriz, perfiles, búsqueda de personas | completa (métricas; detalle sin verificar salvo lote A–E) |
| /absences | AbsencesPage | (sesión) | sí | 138 | 0 | Ausencias gobernadas por reglas (tarea #25, revisión 167). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /overtime | HorasExtraPage | (sesión) | sí | 63 | 0 | Horas extra (18-11-2026): petición previa o declaración posterior, | completa (métricas; detalle sin verificar salvo lote A–E) |
| /changes | ChangesPage | proyectos.gobierno | sí | 533 | 0 | Color dinámico (impacto/estado) como propiedad CSS que consume .chg-tone. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /deliverables | DeliverablesPage | proyectos.gobierno | sí | 343 | 0 | Estados del entregable; la etiqueta es deliverables.estado_<clave>. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /client-portal | ClientPortalPage | finanzas.ver | no | 1061 | 0 | ClientPortalPage – Internal PM view for managing the client portal: | huérfana (sin menú ni enlace) → ✅ arreglado 23-11-2026 |
| /support-dashboard | SupportDashboardPage | soporte.panel | sí | 34 | 0 | SupportDashboardPage — Panel de soporte (estado del soporte e ITSM). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /service-desk | ServiceDeskPage | sd.ver | sí | 291 | 1 | ServiceDeskPage — ITIL/ITSM completo | completa (config en /settings/sd) |
| /sd/workflow-designer | service-desk/WorkflowDesignerPage | sd.disenar_flujos | no | 1120 | 1 | WorkflowDesignerPage — diseñador visual de workflows para Service Desk. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /invoices | InvoicesPage | finanzas.ver | sí | 368 | 1 | InvoicesPage — Facturación: crear, gestionar y hacer seguimiento de facturas | completa (métricas; detalle sin verificar salvo lote A–E) |
| /portal | PortalClientePage | pública/sin declarar | no | 515 | 3 | PortalClientePage — Portal externo del cliente. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /portal/view/:token | PortalPublicViewPage | pública/sin declarar | no | 127 | 1 | Idioma de la vista pública (16-11-2026): la de un enlace no tiene sesión, | completa (métricas; detalle sin verificar salvo lote A–E) |
| /sprints | SprintsPage | proyectos.trabajo | sí | 666 | 0 | SprintsPage — Full Scrum sprint management | completa (métricas; detalle sin verificar salvo lote A–E) |
| /expenses | ExpensesPage | gastos.ver | sí | 773 | 0 | ExpensesPage — gestión completa de gastos con flujo de aprobación | completa (métricas; detalle sin verificar salvo lote A–E) |
| /revenue | RevenuePage | finanzas.ver | sí | 699 | 0 | RevenuePage — Reconocimiento de ingresos ASC 606 / IFRS 15 | completa (métricas; detalle sin verificar salvo lote A–E) |
| /risk-scores | RiskScoresPage | analitica.ver | sí | 484 | 2 | RiskScoresPage — Predicción de riesgo por proyecto | completa (métricas; detalle sin verificar salvo lote A–E) |
| /evm | EVMPage | analitica.ver | sí | 313 | 0 | EVMPage — Earned Value Management | completa (métricas; detalle sin verificar salvo lote A–E) |
| /portfolio | PortfolioPage | analitica.ver | sí | 480 | 0 | PortfolioPage — Gestión de carteras de proyectos | completa (métricas; detalle sin verificar salvo lote A–E) |
| /portfolio/intake | CarteraIntakePage | colaboracion.ver | sí | 244 | 0 | CarteraIntakePage — /portfolio/intake (rev. 173). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /demand | DemandaPage | (sesión) | sí | 253 | 0 | DemandaPage — /demand (22-11-2026): pantalla de trabajo del motor de flujos de | completa; botón «Configurar» (regla) → ✅ arreglado 23-11-2026 |
| /resources/planning | PlanificacionDeRecursosPage | equipo.ver | sí | 202 | 0 | PlanificacionDeRecursosPage — /resources/planning (rev. 173). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /git | GitPage | proyectos.gobierno | sí | 186 | 0 | GitPage — bidirectional Git integration dashboard | completa (métricas; detalle sin verificar salvo lote A–E) |
| /sprint-charts | SprintChartsPage | analitica.ver | sí | 244 | 0 | SprintChartsPage — Burnup chart + Velocity trend per project | completa (métricas; detalle sin verificar salvo lote A–E) |
| /esign | ESignPage | proyectos.gobierno | no | 403 | 0 | ESignPage — Electronic signature management dashboard | ROTA (crear firma) + huérfana → ✅ arreglado 23-11-2026 |
| /report-builder | ReportBuilderPage | analitica.ver | sí | 632 | 3 | ReportBuilderPage — No-code parametric report builder | completa (métricas; detalle sin verificar salvo lote A–E) |
| /nps | NPSPage | finanzas.ver | sí | 334 | 0 | NPSPage — Customer NPS & Health trend dashboard | completa (métricas; detalle sin verificar salvo lote A–E) |
| /automations | AutomationsPage | ia.ver | sí | 649 | 0 | AutomationsPage — reglas SI [disparador] [condición] ENTONCES [acciones]. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /scenarios | ScenariosPage | finanzas.ver | sí | 231 | 0 | ScenariosPage — Scenario planning / What-if capacity | completa (métricas; detalle sin verificar salvo lote A–E) |
| /budgets | BudgetsPage | finanzas.ver | sí | 283 | 0 | Presupuestos (revisión 2026-11): de proyecto (existente o previsto), de | completa (métricas; detalle sin verificar salvo lote A–E) |
| /nexus-agent | NexusAgentPage | ia.ver | sí | 424 | 1 | NexusAgentPage — el agente que ejecuta instrucciones en lenguaje natural. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /oracle | OraclePage | ia.ver | sí | 252 | 0 | OraclePage — NexusOracle: riesgos y anomalías detectados por reglas. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /meetings-ai | MeetingsAIPage | reuniones.usar | sí | 220 | 0 | MeetingsAIPage — Asistente de reuniones (rehecha el 19-11-2026). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /contracts-ai | ContractsAIPage | ia.ver | no | 405 | 0 | ContractsAIPage — H22 (Item H22 cerrado). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /settings/workflows | → /settings/project-workflows |  | no |  | 0 |  | redirección |
| /workflows | → /settings/project-workflows |  | no |  | 0 |  | redirección |
| /calendar | CalendarPage | colaboracion.ver | no | 226 | 4 | CalendarPage v23 — Vista calendario global unificada | parcial (errores tragados, sin carga/error) → ✅ arreglado 23-11-2026 |
| /wiki | WikiPage | colaboracion.ver | sí | 748 | 8 | 16-11-2026: pestañas Wiki / Etiquetas con Tabs bajo la cabecera (antes un | completa (métricas; detalle sin verificar salvo lote A–E) |
| /epics | EpicsPage | proyectos.trabajo | sí | 400 | 1 | epics_service.serialize_epic; progress solo llega en el roadmap (get_roadmap_data). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /search | SearchPage | colaboracion.ver | no | 298 | 0 | SearchPage v23 — Búsqueda unificada (NQL + Full-text) | huérfana (solo redirección /fts-search) → ✅ arreglado 23-11-2026 |
| /cumulative-flow | CumulativeFlowPage | analitica.ver | sí | 207 | 1 | epics_service.get_cfd_data: una fila por día con date y el recuento de cada estado. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /dependencies | DependenciesPage | proyectos.trabajo | sí | 400 | 2 | task_service.list_task_dependencies (sin nota: la tabla task_dependencies no la tiene). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /fts-search | → /search |  | no |  | 0 |  | redirección |
| /wiki-tags | → /wiki |  | no |  | 0 |  | redirección |
| /cmdb | CMDBPage | cmdb.ver | sí | 945 | 0 | Color de la etiqueta (dato): lo consume .cmdb-chip vía --cmdb-chip. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /agent-dashboard | AgentDashboardPage | cmdb.ver | sí | 176 | 0 | Filters } | parcial (sin estado de error) → ✅ arreglado 23-11-2026 |
| /kanban-advanced | → /tasks?view=kanban |  | no |  | 0 |  | redirección |
| /sprint-planning | SprintPlanningPage | ia.ver | sí | 329 | 2 | SprintPlanningPage — planes de sprint generados por IA, por proyecto. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /epic-gantt | EpicGanttPage | proyectos.trabajo | sí | 330 | 1 | epics_service.get_roadmap_data. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /mentions | → /inbox?tab=mentions |  | no |  | 0 |  | redirección |
| /semantic-engine | SemanticEnginePage | ia.asignacion | sí | 498 | 0 | SemanticEnginePage — asignación de tareas y tickets con IA. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /resource-forecast | ResourceForecastPage | recursos.prevision | sí | 339 | 0 | ResourceForecastPage — previsión de carga del equipo por semanas. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /resource-scheduler | ResourceSchedulerPage | recursos.prevision | sí | 796 | 0 | ResourceSchedulerPage — visual resource scheduler (Runn/Parallax-style) | completa (métricas; detalle sin verificar salvo lote A–E) |
| /milestone-billing | MilestoneBillingPage | finanzas.ver | sí | 401 | 0 | MilestoneBillingPage — Facturación por hito. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /approvals | ApprovalsPage | colaboracion.ver | sí | 1655 | 1 | Aprobaciones: bandeja (/approvals) y configuración de flujos (/settings/approval-workflows). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /documents | DocumentsPage | colaboracion.ver | sí | 1463 | 0 | DocumentsPage — Rediseño completo del hub de gestión documental | completa (métricas; detalle sin verificar salvo lote A–E) |
| /timer | TimerPage | (sesión) | no | 392 | 0 | Timer Page — Seguimiento de tiempo con cronómetro activo e historial | completa (métricas; detalle sin verificar salvo lote A–E) |
| /gantt | GanttPage | proyectos.trabajo | sí | 300 | 0 | GanttPage — delegated to GanttChart v2 component. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /data-explorer | DataExplorerPage | analitica.ver | sí | 42 | 0 | DataExplorerPage — Exploración interactiva de datos. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /ask-company | PreguntarALaEmpresaPage | colaboracion.ver | sí | 336 | 0 | Preguntar a la empresa — analítica conversacional con conector externo de analítica (retirado) (revisión 2026-11). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /lessons | LeccionesPage | proyectos.trabajo | sí | 193 | 0 | Lecciones aprendidas — la base de la mejora continua (revisión 2026-11). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /predictions | PredictionsPage | analitica.ver | sí | 49 | 0 | PredictionsPage — Inteligencia predictiva. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /data-platform | DataPlatformPage | datos.plataforma | sí | 172 | 8 | DataPlatformPage — Plataforma de datos: ETL, conectores, | parcial (errores tragados) → ✅ arreglado 23-11-2026 |
| /data-governance | DataGovernancePage | datos.plataforma | sí | 478 | 5 | DataGovernancePage — Gobernanza de datos. | parcial (borrado sin confirmar) → ✅ arreglado 23-11-2026 |
| /projects/:id/analytics | BIProjectDetailPage | analitica.ver | no | 408 | 5 |  | parcial (sin estado de error) → ✅ arreglado 23-11-2026 |
| /bi | → /executive |  | no |  | 0 |  | redirección |
| /bi/:section | (redirección) |  | no |  | 0 |  | redirección |
| /bi/project/:projectId | (redirección) |  | no |  | 0 |  | redirección |
| /subcontractors | SubcontractorsPage | proveedores.ver | sí | 1095 | 0 | SubcontractorsPage — subcontratistas, sus personas, asignaciones, horas y facturas. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /supplier-portal | proveedores/PortalDelProveedor | proveedores.portal | sí | 364 | 0 | Portal del proveedor (/supplier-portal, migración 191). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /internal-clients | internos/ClientesInternosPage | interno.gestionar | sí | 72 | 0 | Clientes internos (/internal-clients, capacidad interno.gestionar, 22-11-2026). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /mi-departamento | internos/MiDepartamentoPage | interno.portal | sí | 81 | 0 | Portal interno «Mi departamento» (/mi-departamento, capacidad interno.portal, 22-11-2026). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /finance-dashboard | FinanceDashboardPage | finanzas.ver | sí | 393 | 0 | Periodo: filtro bajo la cabecera, no en ella. } | completa (métricas; detalle sin verificar salvo lote A–E) |
| /team-dashboard | TeamDashboardPage | equipo.ver | sí | 239 | 2 | 16-11-2026: cabecera con el nombre del menú (nav.team_dashboard), KPIs con el | completa (métricas; detalle sin verificar salvo lote A–E) |
| /clients | ClientsPage | finanzas.ver | sí | 629 | 0 | Tamaño de página de la lista de clientes (#22: el backend pagina con page/page_size). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /alm | ALMPage | alm.ver | sí | 1657 | 0 | Entorno de una licencia → clave de su etiqueta ('all' no se enseña). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /alm/altas-y-bajas | ALMAltasBajasPage | equipo.ver | sí | 469 | 0 | Altas y bajas de licencias y equipos (licencias y hardware, fase 4). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /my-equipment | MisEquiposPage | (sesión) | sí | 310 | 0 | Mis equipos y licencias — autoservicio de cada persona (licencias y hardware, fase 4). | completa (métricas; detalle sin verificar salvo lote A–E) |
| /org-chart | OrgChartPage | recursos.ver | sí | 658 | 0 | OrgChartPage — Organigrama, posiciones y cadenas de aprobación | completa (métricas; detalle sin verificar salvo lote A–E) |
| /okrs | OKRsPage | recursos.ver | sí | 507 | 0 | OKRsPage — Objectives & Key Results | completa (métricas; detalle sin verificar salvo lote A–E) |
| /performance-reviews | PerformanceReviewsPage | recursos.ver | sí | 2131 | 4 | PerformanceReviewsPage — Evaluaciones de rendimiento 360° | completa (métricas; detalle sin verificar salvo lote A–E) |
| /training | TrainingPage | colaboracion.ver | sí | 326 | 0 | TrainingPage — Formación y Certificaciones | completa (métricas; detalle sin verificar salvo lote A–E) |
| /executive | BIPage | analitica.ver | sí | 171 | 0 |  | parcial (sin estado de error) → ✅ arreglado 23-11-2026 |
| /inbox | InboxPage | (sesión) | sí | 83 | 0 | InboxPage — Bandeja unificada de Notificaciones, Menciones y Aprobaciones. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /notifications | → /inbox?tab=notifications |  | no |  | 0 |  | redirección |
| /raci | RACIPage | proyectos.trabajo | sí | 335 | 0 | RACIPage — Matriz de responsabilidades por proyecto (R/A/C/I) | completa (métricas; detalle sin verificar salvo lote A–E) |
| /changelog | ChangelogPage | proyectos.trabajo | sí | 350 | 0 | ChangelogPage — Release notes y changelog por proyecto | completa (métricas; detalle sin verificar salvo lote A–E) |
| /uat | UATPage | proyectos.trabajo | sí | 419 | 0 | UATPage — Gestión de casos UAT (User Acceptance Testing) | completa (métricas; detalle sin verificar salvo lote A–E) |
| /intake/:token | IntakeFormPage | pública/sin declarar | no | 170 | 0 | IntakeFormPage — Public-facing form, no auth required. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /bpm | BPMPage | recursos.prevision | sí | 763 | 2 | Diagrama en blanco con sus tres nodos de ejemplo en el idioma de la interfaz. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /chat | ChatPage | colaboracion.ver | no | 2013 | 4 | ChatPage — Teams-like internal chat for Contecflow PSA. | completa (métricas; detalle sin verificar salvo lote A–E) |
| /chat/admin | → /settings/chat-admin | org.administrar | no |  | 0 |  | redirección |
| /chat/call/:callId | CallPage | colaboracion.ver | no | 605 | 11 | CallPage — vista de videollamada (Mockup §6.2). | completa; fallo seguridad (token por URL) → ✅ arreglado 23-11-2026 |
| * | NotFoundPage | pública/sin declarar | no | 41 | 0 |  | completa (métricas; detalle sin verificar salvo lote A–E) |

### 1.2 Páginas F–Z y subcarpetas (informe 04b)


`Ruta / dónde se monta`: ruta de `App.tsx`, sección de `settings/catalogoDeAjustes.tsx` o componente padre. `Endpoints`: servicios de `services/api` o llamadas directas `api.*`, con un máximo de 4. `Estado`: «completa» significa que no se encontró nada roto ni a medias en lo revisado. Las referencias (A1, M3…) son las de este documento.

| Fichero | Ruta / dónde se monta | Qué hace | Endpoints (servicios) | Estado |
|---|---|---|---|---|
| `FinanceDashboardPage.tsx` | /finance-dashboard | Panel financiero: rentabilidad, cartera de clientes, pipeline, facturas, tipos de cambio y costes del periodo. | profitabilityApi, invoicesApi, currencyApi, userCostsApi | completa |
| `ForbiddenPage.tsx` | /403 | Pantalla 403 (sin permiso). | — | completa |
| `GanttPage.tsx` | /gantt | GanttPage — delegated to GanttChart v2 component. | projectsApi, tasksApi, taskDependenciesApi, aiCopilotApi | errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `GitPage.tsx` | /git | GitPage — bidirectional Git integration dashboard | gitApi | enlaces con recarga (M6) → ✅ arreglado 23-11-2026 |
| `GovernancePage.tsx` | /settings/ai-governance | Gobernanza de IA: módulos (encender/apagar), uso por módulo y auditoría. | governanceApi, aiProvidersApi | completa |
| `GrcPage.tsx` | /settings/grc | GrcPage — Governance, Risk & Compliance (backbone de seguridad) | grcApi, approvalsApi, governanceApi, usersApi | enlace con recarga (M6); `grc.los` vacío en zh (B1) → ✅ arreglado 23-11-2026 |
| `HorasExtraPage.tsx` | /overtime | Horas extra (18-11-2026): petición previa o declaración posterior, | — | completa |
| `ImportPage.tsx` | /settings/import | ImportPage — Importación masiva de datos desde CSV/Excel | importApi | errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `ImputarPage.tsx` | /imputar | Imputación de horas del día/semana, con temporizador y sugerencias de IA. | projectsApi, tasksApi, imputationsApi, aiCopilotApi | errores crudos (M2); `['projects']` (M5) → ✅ arreglado 23-11-2026 |
| `InboxPage.tsx` | /inbox | InboxPage — Bandeja unificada de Notificaciones, Menciones y Aprobaciones. | — | completa |
| `IntakeFormPage.tsx` | /intake/:token | IntakeFormPage — Public-facing form, no auth required. | GET /forms/public/${token}, POST /forms/public/${token}/submit | parcial: falla sin correo (M3) → ✅ arreglado 23-11-2026 |
| `InvoicesPage.tsx` | /invoices | InvoicesPage — Facturación: crear, gestionar y hacer seguimiento de facturas | accountingApi, invoicesApi, projectsApi, clientsApi | `_PALETTE` sin uso (código muerto); `['projects']` (M5) → ✅ arreglado 23-11-2026 |
| `IssueTypesPage.tsx` | /settings/issue-types | Tipos de incidencia por proyecto y sus campos personalizados. | issueTypesApi, projectsApi, customFieldsApi | completa |
| `JiraIntegrationPage.tsx` | /settings/jira | Conexión con Jira: credenciales, importación y secreto del webhook. | jiraApi | autocompletado de contraseña en el token (B3) → ✅ arreglado 23-11-2026 |
| `LeccionesPage.tsx` | /lessons | Lecciones aprendidas — la base de la mejora continua (revisión 2026-11). | leccionesApi | completa |
| `LoginPage.tsx` | /login | Inicio de sesión: contraseña, SSO, passkey, segundo factor y selector de empresa. | authApi | completa |
| `M365Page.tsx` | /settings/m365 | M365Page — integración con Microsoft 365: calendario (leer eventos, llevar | — | completa (sección de Ajustes) |
| `MFAPage.tsx` | /settings/mfa | MFAPage — Configuración de autenticación en dos pasos (TOTP) | mfaApi | completa |
| `MeetingsAIPage.tsx` | /meetings-ai | MeetingsAIPage — Asistente de reuniones (rehecha el 19-11-2026). | reunionesApi | completa |
| `MentionsPage.tsx` | dentro de InboxPage.tsx | Pestaña «Menciones» de la bandeja: menciones recibidas, marcar leídas y responder. | mentionsApi | completa |
| `MilestoneBillingPage.tsx` | /milestone-billing | MilestoneBillingPage — Facturación por hito. | milestonesApi, projectsApi | mensaje del servidor sin traducir (M2) → ✅ arreglado 23-11-2026 |
| `MisEquiposPage.tsx` | /my-equipment | Mis equipos y licencias — autoservicio de cada persona (licencias y hardware, fase 4). | almIntegracionApi | etiqueta `almint.urgencia` sin traducir (B2) → ✅ arreglado 23-11-2026 |
| `NPSPage.tsx` | /nps | NPSPage — Customer NPS & Health trend dashboard | npsApi, clientsApi | recalcular salud sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `NexusAgentPage.tsx` | /nexus-agent | NexusAgentPage — el agente que ejecuta instrucciones en lenguaje natural. | aiProvidersApi, nexusAgentApi | completa |
| `NotFoundPage.tsx` | * | Pantalla 404. | — | completa; TODO de tipado (ya en B9) → ✅ cerrado 23-11-2026 |
| `NotificationsPage.tsx` | dentro de InboxPage.tsx | NotificationsPage — Bandeja de entrada de notificaciones | alertsApi, avisosApi, GET /enterprise/notifications, POST /enterprise/notifications/${id}/read | marcar leído sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `OKRsPage.tsx` | /okrs | OKRsPage — Objectives & Key Results | okrsApi, usersApi, projectsApi, settingsApi | completa |
| `OraclePage.tsx` | /oracle | OraclePage — NexusOracle: riesgos y anomalías detectados por reglas. | oracleApi | completa |
| `OrgChartPage.tsx` | /org-chart | OrgChartPage — Organigrama, posiciones y cadenas de aprobación | settingsApi, usersApi | completa |
| `OrganizationsPage.tsx` | /settings/organizations | OrganizationsPage — Gestión multi-tenant de organizaciones | organizationsApi, usersApi | completa |
| `PerformanceReviewsPage.tsx` | /performance-reviews | PerformanceReviewsPage — Evaluaciones de rendimiento 360° | performanceApi, usersApi | completa |
| `PipelinePage.tsx` | /pipeline | PipelinePage — embudo comercial (oportunidades por etapa). | pipelineApi | solo tablero, sin lista (M9) → ✅ arreglado 23-11-2026 |
| `PlanificacionDeRecursosPage.tsx` | /resources/planning | Planificación de recursos: asignaciones por persona y proyecto. | projectsApi, skillsApi, usersApi, recursosApi | completa |
| `PoliticasPage.tsx` | /settings/policies | Políticas y reglas (tarea #26): el motor común de gastos, ausencias y lo que | politicasApi | completa |
| `PortalClientePage.tsx` | /portal | PortalClientePage — Portal externo del cliente. | GET /portal/branding, GET /portal/surveys, GET /portal/dashboard, GET /sd/tickets/client/my | completa |
| `PortalPublicViewPage.tsx` | /portal/view/:token | Vista pública del estado de un proyecto por enlace con token (sin sesión). | GET /portal/view/${token} | completa; TODO de tipado (ya en B9) → ✅ cerrado 23-11-2026 |
| `PortfolioPage.tsx` | /portfolio | PortfolioPage — Gestión de carteras de proyectos | projectsApi, portfolioApi | completa |
| `PredictionsPage.tsx` | /predictions | PredictionsPage — Inteligencia predictiva. | — | completa |
| `PreguntarALaEmpresaPage.tsx` | /ask-company | Preguntar a la empresa — analítica conversacional con conector externo de analítica (retirado) (revisión 2026-11). | conectoresApi | completa |
| `ProfitabilityPage.tsx` | /profitability | ProfitabilityPage — rentabilidad por proyecto (/profitability). | profitabilityApi | completa |
| `ProjectDetailPage.tsx` | /projects/:id | Ficha de proyecto con pestañas (resumen, Gantt, sprints, hitos, RACI, UAT, riesgos). | projectsApi, plantillasApi | completa |
| `ProjectPermissionsPage.tsx` | /settings/project-permissions | ProjectPermissionsPage — permisos de acceso por proyecto (/project-permissions). | permissionsApi, projectsApi, usersApi | colisión `['users']` (M5) → ✅ arreglado 23-11-2026 |
| `ProjectTemplatesPage.tsx` | /settings/project-templates | Plantillas de proyecto: crear, editar e instanciar. | templatesApi | errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `ProjectsDashboardPage.tsx` | /projects-dashboard | ProjectsDashboardPage — panel de proyectos (/projects-dashboard). | dashboardApi, analyticsApi, risksApi | completa |
| `ProjectsPage.tsx` | /projects | Lista y tablero de proyectos: alta, edición, miembros, fases y solicitudes. | projectsApi, settingsApi, usersApi, portalApi | completa |
| `PublicFormsPage.tsx` | /settings/public-forms | PublicFormsPage — Manage public ticket intake forms | projectsApi, formsApi | completa |
| `RACIPage.tsx` | /raci | RACIPage — Matriz de responsabilidades por proyecto (R/A/C/I) | projectsApi, usersApi, PUT /projects/${projectId}/raci, GET /projects/${selectedProject}/raci | completa |
| `RateCardsPage.tsx` | /settings/rates | RateCardsPage — tablas de tarifas por rol, departamento o cliente (/rate-cards). | rateCardsApi | completa |
| `ReportBuilderPage.tsx` | /report-builder | ReportBuilderPage — No-code parametric report builder | reportBuilderApi | borrado sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `ReportsPage.tsx` | /reports | ReportsPage — informes (/reports): métricas, explorador, plantillas, | analyticsApi, scheduledReportsApi, GET /users/me/preferences, PATCH /users/me/preferences | completa |
| `ResetPasswordPage.tsx` | /reset-password | Restablecer contraseña con el token del correo (pública). | authApi | mensaje del servidor sin traducir (M2) → ✅ arreglado 23-11-2026 |
| `ResourceForecastPage.tsx` | /resource-forecast | ResourceForecastPage — previsión de carga del equipo por semanas. | forecastApi | completa |
| `ResourceSchedulerPage.tsx` | /resource-scheduler | ResourceSchedulerPage — visual resource scheduler (Runn/Parallax-style) | projectsApi, GET /resource-forecast/weeks, GET /bookings, POST /bookings | Retroceso borra la reserva al escribir (M8); errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `ResourcesPage.tsx` | /resources | Recursos: cuadrícula/lista de personas, carga, habilidades y edición. | burnoutRiskApi, settingsApi, usersApi, skillsApi | completa |
| `RevenuePage.tsx` | /revenue | RevenuePage — Reconocimiento de ingresos ASC 606 / IFRS 15 | revenueRecognitionApi, projectsApi | completa |
| `RiskScoresPage.tsx` | /risk-scores | RiskScoresPage — Predicción de riesgo por proyecto | predictionsApi, GET /risk-scores, GET /risk-scores/${selected}, GET /risk-scores?refresh=true | completa |
| `RisksPage.tsx` | /risks | RisksPage — registro y matriz de riesgos. | usersApi, risksApi, projectsApi | completa |
| `SLACalendarsPage.tsx` | /settings/sla-calendars | SLACalendarsPage — calendarios laborables y festivos para el cómputo de SLA. | slaCalendarsApi | completa |
| `ScenariosPage.tsx` | /scenarios | ScenariosPage — Scenario planning / What-if capacity | scenariosApi | completa |
| `SearchPage.tsx` | /search | SearchPage v23 — Búsqueda unificada (NQL + Full-text) | conectoresApi, projectsApi, tasksApi, clientsApi | completa |
| `SemanticEnginePage.tsx` | /semantic-engine | SemanticEnginePage — asignación de tareas y tickets con IA. | semanticApi, usersApi | completa |
| `ServiceDeskPage.tsx` | /service-desk | ServiceDeskPage — ITIL/ITSM completo | sdApprovalsApi | completa |
| `SettingsPage.tsx` | /settings, /settings/:seccion | Configuración: una sola entrada para toda la configuración del operador | — | completa |
| `SettingsPageSections.tsx` | secciones de /settings (general, users, roles, offices, depts, areas, numbering, custom-fields, alert-config, metrics, esign, session…) | Secciones de Configuración: usuarios, roles, sedes, departamentos, áreas, numeración, campos, alertas, métricas, firma y sesión. | settingsApi, usersApi, advancedConfigApi, organizationsApi | ROTA «Activar usuario» (A1); borrados sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `SkillsPage.tsx` | /skills | SkillsPage — habilidades del equipo: matriz, perfiles, búsqueda de personas | skillsApi, usersApi | completa |
| `SprintChartsPage.tsx` | /sprint-charts | SprintChartsPage — Burnup chart + Velocity trend per project | projectsApi, projectSprintsApi | completa |
| `SprintPlanningPage.tsx` | /sprint-planning | SprintPlanningPage — planes de sprint generados por IA, por proyecto. | tasksApi, semanticApi, sprintsApi, sprintPlansApi | errores crudos (M2); `['projects']` (M5) → ✅ arreglado 23-11-2026 |
| `SprintsPage.tsx` | /sprints | SprintsPage — Full Scrum sprint management | projectSprintsApi, projectsApi, tasksApi | completa |
| `SubcontractorsPage.tsx` | /subcontractors | SubcontractorsPage — subcontratistas, sus personas, asignaciones, horas y facturas. | skillsApi, enterpriseSubsApi, projectsApi, subcontractorsApi | completa |
| `SupportDashboardPage.tsx` | /support-dashboard | SupportDashboardPage — Panel de soporte (estado del soporte e ITSM). | — | completa |
| `TasksPage.tsx` | /tasks | TasksPage — tareas: tablero, lista y vistas del planificador. | tasksApi, projectWorkflowsApi, usersApi, issueTypesApi | errores crudos (M2); `['projects']` (M5) → ✅ arreglado 23-11-2026 |
| `TeamDashboardPage.tsx` | /team-dashboard | Panel del equipo: KPIs de carga, horas y tareas del equipo. | usersApi, analyticsApi, okrsApi, performanceApi | completa |
| `TimePage.tsx` | /time | Contenedor «Tiempo» con pestañas Imputar / Temporizador / Partes. | — | completa |
| `TimerPage.tsx` | /timer | Timer Page — Seguimiento de tiempo con cronómetro activo e historial | projectsApi, tasksApi, imputationsApi | errores crudos (M2); historial truncado (B4) → ✅ arreglado 23-11-2026 |
| `TimesheetsPage.tsx` | /timesheets | Partes de horas: los míos, pendientes de aprobar y del equipo; edición en línea. | timesheetsApi, imputationsApi | completa |
| `TrainingPage.tsx` | /training | TrainingPage — Formación y Certificaciones | trainingApi, usersApi | borrados sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `UATPage.tsx` | /uat | UATPage — Gestión de casos UAT (User Acceptance Testing) | projectsApi, tasksApi, uatApi | completa |
| `UserCostsPage.tsx` | /settings/user-costs | UserCostsPage — admin/HR view to manage employer cost calculations. | userCostsApi, usersApi | completa |
| `WebhookLogPage.tsx` | /settings/webhook-log | WebhookLogPage — Log de eventos webhook salientes | enterpriseApi | completa |
| `WikiPage.tsx` | /wiki | Wiki por espacios: páginas en bloques, edición colaborativa, versiones, etiquetas y mejora con IA. | wikiApi, projectsApi, POST /ai/chat | prompt de IA en castellano fijo (M7) → ✅ arreglado 23-11-2026 |
| `WorkDashboardPage.tsx` | /work-dashboard | «Mi trabajo»: tareas abiertas, horas de la semana, aprobaciones y métricas personales. | tasksApi, analyticsApi, approvalsApi, expensesApi | completa |
| `WorkflowsPage.tsx` | /settings/project-workflows | WorkflowsPage — flujos de estado de las tareas de cada proyecto. | projectWorkflowsApi, projectsApi | completa |
| `alm/ActasTab.tsx` | dentro de ALMPage.tsx | Actas de entrega y devolución (fase 1): las pendientes de firma y el resto, con PDF y fotos. */ | almApi | completa |
| `alm/AsignacionesTab.tsx` | dentro de ALMPage.tsx | Asignaciones y préstamos (licencias y hardware, fase 1): quién tiene qué ahora | almApi | completa |
| `alm/ConciliacionTab.tsx` | dentro de ALMPage.tsx | Conciliación contrato ↔ factura de proveedor ↔ gasto (fase 3). | almExtApi, vendorsApi, almApi | módulo i18n `gastos` inexistente (B2) → ✅ arreglado 23-11-2026 |
| `alm/CostesTab.tsx` | dentro de ALMPage.tsx | Costes de licencias y equipos (fase 3): coste por titular y día del periodo, | almApi | completa |
| `alm/RenovacionesTab.tsx` | dentro de ALMPage.tsx | Renovaciones (fase 3): contratos y licencias que renuevan, con la fecha | almApi | completa |
| `alm/uso/AjustePanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Ajuste de nivel: propuestas de bajar de licencia con su ahorro y las reglas que las generan. */ | licensesApi, almUsoApi | completa |
| `alm/uso/CumplimientoPanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Cumplimiento real: derechos frente a consumo por licencia, con exportación para la auditoría del fabricante. * | almUsoApi | completa |
| `alm/uso/FuentesPanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Conexiones de fuentes de uso: credenciales, prueba, sincronización, registro y mapeo de productos. */ | almUsoApi, licensesApi | configuración dentro del módulo (A4) → ✅ arreglado 23-11-2026 |
| `alm/uso/NoControladoPanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Software no controlado: candidatos vistos en gastos, accesos SSO o inventario que no están en ALM. */ | almUsoApi | completa |
| `alm/uso/RecuperacionPanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Recuperación de licencias sin uso: procesos en curso, decisiones y simulador de la política actual. */ | almUsoApi | completa |
| `alm/uso/UsoPanel.tsx` | dentro de alm/uso/UsoRealTab.tsx | Uso real: KPIs, uso por licencia (con el detalle de cada asignación) y uso de los equipos. */ | almUsoApi | completa |
| `alm/uso/UsoRealTab.tsx` | dentro de ALMPage.tsx | Licencias y hardware — fase 2: uso real (16-11-2026). | almUsoApi | pestaña «Fuentes» de configuración (A4) → ✅ arreglado 23-11-2026 |
| `alm/uso/comun.tsx` | dentro de alm/uso/* | Piezas comunes de las pantallas de uso real de licencias (fase 2, 16-11-2026): | — | completa |
| `bpm/BpmRunPanel.tsx` | dentro de BPMPage.tsx, InboxPage.tsx | Ejecución de procesos BPMN: bandeja de pasos humanos e instancias. | bpmnInstancesApi | completa |
| `bpm/BpmVersionsModal.tsx` | dentro de BPMPage.tsx | Versiones de un proceso BPM: cuál se ejecuta, publicar otra y abrirla. | bpmnProcessesApi | completa |
| `bpm/catalogo/estructura.ts` | dentro de bpm/catalogo/index.ts | Estructura del catálogo de procesos BPM: lo que NO depende del idioma (ids, | — | completa |
| `bpm/catalogo/estructuraLineal.ts` | dentro de bpm/catalogo/index.ts | Procesos del catálogo que son una cadena lineal de pasos (los que el backend | — | completa |
| `bpm/catalogo/index.ts` | dentro de BPMPage.tsx (catálogo de procesos) | Catálogo de procesos BPM del sistema. Estructura (ids, orden, SLA numérico, | — | completa |
| `bpm/catalogo/textos/en.ts` | dentro de bpm/catalogo/index.ts | BPM process catalogue texts — en. Same shape as es.ts (see ../tipos.ts). | — | completa |
| `bpm/catalogo/textos/es.ts` | dentro de bpm/catalogo/index.ts | Textos del catálogo de procesos BPM — es. Misma forma que es.ts (ver tipos.ts). | — | completa |
| `bpm/catalogo/textos/zh.ts` | dentro de bpm/catalogo/index.ts | BPM 流程目录文本 — zh。结构与 es.ts 相同（见 ../tipos.ts）。 | — | completa |
| `bpm/catalogo/textosLineales/en.ts` | dentro de bpm/catalogo/index.ts | Textos de los procesos lineales del catálogo BPM — en. Misma forma en los tres | — | completa |
| `bpm/catalogo/textosLineales/es.ts` | dentro de bpm/catalogo/index.ts | Textos de los procesos lineales del catálogo BPM — es. Misma forma en los tres | — | completa |
| `bpm/catalogo/textosLineales/zh.ts` | dentro de bpm/catalogo/index.ts | Textos de los procesos lineales del catálogo BPM — zh. Misma forma en los tres | — | completa |
| `bpm/catalogo/tipos.ts` | dentro de bpm/catalogo/* | Tipos del catálogo de procesos BPM (estructura sin idioma + textos por idioma). | — | completa |
| `bpm/generadorBpmn.ts` | dentro de bpm/catalogo/index.ts, BPMPage.tsx | Generador de XML BPMN (layout por columnas/filas). Sin textos: los nombres llegan ya traducidos. | — | completa |
| `bpm/textos.ts` | dentro de bpm/BpmRunPanel.tsx, bpm/BpmVersionsModal.tsx | Textos de BPM construidos con códigos del backend (`app/services/bpmn_engine.py`). | — | completa |
| `clients/CamposInternos.tsx` | dentro de ClientsPage.tsx | Ficha del cliente (22-11-2026, clientes internos): campo «Tipo» y, si es | — | completa |
| `clients/ClientsPageTabs.tsx` | dentro de ClientsPage.tsx | Pestañas de la ficha de cliente: proyectos, contactos, licencias, contratos, portal (config, UAT, solicitudes, mensajes, documentos), facturas. | clientExtApi, clientsApi, licensesApi, contractsApi | fuga de WebSocket (A2); `test_environment` sin sanear (A3); desvincular sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `clients/ModalEditarContacto.tsx` | dentro de clients/ClientsPageTabs.tsx, ClientsPage.tsx | Edición de un contacto (persona) del cliente. La abren la pestaña Contactos | clientExtApi | completa |
| `clients/PortalUsersTab.tsx` | dentro de clients/ClientsPageTabs.tsx | Usuarios del portal de un cliente: alta con contraseña, permisos, activar/pausar, cambiar contraseña. | portalClientsApi, clientsApi | contraseña del cliente en claro y al portapapeles (M10) → ✅ arreglado 23-11-2026 |
| `clients/SelectorContactoPrincipal.tsx` | dentro de ClientsPage.tsx | Sección «Contacto principal» del alta/edición de cliente. El contacto es una | — | completa |
| `clients/contactosCliente.ts` | dentro de clients/ClientsPageTabs.tsx, clients/ModalEditarContacto.tsx | Piezas comunes de los contactos (personas) de un cliente: la ficha, la | — | completa |
| `internos/BeneficiosDeProyecto.tsx` | dentro de internos/ClientesInternosPage.tsx, internos/SeccionesDelPortal.tsx | Clientes internos (22-11-2026): caso de negocio y beneficios de un proyecto | clientesInternosApi, projectsApi | completa |
| `internos/ClientesInternosPage.tsx` | /internal-clients | Clientes internos (`/internal-clients`, capacidad `interno.gestionar`, 22-11-2026). | clientesInternosApi | completa |
| `internos/ConfigClientesInternos.tsx` | /settings/clientes-internos | Configuración → Finanzas → Clientes internos (22-11-2026, capacidad `interno.cargos`). | clientsApi, clientesInternosApi, settingsApi | moneda `EUR` fija (hardcode) → ✅ arreglado 23-11-2026 |
| `internos/CuadroDeDireccion.tsx` | dentro de internos/ClientesInternosPage.tsx | Clientes internos (22-11-2026): cuadro de dirección (`GET /internal-clients/overview?year=`). | clientesInternosApi | completa |
| `internos/FichaDeUnidad.tsx` | dentro de internos/ClientesInternosPage.tsx, internos/SeccionesDelPortal.tsx | Clientes internos (22-11-2026): ficha de gestión de una unidad interna. | clientesInternosApi | completa |
| `internos/MiDepartamentoPage.tsx` | /mi-departamento | Portal interno «Mi departamento» (`/mi-departamento`, capacidad `interno.portal`, 22-11-2026). | portalInternoApi | completa |
| `internos/PestanaCargos.tsx` | dentro de internos/ClientesInternosPage.tsx | Clientes internos (22-11-2026): cargos internos (chargeback/showback). | clientesInternosApi | completa |
| `internos/SeccionesDelPortal.tsx` | dentro de internos/MiDepartamentoPage.tsx | Portal interno (`/mi-departamento`, 22-11-2026): secciones de una unidad. | portalInternoApi | completa |
| `internos/comunes.tsx` | dentro de internos/* | Clientes internos (22-11-2026): piezas de pantalla compartidas por la | clientesInternosApi | completa |
| `internos/logica.ts` | dentro de internos/* | Clientes internos (22-11-2026): lógica pura compartida por la gestión | — | completa |
| `portal-client/CampanaDelPortal.tsx` | dentro de portal-client/PortalNotificaciones.tsx, portal-client/PortalSupportDesk.tsx | CampanaDelPortal — campana de avisos de la cabecera del portal de clientes. | portalAvisosApi, GET /portal/collaboration/notifications/unread-count, GET /portal/collaboration/notifications, POST /portal/collaboration/notifications/${id}/read | completa |
| `portal-client/PortalAIChatWidget.tsx` | dentro de PortalClientePage.tsx | PortalAIChatWidget — Item I26 (UI del Client Portal AI Chat). | GET /portal/ai-chat/${sessionId}/messages, POST /portal/ai-chat, POST /portal/ai-chat/messages/${id}/feedback | completa |
| `portal-client/PortalAdvancedSections.tsx` | dentro de PortalClientePage.tsx | PortalAdvancedSections — todas las páginas internas del portal cliente | GET /portal/uat, POST /portal/uat/${sessionId}/submit-result, POST /portal/uat/${selected?.id}/issues, GET /portal/demand/types | `test_environment` sin sanear en el portal externo (A3) → ✅ arreglado 23-11-2026 |
| `portal-client/PortalAsistenteYChat.tsx` | dentro de portal-client/PortalSupportDesk.tsx | PortalAsistenteYChat — en el portal de clientes (mejoras de mercado 16-11-2026): | POST /sd/portal-assistant/intent, POST /sd/portal-assistant/actions/${accion.id}/confirm, POST /sd/portal-assistant/actions/${accion.id}/cancel, POST /sd/channels/livechat | completa |
| `portal-client/PortalDashboard.tsx` | dentro de PortalClientePage.tsx | PortalDashboard – pizarra del cliente totalmente rediseñada. | GET /portal/dashboard, GET /portal/project, GET /portal/invoices, GET /sd/tickets/client/my | completa |
| `portal-client/PortalDemandas.tsx` | dentro de portal-client/PortalAdvancedSections.tsx | PortalDemandas — «Demandas» del portal de clientes (22-11-2026). | POST /portal/demand/requests, PATCH /portal/demand/requests/${d.id}, GET /portal/demand/requests/${id}, POST /portal/demand/requests/${id}/submit | completa |
| `portal-client/PortalKbArticulo.tsx` | dentro de portal-client/PortalAdvancedSections.tsx, portal-client/PortalSupportDesk.tsx | Lectura de un artículo de la base de conocimiento en el portal (revisión 2026-11). | GET /sd/kb/${id}, POST /sd/kb/${id}/helpful | voto sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `portal-client/PortalNotificaciones.tsx` | dentro de PortalClientePage.tsx | PortalNotificaciones — todos los avisos del cliente («Ver todas» de la | portalAvisosApi | completa |
| `portal-client/PortalQuickCreateMenu.tsx` | dentro de portal-client/PortalUI.tsx | PortalQuickCreateMenu — réplica del QuickCreateMenu del backoffice. | — | completa |
| `portal-client/PortalSupportDesk.tsx` | dentro de PortalClientePage.tsx | PortalSupportDesk — service desk del cliente con el lenguaje del backoffice. | GET /sd/tickets/client/my, GET /sd/catalog, GET /sd/kb, GET /sd/announcements | completa |
| `portal-client/PortalSurveys.tsx` | dentro de PortalClientePage.tsx | PortalSurveys — encuestas de satisfacción del portal cliente. | GET /portal/surveys, POST /portal/surveys/${id}/respond | completa |
| `portal-client/PortalUI.tsx` | dentro de portal-client/* | Kit visual del portal: shell, navegación, tarjetas, KPIs, botones, campos, modales y gráficos. | — | completa |
| `portal-client/TraduccionAutomatica.tsx` | dentro de portal-client/PortalAdvancedSections.tsx, portal-client/PortalDashboard.tsx | Marca «Traducido automáticamente» del portal de clientes (16-11-2026). | — | completa |
| `portal-client/portalClientContext.tsx` | dentro de PortalClientePage y todo portal-client/* | Contexto del portal: sesión por cookie, cliente API, idioma, textos, login y aviso de inactividad. | GET /portal/branding, GET /portal/auth/me, POST /portal/auth/login, POST /portal/auth/logout | completa |
| `portal-client/usePortalEnVivo.ts` | dentro de portal-client/PortalAsistenteYChat.tsx, PortalClientePage.tsx | usePortalEnVivo — el WebSocket del portal (`/ws/portal-notifications`), | GET /ws/portal-ticket | completa |
| `profitability/EvolucionDelMargen.tsx` | dentro de ProfitabilityPage.tsx | EvolucionDelMargen — ingreso, coste y margen por tramo en Rentabilidad | — | completa |
| `proveedores/AltaDeProveedor.tsx` | dentro de proveedores/ClasificacionModal.tsx, proveedores/FormulariosDeContrato.tsx | Alta de proveedor con elección de tipo (19-11-2026, migración 189). | proveedoresApi, subcontractorsApi | completa |
| `proveedores/ClasificacionModal.tsx` | dentro de proveedores/PestanaResumen.tsx | Editar la clasificación de un proveedor (19-11-2026): tipo, modos, responsable | vendorsApi, proveedoresApi | completa |
| `proveedores/ConfigProveedores.tsx` | /settings/proveedores | Configuración → Finanzas → Proveedores (19-11-2026, migración 189). | proveedoresApi, settingsApi | completa |
| `proveedores/ContactosDelPortal.tsx` | dentro de proveedores/PestanaCumplimiento.tsx | Ficha del proveedor → Cumplimiento → Portal del proveedor (migración 191). | proveedoresApi | completa |
| `proveedores/FormulariosDeContrato.tsx` | dentro de proveedores/ConfigProveedores.tsx, proveedores/PestanaContratos.tsx | Contratos y líneas de precio de proveedor (19-11-2026). Los usan la ficha | proveedoresApi | quitar línea de precio sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `proveedores/PestanaConsumo.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Consumo y facturación (19-11-2026), la parte nueva: | proveedoresApi | completa |
| `proveedores/PestanaContratos.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Contratos y precios (19-11-2026). | proveedoresApi | completa |
| `proveedores/PestanaCumplimiento.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Cumplimiento (GRC de terceros, 19-11-2026). | proveedoresApi, enterpriseSubsApi | completa |
| `proveedores/PestanaPaquetes.tsx` | dentro de proveedores/PestanaServicios.tsx, proveedores/PortalDelProveedor.tsx | Ficha del proveedor → Paquetes de trabajo (outsourcing, 19-11-2026). | proveedoresApi, projectsApi, milestonesApi, deliverablesApi | completa |
| `proveedores/PestanaRendimiento.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Rendimiento (19-11-2026): cuadro de mando del periodo. | proveedoresApi | completa |
| `proveedores/PestanaResumen.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Resumen (19-11-2026): perfil, contadores, cumplimiento, | proveedoresApi | completa |
| `proveedores/PestanaServicios.tsx` | dentro de SubcontractorsPage.tsx | Ficha del proveedor → Servicios gestionados (19-11-2026). | proveedoresApi, sdGroupsApi | completa |
| `proveedores/PestanaSolicitudes.tsx` | dentro de DemandaPage.tsx, proveedores/PortalDelProveedor.tsx | Portal del proveedor: sus solicitudes del flujo de demanda (migración 195, | — | completa |
| `proveedores/PortalDelProveedor.tsx` | /supplier-portal | Portal del proveedor (`/supplier-portal`, migración 191). | portalProveedorApi | completa |
| `proveedores/comunes.tsx` | dentro de proveedores/*, SubcontractorsPage | Proveedores (19-11-2026): piezas compartidas por la lista, la ficha y Configuración. | proveedoresApi, projectsApi | completa |
| `proveedores/logica.ts` | dentro de proveedores/*, SubcontractorsPage | Proveedores y externalización (19-11-2026): reglas de pantalla sin React. | — | completa |
| `service-desk/CambiosPlanificacion.tsx` | dentro de service-desk/ChangeManagementTab.tsx | Planificación de cambios: calendario (con choques y congelaciones), | sdChangePlanningApi | borrados sin `onError` (M1) → ✅ arreglado 23-11-2026 |
| `service-desk/ChangeManagementTab.tsx` | dentro de ServiceDeskPage.tsx | Gestión de cambios del service desk (pestaña «Cambios»). | changesApi, cmdbApi, sdChangePlanningApi | completa |
| `service-desk/ConfigCanales.tsx` | dentro de service-desk/ConfigTab.tsx | ConfigCanales — qué canales tiene la empresa y qué dirección configurar en | — | completa |
| `service-desk/ConfigCorreoEntrante.tsx` | dentro de service-desk/ConfigTab.tsx | Canal de correo entrante: buzón, pasarela y lo último que ha entrado. | sdInboundApi | enlace con recarga (M6) → ✅ arreglado 23-11-2026 |
| `service-desk/ConfigEscaladoYAvisos.tsx` | dentro de service-desk/ConfigTab.tsx | Configuración del Service Desk: reglas de escalado y textos de los avisos. | sdEscalationApi, sdGroupsApi, usersApi, sdNotificationTemplatesApi | completa |
| `service-desk/ConfigGuardiasYMonitor.tsx` | dentro de service-desk/ConfigTab.tsx | Guardias (quién atiende fuera de horas, por cola) y entrada de alertas de | sdOnCallApi, sdGroupsApi, usersApi, sdMonitoringApi | enlace con recarga (M6); quitar turno sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `service-desk/ConfigPaginaDeEstado.tsx` | dentro de service-desk/ConfigTab.tsx | Página de estado pública: componentes, su estado y los incidentes que ven | sdStatusPageApi | completa |
| `service-desk/ConfigSlaYCiclos.tsx` | dentro de service-desk/ConfigTab.tsx | ConfigSlaYCiclos — SLA condicionales, OLA por prioridad y ciclos de vida por | sdCatalogApi, clientsApi, contractsApi, sdSlaPoliciesApi | completa |
| `service-desk/ConfigTab.tsx` | /settings/sd | Configuración del Service Desk: catálogo, colas, grupos, SLA, canales, escalado, guardias, página de estado, avisos. | sdCatalogApi, usersApi, approvalsApi, sdGroupsApi | errores crudos (M2); quitar miembro sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `service-desk/CreateTicketModal.tsx` | dentro de ServiceDeskPage.tsx | CreateTicketModal — alta de un ticket. | clientsApi, sdCatalogApi, usersApi, sdDynamicFormsApi | completa |
| `service-desk/ITSMKnowledgeTab.tsx` | dentro de ServiceDeskPage.tsx | Problemas, errores conocidos y base de conocimiento del service desk. | sdKbApi, problemsApi | errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `service-desk/KanbanTicketsTab.tsx` | dentro de ServiceDeskPage.tsx | KanbanTicketsTab — tablero de tickets por estado (arrastrar y soltar). | ticketsApi | errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `service-desk/MetricsDashboardTab.tsx` | dentro de SupportDashboardPage.tsx | MetricsDashboardTab — métricas ITIL del service desk (se muestra en | sdMetricsApi | completa |
| `service-desk/QueueAndRoutingSections.tsx` | dentro de service-desk/ConfigTab.tsx, ServiceDeskPage.tsx | QueueAndRoutingSections — lista de tickets («Mi cola» y «Todos»), incidentes | ticketsApi, sdRoutingApi, sdGroupsApi, usersApi | completa |
| `service-desk/TicketDetail.tsx` | dentro de ServiceDeskPage.tsx | TicketDetail — ficha del ticket (panel lateral del Service Desk). | sdCannedApi, ticketsApi, usersApi, almExtApi | fusionar sin confirmar (M4); enlaces con recarga (M6) → ✅ arreglado 23-11-2026 |
| `service-desk/WorkflowDesignerPage.tsx` | /sd/workflow-designer | WorkflowDesignerPage — diseñador visual de workflows para Service Desk. | sdWorkflowDesignerApi | cancelar ejecución sin `onError` (M1); errores crudos (M2) → ✅ arreglado 23-11-2026 |
| `service-desk/sdUtils.tsx` | dentro de service-desk/* y components/servicedesk/* | Shared constants, styles, and tiny presentational components | — | completa |
| `settings-sections/MarcaSection.tsx` | /settings/branding | Marca de la empresa en los documentos (revisión 2026-11). | settingsApi | completa |
| `settings-sections/PuestaEnMarchaSection.tsx` | /settings/setup | Puesta en marcha de la empresa (revisión 2026-11, lo que gestor documental externo (retirado) tenía). | settingsApi | completa |
| `settings-sections/SeccionDeAjustes.tsx` | dentro de internos/ConfigClientesInternos.tsx, proveedores/ConfigProveedores.tsx | Bloque de una pantalla de Ajustes: tarjeta con icono, titulo y descripcion. | — | completa |
| `settings-sections/SettingsAdvancedSections.tsx` | /settings/idiomas, /settings/integrations, /settings/runtime-flags, /settings/log-level, /settings/system-state | Secciones avanzadas de /settings (idiomas, registro, estado del sistema, | portalClientsApi, settingsApi, ajustesGeneralesApi | completa |
| `settings-sections/TraduccionSection.tsx` | /settings/traduccion | TraduccionSection — administración de la traducción en tiempo real operador ↔ cliente | aiProvidersApi, settingsApi, traduccionApi | completa |
| `settings/CamposPersonalizados.tsx` | /settings/custom-fields | Configuración → Proyectos y trabajo → Campos personalizados (18-11-2026). | — | completa |
| `settings/CatalogosDeClave.tsx` | /settings/catalogos | Configuración → Catálogos (19-11-2026): tipos de proyecto, sectores de | catalogosApi | borrado sin confirmar (M4) → ✅ arreglado 23-11-2026 |
| `settings/catalogoDeAjustes.tsx` | lo usan App.tsx y SettingsPage.tsx | Catálogo único de secciones de Configuración, grupos, capacidades e ids antiguos. | — | completa |

## 2. Código muerto medido

### 2.1 Páginas A–E


| Elemento | Evidencia | Acción |
|---|---|---|
| `/client-portal` → ClientPortalPage.tsx (1.061 líneas) | Sin entrada de menú ni enlace entrante en `src/` | Enlazar o retirar (A1) |
| `/esign` → ESignPage.tsx (403 líneas) | Sin entrada de menú ni enlace. La sección `/settings/esign` existe, pero no enlaza a la página | Enlazar o retirar, y arreglar C1 |
| `/search` → SearchPage.tsx (298 líneas) | Solo se llega por la redirección `/fts-search`. La paleta ⌘K no tiene «ver todos los resultados» hacia `/search` (sin verificar en detalle) | Enlazar desde GlobalSearch |
| Entradas de `ROUTE_LABELS`, `ROUTE_SECTION` y `PATH_NAV_KEY` de rutas retiradas | `Layout.tsx:43-170` (B1) | Podar |
| Rutas de redirección legacy | `/bi*`, `/workflows`, `/settings/workflows`, `/kanban-advanced`, `/mentions`, `/notifications`, `/fts-search`, `/wiki-tags`, `/chat/admin` y las `rutaAntigua` del catálogo | Mantener (marcadores). Revisar su uso con métricas de acceso (sin verificar) |
| Páginas sin ruta propia montadas en Ajustes | `catalogoDeAjustes.tsx:88-186` monta Organizations, ProjectTemplates, IssueTypes, Workflows, ProjectPermissions, SLACalendars, RateCards, UserCosts, Politicas, AIHub, Governance, M365, Jira, Enterprise, WebhookLog, DeveloperPortal, Import, MFA, Grc, ChatAdmin y PublicForms. MentionsPage y NotificationsPage las monta InboxPage | **No son código muerto** (verificado) |

Rutas fuera del menú pero **enlazadas** (no son huérfanas): `/calendar` y `/timer` (iconos de la cabecera, `Layout.tsx:807-814`), `/imputar` (QuickCreate y WorkDashboard), `/timesheets` (WorkDashboard:314), `/chat` (`Layout.tsx:1182` y panel de chat), `/contracts-ai` (`ProjectDetailPage.tsx:471`), `/chat/call/:id` (`ChatPage.tsx:1174`), `/sd/workflow-designer` (sección `sd-workflows` de Ajustes) y `/projects/:id` y `/projects/:id/analytics` (desde las listas).

### 2.2 Páginas F–Z


| Elemento | Evidencia | Acción |
|---|---|---|
| `_PALETTE` | `InvoicesPage.tsx`: constante definida y sin ninguna referencia | Borrar |
| `textoDeEstado` | `alm/uso/comun.tsx`: exportada y sin uso en `src/` | Borrar o usar en `Estado` |
| `useMetaProveedores` | `proveedores/comunes.tsx`: exportado y sin uso | Borrar |
| `UNIDADES_DEL_SISTEMA`, `TIPOS_DE_SERVICIO_DEL_SISTEMA` | `proveedores/logica.ts`: exportadas y sin uso | Borrar o usar en `PestanaServicios` |
| `_reiniciarPortalEnVivo` | `portal-client/usePortalEnVivo.ts`: solo lo usa el test | Aceptable (ayuda de test) |
| Claves i18n vacías sin uso | `alm.action_assign_hint`, `settingsadvanced.service_desk_voz_ml_auto_resolucion` | Borrar de los 3 idiomas |
| Páginas sin ruta | Ninguna en el lote. Las 20 páginas raíz F–Z sin ruta propia (17 secciones de `/settings/:seccion` en `catalogoDeAjustes.tsx`, Mentions y Notifications dentro de `InboxPage`, y SettingsPageSections) están montadas (verificado) | — |

### 2.3 Componentes y servicios


- **Ficheros sin importar** en components, hooks, utils, services, lib, context, permisos, i18n, charts, constants y types: **0**. Solo aparecen `i18n/todosLosIdiomas.mjs`, que usan los scripts, y dos `.d.ts`.
- **Exports sin ningún uso** (ni externo ni interno, sin contar tests): **184**. De ellos, unos 170 son hooks de React Query que las páginas no usan, porque llaman a `services/api` directamente.

  | Fichero | Hooks muertos |
  |---|---|
  | `useApprovals.ts` | 17 |
  | `useImputations.ts` | 13 |
  | `useAnalytics.ts` | 11 |
  | `useTraining.ts` | 10 |
  | `useExpenses.ts` | 9 |
  | `useTasks.ts`, `useTickets.ts`, `useProjects.ts` | 8 cada uno |
  | `useRateCards.ts` | 7 |
  | `useChanges.ts`, `useLicenses.ts`, `useMilestones.ts`, `useForecasts.ts` | 6 cada uno |
  | `useAssets`, `useContracts`, `useDashboard`, `useProblems`, `useRisks`, `useSubcontractors`, `useVendors` | 5 cada uno |
  | `useAbsences`, `useAlerts`, `useClients`, `useEpics`, `useOKRs`, `useUsers` | 4 cada uno |

  Fuera de los hooks: `meetingsAIApi` (`_core.ts`), `ORIGENES_REUNION` (`api/reuniones.ts`), `loadColor` e `initials` (`utils/helpers.ts`) y `SOLO_MES` (`utils/periodo.ts`).
  `hooks/index.ts` reexporta 219 nombres y nadie importa ese barril.
- **Scripts rotos:** `frontend/scripts/check_portal_i18n_missing.js` y `.cjs` (dos copias casi iguales) leen `src/i18n/portalTranslations.js`, que no existe (ahora es `.ts` más `i18n/portal/*.ts`).
- **Script `test:e2e` sin destino:** `package.json:71` lanza `playwright test`, pero no hay `playwright.config.*` ni ningún `.spec.ts` versionado. El e2e real está en Python (`tests_e2e/`).
- **`scripts/i18n_baseline.json`** es de 2026-04-29, tiene 3.027 claves y 8 idiomas del operador, cuando hoy son 3. `check:i18n:ci` lo usa como línea base (`scripts/check_i18n_no_new_debt.mjs:5`), así que la comparación no tiene sentido.

### 2.4 Resto del frontend, documentación y tests


| Elemento | Medida | Evidencia |
|---|---|---|
| Hooks de React Query sin uso | ~170 exports en 30 ficheros | Script de imports sobre `git ls-files src` (tests excluidos); ver A.2 |
| Barril `hooks/index.ts` | 219 reexports, 0 importadores | Ídem |
| `meetingsAIApi`, `ORIGENES_REUNION`, `loadColor`, `initials`, `SOLO_MES` | 5 exports | Ídem |
| `scripts/check_portal_i18n_missing.js` y `.cjs` | 2 scripts rotos | Leen `src/i18n/portalTranslations.js`, que no existe |
| `test:e2e` (Playwright TS) | 1 script npm sin destino | `package.json:71`; 0 `playwright.config`, 0 `.spec.ts` |
| `scripts/i18n_baseline.json` | Línea base obsoleta | 2026-04-29, 8 idiomas |
| Claves i18n | ~3.443 (operador) y 466 (portal), cota superior | Script de literales; las claves dinámicas pueden reducirlo |
| Tests | 2 skips imposibles (`test_abac_resources.py:105,226`) | Escenario que la restricción NOT NULL impide |
| Componentes | 0 ficheros sin importar | — |

## 3. Valores fijos medidos

### 3.1 Páginas A–E


| Tipo | Medida | Dónde |
|---|---|---|
| Textos visibles sin traducir en el armazón | 3 componentes | `GlobalSearch.tsx:25-34` (8 acciones con su pista), `QuickCreateMenu.tsx:15-26` (10 acciones), `NexusAssistPanel.tsx:48-55` (16 etiquetas) y `Layout.tsx:96-142` (secciones en inglés como fallback de las migas) |
| Textos visibles sin traducir en pages | casi 0 | El script de literales en JSX y atributos (`placeholder`, `title`, `aria-label`, `label`) da 2 placeholders (B7) y 4 `<option>` de marcas (B8). `SettingsAdvancedSections.tsx:739-770` lleva literales en castellano solo como fallback de `t('settingsadvanced.rt_*')`, con las 58 claves presentes en es/en/zh |
| Mensajes del servidor interpretados por texto | 1 | `OrganizationsPage.tsx:99-103` (M9) |
| Colores fuera de tokens | 0 en los 155 CSS; 10 `rgba` y 6 hex en TSX | M14 |
| Cadenas mágicas de negocio | 3 | `DataPlatformPage.tsx:32,35` y `DataGovernancePage.tsx:78` (M10) |
| URLs absolutas | 22 en 8 ficheros | Casi todas son plantillas OIDC de ejemplo (`EnterprisePage.tsx:861-864`), namespaces BPMN (`BPMPage.tsx`, `bpm/generadorBpmn.ts`), enlaces de documentación de proveedores IA (`AIHubPage`) y de M365. Ninguna apunta a un backend fijo |
| Idiomas | sin hardcode | El portal usa `PORTAL_LANGUAGES` (8 idiomas) y el operador usa es/en/zh. El portal cae a `'es'` si no hay preferencia (`PortalClientePage.tsx:478`), que es aceptable |
| Estados como cadenas | extendido; sin verificar uno a uno | Por ejemplo, `PipelinePage.tsx:359` `['lost','cancelled'].includes(...)` y `GitPage.tsx:78-81` `'open'`, `'merged'`, `'success'`, `'failure'`. Las etiquetas sí salen de i18n (`pipeline.stage_*`) |

### 3.2 Páginas F–Z


| Tipo | Dónde | Nota |
|---|---|---|
| Prompt de IA en castellano | `WikiPage.tsx:155` | M7 |
| Moneda por defecto `'EUR'` | `internos/ConfigClientesInternos.tsx:50,62` | Usar la moneda de la empresa (`fmtMoneda.moneda`, como en `FinanceDashboardPage.tsx:108`) |
| Idioma por defecto `'es'` | `clients/ClientsPageTabs.tsx:906,916` (idioma del portal del cliente), `service-desk/ConfigEscaladoYAvisos.tsx:275` (vista previa de avisos) | Usar el idioma por defecto de la empresa |
| Texto enviado al backend en inglés | `service-desk/WorkflowDesignerPage.tsx:693` (`'cancelled by user'`) | Queda en el historial de la ejecución. Usar un código |
| Categoría `'General'` literal | `service-desk/TicketDetail.tsx:86` | Clave i18n |
| Literal `Portal:` | `clients/PortalUsersTab.tsx:117` | B6 |
| Colores | `settings-sections/MarcaSection.tsx:62,69` (`'#000000'`, `'#1f2937'`, `'#ffffff'`, ya citados en el M14 del 04), `portal-client/PortalUI.tsx:743-745`, `PortalDashboard.tsx:609-610`, `portalClientContext.tsx:414` | Ya en el M14 del 04 |
| Estados como cadena | `PipelinePage.tsx:37,464-466` (`'won'`, `'lost'`, `'cancelled'`), `TicketDetail.tsx:480,493` (`'in_progress'`, `'closed'`) | Constantes compartidas con el backend |

### 3.3 Componentes, documentación y tests


| Elemento | Evidencia | Severidad |
|---|---|---|
| Texto de 429 en castellano | `context/AuthContext.tsx:186-188` | Media |
| Google Fonts como origen por defecto | `src/fuentes.ts:17-18`; CSP en `app/main.py:799-823` | Media (RGPD) |
| Clave de caché BI constante `'mtd'` | `pages/BIPage.tsx:50` | Media |
| Paleta de acentos en el componente | `components/layout/UserProfilePanel.tsx:46-53,312` | Baja |
| `font-size` y espaciados en px | `components/demanda/demanda.css:4-65` (19), `riesgo.css:9`, `Reuniones.css:97`, `DataGovernancePage.css:30` | Baja |
| Etiquetas del catálogo de integraciones en castellano | `constants/business_config.json:3-5` (los `fields[].label` sin `t()`) | Baja (sin verificar dónde se pintan) |
| Tiempos de sesión y IA en el cliente | `_core.ts:39` (`TIMEOUT_DE_IA_MS=150000`), `:103-104` (margen de 60 s, mínimo de 5 s) | Baja: deberían salir de la configuración o de `constants/timings.ts` |
| URLs y prefijos de API | Centralizados en `services/api/urls.ts` (`PREFIJO_API_SERVIDOR`, `VITE_API_URL`) | Correcto |
| Ajustes GRC ausentes en `.env.example` | `RETENTION_MIN_DAYS`, `AUDIT_EXPORT_MAX_ROWS`, `TENANT_DELETION_QUARANTINE_DAYS` (`config.py:140-149`) | Media |

## 4. GRC: documentación frente a código (tabla B.1)


| Tema | Código | Documentación | Hallazgo |
|---|---|---|---|
| Registro de auditoría | Cadena HMAC + Ed25519 (`cadena_auditoria.py`), encadenada en `before_insert` (`models/enterprise.py:70`) con `pg_advisory_xact_lock` | README §7.4 | ✅ arreglado 23-11-2026 (migración 199, `app/db/auditoria_inmutable.py`): triggers en Postgres y SQLite niegan UPDATE/DELETE (excepciones: `user_id` a NULL, encadenar filas sin `seq`, purga de empresa con permiso); README §7.4 y la sección de la cadena corregidos; control `audit_log_immutable` en el informe. Antes: **Media.** No hay trigger ni REVOKE que impida UPDATE/DELETE sobre `audit_logs` (la migración 137 solo añade columnas e índices). El README:5150 sobrevende la detección de borrados (lo matizan :5151 y `cadena_auditoria.py:17-20`) |
| Retención del registro | Sin entrada en `TIPOS` (art. 17.3) | README:5009 | ✅ documentado 23-11-2026: sin tipo de retención a propósito (se conserva mientras exista la empresa, RGPD art. 17.3.b/e; sale en la exportación firmada o con la purga de la empresa tras la cuarentena). README y `docs/seguridad/politicas_de_cuenta.md` §10. Antes: **Media.** Crece sin límite y sin un plazo legal documentado ni archivado |
| RGPD | Dos circuitos: `/gdpr/requests` (`cab.py:358-423`) y `/bi/gdpr/*` (`bi_gdpr.py:73-356`: consentimiento, DSR, `erasure-execute`, `portability-export`, `field-masks`) | Solo el primero (README:5120) | **Alta.** Hay un segundo registro de solicitudes y plazos que el auditor no ve. Unificar o documentar y enlazar |
| Autoservicio del interesado | Crear una DSR o un consentimiento exige `require_admin` (`bi_gdpr.py:80,187`, `cab.py:395`) | — | **Media.** El interesado no puede ejercer sus derechos solo (sin verificar si el portal lo cubre por otra vía) |
| Retención | 24 tipos en `bloqueo_legal.TIPOS`, mínimo configurable (`retencion.py:91-119`), trabajo diario (`worker.py:213`) y `reuniones-retencion` (`worker.py:300`) | README dice 5-9 tipos; WORKER_TASKS no incluye `reuniones-retencion` | **Media.** Generar la lista a partir de `TIPOS` |
| Bloqueo legal | `before_flush` (`models/governance.py:94`); la baja de empresa lo respeta (`baja_de_empresa_service.py:191`); la supresión devuelve 409 con bloqueo (`supresion_service.py:68`) | Documentado | Correcto |
| Privilegios | Endpoints GRC con `require_admin` (`governance.py:252-294`, `enterprise.py:30-65`). `enforce_abac` falla en abierto (`abac_enforce.py:129`), documentado en README:968. Capacidades frontend = backend (81 = 81) | Documentado | Correcto. Falla en abierto por diseño (riesgo aceptado y documentado) |
| Ajustes GRC en `.env.example` | `RETENTION_MIN_DAYS` (config.py:149), `AUDIT_EXPORT_MAX_ROWS` (:142), `TENANT_DELETION_QUARANTINE_DAYS` (:140) | Ausentes de `.env.example` | **Media** |
| `.env` versionado | `git ls-files` → `.env`; `.gitignore:1-4` lo justifica y README:6495 también | Documentado | **Alta (decisión del usuario).** Choca con la norma «no subir .env». Quien lea el repo tiene los secretos de desarrollo |

**Estado de B.1 (23-11-2026), solo lo tratado en documentación:**

- **Registro de auditoría** (README §7.4): ✅ la frase que sobrevendía la detección de borrados está corregida (el borrado de entradas con otras posteriores se detecta; el de las últimas, solo frente a una exportación previa) y el README dice ahora que no hay trigger ni `REVOKE` sobre `audit_logs`. El hallazgo de código (añadirlos) sigue abierto.
- **Retención del registro** (README, «Retención y bloqueo legal»): ✅ documentado que el registro de auditoría no tiene entrada en `TIPOS`, crece sin límite y no se archiva. La decisión de plazo legal sigue abierta.
- **RGPD, dos circuitos**: ✅ el README documenta el segundo circuito `/bi/gdpr/*` (`bi_gdpr.py`, panel GDPR de Gobernanza de datos), enlazado con `/gdpr/requests`, con la advertencia de que una solicitud de un circuito no aparece en el otro y de que el informe de cumplimiento solo lee `gdpr_requests`. Unificarlos sigue abierto.
- **Autoservicio del interesado**: ✅ el README dice ahora que listar, crear, procesar, rechazar y exportar en `/gdpr/requests` exigen admin (antes solo procesar, rechazar y exportar). Sigue abierto si el portal lo cubre por otra vía.
- **Retención (tipos)**: ✅ el README cuenta 33 tipos en `bloqueo_legal.TIPOS` (medido con `ast` el 23-11-2026; el informe decía 24 y el README 5-9) y los lista; `docs/WORKER_TASKS.md` y la tabla 8.2 del README incluyen `reuniones-retencion` y el resto de entradas de beat que faltaban (53 entradas, 57 tareas).
- **Ajustes GRC en `.env.example`**: ✅ añadidos `RETENTION_MIN_DAYS` (30), `AUDIT_EXPORT_MAX_ROWS` (100000) y `TENANT_DELETION_QUARANTINE_DAYS` (30), comentados, con los valores por defecto de `app/core/config.py`.
