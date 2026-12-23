// Audit #C10 — barrel for the `services/api/` domain split.
//
// `services/api.ts` is a 1,890-LOC god-file that aggregates ~40 domain APIs and
// is imported by ~200 components. Splitting it in one go would force a rewrite
// of every import. Instead we adopt a progressive structure:
//
//   • `_core.ts`     — unchanged copy of the original god-file. New code should
//                      NOT add to it; it stays as-is so we don't move every
//                      target at once.
//   • `<domain>.ts`  — newly extracted, strictly-typed slices (auth, users,
//                      projects, tasks, settings, …). The barrel re-exports
//                      them AFTER `_core.ts` so the typed version wins via the
//                      explicit named re-export shadowing the `export *`.
//   • `index.ts`     — this file: the public surface. Both
//                      `from '.../services/api'` (folder) and
//                      `from '.../services/api/_core'` (file) keep working.
//
// To migrate a slice: extract it from `_core.ts` into `services/api/<slice>.ts`,
// add a named re-export below, and (optionally) delete the original block from
// `_core.ts` once nothing imports it directly.

// Cliente base y ayudantes comunes (módulo pequeño).
export { apiStream, refrescarSesionAlArrancar, programarRenovacionDeSesion, unwrapList, apiErrorMsg } from './_core'
export type { PathId, QueryParams, ApiError } from './_core'
export { default } from './_core'
// Clientes por dominio (PENDIENTE 72, G): nombre a nombre para que Rollup deje fuera lo que el arranque no usa.
export { alertsApi, wsApi } from './alertasYWs'
export { approvalsApi, uatApi, dashboardApi, sprintsApi, epicsApi, risksApi, okrsApi, pipelineApi, deliverablesApi, customFieldsApi, projectChangesApi, portfolioApi, projectSprintsApi, projectWorkflowsApi, sprintPlansApi, templatesApi, issueTypesApi, governanceApi, epicDependenciesApi, taskDependenciesApi, smartScheduleApi, gitApi, searchApi } from './gestionProyectos'
export { rateCardsApi, milestonesApi, forecastApi, contractsApi, expensesApi, invoicesApi, recurringInvoicesApi, accountingApi, currencyApi, revenueRecognitionApi, profitabilityApi, esignApi, scenariosApi, contractsAIApi, oracleApi, billingSmartMatchApi, userCostsApi } from './finanzasContratos'
export { imputationsApi, trainingApi, absencesApi, timesheetsApi, skillsApi, npsApi, performanceApi, capacityApi, organizationsApi, mentionsApi, permissionsApi, mfaApi, burnoutRiskApi } from './personasTiempo'
export type { Absence, FiltroDeTimesheets, FiltroDeTimesheetsDelEquipo } from './personasTiempo'
export { aiCopilotApi, analyticsApi, biCollaborationApi, biIntelligenceApi, biPlatformApi, biSmartAlertsApi, biBookmarksApi, biGovernanceAuditApi, predictiveObservabilityApi, predictionsApi, biForecastingApi, biAnomalyApi, biGdprApi, biEtlApi, biO365Api, voiceAgentApi, semanticApi, scheduledReportsApi, biDeliveryApi, biEmbedApi, aiProvidersApi, voiceApi, nexusAgentApi, autoResolutionApi, alertClustersApi } from './biIa'
export { ticketsApi, problemsApi, changesApi, sdDynamicFormsApi, cabApi, incidentAssignmentApi, changeRolloutApi, sdMetricsApi, sdCatalogApi, sdSlaPoliciesApi, sdEscalationApi, sdNotificationTemplatesApi, sdChangePlanningApi, sdOnCallApi, sdMonitoringApi, sdStatusPageApi, sdApprovalsApi, sdInboundApi, sdGroupsApi, sdTemplatesApi, sdCannedApi, sdAnnouncementsApi, sdRoutingApi, sdKbApi, sdWorkflowDesignerApi } from './serviceDesk'
export { clientsApi, subcontractorsApi, assetsApi, licensesApi, vendorsApi, cmdbApi, documentsApi, wikiApi, enterpriseSubsApi, almExtApi, cmdb3dApi, portalClientsApi, portalApi, clientExtApi, slaCalendarsApi, bpmnProcessesApi, bpmnInstancesApi, portalConversationsApi } from './activosClientes'
export { integrationsApi, grcApi, automationsApi, autoWorkflowsApi, webhooksApi, gdprApi, emailApi, oauthIntegrationsApi, enterpriseApi, integrationsHubApi, apiKeysApi, jiraApi, formsApi, developerAppsApi, m365Api } from './plataformaIntegraciones'
export type { Client, ClientContact, Contract, Epic, Resource, ResourceUser, RiesgosDelProyecto, Risk, SlaCalendar, SlaCalendarCreado, Sprint } from './tipos'

// ── Typed slices (override the matching name from `_core.ts`) ─────────────────
//
// TypeScript resolves a named re-export with priority over a `export *` wildcard
// for the same identifier, so consumers automatically get the typed surface.
export { authApi } from './auth'
export type {
  LoginCredentials,
  LoginResponse,
  MeResponse,
  ForgotPasswordPayload,
  ResetPasswordPayload,
  ChangePasswordPayload,
} from './auth'

export { aiGovernanceApi } from './aiGovernance'
export { API_BASE_URL, apiUrl, apiUrlAbsoluta, apiWsUrl, wsBase } from './urls'
export { leccionesApi } from './lecciones'
export { tareasRecurrentesApi } from './tareasRecurrentes'  // PENDIENTE 90
export type { TareaRecurrente, TareaRecurrenteIn } from './tareasRecurrentes'
export { almApi } from './alm'  // licencias y hardware, fases 1 y 3
export type { Asignacion as AsignacionUniversal, EventoAlm, Acta as ActaAlm, ResumenDeCostes, Renovacion as RenovacionAlm, FacturaDeProveedor } from './alm'
export { gastosApi } from './gastos'
export { catalogosApi } from './catalogos'  // tipos de proyecto, sectores, categorías de gasto (19-11-2026)
export type { NombreDeCatalogo, ValorDeCatalogo, ValorDeCatalogoIn } from './catalogos'
// Proveedores y externalización (19-11-2026): contratos, servicios, paquetes, consumo, GRC de terceros.
export { proveedoresApi } from './proveedores'
export type * from './tipos-proveedores'
export { presupuestosApi } from './presupuestos'
// PENDIENTE 159: la hora del cálculo de los resúmenes precalculados (cabecera `X-Calculado-En`).
export { calculadoEn, conCalculo, CABECERA_CALCULADO_EN } from './calculadoEn'
export type { ConCalculo } from './calculadoEn'
export { politicasApi } from './politicas'
export type { ParametrosDeSimulacion } from './politicas'
// Pantallas que llamaban a `api.*` sueltas (auditoría 04 M15, 23-11-2026)
export { solicitudesDeFirmaApi, reservasApi, changelogApi, raciApi, puntuacionesDeRiesgoApi, aprobacionPorCorreoApi, preferenciasDeAvisosApi, armazonApi, menuPorDefectoApi } from './pantallasSueltas'
// Flujo de demanda (22-11-2026)
export { demandaApi } from './demanda'
export type * from './demanda'
export type { Presupuesto, FichaPresupuesto, Partida, Informe as InformeDePresupuesto, Ambito as AmbitoDePresupuesto, Plantilla as PlantillaDePresupuesto, Campana as CampanaDePresupuesto, Area as AreaDeEmpresa, Comparacion as ComparacionDePresupuestos, Recurrencia, MetodoPrevision, Pedido as PedidoDePresupuesto, Traspaso as TraspasoDePresupuesto, RenglonDelCuadro } from './presupuestos'
export type { Justificante, Parte as ParteDeGasto, Incumplimiento, GastoConPoliticas, VistaPreviaDeEnvio } from './gastos'
export type { Leccion, Accion as AccionDeMejora, ValorDeUso, Borrador as BorradorDeLeccion, Recomendacion, Pendiente as PendienteDeLeccion, Hecho, OrigenLeccion } from './lecciones'
export { usersApi, esFichaCompleta } from './users'
export type {
  UserListItem,
  PersonaVisible,
  PersonaInterna,
  UserListParams,
  UserCreatePayload,
  UserUpdatePayload,
  UserProductivityParams,
  UserManagerUpdate,
  ApprovalChain,
  ApprovalChainNode,
  UserPublic,
  UserWithRate,
  UserStatus,
  UserOrganization,
  UserSelfUpdatePayload,
} from './users'

export { projectsApi } from './projects'
export type {
  ProjectListItem,
  ProjectListParams,
  ProjectCreatePayload,
  ProjectUpdatePayload,
  PhaseCreatePayload,
  MemberAddPayload,
  ChangelogEntry,
  RaciEntry,
  ProjectDetail,
  ProjectPhase,
  ProjectStatus,
  ProjectType,
  ProjectRisk,
  ProjectPhaseCreatePayload,
} from './projects'

export { tasksApi } from './tasks'
export type {
  TaskStatus,
  TaskListItem,
  TaskListParams,
  TaskCreatePayload,
  TaskUpdatePayload,
  TaskCommentPayload,
  TaskBulkUpdatePayload,
  KanbanResponse,
  MovementLogEntry,
  TaskPriority,
  TaskComment,
  TaskBulkUpdateResult,
} from './tasks'

export { settingsApi } from './settings'
export type {
  GeneralSetting,
  LogLevel,
  LogLevelResponse,
  LogLevelPayload,
  LogLevelChange,
  RuntimeSetting,
  RuntimeFlagsResponse,
  IntegrationProvider,
  IntegrationStatus,
  IntegrationProviderConfig,
  IntegrationField,
  IntegrationFieldUpdate,
  IntegrationTestResult,
  AuditLogParams,
  AuditLogEntry,
} from './settings'
// Asistente de reuniones (19-11-2026): grabación propia, bot, Teams/Zoom/Meet
export { reunionesApi, ESTADOS_REUNION, ESTADOS_EN_CURSO } from './reuniones'
export type {
  EstadoReunion, OrigenReunion, PlataformaImportable, ConectorReuniones, FormatoTranscripcion, MetodoConsentimiento,
  ReunionResumen, ReunionDetalle, ParticipanteReunion, SegmentoReunion, AccionReunion, EventoReunion, ReunionIn,
  ParticipanteIn, TrozoDeAudio, TrozoSubido, ResultadoDeBusqueda, PreferenciasReuniones, PreferenciasReunionesLeidas,
  ConfigReuniones, ConfigReunionesIn, PruebaDeConector, AsistenteDeLlamada,
} from './reuniones'
// Proyectos — planificador, hub y vistas (rev. 173)
export { planificacionApi, dependenciasApi, lineasBaseApi, carteraApi, plantillasApi, iaDeProyectosApi, recursosApi } from './planificacion'
export type { PlanDelProyecto, NodoDelPlan, Nivelacion, Dependencia, LineaBase, Comparacion, ValorGanado, CurvaS, VistaGuardada, TipoDeVista, Criterio, Fase, Propuesta, Capacidad, PlantillaResumen, EstimacionIa, SaludDelProyecto, Simulacion, CargaPorPersona } from './planificacion'
