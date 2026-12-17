// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { Client, ClientContact, SlaCalendar, SlaCalendarCreado } from './tipos'
import type { SdActivoDeCi, SdAgenteCmdb, SdAgenteRegistrado, SdCambioDeCi, SdCamposDeClase, SdCi, SdCiCreado, SdComprobacionDeDia, SdFestivoSla, SdFichaDeCi, SdGrafo3d, SdOk, SdOkConMensaje, SdPanelDeAgente, SdRadioDeImpacto, SdRelacionDeCi, SdTopologiaDeCi } from './tipos-sd'
import type { PagosDeFactura, SubTarifa, AlmActivo, AlmActivoDetalle, AlmAsignacionDeLicencia, AlmCambioDeActivo, AlmCentroDeCoste, AlmCentroDeCosteGuardado, AlmContrato, AlmContratoDetalle, AlmCumplimiento, AlmLicencia, AlmLicenciaDetalle, AlmPanel, AlmProveedor, AlmProveedorDetalle, AlmTicketDeRenovacion, AlmVencimiento, ClienteContactoCreado, ClienteContrato, ClienteContratoVinculado, ClienteDetalle, FacturaDeCliente, ClienteLicencia, ClienteLicenciaVinculada, ClientePortalConfig, ClientePortalConfigGuardada, ClienteProyecto, ClienteProyectoVinculado, ClienteResumen, ConfirmacionOk, PortalCasoCreado, PortalDocumento, PortalEnlaceCreado, PortalEnlacePublico, PortalEstadisticas, PortalMensajeDeConversacion, PortalPeticion, PortalPoliticaDeConversacion, PortalSesionUat, PortalTraducciones, PortalUsuario, PortalUsuarioActualizado, PortalUsuarioCreado, PortalContrasenaEstablecida, PortalUsuarioEliminado, SubAltaOk, SubAsignacion, SubConciliacion, SubFactura, SubPanel, SubParteDeHoras, SubTrabajador, SubTrabajadorCreado, Subcontratista, VisibilidadDeWiki, WikiEspacio, WikiEspacioCreado, WikiEtiqueta, WikiEtiquetaGuardada, WikiPagina, WikiPaginaEnArbol, WikiPaginaResumen, WikiRestauracion, WikiResultadoDeBusqueda, WikiVersion, WikiVersionCompleta, WikiComentario } from './tipos-alm'
import type { ColumnaDelTablero, ConfigDelTablero, ConfigDelTableroGuardada } from './tipos-rendimiento'
import type { MetaDeLista } from './tipos-plataforma'
import type { Documento, DocumentoArchivado, DocumentoEnLista, DocumentoLiberado, InstanciaBpmn, MetricasBpmn, UsoDeFlujoBpmn, PasoDeBandejaBpmn, PermisoDeDocumento, PermisoRevocado, ProcesoBpmn, ProcesoBpmnDetalle, ReservaDeDocumento, ResumenIaDeDocumento, SimulacionBpmn, ValidacionBpmn, VersionDeDocumento, VersionDeProcesoBpmn } from './tipos-documentos'
import api, { type PathId, type QueryParams } from './_core'

export const clientsApi = {
  list:         (params?: QueryParams): Promise<AxiosResponse<Client[]>>     => api.get('/clients', { params }),
  get:          (id: PathId): Promise<AxiosResponse<ClienteDetalle>>  => api.get(`/clients/${id}`),
  create:       (data: unknown): Promise<AxiosResponse<ClienteResumen>> => api.post('/clients', data),
  update:       (id: PathId, data: unknown): Promise<AxiosResponse<ClienteResumen>> => api.patch(`/clients/${id}`, data),
  delete:       (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/clients/${id}`),
  contacts:     (id: PathId): Promise<AxiosResponse<ClientContact[]>>         => api.get(`/clients/${id}/contacts`),
  /** Facturas del cliente y de sus proyectos. Paginado en el servidor (`page`/`page_size`); el total llega en `meta.total` y `X-Total-Count`. */
  invoices:     (id: PathId, params?: { page?: number; page_size?: number }): Promise<AxiosResponse<FacturaDeCliente[]> & { meta?: MetaDeLista }> => api.get(`/clients/${id}/invoices`, { params }),
}
// ── Subcontractors ────────────────────────────────────────────────────────────
export const subcontractorsApi = {
  // Auditoria 2026-08: el prefijo real es `/enterprise/`. Sin el, el selector
  // de entidades no cargaba ningun subcontratista. Hay otro cliente en este
  // mismo fichero que ya apuntaba bien — dos clientes para lo mismo, uno
  // roto y otro correcto.
  list:        (params?: QueryParams): Promise<AxiosResponse<Subcontratista[]>>    => api.get('/enterprise/subcontractors', { params }),
  create:      (data: unknown): Promise<AxiosResponse<Subcontratista>>      => api.post('/enterprise/subcontractors', data),
  update:      (id: PathId, data: unknown): Promise<AxiosResponse<Subcontratista>>  => api.patch(`/enterprise/subcontractors/${id}`, data),
  delete:      (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>        => api.delete(`/enterprise/subcontractors/${id}`),
}
// ── ALM — Assets, Licenses, Vendors ──────────────────────────────────────────
export const assetsApi = {
  list:    (params?: QueryParams): Promise<AxiosResponse<AlmActivo[]>>   => api.get('/alm/assets', { params }),
  get:     (id: PathId): Promise<AxiosResponse<AlmActivoDetalle>> => api.get(`/alm/assets/${id}`),
  create:  (data: unknown): Promise<AxiosResponse<AlmActivo>>     => api.post('/alm/assets', data),
  update:  (id: PathId, data: unknown): Promise<AxiosResponse<AlmActivo>> => api.patch(`/alm/assets/${id}`, data),
  delete:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>       => api.delete(`/alm/assets/${id}`),
  history: (id: PathId): Promise<AxiosResponse<AlmCambioDeActivo[]>>       => api.get(`/alm/assets/${id}/history`),
  /** Horizonte de vencimientos: `days` (compatibilidad) o los parámetros del periodo libre (`usePeriodo({ sentido: 'futuro' })`). */
  expiring: (periodo: number | Record<string, unknown>): Promise<AxiosResponse<AlmVencimiento[]>> =>
    api.get('/alm/assets/expiring', { params: typeof periodo === 'number' ? { days: periodo } : periodo }),
  refreshTicket: (id: PathId): Promise<AxiosResponse<AlmTicketDeRenovacion>> => api.post(`/alm/assets/${id}/refresh-ticket`),
}
export const licensesApi = {
  list:    (params?: QueryParams): Promise<AxiosResponse<AlmLicencia[]>>   => api.get('/alm/licenses', { params }),
  get:     (id: PathId): Promise<AxiosResponse<AlmLicenciaDetalle>> => api.get(`/alm/licenses/${id}`),
  create:  (data: unknown): Promise<AxiosResponse<AlmLicencia>>     => api.post('/alm/licenses', data),
  update:  (id: PathId, data: unknown): Promise<AxiosResponse<AlmLicencia>> => api.patch(`/alm/licenses/${id}`, data),
  delete:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>       => api.delete(`/alm/licenses/${id}`),
  assign:  (id: PathId, data: unknown): Promise<AxiosResponse<AlmAsignacionDeLicencia>> => api.post(`/alm/licenses/${id}/assign`, data),
}
export const vendorsApi = {
  list:   (params?: QueryParams): Promise<AxiosResponse<AlmProveedor[]>>   => api.get('/alm/vendors', { params }),
  get:    (id: PathId): Promise<AxiosResponse<AlmProveedorDetalle>>  => api.get(`/alm/vendors/${id}`),
  create: (data: unknown): Promise<AxiosResponse<AlmProveedor>>     => api.post('/alm/vendors', data),
  update: (id: PathId, data: unknown): Promise<AxiosResponse<AlmProveedor>> => api.patch(`/alm/vendors/${id}`, data),
  delete: (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>       => api.delete(`/alm/vendors/${id}`),
}
// ── CMDB ──────────────────────────────────────────────────────────────────────
export const cmdbApi = {
  // Revisión 2026-11: configuración del tablero por proyecto (carriles y límites WIP).
  kanbanConfig:     (projectId: string): Promise<AxiosResponse<ConfigDelTablero>> => api.get(`/cmdb/kanban/${projectId}`),
  saveKanbanConfig: (projectId: string, data: { swimlane_by: string }): Promise<AxiosResponse<ConfigDelTableroGuardada>> => api.post(`/cmdb/kanban/${projectId}`, data),
  addKanbanColumn:  (projectId: string, data: { status: string; wip_limit: number | null }): Promise<AxiosResponse<ColumnaDelTablero>> => api.post(`/cmdb/kanban/${projectId}/columns`, data),
  updateKanbanColumn: (columnId: string, data: { status: string; wip_limit: number | null }): Promise<AxiosResponse<ColumnaDelTablero>> => api.patch(`/cmdb/kanban/columns/${columnId}`, data),
  // Una sola CMDB (auditoría 2026-11): la del service desk, `/sd/cmdb`.
  sdList:         (params?: QueryParams): Promise<AxiosResponse<SdCi[]>>   => api.get('/sd/cmdb', { params }),
  sdDetail:       (id: PathId): Promise<AxiosResponse<SdFichaDeCi>>       => api.get(`/sd/cmdb/${id}/detail`),
  sdCreate:       (data: unknown): Promise<AxiosResponse<SdCiCreado>>     => api.post('/sd/cmdb', data),
  sdUpdate:       (id: PathId, data: unknown): Promise<AxiosResponse<SdOk>> => api.patch(`/sd/cmdb/${id}`, data),
  sdDelete:       (id: PathId): Promise<AxiosResponse<SdOk>>       => api.delete(`/sd/cmdb/${id}`),
  sdChangelog:    (id: PathId): Promise<AxiosResponse<SdCambioDeCi[]>>       => api.get(`/sd/cmdb/${id}/changelog`),
  sdRelations:    (id: PathId): Promise<AxiosResponse<SdRelacionDeCi[]>>       => api.get(`/sd/cmdb/${id}/relations`),
  sdCreateRelation: (data: unknown): Promise<AxiosResponse<SdOk & { id: string }>>   => api.post('/sd/cmdb/relations', data),
  sdDeleteRelation: (id: PathId): Promise<AxiosResponse<SdOk>>     => api.delete(`/sd/cmdb/relations/${id}`),
  classFields:    (): Promise<AxiosResponse<SdCamposDeClase>>              => api.get('/sd/cmdb/class-fields'),
  saveClassFields: (ciType: string, fields: unknown): Promise<AxiosResponse<SdCamposDeClase>> => api.put(`/sd/cmdb/class-fields/${ciType}`, fields),
  topology:       (id: PathId, r: number): Promise<AxiosResponse<SdTopologiaDeCi>>    => api.get(`/sd/cmdb/${id}/topology`, { params: { radius: r } }),
  // Agents
  agents:         (): Promise<AxiosResponse<SdAgenteCmdb[]>>         => api.get('/sd/cmdb/agents'),
  registerAgent:  (data: unknown): Promise<AxiosResponse<SdAgenteRegistrado>>     => api.post('/sd/cmdb/agents/register', data),
  deleteAgent:    (id: PathId): Promise<AxiosResponse<SdOk & { agent_id: string; revoked: boolean }>>       => api.delete(`/sd/cmdb/agents/${id}`),
  /** Periodo libre: `desde`/`hasta`/`granularidad`/`tz` (o `days`, compatibilidad). */
  agentDashboard: (agentId: PathId, params?: QueryParams): Promise<AxiosResponse<SdPanelDeAgente>> => api.get(`/cmdb/agent-dashboard/${agentId}`, { params }),
  assetsByCI:     (ciId: PathId): Promise<AxiosResponse<SdActivoDeCi[]>>     => api.get(`/alm/assets/by-ci/${ciId}`),
}
// ── Documents ─────────────────────────────────────────────────────────────────
export const documentsApi = {
  list:      (params?: QueryParams): Promise<AxiosResponse<DocumentoEnLista[]>> => api.get('/documents', { params }),
  get:       (id: PathId): Promise<AxiosResponse<Documento>> => api.get(`/documents/${id}`),
  upload:    (fd: FormData): Promise<AxiosResponse<Documento>> => api.post('/documents/upload', fd),
  update:    (id: PathId, data: unknown): Promise<AxiosResponse<Documento>> => api.patch(`/documents/${id}`, data),
  delete:    (id: PathId): Promise<AxiosResponse<DocumentoArchivado>> => api.delete(`/documents/${id}`),
  approve:   (id: PathId, data: unknown): Promise<AxiosResponse<Documento>> => api.post(`/documents/${id}/approve`, data),
  submitApproval: (id: PathId): Promise<AxiosResponse<Documento>> => api.post(`/documents/${id}/submit-approval`),
  aiSummary: (id: PathId): Promise<AxiosResponse<ResumenIaDeDocumento>> => api.post(`/documents/${id}/ai-summary`),
  addVersion:(id: PathId, fd: FormData): Promise<AxiosResponse<VersionDeDocumento>> => api.post(`/documents/${id}/versions`, fd),
  // Revisión 2026-11: reservar para editar (check-out / check-in).
  checkout:  (id: PathId): Promise<AxiosResponse<ReservaDeDocumento>> => api.post(`/documents/${id}/checkout`),
  checkin:   (id: PathId, force = false): Promise<AxiosResponse<DocumentoLiberado>> => api.post(`/documents/${id}/checkin`, null, { params: force ? { force: true } : undefined }),
  // Permisos
  listPermissions:   (id: PathId): Promise<AxiosResponse<PermisoDeDocumento[]>> => api.get(`/documents/${id}/permissions`),
  grantPermission:   (id: PathId, data: unknown): Promise<AxiosResponse<PermisoDeDocumento>> => api.post(`/documents/${id}/permissions`, data),
  revokePermission:  (id: PathId, permId: PathId): Promise<AxiosResponse<PermisoRevocado>> => api.delete(`/documents/${id}/permissions/${permId}`),
  // By context
  byTask:    (taskId: PathId, params?: QueryParams): Promise<AxiosResponse<DocumentoEnLista[]>> => api.get(`/documents/by-task/${taskId}`, { params }),
  byTicket:  (ticketId: PathId, params?: QueryParams): Promise<AxiosResponse<DocumentoEnLista[]>> => api.get(`/documents/by-ticket/${ticketId}`, { params }),
  byProject: (projectId: PathId, params?: QueryParams): Promise<AxiosResponse<DocumentoEnLista[]>> => api.get(`/documents/by-project/${projectId}`, { params }),
}
// ── Wiki ──────────────────────────────────────────────────────────────────────
export const wikiApi = {
  spaces:       (): Promise<AxiosResponse<WikiEspacio[]>> => api.get('/epics/wiki/spaces'),
  createSpace:  (data: unknown): Promise<AxiosResponse<WikiEspacioCreado>> => api.post('/epics/wiki/spaces', data),
  updateSpace:  (id: PathId, data: unknown): Promise<AxiosResponse<{ id: string; name: string; slug: string }>> => api.patch(`/epics/wiki/spaces/${id}`, data),
  deleteSpace:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/epics/wiki/spaces/${id}`),
  pages:        (spaceId: PathId): Promise<AxiosResponse<WikiPaginaEnArbol[]>> => api.get(`/epics/wiki/spaces/${spaceId}/pages`),
  getPage:      (id: PathId): Promise<AxiosResponse<WikiPagina>> => api.get(`/epics/wiki/pages/${id}`),
  createPage:   (spaceId: PathId, data: unknown): Promise<AxiosResponse<WikiPagina>> => api.post(`/epics/wiki/spaces/${spaceId}/pages`, data),
  updatePage:   (id: PathId, data: unknown): Promise<AxiosResponse<WikiPagina>> => api.patch(`/epics/wiki/pages/${id}`, data),
  deletePage:   (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/epics/wiki/pages/${id}`),
  versions:     (id: PathId): Promise<AxiosResponse<WikiVersion[]>> => api.get(`/epics/wiki/pages/${id}/versions`),
  version:      (id: PathId, vn: number): Promise<AxiosResponse<WikiVersionCompleta>> => api.get(`/epics/wiki/pages/${id}/versions/${vn}`),
  comments:     (id: PathId): Promise<AxiosResponse<WikiComentario[]>> => api.get(`/epics/wiki/pages/${id}/comments`),
  addComment:   (id: PathId, data: { content: string; parent_id?: string | null }): Promise<AxiosResponse<{ id: string; content: string }>> => api.post(`/epics/wiki/pages/${id}/comments`, data),
  resolveComment: (id: PathId): Promise<AxiosResponse<{ resolved: boolean }>> => api.patch(`/epics/wiki/comments/${id}/resolve`),
  restorePage:  (id: PathId, vn: PathId): Promise<AxiosResponse<WikiRestauracion>> => api.post(`/epics/wiki/pages/${id}/restore/${vn}`),
  search:       (q: string, spaceId?: PathId): Promise<AxiosResponse<WikiResultadoDeBusqueda[]>> => api.get(`/epics/wiki/search`, { params: { q, space_id: spaceId } }),
  // Auditoria 2026-08: las cuatro rutas de etiquetas viven bajo `/cmdb/`.
  // Sin el prefijo, toda la gestion de etiquetas del wiki devolvia 404.
  tags:             (space: PathId): Promise<AxiosResponse<WikiEtiqueta[]>> => api.get(`/cmdb/wiki-tags/${space}`),
  createTag:        (space: PathId, data: unknown): Promise<AxiosResponse<WikiEtiquetaGuardada>> => api.post(`/cmdb/wiki-tags/${space}`, data),
  updateTag:        (id: PathId, data: unknown): Promise<AxiosResponse<WikiEtiquetaGuardada>> => api.patch(`/cmdb/wiki-tags/${id}`, data),
  deleteTag:        (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/cmdb/wiki-tags/${id}`),
  // portal-scoped wiki (different URL prefix)
  portalSpaces:     (): Promise<AxiosResponse<WikiEspacio[]>>              => api.get('/epics/wiki/spaces'),
  portalPages:      (spaceId: PathId): Promise<AxiosResponse<WikiPaginaEnArbol[]>>       => api.get(`/epics/wiki/spaces/${spaceId}/pages`),
  checkTask:    (id: PathId, data: { bloque: number; texto: string; hecha: boolean }): Promise<AxiosResponse<WikiPagina>> => api.patch(`/epics/wiki/pages/${id}/task`, data),
  portalUpdatePage: (id: PathId, data: { visibility: VisibilidadDeWiki }): Promise<AxiosResponse<WikiPaginaResumen>> => api.patch(`/epics/wiki/pages/${id}/visibility`, data),
}
// ── Enterprise Subcontractors ─────────────────────────────────────────────────
export const enterpriseSubsApi = {
  dashboard:        (): Promise<AxiosResponse<SubPanel>>                     => api.get('/enterprise/subcontractors-dashboard'),
  // CRUD de subcontratistas: `subcontractorsApi` (auditoria 2026-11, #45: estaba duplicado aqui).
  workers:          (subId: PathId): Promise<AxiosResponse<SubTrabajador[]>>                => api.get(`/enterprise/subcontractors/${subId}/workers`),
  createWorker:     (subId: PathId, data: unknown): Promise<AxiosResponse<SubTrabajadorCreado>>          => api.post(`/enterprise/subcontractors/${subId}/workers`, data),
  updateWorker:     (id: PathId, data: unknown): Promise<AxiosResponse<SubTrabajador>>             => api.patch(`/enterprise/subcontractors/workers/${id}`, data),
  deleteWorker:     (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>                   => api.delete(`/enterprise/subcontractors/workers/${id}`),
  addWorkerSkill:   (id: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>>             => api.post(`/enterprise/subcontractors/workers/${id}/skills`, data),
  removeWorkerSkill:(id: PathId, skillId: PathId): Promise<AxiosResponse<ConfirmacionOk>>          => api.delete(`/enterprise/subcontractors/workers/${id}/skills/${skillId}`),
  assignments:      (subId: PathId): Promise<AxiosResponse<SubAsignacion[]>>                => api.get(`/enterprise/subcontractors/${subId}/assignments`),
  createAssignment: (subId: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>>          => api.post(`/enterprise/subcontractors/${subId}/assignments`, data),
  updateAssignment: (assignmentId: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>> => api.patch(`/enterprise/subcontractors/assignments/${assignmentId}`, data),
  createRate:       (subId: PathId, data: unknown): Promise<AxiosResponse<SubTarifa>> => api.post(`/enterprise/subcontractors/${subId}/rates`, data),
  deleteRate:       (subId: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/enterprise/subcontractors/${subId}/rates/${id}`),
  /** Termina la asignación (con `end_date` opcional; si no, hoy). */
  endAssignment:    (assignmentId: PathId, data: { end_date?: string | null }): Promise<AxiosResponse<SubAsignacion>> => api.post(`/enterprise/subcontractors/assignments/${assignmentId}/end`, data),
  /** Conciliación factura ↔ horas imputadas por asignación. */
  reconciliation:   (subId: PathId): Promise<AxiosResponse<SubConciliacion[]>> => api.get(`/enterprise/subcontractors/${subId}/reconciliation`),
  timelogs:         (subId: PathId): Promise<AxiosResponse<SubParteDeHoras[]>>                => api.get(`/enterprise/subcontractors/${subId}/timelogs`),
  createTimelog:    (subId: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>>          => api.post(`/enterprise/subcontractors/${subId}/timelogs`, data),
  updateTimelog:    (subId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>> => api.patch(`/enterprise/subcontractors/${subId}/timelogs/${id}`, data),
  deleteTimelog:    (subId: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.delete(`/enterprise/subcontractors/${subId}/timelogs/${id}`),
  invoices:         (subId: PathId): Promise<AxiosResponse<SubFactura[]>>                => api.get(`/enterprise/subcontractors/${subId}/invoices`),
  createInvoice:    (subId: PathId, data: unknown): Promise<AxiosResponse<SubAltaOk>>          => api.post(`/enterprise/subcontractors/${subId}/invoices`, data),
  updateInvoice:    (subId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<{ ok: boolean }>>      => api.patch(`/enterprise/subcontractors/${subId}/invoices/${id}`, data),
  pagos:            (subId: PathId, id: PathId): Promise<AxiosResponse<PagosDeFactura>> => api.get(`/enterprise/subcontractors/${subId}/invoices/${id}/pagos`),
  registrarPago:    (subId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<PagosDeFactura>> => api.post(`/enterprise/subcontractors/${subId}/invoices/${id}/pagos`, data),
  conciliarPago:    (subId: PathId, id: PathId, pagoId: PathId, conciliado: boolean): Promise<AxiosResponse<PagosDeFactura>> => api.post(`/enterprise/subcontractors/${subId}/invoices/${id}/pagos/${pagoId}/conciliar`, { conciliado }),
  quitarPago:       (subId: PathId, id: PathId, pagoId: PathId): Promise<AxiosResponse<PagosDeFactura>> => api.delete(`/enterprise/subcontractors/${subId}/invoices/${id}/pagos/${pagoId}`),
}
// ── ALM Extended (contracts, cost-centers, compliance) ────────────────────────
export const almExtApi = {
  dashboard:       (): Promise<AxiosResponse<AlmPanel>>              => api.get('/alm/dashboard'),
  /** `/alm/contracts` pagina con page/page_size (total en meta.total); sin ellos, la lista entera hasta el tope del servidor. */
  contracts:       (params?: { vendor_id?: string; status?: string; expiring_days?: number; q?: string; renewal_urgent?: boolean; page?: number; page_size?: number }): Promise<AxiosResponse<AlmContrato[]> & { meta?: MetaDeLista }> => api.get('/alm/contracts', { params }),
  contract:        (id: PathId): Promise<AxiosResponse<AlmContratoDetalle>>       => api.get(`/alm/contracts/${id}`),
  createContract:  (data: unknown): Promise<AxiosResponse<AlmContrato>>          => api.post('/alm/contracts', data),
  updateContract:  (id: PathId, data: unknown): Promise<AxiosResponse<AlmContrato>>      => api.patch(`/alm/contracts/${id}`, data),
  deleteContract:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>>            => api.delete(`/alm/contracts/${id}`),
  costCenters:     (): Promise<AxiosResponse<AlmCentroDeCoste[]>>              => api.get('/alm/cost-centers'),
  createCostCenter:(data: unknown): Promise<AxiosResponse<AlmCentroDeCosteGuardado>>          => api.post('/alm/cost-centers', data),
  updateCostCenter:(id: PathId, data: unknown): Promise<AxiosResponse<AlmCentroDeCosteGuardado>>      => api.patch(`/alm/cost-centers/${id}`, data),
  deleteCostCenter:(id: PathId): Promise<AxiosResponse<ConfirmacionOk>>            => api.delete(`/alm/cost-centers/${id}`),
  compliance:      (): Promise<AxiosResponse<AlmCumplimiento>>              => api.get('/alm/compliance'),
}
// ── CMDB 3D Graph ─────────────────────────────────────────────────────────────
export const cmdb3dApi = {
  getGraph:       (params?: QueryParams): Promise<AxiosResponse<SdGrafo3d>> => api.get('/sd/cmdb/3d-graph', { params }),
  blastRadius:    (ciId: PathId): Promise<AxiosResponse<SdRadioDeImpacto>> => api.get(`/sd/cmdb/blast-radius/${ciId}`),
}
// ── Portal Clients ────────────────────────────────────────────────────────────
export const portalClientsApi = {
  /** `/portal/clients` pagina con page/page_size (total en meta.total); sin ellos, la lista entera hasta el tope del servidor. */
  list:         (params?: { project_id?: string; client_org_id?: string; page?: number; page_size?: number; include_archived?: boolean }): Promise<AxiosResponse<PortalUsuario[]> & { meta?: MetaDeLista }>   => api.get('/portal/clients', { params }),
  create:       (data: unknown): Promise<AxiosResponse<PortalUsuarioCreado>>     => api.post('/portal/clients', data),
  update:       (id: PathId, data: unknown): Promise<AxiosResponse<PortalUsuarioActualizado>> => api.patch(`/portal/clients/${id}`, data),
  /** 23-11-2026 (M10 del 04b): contraseña nueva generada en el servidor y enviada al titular por correo. */
  sendAccess:   (id: PathId): Promise<AxiosResponse<{ id: string; email: string; credenciales_enviadas: boolean }>> => api.post(`/portal/clients/${id}/send-access`),
  /** 23-11-2026: cambio obligatorio + cierre de sesiones del portal + enlace de un solo uso, con motivo (auditado). */
  forcePasswordReset: (id: PathId, reason: string, send_link = true): Promise<AxiosResponse<{ ok: boolean; link_sent: boolean }>> => api.post(`/portal/clients/${id}/force-password-reset`, { reason, send_link }),
  /** 23-11-2026 (portal_usuarios): contraseña puesta a mano (política de la empresa; cierra sus sesiones; auditada sin la contraseña). */
  setPassword:  (id: PathId, data: { password: string; must_change_password: boolean; send_access: boolean }): Promise<AxiosResponse<PortalContrasenaEstablecida>> => api.post(`/portal/clients/${id}/set-password`, data),
  /** Sin historial, borra; con historial, archiva (lo dice `resultado`). */
  remove:       (id: PathId): Promise<AxiosResponse<PortalUsuarioEliminado>> => api.delete(`/portal/clients/${id}`),
  restore:      (id: PathId): Promise<AxiosResponse<{ id: string; resultado: 'restaurado'; is_active: boolean }>> => api.post(`/portal/clients/${id}/restore`),
  translations: (): Promise<AxiosResponse<PortalTraducciones>> => api.get('/portal/translations'),
  saveTranslations: (data: unknown): Promise<AxiosResponse<ConfirmacionOk>> => api.post('/portal/translations', data),
}
// ── Client Portal ─────────────────────────────────────────────────────────────
export const portalApi = {
  // Listar/crear/editar usuarios del portal: `portalClientsApi` (auditoria 2026-11, #45).
  /** 23-11-2026: sin historial borra, con historial archiva (`portalClientsApi.remove`). */
  deleteClient:         (id: PathId): Promise<AxiosResponse<PortalUsuarioEliminado>>      => api.delete(`/portal/clients/${id}`),
  uat:                  (params?: QueryParams): Promise<AxiosResponse<PortalSesionUat[]>>          => api.get('/portal/uat/team', { params }),
  createUat:            (projectId: PathId, data: unknown): Promise<AxiosResponse<PortalSesionUat>> => api.post(`/portal/uat/${projectId}`, data),
  addTestCase:          (id: PathId, data: unknown): Promise<AxiosResponse<PortalCasoCreado>>        => api.post(`/portal/uat/${id}/test-cases`, data),
  updateUat:            (id: PathId, data: unknown): Promise<AxiosResponse<PortalSesionUat>> => api.patch(`/portal/uat/${id}`, data),
  updateUatStatus:      (id: PathId, params?: QueryParams): Promise<AxiosResponse<{ ok: boolean }>>      => api.patch(`/portal/uat/issues/${id}`, null, { params }),
  featureRequests:      (params?: QueryParams): Promise<AxiosResponse<PortalPeticion[]>>          => api.get('/portal/feature-requests/team', { params }),
  respondFeatureRequest:(id: PathId, data: unknown): Promise<AxiosResponse<PortalPeticion>>        => api.post(`/portal/feature-requests/${id}/respond`, data),
  documents:            (params?: QueryParams): Promise<AxiosResponse<PortalDocumento[]>>          => api.get('/portal/documents/team', { params }),
  createDocument:       (projectId: PathId, data: unknown): Promise<AxiosResponse<PortalDocumento>> => api.post('/portal/documents', data, { params: { project_id: projectId } }),
  updateDocument:       (id: PathId, data: unknown): Promise<AxiosResponse<PortalDocumento>> => api.patch(`/portal/documents/${id}`, data),
  shareLinks:           (params?: QueryParams): Promise<AxiosResponse<PortalEnlacePublico[]>> => api.get('/portal/share-links', { params }),
  createShareLink:      (projectId: PathId): Promise<AxiosResponse<PortalEnlaceCreado>> => api.post(`/portal/share-link/${projectId}`),
  revokeShareLink:      (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/portal/share-links/${id}`),
  stats:                (projectId: PathId): Promise<AxiosResponse<PortalEstadisticas>>       => api.get(`/portal/stats/${projectId}`),
}
// ── Client Extensions ─────────────────────────────────────────────────────────
export const clientExtApi = {
  projects:           (cid: PathId): Promise<AxiosResponse<ClienteProyecto[]>>       => api.get(`/clients/${cid}/projects`),
  availableProjects:  (cid: PathId): Promise<AxiosResponse<ClienteProyecto[]>>       => api.get(`/clients/${cid}/projects/available`),
  linkProject:        (cid: PathId, pid: PathId): Promise<AxiosResponse<ClienteProyectoVinculado>>  => api.post(`/clients/${cid}/projects/${pid}/link`),
  unlinkProject:      (cid: PathId, pid: PathId): Promise<AxiosResponse<{ ok: boolean }>>  => api.delete(`/clients/${cid}/projects/${pid}/link`),
  createContact:      (cid: PathId, data: unknown): Promise<AxiosResponse<ClienteContactoCreado>> => api.post(`/clients/${cid}/contacts`, data),
  deleteContact:      (cid: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>>   => api.delete(`/clients/${cid}/contacts/${id}`),
  updateContact:      (cid: PathId, id: PathId, data: unknown): Promise<AxiosResponse<ClienteContactoCreado>> => api.patch(`/clients/${cid}/contacts/${id}`, data),
  /** Lo deja como único contacto principal; la ficha del cliente lo refleja. */
  setPrimaryContact:  (cid: PathId, id: PathId): Promise<AxiosResponse<ClienteContactoCreado>> => api.post(`/clients/${cid}/contacts/${id}/primary`),
  /** Crea el usuario del portal con los datos del contacto (400 sin email o sin cupo; 409 si ya lo tiene). */
  givePortalAccess:   (cid: PathId, id: PathId, data: { password?: string; must_change_password?: boolean; send_access?: boolean; language?: string; project_ids?: string[] }): Promise<AxiosResponse<PortalUsuarioCreado>> => api.post(`/clients/${cid}/contacts/${id}/portal-access`, data),
  licenses:           (cid: PathId): Promise<AxiosResponse<ClienteLicencia[]>>       => api.get(`/clients/${cid}/licenses`),
  linkLicense:        (cid: PathId, data: unknown): Promise<AxiosResponse<ClienteLicenciaVinculada>> => api.post(`/clients/${cid}/licenses`, data),
  unlinkLicense:      (cid: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>>   => api.delete(`/clients/${cid}/licenses/${id}`),
  contracts:          (cid: PathId): Promise<AxiosResponse<ClienteContrato[]>>       => api.get(`/clients/${cid}/contracts`),
  linkContract:       (cid: PathId, data: unknown): Promise<AxiosResponse<ClienteContratoVinculado>> => api.post(`/clients/${cid}/contracts`, data),
  unlinkContract:     (cid: PathId, id: PathId): Promise<AxiosResponse<ConfirmacionOk>>   => api.delete(`/clients/${cid}/contracts/${id}`),
  portalConfig:       (cid: PathId): Promise<AxiosResponse<ClientePortalConfig>>       => api.get(`/clients/${cid}/portal-config`),
  updatePortalConfig: (cid: PathId, data: unknown): Promise<AxiosResponse<ClientePortalConfigGuardada>> => api.patch(`/clients/${cid}/portal-config`, data),
}
// ── SLA Calendars ─────────────────────────────────────────────────────────────
export const slaCalendarsApi = {
  list:          (): Promise<AxiosResponse<SlaCalendar[]>> => api.get('/cmdb/sla-calendars'),
  create:        (data: unknown): Promise<AxiosResponse<SlaCalendarCreado>> => api.post('/cmdb/sla-calendars', data),
  update:        (id: PathId, data: unknown): Promise<AxiosResponse<SlaCalendarCreado>> => api.patch(`/cmdb/sla-calendars/${id}`, data),
  delete:        (id: PathId): Promise<AxiosResponse<SdOkConMensaje>> => api.delete(`/cmdb/sla-calendars/${id}`),
  holidays:      (calId: PathId): Promise<AxiosResponse<SdFestivoSla[]>> => api.get(`/cmdb/sla-calendars/${calId}/holidays`),
  createHoliday: (calId: PathId, data: unknown): Promise<AxiosResponse<SdFestivoSla>> => api.post(`/cmdb/sla-calendars/${calId}/holidays`, data),
  updateHoliday: (calId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<SdFestivoSla>> => api.patch(`/cmdb/sla-calendars/${calId}/holidays/${id}`, data),
  deleteHoliday: (calId: PathId, id: PathId): Promise<AxiosResponse<SdOkConMensaje>> => api.delete(`/cmdb/sla-calendars/${calId}/holidays/${id}`),
  checkDate:     (calId: PathId, date: string): Promise<AxiosResponse<SdComprobacionDeDia>> => api.get(`/cmdb/sla-calendars/${calId}/check-date?check_date=${date}`),
}
// ── BPMN Processes ────────────────────────────────────────────────────────────
export const bpmnProcessesApi = {
  list:        (params?: QueryParams): Promise<AxiosResponse<ProcesoBpmn[]>> => api.get('/bpmn-processes', { params }),
  get:         (id: PathId): Promise<AxiosResponse<ProcesoBpmnDetalle>> => api.get(`/bpmn-processes/${id}`),
  create:      (data: unknown): Promise<AxiosResponse<ProcesoBpmn>> => api.post('/bpmn-processes', data),
  update:      (id: PathId, data: Partial<Pick<ProcesoBpmn, 'name' | 'description' | 'category' | 'owner' | 'sla' | 'status' | 'variables_schema'>>): Promise<AxiosResponse<ProcesoBpmn>> => api.patch(`/bpmn-processes/${id}`, data),
  duplicate:   (id: PathId, new_name: string): Promise<AxiosResponse<ProcesoBpmn>> => api.post(`/bpmn-processes/${id}/duplicate`, { new_name }),
  remove:      (id: PathId): Promise<AxiosResponse<{ ok: boolean }>> => api.delete(`/bpmn-processes/${id}`),
  saveVersion: (id: PathId, xml: string, n: string | null): Promise<AxiosResponse<VersionDeProcesoBpmn & { validation: ValidacionBpmn }>> => api.post(`/bpmn-processes/${id}/versions`, { bpmn_xml: xml, notes: n }),
  versions:    (id: PathId): Promise<AxiosResponse<VersionDeProcesoBpmn[]>> => api.get(`/bpmn-processes/${id}/versions`),
  version:     (id: PathId, version: number): Promise<AxiosResponse<VersionDeProcesoBpmn>> => api.get(`/bpmn-processes/${id}/versions/${version}`),
  publish:     (id: PathId, version: number): Promise<AxiosResponse<VersionDeProcesoBpmn>> => api.post(`/bpmn-processes/${id}/versions/${version}/publish`),
  // Revisión BPM 23-11-2026 (docs/BPM.md): retirar una versión y probar el diagrama sin escribir nada.
  retire:      (id: PathId, version: number): Promise<AxiosResponse<VersionDeProcesoBpmn>> => api.post(`/bpmn-processes/${id}/versions/${version}/retire`),
  simulate:    (id: PathId, data: { version?: number; variables?: Record<string, unknown>; decisions?: Record<string, string | string[]> }): Promise<AxiosResponse<SimulacionBpmn>> => api.post(`/bpmn-processes/${id}/simulate`, data),
  validate:    (id: PathId, version?: number): Promise<AxiosResponse<ValidacionBpmn>> => api.get(`/bpmn-processes/${id}/validation`, { params: version ? { version } : {} }),
  start:       (id: PathId, variables: Record<string, unknown> = {}, businessKey?: string): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-processes/${id}/instances`, { variables, business_key: businessKey || null }),
  // Migración 227 (docs/BPM.md §12): cifras medidas del flujo de origen y sincronizar ya los flujos de los editores.
  usoDeFlujo:  (id: PathId, dias?: number): Promise<AxiosResponse<UsoDeFlujoBpmn | null>> => api.get(`/bpmn-processes/${id}/uso-de-flujo`, { params: dias ? { dias } : {} }),
  sincronizarFlujos: (): Promise<AxiosResponse<Record<string, number>>> => api.post('/bpmn-processes/flujos/sincronizar'),
}
// Auditoría 2026-11: motor BPMN (instancias y bandeja de pasos humanos).
export const bpmnInstancesApi = {
  list:     (params?: QueryParams): Promise<AxiosResponse<InstanciaBpmn[]>> => api.get('/bpmn-instances', { params }),
  inbox:    (): Promise<AxiosResponse<PasoDeBandejaBpmn[]>> => api.get('/bpmn-instances/inbox'),
  get:      (id: PathId): Promise<AxiosResponse<InstanciaBpmn>> => api.get(`/bpmn-instances/${id}`),
  // Revisión BPM 2026-11-16: en una decisión manual va también `flow_id` (la salida elegida).
  complete: (id: PathId, stepId: PathId, payload: { variables?: Record<string, unknown>; flow_id?: string; flow_ids?: string[]; error_code?: string } = {}): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/steps/${stepId}/complete`, payload),
  cancel:   (id: PathId): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/cancel`),
  // Revisión BPM 23-11-2026: gobierno de la instancia y métricas.
  suspend:  (id: PathId): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/suspend`),
  resume:   (id: PathId): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/resume`),
  migrate:  (id: PathId, version: number): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/migrate`, { version }),
  assign:   (id: PathId, stepId: PathId, userId: string | null): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/steps/${stepId}/assign`, { user_id: userId }),
  retry:    (id: PathId, stepId: PathId): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/steps/${stepId}/retry`),
  message:  (id: PathId, message: string, variables: Record<string, unknown> = {}): Promise<AxiosResponse<InstanciaBpmn>> => api.post(`/bpmn-instances/${id}/messages`, { message, variables }),
  metrics:  (params?: QueryParams): Promise<AxiosResponse<MetricasBpmn>> => api.get('/bpmn-instances/metrics', { params }),
}
// ── Portal Conversation Policies ──────────────────────────────────────────────
export const portalConversationsApi = {
  getPolicies:    (): Promise<AxiosResponse<PortalPoliticaDeConversacion[]>> => api.get('/portal/conversations/team/policies'),
  updatePolicy:   (topicType: PathId, data: unknown): Promise<AxiosResponse<PortalPoliticaDeConversacion>> => api.put(`/portal/conversations/team/policies/${topicType}`, data),
  reviewMessage:  (convId: PathId, msgId: PathId, data: unknown): Promise<AxiosResponse<PortalMensajeDeConversacion>> => api.post(`/portal/conversations/team/${convId}/messages/${msgId}/review`, data),
}
