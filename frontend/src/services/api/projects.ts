/**
 * services/api/projects.ts — Audit #C10 typed slice.
 */
import type { AxiosResponse } from 'axios'
import api from './_core'
import { LARGE_PAGE_SIZE } from '../../constants/pagination'
import type { UserPublic } from './users'

/** `ProjectStatus` (app/schemas/common_enums.py). */
export type ProjectStatus =
  | 'planning' | 'active' | 'on_hold' | 'paused' | 'completed' | 'closed' | 'cancelled' | 'archived'
/** `ProjectType` (app/schemas/common_enums.py). */
export type ProjectType = 'development' | 'maintenance' | 'rd' | 'internal' | 'consulting'
/** `ProjectRisk` (app/schemas/common_enums.py). */
export type ProjectRisk = 'low' | 'medium' | 'high' | 'critical'

/** `ProjectSummary` (app/schemas/projects.py): elemento de `GET /projects`.
 *  Auditoría 2026-11 (#25): el tipo anterior anunciaba `client_id`, `manager_id`,
 *  `end_date` y `budget`, que el listado no manda. */
export interface ProjectListItem {
  id: string
  code: string
  name: string
  project_type: ProjectType
  status: ProjectStatus
  risk_level: ProjectRisk
  pm_name: string | null
  client_name: string | null
  /** Si sus horas son facturables por defecto. */
  is_billable: boolean | null
  department: string | null
  budget_amount: number | null
  total_cost_spent: number | null
  budget_used_pct: number | null
  progress_pct: number | null
  team_size: number
  start_date: string | null
  end_date_planned: string | null
}

/** `ProjectPhaseOut` (app/schemas/projects.py). */
export interface ProjectPhase {
  id: string
  project_id: string
  name: string
  description: string | null
  order: number
  budget_hours: number | null
  start_date: string | null
  end_date: string | null
  status: ProjectStatus
  created_at: string
}

/** `ProjectOut` (app/schemas/projects.py): detalle, alta y edición. */
export interface ProjectDetail {
  id: string
  code: string
  name: string
  description: string | null
  project_type: ProjectType
  status: ProjectStatus
  risk_level: ProjectRisk
  client_name: string | null
  client_id: string | null
  department: string | null
  is_billable: boolean
  billing_rate: number | null
  budget_hours: number | null
  budget_amount: number | null
  contract_amount: number | null
  start_date: string | null
  end_date_planned: string | null
  end_date_real?: string | null
  tags: string | null
  jira_project_key: string | null
  pm_id: string | null
  project_manager: UserPublic | null
  pm_name: string | null
  billing_type: string | null
  retainer_amount: number | null
  retainer_day: number | null
  phases: ProjectPhase[]
  created_at: string
  total_hours_spent: number | null
  total_cost_spent: number | null
  budget_used_pct: number | null
  progress_pct: number | null
  team_size: number
  tasks_total: number
  tasks_done: number
}

/** Filtros de `GET /projects` (list_projects en app/api/v1/endpoints/projects). */
export interface ProjectListParams {
  status?: ProjectStatus
  project_type?: ProjectType
  pm_id?: string
  search?: string
  /** PENDIENTE 79: `activos` (por defecto en el servidor), `archivados` o `todos` (`FiltroArchivado` del kit). */
  archivo?: 'activos' | 'archivados' | 'todos'
  /** PENDIENTE 138: orden en el servidor (`name`, `code`, `project_type`, `status`, `risk_level`, `pm_name`,
   *  `start_date`, `end_date_planned`; con «-» delante, descendente). */
  sort?: string
  /** PENDIENTE 138: las cifras de la cabecera como filtro de servidor. */
  cifra?: 'riesgo' | 'presupuesto'
  page?: number
  page_size?: number
}

/** `GET /projects/summary` (PENDIENTE 138): cifras de cabecera de TODOS los proyectos con los filtros. */
export interface ResumenDeProyectos {
  total: number
  activos: number
  en_riesgo: number
  sobre_presupuesto: number
  por_estado: Record<string, number>
}

/** Elemento de `GET /projects/opciones` (PENDIENTE 138): la lista ligera de los selectores. Lo enriquecido de la
 *  lista (coste, consumo, avance, equipo) no viene: se lee de `list` o de la ficha. */
export type ProyectoDeOpciones = Omit<ProjectListItem, 'total_cost_spent' | 'budget_used_pct' | 'progress_pct' | 'team_size'>
  & Partial<Pick<ProjectListItem, 'total_cost_spent' | 'budget_used_pct' | 'progress_pct' | 'team_size'>>

/** Filtros de `opciones` y `resumen`. */
export type FiltrosDeProyectos = Pick<ProjectListParams, 'status' | 'project_type' | 'pm_id' | 'search' | 'archivo'>

/** `ProjectPhaseCreate` (app/schemas/projects.py). */
export interface ProjectPhaseCreatePayload {
  name: string
  description?: string | null
  order?: number
  budget_hours?: number | null
  start_date?: string | null
  end_date?: string | null
  status?: ProjectStatus
}

/** `BillingType` (app/schemas/projects.py). */
export type ProjectBillingType =
  | 'time_material'
  | 'fixed_price'
  | 'hourly_bag'
  | 'recurring_retainer'
  | 'retainer'
  | 'milestone'

/** `ProjectCreate` (app/schemas/projects.py). `code` es opcional: si falta, lo pone el servidor.
 *  Desde la auditoría 2026-11 (#25) admite también `status`, `risk_level`, `billing_type` y
 *  `retainer_*`, que el formulario de alta ya mandaba. */
export interface ProjectCreatePayload {
  name: string
  code?: string | null
  description?: string | null
  project_type?: ProjectType
  client_name?: string | null
  client_id?: string | null
  department?: string | null
  is_billable?: boolean
  billing_rate?: number | null
  budget_hours?: number | null
  budget_amount?: number | null
  contract_amount?: number | null
  start_date?: string | null
  end_date_planned?: string | null
  tags?: string | null
  jira_project_key?: string | null
  pm_id?: string | null
  phases?: ProjectPhaseCreatePayload[]
  status?: ProjectStatus
  risk_level?: ProjectRisk
  billing_type?: ProjectBillingType
  retainer_amount?: number | null
  retainer_day?: number | null
}

/** `ProjectUpdate` (app/schemas/projects.py). */
export interface ProjectUpdatePayload {
  name?: string | null
  description?: string | null
  project_type?: ProjectType | null
  status?: ProjectStatus | null
  risk_level?: ProjectRisk | null
  pm_id?: string | null
  client_name?: string | null
  client_id?: string | null
  department?: string | null
  budget_hours?: number | null
  budget_amount?: number | null
  contract_amount?: number | null
  billing_rate?: number | null
  start_date?: string | null
  end_date_planned?: string | null
  end_date_real?: string | null
  tags?: string | null
  jira_project_key?: string | null
  is_billable?: boolean | null
  billing_type?: ProjectBillingType | null
  retainer_amount?: number | null
  retainer_day?: number | null
}

export interface PhaseCreatePayload {
  name: string
  start_date?: string
  end_date?: string
  description?: string
}

export interface MemberAddPayload {
  user_id: string
  role: string
  allocation_pct?: number
  start_date?: string | null
  end_date?: string | null
  notes?: string | null
}

export interface ChangelogEntry {
  id: string
  title: string
  body: string
  created_at: string
  author_name: string
}

export interface RaciEntry {
  user_id: string
  user_name?: string
  task_or_phase: string
  role: 'R' | 'A' | 'C' | 'I'
}

export const projectsApi = {
  /** UNA petición (PENDIENTE 138): la página pedida o, sin `page_size`, la primera de `LARGE_PAGE_SIZE` (el máximo de
   *  `/projects`), con el total real en `meta.total`. Para un desplegable, `opciones` (todos, sin enriquecer); para
   *  una lista larga, páginas (`useListaPaginada`). Antes, sin `page`, se recorrían todas (`todasLasPaginas`). */
  list: (params?: ProjectListParams): Promise<AxiosResponse<ProjectListItem[]> & { meta?: { total?: number } }> =>
    api.get('/projects', { params: params?.page_size ? params : { ...params, page: params?.page ?? 1, page_size: LARGE_PAGE_SIZE } }),

  /** Todos los proyectos visibles para un selector, en una petición y sin enriquecer (dos consultas en el servidor). */
  opciones: (params?: FiltrosDeProyectos): Promise<ProyectoDeOpciones[]> =>
    api.get('/projects/opciones', { params }).then((r: { data: ProyectoDeOpciones[] }) => r.data ?? []),

  resumen: (params?: FiltrosDeProyectos): Promise<ResumenDeProyectos> =>
    api.get('/projects/summary', { params }).then((r: { data: ResumenDeProyectos }) => r.data),

  get: (id: string): Promise<AxiosResponse<ProjectDetail>> =>
    api.get(`/projects/${id}`),

  create: (data: ProjectCreatePayload): Promise<AxiosResponse<ProjectDetail>> =>
    api.post('/projects', data),

  update: (id: string, data: ProjectUpdatePayload): Promise<AxiosResponse<ProjectDetail>> =>
    api.patch(`/projects/${id}`, data),

  delete: (id: string): Promise<AxiosResponse<{ ok: boolean }>> =>
    api.delete(`/projects/${id}`),

  team: (id: string): Promise<AxiosResponse<unknown>> =>
    api.get(`/projects/${id}/team`),

  members: (id: string): Promise<AxiosResponse<unknown>> =>
    api.get(`/projects/${id}/members`),

  addMember: (id: string, data: MemberAddPayload): Promise<AxiosResponse<unknown>> =>
    api.post(`/projects/${id}/members`, data),

  /** Papel, dedicación, periodo y notas. */
  updateMember: (id: string, memberId: string, data: Partial<Omit<MemberAddPayload, 'user_id'>>): Promise<AxiosResponse<unknown>> =>
    api.patch(`/projects/${id}/members/${memberId}`, data),

  addPhase: (id: string, data: ProjectPhaseCreatePayload): Promise<AxiosResponse<ProjectPhase>> =>
    api.post(`/projects/${id}/phases`, data),

  updatePhase: (id: string, phaseId: string, data: Partial<ProjectPhaseCreatePayload>): Promise<AxiosResponse<ProjectPhase>> =>
    api.patch(`/projects/${id}/phases/${phaseId}`, data),

  removeMember: (id: string, memberId: string): Promise<AxiosResponse<{ ok: boolean }>> =>
    api.delete(`/projects/${id}/members/${memberId}`),

  milestones: (params?: Record<string, unknown>): Promise<AxiosResponse<unknown>> =>
    api.get('/projects/milestones', { params }),

  evm: (id: string): Promise<AxiosResponse<unknown>> =>
    api.get(`/projects/${id}/evm`),

  evmPortfolio: (): Promise<AxiosResponse<unknown>> =>
    api.get('/projects/evm/portfolio'),
} as const
