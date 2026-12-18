/**
 * Tipos de respuesta de los endpoints mas usados del cliente (_core.ts).
 *
 * Auditoria 2026-11 (#39): _core.ts tenia ~980 llamadas que devolvian
 * AxiosResponse<any>. El backend responde estos recursos con `dict` (no hay
 * esquema de salida en app/schemas: alli solo estan los de entrada, RiskIn,
 * ContractIn, EpicIn, SprintCreate...), asi que los campos de aqui son los que
 * leen las pantallas y los que confirman esos esquemas de entrada; el indice
 * `[extra: string]: unknown` deja leer el resto sin `any`.
 *
 * Las listas llegan ya desenvueltas por el interceptor de _core.ts
 * (APIListResponse `{items, meta}` -> `res.data = items`).
 */

/** client_service (lista y ficha). D-37 (duplicados, 30-11-2026): la ÚNICA definición del
 *  cliente; antes `ClientsPage` tenía la suya con los campos de la ficha. */
export interface Client {
  id: string
  name?: string
  short_name?: string
  tax_id?: string
  status?: string
  industry?: string | null
  notes?: string
  website?: string
  country?: string
  city?: string
  address?: string
  /** Teléfono y email generales de la empresa. */
  phone?: string
  email?: string
  primary_contact_id?: string | null
  /** Reflejo de solo lectura del contacto principal (persona). */
  contact_name?: string
  contact_email?: string
  contact_phone?: string
  contact_role?: string
  account_manager_name?: string
  projects_count?: number
  tickets_count?: number
  invoices_count?: number
  portal_users_count?: number
  portal_config?: { sla_tier?: string } | null
  /** Solo en el detalle (client_service.get_client_detail). */
  projects?: Array<{ id: string; code?: string; name?: string; status?: string }>
  contracts?: unknown[]
  licenses?: unknown[]
  portal_users?: unknown[]
  [extra: string]: unknown
}

/** client_service.list_contacts. */
export interface ClientContact {
  id: string
  full_name: string
  email?: string | null
  phone?: string | null
  job_title?: string | null
  role: string
  is_primary?: boolean
  notes?: string | null
  is_active?: boolean
  /** Usuario del portal enlazado al contacto (null: sin acceso). */
  portal_user_id?: string | null
  /** null: sin acceso al portal; false: su usuario del portal está desactivado. */
  portal_active?: boolean | null
  /** 23-11-2026 (portal_usuarios): su usuario del portal está archivado. */
  portal_archived?: boolean | null
}

/** RiskIn: probability e impact son cualitativos (low/medium/high...). Algunas
 *  vistas calculan con la puntuacion numerica: se aceptan los dos. */
export interface Risk {
  id: string
  title?: string
  description?: string | null
  category?: string | null
  probability?: string | number
  impact?: string | number
  status?: string
  owner_id?: string | null
  cost_impact_min?: number | null
  cost_impact_max?: number | null
  [extra: string]: unknown
}

/** Persona de un recurso (`GET /users/load`, campo `user`). */
export interface ResourceUser {
  id?: string
  full_name?: string
  job_title?: string
  department?: string
  role?: string
  email?: string
  hourly_rate?: number | string | null
  weekly_capacity_hours?: number | string
  /** Proveedor si es un recurso externo (rol `subcontractor`). */
  external_company?: string | null
}

/** Carga de una persona (`GET /users/load`). D-37: antes vivía en `ResourcesPage`. */
export interface Resource {
  [key: string]: unknown
  user?: ResourceUser
  full_name?: string
  job_title?: string
  department?: string
  current_load_pct?: number
  hours_this_week?: number
  active_projects?: number
  hourly_rate?: number | string | null
}

/** GET /risks/{project_id}: no es una lista, es `{risks, summary}`. */
export interface RiesgosDelProyecto<R = Risk> {
  risks: R[]
  summary: { total: number; open: number; by_level: Record<string, number>; critical_count: number; high_count: number }
}

/** ContractIn / ContractUpdate. */
export interface Contract {
  id: string
  name?: string
  project_id?: string
  client_id?: string | null
  client_name?: string
  contract_type?: string
  status?: string
  total_amount?: number | null
  hourly_rate?: number | null
  [extra: string]: unknown
}

/** EpicIn / epics_service: la epica tiene `title`, no `name`. */
export interface Epic {
  id: string
  title?: string
  description?: string | null
  color?: string
  status?: string
  priority?: string
  start_date?: string | null
  end_date?: string | null
  [extra: string]: unknown
}

/** SprintCreate / SprintUpdate. */
export interface Sprint {
  id: string
  project_id?: string
  name?: string
  goal?: string | null
  status?: string
  start_date?: string | null
  end_date?: string | null
  [extra: string]: unknown
}

/** cmdb_service.list_sla_calendars (`GET /cmdb/sla-calendars`, lista desenvuelta).
 *  Columnas con valor por defecto (09:00, 18:00, "1,2,3,4,5"): llegan siempre. */
export interface SlaCalendar {
  id: string
  name: string
  timezone: string
  work_start: string
  work_end: string
  /** CSV: 1=lunes ... 7=domingo. */
  work_days: string
  holiday_count?: number
  /** Festivos generales de la empresa: cuentan en todos sus SLA (migración 174). */
  applies_to_all?: boolean
  /** D-04 residual (migración 232): cuenta los festivos de Ajustes › calendario laboral (por defecto, sí). */
  cuenta_festivos_empresa?: boolean
}

/** cmdb_service.create_sla_calendar. */
export interface SlaCalendarCreado { id: string; name: string }

// ── Enterprise (EnterprisePage) ──────────────────────────────────────────────

/** cab_service.webhooks_entrantes.trigger_out (`GET /webhooks`, lista desenvuelta). */
export interface WebhookEntrante {
  id: string
  name: string
  slug: string
  workflow_id: string | null
  is_active: boolean
  fire_count: number
  last_fired_at: string | null
  slug_rotated_at: string | null
  slug_expires_at: string | null
  /** Ruta relativa al origen: `/api/v1/webhooks/fire/{slug}`. */
  endpoint: string
}

/** create_webhook_trigger: el secreto solo se ve aqui. */
export interface WebhookEntranteCreado { ok: boolean; id: string; secret: string; endpoint: string }

/** get_webhook_logs (ultimas 50). */
export interface LlamadaDeWebhook {
  id: string
  status: string
  error: string | null
  received_at: string
  payload_preview: string
  /** El cuerpo recibido (hasta 20 000 caracteres). */
  payload?: string
  /** D-17: intentos de proceso (los reintentos propios del sitio común). */
  intentos?: number
}

/** schemas.billing_reports.AutomationWorkflowOut (`GET /billing-reports/automation-workflows`). */
export interface FlujoDeAutomatizacion {
  id: string
  name: string
  description?: string | null
  project_id?: string | null
  project_name?: string | null
  is_global: boolean
  status: string
  trigger_type: string
  run_count: number
  success_count: number
  error_count: number
  last_run_at?: string | null
  /** WorkflowStepConfigOut; la política de reintentos va en `config.retry`. */
  steps?: PasoDeFlujo[]
  /** Nombres de los webhooks entrantes que lo disparan (solo en la lista; PENDIENTE 90). */
  webhooks?: string[]
}

/** schemas.billing_reports.WorkflowExecutionOut (`GET …/automation-workflows/{id}/executions`). */
export interface EjecucionDeFlujo {
  id: string
  status: string
  current_step: number
  error?: string | null
  started_at?: string | null
  completed_at?: string | null
}

/** Respuesta de `POST …/automation-workflows/{id}/run`. */
export interface ResultadoDeEjecutarFlujo {
  ok: boolean
  processed: number
  errors: number
}

/** Política de reintentos de un paso (`PATCH …/steps/{step_id}/retries`; 0–10 reintentos, 0–120 s). */
export interface ReintentosDePaso {
  max_retries: number
  delay_seconds: number
  backoff: 'none' | 'linear' | 'exponential'
}

/** schemas.billing_reports.WorkflowStepConfigOut. */
export interface PasoDeFlujo {
  id: string
  order: number
  step_type: string
  name?: string | null
  config: { retry?: Partial<ReintentosDePaso> } & Record<string, unknown>
}

/** `PATCH /billing-reports/automation-workflows/{wf_id}`: lo que edita la pantalla. */
export interface CambioDeFlujo {
  name?: string
  description?: string | null
  status?: string
}

/** cab_service.gdpr.list_gdpr_requests. */
export interface SolicitudRgpd {
  id: string
  request_type: string
  status: string
  subject_email: string | null
  /** null si la persona ya no existe (`subject_deleted`). */
  subject_name: string | null
  subject_deleted: boolean
  /** PENDIENTE 59: el interesado y quien la registró (no se muestran); no pueden rechazarla. */
  subject_user_id?: string | null
  requestor_id?: string | null
  /** Interesado que solo existe en los consentimientos de BI (migración 263); nunca se enseña su identificador. */
  subject_bi?: boolean
  deadline: string | null
  completed_at: string | null
  processor: string | null
  created_at: string | null
  notes: string | null
  /** Acceso o portabilidad completada: hay copia que descargar (revisión GRC 16-11-2026). */
  has_export: boolean
}

/** cab_service.gdpr.listar_limitaciones (migración 263): limitación del tratamiento, art. 18. */
export interface LimitacionRgpd {
  id: string
  subject_label: string | null
  motivo: string | null
  desde: string | null
  levantada_at: string | null
  levantada_por_nombre: string | null
  motivo_levantamiento: string | null
}

/** create_gdpr_request. */
export interface SolicitudRgpdCreada { ok: boolean; id: string; deadline: string }
/** process_gdpr_request: `data` es la exportacion (portabilidad/acceso) o el detalle del borrado. */
export interface SolicitudRgpdProcesada { ok: boolean; status: string; data: Record<string, unknown> | null }

/** cab_service.correo: plantilla del sistema (SYSTEM_EMAIL_TEMPLATES) o propia. */
export interface PlantillaDeCorreo {
  id: string
  name: string
  subject: string
  category: string
  variables: string[]
  /** Solo en las propias. */
  body_html?: string
  body_text?: string | null
  is_system: boolean
  created_by?: string | null
}
/** list_email_templates. */
export interface CatalogoDeCorreo { system: PlantillaDeCorreo[]; custom: PlantillaDeCorreo[] }
/** get_email_logs. */
export interface EnvioDeCorreo {
  id: string
  to: string
  subject: string
  status: string
  source: string | null
  cc?: string[]
  body_preview?: string | null
  sent_at: string | null
  created_at: string | null
}
/** send_email_action. */
export interface CorreoEnviado { ok: boolean; sent: boolean; simulated: boolean; status: 'sent' | 'failed' | 'simulated'; to: string[]; subject: string }

/** cab_service.integraciones.list_integrations (`config` ya descifrado). */
export interface IntegracionOAuth {
  id: string
  integration_type: string
  name: string | null
  is_active: boolean
  last_sync_at: string | null
  sync_errors: number
  last_error: string | null
  config: Record<string, string>
  has_token: boolean
  created_by: string | null
}
/** create_integration (`jira_config` si se guardo como la conexion Jira de la empresa). */
export interface IntegracionGuardada { ok: boolean; id: string; updated: boolean; jira_config?: boolean }
/** desactivar_integracion / DELETE /integrations-hub/jira/config. */
export interface IntegracionDesactivada { ok: boolean; id?: string; deactivated: boolean }
/** run_integration_sync y POST /integrations-hub/jira/sync. */
export interface SincronizacionDeIntegracion { ok: boolean; synced: number; errors: string[] }
/** POST /integrations-hub/slack|teams/test. */
export interface PruebaDeMensajeria { ok: boolean; message: string }
/** POST /integrations-hub/jira/test. */
export interface PruebaDeJira { ok: boolean; projects: Array<{ key: string; name: string }>; total: number }
/** jira_service.config_del_hub: sin token; `configured: false` y nada mas si no hay conexion. */
export interface ConfigJiraDelHub {
  configured: boolean
  id?: string
  name?: string
  base_url?: string
  email?: string
  project_key?: string
  has_token?: boolean
  is_active?: boolean
  last_sync_at?: string | null
}

/** enterprise_service.auditoria_y_permisos.get_audit_log: fila. */
export interface EventoDeAuditoria {
  id: string
  user_name: string | null
  ip_address: string | null
  action: string
  resource: string | null
  resource_id: string | null
  resource_name: string | null
  old_values: Record<string, unknown> | null
  new_values: Record<string, unknown> | null
  created_at: string
}
/** get_audit_log: pagina (no es APIListResponse: `logs` + total/page/pages). */
export interface PaginaDeAuditoria { total: number; page: number; pages: number; logs: EventoDeAuditoria[] }

/** db.cadena_auditoria.verificar. */
export interface VerificacionDeCadena {
  organization_id: string | null
  ok: boolean
  rows_checked: number
  breaks: Array<{ id: string; seq: number | null; reason: string; expected_seq?: number }>
  breaks_total: number
  head: { seq: number; entry_hash: string | null }
  checked_at: string
  expected_head?: { seq: number; found: boolean }
}

/** enterprise_service.sso.serialize_sso. */
export interface ConfigSso {
  id: string
  provider: string
  name: string | null
  groups_claim: string | null
  is_active: boolean
  is_default: boolean
  saml_entity_id: string | null
  saml_sso_url: string | null
  saml_slo_url: string | null
  has_certificate: boolean
  saml_attribute_email: string | null
  saml_attribute_name: string | null
  saml_attribute_role: string | null
  oidc_client_id: string | null
  has_oidc_secret: boolean
  oidc_discovery_url: string | null
  oidc_scopes: string | null
  role_mapping: Record<string, string>
  organization_id: string | null
  auto_create_users: boolean
  default_role: string | null
  allowed_domains: string | null
  // PENDIENTE 63: Entra ID en la aplicación y el portal (la clave privada nunca vuelve: solo `has_oidc_private_key`).
  ambito?: 'app' | 'portal'
  entra_tenant_ids?: string | null
  has_oidc_certificate?: boolean
  oidc_certificate_thumbprint?: string | null
  has_oidc_private_key?: boolean
  confiar_mfa_del_idp?: boolean
  asignacion_de_clientes?: { grupos?: Record<string, string>; dominios?: Record<string, string> }
  created_at: string | null
}
/** validate_sso_config. */
export interface ValidacionSso { valid: boolean; issues: string[]; provider: string; redirect_uri_hint?: string }

/** bookings: list_api_keys_records. */
export interface ClaveDeApi {
  id: string
  name: string
  key_prefix: string
  scopes: string[]
  is_active: boolean
  rate_limit_per_hour: number
  rate_limit_per_day: number
  requests_today: number
  last_used_at: string | null
  expires_at: string | null
  created_at: string | null
}
/** create_api_key_record: la clave completa solo se ve aqui. */
export interface ClaveDeApiCreada { id: string; name: string; key: string; key_prefix: string; warning: string }
