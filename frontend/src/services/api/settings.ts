/**
 * services/api/settings.ts — Audit #C10 typed slice.
 */
import type { AxiosResponse } from 'axios'
import api, { type PathId } from './_core'

/** `SettingOut` (app/schemas/settings.py): `GET /settings/general` devuelve una lista. */
export interface GeneralSetting {
  key: string
  value: string | null
  description: string | null
}

/** PENDIENTE 97 (`app/services/idiomas_del_portal.py`): idiomas que ofrece el portal y el de por defecto. */
export interface IdiomasDelPortal {
  idiomas_activos: string[]
  idioma_por_defecto: string
}

/** Alias histórico de `GeneralSetting` (antes en services/settingsApi.ts). */
export type SettingOut = GeneralSetting

/** `DepartmentOut` (app/schemas/settings.py). */
export interface DepartmentOut {
  id: string
  name: string
  description: string | null
  manager_id: string | null
  area_id: string | null
  is_active: boolean
}

/** Rol tal como lo devuelve `list_roles` (app/services/advanced_config_service.py). */
export interface CustomRole {
  id: string
  name: string
  description: string | null
  color: string | null
  is_system: boolean
  module_access: Record<string, unknown>
  permissions: Record<string, unknown>
}

/** Elemento de `/advanced-config/modules`. */
export interface ModuleOption {
  id: string
  label: string
}

export type LogLevel = 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL'

/** `GET /settings/log-level` (get_log_level en app/api/v1/endpoints/settings.py). */
export interface LogLevelResponse {
  root: string
  contecflow: string
  uvicorn: string
  uvicorn_error: string
  uvicorn_access: string
  valid_levels: string[]
}

/** `LogLevelPayload` (app/schemas/settings.py). */
export interface LogLevelPayload {
  level: LogLevel
  logger?: string | null
}

/** `POST /settings/log-level` (set_log_level). */
export interface LogLevelChange {
  ok: boolean
  logger: string
  level: string
  affected: string[]
}

/** Un ajuste de `get_runtime_group` (app/services/settings_service/runtime.py). */
export interface RuntimeSetting {
  key: string
  type: 'int' | 'float' | 'bool' | 'str'
  label: string
  value: string | number | boolean | null
  plataforma: boolean
}

/** `GET /settings/runtime/{group}`. */
export interface RuntimeFlagsResponse {
  group: string
  items: RuntimeSetting[]
}

/** Claves de `PROVIDER_REGISTRY` (app/services/integration_credentials_service.py).
 *  Auditoría 2026-11 (#25): la lista anterior (jira, github, gitlab, salesforce, m365,
 *  aws_kms...) no coincidía con el registro del servidor. */
export type IntegrationProvider =
  | 'smtp'
  | 'sd_mailbox'
  | 'monitoring'
  | 'aws_s3'
  | 'almacen_empresa'
  | 'ms_graph'
  | 'slack'
  | 'twilio'
  | 'stripe'
  | 'docusign'
  | 'adobe_sign'
  | 'ai_providers'
  | 'webhooks'
  | 'open_exchange_rates'
  | 'deepl'
  | 'azure_translator'

/** Elemento de `list_providers` (app/services/integration_credentials_service.py). */
export interface IntegrationStatus {
  provider: IntegrationProvider
  label: string
}

/** Un campo de `describe_provider` (app/services/integration_credentials_service.py). */
export interface IntegrationField {
  key: string
  type: string
  label: string
  is_secret: boolean
  value: string | number | boolean | null
  configured: boolean
  source: 'db' | 'env' | 'unset'
}

/** `GET /settings/integrations/{provider}` (describe_provider). */
export interface IntegrationProviderConfig {
  provider: IntegrationProvider
  label: string
  items: IntegrationField[]
}

/** `PUT /settings/integrations/{provider}/{key}` (set_credential). */
export interface IntegrationFieldUpdate {
  provider: IntegrationProvider
  key: string
  configured: boolean
  source: 'db' | 'unset'
  is_secret?: boolean
}

export interface IntegrationTestResult {
  ok: boolean
  detail?: string
  status_code?: number
  /** Incidencia 10 (23-11-2026): código traducible (`err_srv.<code>`) y sus datos. */
  code?: string
  params?: Record<string, unknown>
}

export interface AuditLogParams {
  module?: string
  actor?: string
  days?: number
  page?: number
  page_size?: number
}

export interface AuditLogEntry {
  id: string
  action: string
  module: string
  actor_id?: string
  actor_name?: string
  detail?: string
  at: string
}

/** Respuesta de `/settings/db-growth`: `codigo` es la tabla (la pantalla enseña su nombre traducido). */
export interface CrecimientoDeLaBase {
  disponible: boolean
  umbral_bytes: number
  total_bytes: number | null
  superan: number
  tablas: { codigo: string; bytes: number; filas: number; supera: boolean }[]
}

export const settingsApi = {
  general: (): Promise<AxiosResponse<GeneralSetting[]>> =>
    api.get('/settings/general'),

  // Antes en services/settingsApi.ts (D-10)
  getGeneral: (): Promise<AxiosResponse<GeneralSetting[]>> => api.get('/settings/general'),
  updateSetting: (key: PathId, value: string): Promise<AxiosResponse<GeneralSetting>> => api.patch(`/settings/general/${key}`, { value }),

  // Departments
  getDepartments: (): Promise<AxiosResponse<DepartmentOut[]>> => api.get('/settings/departments'),
  createDepartment: (data: Record<string, unknown>) => api.post('/settings/departments', data),
  updateDepartment: (id: PathId, data: Record<string, unknown>) => api.patch(`/settings/departments/${id}`, data),
  deleteDepartment: (id: PathId) => api.delete(`/settings/departments/${id}`),

  logLevel: (): Promise<AxiosResponse<LogLevelResponse>> =>
    api.get('/settings/log-level'),

  setLogLevel: (data: LogLevelPayload): Promise<AxiosResponse<LogLevelChange>> =>
    api.post('/settings/log-level', data),

  runtimeGroup: (group: string): Promise<AxiosResponse<RuntimeFlagsResponse>> =>
    api.get(`/settings/runtime/${group}`),

  // Devuelve la fila `AppSetting` guardada (set_runtime_value); nadie la lee.
  setRuntime: (group: string, key: string, value: string | number | boolean | null): Promise<AxiosResponse<unknown>> =>
    api.put(`/settings/runtime/${group}/${key}`, { value: String(value) }),

  /** Qué falta por configurar en la empresa, medido (revisión 2026-11). */
  setupChecklist: (): Promise<AxiosResponse<unknown>> => api.get('/settings/setup-checklist'),
  // Revisión 2026-11: marca de la empresa (la usan los PDF).
  branding: (orgId: string): Promise<AxiosResponse<unknown>> => api.get(`/orgs/${orgId}/branding`),
  saveBranding: (orgId: string, data: Record<string, string>): Promise<AxiosResponse<unknown>> => api.put(`/orgs/${orgId}/branding`, data),
  resetBranding: (orgId: string): Promise<AxiosResponse<unknown>> => api.delete(`/orgs/${orgId}/branding`),
  /** PENDIENTE 96: logotipo de la empresa (PNG, JPEG o WebP; el servidor valida tipo y tamaño). */
  subirLogotipo: (orgId: string, fichero: File): Promise<AxiosResponse<unknown>> => {
    const fd = new FormData(); fd.append('file', fichero)
    return api.post(`/orgs/${orgId}/branding/logotipo`, fd)
  },
  quitarLogotipo: (orgId: string): Promise<AxiosResponse<unknown>> => api.delete(`/orgs/${orgId}/branding/logotipo`),

  /** ¿Está armado el aislamiento entre empresas en la base (RLS)? */
  dbIsolation: (): Promise<AxiosResponse<{ armed: boolean; role?: string; tables_with_rls?: number; tables_expected?: number; reason?: string | null }>> =>
    api.get('/settings/db-isolation'),

  /** Tamaño de la base por tabla y aviso de crecimiento (PENDIENTE 79, pieza 7; solo superadmin). */
  dbGrowth: (): Promise<AxiosResponse<CrecimientoDeLaBase>> => api.get('/settings/db-growth'),

  /** Fusiona por clave; un texto vacío quita la personalización. Devuelve todas. */
  saveAppTranslations: (translations: Record<string, unknown>): Promise<AxiosResponse<Record<string, Record<string, Record<string, string>>>>> =>
    api.put('/settings/app-translations', { translations }),

  /** PENDIENTE 97: idiomas que ofrece el portal de clientes de la empresa y el de por defecto. */
  idiomasDelPortal: (): Promise<AxiosResponse<IdiomasDelPortal & { idiomas_del_portal: string[] }>> =>
    api.get('/settings/portal-languages'),
  /** Los dos a la vez; 422 con código si no queda ninguno activo o el de por defecto no está entre ellos. */
  guardarIdiomasDelPortal: (datos: IdiomasDelPortal): Promise<AxiosResponse<IdiomasDelPortal>> =>
    api.put('/settings/portal-languages', datos),

  integrations: (): Promise<AxiosResponse<{ providers: IntegrationStatus[] }>> =>
    api.get('/settings/integrations'),

  integrationProvider: (provider: IntegrationProvider): Promise<AxiosResponse<IntegrationProviderConfig>> =>
    api.get(`/settings/integrations/${provider}`),

  setIntegration: (
    provider: IntegrationProvider,
    key: string,
    value: string | number | boolean | null | undefined,
  ): Promise<AxiosResponse<IntegrationFieldUpdate>> =>
    api.put(`/settings/integrations/${provider}/${key}`, { value: value == null ? '' : String(value) }),

  testIntegration: (provider: IntegrationProvider): Promise<AxiosResponse<IntegrationTestResult>> =>
    api.post(`/settings/integrations/${provider}/test`),
} as const

// Advanced config API
export const advancedConfigApi = {
  // Roles
  getRoles: (): Promise<AxiosResponse<CustomRole[]>> => api.get('/advanced-config/roles'),
  getModules: (): Promise<AxiosResponse<ModuleOption[]>> => api.get('/advanced-config/modules'),
  createRole: (data: Record<string, unknown>) => api.post('/advanced-config/roles', data),
  updateRole: (id: PathId, data: Record<string, unknown>) => api.patch(`/advanced-config/roles/${id}`, data),
  deleteRole: (id: PathId) => api.delete(`/advanced-config/roles/${id}`),

  // Alert configs
  getAlertConfigs: () => api.get('/advanced-config/alert-configs'),
  updateAlertConfig: (alertType: PathId, data: Record<string, unknown>) => api.patch(`/advanced-config/alert-configs/${alertType}`, data),

  // D-08 (30-11-2026): fuera los métodos de las rutas obsoletas `/advanced-config/task-types`,
  // `/rate-tables` y `/vacation-policies` (0 llamantes; las tarifas son `/rate-cards`).

  // Vacation policies
  getVacationBalances: (year: PathId) => api.get(`/advanced-config/vacation-balances?year=${year}`),
  updateVacationBalance: (userId: PathId, year: PathId, days: number) => api.patch(`/advanced-config/vacation-balances/${userId}?year=${year}&days_entitled=${days}`),

  // Offices
  getOffices: () => api.get('/advanced-config/offices'),
  createOffice: (data: Record<string, unknown>) => api.post('/advanced-config/offices', data),
  updateOffice: (id: PathId, data: Record<string, unknown>) => api.patch(`/advanced-config/offices/${id}`, data),
  deleteOffice: (id: PathId) => api.delete(`/advanced-config/offices/${id}`),

  // Numbering
  getNumbering: () => api.get('/advanced-config/numbering'),
  updateNumbering: (entity: PathId, data: Record<string, unknown>) => api.patch(`/advanced-config/numbering/${entity}`, data),
  resetNumbering: (entity: PathId) => api.post(`/advanced-config/numbering/${entity}/reset`),

  // Custom fields
  getCustomFields: (entity?: PathId) => api.get(`/advanced-config/custom-fields${entity ? `?entity=${entity}` : ''}`),
  createCustomField: (data: Record<string, unknown>) => api.post('/advanced-config/custom-fields', data),
  updateCustomField: (id: PathId, data: Record<string, unknown>) => api.patch(`/advanced-config/custom-fields/${id}`, data),
  deleteCustomField: (id: PathId) => api.delete(`/advanced-config/custom-fields/${id}`),

  // Templates
  getTemplates: () => api.get('/advanced-config/templates'),
  createTemplate: (data: Record<string, unknown>) => api.post('/advanced-config/templates', data),
  deleteTemplate: (id: PathId) => api.delete(`/advanced-config/templates/${id}`),
}
