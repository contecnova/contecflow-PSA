// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { RiesgosDelProyecto, Sprint } from './tipos'
import type { ConfirmacionOk, Entregable, EntregablesDelProyecto } from './tipos-alm'
import type { CampoPersonalizado, CamposPersonalizadosGuardados, CargaDeAprobadores, ConfirmacionDeAprobaciones, CuellosDeBotella, EstadisticasDeAprobacion, EstadoDelFlujoDeProyecto, FlujoDeAprobacion, FlujoDelProyecto, FueraDeLaOficina, GrupoDeAprobadores, PasoDeAprobacion, PlantillaDeFlujo, SimulacionDeFlujo, SolicitudDeAprobacion, FichaDeSolicitud, SolicitudPendienteDeMi, TipoDeIncidencia, ValidacionDeFlujo, ValorDeCampoPersonalizado } from './tipos-rendimiento'
import type { BloqueoLegal, EstadoDeControlesDelMarco, EvidenciaDeCumplimiento, MarcosDeCumplimiento, PoliticaDeRetencion, PoliticasDeRetencion, ResultadoDeRetencion, VistaPreviaDeRetencion } from './tipos-grc'
import type { Oportunidad, OportunidadConvertida, ActividadDeOportunidad, PlantillaDePropuesta, Propuesta, PropuestaEnviada, PropuestaGenerada } from './tipos-personas'
import type { LlamadaDeModuloDeIa, ModuloDeIaActualizado, ModuloDeIaGobernado, PaqueteDePolitica, PlantillaDeImportacion, ResultadoDeImportacion, TrabajoDeImportacion, UsoDeModulosDeIa, ValidacionDeImportacion, VersionDeInstrucciones, VersionDeInstruccionesCompleta } from './tipos-plataforma'
import type { Borrado, Burndown, Burnup, BusquedaNql, CambioDeFechas, CambioImplementado, CambiosDelProyecto, FichaDeSolicitudDeCambio, CasoUat, CasosUat, CheckinDeResultadoClave, DependenciaDeEpica, DependenciaDeTarea, Despliegue, EntregableDeLaCartera, EpicaDetalle, EpicaSerializada, FechasMasivas, FlujoAcumulado, FlujoInicializado, FotoDeFlujoAcumulado, InformeUat, Objetivo, ObjetivoBorrado, ObjetivoCreado, PlanDeSprint, PlanDeSprintActualizado, PlanDeSprintGenerado, PlantillaCreada, PlantillaDeProyecto, ProyectoDesdePlantilla, PullRequest, ResultadoClave, Retrospectiva, RetrospectivaGuardada, RiesgoAbiertoDeLaCartera, RiesgoSerializado, RoadmapDeEpicas, SolicitudDeCambio, SprintCerrado, SprintDelProyecto, SprintIniciado, TareaDeSprint, TareaEnlazada, TareasAnadidasAlSprint, TiposDeIncidenciaInicializados, TransicionDeCambio, TransicionDelFlujo, Velocidad, WebhooksGit, ResumenDeGit } from './tipos-proyectos'
import type { BusquedaGlobal, CargaDeRecurso, Cartera, ConfirmacionAnalitica, KpisDelCuadroDeMando, PanelDeCartera, PlanificacionSugerida, ProductividadDelEquipo, RentabilidadDeProyecto, SaludDeProyecto } from './tipos-analitica'
import { GOVERNANCE_LOGS_LIMIT } from '../../constants/pagination'
import api, { type PathId, type QueryParams } from './_core'

// ── Approvals ─────────────────────────────────────────────────────────────────
export const approvalsApi = {
  listWorkflows:     (params?: QueryParams): Promise<AxiosResponse<FlujoDeAprobacion[]>>      => api.get('/approvals/workflows', { params }),
  listTemplates:     (): Promise<AxiosResponse<PlantillaDeFlujo[]>>            => api.get('/approvals/workflow-templates'),
  getWorkflow:       (id: PathId): Promise<AxiosResponse<FlujoDeAprobacion>>          => api.get(`/approvals/workflows/${id}`),
  createWorkflow:    (d: unknown): Promise<AxiosResponse<FlujoDeAprobacion>>           => api.post('/approvals/workflows', d),
  createFromTemplate:(d: unknown): Promise<AxiosResponse<FlujoDeAprobacion>>           => api.post('/approvals/workflows/from-template', d),
  updateWorkflow:    (id: PathId, d: unknown): Promise<AxiosResponse<FlujoDeAprobacion>>       => api.patch(`/approvals/workflows/${id}`, d),
  validateWorkflow:  (id: PathId): Promise<AxiosResponse<ValidacionDeFlujo>>          => api.get(`/approvals/workflows/${id}/validate`),
  publishWorkflow:   (id: PathId): Promise<AxiosResponse<FlujoDeAprobacion>>          => api.post(`/approvals/workflows/${id}/publish`),
  cloneVersion:      (id: PathId, d: unknown): Promise<AxiosResponse<FlujoDeAprobacion>>       => api.post(`/approvals/workflows/${id}/clone-version`, d || {}),
  deleteWorkflow:    (id: PathId): Promise<AxiosResponse<ConfirmacionDeAprobaciones>>          => api.delete(`/approvals/workflows/${id}`),
  addStep:           (wid: PathId, d: unknown): Promise<AxiosResponse<PasoDeAprobacion>>      => api.post(`/approvals/workflows/${wid}/steps`, d),
  updateStep:        (wid: PathId, sid: PathId, d: unknown): Promise<AxiosResponse<PasoDeAprobacion>> => api.patch(`/approvals/workflows/${wid}/steps/${sid}`, d),
  deleteStep:        (wid: PathId, sid: PathId): Promise<AxiosResponse<ConfirmacionDeAprobaciones>>    => api.delete(`/approvals/workflows/${wid}/steps/${sid}`),
  simulate:          (d: unknown): Promise<AxiosResponse<SimulacionDeFlujo>>           => api.post('/approvals/simulate', d),
  bottlenecks:       (params?: QueryParams): Promise<AxiosResponse<CuellosDeBotella>>      => api.get('/approvals/analytics/bottlenecks', { params }),
  approverLoad:      (params?: QueryParams): Promise<AxiosResponse<CargaDeAprobadores>>      => api.get('/approvals/analytics/approver-load', { params }),
  listRequests:      (params?: QueryParams): Promise<AxiosResponse<SolicitudDeAprobacion[]>>      => api.get('/approvals/requests', { params }),
  pendingMyAction:   (): Promise<AxiosResponse<SolicitudPendienteDeMi[]>>            => api.get('/approvals/requests/pending-my-action'),
  // 15-12-2026: ficha de una solicitud (qué se aprueba y su circuito).
  detalle:           (id: PathId): Promise<AxiosResponse<FichaDeSolicitud>>          => api.get(`/approvals/requests/${id}/detail`),
  // Revisión 2026-11: fuera de la oficina (a quién pasan mis aprobaciones).
  getOutOfOffice:    (): Promise<AxiosResponse<FueraDeLaOficina>>            => api.get('/approvals/out-of-office'),
  setOutOfOffice:    (d: unknown): Promise<AxiosResponse<FueraDeLaOficina>>  => api.put('/approvals/out-of-office', d),
  createRequest:     (d: unknown): Promise<AxiosResponse<SolicitudDeAprobacion>>           => api.post('/approvals/requests', d),
  decide:            (id: PathId, d: unknown): Promise<AxiosResponse<SolicitudDeAprobacion>>       => api.post(`/approvals/requests/${id}/decide`, d),
  cancel:            (id: PathId): Promise<AxiosResponse<ConfirmacionDeAprobaciones>>          => api.post(`/approvals/requests/${id}/cancel`),
  stats:             (): Promise<AxiosResponse<EstadisticasDeAprobacion>>            => api.get('/approvals/stats'),
  // Groups
  listGroups:        (): Promise<AxiosResponse<GrupoDeAprobadores[]>>            => api.get('/approvals/groups'),
  createGroup:       (d: unknown): Promise<AxiosResponse<GrupoDeAprobadores>>           => api.post('/approvals/groups', d),
  updateGroup:       (id: PathId, d: unknown): Promise<AxiosResponse<GrupoDeAprobadores>>       => api.patch(`/approvals/groups/${id}`, d),
  deleteGroup:       (id: PathId): Promise<AxiosResponse<ConfirmacionDeAprobaciones>>          => api.delete(`/approvals/groups/${id}`),
}
export const uatApi = {
  list:   (projectId: PathId, params?: QueryParams): Promise<AxiosResponse<CasosUat>> => api.get(`/projects/${projectId}/uat`, { params }),
  create: (projectId: PathId, data: unknown): Promise<AxiosResponse<CasoUat>> => api.post(`/projects/${projectId}/uat`, data),
  update: (projectId: PathId, id: PathId, d: unknown): Promise<AxiosResponse<CasoUat>> => api.patch(`/projects/${projectId}/uat/${id}`, d),
  remove: (projectId: PathId, id: PathId): Promise<AxiosResponse<void>> => api.delete(`/projects/${projectId}/uat/${id}`),
  export: (projectId: PathId): Promise<AxiosResponse<InformeUat>> => api.get(`/projects/${projectId}/uat/export`),
}
export const dashboardApi = {
  kpis:           (): Promise<AxiosResponse<KpisDelCuadroDeMando>> => api.get('/dashboard/kpis'),
  projectsHealth: (params?: QueryParams): Promise<AxiosResponse<SaludDeProyecto[]>> => api.get('/dashboard/projects-health', { params }),
  resourceLoad:   (params?: QueryParams): Promise<AxiosResponse<CargaDeRecurso[]>> => api.get('/dashboard/resource-load', { params }),
  profitability:  (params?: QueryParams): Promise<AxiosResponse<RentabilidadDeProyecto[]>> => api.get('/dashboard/profitability', { params }),
  teamProductivity: (params?: QueryParams): Promise<AxiosResponse<ProductividadDelEquipo>> => api.get('/dashboard/productivity/team', { params }),
}
// ── Sprints ───────────────────────────────────────────────────────────────────
export const sprintsApi = {
  list:    (projectId: PathId | undefined, params?: QueryParams): Promise<AxiosResponse<Sprint[]>> => api.get('/sprints', { params: { project_id: projectId, ...params } }),
}
// ── Epics ─────────────────────────────────────────────────────────────────────
export const epicsApi = {
  list:            (projectId: PathId): Promise<AxiosResponse<EpicaSerializada[]>> => api.get('/epics', { params: { project_id: projectId } }),
  get:             (id: PathId): Promise<AxiosResponse<EpicaDetalle>> => api.get(`/epics/${id}`),
  createForProject:(projectId: PathId, data: unknown): Promise<AxiosResponse<EpicaSerializada>> => api.post('/epics', data, { params: { project_id: projectId } }),
  update:          (id: PathId, data: unknown): Promise<AxiosResponse<EpicaSerializada>> => api.patch(`/epics/${id}`, data),
  delete:          (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/epics/${id}`),
  linkTask:        (id: PathId, taskId: PathId): Promise<AxiosResponse<TareaEnlazada>> => api.post(`/epics/${id}/tasks/${taskId}`),
  unlinkTask:      (id: PathId, taskId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/epics/${id}/tasks/${taskId}`),
  // Auditoria 2026-11 (#45): `roadmapByProject` era la misma llamada; se quita.
  roadmap:         (projectId: PathId): Promise<AxiosResponse<RoadmapDeEpicas>> => api.get('/epics/roadmap', { params: { project_id: projectId } }),
  cfd:             (params?: QueryParams): Promise<AxiosResponse<FlujoAcumulado>> => api.get('/epics/cfd', { params }),
  cfdSnapshot:     (projectId: PathId): Promise<AxiosResponse<FotoDeFlujoAcumulado>> => api.post('/epics/cfd/snapshot', null, { params: { project_id: projectId } }),
  nqlSearch:       (data: unknown): Promise<AxiosResponse<BusquedaNql>> => api.post('/epics/nql/search', data),
}
// ── Risks ─────────────────────────────────────────────────────────────────────
export const risksApi = {
  list:         <R = RiesgoSerializado>(projectId: PathId, params?: QueryParams): Promise<AxiosResponse<RiesgosDelProyecto<R>>> => api.get(`/risks/${projectId}`, { params }),
  get:          (projectId: PathId, riskId: PathId): Promise<AxiosResponse<RiesgoSerializado>> => api.get(`/risks/${projectId}/${riskId}`),
  /** Sin saber el proyecto (los enlaces `/risks?id=`). */
  porId:        (riskId: PathId): Promise<AxiosResponse<RiesgoAbiertoDeLaCartera>> => api.get(`/risks/all/one/${riskId}`),
  create:       (projectId: PathId, data: unknown): Promise<AxiosResponse<RiesgoSerializado>> => api.post(`/risks/${projectId}`, data),
  update:       (projectId: PathId, riskId: PathId, data: unknown): Promise<AxiosResponse<RiesgoSerializado>> => api.patch(`/risks/${projectId}/${riskId}`, data),
  delete:       (projectId: PathId, riskId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/risks/${projectId}/${riskId}`),
  /** Nivel por probabilidad e impacto (`risk_scoring.matriz_de_niveles`). */
  scale:        (): Promise<AxiosResponse<Record<string, Record<string, string>>>> => api.get('/risks/all/scale'),
  portfolioAll: (): Promise<AxiosResponse<RiesgoAbiertoDeLaCartera[]>> => api.get('/risks/all/portfolio'),
}
// ── OKRs ─────────────────────────────────────────────────────────────────────
export const okrsApi = {
  list:     (params?: QueryParams): Promise<AxiosResponse<Objetivo[]>> => api.get('/okrs', { params }),
  create:   (data: unknown): Promise<AxiosResponse<ObjetivoCreado>> => api.post('/okrs', data),
  update:   (id: PathId, data: unknown): Promise<AxiosResponse<{ id: string }>> => api.patch(`/okrs/${id}`, data),
  delete:   (id: PathId): Promise<AxiosResponse<ObjetivoBorrado>> => api.delete(`/okrs/${id}`),
  createKR: (data: unknown): Promise<AxiosResponse<ResultadoClave>> => api.post('/okrs/key-results', data),
  updateKR: (id: PathId, data: unknown): Promise<AxiosResponse<ResultadoClave>> => api.patch(`/okrs/key-results/${id}`, data),
  deleteKR: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/okrs/key-results/${id}`),
  checkin:  (krId: PathId, data: unknown): Promise<AxiosResponse<CheckinDeResultadoClave>> => api.post(`/okrs/key-results/${krId}/checkin`, data),
}
// ── Pipeline (opportunities) ──────────────────────────────────────────────────
export const pipelineApi = {
  list:       (params?: QueryParams): Promise<AxiosResponse<Oportunidad[]>> => api.get('/pipeline', { params }),
  get:        (id: PathId): Promise<AxiosResponse<Oportunidad>> => api.get(`/pipeline/${id}`),
  create:     (data: unknown): Promise<AxiosResponse<Oportunidad>> => api.post('/pipeline', data),
  update:     (id: PathId, data: unknown): Promise<AxiosResponse<Oportunidad>> => api.patch(`/pipeline/${id}`, data),
  delete:     (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/pipeline/${id}`),
  generateProposal: (id: PathId, payload: unknown): Promise<AxiosResponse<PropuestaGenerada>> => api.post(`/pipeline/${id}/generate-proposal`, payload || {}),
  markProposalSent: (id: PathId): Promise<AxiosResponse<PropuestaEnviada>> => api.post(`/pipeline/${id}/mark-proposal-sent`),
  convertToProject: (id: PathId): Promise<AxiosResponse<OportunidadConvertida>> => api.post(`/pipeline/${id}/convert`),
  getProposal:      (id: PathId): Promise<AxiosResponse<Propuesta>> => api.get(`/pipeline/${id}/proposal`),
  actividades:      (id: PathId): Promise<AxiosResponse<ActividadDeOportunidad[]>> => api.get(`/pipeline/${id}/activities`),
  anadirActividad:  (id: PathId, data: { type: string; content: string }): Promise<AxiosResponse<{ id: string; message: string }>> => api.post(`/pipeline/${id}/activities`, data),
  plantillasDePropuesta:      (): Promise<AxiosResponse<PlantillaDePropuesta[]>> => api.get('/pipeline/proposals/templates'),
  crearPlantillaDePropuesta:  (data: unknown): Promise<AxiosResponse<PlantillaDePropuesta>> => api.post('/pipeline/proposals/templates', data),
  editarPlantillaDePropuesta: (id: PathId, data: unknown): Promise<AxiosResponse<PlantillaDePropuesta>> => api.patch(`/pipeline/proposals/templates/${id}`, data),
  borrarPlantillaDePropuesta: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/pipeline/proposals/templates/${id}`),
}
// ── Deliverables ──────────────────────────────────────────────────────────────
export const deliverablesApi = {
  listByProject:   (projectId: PathId): Promise<AxiosResponse<EntregablesDelProyecto>> => api.get(`/deliverables/${projectId}`),
  porId:           (id: PathId): Promise<AxiosResponse<EntregableDeLaCartera>> => api.get(`/deliverables/all/one/${id}`),
  overviewAll:     (): Promise<AxiosResponse<EntregableDeLaCartera[]>> => api.get('/deliverables/all/overview'),
  createForProject:(projectId: PathId, data: unknown): Promise<AxiosResponse<Entregable>> => api.post(`/deliverables/${projectId}`, data),
  updateInProject: (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<Entregable>> => api.patch(`/deliverables/${projectId}/${id}`, data),
  deleteFromProject:(projectId: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/deliverables/${projectId}/${id}`),
  accept:          (projectId: PathId, id: PathId): Promise<AxiosResponse<Entregable>> => api.post(`/deliverables/${projectId}/${id}/accept`),
  reject:          (projectId: PathId, id: PathId, reason: string): Promise<AxiosResponse<Entregable>> => api.post(`/deliverables/${projectId}/${id}/reject`, {}, { params: { reason } }),
}
// ── Custom Fields ─────────────────────────────────────────────────────────────
export const customFieldsApi = {
  list:   (projectId: PathId): Promise<AxiosResponse<CampoPersonalizado[]>>          => api.get(`/custom-fields/${projectId}`),
  create: (projectId: PathId, data: unknown): Promise<AxiosResponse<CampoPersonalizado>> => api.post(`/custom-fields/${projectId}`, data),
  update: (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<CampoPersonalizado>> => api.patch(`/custom-fields/${projectId}/${id}`, data),
  delete:    (projectId: PathId, id: PathId): Promise<AxiosResponse<Borrado>> => api.delete(`/custom-fields/${projectId}/${id}`),
  getValues: (projectId: PathId, taskId: PathId): Promise<AxiosResponse<ValorDeCampoPersonalizado[]>>       => api.get(`/custom-fields/${projectId}/values/${taskId}`),
  setValues: (projectId: PathId, taskId: PathId, data: unknown): Promise<AxiosResponse<CamposPersonalizadosGuardados>> => api.post(`/custom-fields/${projectId}/values/${taskId}`, data),
}
// ── Project Change Requests ───────────────────────────────────────────────────
export const projectChangesApi = {
  list:       (projectId: PathId): Promise<AxiosResponse<CambiosDelProyecto>> => api.get(`/changes/${projectId}`),
  porId:      (id: PathId): Promise<AxiosResponse<FichaDeSolicitudDeCambio>> => api.get(`/changes/all/one/${id}`),
  allPending: (): Promise<AxiosResponse<SolicitudDeCambio[]>> => api.get('/changes/all/pending'),
  create:     (projectId: PathId, data: unknown): Promise<AxiosResponse<SolicitudDeCambio>> => api.post(`/changes/${projectId}`, data),
  update:     (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<SolicitudDeCambio>> => api.patch(`/changes/${projectId}/${id}`, data),
  review:     (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<TransicionDeCambio>> => api.post(`/changes/${projectId}/${id}/review`, data),
  submit:     (projectId: PathId, id: PathId): Promise<AxiosResponse<TransicionDeCambio>> => api.post(`/changes/${projectId}/${id}/submit`),
  implement:  (projectId: PathId, id: PathId): Promise<AxiosResponse<CambioImplementado>> => api.post(`/changes/${projectId}/${id}/implement`),
  delete:     (projectId: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/changes/${projectId}/${id}`),
}
// ── Portfolios ────────────────────────────────────────────────────────────────
export const portfolioApi = {
  list:          (): Promise<AxiosResponse<Cartera[]>> => api.get('/portfolios'),
  /** `params.client_kind` (rev. 193): solo proyectos de clientes externos o de unidades internas. */
  dashboard:     (id: PathId, params?: QueryParams): Promise<AxiosResponse<PanelDeCartera>> => api.get(`/portfolios/${id}/dashboard`, { params }),
  create:        (data: unknown): Promise<AxiosResponse<Cartera>> => api.post('/portfolios', data),
  update:        (id: PathId, data: unknown): Promise<AxiosResponse<Cartera>> => api.patch(`/portfolios/${id}`, data),
  delete:        (id: PathId): Promise<AxiosResponse<ConfirmacionAnalitica>> => api.delete(`/portfolios/${id}`),
  addProject:    (id: PathId, pid: PathId): Promise<AxiosResponse<ConfirmacionAnalitica>> => api.post(`/portfolios/${id}/projects`, { project_id: pid }),
  removeProject: (id: PathId, pid: PathId): Promise<AxiosResponse<ConfirmacionAnalitica>> => api.delete(`/portfolios/${id}/projects/${pid}`),
}
// ── Sprint (project-scoped) ───────────────────────────────────────────────────
export const projectSprintsApi = {
  list:          (projectId: PathId): Promise<AxiosResponse<SprintDelProyecto[]>> => api.get(`/sprints/${projectId}/sprints`),
  create:        (projectId: PathId, data: unknown): Promise<AxiosResponse<SprintDelProyecto>> => api.post(`/sprints/${projectId}/sprints`, data),
  update:        (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<SprintDelProyecto>> => api.patch(`/sprints/${projectId}/sprints/${id}`, data),
  start:         (projectId: PathId, id: PathId): Promise<AxiosResponse<SprintIniciado>> => api.post(`/sprints/${projectId}/sprints/${id}/start`),
  close:         (projectId: PathId, id: PathId): Promise<AxiosResponse<SprintCerrado>> => api.post(`/sprints/${projectId}/sprints/${id}/close`),
  burndown:      (projectId: PathId, id: PathId): Promise<AxiosResponse<Burndown>> => api.get(`/sprints/${projectId}/sprints/${id}/burndown`),
  backlog:       (projectId: PathId): Promise<AxiosResponse<TareaDeSprint[]>> => api.get(`/sprints/${projectId}/backlog`),
  velocity:      (projectId: PathId): Promise<AxiosResponse<Velocidad>> => api.get(`/sprints/${projectId}/velocity`),
  addTasks:      (projectId: PathId, sprintId: PathId, taskIds: PathId[]): Promise<AxiosResponse<TareasAnadidasAlSprint>> => api.post(`/sprints/${projectId}/sprints/${sprintId}/tasks`, { task_ids: taskIds }),
  removeTask:    (projectId: PathId, sprintId: PathId, taskId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/sprints/${projectId}/sprints/${sprintId}/tasks/${taskId}`),
  /** Orden del sprint: `taskIds` en el orden nuevo (los que no estén en el sprint se ignoran). */
  reorder:       (projectId: PathId, sprintId: PathId, taskIds: PathId[]): Promise<AxiosResponse<ConfirmacionOk>> => api.put(`/sprints/${projectId}/sprints/${sprintId}/reorder`, { task_ids: taskIds }),
  retrospective:      (projectId: PathId, sprintId: PathId): Promise<AxiosResponse<Retrospectiva>> => api.get(`/projects/${projectId}/sprints/${sprintId}/retrospective`),
  saveRetrospective:  (projectId: PathId, sprintId: PathId, data: unknown): Promise<AxiosResponse<RetrospectivaGuardada>> => api.put(`/projects/${projectId}/sprints/${sprintId}/retrospective`, data),
  burnup:             (projectId: PathId, sprintId: PathId): Promise<AxiosResponse<Burnup>> => api.get(`/sprints/${projectId}/sprints/${sprintId}/burnup`),
}
// ── Project Workflows ─────────────────────────────────────────────────────────
export const projectWorkflowsApi = {
  get:              (projectId: PathId): Promise<AxiosResponse<FlujoDelProyecto>> => api.get(`/project-workflows/${projectId}`),
  init:             (projectId: PathId): Promise<AxiosResponse<FlujoInicializado>> => api.post(`/project-workflows/${projectId}/init`),
  createState:      (projectId: PathId, data: unknown): Promise<AxiosResponse<EstadoDelFlujoDeProyecto>> => api.post(`/project-workflows/${projectId}/states`, data),
  updateState:      (projectId: PathId, stateId: PathId, data: unknown): Promise<AxiosResponse<EstadoDelFlujoDeProyecto>> => api.patch(`/project-workflows/${projectId}/states/${stateId}`, data),
  deleteState:      (projectId: PathId, stateId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/project-workflows/${projectId}/states/${stateId}`),
  createTransition: (projectId: PathId, data: unknown): Promise<AxiosResponse<TransicionDelFlujo>> => api.post(`/project-workflows/${projectId}/transitions`, data),
  deleteTransition: (projectId: PathId, transId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/project-workflows/${projectId}/transitions/${transId}`),
  resetWorkflow:    (projectId: PathId): Promise<AxiosResponse<FlujoInicializado>> => api.delete(`/project-workflows/${projectId}/reset`),
}
// ── Sprint Plans ──────────────────────────────────────────────────────────────
export const sprintPlansApi = {
  generate:     (data: unknown): Promise<AxiosResponse<PlanDeSprintGenerado>> => api.post('/cmdb/sprint-plans/generate', data),
  get:          (projectId: PathId): Promise<AxiosResponse<PlanDeSprint[]>> => api.get(`/cmdb/sprint-plans/${projectId}`),
  updateStatus: (id: PathId, status: string): Promise<AxiosResponse<PlanDeSprintActualizado>> => api.patch(`/cmdb/sprint-plans/${id}/status?status=${status}`),
  delete:       (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/cmdb/sprint-plans/${id}`),
}
// ── Templates ─────────────────────────────────────────────────────────────────
// Rev. 173: la API canónica es /templates (un solo servicio:
// app/services/plantillas_de_proyecto.py). /billing-reports/templates sigue
// respondiendo por compatibilidad y llama a lo mismo.
export const templatesApi = {
  list:        (): Promise<AxiosResponse<PlantillaDeProyecto[]>> => api.get('/templates'),
  create:      (data: unknown): Promise<AxiosResponse<PlantillaCreada>> => api.post('/templates', data),
  update:      (tplId: PathId, data: unknown): Promise<AxiosResponse<PlantillaDeProyecto>> => api.patch(`/templates/${tplId}`, data),
  instantiate: (tplId: PathId, data: unknown): Promise<AxiosResponse<ProyectoDesdePlantilla>> => api.post(`/templates/${tplId}/instantiate`, data),
}

// ── Dependencies ──────────────────────────────────────────────────────────────
// Rev. 173: fuera `dependenciesApi` (GET /task-dependencies, la API duplicada
// sobre `task_dependency_meta`, retirada). Las dependencias son una sola:
// `taskDependenciesApi` y `dependenciasApi` (services/api/planificacion.ts).
// ── Issue Types ───────────────────────────────────────────────────────────────
export const issueTypesApi = {
  list:   (projectId: PathId): Promise<AxiosResponse<TipoDeIncidencia[]>> => api.get(`/issue-types/${projectId}`),
  create: (projectId: PathId, data: unknown): Promise<AxiosResponse<TipoDeIncidencia>> => api.post(`/issue-types/${projectId}`, data),
  update: (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<TipoDeIncidencia>> => api.patch(`/issue-types/${projectId}/${id}`, data),
  init:   (projectId: PathId): Promise<AxiosResponse<TiposDeIncidenciaInicializados>> => api.post(`/issue-types/${projectId}/init`),
  delete: (projectId: PathId, id: PathId): Promise<AxiosResponse<Borrado>> => api.delete(`/issue-types/${projectId}/${id}`),
}
// ── Governance ────────────────────────────────────────────────────────────────
export const governanceApi = {
  config:  (): Promise<AxiosResponse<ModuloDeIaGobernado[]>> => api.get('/governance/config'),
  stats:   (): Promise<AxiosResponse<UsoDeModulosDeIa>> => api.get('/governance/stats'),
  logs:    (): Promise<AxiosResponse<LlamadaDeModuloDeIa[]>> => api.get(`/governance/logs?limit=${GOVERNANCE_LOGS_LIMIT}`),
  update:  (module: PathId, data: unknown): Promise<AxiosResponse<ModuloDeIaActualizado>> => api.patch(`/governance/config/${module}`, data),
  // PENDIENTE 88: paquetes de control e instrucciones del asistente.
  policyPacks:     (): Promise<AxiosResponse<PaqueteDePolitica[]>> => api.get('/governance/policy-packs'),
  savePolicyPack:  (clave: string, data: Pick<PaqueteDePolitica, 'is_enabled' | 'pack_version' | 'config'>): Promise<AxiosResponse<{ ok: boolean; pack_key: string }>> => api.put(`/governance/policy-packs/${clave}`, data),
  prompts:         (): Promise<AxiosResponse<VersionDeInstrucciones[]>> => api.get('/governance/prompts'),
  promptDeSerie:   (): Promise<AxiosResponse<{ module: string; content: string }>> => api.get('/governance/prompts/de-serie'),
  prompt:          (id: PathId): Promise<AxiosResponse<VersionDeInstruccionesCompleta>> => api.get(`/governance/prompts/${id}`),
  createPrompt:    (data: { module: string; name: string; content: string; is_active: boolean }): Promise<AxiosResponse<{ id: string; version: number }>> => api.post('/governance/prompts', data),
  updatePrompt:    (id: PathId, data: { name?: string; is_active?: boolean }): Promise<AxiosResponse<{ ok: boolean }>> => api.patch(`/governance/prompts/${id}`, data),
  deletePrompt:    (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/governance/prompts/${id}`),
  // Revisión 2026-11: retención y bloqueo legal.
  retentionPolicies: (): Promise<AxiosResponse<PoliticasDeRetencion>> => api.get('/governance/retention/policies'),
  saveRetention:     (entity: string, data: { keep_days: number; is_active: boolean }): Promise<AxiosResponse<PoliticaDeRetencion>> => api.put(`/governance/retention/policies/${entity}`, data),
  retentionPreview:  (entity: string, keep_days: number): Promise<AxiosResponse<VistaPreviaDeRetencion>> => api.get('/governance/retention/preview', { params: { entity, keep_days } }),
  retentionRun:      (): Promise<AxiosResponse<ResultadoDeRetencion>> => api.post('/governance/retention/run'),
  legalHolds:        (): Promise<AxiosResponse<BloqueoLegal[]>> => api.get('/governance/legal-holds'),
  createLegalHold:   (data: { case_reference: string; reason?: string; entity: string; field: string; value: string }): Promise<AxiosResponse<{ id: string }>> => api.post('/governance/legal-holds', data),
  releaseLegalHold:  (id: string): Promise<AxiosResponse<{ id: string; is_active: false }>> => api.post(`/governance/legal-holds/${id}/release`),
  // Revisión GRC 16-11-2026: marcos, estado de controles y evidencias (había API y no pantalla).
  frameworks:        (): Promise<AxiosResponse<MarcosDeCumplimiento>> => api.get('/governance/compliance/frameworks'),
  controlsStatus:    (framework: string): Promise<AxiosResponse<EstadoDeControlesDelMarco>> => api.get('/governance/compliance/controls/status', { params: { framework } }),
  evidence:          (params: { framework?: string; control_id?: string; page?: number; page_size?: number }): Promise<AxiosResponse<EvidenciaDeCumplimiento[]>> => api.get('/governance/compliance/evidence', { params }),
  createEvidence:    (data: { framework: string; control_id: string; evidence_type: string; title: string; description?: string; artifact_uri?: string; artifact_sha256?: string }): Promise<AxiosResponse<{ id: string; artifact_hash: string | null }>> => api.post('/governance/compliance/evidence', data),
}
// ── Epic Dependencies ─────────────────────────────────────────────────────────
export const epicDependenciesApi = {
  get:    (projectId: PathId): Promise<AxiosResponse<DependenciaDeEpica[]>> => api.get(`/epic-dependencies/${projectId}`),
  create: (data: unknown): Promise<AxiosResponse<DependenciaDeEpica>> => api.post('/epic-dependencies', data),
  update: (id: PathId, data: { dep_type?: string; lag_days?: number }): Promise<AxiosResponse<DependenciaDeEpica>> => api.patch(`/epic-dependencies/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<Borrado>> => api.delete(`/epic-dependencies/${id}`),
}
// ── Task Dependencies ─────────────────────────────────────────────────────────
export const taskDependenciesApi = {
  getByProject: (projectId: PathId): Promise<AxiosResponse<DependenciaDeTarea[]>> => api.get(`/tasks/dependencies/${projectId}`),
  create:       (data: unknown): Promise<AxiosResponse<DependenciaDeTarea>> => api.post('/tasks/dependencies', data),
  update:       (id: PathId, data: unknown): Promise<AxiosResponse<DependenciaDeTarea>> => api.patch(`/tasks/dependencies/${id}`, data),
  delete:       (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/tasks/dependencies/${id}`),
  bulkDates:    (updates: CambioDeFechas[]): Promise<AxiosResponse<FechasMasivas>> => api.post('/tasks/bulk-dates', { updates }),
}
// ── Smart Schedule (I27) ──────────────────────────────────────────────────────
// Devuelve sugerencias de planificación; aplicar selectivamente vía
// taskDependenciesApi.bulkDates(updates) o tasksApi.bulkUpdate.
export const smartScheduleApi = {
  suggest: (data: unknown): Promise<AxiosResponse<PlanificacionSugerida>> => api.post('/smart-schedule', data),
}
// ── Import ────────────────────────────────────────────────────────────────────
export const importApi = {
  template: (entityType: PathId): Promise<AxiosResponse<PlantillaDeImportacion>> => api.get(`/billing-reports/import/template/${entityType}`),
  jobs:     (params?: { page?: number; page_size?: number }): Promise<AxiosResponse<TrabajoDeImportacion[]>> => api.get('/billing-reports/import/jobs', { params }),
  validate: (entityType: PathId, fd: FormData): Promise<AxiosResponse<ValidacionDeImportacion>> => api.post('/billing-reports/import/validate', fd, { params: { entity_type: entityType }, headers: { 'Content-Type': 'multipart/form-data' } }),
  execute:  (entityType: PathId, fd: FormData): Promise<AxiosResponse<ResultadoDeImportacion>> => api.post('/billing-reports/import/execute', fd, { params: { entity_type: entityType }, headers: { 'Content-Type': 'multipart/form-data' } }),
}

// ── Informes ──────────────────────────────────────────────────────────────────
// 30-11-2026 (D4): `reportBuilderApi` (`/reports/*`), `biReportBuilderV2Api` (`/bi/reports/v2/*`) y los
// presets de `biIntelligenceApi` se retiraron: el generador único es `informesApi` (services/api/analitica.ts).
// ── Git ───────────────────────────────────────────────────────────────────────
export const gitApi = {
  resumen:      (): Promise<AxiosResponse<ResumenDeGit>> => api.get('/git/summary'),
  pullRequests: (params?: QueryParams): Promise<AxiosResponse<PullRequest[]>> => api.get('/git/pull-requests', { params }),
  deployments:  (params?: QueryParams): Promise<AxiosResponse<Despliegue[]>> => api.get('/git/deployments', { params }),
  /** Con qué tarea va (por su código); `null` la desenlaza. */
  enlazarPr:         (id: PathId, taskCode: string | null): Promise<AxiosResponse<PullRequest>> => api.patch(`/git/pull-requests/${id}`, { task_code: taskCode }),
  enlazarDespliegue: (id: PathId, taskCode: string | null): Promise<AxiosResponse<Despliegue>> => api.patch(`/git/deployments/${id}`, { task_code: taskCode }),
  webhooks:     (): Promise<AxiosResponse<WebhooksGit>> => api.get('/git/webhooks'),
}
// ── Global Search ─────────────────────────────────────────────────────────────
export const searchApi = {
  search: (params?: QueryParams): Promise<AxiosResponse<BusquedaGlobal>> => api.get('/global-search', { params }),
}
