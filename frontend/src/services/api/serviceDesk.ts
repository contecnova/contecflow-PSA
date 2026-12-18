// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { SdAlertaDeMonitor, SdAnuncio, SdAprovisionamiento, SdAprovisionamientoEjecutado, SdAprobacionDeTicket, SdAprobacionPendiente, SdApunteDeTiempo, SdArticuloCreado, SdArticuloKb, SdArticuloKbDetalle, SdAsignacionSla, SdAviso, SdAvisoGuardado, SdBlueprint, SdBlueprintArchivado, SdBlueprintPublicado, SdCalendarioDeCambios, SdCalendarioDeGuardia, SdCalidadKb, SdCategoriaDeCatalogo, SdComentarioCreado, SdComiteDeCambio, SdComponenteDeEstado, SdConfigDeAprovisionamiento, SdIncidenciaDeEstado, SdCongelacion, SdCorreoEntrante, SdDeGuardiaAhora, SdDetalleDeBlueprint, SdDetalleDeEjecucion, SdDisparoDeEscalado, SdDivision, SdEjecucionCancelada, SdEjecucionDeFlujo, SdEnlaceDePaginaDeEstado, SdErrorConocido, SdEscalado, SdEstadisticasDeAsignacion, SdEstadoRca, SdEstadoRcaGuardado, SdFichaDeIncidenteMayor, SdFusion, SdGrupo, SdIdCreado, SdIdNombre, SdIncidenteMayor, SdInstantaneaDinamica, SdLecturaDeBuzon, SdMetricasItil, SdOk, SdOkConId, SdOpcionesDeContexto, SdPasadaKb, SdPausaSla, SdPistaRca, SdPlantillaDeFlujo, SdPlantillaDeTicket, SdPoliticaSla, SdProblema, SdProblemaCerrado, SdProblemaCreado, SdPruebaDeBuzon, SdRcaCompletado, SdRecomendacionDeAsignacion, SdReglaDeEnrutado, SdReglaDeEscalado, SdReglasDinamicas, SdReglasDinamicasEntrada, SdReglasDinamicasGuardadas, SdRendimientoDeAgente, SdRespuestaRapida, SdRespuestaRapidaCompacta, SdRestauracion, SdRevisionKb, SdSeguir, SdSugerenciaIA, SdTicket, SdTicketDeErrorConocido, SdTicketDetalle, SdTicketEnlace, SdTicketSeguidor, SdTiempoRegistrado, SdValidacionDeFlujo, SdValoracionDeAutorresolucion, SdVersionDeArticulo, SdVersionDeBlueprint, SdVersionDeCambios, SdVistaPreviaDeAviso, SdVistaPreviaDeImportacion, SdVotoDeComite } from './tipos-sd'
import type { CambioAprobado, CambioCancelado, CambioEnCab, CambioItsm, CambioItsmDetalle, PlanDeDespliegue, SimulacionDePlan, VentanaDeMantenimiento, VotacionDeCabCerrada, VotoDeCab, VueltaAtrasDeCambio } from './tipos-cambios'
import { ESCALATION_LOGS_LIMIT, INBOUND_MESSAGES_LIMIT, MONITORING_ALERTS_LIMIT } from '../../constants/pagination'
import api, { type PathId, type QueryParams } from './_core'

// ── Service Desk ──────────────────────────────────────────────────────────────
export const ticketsApi = {
  watchers:  (id: PathId): Promise<AxiosResponse<SdTicketSeguidor[]>>      => api.get(`/sd/tickets/${id}/watchers`),
  watch:     (id: PathId): Promise<AxiosResponse<SdSeguir>>      => api.post(`/sd/tickets/${id}/watch`),
  unwatch:   (id: PathId): Promise<AxiosResponse<SdSeguir>>      => api.delete(`/sd/tickets/${id}/watch`),
  mergeInto: (id: PathId, data: unknown): Promise<AxiosResponse<SdFusion>> => api.post(`/sd/tickets/${id}/merge`, data),
  list:    (params?: QueryParams): Promise<AxiosResponse<SdTicket[]>>   => api.get('/sd/tickets', { params }),
  myQueue: (params?: QueryParams): Promise<AxiosResponse<SdTicket[]>> => api.get('/sd/tickets/my-queue', { params }),
  get:     (id: PathId): Promise<AxiosResponse<SdTicketDetalle>>       => api.get(`/sd/tickets/${id}`),
  create:  (data: unknown): Promise<AxiosResponse<SdTicket>> => api.post('/sd/tickets', data),
  update:  (id: PathId, data: unknown): Promise<AxiosResponse<SdTicket>> => api.patch(`/sd/tickets/${id}`, data),
  comment: (id: PathId, data: unknown): Promise<AxiosResponse<SdComentarioCreado>> => api.post(`/sd/tickets/${id}/comments`, data),
  aiSuggest: (id: PathId, data: unknown): Promise<AxiosResponse<SdSugerenciaIA>> => api.post(`/sd/tickets/${id}/ai-suggest`, data),
  split:   (id: PathId, data: unknown): Promise<AxiosResponse<SdDivision>> => api.post(`/sd/tickets/${id}/split`, data),
  links:   (id: PathId): Promise<AxiosResponse<SdTicketEnlace[]>>       => api.get(`/sd/tickets/${id}/links`),
  createLink: (id: PathId, data: { target_id: string; link_type: string }): Promise<AxiosResponse<SdOk & { link_id: string }>> => api.post(`/sd/tickets/${id}/links`, data),
  deleteLink: (id: PathId, linkId: PathId): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/tickets/${id}/links/${linkId}`),
  toKb:       (id: PathId, title: string): Promise<AxiosResponse<SdArticuloCreado>> => api.post(`/sd/tickets/${id}/to-kb`, null, { params: { title } }),
  timeLogs:   (id: PathId): Promise<AxiosResponse<SdApunteDeTiempo[]>> => api.get(`/sd/tickets/${id}/time-logs`),
  updateTimeLog: (id: PathId, logId: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/tickets/${id}/time-logs/${logId}`, data),
  deleteTimeLog: (id: PathId, logId: PathId): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/tickets/${id}/time-logs/${logId}`),
  timelog:    (id: PathId, data: unknown): Promise<AxiosResponse<SdTiempoRegistrado>>         => api.post(`/sd/tickets/${id}/time-log`, data),
  restorePending: (id: PathId): Promise<AxiosResponse<SdRestauracion>>           => api.post(`/sd/tickets/${id}/restore-pending`, {}),
  escalate:   (id: PathId, level: string = 'l2'): Promise<AxiosResponse<SdEscalado>> => api.post(`/sd/tickets/${id}/escalate?to_level=${level}`, {}),
  slaPause:   (id: PathId, data: unknown): Promise<AxiosResponse<SdPausaSla>> => api.post(`/sd/tickets/${id}/sla/pause`, data),
  slaResume:  (id: PathId): Promise<AxiosResponse<SdPausaSla>>       => api.post(`/sd/tickets/${id}/sla/resume`),
  recommendAssignment:   (id: PathId, data: unknown): Promise<AxiosResponse<SdRecomendacionDeAsignacion>> => api.post(`/sd/tickets/${id}/recommend-assignment`, data),
  autoResolutionFeedback:(id: PathId, data: unknown): Promise<AxiosResponse<SdValoracionDeAutorresolucion>> => api.post(`/sd/tickets/${id}/auto-resolution/feedback`, data),
}
export const problemsApi = {
  list:   (params?: QueryParams): Promise<AxiosResponse<SdProblema[]>>   => api.get('/sd/problems', { params }),
  create: (data: unknown): Promise<AxiosResponse<SdProblemaCreado>>     => api.post('/sd/problems', data),
  update: (id: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/problems/${id}`, data),
  delete:             (id: PathId): Promise<AxiosResponse<SdProblemaCerrado>>       => api.delete(`/sd/problems/${id}`),
  // Auditoria 2026-08: la ruta real acaba en `promote-kedb`, no en
  // `promote-known-error`. La pestaña de conocimiento de ITSM daba 404.
  promoteKnownError:  (id: PathId): Promise<AxiosResponse<SdOk & { kedb_entry: unknown }>>       => api.post(`/sd/problems/${id}/promote-kedb`, {}),
  // RCA Wizard
  rcaWizardGet:      (id: PathId): Promise<AxiosResponse<SdEstadoRca>> => api.get(`/sd/problems/${id}/rca-wizard`),
  rcaWizardStart:    (id: PathId, data: unknown): Promise<AxiosResponse<SdEstadoRcaGuardado>> => api.post(`/sd/problems/${id}/rca-wizard/start`, data),
  rcaWizardStep:     (id: PathId, data: unknown): Promise<AxiosResponse<SdEstadoRcaGuardado>> => api.post(`/sd/problems/${id}/rca-wizard/step`, data),
  rcaWizardComplete: (id: PathId): Promise<AxiosResponse<SdRcaCompletado>> => api.post(`/sd/problems/${id}/rca-wizard/complete`),
  rcaWizardAiAssist: (id: PathId, data: unknown): Promise<AxiosResponse<SdPistaRca>> => api.post(`/sd/problems/${id}/rca-wizard/ai-assist`, data),
}
export const changesApi = {
  list:    (params?: QueryParams): Promise<AxiosResponse<CambioItsm[]>> => api.get('/sd/changes', { params }),
  get:     (id: PathId): Promise<AxiosResponse<CambioItsmDetalle>> => api.get(`/sd/changes/${id}`),
  create:  (data: unknown): Promise<AxiosResponse<CambioItsm>> => api.post('/sd/changes', data),
  update:  (id: PathId, data: unknown): Promise<AxiosResponse<CambioItsm>> => api.patch(`/sd/changes/${id}`, data),
  delete:  (id: PathId): Promise<AxiosResponse<CambioCancelado>> => api.delete(`/sd/changes/${id}`),
  approve: (id: PathId, data: unknown): Promise<AxiosResponse<CambioAprobado>> => api.post(`/sd/changes/${id}/approve`, data),
}
export const sdDynamicFormsApi = {
  get:           (): Promise<AxiosResponse<SdReglasDinamicas>> => api.get('/sd/dynamic-forms'),
  // PENDIENTE 90: guardar los campos editados (cada guardado deja versión restaurable y auditoría).
  save:          (data: SdReglasDinamicasEntrada): Promise<AxiosResponse<SdReglasDinamicasGuardadas>> => api.put('/sd/dynamic-forms', data),
  history:       (): Promise<AxiosResponse<SdInstantaneaDinamica[]>> => api.get('/sd/dynamic-forms/history'),
  contextOptions:(params?: QueryParams): Promise<AxiosResponse<SdOpcionesDeContexto>> => api.get('/sd/dynamic-forms/context-options', { params }),
  rollback:      (snapshot_id: PathId): Promise<AxiosResponse<SdReglasDinamicasGuardadas>> => api.post('/sd/dynamic-forms/rollback', { snapshot_id }),
  importPreview: (data: unknown): Promise<AxiosResponse<SdVistaPreviaDeImportacion>> => api.post('/sd/dynamic-forms/import/preview', data),
  importApply:   (data: unknown): Promise<AxiosResponse<SdReglasDinamicasGuardadas>> => api.post('/sd/dynamic-forms/import/apply', data),
}
// ── CAB (Change Advisory Board) ───────────────────────────────────────────────
export const cabApi = {
  changes: (): Promise<AxiosResponse<CambioEnCab[]>> => api.get('/cab/changes'),
  windows: (params?: QueryParams): Promise<AxiosResponse<VentanaDeMantenimiento[]>> => api.get('/cab/windows', { params }),
  createWindow: (data: unknown): Promise<AxiosResponse<{ ok: boolean; id: string }>> => api.post('/cab/windows', data),
  updateWindow: (id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean; id: string }>> => api.patch(`/cab/windows/${id}`, data),
  deleteWindow: (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/cab/windows/${id}`),
  schedule: (id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean }>> => api.post(`/cab/changes/${id}/schedule`, data),
  vote:    (id: PathId, data: unknown): Promise<AxiosResponse<VotoDeCab>> => api.post(`/cab/changes/${id}/vote`, data),
  close:   (id: PathId, data: unknown): Promise<AxiosResponse<VotacionDeCabCerrada>> => api.post(`/cab/changes/${id}/close`, data),
}
// ── Incident Assignment ML ────────────────────────────────────────────────────
export const incidentAssignmentApi = {
  stats:          (): Promise<AxiosResponse<SdEstadisticasDeAsignacion>> => api.get('/sd/assignment/stats'),
}
// ── Change Rollout ────────────────────────────────────────────────────────────
export const changeRolloutApi = {
  listPlans:      (changeId: PathId): Promise<AxiosResponse<PlanDeDespliegue[]>> => api.get(`/sd/changes/${changeId}/rollout-plans`),
  createPlan:     (changeId: PathId, data: unknown): Promise<AxiosResponse<PlanDeDespliegue>> => api.post(`/sd/changes/${changeId}/rollout-plans`, data),
  approvePlan:    (id: PathId): Promise<AxiosResponse<PlanDeDespliegue>> => api.post(`/sd/changes/rollout-plans/${id}/approve`),
  advancePhase:   (id: PathId, data: unknown): Promise<AxiosResponse<PlanDeDespliegue>> => api.post(`/sd/changes/rollout-plans/${id}/advance-phase`, data),
  // Sin cuerpo: con `{}` FastAPI simula una carga vacia en vez del plan guardado.
  simulatePlan:   (changeId: PathId, planId: PathId): Promise<AxiosResponse<SimulacionDePlan>> => api.post(`/sd/changes/${changeId}/rollout-plans/${planId}/simulate`),
  rollback:       (changeId: PathId, data: unknown): Promise<AxiosResponse<VueltaAtrasDeCambio>> => api.post(`/sd/changes/${changeId}/rollback`, data),
}
// ── Service Desk Config ───────────────────────────────────────────────────────
export const sdMetricsApi = {
  itil:             (params?: QueryParams): Promise<AxiosResponse<SdMetricasItil>> => api.get('/sd/metrics/itil', { params }),
  agentPerformance: (params?: QueryParams): Promise<AxiosResponse<SdRendimientoDeAgente[]>> => api.get('/sd/metrics/agent-performance', { params }),
}
export const sdCatalogApi = {
  list:           (): Promise<AxiosResponse<SdCategoriaDeCatalogo[]>>         => api.get('/sd/catalog'),
  createCategory: (data: unknown): Promise<AxiosResponse<SdIdNombre>>     => api.post('/sd/catalog/categories', data),
  updateCategory: (id: PathId, data: unknown): Promise<AxiosResponse<SdIdNombre & { translations_outdated?: number }>> => api.patch(`/sd/catalog/categories/${id}`, data),
  deleteCategory: (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/catalog/categories/${id}`),
  createService:  (data: unknown): Promise<AxiosResponse<SdIdNombre>>     => api.post('/sd/catalog/services', data),
  updateService:  (id: PathId, data: unknown): Promise<AxiosResponse<SdOk & { translations_outdated?: number }>> => api.patch(`/sd/catalog/services/${id}`, data),
  deleteService:  (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/catalog/services/${id}`),
  // PENDIENTE 90: el aprovisionamiento automático de un servicio (`smart_catalog.py`; `step_types` los da el servidor).
  provisioning:     (id: PathId): Promise<AxiosResponse<SdAprovisionamiento>> => api.get(`/sd/catalog/smart/services/${id}/provisioning`),
  saveProvisioning: (id: PathId, data: SdConfigDeAprovisionamiento): Promise<AxiosResponse<{ service_item_id: string; status: string }>> => api.put(`/sd/catalog/smart/services/${id}/provisioning`, data),
  // PENDIENTE 90 (18-12-2026): ejecutarlo a mano sobre un ticket de ese servicio (botón de la ficha del ticket).
  provision:        (id: PathId, ticketId: string): Promise<AxiosResponse<SdAprovisionamientoEjecutado>> => api.post(`/sd/catalog/smart/services/${id}/provision`, { ticket_id: ticketId }),
}
export const sdSlaPoliciesApi = {
  // Las dos rutas escritas enteras: el comprobador de rutas del frontal no
  // resuelve un segmento variable en medio («assign/${tipo}/…»).
  assign: (tipo: 'client' | 'contract', id: string, slaPolicyId: string | null): Promise<AxiosResponse<SdAsignacionSla>> =>
    tipo === 'client'
      ? api.patch(`/sd/sla-policies/assign/client/${id}`, { sla_policy_id: slaPolicyId })
      : api.patch(`/sd/sla-policies/assign/contract/${id}`, { sla_policy_id: slaPolicyId }),
  list:   (): Promise<AxiosResponse<SdPoliticaSla[]>>         => api.get('/sd/sla-policies'),
  create: (data: unknown): Promise<AxiosResponse<SdIdNombre>>     => api.post('/sd/sla-policies', data),
  update: (id: PathId, data: unknown): Promise<AxiosResponse<SdIdNombre>> => api.patch(`/sd/sla-policies/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/sla-policies/${id}`),
}
export const sdEscalationApi = {
  list:   (): Promise<AxiosResponse<SdReglaDeEscalado[]>> => api.get('/sd/escalation-rules'),
  create: (data: unknown): Promise<AxiosResponse<SdOkConId>> => api.post('/sd/escalation-rules', data),
  update: (id: string, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/escalation-rules/${id}`, data),
  delete: (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/escalation-rules/${id}`),
  logs:   (limit = ESCALATION_LOGS_LIMIT): Promise<AxiosResponse<SdDisparoDeEscalado[]>> => api.get('/sd/escalation-rules/logs', { params: { limit } }),
}
export const sdNotificationTemplatesApi = {
  list:    (): Promise<AxiosResponse<SdAviso[]>> => api.get('/sd/notification-templates'),
  save:    (code: string, lang: string, data: unknown): Promise<AxiosResponse<SdAvisoGuardado>> => api.put(`/sd/notification-templates/${code}/${lang}`, data),
  restore: (code: string, lang: string): Promise<AxiosResponse<SdAvisoGuardado>> => api.delete(`/sd/notification-templates/${code}/${lang}`),
  preview: (data: unknown): Promise<AxiosResponse<SdVistaPreviaDeAviso>> => api.post('/sd/notification-templates/preview', data),
}
export const sdChangePlanningApi = {
  calendar:        (desde: string, hasta: string): Promise<AxiosResponse<SdCalendarioDeCambios>> => api.get('/sd/change-calendar', { params: { desde, hasta } }),
  blackouts:       (): Promise<AxiosResponse<SdCongelacion[]>> => api.get('/sd/change-blackouts'),
  createBlackout:  (data: unknown): Promise<AxiosResponse<SdCongelacion>> => api.post('/sd/change-blackouts', data),
  updateBlackout:  (id: string, data: unknown): Promise<AxiosResponse<SdCongelacion>> => api.put(`/sd/change-blackouts/${id}`, data),
  deleteBlackout:  (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/change-blackouts/${id}`),
  releases:        (): Promise<AxiosResponse<SdVersionDeCambios[]>> => api.get('/sd/releases'),
  createRelease:   (data: unknown): Promise<AxiosResponse<SdVersionDeCambios>> => api.post('/sd/releases', data),
  updateRelease:   (id: string, data: unknown): Promise<AxiosResponse<SdVersionDeCambios>> => api.put(`/sd/releases/${id}`, data),
  deleteRelease:   (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/releases/${id}`),
  cab:             (changeId: string | number): Promise<AxiosResponse<SdComiteDeCambio>> => api.get(`/sd/changes/${changeId}/cab/workflow`),
  vote:            (changeId: string | number, data: unknown): Promise<AxiosResponse<SdVotoDeComite>> => api.post(`/sd/changes/${changeId}/cab/vote`, data),
}
export const sdOnCallApi = {
  schedules:      (): Promise<AxiosResponse<SdCalendarioDeGuardia[]>> => api.get('/sd/oncall/schedules'),
  createSchedule: (data: unknown): Promise<AxiosResponse<SdIdNombre>> => api.post('/sd/oncall/schedules', data),
  updateSchedule: (id: string, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/oncall/schedules/${id}`, data),
  deleteSchedule: (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/oncall/schedules/${id}`),
  addShift:       (scheduleId: string, data: unknown): Promise<AxiosResponse<SdIdCreado>> => api.post(`/sd/oncall/schedules/${scheduleId}/entries`, data),
  deleteShift:    (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/oncall/entries/${id}`),
  current:        (): Promise<AxiosResponse<SdDeGuardiaAhora[]>> => api.get('/sd/oncall/current'),
}
export const sdMonitoringApi = {
  alerts: (limit = MONITORING_ALERTS_LIMIT): Promise<AxiosResponse<SdAlertaDeMonitor[]>> => api.get('/sd/events/alerts', { params: { limit } }),
}
export const sdStatusPageApi = {
  link:            (): Promise<AxiosResponse<SdEnlaceDePaginaDeEstado>> => api.get('/sd/status-page/link'),
  components:      (): Promise<AxiosResponse<SdComponenteDeEstado[]>> => api.get('/sd/status-page/components'),
  createComponent: (data: unknown): Promise<AxiosResponse<SdIdNombre>> => api.post('/sd/status-page/components', data),
  updateComponent: (id: string, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/status-page/components/${id}`, data),
  deleteComponent: (id: string): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/status-page/components/${id}`),
  incidencias:     (id: string): Promise<AxiosResponse<SdIncidenciaDeEstado[]>> => api.get(`/sd/status-page/components/${id}/incidents`),
  actualizarIncidencia: (id: string, data: { status: string; message: string }): Promise<AxiosResponse<SdOk>> => api.post(`/sd/status-page/incidents/${id}/updates`, data),
  declare:         (id: string, data: unknown): Promise<AxiosResponse<SdIdCreado>> => api.post(`/sd/status-page/components/${id}/incidents`, data),
}
export const sdApprovalsApi = {
  mine:   (): Promise<AxiosResponse<SdAprobacionPendiente[]>> => api.get('/sd/approvals/mine'),
  decide: (ticketId: string, data: unknown): Promise<AxiosResponse<SdAprobacionDeTicket>>   => api.post(`/sd/tickets/${ticketId}/approval`, data),
}
export const sdInboundApi = {
  messages: (limit = INBOUND_MESSAGES_LIMIT): Promise<AxiosResponse<SdCorreoEntrante[]>> => api.get('/sd/inbound/messages', { params: { limit } }),
  test:     (): Promise<AxiosResponse<SdPruebaDeBuzon>> => api.post('/sd/inbound/test'),
  run:      (): Promise<AxiosResponse<SdLecturaDeBuzon>> => api.post('/sd/inbound/run'),
}
export const sdGroupsApi = {
  list:         (): Promise<AxiosResponse<SdGrupo[]>>         => api.get('/sd/groups'),
  create:       (data: unknown): Promise<AxiosResponse<SdIdNombre>>     => api.post('/sd/groups', data),
  update:       (id: PathId, data: unknown): Promise<AxiosResponse<SdIdNombre>> => api.patch(`/sd/groups/${id}`, data),
  delete:       (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/groups/${id}`),
  addMember:    (gid: PathId, uid: PathId): Promise<AxiosResponse<SdOk>> => api.post(`/sd/groups/${gid}/members/${uid}`),
  removeMember: (gid: PathId, uid: PathId): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/groups/${gid}/members/${uid}`),
}
export const sdTemplatesApi = {
  list:   (params?: { incluir_inactivas?: boolean }): Promise<AxiosResponse<SdPlantillaDeTicket[]>> => api.get('/sd/ticket-templates', { params }),
  create: (data: unknown): Promise<AxiosResponse<SdIdNombre>>     => api.post('/sd/ticket-templates', data),
  update: (id: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/ticket-templates/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<SdOk & { message: string }>>       => api.delete(`/sd/ticket-templates/${id}`),
}
export const sdCannedApi = {
  list:   (params?: QueryParams): Promise<AxiosResponse<SdRespuestaRapida[]>>   => api.get('/sd/canned-responses', { params }),
  create: (data: unknown): Promise<AxiosResponse<SdRespuestaRapidaCompacta>>     => api.post('/sd/canned-responses', data),
  update: (id: PathId, data: unknown): Promise<AxiosResponse<SdRespuestaRapidaCompacta>> => api.patch(`/sd/canned-responses/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<SdOk & { message: string }>>       => api.delete(`/sd/canned-responses/${id}`),
}
export const sdAnnouncementsApi = {
  list:   (): Promise<AxiosResponse<SdAnuncio[]>>     => api.get('/sd/announcements'),
  create: (data: unknown): Promise<AxiosResponse<{ id: string }>> => api.post('/sd/announcements', data),
  // 17-11-2026: corregir un aviso; si cambia el texto, sus traducciones quedan desactualizadas.
  update: (id: PathId, data: unknown): Promise<AxiosResponse<{ id: string; translations_outdated: number }>> => api.patch(`/sd/announcements/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<SdOk>>   => api.delete(`/sd/announcements/${id}`),
}
export const sdRoutingApi = {
  list:                (): Promise<AxiosResponse<SdReglaDeEnrutado[]>> => api.get('/sd/routing-rules'),
  create:              (data: unknown): Promise<AxiosResponse<SdIdNombre>> => api.post('/sd/routing-rules', data),
  update:              (id: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/routing-rules/${id}`, data),
  delete:              (id: PathId): Promise<AxiosResponse<SdOk>> => api.delete(`/sd/routing-rules/${id}`),
  majorIncidents:      (): Promise<AxiosResponse<SdIncidenteMayor[]>> => api.get('/sd/major-incidents'),
  majorIncident:       (id: PathId): Promise<AxiosResponse<SdFichaDeIncidenteMayor>> => api.get(`/sd/major-incidents/${id}`),
  updateMajorIncident: (id: PathId, data: unknown): Promise<AxiosResponse<SdIncidenteMayor>> => api.patch(`/sd/major-incidents/${id}`, data),
  createMajorIncident: (data: unknown): Promise<AxiosResponse<SdIncidenteMayor>> => api.post('/sd/major-incidents', data),
}
export const sdKbApi = {
  list:        (params?: QueryParams): Promise<AxiosResponse<SdArticuloKb[]>>   => api.get('/sd/kb', { params }),
  get:         (id: PathId): Promise<AxiosResponse<SdArticuloKbDetalle>>        => api.get(`/sd/kb/${id}`),
  create:      (data: unknown): Promise<AxiosResponse<SdArticuloCreado>>     => api.post('/sd/kb', data),
  update:      (id: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/kb/${id}`, data),
  delete:      (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/kb/${id}`),
  submit:      (id: PathId): Promise<AxiosResponse<SdRevisionKb>>       => api.post(`/sd/kb/${id}/submit`),
  review:      (id: PathId, data: unknown): Promise<AxiosResponse<SdRevisionKb>> => api.post(`/sd/kb/${id}/review`, data),
  knownErrors:        (): Promise<AxiosResponse<SdErrorConocido[]>>     => api.get('/sd/known-errors'),
  knownErrorTickets:  (id: PathId): Promise<AxiosResponse<SdTicketDeErrorConocido[]>>   => api.get(`/sd/known-errors/${id}/tickets`),
  // Calidad de la base (revisión 2026-11)
  quality:            (): Promise<AxiosResponse<SdCalidadKb>>     => api.get('/sd/kb/quality'),
  runQuality:         (): Promise<AxiosResponse<SdPasadaKb>>     => api.post('/sd/kb/quality/run'),
  createCorrection:   (data: { question: string; answer: string; is_public?: boolean; gap_id?: string }): Promise<AxiosResponse<{ id: string }>> => api.post('/sd/kb/corrections', data),
  updateCorrection:   (id: string, data: { question?: string; answer?: string; is_public?: boolean }): Promise<AxiosResponse<{ id: string }>> => api.put(`/sd/kb/corrections/${id}`, data),
  versions:           (id: PathId): Promise<AxiosResponse<SdVersionDeArticulo[]>> => api.get(`/sd/kb/${id}/versions`),
  rollback:           (id: PathId, version: number): Promise<AxiosResponse<SdOk>> => api.post(`/sd/kb/${id}/rollback/${version}`),
  setCorrectionStatus: (id: string, status: string): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/kb/corrections/${id}`, { status }),
  setGapStatus:       (id: string, status: string): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/kb/gaps/${id}`, { status }),
  // 23-11-2026: preguntas sin respuesta como tareas (responsable, plazo, seguimiento, tarea y artículo).
  gapFollowUp:        (id: string, data: { owner_id?: string | null; due_date?: string | null; follow_status?: string }): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/kb/gaps/${id}/seguimiento`, data),
  gapToTask:          (id: string, data: { project_id: string; owner_id?: string | null; due_date?: string | null }): Promise<AxiosResponse<SdOk>> => api.post(`/sd/kb/gaps/${id}/tarea`, data),
  gapArticle:         (id: string, article_id: string | null): Promise<AxiosResponse<SdOk>> => api.put(`/sd/kb/gaps/${id}/articulo`, { article_id }),
  setFindingStatus:   (id: string, status: string): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/kb/findings/${id}`, { status }),
}
// ── SD Workflow Designer ──────────────────────────────────────────────────────
export const sdWorkflowDesignerApi = {
  templates:      (): Promise<AxiosResponse<SdPlantillaDeFlujo[]>> => api.get('/sd/workflow-designer/templates'),
  blueprints:     (params?: QueryParams): Promise<AxiosResponse<SdBlueprint[]>> => api.get('/sd/workflow-designer/blueprints', { params }),
  blueprint:      (id: PathId): Promise<AxiosResponse<SdDetalleDeBlueprint>> => api.get(`/sd/workflow-designer/blueprints/${id}`),
  createBlueprint:(data: unknown): Promise<AxiosResponse<SdBlueprint>> => api.post('/sd/workflow-designer/blueprints', data),
  createVersion:  (id: PathId, data: unknown): Promise<AxiosResponse<SdVersionDeBlueprint>> => api.post(`/sd/workflow-designer/blueprints/${id}/versions`, data),
  publish:        (id: PathId, version: PathId): Promise<AxiosResponse<SdBlueprintPublicado>> => api.post(`/sd/workflow-designer/blueprints/${id}/publish/${version}`),
  validate:       (data: unknown): Promise<AxiosResponse<SdValidacionDeFlujo>> => api.post('/sd/workflow-designer/validate', data),
  clone:          (id: PathId, data: unknown): Promise<AxiosResponse<SdBlueprint>> => api.post(`/sd/workflow-designer/blueprints/${id}/clone`, data),
  archive:        (id: PathId): Promise<AxiosResponse<SdBlueprintArchivado>> => api.delete(`/sd/workflow-designer/blueprints/${id}`),
  // Runtime
  startRun:       (id: PathId, data: unknown): Promise<AxiosResponse<SdDetalleDeEjecucion>> => api.post(`/sd/workflow-designer/blueprints/${id}/runs`, data),
  runs:           (params?: QueryParams): Promise<AxiosResponse<SdEjecucionDeFlujo[]>> => api.get('/sd/workflow-designer/runs', { params }),
  run:            (rid: PathId): Promise<AxiosResponse<SdDetalleDeEjecucion>> => api.get(`/sd/workflow-designer/runs/${rid}`),
  resumeRun:      (rid: PathId, data: unknown): Promise<AxiosResponse<SdDetalleDeEjecucion>> => api.post(`/sd/workflow-designer/runs/${rid}/resume`, data),
  cancelRun:      (rid: PathId, reason: string): Promise<AxiosResponse<SdEjecucionCancelada>> => api.post(`/sd/workflow-designer/runs/${rid}/cancel`, { reason }),
}
