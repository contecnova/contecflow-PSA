/**
 * DataGovernancePage — Gobernanza de datos.
 * GDPR/DSR, auditoría de accesos, linaje, clasificación de campos,
 * vistas compartidas, comentarios y bookmarks de dashboards.
 * Antes vivía en /bi tab "govern".
 */
import { etiquetaDeTipo } from '../lib/legible'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtDateTime } from '../utils/helpers'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import { ArrowRight, Check, GitBranch, History, MessageSquare, Plus, RefreshCw, Search, Shield, ShieldCheck } from 'lucide-react'
import { Button, EmptyState, EstadoDeError, KpiCard, SelectorDePeriodo, Select, Input, Textarea, UserSelect } from '../components/ui'
import { usePeriodo } from '../hooks/usePeriodo'
import { CON_HORA, codigoDeErrorDePeriodo } from '../utils/periodo'
import { etiquetaCodigo } from '../i18n/etiquetaCodigo'
import { useAppT } from '../i18n/AppLangContext'
import {
  biCollaborationApi,
  biGovernanceAuditApi,
} from '../services/api'
import type {
  AccesoBi, ComentarioBi, EjecucionDeGobiernoBi, LinajeBi, ListaConCuenta, ResumenDeGobiernoBi, ReglasDeGobiernoBi,
} from '../services/api/tipos-grc'
import BiGdprPanel from '../components/bi/BiGdprPanel'
import BiGovernancePanel from '../components/bi/BiGovernancePanel'
import BiDashboardCollabPanel from '../components/bi/BiDashboardCollabPanel'
import { BLOQUES_DEL_PANEL } from '../components/bi/gobierno/bloques'
import Marcadores from '../components/bi/gobierno/Marcadores'
import SensibilidadDeCampos from '../components/bi/gobierno/SensibilidadDeCampos'
import VistasCompartidas from '../components/bi/gobierno/VistasCompartidas'
import { STALE_LIVE_MS, STALE_NEAR_LIVE_MS, STALE_SHORT_MS } from '../constants/timings'
import { AUDIT_LOG_PAGE_SIZE } from '../constants/pagination'
import './DataGovernancePage.css'

/** Panel de BI al que se atan los comentarios y las vistas compartidas de esta pantalla (04 M10, 23-11-2026: antes la cadena suelta 'executive'). */
const PANEL_BI_COMPARTIDO = 'executive'
/** Días que se apuntan en una vista o marcador (el panel ejecutivo no tiene filtro de periodo). */
const DIAS_DE_LA_VISTA = 30

function SectionHeading({ id, title, description }: { id?: string; title: string; description?: string }) {
  return (
    <div className="dg-section-head">
      <h2 id={id} className="dg-section-title">{title}</h2>
      {description && <p className="dg-section-desc">{description}</p>}
    </div>
  )
}

export default function DataGovernancePage(): JSX.Element {
  const t = useAppT()
  const toast = useToast()
  const navigate = useNavigate()
  const { puede } = useAuth()

  const [commentWidget, setCommentWidget] = useState('kpi_grid')
  const [commentText, setCommentText] = useState('')
  const [govRunTick, setGovRunTick] = useState(0)

  const [govAuditTick, setGovAuditTick] = useState(0)
  const [govAuditUserFilter, setGovAuditUserFilter] = useState('')
  const [newLineageSource, setNewLineageSource] = useState('')
  const [newLineageTarget, setNewLineageTarget] = useState('')
  // Collaboration queries
  const { data: commentsData, refetch: refetchComments } = useQuery<ComentarioBi[]>({
    queryKey: ['data-gov-comments', commentWidget],
    // 23-11-2026 (04 M6): sin `.catch` que escondía el fallo como lista vacía; avisa el onError global.
    queryFn: () => biCollaborationApi.listComments({ dashboard_key: PANEL_BI_COMPARTIDO, widget_id: commentWidget }).then(r => r.data),
    staleTime: STALE_NEAR_LIVE_MS,
  })
  const { data: governance } = useQuery<ResumenDeGobiernoBi | null>({
    queryKey: ['data-gov-overview'],
    queryFn: () => biCollaborationApi.governanceOverview().then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })
  const { refetch: refetchRules } = useQuery<ReglasDeGobiernoBi | null>({
    queryKey: ['data-gov-rules'],
    queryFn: () => biCollaborationApi.governanceRules().then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })
  const { data: governanceRun, refetch: refetchGovRun } = useQuery<EjecucionDeGobiernoBi | null>({
    queryKey: ['data-gov-run', govRunTick],
    queryFn: () => biCollaborationApi.lastGovernanceRun().then(r => r.data?.result ?? null),
    staleTime: STALE_LIVE_MS,
  })

  // Governance audit queries
  // Periodo libre (16-11-2026): antes 30 días fijos (el defecto de la API).
  const periodoAuditoria = usePeriodo({ defecto: '30d', granularidades: CON_HORA, prefijo: 'dgaud' })
  const { data: govAuditData, error: govAuditError, refetch: refetchGovAudit } = useQuery<ListaConCuenta<AccesoBi>>({
    queryKey: ['data-gov-audit', govAuditTick, govAuditUserFilter, periodoAuditoria.params],
    queryFn: () => biGovernanceAuditApi.getAccessHistory(
      govAuditUserFilter.trim()
        ? { ...periodoAuditoria.params, user_id: govAuditUserFilter.trim(), limit: AUDIT_LOG_PAGE_SIZE }
        : { ...periodoAuditoria.params, limit: AUDIT_LOG_PAGE_SIZE }
    ).then(r => r.data), // el error de periodo se pinta abajo; cualquier otro, con EstadoDeError
    staleTime: STALE_NEAR_LIVE_MS,
  })
  const { data: govLineageData, refetch: refetchGovLineage } = useQuery<ListaConCuenta<LinajeBi>>({
    queryKey: ['data-gov-lineage', govAuditTick],
    queryFn: () => biGovernanceAuditApi.listLineage().then(r => r.data),
    staleTime: STALE_NEAR_LIVE_MS,
  })
  // Comentarios y vistas son APIListResponse (llegan como lista); auditoría, linaje,
  // campos y marcadores responden `{items, count}` dentro de `data`.
  const comments = commentsData ?? []
  const govAuditItems = govAuditData?.items ?? []
  const govAuditErrorDePeriodo = codigoDeErrorDePeriodo(govAuditError)
  const govLineageItems = govLineageData?.items ?? []
  const govScheduledActive = governance?.scheduled_reports?.active ?? 0

  // Handlers
  async function handleCreateComment() {
    const trimmed = (commentText || '').trim()
    if (!trimmed) return
    try {
      await biCollaborationApi.createComment({ dashboard_key: PANEL_BI_COMPARTIDO, widget_id: commentWidget, message: trimmed })
      setCommentText('')
      await refetchComments()
    } catch (e) { toast.error(extractErr(e, t('datagovernance.error_guardar'))) }
  }
  async function handleResolveComment(id: string | number) {
    try { await biCollaborationApi.resolveComment(id); await refetchComments() } catch (e) { toast.error(extractErr(e, t('datagovernance.error_guardar'))) }
  }
  async function handleRunGovernance() {
    try { await biCollaborationApi.runGovernanceChecks(); setGovRunTick(x => x + 1); await refetchGovRun(); await refetchRules() } catch (e) { toast.error(extractErr(e, t('datagovernance.error_guardar'))) }
  }
  async function handleAddLineageEdge() {
    const src = newLineageSource.trim()
    const tgt = newLineageTarget.trim()
    if (!src || !tgt) return
    try {
      await biGovernanceAuditApi.trackLineage({ source_table: src, target_table: tgt })
      setNewLineageSource(''); setNewLineageTarget('')
      setGovAuditTick(x => x + 1)
    } catch (e) { toast.error(extractErr(e, t('datagovernance.error_guardar'))) }
  }
  return (
    <PageShell className="dg-page">
      <PageHeader
        icon={<Shield />}
        title={t('nav.data_governance')}
        subtitle={t('datagovernance.subtitulo')}
        showListExport={false}
      />

      <div className="u-stack-20">

        <BiGdprPanel />
        <BiGovernancePanel />

        <section aria-labelledby="dg-auditoria">
          <SectionHeading id="dg-auditoria" title={t('datagovernance.auditoria_y_linaje')} />
          <div className="dg-grid3">

            {/* Audit trail */}
            <div className="ds-card ds-card--plano dg-card">
              <div className="dg-card__head">
                <h3 className="dg-card__title">{t('datagovernance.auditoria_de_accesos')}</h3>
                <div className="u-row-center-6">
                  <UserSelect ariaLabel={t('datagovernance.filtrar_por_user_id')} value={govAuditUserFilter} onChange={id => setGovAuditUserFilter(id)} placeholder={t('datagovernance.filtrar_por_user_id')} />
                  <Button size="sm" variant="secondary" icon={<Search />} onClick={() => setGovAuditTick(x => x + 1)}>{t('datagovernance.filtrar')}</Button>
                </div>
              </div>
              <div className="dg-card__body">
                <SelectorDePeriodo {...periodoAuditoria.selector} sinGranularidad />
                {govAuditErrorDePeriodo
                  ? <EmptyState icon={<History />} title={t(`periodo_err.${govAuditErrorDePeriodo.motivo}`, govAuditErrorDePeriodo.params)} />
                  : govAuditError
                  ? <EstadoDeError error={govAuditError} onReintentar={() => { void refetchGovAudit() }} />
                  : govAuditItems.length === 0
                  ? <EmptyState icon={<History />} title={t('datagovernance.sin_eventos_de_auditoria')} />
                  : <div className="dg-list">
                      {govAuditItems.map((ev, i) => (
                        <div key={i} className="dg-item">
                          <span className="dg-tag dg-c-accent">{etiquetaCodigo(t, 'datagovernance.accion', ev.action || 'view')}</span>
                          <div className="u-flex1-min0">
                            <div className="dg-item__title">{ev.entity_label || etiquetaDeTipo(t, ev.entity_type)}</div>
                            <div className="u-text3-2xs">{ev.user_name || (ev.user_id ? t('legible.persona_no_disponible') : '—')} · {fmtDateTime(ev.timestamp)}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                }
              </div>
            </div>

            {/* Lineage */}
            <div className="ds-card ds-card--plano dg-card">
              <div className="dg-card__head">
                <h3 className="dg-card__title">{t('datagovernance.linaje_de_datos')}</h3>
                <Button size="sm" variant="secondary" icon={<RefreshCw />} onClick={() => refetchGovLineage()}>{t('datagovernance.refrescar')}</Button>
              </div>
              <div className="dg-card__body">
                <div className="dg-form-row">
                  <Input aria-label={t('datagovernance.tabla_origen')} value={newLineageSource} onChange={e => setNewLineageSource(e.target.value)} placeholder={t('datagovernance.tabla_origen')} className="dg-input--grow" inputClassName="dg-input dg-input--xs" />
                  <ArrowRight size={14} className="u-text3" aria-hidden="true" />
                  <Input aria-label={t('datagovernance.tabla_destino')} value={newLineageTarget} onChange={e => setNewLineageTarget(e.target.value)} placeholder={t('datagovernance.tabla_destino')} className="dg-input--grow" inputClassName="dg-input dg-input--xs" />
                  <Button size="sm" variant="secondary" icon={<Plus />} onClick={handleAddLineageEdge}>{t('datagovernance.anadir')}</Button>
                </div>
                {govLineageItems.length === 0
                  ? <EmptyState icon={<GitBranch />} title={t('datagovernance.sin_edges_de_linaje')} />
                  : <div className="dg-list">
                      {govLineageItems.map((edge, i) => (
                        <div key={i} className="dg-item dg-item--gap6">
                          <span className="dg-lineage-cell">{edge.source_table || '—'}</span>
                          <ArrowRight size={14} className="u-text3" aria-label={t('datagovernance.hacia')} />
                          <span className="dg-lineage-cell dg-lineage-cell--target">{edge.target_table || '—'}</span>
                        </div>
                      ))}
                    </div>
                }
              </div>
            </div>

            <SensibilidadDeCampos />
          </div>
        </section>

        <SectionHeading title={t('datagovernance.compartir_y_colaborar')} description={t('datagovernance.compartir_y_colaborar_desc')} />

        <BiDashboardCollabPanel />

        <div className="dg-grid2">

          <VistasCompartidas panel={PANEL_BI_COMPARTIDO} dias={DIAS_DE_LA_VISTA} bloque={commentWidget} />

          {/* Comments */}
          <div className="ds-card ds-card--plano dg-card">
            <div className="dg-card__head">
              <h3 className="dg-card__title">{t('datagovernance.comentarios_de_widgets')}</h3>
            </div>
            <div className="dg-card__body dg-card__body--gap10">
              <Select suelto placeholder={false} aria-label={t('datagovernance.widget')} value={commentWidget} onChange={e => setCommentWidget(e.target.value)} className="dg-input">
                {Object.entries(BLOQUES_DEL_PANEL).map(([b, clave]) => <option key={b} value={b}>{t(clave)}</option>)}
              </Select>
              <Textarea aria-label={t('datagovernance.anade_un_comentario_para_este_widget')} value={commentText} onChange={e => setCommentText(e.target.value)} rows={3} placeholder={t('datagovernance.anade_un_comentario_para_este_widget')} inputClassName="dg-input" />
              <div><Button size="sm" icon={<MessageSquare />} onClick={handleCreateComment}>{t('datagovernance.guardar_comentario')}</Button></div>
              <div className="dg-comments">
                {comments.length === 0
                  ? <EmptyState icon={<MessageSquare />} title={t('datagovernance.sin_comentarios_para_este_widget')} />
                  : comments.map(c => (
                      <div key={c.id} className="dg-comment">
                        <div className="u-flex1-min0">
                          <div className="dg-comment__msg">{c.message}</div>
                          <div className="dg-comment__meta">{c.author_name || '—'} · {c.created_at ? fmtDateTime(c.created_at) : ''}</div>
                        </div>
                        {!c.resolved && (
                          <Button size="sm" variant="ghost" icon={<Check />} onClick={() => handleResolveComment(c.id)}>
                            {t('datagovernance.resolver')}
                          </Button>
                        )}
                      </div>
                    ))
                }
              </div>
            </div>
          </div>
        </div>

        <Marcadores panel={PANEL_BI_COMPARTIDO} dias={DIAS_DE_LA_VISTA} bloque={commentWidget} />

        {/* Governance overview */}
        {governance && (
          <div className="ds-card ds-card--plano dg-card">
            <div className="dg-card__head">
              <h3 className="dg-card__title">{t('datagovernance.resumen_de_gobernanza')}</h3>
              <Button size="sm" variant="secondary" icon={<ShieldCheck />} onClick={handleRunGovernance}>{t('datagovernance.ejecutar_checks')}</Button>
            </div>
            <div className="ds-grid-stats dg-kpis">
              <KpiCard label={t('datagovernance.kpi_reports_programados')} value={govScheduledActive}
                {...(puede('informes.programar') ? { ariaLabel: t('datagovernance.kpi_reports_programados'), onClick: () => navigate('/reports?modo=scheduled') } : {})} />
              {/* Revisión 2026-11: estas dos cifras leían campos que no existen y daban 0 siempre. */}
              <KpiCard label={t('datagovernance.kpi_hallazgos')} value={governanceRun ? (governanceRun.finding_count ?? 0) : '—'}
                warning={(governanceRun?.finding_count ?? 0) > 0} />
              <KpiCard label={t('datagovernance.kpi_ultima_comprobacion')} value={governanceRun?.timestamp ? fmtDateTime(governanceRun.timestamp) : '—'} />
            </div>
            {governanceRun && (
              <div className="dg-findings">
                {(governanceRun.findings ?? []).length === 0
                  ? t('datagovernance.sin_hallazgos')
                  : (governanceRun.findings ?? []).map((f, i) => (
                    <div key={i} className={f.severity === 'critical' ? 'dg-finding dg-finding--critical' : 'dg-finding'}>• {f.message}</div>
                  ))}
              </div>
            )}
          </div>
        )}
      </div>
    </PageShell>
  )
}
