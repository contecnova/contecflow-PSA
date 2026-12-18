/**
 * Respuestas de BI (`/bi/**` y los informes programados de
 * `/billing-reports/scheduled-reports`), comprobadas contra el endpoint y el
 * servicio que cita cada una. El gobierno y la colaboración de BI que ya
 * estaban tipados viven en `tipos-grc.ts`.
 *
 * Son `type` y no `interface` a propósito: un alias de objeto se puede asignar
 * a los tipos con índice `[k: string]: unknown` de algunos componentes (la
 * `Table` de ui, por ejemplo).
 *
 * Las listas `APIListResponse` y los `APIResponse {data, meta}` llegan ya
 * desenvueltos por el interceptor de _core.ts: `res.data` es el payload. Los
 * `{items, count}` dentro de `data` no son APIListResponse: `ListaConCuenta`.
 */
// 30-11-2026 (D4): el constructor de entidades (`/reports/*`), los presets de `/bi/reports/v2/*` y los
// de `/bi/intelligence/reports/*` se retiraron: hay un solo generador de informes sobre las métricas del
// motor (`informesApi` en `analitica.ts`, `/analitica/informes`). PENDIENTE 70: fuera también el tipo de
// columna que solo usaba aquel constructor (`TipoDeColumnaBi`, sin ningún uso).

// ── BI Intelligence (bi_intelligence_service) ────────────────────────────────

/** delivery_overview. */
export type ResumenDeEnviosBi = {
  timestamp: string
  total: number
  active: number
  with_slack: number
  errored: number
  by_frequency: Record<string, number>
}
// ── Alertas inteligentes (bi_smart_alerts) ────────────────────────────────────

export type SeveridadBi = 'info' | 'warning' | 'critical'
export type CondicionDeAlertaBi = 'threshold_above' | 'threshold_below' | 'trend_up' | 'trend_down' | 'anomaly'

/** GET /bi/alerts/supported-metrics. */
export type MetricasDeAlertaBi = {
  metrics: Array<{ key: string; label: string; is_custom: boolean }>
  conditions: CondicionDeAlertaBi[]
}

/** rules.create_alert_rule (las reglas por defecto llevan `created_by` nulo). */
export type ReglaDeAlertaBi = {
  id: string
  name: string
  metric_key: string
  condition: CondicionDeAlertaBi
  threshold: number | null
  trend_periods: number
  severity: SeveridadBi
  cooldown_minutes: number
  enabled: boolean
  correlated_metrics: string[]
  notification_channels: string[]
  created_by: string | null
  created_at: string
  last_triggered_at: string | null
}

/** custom_metrics.create_custom_metric. */
export type MetricaPersonalizadaBi = {
  key: string
  label: string
  description: string
  formula: { operand_a: string; operator: '+' | '-' | '*' | '/'; operand_b_type: 'metric' | 'constant'; operand_b: string; scale: number }
  created_at: string
  created_by: string
}

/** _metricas_correladas_que_confirman. */
export type MetricaCorreladaBi = { metric_key: string; current_value: number; corr_coef: number; z_score: number; robust_z: number }

/** _entrada_de_alerta. `detail` depende de la condición (umbral, ventana o evaluación de anomalía). */
export type AlertaDisparadaBi = {
  id: string
  rule_id: string
  rule_name: string
  metric_key: string
  condition: CondicionDeAlertaBi
  severity: SeveridadBi
  detail: { current_value: number; metric_key: string } & Record<string, unknown>
  correlated: MetricaCorreladaBi[]
  triggered_at: string
  acknowledged: boolean
  acknowledged_by: string | null
  acknowledged_at: string | null
}

/** evaluate_alerts. */
export type EvaluacionDeAlertasBi = { evaluated_at: string; rules_evaluated: number; triggered_count: number; triggered: AlertaDisparadaBi[] }

// ── RGPD (bi_gdpr_service) ────────────────────────────────────────────────────

/** record_consent. */
export type ConsentimientoBi = { user_id: string; user_name?: string | null; consented: boolean; granted: boolean; purpose: string; channel: string; updated_at: string }

/** Historial de consentimiento de un usuario (lo último primero). */
export type CambioDeConsentimientoBi = { action: 'granted' | 'revoked'; purpose: string; channel: string; ip_address: string | null; timestamp: string }

/** GET /bi/gdpr/consent/{user_id}/history. */
export type HistorialDeConsentimientoBi = { user_id: string; history: CambioDeConsentimientoBi[]; count: number }

export type TipoDeDsr = 'erasure' | 'portability' | 'rectification' | 'restriction'

/** execute_erasure. */
export type InformeDeBorradoRgpd = {
  subject_id: string
  executed_at: string
  operations: Array<{ table: string; action?: string; count?: number; row_id?: string; fields_cleared?: string[] }>
}

/**
 * create_dsr / resolve_dsr. `erasure_report` solo existe si el borrado se hizo al
 * completarla por `PATCH /bi/gdpr/dsr/{id}` con `status: completed`.
 */
export type SolicitudDsr = {
  id: string
  subject_id: string
  /** Nombre o correo de la persona (30-11-2026, sin ids a la vista); None tras suprimirla. */
  subject_label?: string | null
  requester_name?: string | null
  request_type: TipoDeDsr
  status: 'pending' | 'completed'
  requester_user_id: string
  notes: string | null
  created_at: string
  deadline: string
  resolved_at: string | null
  resolution_notes: string | null
  export_data: unknown
  erasure_report?: InformeDeBorradoRgpd
}

/** POST /bi/gdpr/dsr/{id}/erasure-execute. */
export type BorradoDeDsr = { ok: true; dsr_id: string; erasure_report: InformeDeBorradoRgpd }

/** execute_portability. */
export type ExportacionDePortabilidad = {
  export_type: 'portability'
  subject_id: string
  generated_at: string
  data: Record<string, unknown>
}

/** POST /bi/gdpr/dsr/{id}/portability-export. */
export type PortabilidadDeDsr = { ok: true; dsr_id: string; export: ExportacionDePortabilidad }

/** set_field_mask. */
export type MascaraDeCampoBi = { dataset: string; field: string; mask_type: 'pseudonymize' | 'suppress' | 'hash' | 'redact'; updated_at: string }

/** get_dsr_stats. */
export type EstadisticasRgpd = {
  total_dsrs: number
  pending: number
  completed: number
  overdue: number
  overdue_ids: string[]
  /** A quién afecta cada vencida (nombre o correo; null tras una supresión). */
  overdue_labels?: (string | null)[]
  by_type: Record<string, number>
  total_consents: number
  consented: number
  revoked: number
}

// ── Colaboración en paneles (bi_collaboration_service) ───────────────────────

/** compartir.list_dashboard_shares / share_dashboard. */
export type ComparticionDePanelBi = {
  id: string
  dashboard_key: string
  user_id: string
  user_name: string
  permission: 'view' | 'edit' | 'admin'
  shared_by_id: string
  shared_by_name: string | null
  created_at: string | null
  updated_at: string | null
}

/** vistas_y_versiones.list_dashboard_versions / create_dashboard_version. */
export type VersionDePanelBi = {
  id: string
  dashboard_key: string
  version: number
  config: Record<string, unknown>
  change_log: string
  created_by_id: string
  created_by_name: string | null
  created_at: string | null
}

/** avisos.list_notifications. `payload` depende de `event_type`. */
export type AvisoDePanelBi = {
  id: string
  dashboard_key: string
  event_type: string
  recipient_user_id: string | null
  payload: Record<string, unknown>
  is_read: boolean
  read_at: string | null
  created_at: string | null
}

// ── ETL (bi_etl_service, app/integrations/bi_etl_connectors.ficha) ───────────

/** Un campo del formulario de un tipo de conector. */
export type CampoDeConectorEtl = { clave: string; secreto: boolean }

/** bi_etl_connectors.ficha: lo que hace falta para pintar el formulario. */
export type FichaDeConectorEtl = { etiqueta: string; falta: string | null; campos: CampoDeConectorEtl[]; entidades: string[] }

/** bi_etl_service._fila. */
export type ConectorEtl = FichaDeConectorEtl & {
  connector_id: string
  tipo: string
  nombre: string
  personalizado: boolean
  enabled: boolean
  status: 'connected' | 'error' | 'disconnected'
  last_sync_at: string | null
  last_records: number
  last_error: string | null
  entity: string
  /** Sin los secretos: esos solo se nombran en `secretos_puestos`. */
  config: Record<string, string>
  secretos_puestos: string[]
}

/** GET /bi/etl/connectors. */
export type ConectoresEtl = { connectors: ConectorEtl[]; count: number; generico: FichaDeConectorEtl }

/** bi_etl_service.probar. */
export type PruebaDeConectorEtl = { ok: boolean; records?: number; error?: string }

/** bi_etl_service.sincronizar (BaseConnector.run_sync). */
export type SincronizacionEtl = {
  connector_id: string
  ok: boolean
  connector: string
  records_ingested: number
  entity?: string
  error?: string
  started_at: string
  finished_at: string
}

/** bi_etl_connectors._log_sync. */
export type EntradaDeRegistroEtl = { connector: string; ok: boolean; records_ingested: number; error: string | null; started_at: string; finished_at: string }

/** GET /bi/etl/connectors/{id}/log. */
export type RegistroDeConectorEtl = { connector_id: string; entries: EntradaDeRegistroEtl[]; count: number }

// ── Previsión y anomalías (bi_forecasting_service, bi_anomaly_service) ───────

/** GET /bi/forecast/metrics. */
export type MetricasDePrevisionBi = { metrics: string[]; methods: string[]; prophet_available: boolean; arima_available: boolean }

/** bi_forecasting_service.forecast: listas paralelas, una posición por periodo. */
export type PrevisionBi = {
  metric: string
  method: string
  horizon: number
  freq: string
  prophet_available: boolean
  arima_available: boolean
  history: number[]
  forecast: number[]
  lower_bound: number[]
  upper_bound: number[]
}

/** POST /bi/forecast/multi (`forecasts` repite `results`). */
export type PrevisionesBi = { results: PrevisionBi[]; forecasts: PrevisionBi[]; errors: Array<{ metric: string; error: string }>; total: number }

/** GET /bi/anomaly/info. */
export type CapacidadesDeAnomaliasBi = { sklearn_available: boolean; lgbm_available: boolean; methods: string[]; churn_features: string[] }

/** POST /bi/anomaly/detect (detect_anomalies + `anomalies`). */
export type DeteccionDeAnomaliasBi = {
  method_used: string
  sklearn_available: boolean
  total_points: number
  anomaly_count: number
  anomaly_indices: number[]
  anomaly_scores: number[]
  is_anomaly: boolean[]
  anomalies: Array<{ index: number; period: string | null; value: number; score: number }>
}

export type NivelDeAbandono = 'low' | 'medium' | 'high'

/** predict_churn()["clients"][i]. */
export type AbandonoDeClienteBi = { client_id: string; client_name: string; churn_probability: number; risk_level: NivelDeAbandono; top_factors: string[] }

/** predict_churn. */
export type PrediccionDeAbandonoBi = {
  method_used: string
  lgbm_available: boolean
  total_clients: number
  high_risk_count: number
  medium_risk_count: number
  low_risk_count: number
  clients: AbandonoDeClienteBi[]
}

/** POST /bi/churn/predict: con `client_id` (contrato heredado) devuelve solo ese cliente. */
export type ResultadoDeAbandonoBi = (AbandonoDeClienteBi & { method_used: string }) | PrediccionDeAbandonoBi

// ── Plataforma (bi_platform_service) ─────────────────────────────────────────

export type AristaDeLinajeBi = { id: string; source_table: string; target_table: string; transformation_sql: string; created_by: string; created_at: string; updated_at: string }
export type AccesoDePlataformaBi = { id: string; timestamp: string; user_id: string; entity_type: string; entity_id: string; action: string; extra: Record<string, unknown> }

/** get_lineage. */
export type LinajeDePlataformaBi = { edges: AristaDeLinajeBi[]; audit: AccesoDePlataformaBi[] }

/** bi_data_versioning_service.create_version_snapshot: una versión del historial de un conjunto de datos
 *  (30-11-2026, D4: el único versionado de datasets; antes `bi_platform_service.create_dataset_snapshot`). */
export type InstantaneaDeDatasetBi = {
  version_id: string
  dataset_key: string
  description: string
  record_count: number
  created_at: string
  created_by: string | null
}

/** bi_data_versioning_service.get_version_data: las filas tal como llegaron del conector. */
export type DatosDeInstantaneaBi = { version_id: string; record_count: number; created_at: string; records: Record<string, unknown>[] }

/** bi_data_versioning_service.list_versions (más reciente primero). */
export type VersionesDeDatasetBi = { dataset_key: string; versions: InstantaneaDeDatasetBi[]; count: number }

/** bi_data_versioning_service.diff_versions (filas añadidas y quitadas; muestra de 50). */
export type DiferenciaDeInstantaneasBi = {
  dataset_key: string
  version_a: { version_id: string; created_at: string | null; record_count: number }
  version_b: { version_id: string; created_at: string | null; record_count: number }
  added_count: number
  removed_count: number
  added: Record<string, unknown>[]
  removed: Record<string, unknown>[]
}

// ── Office 365 (bi_o365_service) ──────────────────────────────────────────────

/** get_config: sin el secreto (`secret_puesto` dice si hay uno guardado). */
export type ConfigO365 = {
  tenant_id: string
  client_id: string
  enabled: boolean
  sync_period: 'D7' | 'D30' | 'D90' | 'D180'
  enabled_reports: string[]
  last_sync_at: string | null
  secret_puesto: boolean
  /** Informes que el servidor sabe traer. */
  reports: string[]
}

/** run_sync. */
export type SincronizacionO365 = {
  ok: boolean
  synced: Array<{ report: string; ok: boolean; records?: number; error?: string }>
  period?: string
  error?: string
}

/** get_report_data: las filas son el CSV de Graph tal cual. */
export type InformeO365 = { report: string; rows: Array<Record<string, string>>; count: number; fetched_at: string | null }

/** get_adoption_summary: la misma forma con y sin datos; `note` solo sin datos. */
export type AdopcionO365 = {
  total_users: number
  active_users: number
  adoption_rate: number
  by_product: Record<string, number>
  fetched_at: string | null
  note?: string
}

// ── Informes programados (app/schemas/billing_reports.py) ─────────────────────

/** ScheduledReportOut. */
export type InformeProgramado = {
  id: string
  name: string
  metric: string | null
  frequency: string
  recipients: string[]
  informe_clave: string | null
  /** `informe` = programa de entrega de BI (canales, formato y webhooks en `/bi/delivery/schedules/{id}`). */
  report_type?: string | null
  include_pdf: boolean
  include_narrative: boolean
  /** 0 = lunes. */
  day_of_week: number | null
  day_of_month: number | null
  send_hour: number | null
  is_active: boolean
  last_run_at: string | null
  last_status: string | null
  last_error: string | null
  next_run_at: string | null
  created_at: string | null
}

/** ScheduledReportCreateOut. */
export type InformeProgramadoCreado = { ok: boolean; id: string }

/** ScheduledReportRunOut; con cola, 202 `respuesta_en_cola` con `status: 'queued'`. */
export type EjecucionDeInformeProgramado = { ok: boolean; recipients: string[]; status?: 'queued'; report_id?: string }

/** `GET /bi/delivery/schedules/{id}` (bi_report_delivery_service.publico): sin las URL de los webhooks. */
export type EntregaDeBi = {
  id: string
  name: string
  channels: string[]
  export_format: string
  send_only_on_change: boolean
  slack_webhook_puesto: boolean
  teams_webhook_puesto: boolean
}

/** `PUT /bi/delivery/schedules/{id}`: URL vacía o ausente = se conserva la guardada. */
export type CambioDeEntregaDeBi = {
  channels?: string[]
  export_format?: string
  send_only_on_change?: boolean
  slack_webhook_url?: string
  teams_webhook_url?: string
}

/** Emisor SSO de confianza de la incrustación; el secreto llega oculto (`********`) y vacío = se conserva. */
export type EmisorSsoBi = { issuer: string; algorithm: string; secret?: string | null }

/** `GET/PUT /bi/embed/config` (bi_embed_service.public_embed_config). */
export type ConfigDeIncrustacionBi = {
  allowed_origins: string[]
  csp_frame_ancestors: string[]
  sandbox_flags?: string[]
  default_ttl_minutes?: number
  sso_enabled: boolean
  sso_trusted_issuers: EmisorSsoBi[]
}
