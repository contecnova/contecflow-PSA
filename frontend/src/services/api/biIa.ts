// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { ConfirmacionOk } from './tipos-alm'
import type { EstimacionDeEsfuerzo, SugerenciaDeAsignacion } from './tipos-rendimiento'
import type { AccesoBi, CambioDeReaccionBi, CatalogoIa, ComentarioBi, DiagnosticoIa, EjecucionDeGobiernoBi, EnrutadoIa, EstadisticasIa, GastoIaDeHoy, LinajeBi, ListaConCuenta, MarcadorBi, ModelosSincronizadosIa, ProveedorIa, PruebaDeProveedorIa, ReglasDeGobiernoBi, ResumenDeGobiernoBi, RutasIa, SaludPredictiva, SensibilidadDeCampoBi, SincronizacionIa, VistaCompartidaBi } from './tipos-grc'
import type { CambioDeEntregaDeBi, ConfigDeIncrustacionBi, EntregaDeBi, DatosDeInstantaneaBi, AdopcionO365, AlertaDisparadaBi, AvisoDePanelBi, BorradoDeDsr, CapacidadesDeAnomaliasBi, ComparticionDePanelBi, ConectorEtl, ConectoresEtl, ConfigO365, ConsentimientoBi, DeteccionDeAnomaliasBi, DiferenciaDeInstantaneasBi, EjecucionDeInformeProgramado, EstadisticasRgpd, EvaluacionDeAlertasBi, HistorialDeConsentimientoBi, InformeO365, InformeProgramado, InformeProgramadoCreado, InstantaneaDeDatasetBi, VersionesDeDatasetBi, LinajeDePlataformaBi, MascaraDeCampoBi, MetricaPersonalizadaBi, MetricasDeAlertaBi, MetricasDePrevisionBi, PortabilidadDeDsr, PrevisionBi, PrevisionesBi, PruebaDeConectorEtl, RegistroDeConectorEtl, ReglaDeAlertaBi, ResultadoDeAbandonoBi, ResumenDeEnviosBi, SincronizacionEtl, SincronizacionO365, SolicitudDsr, VersionDePanelBi } from './tipos-bi'
import type { AlertasDeMetricas, AnomaliasDeImputacion, DesgloseDeMargen, FiltroDeMargen, CatalogoDeMetricas, CierreAutomatico, ClusterFusionado, ClustersDeAlertas, ComandoDeVoz, ComandoDeVozTranscrito, ConfigDeAutoResolucion, ConfigDelAgenteDeVoz, ConfigDelMotorSemantico, ConfigDelMotorSemanticoGuardada, ConsultaDeMetrica, Conversacion, CorreccionDeAsignacion, CasoDudoso, ConversacionResumen, ConversacionesArchivadas, DecisionDePasoDelAgente, EjecucionDelAgente, EjecucionDelAgenteEnCola, EjecucionDelAgenteResumen, EmbeddingsReconstruidos, EntrenamientoDelModelo, EscaneoDeCorrelacion, EstadisticasDeAutoResolucion, EstadisticasDeCorrelacion, EstadisticasDelMotorSemantico, EstadoDelAgente, EstimacionDelBacklog, EtapaDelEmbudoOlap, HorasPorSemana, KpisOlap, MargenMensualOlap, ModeloDePrediccion, NarrativaEjecutiva, OpcionesDeFiltroAnalitico, PerfilSemantico, PerfilSemanticoGuardado, PerfilesSemanticosGenerados, PrediccionDeDesvio, PrediccionImposible, RegistroDePrediccion, RespuestaDelAsistente, RiesgoDeLaCartera, SaludDeProyectoOlap, SesionDeVoz, SesionDeVozCreada, SesionesDeVoz, SugerenciaDeAsignacionDeTicket, SugerenciasDelGantt, TextoTransformado, TicketDeSesionDeVoz, TrabajoDeAutoResolucion, UtilizacionAvanzada, UtilizacionOlap, ValoracionDeRespuesta } from './tipos-analitica'
import type { ParamsPeriodoApi } from '../../utils/periodo'
import api, { type PathId, type QueryParams } from './_core'

export const aiCopilotApi = {
  ganttSuggestions:     (projectId: PathId): Promise<AxiosResponse<SugerenciasDelGantt>> => api.get(`/ai/suggestions/gantt/${projectId}`),
  timesheetSuggestions: (userId: PathId): Promise<AxiosResponse<AnomaliasDeImputacion>> => api.get(`/ai/suggestions/timesheets/${userId}`),
}
export const analyticsApi = {
  query:        (metricId: PathId, params?: QueryParams): Promise<AxiosResponse<ConsultaDeMetrica>> => api.get(`/analytics/query/${metricId}`, { params }),
  filterOptions: (): Promise<AxiosResponse<OpcionesDeFiltroAnalitico>> => api.get('/analytics/filters/options'),
  hoursWeek:    (params?: QueryParams): Promise<AxiosResponse<HorasPorSemana>> => api.get('/analytics/hours_by_week', { params }),
  utilization:  (params?: QueryParams): Promise<AxiosResponse<UtilizacionAvanzada>> => api.get('/analytics/utilization/advanced', { params }),
  metricBreaches: (params?: QueryParams): Promise<AxiosResponse<AlertasDeMetricas>> => api.get('/analytics/alerts/metric-breaches', { params }),
  // BI / OLAP
  narrative:       (params?: QueryParams): Promise<AxiosResponse<NarrativaEjecutiva>> => api.get('/analytics/narrative', { params }),
  /** PENDIENTE 55: regenerar (gasta IA) es POST; el GET solo devuelve la caché. */
  regenerarNarrativa: (params?: QueryParams): Promise<AxiosResponse<NarrativaEjecutiva>> => api.post('/analytics/narrative/refresh', null, { params }),
  olapKpis:        (params?: QueryParams): Promise<AxiosResponse<KpisOlap>> => api.get('/analytics/olap/kpis', { params }),
  olapFunnel:      (): Promise<AxiosResponse<EtapaDelEmbudoOlap[]>> => api.get('/analytics/olap/pipeline-funnel'),
  olapPortfolio:   (): Promise<AxiosResponse<SaludDeProyectoOlap[]>> => api.get('/analytics/olap/portfolio-health'),
  /** Periodo libre: `periodo` (desde/hasta/granularidad día|semana|mes) o, por compatibilidad, `months`. */
  olapMargin:      (months?: number | string, periodo?: ParamsPeriodoApi, filtro?: FiltroDeMargen): Promise<AxiosResponse<MargenMensualOlap[]>> => api.get('/analytics/olap/margin-evolution', { params: { ...(periodo ? periodo : { months }), ...filtro } }),
  olapMarginBreakdown: (por: 'proyecto' | 'cliente', periodo?: ParamsPeriodoApi): Promise<AxiosResponse<DesgloseDeMargen[]>> => api.get('/analytics/olap/margin-evolution/breakdown', { params: { ...periodo, por } }),
  olapUtilization: (): Promise<AxiosResponse<UtilizacionOlap[]>> => api.get('/analytics/olap/utilization'),
  catalogue:       (): Promise<AxiosResponse<CatalogoDeMetricas>> => api.get('/analytics/catalogue'),
}
export const biCollaborationApi = {
  listComments:   (params?: QueryParams): Promise<AxiosResponse<ComentarioBi[]>>             => api.get('/bi/collaboration/comments', { params }),
  createComment:  (payload: unknown): Promise<AxiosResponse<{ ok: boolean; comment: ComentarioBi }>>            => api.post('/bi/collaboration/comments', payload),
  resolveComment: (commentId: PathId): Promise<AxiosResponse<{ ok: boolean; comment: ComentarioBi }>>          => api.patch(`/bi/collaboration/comments/${commentId}/resolve`),
  listSharedViews: (params?: QueryParams): Promise<AxiosResponse<VistaCompartidaBi[]>>            => api.get('/bi/collaboration/shared-views', { params }),
  createSharedView: (payload: unknown): Promise<AxiosResponse<{ ok: boolean; view: VistaCompartidaBi }>>          => api.post('/bi/collaboration/shared-views', payload),
  patchSharedView: (viewId: PathId, payload: unknown): Promise<AxiosResponse<{ ok: boolean; view: VistaCompartidaBi }>>   => api.patch(`/bi/collaboration/shared-views/${viewId}`, payload),
  governanceOverview: (): Promise<AxiosResponse<ResumenDeGobiernoBi>>               => api.get('/bi/governance/overview'),
  governanceRules: (): Promise<AxiosResponse<ReglasDeGobiernoBi>>                  => api.get('/bi/governance/rules'),
  updateGovernanceRules: (payload: unknown): Promise<AxiosResponse<ReglasDeGobiernoBi>> => api.patch('/bi/governance/rules', payload),
  runGovernanceChecks: (): Promise<AxiosResponse<EjecucionDeGobiernoBi>>              => api.post('/bi/governance/run-checks'),
  lastGovernanceRun: (): Promise<AxiosResponse<{ result: EjecucionDeGobiernoBi | null }>>                => api.get('/bi/governance/last-run'),
  cachePolicy: (): Promise<AxiosResponse<{ critical_refresh_seconds: number }>> => api.get('/bi/collaboration/cache-policy'),
  updateCachePolicy: (critical_refresh_seconds: number): Promise<AxiosResponse<{ critical_refresh_seconds: number }>> => api.patch('/bi/collaboration/cache-policy', { critical_refresh_seconds }),
  // Dashboard shares
  listDashboardShares:    (key: PathId): Promise<AxiosResponse<ComparticionDePanelBi[]>> => api.get(`/bi/collaboration/dashboards/${key}/shares`),
  shareDashboard:         (key: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean; share: ComparticionDePanelBi }>> => api.post(`/bi/collaboration/dashboards/${key}/shares`, data),
  revokeShare:            (key: PathId, shareId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/bi/collaboration/dashboards/${key}/shares/${shareId}`),
  // Dashboard versions
  listDashboardVersions:  (key: PathId): Promise<AxiosResponse<VersionDePanelBi[]>> => api.get(`/bi/collaboration/dashboards/${key}/versions`),
  restoreDashboardVersion:(key: PathId, versionId: PathId): Promise<AxiosResponse<{ ok: boolean; version: VersionDePanelBi }>> => api.post(`/bi/collaboration/dashboards/${key}/versions/${versionId}/restore`),
  // Notifications
  listNotifications:      (params?: QueryParams): Promise<AxiosResponse<AvisoDePanelBi[]>> => api.get('/bi/collaboration/notifications', { params }),
  patchNotification:      (id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean; notification: AvisoDePanelBi }>> => api.patch(`/bi/collaboration/notifications/${id}`, data),
  // Reacciones (30-11-2026, D4: venían de la colaboración duplicada /bi/collab/*)
  toggleReaction:         (data: { target_id: string; target_type?: 'comment' | 'widget' | 'dashboard'; emoji: string }): Promise<AxiosResponse<CambioDeReaccionBi>> => api.post('/bi/collaboration/reactions', data),
}
export const biIntelligenceApi = {
  deliveryOverview: (): Promise<AxiosResponse<ResumenDeEnviosBi>> => api.get('/bi/intelligence/delivery/overview'),
}
export const biPlatformApi = {
  lineage: (): Promise<AxiosResponse<LinajeDePlataformaBi>> => api.get('/bi/platform/governance/lineage'),
  // 30-11-2026 (D4): un solo versionado de datasets, `/bi/versioning/*` (instantáneas de lo sincronizado por
  // un conector ETL). Las rutas `/bi/platform/versioning/*` se retiraron.
  createSnapshot: (datasetKey: string, description = ''): Promise<AxiosResponse<InstantaneaDeDatasetBi>> => api.post('/bi/versioning/snapshots', { dataset_key: datasetKey, description }),
  listSnapshots: (datasetKey: string): Promise<AxiosResponse<VersionesDeDatasetBi>> => api.get('/bi/versioning/snapshots', { params: { dataset_key: datasetKey } }),
  getSnapshot: (datasetKey: string, versionId: string): Promise<AxiosResponse<DatosDeInstantaneaBi>> => api.get(`/bi/versioning/snapshots/${versionId}`, { params: { dataset_key: datasetKey } }),
  diffSnapshots: (datasetKey: string, v1: string, v2: string): Promise<AxiosResponse<DiferenciaDeInstantaneasBi>> => api.get('/bi/versioning/diff', { params: { dataset_key: datasetKey, v1, v2 } }),
}
export const biSmartAlertsApi = {
  supportedMetrics: (): Promise<AxiosResponse<MetricasDeAlertaBi>> => api.get('/bi/alerts/supported-metrics'),
  listRules: (): Promise<AxiosResponse<ListaConCuenta<ReglaDeAlertaBi>>> => api.get('/bi/alerts/rules'),
  createRule: (payload: unknown): Promise<AxiosResponse<ReglaDeAlertaBi>> => api.post('/bi/alerts/rules', payload),
  updateRule: (ruleId: PathId, payload: unknown): Promise<AxiosResponse<ReglaDeAlertaBi>> => api.patch(`/bi/alerts/rules/${ruleId}`, payload),
  deleteRule: (ruleId: PathId): Promise<AxiosResponse<void>> => api.delete(`/bi/alerts/rules/${ruleId}`),
  evaluate: (): Promise<AxiosResponse<EvaluacionDeAlertasBi>> => api.post('/bi/alerts/evaluate'),
  getHistory: (limit: number = 100): Promise<AxiosResponse<ListaConCuenta<AlertaDisparadaBi>>> => api.get('/bi/alerts/history', { params: { limit } }),
  acknowledge: (alertId: PathId): Promise<AxiosResponse<AlertaDisparadaBi>> => api.post(`/bi/alerts/history/${alertId}/acknowledge`),
  seedDefaults: (): Promise<AxiosResponse<ConfirmacionOk>> => api.post('/bi/alerts/seed-defaults'),
  listCustomMetrics: (): Promise<AxiosResponse<ListaConCuenta<MetricaPersonalizadaBi>>> => api.get('/bi/alerts/custom-metrics'),
  createCustomMetric: (payload: unknown): Promise<AxiosResponse<MetricaPersonalizadaBi>> => api.post('/bi/alerts/custom-metrics', payload),
  updateCustomMetric: (key: PathId, payload: unknown): Promise<AxiosResponse<MetricaPersonalizadaBi>> => api.patch(`/bi/alerts/custom-metrics/${key}`, payload),
  deleteCustomMetric: (key: PathId): Promise<AxiosResponse<void>> => api.delete(`/bi/alerts/custom-metrics/${key}`),
}
export const biBookmarksApi = {
  list: (): Promise<AxiosResponse<ListaConCuenta<MarcadorBi>>>                             => api.get('/bi/bookmarks'),
  create: (payload: unknown): Promise<AxiosResponse<MarcadorBi>>                    => api.post('/bi/bookmarks', payload),
  update: (id: PathId, payload: { name?: string; description?: string; shared?: boolean }): Promise<AxiosResponse<MarcadorBi>> => api.patch(`/bi/bookmarks/${id}`, payload),
  delete: (id: PathId): Promise<AxiosResponse<void>>                         => api.delete(`/bi/bookmarks/${id}`),
}
export const biGovernanceAuditApi = {
  // BI Governance — audit trail, data lineage, field sensitivity
  getAccessHistory: (params?: QueryParams): Promise<AxiosResponse<ListaConCuenta<AccesoBi>>>           => api.get('/bi/governance/audit/access', { params }),
  listLineage: (target_table?: string): Promise<AxiosResponse<ListaConCuenta<LinajeBi>>>          => api.get('/bi/governance/lineage', { params: target_table ? { target_table } : undefined }),
  trackLineage: (payload: unknown): Promise<AxiosResponse<{ ok: boolean; edge: LinajeBi }>>              => api.post('/bi/governance/lineage', payload),
  listFieldSensitivity: (dataset_id?: string): Promise<AxiosResponse<ListaConCuenta<SensibilidadDeCampoBi>>>   => api.get('/bi/governance/field-sensitivity', { params: dataset_id ? { dataset_id } : undefined }),
  upsertFieldSensitivity: (payload: unknown): Promise<AxiosResponse<{ ok: boolean; field: SensibilidadDeCampoBi }>>    => api.put('/bi/governance/field-sensitivity', payload),
  deleteFieldSensitivity: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/bi/governance/field-sensitivity/${id}`),
}
// ── Predictive Observability ──────────────────────────────────────────────────
export const predictiveObservabilityApi = {
  health:        (params?: QueryParams): Promise<AxiosResponse<SaludPredictiva>>  => api.get('/bi/predictive/observability/health', { params }),
  triggerRetrain:(): Promise<AxiosResponse<Record<string, unknown>>>        => api.post('/bi/predictive/observability/trigger-retrain'),
}
// ── ML Predictions ────────────────────────────────────────────────────────────
export const predictionsApi = {
  overrunRisk:    (projectId: PathId): Promise<AxiosResponse<PrediccionDeDesvio | PrediccionImposible>> => api.post('/predictions/overrun-risk', { project_id: projectId }),
  /** PENDIENTE 55: varias de una vez ({project_id: predicción}); el servidor corta en PREDICTIONS_BATCH_MAX. */
  overrunRiskLote: (projectIds: string[]): Promise<AxiosResponse<{ items: Record<string, PrediccionDeDesvio | PrediccionImposible>; lote_max?: number }>> => api.post('/predictions/overrun-risk', { project_ids: projectIds }),
  portfolioRisk:  (): Promise<AxiosResponse<RiesgoDeLaCartera>> => api.get('/predictions/portfolio-risk'),
  train:          (): Promise<AxiosResponse<EntrenamientoDelModelo>> => api.post('/predictions/train'),
  models:         (): Promise<AxiosResponse<ModeloDePrediccion[]>> => api.get('/predictions/models'),
  logs:           (params?: QueryParams): Promise<AxiosResponse<RegistroDePrediccion[]>> => api.get('/predictions/logs', { params }),
}
// ── BI Forecasting ────────────────────────────────────────────────────────────
export const biForecastingApi = {
  getMetrics:     (): Promise<AxiosResponse<MetricasDePrevisionBi>> => api.get('/bi/forecast/metrics'),
  // The backend forecasts a single metric via POST /bi/forecast {metric, ...}.
  forecast:       (metric: string, params?: QueryParams): Promise<AxiosResponse<PrevisionBi>> => api.post('/bi/forecast', { metric, ...(params || {}) }),
  multiForecast:  (data: unknown): Promise<AxiosResponse<PrevisionesBi>> => api.post('/bi/forecast/multi', data),
}
// ── BI Anomaly / Churn ────────────────────────────────────────────────────────
export const biAnomalyApi = {
  getInfo:        (): Promise<AxiosResponse<CapacidadesDeAnomaliasBi>> => api.get('/bi/anomaly/info'),
  detect:         (data: unknown): Promise<AxiosResponse<DeteccionDeAnomaliasBi>> => api.post('/bi/anomaly/detect', data),
  churnPredict:   (data: unknown): Promise<AxiosResponse<ResultadoDeAbandonoBi>> => api.post('/bi/churn/predict', data),
}
// ── BI GDPR ───────────────────────────────────────────────────────────────────
export const biGdprApi = {
  recordConsent:       (data: unknown): Promise<AxiosResponse<ConsentimientoBi>> => api.post('/bi/gdpr/consent', data),
  listConsents:        (): Promise<AxiosResponse<ConsentimientoBi[]>> => api.get('/bi/gdpr/consents'),
  // PENDIENTE 7b: las finalidades las da el servidor (analítica e IA las aplica; el resto se documentan).
  listPurposes:        (): Promise<AxiosResponse<string[]>> => api.get('/bi/gdpr/purposes'),
  getConsentHistory:   (userId: PathId): Promise<AxiosResponse<HistorialDeConsentimientoBi>> => api.get(`/bi/gdpr/consent/${userId}/history`),
  createDsr:           (data: unknown): Promise<AxiosResponse<SolicitudDsr>> => api.post('/bi/gdpr/dsr', data),
  listDsr:             (params?: QueryParams): Promise<AxiosResponse<SolicitudDsr[]>> => api.get('/bi/gdpr/dsr', { params }),
  resolveDsr:          (id: PathId, data: unknown): Promise<AxiosResponse<SolicitudDsr>> => api.patch(`/bi/gdpr/dsr/${id}/resolve`, data),
  executeDsrErasure:   (id: PathId): Promise<AxiosResponse<BorradoDeDsr>> => api.post(`/bi/gdpr/dsr/${id}/erasure-execute`),
  executeDsrPortability: (id: PathId): Promise<AxiosResponse<PortabilidadDeDsr>> => api.post(`/bi/gdpr/dsr/${id}/portability-export`),
  setFieldMask:        (data: unknown): Promise<AxiosResponse<MascaraDeCampoBi>> => api.post('/bi/gdpr/field-masks', data),
  getFieldMasks:       (): Promise<AxiosResponse<MascaraDeCampoBi[]>> => api.get('/bi/gdpr/field-masks'),
  getStats:            (): Promise<AxiosResponse<EstadisticasRgpd>> => api.get('/bi/gdpr/stats'),
}
// ── BI ETL Connectors ─────────────────────────────────────────────────────────
export const biEtlApi = {
  listConnectors: (): Promise<AxiosResponse<ConectoresEtl>> => api.get('/bi/etl/connectors'),
  configure:      (id: string, body: { enabled?: boolean; entity?: string; config?: Record<string, string> }): Promise<AxiosResponse<ConectorEtl>> => api.patch(`/bi/etl/connectors/${encodeURIComponent(id)}`, body),
  test:           (id: string): Promise<AxiosResponse<PruebaDeConectorEtl>> => api.post(`/bi/etl/connectors/${encodeURIComponent(id)}/test`),
  sync:           (id: string): Promise<AxiosResponse<SincronizacionEtl>> => api.post(`/bi/etl/connectors/${encodeURIComponent(id)}/sync`),
  getLog:         (id: string): Promise<AxiosResponse<RegistroDeConectorEtl>> => api.get(`/bi/etl/connectors/${encodeURIComponent(id)}/log`),
  crearFuente:    (body: { nombre: string; config: Record<string, string> }): Promise<AxiosResponse<ConectorEtl>> => api.post('/bi/etl/sources', body),
  borrarFuente:   (id: string): Promise<AxiosResponse<{ deleted: string }>> => api.delete(`/bi/etl/sources/${encodeURIComponent(id)}`),
}
// ── BI Office 365 ─────────────────────────────────────────────────────────────
export const biO365Api = {
  getConfig:      (): Promise<AxiosResponse<ConfigO365>> => api.get('/bi/o365/config'),
  saveConfig:     (data: unknown): Promise<AxiosResponse<ConfigO365>> => api.put('/bi/o365/config', data),
  triggerSync:    (data: unknown): Promise<AxiosResponse<SincronizacionO365>> => api.post('/bi/o365/sync', data),
  getReport:      (name: PathId, params?: QueryParams): Promise<AxiosResponse<InformeO365>> => api.get(`/bi/o365/reports/${name}`, { params }),
  getAdoption:    (): Promise<AxiosResponse<AdopcionO365>> => api.get('/bi/o365/adoption'),
}
// ── Voice Agent (IVR) ─────────────────────────────────────────────────────────
export const voiceAgentApi = {
  getConfig:      (): Promise<AxiosResponse<ConfigDelAgenteDeVoz>> => api.get('/sd/voice/config'),
  updateConfig:   (data: unknown): Promise<AxiosResponse<ConfigDelAgenteDeVoz>> => api.put('/sd/voice/config', data),
  createSession:  (data: unknown): Promise<AxiosResponse<SesionDeVozCreada>> => api.post('/sd/voice/sessions', data),
  listSessions:   (params?: QueryParams): Promise<AxiosResponse<SesionesDeVoz>> => api.get('/sd/voice/sessions', { params }),
  addTurn:        (id: PathId, data: unknown): Promise<AxiosResponse<SesionDeVoz>> => api.post(`/sd/voice/sessions/${id}/turn`, data),
  closeSession:   (id: PathId, data: unknown): Promise<AxiosResponse<SesionDeVoz>> => api.post(`/sd/voice/sessions/${id}/close`, data),
  createTicket:   (id: PathId): Promise<AxiosResponse<TicketDeSesionDeVoz>> => api.post(`/sd/voice/sessions/${id}/ticket`),
}
// ── Semantic ──────────────────────────────────────────────────────────────────
export const semanticApi = {
  suggestTask:        (data: unknown): Promise<AxiosResponse<SugerenciaDeAsignacion>> => api.post('/semantic/suggest/task', data),
  suggestTicket:      (data: unknown): Promise<AxiosResponse<SugerenciaDeAsignacionDeTicket>> => api.post('/semantic/suggest/ticket', data),
  estimateEffort:     (data: unknown): Promise<AxiosResponse<EstimacionDeEsfuerzo>> => api.post('/semantic/estimate/effort', data),
  estimateSprint:     (data: unknown): Promise<AxiosResponse<EstimacionDelBacklog>> => api.post('/semantic/estimate/sprint-backlog', data),
  profiles:           (): Promise<AxiosResponse<PerfilSemantico[]>> => api.get('/semantic/profiles'),
  createProfile:      (data: unknown): Promise<AxiosResponse<PerfilSemanticoGuardado>> => api.post('/semantic/profiles', data),
  config:             (): Promise<AxiosResponse<ConfigDelMotorSemantico>> => api.get('/semantic/config'),
  updateConfig:       (data: unknown): Promise<AxiosResponse<ConfigDelMotorSemanticoGuardada>> => api.patch('/semantic/config', data),
  stats:              (): Promise<AxiosResponse<EstadisticasDelMotorSemantico>> => api.get('/semantic/stats'),
  // 23-11-2026: operaciones largas (carga del modelo + todos los perfiles): 10 min, no los 30 s comunes.
  autoGenerate:       (): Promise<AxiosResponse<PerfilesSemanticosGenerados>> => api.post('/semantic/profiles/auto-generate', undefined, { timeout: 600_000 }),
  rebuildEmbeddings:  (): Promise<AxiosResponse<EmbeddingsReconstruidos>> => api.post('/semantic/profiles/rebuild-embeddings', undefined, { timeout: 600_000 }),
  recordAssignment:   (data: unknown): Promise<AxiosResponse<{ ok: boolean }>> => api.post('/semantic/record-assignment', data),
  /** 23-11-2026: «Corregir asignación»: la persona correcta para un ticket o una tarea asignados por la IA. */
  feedback:           (data: { item_type: 'ticket' | 'task'; item_id?: string; item_text?: string; correct_user_id: string; original_engine_mode?: string | null; confirmed?: boolean }): Promise<AxiosResponse<CorreccionDeAsignacion>> => api.post('/semantic/feedback', data),
  /** 23-11-2026: sugerencias pendientes, las que más enseñan primero (ActiveLearningPrioritizer). */
  reviewQueue:        (limit = 50): Promise<AxiosResponse<CasoDudoso[]>> => api.get('/semantic/review-queue', { params: { limit } }),
}
// ── Scheduled Reports ─────────────────────────────────────────────────────────
export const scheduledReportsApi = {
  list:   (): Promise<AxiosResponse<InformeProgramado[]>> => api.get('/billing-reports/scheduled-reports'),
  create: (data: unknown): Promise<AxiosResponse<InformeProgramadoCreado>> => api.post('/billing-reports/scheduled-reports', data),
  delete: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/billing-reports/scheduled-reports/${id}`),
  run:    (id: PathId): Promise<AxiosResponse<EjecucionDeInformeProgramado>> => api.post(`/billing-reports/scheduled-reports/${id}/run`),
  toggle: (id: PathId, data: unknown): Promise<AxiosResponse<InformeProgramado>> => api.patch(`/billing-reports/scheduled-reports/${id}`, data),
}
// PENDIENTE 90 (18-12-2026): canales, formato y webhooks de un programa de entrega de BI (`report_type = informe`).
export const biDeliveryApi = {
  get:    (id: PathId): Promise<AxiosResponse<EntregaDeBi>> => api.get(`/bi/delivery/schedules/${id}`),
  update: (id: PathId, data: CambioDeEntregaDeBi): Promise<AxiosResponse<EntregaDeBi>> => api.put(`/bi/delivery/schedules/${id}`, data),
}
// PENDIENTE 90: quién puede incrustar los indicadores (Teams, SharePoint, intranet) y SSO externo.
export const biEmbedApi = {
  getConfig:  (): Promise<AxiosResponse<ConfigDeIncrustacionBi>> => api.get('/bi/embed/config'),
  saveConfig: (data: Partial<ConfigDeIncrustacionBi>): Promise<AxiosResponse<ConfigDeIncrustacionBi>> => api.put('/bi/embed/config', data),
}
// ── AI Providers ──────────────────────────────────────────────────────────────
export const aiProvidersApi = {
  spendToday: (): Promise<AxiosResponse<GastoIaDeHoy>> => api.get('/ai-providers/spend-today'),
  list:        (): Promise<AxiosResponse<ProveedorIa[]>>         => api.get('/ai-providers'),
  catalog:     (): Promise<AxiosResponse<CatalogoIa>>         => api.get('/ai-providers/catalog'),
  stats:       (): Promise<AxiosResponse<EstadisticasIa>>         => api.get('/ai-providers/stats'),
  diagnostics: (): Promise<AxiosResponse<DiagnosticoIa>>         => api.get('/ai-providers/diagnostics'),
  create:      (data: unknown): Promise<AxiosResponse<ProveedorIa>>     => api.post('/ai-providers', data),
  update:      (id: PathId, data: unknown): Promise<AxiosResponse<ProveedorIa>> => api.patch(`/ai-providers/${id}`, data),
  delete:      (id: PathId): Promise<AxiosResponse<{ ok: boolean }>>       => api.delete(`/ai-providers/${id}`),
  test:        (id: PathId): Promise<AxiosResponse<PruebaDeProveedorIa>>       => api.post(`/ai-providers/${id}/test`),
  syncModels:  (id: PathId): Promise<AxiosResponse<ModelosSincronizadosIa>>       => api.post(`/ai-providers/${id}/sync-models`),
  setDefault:  (id: PathId): Promise<AxiosResponse<{ ok: boolean }>>       => api.post(`/ai-providers/${id}/set-default`),
  syncAll:     (): Promise<AxiosResponse<SincronizacionIa>>         => api.post('/ai-providers/sync-models/all'),
  // Revisión 2026-11 (del producto de origen): probar y descubrir sin guardar, y por función.
  testConfig:     (data: unknown): Promise<AxiosResponse<PruebaDeProveedorIa>> => api.post('/ai-providers/test-config', data),
  discoverModels: (data: unknown): Promise<AxiosResponse<{ models: string[] }>> => api.post('/ai-providers/discover-models', data),
  getRouting:     (): Promise<AxiosResponse<EnrutadoIa>>              => api.get('/ai-providers/routing'),
  saveRouting:    (routes: unknown): Promise<AxiosResponse<{ routes: RutasIa }>> => api.put('/ai-providers/routing', { routes }),
  // El proveedor configurado en .env: se ve, se prueba y se puede importar.
  testEnv:        (): Promise<AxiosResponse<PruebaDeProveedorIa>>              => api.post('/ai-providers/env/test'),
  importEnv:      (): Promise<AxiosResponse<ProveedorIa>>              => api.post('/ai-providers/env/import'),
}
// ── Voice commands (I25) ──────────────────────────────────────────────────────
// /voice/transcribe → multipart audio, devuelve {whisper_transcript, intent,
//                       entities, action, pending_action?}  (dry-run forzado)
// /voice/command    → JSON {transcript, confirm: true} → ejecuta la acción
export const voiceApi = {
  transcribe: (formData: FormData): Promise<AxiosResponse<ComandoDeVozTranscrito>> => api.post('/voice/transcribe', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  command:    (data: unknown): Promise<AxiosResponse<ComandoDeVoz>> => api.post('/voice/command', data),
}
// ── Nexus AI Agent ────────────────────────────────────────────────────────────
export const nexusAgentApi = {
  history:              (): Promise<AxiosResponse<EjecucionDelAgenteResumen[]>> => api.get('/ai/agent/history'),
  run:                  (instruction: string, autoApprove: boolean = false): Promise<AxiosResponse<EjecucionDelAgenteEnCola>> => api.post('/ai/agent', { instruction, auto_approve: autoApprove }),
  status:               (id: string): Promise<AxiosResponse<EstadoDelAgente>> => api.get(`/ai/agent/${id}/status`),
  detail:               (id: string): Promise<AxiosResponse<EjecucionDelAgente>> => api.get(`/ai/agent/${id}`),
  // Auditoría 22-11-2026 (A7): aprobación humana de una escritura pendiente del agente.
  approveStep:          (id: string, stepId: string): Promise<AxiosResponse<DecisionDePasoDelAgente>> => api.post(`/ai/agent/${id}/steps/${stepId}/approve`),
  rejectStep:           (id: string, stepId: string): Promise<AxiosResponse<DecisionDePasoDelAgente>> => api.post(`/ai/agent/${id}/steps/${stepId}/reject`),
  chat:                 (data: unknown): Promise<AxiosResponse<RespuestaDelAsistente>> => api.post('/ai/chat', data),
  texto:                (mensaje: string): Promise<AxiosResponse<TextoTransformado>> => api.post('/ai/texto', { mensaje }),
  listConversations:    (): Promise<AxiosResponse<ConversacionResumen[]>> => api.get('/ai/conversations'),
  getConversation:      (id: PathId): Promise<AxiosResponse<Conversacion>> => api.get(`/ai/conversations/${id}`),
  deleteConversations:  (): Promise<AxiosResponse<ConversacionesArchivadas>> => api.delete('/ai/conversations'),
  feedback: (messageId: string, data: { helpful: boolean; comment?: string }): Promise<AxiosResponse<ValoracionDeRespuesta>> => api.post(`/ai/messages/${messageId}/feedback`, data),
}
// ── Auto-Resolution ───────────────────────────────────────────────────────────
export const autoResolutionApi = {
  getConfig:    (): Promise<AxiosResponse<ConfigDeAutoResolucion>> => api.get('/sd/auto-resolution/config'),
  getStats:     (): Promise<AxiosResponse<EstadisticasDeAutoResolucion>> => api.get('/sd/auto-resolution/stats'),
  patchConfig:  (data: unknown): Promise<AxiosResponse<ConfigDeAutoResolucion>> => api.patch('/sd/auto-resolution/config', data),
  runJob:       (params?: QueryParams): Promise<AxiosResponse<TrabajoDeAutoResolucion>> => api.post('/sd/auto-resolution/run-job', null, { params }),
  runCloseJob:  (): Promise<AxiosResponse<CierreAutomatico>> => api.post('/sd/auto-resolution/run-close-job'),
}
// ── Alert Clusters ────────────────────────────────────────────────────────────
export const alertClustersApi = {
  list:     (): Promise<AxiosResponse<ClustersDeAlertas>> => api.get('/sd/alert-clusters'),
  stats:    (): Promise<AxiosResponse<EstadisticasDeCorrelacion>> => api.get('/sd/alert-clusters/stats'),
  merge:    (data: unknown): Promise<AxiosResponse<ClusterFusionado>> => api.post('/sd/alert-clusters/merge', data),
  runScan:  (): Promise<AxiosResponse<EscaneoDeCorrelacion>> => api.post('/sd/alert-clusters/run-scan'),
}
