// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { Definicion } from '../../lib/formularios/evaluar'
import type { CatalogoDeCorreo, ClaveDeApi, ClaveDeApiCreada, ConfigJiraDelHub, CambioDeFlujo, ConfigSso, CorreoEnviado, EjecucionDeFlujo, EnvioDeCorreo, FlujoDeAutomatizacion, ResultadoDeEjecutarFlujo, IntegracionDesactivada, IntegracionGuardada, IntegracionOAuth, LlamadaDeWebhook, PaginaDeAuditoria, PruebaDeJira, PruebaDeMensajeria, ReintentosDePaso, SincronizacionDeIntegracion, SolicitudRgpd, SolicitudRgpdCreada, LimitacionRgpd, SolicitudRgpdProcesada, ValidacionSso, VerificacionDeCadena, WebhookEntrante, WebhookEntranteCreado } from './tipos'
import type { ConfirmacionOk } from './tipos-alm'
import type { ComprobacionSod, EventoDeAuditoriaGrc, ExplicacionDeAcceso, InformeDeCumplimiento, PermisoGrcActualizado, PermisosGrc, ReglaSod, ViolacionSod } from './tipos-grc'
import type { AplicacionOAuth, AvisoDeTeams, CalendarioM365Leido, CatalogoDeAutomatizaciones, ConfigJira, EjecucionDeRegla, EntregaDeWebhook, EnvioAJira, EstadoM365, EventoDeWebhook, HitosEnCalendarioM365, IssuesDeJira, MetaDeLista, OkConMensaje, PlantillaDeRegla, PruebaDeConexionJira, ReglaDeAutomatizacion, SecretoDeWebhookJira, SecretoRotado, SimulacionDeRegla, SincronizacionDesdeJira, TareaVinculadaAJira, TrabajoEnCola, WebhookSaliente } from './tipos-plataforma'
import type { EnvioDeFormulario, FormularioPublico } from './tipos-documentos'
import api, { type PathId, type QueryParams } from './_core'

export const integrationsApi = {
  // Auditoria 2026-08 (hallazgo 37): estas dos apuntaban a
  // `POST /integrations/export/...`, rutas que no existen en ningun router, asi
  // que los dos botones de la pantalla de exportaciones devolvian 404. El
  // export de imputaciones si existia con otro verbo y otra ruta; el de
  // proyectos hubo que anadirlo (`/analytics/exports/projects-csv`).
  exportImputations: (params: unknown): Promise<AxiosResponse<Blob>> => api.get('/analytics/exports/imputations-csv', { params, responseType: 'blob' }),
  exportProjects:    (params: unknown): Promise<AxiosResponse<Blob>> => api.get('/analytics/exports/projects-csv', { params, responseType: 'blob' }),
  // Importa issues de Jira como tareas del proyecto (revisión 2026-11: llamaba a
  // una ruta que espera el id de una configuración y siempre daba 404).
}
// ── GRC ───────────────────────────────────────────────────────────────────────
export const grcApi = {
  permissions:      (): Promise<AxiosResponse<PermisosGrc>>                           => api.get('/grc/permissions'),
  seedPermissions:  (): Promise<AxiosResponse<{ ok: boolean; message: string }>>                           => api.post('/grc/permissions/seed'),
  updatePermission: (role: PathId, module: PathId, action: PathId, data: unknown): Promise<AxiosResponse<PermisoGrcActualizado>> => api.patch(`/grc/permissions/${role}/${module}/${action}`, data),
  sodRules:         (): Promise<AxiosResponse<ReglaSod[]>>                           => api.get('/grc/sod-rules'),
  createSodRule:    (data: unknown): Promise<AxiosResponse<ReglaSod>>                       => api.post('/grc/sod-rules', data),
  updateSodRule:    (id: PathId, data: unknown): Promise<AxiosResponse<ReglaSod>>                   => api.patch(`/grc/sod-rules/${id}`, data),
  deleteSodRule:    (id: PathId): Promise<AxiosResponse<{ ok: boolean }>>                         => api.delete(`/grc/sod-rules/${id}`),
  sodCheck:         (): Promise<AxiosResponse<ComprobacionSod>>                           => api.get('/grc/sod-check'),
  violations:       (params?: QueryParams): Promise<AxiosResponse<ViolacionSod[]>>                     => api.get('/grc/violations', { params }),
  resolveViolation: (id: PathId, data: unknown): Promise<AxiosResponse<ViolacionSod>>                   => api.patch(`/grc/violations/${id}/resolve`, data),
  auditLog:         (params?: QueryParams): Promise<AxiosResponse<EventoDeAuditoriaGrc[]>>                     => api.get('/grc/audit-log', { params }),
  // Revisión 2026-11: explicador de accesos.
  explainAccess:    (params: { user_id: string; permission: string; project_id?: string }): Promise<AxiosResponse<ExplicacionDeAcceso>> => api.get('/grc/access-explainer', { params }),
  explainerPermissions: (): Promise<AxiosResponse<string[]>> => api.get('/grc/access-explainer/permissions'),
  complianceReport: (): Promise<AxiosResponse<InformeDeCumplimiento>>                           => api.get('/grc/compliance-report'),
  complianceReportSigned: (): Promise<AxiosResponse<Blob>>                     => api.get('/grc/compliance-report', { params: { signed: true }, responseType: 'blob' }),
}
// ── Automations ───────────────────────────────────────────────────────────────
export const automationsApi = {
  list:       (): Promise<AxiosResponse<ReglaDeAutomatizacion[]>> => api.get('/automations'),
  templates:  (): Promise<AxiosResponse<PlantillaDeRegla[]>> => api.get('/automations/templates/list'),
  create:     (data: unknown): Promise<AxiosResponse<ReglaDeAutomatizacion>> => api.post('/automations', data),
  update:     (id: PathId, data: unknown): Promise<AxiosResponse<ReglaDeAutomatizacion>> => api.patch(`/automations/${id}`, data),
  delete:     (id: PathId): Promise<AxiosResponse<OkConMensaje>> => api.delete(`/automations/${id}`),
  test:       (id: PathId): Promise<AxiosResponse<SimulacionDeRegla>> => api.post(`/automations/${id}/test`),
  executions: (id: PathId): Promise<AxiosResponse<EjecucionDeRegla[]>> => api.get(`/automations/${id}/executions`),
  catalog:    (): Promise<AxiosResponse<CatalogoDeAutomatizaciones>> => api.get('/automations/catalog'),
}
// D-08 (30-11-2026): los flujos multipaso son de `/billing-reports/automation-workflows`.
// Antes se pedía `/automation-workflows`, que era un segundo montaje de las REGLAS de
// automatización (otra forma de dato): la lista de Enterprise salía con reglas.
export const autoWorkflowsApi = {
  list:   (): Promise<AxiosResponse<FlujoDeAutomatizacion[]>> => api.get('/billing-reports/automation-workflows'),
  // PENDIENTE 90 (18-12-2026): nombre, descripción y estado, y los reintentos de cada paso.
  update: (id: PathId, data: CambioDeFlujo): Promise<AxiosResponse<FlujoDeAutomatizacion>> => api.patch(`/billing-reports/automation-workflows/${id}`, data),
  updateRetries: (id: PathId, stepId: PathId, data: ReintentosDePaso): Promise<AxiosResponse<{ ok: boolean; retry: ReintentosDePaso }>> =>
    api.patch(`/billing-reports/automation-workflows/${id}/steps/${stepId}/retries`, data),
  // PENDIENTE 90 (18-12-2026): la lista de flujos de Enterprise → Webhooks los ejecuta, borra y enseña su historial.
  run:    (id: PathId): Promise<AxiosResponse<ResultadoDeEjecutarFlujo>> => api.post(`/billing-reports/automation-workflows/${id}/run`, {}),
  delete: (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/billing-reports/automation-workflows/${id}`),
  executions: (id: PathId): Promise<AxiosResponse<EjecucionDeFlujo[]>> => api.get(`/billing-reports/automation-workflows/${id}/executions`),
}
// ── Enterprise ────────────────────────────────────────────────────────────────
export const webhooksApi = {
  list:   (): Promise<AxiosResponse<WebhookEntrante[]>> => api.get('/webhooks'),
  create: (data: unknown): Promise<AxiosResponse<WebhookEntranteCreado>> => api.post('/webhooks', data),
  delete: (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/webhooks/${id}`),
  rotate: (id: PathId): Promise<AxiosResponse<{ ok: boolean; endpoint: string }>> => api.post(`/webhooks/${id}/rotate`),
  logs:   (id: PathId): Promise<AxiosResponse<LlamadaDeWebhook[]>> => api.get(`/webhooks/${id}/logs`),
}
export const gdprApi = {
  /** Paginado en el servidor (`page`/`page_size`); el total llega en `meta.total`. */
  list:    (params?: QueryParams): Promise<AxiosResponse<SolicitudRgpd[]>> => api.get('/gdpr/requests', { params }),
  create:  (data: unknown): Promise<AxiosResponse<SolicitudRgpdCreada>> => api.post('/gdpr/requests', data),
  process: (id: PathId): Promise<AxiosResponse<SolicitudRgpdProcesada>> => api.post(`/gdpr/requests/${id}/process`),
  // Revisión GRC 16-11-2026: rechazo motivado y descarga de la copia de datos.
  reject:  (id: PathId, reason: string): Promise<AxiosResponse<{ ok: boolean; status: string }>> => api.post(`/gdpr/requests/${id}/reject`, { reason }),
  exportFile: (id: PathId): Promise<AxiosResponse<Blob>> => api.get(`/gdpr/requests/${id}/export`, { responseType: 'blob' }),
  // Migración 263 (PENDIENTE 7): limitaciones del tratamiento (art. 18) y su levantamiento motivado.
  restrictions: (vigentes = true): Promise<AxiosResponse<LimitacionRgpd[]>> => api.get('/gdpr/restrictions', { params: { vigentes } }),
  liftRestriction: (id: PathId, reason: string): Promise<AxiosResponse<{ ok: boolean }>> => api.post(`/gdpr/restrictions/${id}/lift`, { reason }),
}
export const emailApi = {
  catalog:        (): Promise<AxiosResponse<CatalogoDeCorreo>> => api.get('/email/templates'),
  logs:           (params?: { limit?: number; status?: string }): Promise<AxiosResponse<EnvioDeCorreo[]>> => api.get('/email/logs', { params }),
  send:           (data: unknown): Promise<AxiosResponse<CorreoEnviado>> => api.post('/email/send', data),
  createTemplate: (data: unknown): Promise<AxiosResponse<{ ok: boolean; id: string }>> => api.post('/email/templates', data),
  updateTemplate: (id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean; id: string }>> => api.patch(`/email/templates/${id}`, data),
  deleteTemplate: (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/email/templates/${id}`),
}
export const oauthIntegrationsApi = {
  list:   (): Promise<AxiosResponse<IntegracionOAuth[]>> => api.get('/oauth-integrations'),
  create: (data: unknown): Promise<AxiosResponse<IntegracionGuardada>> => api.post('/oauth-integrations', data),
  delete: (id: PathId): Promise<AxiosResponse<IntegracionDesactivada>> => api.delete(`/oauth-integrations/${id}`),
  sync:   (id: PathId, data: unknown): Promise<AxiosResponse<SincronizacionDeIntegracion>> => api.post(`/oauth-integrations/${id}/sync`, data),
}
export const enterpriseApi = {
  auditLog:                (params?: QueryParams): Promise<AxiosResponse<PaginaDeAuditoria>> => api.get('/enterprise/audit-log', { params }),
  // Revisión 2026-11: cadena a prueba de manipulación.
  verifyAuditChain:        (params?: { expected_seq?: number; expected_hash?: string }): Promise<AxiosResponse<VerificacionDeCadena>> => api.get('/enterprise/audit-log/chain/verify', { params }),
  exportAuditChain:        (): Promise<AxiosResponse<Blob>> => api.get('/enterprise/audit-log/chain/export', { responseType: 'blob' }),
  ssoList:                 (): Promise<AxiosResponse<ConfigSso[]>> => api.get('/enterprise/sso'),
  ssoCreate:               (data: unknown): Promise<AxiosResponse<ConfigSso>> => api.post('/enterprise/sso', data),
  ssoUpdate:               (id: PathId, data: unknown): Promise<AxiosResponse<ConfigSso>> => api.patch(`/enterprise/sso/${id}`, data),
  ssoDelete:               (id: PathId): Promise<AxiosResponse<{ ok: boolean; message: string }>> => api.delete(`/enterprise/sso/${id}`),
  ssoTest:                 (id: PathId): Promise<AxiosResponse<ValidacionSso>> => api.post(`/enterprise/sso/${id}/test`),
  ssoGroups:               (id: PathId): Promise<AxiosResponse<{ items: { id: string; name: string }[]; truncated: boolean }>> => api.get(`/enterprise/sso/${id}/groups`),
  // Segunda auditoría 2026-11 (#22): webhooks salientes y sus entregas en una sola llamada.
  outboundWebhooks:        (): Promise<AxiosResponse<WebhookSaliente[]>> => api.get('/enterprise/webhooks'),
  // Auditoría 22-11-2026 (A44): reactivar un webhook suspendido por el cortacircuitos.
  reactivateWebhook:       (id: PathId): Promise<AxiosResponse<WebhookSaliente>> => api.post(`/enterprise/webhooks/${id}/reactivate`),
  // 17-12-2026 (PENDIENTE 88): alta, edición, prueba y borrado; el servidor ya los tenía.
  createWebhook:           (d: unknown): Promise<AxiosResponse<WebhookSaliente>> => api.post('/enterprise/webhooks', d),
  updateWebhook:           (id: PathId, d: unknown): Promise<AxiosResponse<WebhookSaliente>> => api.patch(`/enterprise/webhooks/${id}`, d),
  deleteWebhook:           (id: PathId): Promise<AxiosResponse<unknown>> => api.delete(`/enterprise/webhooks/${id}`),
  testWebhook:             (id: PathId): Promise<AxiosResponse<{ ok: boolean; status_code?: number | null; duration_ms?: number | null; error?: string | null }>> => api.post(`/enterprise/webhooks/${id}/test`),
  outboundWebhookEvents:   (): Promise<AxiosResponse<EventoDeWebhook[]>> => api.get('/enterprise/webhooks/events'),
  webhookDeliveries:       (params?: { webhook_id?: string; event?: string; success?: boolean; page?: number; page_size?: number }): Promise<AxiosResponse<EntregaDeWebhook[]> & { meta?: MetaDeLista }> => api.get('/enterprise/webhooks/deliveries', { params }),
}
export const integrationsHubApi = {
  testSlack:  (data: unknown): Promise<AxiosResponse<PruebaDeMensajeria>> => api.post('/integrations-hub/slack/test', data),
  testTeams:  (data: unknown): Promise<AxiosResponse<PruebaDeMensajeria>> => api.post('/integrations-hub/teams/test', data),
  testJira:   (data: unknown): Promise<AxiosResponse<PruebaDeJira>> => api.post('/integrations-hub/jira/test', data),
  // Segunda auditoría 2026-11 (#23): Jira usa la conexión única de la organización.
  jiraConfig:       (): Promise<AxiosResponse<ConfigJiraDelHub>> => api.get('/integrations-hub/jira/config'),
  saveJiraConfig:   (data: { name?: string; base_url: string; email: string; api_token?: string; project_key?: string }): Promise<AxiosResponse<ConfigJiraDelHub>> => api.put('/integrations-hub/jira/config', data),
  deleteJiraConfig: (): Promise<AxiosResponse<IntegracionDesactivada>> => api.delete('/integrations-hub/jira/config'),
  syncJira:         (): Promise<AxiosResponse<SincronizacionDeIntegracion>> => api.post('/integrations-hub/jira/sync'),
}
export const apiKeysApi = {
  list:   (): Promise<AxiosResponse<ClaveDeApi[]>> => api.get('/bookings/api-keys'),
  create: (data: unknown): Promise<AxiosResponse<ClaveDeApiCreada>> => api.post('/bookings/api-keys', data),
  delete: (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/bookings/api-keys/${id}`),
}
// ── Jira Integration ─────────────────────────────────────────────────────────
export const jiraApi = {
  config:     (): Promise<AxiosResponse<ConfigJira>> => api.get('/jira/config'),
  saveConfig: (data: unknown): Promise<AxiosResponse<OkConMensaje>> => api.post('/jira/config', data),
  issues:     (): Promise<AxiosResponse<IssuesDeJira>> => api.get('/jira/issues'),
  linked:     (): Promise<AxiosResponse<TareaVinculadaAJira[]>> => api.get('/jira/linked'),
  test:       (): Promise<AxiosResponse<PruebaDeConexionJira>> => api.get('/jira/test'),
  sync:       (data: unknown): Promise<AxiosResponse<SincronizacionDesdeJira>> => api.post('/jira/sync', data),
  // JiraPushIn exige project_id (sin cuerpo daba 422). Con cola responde 202
  // `{status: 'queued'}`; sin cola `{created, skipped, errors}`.
  push:       (data: { project_id: string; jira_project_key?: string; dry_run?: boolean }): Promise<AxiosResponse<EnvioAJira | TrabajoEnCola>> => api.post('/jira/push', data),
  // Auditoria 2026-11 (#14, backend): secreto del webhook POR ORGANIZACION; solo
  // admin; el servidor lo devuelve una unica vez (rotarlo invalida el anterior).
  rotarSecretoWebhook: (): Promise<AxiosResponse<SecretoDeWebhookJira>> => api.post('/jira/webhook-secret'),
}
// ── Public Forms ──────────────────────────────────────────────────────────────
export const formsApi = {
  list:        (): Promise<AxiosResponse<FormularioPublico[]>> => api.get('/forms'),
  create:      (data: unknown): Promise<AxiosResponse<FormularioPublico>> => api.post('/forms', data),
  update:      (id: PathId, data: unknown): Promise<AxiosResponse<FormularioPublico>> => api.patch(`/forms/${id}`, data),
  submissions: (id: PathId, params?: { page?: number; page_size?: number }): Promise<AxiosResponse<EnvioDeFormulario[]> & { meta?: MetaDeLista }> => api.get(`/forms/${id}/submissions`, { params }),
  delete:      (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/forms/${id}`),
  // Cierre de F7 (docs/AUDITORIAS.md §16.8): propuesta de traducción de los campos adicionales (no guarda).
  traducir:    (data: { formulario: Definicion; origen?: string; idiomas?: string[]; usar_servicio?: boolean }): Promise<AxiosResponse<{ definicion: Definicion; informe: { origen?: string; servicio: string | null; idiomas: Record<string, { catalogo: number; servicio: number; pendientes: number }> } }>> =>
    api.post('/forms/traducir', data),
}
// ── Developer Apps ────────────────────────────────────────────────────────────
export const developerAppsApi = {
  list:         (): Promise<AxiosResponse<AplicacionOAuth[]>> => api.get('/developer/apps'),
  create:       (data: unknown): Promise<AxiosResponse<AplicacionOAuth>> => api.post('/developer/apps', data),
  update:       (id: PathId, data: unknown): Promise<AxiosResponse<AplicacionOAuth>> => api.patch(`/developer/apps/${id}`, data),
  rotateSecret: (id: PathId): Promise<AxiosResponse<SecretoRotado>> => api.post(`/developer/apps/${id}/rotate-secret`),
  delete:       (id: PathId): Promise<AxiosResponse<OkConMensaje>> => api.delete(`/developer/apps/${id}`),
}
// ── M365 ──────────────────────────────────────────────────────────────────────
export const m365Api = {
  status:         (): Promise<AxiosResponse<EstadoM365>> => api.get('/m365/status'),
  syncCalendar:   (upn: PathId, days: number): Promise<AxiosResponse<CalendarioM365Leido>> => api.post('/m365/calendar/sync', null, { params: { user_upn: upn, days } }),
  syncMilestones: (data: unknown): Promise<AxiosResponse<HitosEnCalendarioM365>> => api.post('/m365/calendar/sync-milestones', data),
  teamsNotify:    (data: unknown): Promise<AxiosResponse<AvisoDeTeams>> => api.post('/m365/teams/notify', data),
}
