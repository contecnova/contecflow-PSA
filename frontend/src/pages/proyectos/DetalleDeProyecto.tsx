/**
 * Ficha de proyecto en modal: resumen, miembros, fases, solicitudes y documentos.
 * Troceado de ProjectsPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { useState, useId } from 'react'
import type { CSSProperties } from 'react'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { portalApi } from '../../services/api'
import {
  Badge, Button, EnlaceBoton, Modal, Spinner, EmptyState, Select, Input, Textarea, PieDeModal, Tabs, StatusBadge,
} from '../../components/ui'
import { FolderOpen, Pencil, Lightbulb, Coins, Clock, CalendarDays, MessageSquare } from 'lucide-react'
import { DocumentosDeFicha } from '../../components/documentos/ExploradorDeDocumentos'
import { fmtDate, fmtCurrency, extractErr, fmtFijo } from '../../utils/helpers'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import type { ProjectSummary, ProjectDetail, FeatureRequest, RespondForm, RespondBody } from './compartido'
import { ETIQUETA_DE_RIESGO, estaTerminado } from './compartido'
import ProjectRiskBadge from '../../components/ui/ProjectRiskBadge'
import { etiquetaDeCodigo } from '../../lib/legible'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import FasesDeProyecto from './FasesDeProyecto'
import MiembrosDeProyecto from './MiembrosDeProyecto'
import { usePuedeEditarProyecto } from './permisos'
import { EtiquetaDeCatalogo } from '../../components/catalogos/Catalogo'

export function ProjectDetailModal({ project, detail, open, onClose, onEdit }: { project: ProjectSummary | null; detail: ProjectDetail | undefined; open: boolean; onClose: () => void; onEdit: (p: ProjectSummary) => void }) {
  const fmtMoneda = useFormatoMoneda()
  const idCampo = useId()
  const traducir = useAppT()
  const t = useAppT()
  // PENDIENTE 23 (06-12-2026): los documentos piden `documentos.ver` (los externos no la tienen).
  const { puede } = useAuth()
  const puedeVerDocumentos = puede('documentos.ver')
  const puedeEditar = usePuedeEditarProyecto()
  const toast = useToast()
  const qc = useQueryClient()
  const [tab, setTab] = useState('info')
  // ── Feature Requests (tab 'requests') ─────────────────────────
  const [respondingFr, setRespondingFr] = useState<string | null>(null)
  const [respondForm, setRespondForm] = useState<RespondForm>({ pm_response: '', estimated_hours: '', estimated_cost: '', estimated_delivery_weeks: '', status: 'estimated' })

  const { data: featureRequests = [], isLoading: loadingFRs } = useQuery({
    queryKey: ['project-feature-requests', project?.id],
    queryFn: () => portalApi.featureRequests({ project_id: project?.id }).then((r): FeatureRequest[] => r.data),
    enabled: !!project?.id && tab === 'requests',
  })

  const { mutate: respondFR, isPending: respondingFRPending } = useMutation({
    mutationFn: ({ id, data }: { id: string; data: RespondBody }) => portalApi.respondFeatureRequest(id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['project-feature-requests', project?.id] }); setRespondingFr(null); setRespondForm({ pm_response: '', estimated_hours: '', estimated_cost: '', estimated_delivery_weeks: '', status: 'estimated' }) },
    onError: e => toast.error(extractErr(e, traducir('proyectos_ui.error_responder'))),
  })

  if (!project || !detail) return null

  const TABS = [
    { id: 'info',     label: traducir('proyectos_ui.tab_info') },
    { id: 'team',     label: traducir('proyectos_ui.tab_equipo') },
    { id: 'phases',   label: traducir('proyectos_ui.tab_fases') },
    ...(puedeVerDocumentos ? [{ id: 'docs', label: traducir('proyectos_ui.tab_documentos') }] : []),
    { id: 'requests', label: featureRequests.length > 0 ? traducir('proyectos_ui.tab_solicitudes_n', { n: featureRequests.length }) : traducir('proyectos_ui.tab_solicitudes') },
  ]

  return (
    <Modal open={open} onClose={onClose} title={detail.name} size="lg">
      {/* Badges */}
      <div className="prj-fila-etiquetas">
        <Badge label={detail.status} display={undefined} _color={undefined} />
        {!estaTerminado(detail.status) && detail.risk_level && (
          <Badge label={detail.risk_level} display={ETIQUETA_DE_RIESGO[detail.risk_level] ? traducir(ETIQUETA_DE_RIESGO[detail.risk_level]) : undefined} _color={undefined} />
        )}
        <Badge label={detail.project_type}><EtiquetaDeCatalogo catalogo="project-types" clave={detail.project_type} /></Badge>
        {/* PENDIENTE 109: la previsión de desvío del modelo (CPI/SPI) sale aquí, con su nombre, y no en cada tarjeta
            (allí chocaba con el riesgo del proyecto y costaba una petición por tarjeta). */}
        {!estaTerminado(detail.status) && (
          <span className="prj-fila-etiquetas">
            <span className="ds-muted">{traducir('proyectos_ui.prevision_desvio')}</span>
            <ProjectRiskBadge projectId={project.id} hasData={(project.task_count ?? project.team_size ?? 1) > 0} />
          </span>
        )}
      </div>

      {/* Tab bar */}
      <Tabs items={TABS} active={tab} onChange={setTab} ariaLabel={detail.name} />

      {/* INFO TAB */}
      {tab === 'info' && (
        <>
          {detail.description && <p className="prj-text-muted-md">{detail.description}</p>}
          <div className="prj-grid">
            {[
              { label: traducir('proyectos_ui.codigo'),        value: detail.code },
              { label: traducir('proyectos_ui.col_pm'),            value: <EnlaceAFicha tipo="persona" id={detail.pm_id} nombre={detail.project_manager?.full_name} /> },
              { label: traducir('proyectos_ui.cliente'),       value: <EnlaceAFicha tipo="cliente" id={detail.client_id} nombre={detail.client_name} /> },
              { label: traducir('proyectos_ui.departamento'),  value: detail.department || '—' },
              { label: traducir('proyectos_ui.inicio'),        value: fmtDate(detail.start_date) },
              { label: traducir('proyectos_ui.fin_planificado'),   value: fmtDate(detail.end_date_planned) },
              { label: traducir('proyectos_ui.col_progreso'),      value: `${fmtFijo(detail.progress_pct ?? 0, 0)}%` },
              { label: traducir('proyectos_ui.tareas'),        value: (detail.tasks_total ?? 0) > 0 ? traducir('proyectos_ui.tareas_completadas', { hechas: detail.tasks_done ?? 0, total: detail.tasks_total ?? 0 }) : '—' },
              { label: traducir('proyectos_ui.tab_equipo'),        value: (detail.team_size ?? 0) === 1 ? traducir('proyectos_ui.una_persona') : traducir('proyectos_ui.n_personas', { n: detail.team_size ?? 0 }) },
              { label: traducir('proyectos_ui.col_presupuesto'),   value: detail.budget_amount ? fmtCurrency(detail.budget_amount, fmtMoneda.moneda) : '—' },
              { label: traducir('proyectos_ui.gastado'),       value: detail.total_cost_spent ? fmtCurrency(detail.total_cost_spent, fmtMoneda.moneda) : '—' },
            ].map(({ label, value }) => (
              <div className="prj-caja-dato" key={label}>
                <div className="prj-text-muted-xs">{label}</div>
                <div className="u-md-600">{value}</div>
              </div>
            ))}
          </div>
        </>
      )}

      {tab === 'team' && <MiembrosDeProyecto projectId={project.id} />}
      {tab === 'phases' && <FasesDeProyecto projectId={project.id} fases={detail.phases ?? []} />}

      {/* DOCS TAB */}
      {tab === 'docs' && puedeVerDocumentos && (
        <DocumentosDeFicha entidad="project" id={project.id} />
      )}

      {/* FEATURE REQUESTS TAB */}
      {tab === 'requests' && (
        <div>
          {loadingFRs ? <Spinner /> : featureRequests.length === 0 ? (
            <EmptyState icon={<Lightbulb />} title={traducir('projects.no_hay_solicitudes_de_funcionalidad_para_este')}
              description={traducir('projects.los_clientes_pueden_crear_solicitudes_desde_el')} />
          ) : (
            <div className="u-stack-10">
              {featureRequests.map(fr => {
                const statusColors: Record<string, string> = { new: 'var(--accent)', reviewing: 'var(--warning)', estimated: 'var(--orange)', approved: 'var(--success)', rejected: 'var(--danger)', in_development: 'var(--purple)', done: 'var(--success)' }
                const priorityColors: Record<string, string> = { low: 'var(--text-2)', medium: 'var(--accent)', high: 'var(--warning)', critical: 'var(--danger)' }
                const statusLabels: Record<string, string> = { new: traducir('proyectos_ui.sol_new'), reviewing: traducir('proyectos_ui.sol_reviewing'), estimated: traducir('proyectos_ui.sol_estimated'), approved: traducir('proyectos_ui.sol_approved'), rejected: traducir('proyectos_ui.sol_rejected'), in_development: traducir('proyectos_ui.sol_in_development'), done: traducir('proyectos_ui.sol_done') }
                const isResponding = respondingFr === fr.id
                const canRespond = ['new', 'reviewing', 'estimated'].includes(fr.status)
                return (
                  <div className={`ds-card prj-solicitud${isResponding ? ' prj-solicitud--respondiendo' : ''}`} key={fr.id}>
                    <div className="prj-cabecera-solicitud">
                      <div className="u-flex1-min0">
                        <div className="prj-fila-titulo">
                          <span className="prj-text-muted-xs-strong-mono">{fr.code}</span>
                          <StatusBadge color={statusColors[fr.status] || 'var(--text-2)'} caps={false}>{statusLabels[fr.status] || fr.status}</StatusBadge>
                          <span className="prj-text-xs prj-valor-coloreado" style={{ '--prj-valor-coloreado-color': priorityColors[fr.priority ?? ''] || 'var(--text-2)' } as CSSProperties}>● {etiquetaDeCodigo(t, 'estado', fr.priority)}</span>
                          {fr.client_approved === true && <span className="prj-text-success-xs">{traducir('projects.cliente_aprobo')}</span>}
                          {fr.client_approved === false && <span className="prj-text-danger-xs">{traducir('projects.cliente_rechazo')}</span>}
                        </div>
                        <div className="prj-titulo-solicitud">{fr.title}</div>
                        <div className="prj-descripcion-solicitud">{fr.description}</div>
                        {fr.business_justification && <div className="prj-nota-justificacion">{traducir('projects.justificacion')} {fr.business_justification}</div>}
                        {(fr.estimated_cost != null || fr.estimated_hours != null) && (
                          <div className="prj-fila-datos">
                            {fr.estimated_cost != null && <span className="u-text2-sm prj-dato-icono"><Coins size={12} aria-hidden /> {fmtCurrency(fr.estimated_cost, fmtMoneda.moneda)}</span>}
                            {fr.estimated_hours != null && <span className="u-text2-sm prj-dato-icono"><Clock size={12} aria-hidden /> {fr.estimated_hours}h</span>}
                            {fr.estimated_delivery_weeks != null && <span className="u-text2-sm prj-dato-icono"><CalendarDays size={12} aria-hidden /> {traducir('proyectos_ui.n_semanas_abrev', { n: fr.estimated_delivery_weeks })}</span>}
                          </div>
                        )}
                        {fr.pm_response && <div className="prj-card-muted prj-dato-icono"><MessageSquare size={12} aria-hidden /> {fr.pm_response}</div>}
                      </div>
                      <div className="prj-pila-compacta">
                        {canRespond && (
                          <Button size="sm" variant={isResponding ? 'secondary' : 'ghost'} onClick={() => { setRespondingFr(isResponding ? null : fr.id); if (!isResponding) setRespondForm({ pm_response: fr.pm_response || '', estimated_hours: fr.estimated_hours ?? '', estimated_cost: fr.estimated_cost ?? '', estimated_delivery_weeks: fr.estimated_delivery_weeks ?? '', status: fr.status === 'new' ? 'estimated' : fr.status }) }}>
                            {isResponding ? traducir('proyectos_ui.cancelar_x') : traducir('proyectos_ui.responder')}
                          </Button>
                        )}
                        <div className="prj-fecha-solicitud">{fmtDate(fr.submitted_at)}</div>
                      </div>
                    </div>

                    {/* Formulario de respuesta PM */}
                    {isResponding && (
                      <div className="prj-bloque-separado">
                        <div className="prj-text-muted-sm-strong">{traducir('projects.respuesta_del_pm')}</div>
                        <div className="ui-rejilla-campos">
                          <Input label={traducir('proyectos_ui.coste_estimado_moneda', { moneda: fmtMoneda.simbolo })} id={`${idCampo}-${fr.id}-resp828`} type="number" min="0" value={respondForm.estimated_cost} onChange={e => setRespondForm(f => ({ ...f, estimated_cost: e.target.value }))} placeholder="0" />
                          <Input label={traducir('proyectos_ui.horas_estimadas')} id={`${idCampo}-${fr.id}-resp832`} type="number" min="0" value={respondForm.estimated_hours} onChange={e => setRespondForm(f => ({ ...f, estimated_hours: e.target.value }))} placeholder="0" />
                          <Input label={traducir('proyectos_ui.semanas_entrega')} id={`${idCampo}-${fr.id}-resp836`} type="number" min="0" max="104" value={respondForm.estimated_delivery_weeks} onChange={e => setRespondForm(f => ({ ...f, estimated_delivery_weeks: e.target.value }))} placeholder="0" />
                        </div>
                        <div className="u-mb-10">
                          <Textarea label={traducir('projects.mensaje_al_cliente')} id={`${idCampo}-${fr.id}-resp841`} rows={3} value={respondForm.pm_response} onChange={e => setRespondForm(f => ({ ...f, pm_response: e.target.value }))} placeholder={traducir('projects.explica_la_estimacion_o_razon_del_rechazo')} />
                        </div>
                        <div className="u-row-center-10">
                          <Select label={traducir('proyectos_ui.col_estado')} placeholder={false} id={`${idCampo}-${fr.id}-resp845`} value={respondForm.status} onChange={e => setRespondForm(f => ({ ...f, status: e.target.value }))}>
                            <option value="estimated">{traducir('proyectos_ui.sol_estimated')}</option>
                            <option value="rejected">{traducir('proyectos_ui.rechazar')}</option>
                            <option value="in_development">{traducir('proyectos_ui.sol_in_development')}</option>
                            <option value="done">{traducir('proyectos_ui.sol_done')}</option>
                          </Select>
                          <div className="u-flex1" />
                          <Button onClick={() => respondFR({ id: fr.id, data: { pm_response: respondForm.pm_response || undefined, estimated_hours: respondForm.estimated_hours !== '' ? Number(respondForm.estimated_hours) : undefined, estimated_cost: respondForm.estimated_cost !== '' ? Number(respondForm.estimated_cost) : undefined, estimated_delivery_weeks: respondForm.estimated_delivery_weeks !== '' ? Number(respondForm.estimated_delivery_weeks) : undefined, status: respondForm.status } })} disabled={respondingFRPending}>
                            {respondingFRPending ? traducir('proyectos_ui.guardando') : traducir('proyectos_ui.guardar_respuesta')}
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{traducir('common.close')}</Button>
        <EnlaceBoton to={`/projects/${project.id}`} icon={<FolderOpen />} variant="secondary">{traducir('proyectos_ui.abrir_ficha')}</EnlaceBoton>
        {puedeEditar(detail) && <Button onClick={() => { onClose(); onEdit(detail) }} icon={<Pencil />}>{traducir('proyectos_ui.editar_proyecto')}</Button>}
      </PieDeModal>
    </Modal>
  )
}
