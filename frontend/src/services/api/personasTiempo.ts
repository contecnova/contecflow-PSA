// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { ConfirmacionOk, SkillDelCatalogo } from './tipos-alm'
import type { Campana360, CicloDeEvaluacion, EjecucionDeRecordatorios, EvaluacionDeDesempeno, EvaluadoresElegibles, FormularioDeCiclo, TraduccionDeCuestionario, Historico360, KpisDeCiclo, KpisDeDesempeno, ObjetivoDeDesarrollo, PanelDeCampana360, PlanDeDesarrollo, PreguntaDeEvaluacion } from './tipos-rendimiento'
import type { Absence, AusenciaRevisada, CalendarioDeAusencias, CambioDeNivelDeSkill, Certificacion, CertificacionBorrada, ComentarioEnHilo, ComentarioEnHiloCreado, ComentarioResuelto, Curso, CursoCreado, FotoDeSalud, FotoDeSaludCreada, IdCreado, Imputacion, Inscripcion, LineaDeTimesheet, MatrizDeSkills, Mencion, MencionLeida, MencionesLeidas, PersonaPorSkills, PlanDeCapacidad, PlanDeCapacidadCreado, PlanDeCapacidadMovido, RespuestaNps, RespuestaNpsCreada, ResumenNps, ResumenSemanal, SaldoDeVacaciones, SaludDeClienteEnRanking, SesionDeCronometro, SkillAsignada, SkillCreada, SkillDePersona, SkillsPorPersona, SoloMensaje, Timesheet, TimesheetCambiado } from './tipos-personas'
import type { AltaMfa, CambioDeMiembro, DetalleDeOrganizacion, EntradaComo, EstadoMfa, MetaDeLista, MfaActivado, OkConMensaje, Organizacion, OrganizacionCreada, PermisoDeProyecto } from './tipos-plataforma'
import type { InstantaneasDeAgotamiento, MonitorDeAgotamiento } from './tipos-analitica'
import api, { type PathId, type QueryParams } from './_core'

export const imputationsApi = {
  list:           (params?: QueryParams): Promise<AxiosResponse<Imputacion[]>> => api.get('/imputations', { params }),
  myWeek:         (params?: QueryParams): Promise<AxiosResponse<ResumenSemanal>> => api.get('/imputations/my/week', { params }),
  create:         (data: unknown): Promise<AxiosResponse<Imputacion>> => api.post('/imputations', data),
  update:         (id: PathId, data: unknown): Promise<AxiosResponse<Imputacion>> => api.patch(`/imputations/${id}`, data),
  delete:         (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/imputations/${id}`),
  approve:        (id: PathId): Promise<AxiosResponse<SoloMensaje>> => api.post(`/imputations/${id}/approve`),
  reject:         (id: PathId): Promise<AxiosResponse<SoloMensaje>> => api.post(`/imputations/${id}/reject`),
  timerCurrent:   (): Promise<AxiosResponse<SesionDeCronometro | null>> => api.get('/imputations/timer/current'),
  timerStart:     (data: unknown): Promise<AxiosResponse<SesionDeCronometro>> => api.post('/imputations/timer/start', data),
  timerPause:     (): Promise<AxiosResponse<SesionDeCronometro>> => api.post('/imputations/timer/pause'),
  timerResume:    (): Promise<AxiosResponse<SesionDeCronometro>> => api.post('/imputations/timer/resume'),
  timerCancel:    (): Promise<AxiosResponse<SoloMensaje>> => api.post('/imputations/timer/cancel'),
  timerStop:      (data: unknown): Promise<AxiosResponse<Imputacion>> => api.post('/imputations/timer/stop', data),
}
// ── Training ──────────────────────────────────────────────────────────────────
export const trainingApi = {
  courses:     (params?: QueryParams): Promise<AxiosResponse<Curso[]>> => api.get('/training/courses', { params }),
  createCourse:(data: unknown): Promise<AxiosResponse<CursoCreado>> => api.post('/training/courses', data),
  updateCourse:(id: PathId, data: unknown): Promise<AxiosResponse<IdCreado>> => api.patch(`/training/courses/${id}`, data),
  deleteCourse:(id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/training/courses/${id}`),
  certs:       (params?: QueryParams): Promise<AxiosResponse<Certificacion[]>> => api.get('/training/certifications', { params }),
  createCert:  (data: unknown): Promise<AxiosResponse<IdCreado>> => api.post('/training/certifications', data),
  updateCert:  (id: PathId, data: unknown): Promise<AxiosResponse<IdCreado>> => api.patch(`/training/certifications/${id}`, data),
  deleteCert:  (id: PathId): Promise<AxiosResponse<CertificacionBorrada>> => api.delete(`/training/certifications/${id}`),
  enroll:      (data: unknown): Promise<AxiosResponse<IdCreado>> => api.post('/training/enrollments', data),
  updateEnrollment: (id: PathId, data: unknown): Promise<AxiosResponse<IdCreado>> => api.patch(`/training/enrollments/${id}`, data),
  deleteEnrollment: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/training/enrollments/${id}`),
  enrollments: (params?: QueryParams): Promise<AxiosResponse<Inscripcion[]>> => api.get('/training/enrollments', { params }),
}
export type { Absence } from './tipos-personas'
// ── Absences ──────────────────────────────────────────────────────────────────
export const absencesApi = {
  list:           (params?: QueryParams)    => import('./todasLasPaginas').then(m => m.todasLasPaginas<Absence>('/absences', params)),
  my:             (params?: QueryParams): Promise<AxiosResponse<Absence[]>> => api.get('/absences/my', { params }),
  pending:        (): Promise<AxiosResponse<Absence[]>> => api.get('/absences/pending'),
  team:           (params?: QueryParams): Promise<AxiosResponse<Absence[]>> => api.get('/absences/team', { params }),
  calendar:       (params?: QueryParams): Promise<AxiosResponse<CalendarioDeAusencias>> => api.get('/absences/calendar', { params }),
  createMy:       (data: unknown): Promise<AxiosResponse<Absence>> => api.post('/absences/my', data),
  updateMy:       (id: PathId, data: unknown): Promise<AxiosResponse<Absence>> => api.patch(`/absences/my/${id}`, data),
  review:         (id: PathId, data: unknown): Promise<AxiosResponse<AusenciaRevisada>> => api.post(`/absences/${id}/review`, data),
  deleteMy:       (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/absences/my/${id}`),
  vacationBalance:(): Promise<AxiosResponse<SaldoDeVacaciones>> => api.get('/absences/my/vacation-balance'),
}
// ── Timesheets ────────────────────────────────────────────────────────────────
/** Filtros y página de `/timesheets/pending` (todo se aplica en SQL antes de paginar). */
export interface FiltroDeTimesheets {
  /** Texto en el nombre de la persona o en la semana (YYYY-MM-DD). */
  q?: string
  /** Semanas desde / hasta, inclusive (YYYY-MM-DD). */
  date_from?: string
  date_to?: string
  page?: number
  page_size?: number
}
/** `/timesheets/team`: lo de pendientes más estado, persona, semana exacta y orden. */
export interface FiltroDeTimesheetsDelEquipo extends FiltroDeTimesheets {
  status?: string
  user_id?: string
  week_start?: string
  sort?: 'week_start' | 'total_hours' | 'billable_hours' | 'total_cost' | 'status' | 'user_name'
  direction?: 'asc' | 'desc'
}
export const timesheetsApi = {
  my:          (): Promise<AxiosResponse<Timesheet[]>> => api.get('/timesheets/my'),
  pending:     (params?: FiltroDeTimesheets): Promise<AxiosResponse<Timesheet[]> & { meta?: MetaDeLista }> => api.get('/timesheets/pending', { params }),
  team:        (params?: FiltroDeTimesheetsDelEquipo): Promise<AxiosResponse<Timesheet[]> & { meta?: MetaDeLista }> => api.get('/timesheets/team', { params }),
  weekLines:   (weekStart: PathId): Promise<AxiosResponse<LineaDeTimesheet[]>> => api.get(`/timesheets/my/${weekStart}/lines`),
  submit:      (weekStart: PathId): Promise<AxiosResponse<TimesheetCambiado>> => api.post(`/timesheets/my/${weekStart}/submit`),
  review:      (id: PathId, data: unknown): Promise<AxiosResponse<TimesheetCambiado>> => api.post(`/timesheets/${id}/review`, data),
  sendBack:    (id: PathId, notes: string): Promise<AxiosResponse<TimesheetCambiado>> => api.post(`/timesheets/${id}/send-back`, { notes }),
}
// ── Skills ────────────────────────────────────────────────────────────────────
export const skillsApi = {
  catalog:        (): Promise<AxiosResponse<SkillDelCatalogo[]>>               => api.get('/skills/catalog'),
  createCatalog:  (data: unknown): Promise<AxiosResponse<SkillCreada>> => api.post('/skills/catalog', data),
  updateCatalog:  (id: PathId, data: unknown): Promise<AxiosResponse<{ id: string; name: string }>> => api.patch(`/skills/catalog/${id}`, data),
  deleteCatalog:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/skills/catalog/${id}`),
  userSkills:     (userId: PathId): Promise<AxiosResponse<SkillDePersona[]>> => api.get(`/skills/users/${userId}`),
  byUser:         (): Promise<AxiosResponse<SkillsPorPersona>> => api.get('/skills/users'),
  userHistory:    (userId: PathId): Promise<AxiosResponse<CambioDeNivelDeSkill[]>> => api.get(`/skills/users/${userId}/history`),
  addUserSkill:   (userId: PathId, data: unknown): Promise<AxiosResponse<SkillAsignada>> => api.post(`/skills/users/${userId}`, data),
  removeUserSkill:(userId: PathId, skillId: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/skills/users/${userId}/${skillId}`),
  matrix:         (): Promise<AxiosResponse<MatrizDeSkills>> => api.get('/skills/matrix'),
  search:         (params?: QueryParams): Promise<AxiosResponse<PersonaPorSkills[]>> => api.get('/skills/search', { params }),
}
// ── NPS ───────────────────────────────────────────────────────────────────────
export const npsApi = {
  leaderboard:    (): Promise<AxiosResponse<SaludDeClienteEnRanking[]>> => api.get('/nps/leaderboard'),
  /** Periodo libre: `desde`/`hasta`/`granularidad`/`tz` (o `days`, compatibilidad). */
  summary:        (id: PathId, params?: QueryParams): Promise<AxiosResponse<ResumenNps>> => api.get(`/nps/${id}/summary`, { params }),
  health:         (id: PathId, limit: number): Promise<AxiosResponse<FotoDeSalud[]>> => api.get(`/nps/${id}/health`, { params: { limit } }),
  responses:      (id: PathId): Promise<AxiosResponse<RespuestaNps[]>> => api.get(`/nps/${id}/responses`, { params: { limit: 200 } }),
  healthCompute:  (id: PathId): Promise<AxiosResponse<FotoDeSaludCreada>> => api.post(`/nps/${id}/health-compute`),
  respond:        (id: PathId, data: unknown): Promise<AxiosResponse<RespuestaNpsCreada>> => api.post(`/nps/${id}/responses`, data),
}
// ── Performance Reviews ───────────────────────────────────────────────────────
export const performanceApi = {
  cycles:        (): Promise<AxiosResponse<CicloDeEvaluacion[]>>             => api.get('/performance/cycles'),
  myReviews:     (): Promise<AxiosResponse<EvaluacionDeDesempeno[]>>             => api.get('/performance/my-reviews'),
  cycleReviews:  (id: PathId): Promise<AxiosResponse<EvaluacionDeDesempeno[]>>           => api.get(`/performance/cycles/${id}/reviews`),
  createCycle:   (data: unknown): Promise<AxiosResponse<{ id: string; name: string }>>         => api.post('/performance/cycles', data),
  updateCycle:   (id: PathId, data: unknown): Promise<AxiosResponse<{ id: string; name: string }>> => api.patch(`/performance/cycles/${id}`, data),
  closeCampaign: (id: PathId): Promise<AxiosResponse<Campana360>> => api.post(`/performance/campaigns/${id}/close`),
  activateCycle: (id: PathId): Promise<AxiosResponse<{ status: string }>>           => api.post(`/performance/cycles/${id}/activate`),
  closeCycle:    (id: PathId): Promise<AxiosResponse<{ status: string }>>           => api.post(`/performance/cycles/${id}/close`),
  // Asignar evaluación (qué evaluador evalúa a qué evaluado dentro de un ciclo)
  createReview:  (cycleId: PathId, data: unknown): Promise<AxiosResponse<{ id: string }>> => api.post(`/performance/cycles/${cycleId}/reviews`, data),
  updateReview:  (id: PathId, data: unknown): Promise<AxiosResponse<EvaluacionDeDesempeno>>     => api.patch(`/performance/reviews/${id}`, data),
  submitReview:  (id: PathId): Promise<AxiosResponse<{ status: string }>>           => api.post(`/performance/reviews/${id}/submit`),
  // Plantilla de preguntas por ciclo
  listQuestions:    (cycleId: PathId): Promise<AxiosResponse<PreguntaDeEvaluacion[]>>            => api.get(`/performance/cycles/${cycleId}/questions`),
  addQuestion:      (cycleId: PathId, data: unknown): Promise<AxiosResponse<PreguntaDeEvaluacion>>      => api.post(`/performance/cycles/${cycleId}/questions`, data),
  updateQuestion:   (qId: PathId, data: unknown): Promise<AxiosResponse<PreguntaDeEvaluacion>>          => api.patch(`/performance/questions/${qId}`, data),
  deleteQuestion:   (qId: PathId): Promise<AxiosResponse<void>>                => api.delete(`/performance/questions/${qId}`),
  // Cierre de F7 (docs/AUDITORIAS.md §16.8): el cuestionario entero con el constructor común
  cycleForm:        (cycleId: PathId): Promise<AxiosResponse<FormularioDeCiclo>> => api.get(`/performance/cycles/${cycleId}/formulario`),
  saveCycleForm:    (cycleId: PathId, data: { preguntas: unknown[] }): Promise<AxiosResponse<FormularioDeCiclo>> => api.put(`/performance/cycles/${cycleId}/formulario`, data),
  translateCycleForm: (cycleId: PathId, data: { preguntas: unknown[]; origen?: string; idiomas?: string[]; usar_servicio?: boolean }): Promise<AxiosResponse<TraduccionDeCuestionario>> =>
    api.post(`/performance/cycles/${cycleId}/formulario/traducir`, data),
  // Smart 360°: pool de evaluadores elegibles según tipo de revisión
  eligibleReviewers: (cycleId: PathId, revieweeId: PathId, type: string): Promise<AxiosResponse<EvaluadoresElegibles>> => api.get(`/performance/cycles/${cycleId}/eligible-reviewers/${revieweeId}/${type}`),
  // Campañas 360° (subject + multi-evaluator + dashboard agregado anonimizado)
  listCampaigns:    (cycleId: PathId): Promise<AxiosResponse<Campana360[]>>        => api.get(`/performance/cycles/${cycleId}/campaigns`),
  createCampaign:   (cycleId: PathId, data: unknown): Promise<AxiosResponse<Campana360>>  => api.post(`/performance/cycles/${cycleId}/campaigns`, data),
  campaignDashboard:(id: PathId): Promise<AxiosResponse<PanelDeCampana360>>             => api.get(`/performance/campaigns/${id}/dashboard`),
  campaignDashboardPdf:(id: PathId): Promise<AxiosResponse<Blob>>          => api.get(`/performance/campaigns/${id}/dashboard.pdf`,
                                                { responseType: 'blob' }),
  history360:       (userId: PathId): Promise<AxiosResponse<Historico360>>         => api.get(`/performance/users/${userId}/360-history`),
  // KPIs operativos (HR)
  orgKpis:          (): Promise<AxiosResponse<KpisDeDesempeno>>               => api.get('/performance/kpis'),
  cycleKpis:        (id: PathId): Promise<AxiosResponse<KpisDeCiclo>>             => api.get(`/performance/cycles/${id}/kpis`),
  runReminders:     (): Promise<AxiosResponse<EjecucionDeRecordatorios>>               => api.post('/performance/admin/run-reminders'),
  // Development plans
  listUserPlans:    (userId: PathId): Promise<AxiosResponse<PlanDeDesarrollo[]>>         => api.get(`/performance/users/${userId}/dev-plans`),
  getPlan:          (id: PathId): Promise<AxiosResponse<PlanDeDesarrollo>>             => api.get(`/performance/dev-plans/${id}`),
  createPlan:       (data: unknown): Promise<AxiosResponse<PlanDeDesarrollo>>           => api.post('/performance/dev-plans', data),
  updatePlan:       (id: PathId, data: unknown): Promise<AxiosResponse<PlanDeDesarrollo>>       => api.patch(`/performance/dev-plans/${id}`, data),
  addGoal:          (planId: PathId, data: unknown): Promise<AxiosResponse<ObjetivoDeDesarrollo>>   => api.post(`/performance/dev-plans/${planId}/goals`, data),
  updateGoal:       (id: PathId, data: unknown): Promise<AxiosResponse<ObjetivoDeDesarrollo>>       => api.patch(`/performance/dev-goals/${id}`, data),
  deleteGoal:       (id: PathId): Promise<AxiosResponse<void>>             => api.delete(`/performance/dev-goals/${id}`),
}
// ── Capacity Planning ─────────────────────────────────────────────────────────
export const capacityApi = {
  board:       (params?: QueryParams): Promise<AxiosResponse<PlanDeCapacidad[]>> => api.get('/capacity/board', { params }),
  createPlan:  (data: unknown): Promise<AxiosResponse<PlanDeCapacidadCreado>> => api.post('/capacity/plans', data),
  updatePlan:  (id: PathId, data: unknown): Promise<AxiosResponse<PlanDeCapacidadMovido>> => api.patch(`/capacity/plans/${id}`, data),
  deletePlan:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/capacity/plans/${id}`),
}
// ── Organizations ─────────────────────────────────────────────────────────────
export const organizationsApi = {
  list:       (): Promise<AxiosResponse<Organizacion[]>> => api.get('/organizations'),
  get:        (id: PathId): Promise<AxiosResponse<DetalleDeOrganizacion>> => api.get(`/organizations/${id}`),
  create:     (data: unknown): Promise<AxiosResponse<OrganizacionCreada>> => api.post('/organizations', data),
  update:     (id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean }>> => api.patch(`/organizations/${id}`, data),
  assignUser: (orgId: PathId, data: unknown): Promise<AxiosResponse<CambioDeMiembro>> => api.post(`/organizations/${orgId}/assign-user`, data),
  removeUser: (orgId: PathId, userId: PathId): Promise<AxiosResponse<CambioDeMiembro>> => api.delete(`/organizations/${orgId}/remove-user/${userId}`),
  // Revisión multitenant 2026-11: baja con cuarentena, exportación y «entrar como».
  requestDeletion: (orgId: PathId, reason: string): Promise<AxiosResponse<Organizacion>> => api.post(`/organizations/${orgId}/deletion`, { reason }),
  cancelDeletion:  (orgId: PathId): Promise<AxiosResponse<Organizacion>> => api.delete(`/organizations/${orgId}/deletion`),
  exportData:      (orgId: PathId): Promise<AxiosResponse<Blob>> => api.get(`/organizations/${orgId}/export`, { responseType: 'blob' }),
  impersonate:     (orgId: PathId, user_id: string, reason: string): Promise<AxiosResponse<EntradaComo>> => api.post(`/organizations/${orgId}/impersonate`, { user_id, reason }),
}
// ── Mentions & Comments ───────────────────────────────────────────────────────
export const mentionsApi = {
  comments:           (entityType: PathId, entityId: PathId): Promise<AxiosResponse<ComentarioEnHilo[]>> => api.get('/epics/comments', { params: { entity_type: entityType, entity_id: entityId } }),
  createComment:      (entityType: PathId, entityId: PathId, data: unknown): Promise<AxiosResponse<ComentarioEnHiloCreado>> => api.post('/epics/comments', data, { params: { entity_type: entityType, entity_id: entityId } }),
  editComment:        (id: PathId, content: string): Promise<AxiosResponse<{ id: string; content: string }>> => api.patch(`/epics/comments/${id}`, { content }),
  resolveComment:     (id: PathId): Promise<AxiosResponse<ComentarioResuelto>> => api.patch(`/epics/comments/${id}/resolve`),
  deleteComment:      (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/epics/comments/${id}`),
  mentions:           (onlyUnread: boolean): Promise<AxiosResponse<Mencion[]>> => api.get('/activity/mentions/my', { params: { unread_only: onlyUnread } }),
  markMentionRead:    (id: PathId): Promise<AxiosResponse<MencionLeida>> => api.post(`/activity/mentions/${id}/read`),
  markAllMentionsRead:(): Promise<AxiosResponse<MencionesLeidas>> => api.post('/epics/mentions/read-all'),
}
// ── Project Permissions ───────────────────────────────────────────────────────
export const permissionsApi = {
  list:   (projectId: PathId): Promise<AxiosResponse<PermisoDeProyecto[]>> => api.get(`/permissions/${projectId}`),
  create: (projectId: PathId, data: unknown): Promise<AxiosResponse<PermisoDeProyecto>> => api.post(`/permissions/${projectId}`, data),
  update: (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<PermisoDeProyecto>> => api.patch(`/permissions/${projectId}/${id}`, data),
  delete: (projectId: PathId, id: PathId): Promise<AxiosResponse<{ revoked: boolean }>> => api.delete(`/permissions/${projectId}/${id}`),
}
// ── MFA ───────────────────────────────────────────────────────────────────────
// Auditoria 2026-11: el unico TOTP es el que exige el login (/auth/mfa/*). Las
// rutas /mfa/* escribian otra tabla que el login no miraba y se retiraron.
export const mfaApi = {
  status: (): Promise<AxiosResponse<EstadoMfa>> => api.get('/auth/mfa/status'),
  // Con un segundo factor ya activo (TOTP o passkey), pide contrasena o codigo (ReautenticacionIn).
  setup:  (reauth?: { password?: string; code?: string }): Promise<AxiosResponse<AltaMfa>> => api.post('/auth/mfa/setup', reauth ?? {}),
  verify: (code: string): Promise<AxiosResponse<MfaActivado>> => api.post('/auth/mfa/verify-setup', { code }),
  disable:(code: string): Promise<AxiosResponse<OkConMensaje>> => api.post('/auth/mfa/disable', { code }),
}
// ── Burnout Risk / Resources ──────────────────────────────────────────────────
export const burnoutRiskApi = {
  get:     (params?: QueryParams): Promise<AxiosResponse<MonitorDeAgotamiento>> => api.get('/resources/burnout-risk', { params }),
  compute: (): Promise<AxiosResponse<InstantaneasDeAgotamiento>> => api.post('/resources/burnout-risk/compute'),
}
