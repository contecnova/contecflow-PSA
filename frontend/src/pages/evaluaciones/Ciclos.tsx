/**
 * Ciclos de evaluación: tarjeta, alta y panel de KPIs.
 * Troceado de PerformanceReviewsPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { type CSSProperties, useState, useMemo, useId } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { performanceApi } from '../../services/api'
import { Button, IconButton, KpiCard, Modal, Pulsable, Select, Spinner, useErroresDeCampo, Input, PieDeModal, StatusBadge } from '../../components/ui'
import { Pencil, Plus, ChevronRight, ChevronDown, Clock, CheckCircle2, UserPlus, Lock, History, Activity, Bell, AlertTriangle } from 'lucide-react'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate, fmtFijo } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import DateInput from '../../components/ui/DateInput'
import { type Cycle, type CycleKpis, type OrgKpis, type Review, ScoreBar, STATUS_CFG, TYPE_BY_ID } from './compartido'
import { QuestionsEditor } from './EditorDePreguntas'
import { CampaignsList } from './Campanas360'

// ── CycleCard: tarjeta de un ciclo con sus evaluaciones ────────────────────
export function CycleCard({ cycle, isManager, abierto = false, onEditar, onVerEvaluacion, onActivate, onCloseCycle, onAssign, onCreateCampaign, onOpenDashboard }: {
  cycle: Cycle; isManager: boolean
  /** Llega desplegado (desde el panel de RR. HH.). */
  abierto?: boolean
  onEditar: (cycle: Cycle) => void
  onVerEvaluacion: (review: Review, soloLectura: boolean) => void
  onActivate: (id: string) => void; onCloseCycle: (id: string) => void
  onAssign: (cycle: Cycle) => void; onCreateCampaign: (cycle: Cycle) => void; onOpenDashboard: (id: string) => void
}) {
  const { t } = useAppLang()
  const traducir = useAppT()
  const { user } = useAuth()
  const [expanded, setExpanded] = useState(abierto)
  const { data: reviews = [], isLoading } = useQuery<Review[]>({
    queryKey: ['perf-cycle-reviews', cycle.id],
    queryFn: () => performanceApi.cycleReviews(cycle.id).then(r => r.data),
    enabled: expanded && (cycle.status === 'active' || cycle.status === 'closed'),
  })

  const statusCfg = STATUS_CFG[cycle.status as keyof typeof STATUS_CFG] || STATUS_CFG.draft
  const submittedReviews = reviews.filter(r => r.score_overall != null)
  const avgScore = submittedReviews.length > 0
    ? fmtFijo(submittedReviews.reduce((s, r) => s + (r.score_overall || 0), 0) / submittedReviews.length, 1)
    : null

  const ChevronIcon = expanded ? ChevronDown : ChevronRight

  return (
    <div className="ds-card perf-pila-separada">
      <div className="ds-row perf-pila-separada">
        <IconButton onClick={() => setExpanded(s => !s)}
          ariaLabel={expanded ? t('pagina_perf.contraer') : t('pagina_perf.expandir')}
          aria-expanded={expanded}>
          <ChevronIcon size={16} aria-hidden="true" />
        </IconButton>
        <div className="u-flex1-min0">
          <div className="performance-reviews-page-cifra-grande">{cycle.name}</div>
          <div className="ds-row-wrap perf-fila-ajustable-margen">
            <span className={`ds-pill ds-pill--${statusCfg.kind === 'neutral' ? '' : statusCfg.kind}`}>
              {t(statusCfg.label)}
            </span>
            {cycle.start_date && (
              <span className="ds-muted u-xs">
                {fmtDate(cycle.start_date)} – {cycle.end_date ? fmtDate(cycle.end_date) : '?'}
              </span>
            )}
            <span className="ds-muted u-xs">
              {t('pagina_perf.ciclo_resumen', { total: cycle.total_reviews || 0, pendientes: cycle.pending, enviadas: cycle.submitted })}
            </span>
            {avgScore && (
              <span className="perf-texto-acento-destacado">
                {t('pagina_perf.media')}{' '}{avgScore}/5
              </span>
            )}
          </div>
        </div>
        <div className="perf-fila-simple">
          {cycle.status !== 'closed' && isManager && (
            <IconButton variante="caja" ariaLabel={t('pagina_perf.editar_ciclo')} title={t('pagina_perf.editar_ciclo')} onClick={() => onEditar(cycle)}><Pencil /></IconButton>
          )}
          {cycle.status === 'draft' && isManager && (
            <Button size="sm" onClick={() => onActivate(cycle.id)}>
              {t('pagina_perf.activar')}
            </Button>
          )}
          {cycle.status === 'active' && isManager && (
            <>
              <Button size="sm" onClick={() => onAssign(cycle)}>
                <UserPlus />{' '}{t('pagina_perf.asignar')}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => onCloseCycle(cycle.id)}>
                {t('pagina_perf.cerrar_ciclo')}
              </Button>
            </>
          )}
        </div>
      </div>

      {expanded && (
        <div className="ds-stack-sm">
          {/* Plantilla de preguntas (siempre visible cuando expandido) */}
          <QuestionsEditor cycleId={cycle.id} cycleStatus={cycle.status} puedeEditar={isManager} />

          {/* Campañas 360° — solo en ciclos activos o cerrados */}
          {(cycle.status === 'active' || cycle.status === 'closed') && (
            <CampaignsList cycle={cycle} isManager={isManager}
              onCreate={onCreateCampaign}
              onOpenDashboard={onOpenDashboard} />
          )}

          {/* Evaluaciones — solo en ciclos activos/cerrados */}
          {(cycle.status === 'active' || cycle.status === 'closed') && (
            isLoading ? <Spinner /> : reviews.length === 0 ? (
              <div className="ds-card--inset perf-tarjeta-interior-bloque">
                <div className="ds-muted u-sm">
                  {traducir('performancereviews.sin_evaluaciones_aun')} {cycle.status === 'active' && isManager && t('pagina_perf.pulsa_asignar_para_crear_la_primera')}
                  {cycle.status === 'active' && !isManager && t('pagina_perf.rr_hh_asignara_las_evaluaciones_cuando')}
                </div>
              </div>
            ) : (
              <div className="ds-grid-cards perf-rejilla-ciclos">
                {reviews.map(r => {
                  const tipo = TYPE_BY_ID[r.review_type] || TYPE_BY_ID.peer
                  const TypeIcon = tipo.Icon
                  const submitted = r.status === 'submitted'
                  const rellenable = !submitted && cycle.status === 'active' && r.reviewer_id === user?.id
                  return (
                    <Pulsable key={r.id} type="button" className="ds-card--inset perf-tarjeta-interior-bloque perf-evaluacion" onClick={() => onVerEvaluacion(r, !rellenable)}>
                      <div className="ds-row-between perf-cabecera-ciclo">
                        <div className="performance-reviews-page-columna-flexible">
                          <div className="performance-reviews-page-valor-fuerte">
                            {r.reviewee_name}
                          </div>
                          <div className="ds-muted perf-fila-nota">
                            <TypeIcon size={11} /> {t(tipo.label)}
                          </div>
                        </div>
                        <span className={`perf-insignia-envio ${submitted ? 'performance-reviews-page-estado-enviado' : 'performance-reviews-page-estado-pendiente'}`}>
                          {submitted
                            ? <><CheckCircle2 size={12} /> {t('pagina_perf.enviado')}</>
                            : <><Clock size={12} /> {t('pagina_perf.pendiente')}</>}
                        </span>
                      </div>
                      {r.score_overall != null && <ScoreBar value={r.score_overall} />}
                      <div className="ds-muted perf-descripcion-ciclo">
                        {r.reviewer_name ? `${traducir('performancereviews.por')} ${r.reviewer_name}` : t('pagina_perf.evaluacion_anonima')}
                      </div>
                    </Pulsable>
                  )
                })}
              </div>
            )
          )}
        </div>
      )}
    </div>
  )
}

// ── NewCycleModal ──────────────────────────────────────────────────────────
/** Alta de un ciclo y, con `cycle`, corrección de su nombre y fechas. */
export function NewCycleModal({ existingCycles, cycle, onClose }: { existingCycles: Cycle[]; cycle?: Cycle; onClose: () => void }) {
  const { t } = useAppLang()
  const idCampo = useId()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState({
    name: cycle?.name ?? '', start_date: cycle?.start_date ?? '', end_date: cycle?.end_date ?? '',
    template_mode: 'default',  // 'default' | 'clone' | 'empty'
    clone_from: '',
  })

  const cloneable = useMemo(
    () => (existingCycles || []).filter(c => c.id),
    [existingCycles],
  )

  const camposB = useErroresDeCampo()
  const msgB = (k: string) => camposB.de(k) ? <div className="u-field-error">{camposB.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: () => {
      if (cycle) return performanceApi.updateCycle(cycle.id, { name: form.name.trim(), start_date: form.start_date || null, end_date: form.end_date || null })
      const payload = {
        name: form.name,
        start_date: form.start_date || null,
        end_date:   form.end_date   || null,
        seed_default_questions: form.template_mode === 'default',
        clone_questions_from_cycle_id: form.template_mode === 'clone' ? form.clone_from : null,
      }
      return performanceApi.createCycle(payload)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['perf-cycles'] })
      toast.success(t(cycle ? 'pagina_perf.ciclo_guardado' : 'pagina_perf.ciclo_creado'))
      onClose()
    },
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  const canCreate = !!form.name.trim() &&
    (form.template_mode !== 'clone' || !!form.clone_from)

  return (
    <Modal open onClose={onClose} title={cycle ? t('pagina_perf.editar_ciclo') : traducir('performancereviews.nuevo_ciclo_de_evaluacion')}>
      <div className="ds-stack">
        <div className="ds-field">
          <Input label={t('pagina_perf.nombre')} id={`${idCampo}-1`} value={form.name} onChange={e => { camposB.limpiar('name'); setForm(f => ({ ...f, name: e.target.value })) }} placeholder={traducir('performancereviews.ej_evaluacion_q1_2026')} autoFocus />{msgB('name')}
        </div>
        <div className="ui-rejilla-campos">
          <DateInput error={camposB.de('start_date')} label={t('pagina_perf.inicio')} id={`${idCampo}-2`} value={form.start_date}
              onChange={e => { camposB.limpiar('start_date'); setForm(f => ({ ...f, start_date: e.target.value })) }} />
          <DateInput error={camposB.de('end_date')} label={t('pagina_perf.fin')} id={`${idCampo}-3`} value={form.end_date}
              onChange={e => { camposB.limpiar('end_date'); setForm(f => ({ ...f, end_date: e.target.value })) }} />
        </div>
        {!cycle && <div className="ds-field">
          <label className="ds-field__label">{traducir('performancereviews.plantilla_de_preguntas_2')}</label>
          <div className="ds-row-wrap">
            {[
              { id: 'default', label: t('pagina_perf.por_defecto_5_ratings_3_textos') },
              { id: 'clone',   label: t('pagina_perf.clonar_de_otro_ciclo'), disabled: cloneable.length === 0 },
              { id: 'empty',   label: t('pagina_perf.vacia_la_rellenare_yo') },
            ].map(opt => {
              const active = form.template_mode === opt.id
              return (
                <Pulsable key={opt.id}
                  disabled={opt.disabled}
                  onClick={() => setForm(f => ({ ...f, template_mode: opt.id }))}
                  className={`perf-boton-accion performance-reviews-page-boton-redondeado ${opt.disabled ? 'performance-reviews-page-boton-bloqueado' : 'performance-reviews-page-boton-libre'} performance-reviews-page-opcion${active ? ' performance-reviews-page-opcion--activa' : ''}`}>
                  {opt.label}
                </Pulsable>
              )
            })}
          </div>
          {form.template_mode === 'clone' && (
            <div className="perf-bloque-ciclo">
              <Select suelto placeholder={false} value={form.clone_from}
                onChange={e => { camposB.limpiar('clone_from'); setForm(f => ({ ...f, clone_from: e.target.value })) }}>
                <option value="">{t('pagina_perf.selecciona_ciclo_origen')}</option>
                {cloneable.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>{msgB('clone_from')}
            </div>
          )}
        </div>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pagina_perf.cancelar')}</Button>
          <Button onClick={() => mutate()} disabled={isPending || !canCreate} loading={isPending}>
            {cycle ? t('common.save') : <><Plus />{' '}{t('pagina_perf.crear_ciclo')}</>}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── KPIDashboardTab: panel operativo de HR ─────────────────────────────────
export function KPIDashboardTab({ cycles, onVerCiclos, onVerCiclo }: { cycles: Cycle[]; onVerCiclos: (estado: string) => void; onVerCiclo: (id: string) => void }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()

  const { data: kpis, isLoading } = useQuery<OrgKpis>({
    queryKey: ['perf-kpis-org'],
    queryFn: () => performanceApi.orgKpis().then(r => r.data),
  })

  const { mutate: runReminders, isPending: running } = useMutation({
    mutationFn: () => performanceApi.runReminders(),
    onSuccess: res => {
      const d = res.data
      toast.success(
        t('pagina_perf.recordatorios_enviados_omitidos', { reminders_sent: d.reminders_sent, reminders_skipped_dedup: d.reminders_skipped_dedup }),
      )
      qc.invalidateQueries({ queryKey: ['perf-kpis-org'] })
    },
    onError: e => toast.error(extractErr(e, t('pagina_perf.error_al_disparar_recordatorios'))),
  })

  if (isLoading || !kpis) return <Spinner />

  return (
    <div className="ds-stack perf-pila-separada-grande">
      <div className="ds-row-between">
        <div className="ds-eyebrow performance-reviews-page-grupo-en-linea">
          <Activity size={12} />{' '}{t('pagina_perf.panel_operativo')}
        </div>
        <Button size="sm" variant="secondary" icon={<Bell />} onClick={() => runReminders()} loading={running}>
          {t('pagina_perf.disparar_recordatorios_ahora')}
        </Button>
      </div>

      {/* 16-11-2026: KpiCard del kit (antes una tarjeta propia con la etiqueta encima). */}
      <div className="ds-grid-stats">
        <KpiCard icon={<Activity />} label={t('pagina_perf.ciclos_activos')} value={kpis.active_cycles} onClick={() => onVerCiclos('active')} />
        <KpiCard icon={<Lock />} label={t('pagina_perf.ciclos_cerrados')} value={kpis.closed_cycles} onClick={() => onVerCiclos('closed')} />
        <KpiCard icon={<Clock />} label={t('pagina_perf.reviews_pendientes')} value={kpis.pending_reviews_active}
          sub={t('pagina_perf.de_en_ciclos_activos', { total_reviews_active: kpis.total_reviews_active })}
          warning={kpis.pending_reviews_active > 0} />
        <KpiCard icon={<CheckCircle2 />} label={t('pagina_perf.completion_rate_global')} value={`${kpis.global_completion_rate}%`}
          sub={t('pagina_perf.sobre_todos_los_ciclos_activos')}
          warning={kpis.global_completion_rate < 40} />
        <KpiCard icon={<History />} label={t('pagina_perf.tiempo_medio_de_envio')}
          value={kpis.avg_days_to_submit_closed != null ? t('pagina_perf.d', { avg_days_to_submit_closed: kpis.avg_days_to_submit_closed }) : '—'}
          sub={t('pagina_perf.en_ciclos_ya_cerrados')} />
      </div>

      {/* Ciclos atascados */}
      {kpis.stalled_cycles?.length > 0 && (
        <div className="ds-card--inset perf-tarjeta-interior-bloque">
          <div className="ds-row perf-aviso-pendiente">
            <AlertTriangle size={14} />
            {kpis.stalled_cycles.length}{' '}{t('pagina_perf.ciclo_s_atascado_s')}
          </div>
          <div className="ds-stack-sm">
            {kpis.stalled_cycles.map(s => (
              <Pulsable key={s.cycle_id} type="button" onClick={() => onVerCiclo(s.cycle_id)} className="ds-row-between ds-card ds-card--inset perf-evaluacion">
                <div className="performance-reviews-page-columna-flexible">
                  <div className="performance-reviews-page-valor-fuerte">
                    {s.cycle_name}
                  </div>
                  <div className="ds-muted u-xs">
                    {s.completion_rate}{t('pagina_perf.completado')}
                    {s.overdue && t('pagina_perf.vencido')}
                    {s.end_date && t('pagina_perf.cerraba', { end_date: fmtDate(s.end_date) })}
                  </div>
                </div>
              </Pulsable>
            ))}
          </div>
        </div>
      )}

      {/* Drill-down por ciclo */}
      {(cycles?.filter(c => c.status === 'active').length ?? 0) > 0 && (
        <div className="ds-card--inset perf-tarjeta-interior-bloque">
          <div className="ds-eyebrow perf-cabecera-ciclo">{t('pagina_perf.ciclos_activos_en_detalle')}</div>
          <div className="ds-stack-sm">
            {cycles.filter(c => c.status === 'active').map(c => (
              <CycleKpiRow key={c.id} cycle={c} onVer={() => onVerCiclo(c.id)} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function CycleKpiRow({ cycle, onVer }: { cycle: Cycle; onVer: () => void }) {
  const { t } = useAppLang()
  const { data: k, isLoading } = useQuery<CycleKpis>({
    queryKey: ['perf-cycle-kpi', cycle.id],
    queryFn: () => performanceApi.cycleKpis(cycle.id).then(r => r.data),
  })
  if (isLoading || !k) return <Spinner />

  const rate = k.completion_rate
  const color = rate >= 70 ? 'var(--success)' : rate >= 40 ? 'var(--accent)' : 'var(--warning)'

  return (
    <div className="ds-row-between ds-card ds-card--inset">
      <div className="performance-reviews-page-columna-flexible">
        <div className="performance-reviews-page-valor-fuerte">
          <Pulsable type="button" className="ficha-enlace" onClick={onVer}>{k.cycle_name}</Pulsable>
        </div>
        <div className="ds-muted u-xs">
          {t('pagina_perf.enviadas_de', { enviadas: k.submitted, total: k.total_reviews })}
          {k.days_to_close != null && t('pagina_perf.cierra_en_dias', { days_to_close: k.days_to_close })}
          {k.avg_days_to_submit != null && t('pagina_perf.media_d', { avg_days_to_submit: k.avg_days_to_submit })}
        </div>
        {k.top_stalled_reviewers?.length > 0 && (
          <div className="ds-row-wrap perf-elemento-con-margen">
            {k.top_stalled_reviewers.map(s => (
              <StatusBadge caps={false} key={s.user_id}>
                <EnlaceAFicha tipo="persona" id={s.user_id} nombre={s.user_name} /> · {s.pending}
              </StatusBadge>
            ))}
          </div>
        )}
      </div>
      <div className="perf-columna-ancha-fija">
        <ScoreBar value={rate / 20} max={5} />
        <div className="perf-valor-derecha performance-reviews-page-valor-coloreado" style={{ '--performance-reviews-page-color': color } as CSSProperties}>
          {rate}%
        </div>
      </div>
    </div>
  )
}
