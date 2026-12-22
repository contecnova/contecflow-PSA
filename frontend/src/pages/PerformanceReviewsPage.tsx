/**
 * PerformanceReviewsPage — Evaluaciones de rendimiento 360°
 *
 * Flujo completo:
 *   1) HR/Admin crea un ciclo (Q1 2025, Annual…) → status `draft`
 *      ↳ El ciclo nace con una plantilla de preguntas por defecto (5 ratings + 3 textos)
 *      ↳ HR/Admin puede personalizar la plantilla mientras el ciclo siga en borrador
 *   2) HR/Admin activa el ciclo                  → status `active`
 *   3) HR/Admin asigna evaluaciones (quién evalúa a quién)
 *      ↳ Al elegir un tipo (manager/par/upward) la UI restringe el evaluador
 *        al pool elegible según organigrama (manager_id) y equipo/departamento.
 *      ↳ Si un tipo no aplica para esa persona se deshabilita con explicación.
 *   4) Cada evaluador rellena su evaluación según las preguntas de la plantilla
 *   5) Evaluador envía → status `submitted`
 *   6) HR/Admin cierra el ciclo                  → status `closed` (read-only)
 */
import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { performanceApi } from '../services/api'
import { Button, Chip, Spinner, EmptyState, Page, Tabs } from '../components/ui'
import { Star, Plus, Clock, CheckCircle2, ListChecks, TrendingUp, Activity, Map as MapIcon } from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import { type Cycle, type Review, TYPE_BY_ID } from './evaluaciones/compartido'
import { CycleCard, KPIDashboardTab, NewCycleModal } from './evaluaciones/Ciclos'
import { DevPlansTab } from './evaluaciones/PlanesDeDesarrollo'
import { AssignReviewModal, ReviewForm } from './evaluaciones/FormularioEvaluacion'
import { Campaign360Dashboard, History360Modal, New360CampaignModal } from './evaluaciones/Campanas360'
import './PerformanceReviewsPage.css'

// ── Page ───────────────────────────────────────────────────────────────────
export default function PerformanceReviewsPage() {
  const traducir = useAppT()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { user, puede } = useAuth()
  const isManager = puede('evaluaciones.gestionar')

  const [tab, setTab] = useState(isManager ? 'cycles' : 'pending')

  // Estado de modales agrupado. Cada propiedad es independiente y se asigna
  // mediante helpers locales para mantener una API similar a setState.
  const [modals, setModals] = useState<{
    showNewCycle: boolean
    editingReview: Review | null
    soloLectura: boolean
    editandoCiclo: Cycle | null
    assigningCycle: Cycle | null
    campaigningCycle: Cycle | null
    openDashboardId: string | null
    historySubject: { id?: string; name?: string } | null
  }>({
    showNewCycle:     false,
    editingReview:    null,
    soloLectura:      false,
    editandoCiclo:    null,
    assigningCycle:   null,
    campaigningCycle: null,
    openDashboardId:  null,
    historySubject:   null,  // {id, name}
  })
  const setModal = (key: string, value: unknown) => setModals(m => ({ ...m, [key]: value }))
  const setShowNewCycle     = (v: boolean) => setModal('showNewCycle', v)
  const setEditingReview    = (v: Review | null, soloLectura = false) => setModals(m => ({ ...m, editingReview: v, soloLectura }))
  const setEditandoCiclo    = (v: Cycle | null) => setModal('editandoCiclo', v)
  const setAssigningCycle   = (v: Cycle | null) => setModal('assigningCycle', v)
  const setCampaigningCycle = (v: Cycle | null) => setModal('campaigningCycle', v)
  const setOpenDashboardId  = (v: string | null) => setModal('openDashboardId', v)
  const setHistorySubject   = (v: { id?: string; name?: string } | null) => setModal('historySubject', v)
  const {
    showNewCycle, editingReview, soloLectura, editandoCiclo, assigningCycle,
    campaigningCycle, openDashboardId, historySubject,
  } = modals

  const { data: cycles = [], isLoading: loadingCycles } = useQuery<Cycle[]>({
    queryKey: ['perf-cycles'],
    queryFn: () => performanceApi.cycles().then(r => r.data),
  })
  const { data: myReviews = [], isLoading: loadingMine } = useQuery<Review[]>({
    queryKey: ['perf-my-reviews'],
    queryFn: () => performanceApi.myReviews().then(r => r.data),
  })

  // Desde el panel de RR. HH.: los ciclos de un estado, o uno desplegado.
  const [filtro, setFiltro] = useState<{ estado?: string; id?: string }>({})
  const irACiclos = (f: typeof filtro) => { setFiltro(f); setTab('cycles') }
  const vistos = cycles.filter(c => (!filtro.estado || c.status === filtro.estado) && (!filtro.id || c.id === filtro.id))

  const { mutate: activate } = useMutation({
    mutationFn: (id: string) => performanceApi.activateCycle(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['perf-cycles'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: closeCycle } = useMutation({
    mutationFn: (id: string) => performanceApi.closeCycle(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['perf-cycles'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  // 16-11-2026: título = el del menú ("Evaluaciones de desempeño"); pestañas
  // con Tabs del kit (antes un control segmentado relleno propio); vacíos con
  // EmptyState e icono de 28 px como el resto; KPIs del panel con KpiCard.
  return (
    <Page
      icon={<Star size={18} />}
      title={t('nav.performance_reviews')}
      subtitle={t('performance.subtitle') || t('pagina_perf.ciclos_de_evaluacion_360_autoevaluacion_par')}
      rightActions={
        tab === 'cycles' && isManager && (
          <Button icon={<Plus />} onClick={() => setShowNewCycle(true)}>
            {traducir('performancereviews.nuevo_ciclo')}
          </Button>
        )
      }
    >
      <Tabs
        ariaLabel={t('nav.performance_reviews')}
        active={tab}
        onChange={setTab}
        items={[
          { id: 'cycles',  label: t('pagina_perf.ciclos'), icon: <ListChecks size={14} /> },
          { id: 'pending', label: t('pagina_perf.mis_evaluaciones'), icon: <Clock size={14} />, count: myReviews.length || undefined },
          { id: 'plans',   label: t('pagina_perf.mi_plan'), icon: <MapIcon size={14} /> },
          ...(isManager ? [{ id: 'kpis', label: t('pagina_perf.panel_hr'), icon: <Activity size={14} /> }] : []),
        ]}
      />

      {/* Panel KPIs (solo admin/HR) */}
      {tab === 'kpis' && isManager && <KPIDashboardTab cycles={cycles} onVerCiclos={estado => irACiclos({ estado })} onVerCiclo={id => irACiclos({ id })} />}

      {/* Plan de desarrollo (todos los usuarios ven el suyo) */}
      {tab === 'plans' && user && (
        <DevPlansTab subjectId={user.id} subjectName={user.full_name || t('pagina_perf.mi_plan')} />
      )}

      {/* Ciclos */}
      {tab === 'cycles' && (
        loadingCycles ? <Spinner /> : cycles.length === 0 ? (
          <EmptyState icon={<Star />}
            title={traducir('performancereviews.sin_ciclos_de_evaluacion')}
            description={isManager
              ? t('pagina_perf.crea_el_primer_ciclo_para_iniciar')
              : t('pagina_perf.cuando_rr_hh_inicie_un_ciclo')} />
        ) : (
          <div data-export-table="performance-cycles-list" className="ds-stack">
            {(filtro.estado || filtro.id) && (
              <div><Chip alternable={false} onClick={() => setFiltro({})}>{t('pagina_perf.ver_todos_los_ciclos')}</Chip></div>
            )}
            {vistos.length === 0 && <EmptyState compacto title={traducir('performancereviews.sin_ciclos_de_evaluacion')} />}
            {vistos.map(c => (
              <CycleCard key={`${c.id}-${filtro.id ?? ''}`} cycle={c} isManager={isManager} abierto={filtro.id === c.id}
                onEditar={setEditandoCiclo}
                onVerEvaluacion={setEditingReview}
                onActivate={activate}
                onCloseCycle={closeCycle}
                onAssign={setAssigningCycle}
                onCreateCampaign={setCampaigningCycle}
                onOpenDashboard={setOpenDashboardId}
              />
            ))}
          </div>
        )
      )}

      {/* Mis evaluaciones pendientes */}
      {tab === 'pending' && (
        <>
          {/* Acceso a mi evolución 360° (siempre visible en la pestaña) */}
          <div className="ds-card--inset perf-tarjeta-resumen-fila">
            <div>
              <div className="performance-reviews-page-valor-fuerte">
                {traducir('performancereviews.mi_evolucion_360')}
              </div>
              <div className="ds-muted u-xs">
                {traducir('performancereviews.compara_tus_puntuaciones_others_vs_self_a')}
              </div>
            </div>
            <Button variant="secondary" size="sm"
              onClick={() => setHistorySubject({ id: user?.id, name: user?.full_name ?? undefined })}>
              <TrendingUp /> {traducir('performancereviews.ver_evolucion')}
            </Button>
          </div>

          {loadingMine ? <Spinner /> : myReviews.length === 0 ? (
            <EmptyState icon={<CheckCircle2 />}
              title={traducir('performancereviews.sin_evaluaciones_pendientes')}
              description={t('pagina_perf.cuando_alguien_te_asigne_una_evaluacion')} />
          ) : (
          <div data-export-table="performance-pending-list" className="ds-stack-sm">
            {myReviews.map(r => {
              const tipo = TYPE_BY_ID[r.review_type] || TYPE_BY_ID.peer
              const TypeIcon = tipo.Icon
              return (
                <div key={r.id} className="ds-card ds-card--compacto perf-tarjeta-plan-fila">
                  <div className="perf-icono-cuadrado">
                    <TypeIcon size={16} />
                  </div>
                  <div className="u-flex1-min0">
                    <div className="perf-titulo-plan">
                      {t('pagina_perf.evaluar_a')} {r.reviewee_name}
                    </div>
                    <div className="ds-muted">{t(tipo.label)} · {t(tipo.help)}</div>
                  </div>
                  <Button size="sm" onClick={() => setEditingReview(r)}>{traducir('performancereviews.rellenar_evaluacion')}</Button>
                </div>
              )
            })}
          </div>
          )}
        </>
      )}

      {showNewCycle && <NewCycleModal existingCycles={cycles} onClose={() => setShowNewCycle(false)} />}
      {editandoCiclo && <NewCycleModal existingCycles={cycles} cycle={editandoCiclo} onClose={() => setEditandoCiclo(null)} />}
      {editingReview && <ReviewForm review={editingReview} soloLectura={soloLectura} onClose={() => setEditingReview(null)} />}
      {assigningCycle && <AssignReviewModal cycle={assigningCycle} onClose={() => setAssigningCycle(null)} />}
      {campaigningCycle && (
        <New360CampaignModal cycle={campaigningCycle}
          onClose={() => setCampaigningCycle(null)} />
      )}
      {openDashboardId && (
        <Campaign360Dashboard campaignId={openDashboardId}
          onClose={() => setOpenDashboardId(null)}
          onOpenHistory={(id, name) => setHistorySubject({ id, name })} />
      )}
      {historySubject && (
        <History360Modal subjectId={historySubject.id}
          subjectName={historySubject.name}
          onClose={() => setHistorySubject(null)} />
      )}
    </Page>
  )
}
