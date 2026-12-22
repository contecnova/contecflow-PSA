/**
 * Campañas 360: alta, panel, historial y listado.
 * Troceado de PerformanceReviewsPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { nombreDeFichero, etiquetaDeCodigo } from '../../lib/legible'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { type CSSProperties, useState, useEffect, useMemo, useId } from 'react'
import { useQuery, useQueries, useMutation, useQueryClient } from '@tanstack/react-query'
import { performanceApi, usersApi } from '../../services/api'
import { Button, Checkbox, Modal, Pulsable, Select, Spinner, EmptyState, Input, PieDeModal } from '../../components/ui'
import {
  Plus,
  User,
  Users as UsersIcon,
  Crown,
  ArrowUp,
  AlertCircle,
  Target,
  BarChart3,
  Lock,
  X,
  TrendingUp,
  History,
  FileDown,
} from 'lucide-react'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { confirmar } from '../../context/ConfirmContext'
import { SELECTOR_LIST_SIZE } from '../../constants/pagination'
import {
  type Campaign,
  type CampaignDashboard,
  claveDeBloqueo,
  type Cycle,
  type EligiblePool,
  type EligibleUser,
  type History360,
  type HistoryPoint,
  type HistoryQuestion,
  isRatingKind,
  ratingMax,
  ScoreBar,
} from './compartido'

// ── New360CampaignModal: wizard que crea una campaña con todos sus evaluadores
export function New360CampaignModal({ cycle, onClose }: { cycle: Cycle; onClose: () => void }) {
  const { t } = useAppLang()
  const idCampo = useId()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()

  // Estado de la campaña agrupado en un único objeto. Se exponen setters
  // específicos para preservar la legibilidad de los handlers existentes.
  const [campaign, setCampaign] = useState<{
    subjectId: string; selfReview: boolean; managerId: string
    peerIds: string[]; upwardIds: string[]; threshold: number | string
  }>({
    subjectId: '',
    selfReview: true,
    managerId: '',
    peerIds: [],
    upwardIds: [],
    threshold: 3,
  })
  const { subjectId, selfReview, managerId, peerIds, upwardIds, threshold } = campaign
  const setSubjectId  = (v: string) => setCampaign(s => ({ ...s, subjectId: v }))
  const setSelfReview = (v: boolean) => setCampaign(s => ({ ...s, selfReview: v }))
  const setManagerId  = (v: string) => setCampaign(s => ({ ...s, managerId: v }))
  const setPeerIds    = (updater: string[] | ((prev: string[]) => string[])) => setCampaign(s => ({
    ...s, peerIds: typeof updater === 'function' ? updater(s.peerIds) : updater,
  }))
  const setUpwardIds  = (updater: string[] | ((prev: string[]) => string[])) => setCampaign(s => ({
    ...s, upwardIds: typeof updater === 'function' ? updater(s.upwardIds) : updater,
  }))
  const setThreshold  = (v: string) => setCampaign(s => ({ ...s, threshold: v }))

  const { data: users = [] } = useQuery({
    queryKey: ['users-for-360-campaign'],
    // `usersApi.list` ya devuelve el array (todasLasPaginas).
    queryFn: () => usersApi.list({ page_size: SELECTOR_LIST_SIZE }).then(r => r.data),
  })

  // Para cada tipo (excepto self) calculamos elegibilidad cuando hay subject
  const elQueries = useQueries({
    queries: ['manager', 'peer', 'upward'].map(t => ({
      queryKey: ['perf-eligible', cycle.id, subjectId, t],
      queryFn: (): Promise<EligiblePool> => performanceApi.eligibleReviewers(cycle.id, subjectId, t).then(r => r.data),
      enabled: !!subjectId,
    })),
  })
  const [managerData, peerData, upwardData] = elQueries.map(q => q.data)
  const managerOptions: EligibleUser[] = managerData?.users || []
  const peerOptions: EligibleUser[]    = peerData?.users    || []
  const upwardOptions: EligibleUser[]  = upwardData?.users  || []

  // Si hay un único manager elegible, lo preseleccionamos.
  // Omitimos managerId y setManagerId a propósito: managerId solo se usa para
  // evitar pisar una selección manual (la guard `!managerId` ya lo cubre);
  // incluirlo dispararía el efecto cuando el usuario eligiese, y setManagerId
  // es una función creada en cada render que provocaría re-ejecuciones inútiles.
  useEffect(() => {
    if (managerOptions.length === 1 && !managerId) setManagerId(managerOptions[0].id)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- omisión deliberada, ver arriba
  }, [managerOptions])

  // Cuando cambia el subject reseteamos selecciones derivadas
  useEffect(() => {
    setManagerId('')
    setPeerIds([])
    setUpwardIds([])
  }, [subjectId])

  const togglePeer   = (id: string) => setPeerIds  (s => s.includes(id) ? s.filter(x => x !== id) : [...s, id])
  const toggleUpward = (id: string) => setUpwardIds(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id])

  const totalReviewers = (selfReview ? 1 : 0) + (managerId ? 1 : 0) + peerIds.length + upwardIds.length

  const { mutate: create, isPending } = useMutation({
    mutationFn: () => performanceApi.createCampaign(cycle.id, {
      subject_id: subjectId,
      self_review: selfReview,
      manager_reviewer_id: managerId || null,
      peer_reviewer_ids: peerIds,
      upward_reviewer_ids: upwardIds,
      anonymity_threshold: Number(threshold),
      auto_activate: true,
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['perf-campaigns', cycle.id] })
      qc.invalidateQueries({ queryKey: ['perf-cycle-reviews', cycle.id] })
      toast.success(t('pagina_perf.campana_360_creada_con_evaluador_es', { totalReviewers }))
      onClose()
    },
    onError: (e: unknown) => toast.error(extractErr(e, t('pagina_perf.error_al_crear_campana'))),
  })

  const canCreate = !!subjectId && totalReviewers > 0 && !isPending

  return (
    <Modal open onClose={onClose}
      title={<span className="performance-reviews-page-etiqueta-en-linea">
        <Target size={16} /> {traducir('performancereviews.nueva_campana_360')}
      </span>}
      subtitle={t('pagina_perf.ciclo', { name: cycle.name })}>
      <div className="ds-stack perf-pila-separada-grande">
        {/* Subject */}
        <Select label={t('pagina_perf.persona_evaluada')} placeholder={false} id={`${idCampo}-1`} value={subjectId}
            onChange={e => setSubjectId(e.target.value)}>
            <option value="">{t('pagina_perf.selecciona')}</option>
            {users.map(u => <option key={u.id} value={u.id}>{u.full_name}</option>)}
          </Select>

        {!subjectId ? (
          <div className="ds-card--inset perf-tarjeta-centrada">
            <div className="ds-muted">{traducir('performancereviews.selecciona_primero_la_persona_a_evaluar_para')}</div>
          </div>
        ) : (
          <>
            {/* Self */}
            <div className="ds-card--inset perf-tarjeta-fila-centrada">
              <Checkbox id="self-review-cb" className="perf-etiqueta-casilla" checked={!!selfReview} onChange={setSelfReview}
                label={<div className="perf-etiqueta-pregunta">
                  <User size={12} className="perf-icono-alineado" /> {traducir('performancereviews.autoevaluacion')}
                </div>}
                ayuda={traducir('performancereviews.la_propia_persona_se_evalua_recomendado_en')} />
            </div>

            {/* Manager */}
            <div className="ds-field">
              <label id={`${idCampo}-manager-et`} htmlFor={`${idCampo}-manager`} className="ds-field__label">
                <Crown size={12} className="perf-icono-alineado" />{' '}{t('pagina_perf.manager')}
              </label>
              {managerData?.reason_blocked ? (
                <div className="performance-reviews-page-aviso-faltan">
                  <AlertCircle size={12} /> {t(claveDeBloqueo('manager'))}
                </div>
              ) : (
                <Select suelto placeholder={false} id={`${idCampo}-manager`} value={managerId} onChange={e => setManagerId(e.target.value)}>
                  <option value="">{traducir('performancereviews.sin_manager')}</option>
                  {managerOptions.map(u => (
                    <option key={u.id} value={u.id}>{u.full_name}</option>
                  ))}
                </Select>
              )}
            </div>

            {/* Peers */}
            <div className="ds-field">
              <label className="ds-field__label">
                <UsersIcon size={12} className="perf-icono-alineado" />{' '}{t('pagina_perf.pares')}
                <span className="ds-muted perf-etiqueta-secundaria">
                  {t('pagina_perf.pares_seleccionados', { n: peerIds.length, total: peerOptions.length })}
                </span>
              </label>
              {peerData?.reason_blocked ? (
                <div className="performance-reviews-page-aviso-faltan">
                  <AlertCircle size={12} /> {t(claveDeBloqueo('peer'))}
                </div>
              ) : peerOptions.length === 0 ? <EmptyState compacto title={traducir('performancereviews.sin_pares_elegibles')} /> : (
                <div className="ds-row-wrap perf-fila-ajustable">
                  {peerOptions.map(u => {
                    const sel = peerIds.includes(u.id)
                    return (
                      <Pulsable key={u.id} onClick={() => togglePeer(u.id)}
                        className={`perf-boton-estado performance-reviews-page-boton-redondeado performance-reviews-page-opcion${sel ? ' performance-reviews-page-opcion--activa' : ''}`}>
                        {u.full_name}
                        {u.team && <span className="perf-equipo-usuario">· {u.team}</span>}
                      </Pulsable>
                    )
                  })}
                </div>
              )}
            </div>

            {/* Upward */}
            <div className="ds-field">
              <label className="ds-field__label">
                <ArrowUp size={12} className="perf-icono-alineado" />{' '}{t('pagina_perf.reportes_directos_upward')}
                <span className="ds-muted perf-etiqueta-secundaria">
                  ({upwardIds.length}/{upwardOptions.length})
                </span>
              </label>
              {upwardData?.reason_blocked ? (
                <div className="perf-fila-inline-secundaria">
                  <AlertCircle size={12} /> {t(claveDeBloqueo('upward'))}
                </div>
              ) : upwardOptions.length === 0 ? <EmptyState compacto title={traducir('performancereviews.sin_reportes_directos')} /> : (
                <div className="ds-row-wrap perf-fila-ajustable">
                  {upwardOptions.map(u => {
                    const sel = upwardIds.includes(u.id)
                    return (
                      <Pulsable key={u.id} onClick={() => toggleUpward(u.id)}
                        className={`perf-boton-estado performance-reviews-page-boton-redondeado performance-reviews-page-opcion${sel ? ' performance-reviews-page-opcion--activa' : ''}`}>
                        {u.full_name}
                      </Pulsable>
                    )
                  })}
                </div>
              )}
            </div>

            {/* Anonimización */}
            <div className="ds-field">
              <Input label={<><Lock size={12} className="perf-icono-alineado" />{traducir('performancereviews.umbral_de_anonimizacion')}</>} id={`${idCampo}-2`} type="number" min={1} max={20} value={threshold} onChange={e => setThreshold(e.target.value)} />
              <div className="ds-field__hint">
                {traducir('performancereviews.cuando_un_grupo_pares_upward_tenga_menos')}
              </div>
            </div>
          </>
        )}

        <div className="ds-row-between perf-cabecera-centrada">
          <div className="ds-muted u-sm">
            {t('pagina_perf.total')}{' '}<strong className="u-text1">{totalReviewers}</strong>{' '}{t('pagina_perf.evaluador_es')}
          </div>
          <div className="perf-fila-simple">
            <Button variant="secondary" onClick={onClose}>{t('pagina_perf.cancelar')}</Button>
            <Button onClick={() => create()} disabled={!canCreate} loading={isPending}>
              <Target /> {traducir('performancereviews.crear_campana_360')}
            </Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}

// ── Campaign360Dashboard: panel agregado y anonimizado por subject ─────────
export function Campaign360Dashboard({ campaignId, onClose, onOpenHistory }: {
  campaignId: string; onClose: () => void; onOpenHistory?: (id: string, name: string) => void
}) {
  const { t } = useAppLang()
  const traducir = useAppT()
  const toast = useToast()
  const { data, isLoading } = useQuery<CampaignDashboard>({
    queryKey: ['perf-campaign-dashboard', campaignId],
    queryFn: () => performanceApi.campaignDashboard(campaignId).then(r => r.data),
  })

  const downloadPdf = async () => {
    try {
      const res = await performanceApi.campaignDashboardPdf(campaignId)
      const blob = new Blob([res.data], { type: 'application/pdf' })
      const name = data?.campaign?.subject_name?.replace(/\s+/g, '_') || 'subject'
      downloadBlob(blob, `${nombreDeFichero('360', name, new Date().toISOString().slice(0, 10))}.pdf`)
    } catch (e) {
      toast.error(extractErr(e, t('pagina_perf.error_al_descargar_pdf')))
    }
  }

  if (isLoading || !data) {
    return (
      <Modal open onClose={onClose} title={t('pagina_perf.dashboard_360')} size="lg">
        <Spinner />
      </Modal>
    )
  }

  const c = data.campaign
  const groups = data.groups || {}
  const ratingQs = (data.questions || []).filter(q => isRatingKind(q.kind))
  const textQs   = (data.questions || []).filter(q => !isRatingKind(q.kind))

  const GROUP_META = [
    { id: 'self',    label: t('pagina_perf.self'),    Icon: User },
    { id: 'manager', label: t('pagina_perf.manager'), Icon: Crown },
    { id: 'peer',    label: t('pagina_perf.pares'),   Icon: UsersIcon },
    { id: 'upward',  label: t('pagina_perf.upward'),  Icon: ArrowUp },
  ]

  return (
    <Modal open onClose={onClose}
      title={<span className="performance-reviews-page-etiqueta-en-linea">
        <BarChart3 size={16} />{' '}{t('pagina_perf.dashboard_360_2')}{' '}{c.subject_name}
      </span>}
      subtitle={t('pagina_perf.respuestas_umbral', { enviadas: data.total_submitted, total: data.total_assigned, umbral: data.anonymity_threshold })} size="lg">
      <div className="ds-stack perf-pila-separada-grande">
        {/* Resumen por grupo */}
        <div className="ds-grid-cards perf-rejilla-resumen">
          {GROUP_META.map(({ id, label, Icon }) => {
            const g = groups[id] || { count: 0, anonymized: false }
            return (
              <div key={id} className="ds-card--inset perf-tarjeta-centrada">
                <div className="perf-fila-inline-secundaria">
                  <Icon size={11} /> {label}
                </div>
                <div className="perf-valor-resumen">
                  {g.count}
                </div>
                {g.anonymized && (
                  <div className="perf-aviso-minimo">
                    <Lock size={12} />{' '}{t('pagina_perf.anonimizado')}
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {/* Comparación por pregunta tipo rating */}
        {ratingQs.length > 0 && (
          <div className="ds-card--inset perf-stack">
            <div className="ds-eyebrow">{traducir('performancereviews.comparacion_por_pregunta')}</div>
            {ratingQs.map(q => {
              const max = ratingMax(q)
              const cmp = data.comparison?.[q.key] || {}
              const selfVal = cmp.self
              const peersVal = cmp.peers
              const managerVal = cmp.manager
              const upwardVal = cmp.upward
              // Detectar gap self vs others (blind spot / hidden strength)
              const others = [peersVal, managerVal, upwardVal].filter(v => v != null)
              const othersAvg = others.length ? others.reduce((s, v) => s + v, 0) / others.length : null
              let gapBadge = null
              if (selfVal != null && othersAvg != null) {
                const diff = selfVal - othersAvg
                if (Math.abs(diff) >= 1) {
                  gapBadge = diff > 0
                    ? { text: t('pagina_perf.punto_ciego'), color: 'var(--warning)' }
                    : { text: t('pagina_perf.fortaleza_no_percibida'), color: 'var(--success)' }
                }
              }
              return (
                <div key={q.id}>
                  <div className="ds-row-between perf-cabecera-tarjeta">
                    <div className="performance-reviews-page-valor-medio">
                      {q.label}
                    </div>
                    {gapBadge && (
                      <span className="perf-valor-pequeno performance-reviews-page-valor-coloreado" style={{ '--performance-reviews-page-color': gapBadge.color } as CSSProperties}>
                        {gapBadge.text}
                      </span>
                    )}
                  </div>
                  <div className="perf-grid">
                    {GROUP_META.map(({ id, label }) => {
                      const key = id === 'peer' ? 'peers' : id
                      const v = cmp[key]
                      if (v == null) {
                        return (
                          <div key={id} className="ds-row perf-fila-centrada">
                            <span className="perf-etiqueta-ancho-fijo">{label}</span>
                            <span className="ds-muted u-xs">—</span>
                          </div>
                        )
                      }
                      return (
                        <div key={id} className="ds-row perf-fila-centrada">
                          <span className="perf-etiqueta-ancho-fijo">{label}</span>
                          <div className="u-flex1">
                            <ScoreBar value={v} max={max} />
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )
            })}
          </div>
        )}

        {/* Comentarios de texto, agrupados y anonimizados si procede */}
        {textQs.length > 0 && (
          <div className="ds-stack-sm">
            <div className="ds-eyebrow">{t('pagina_perf.comentarios_cualitativos')}</div>
            {textQs.map(q => (
              <div key={q.id} className="ds-card--inset perf-tarjeta-interior-bloque">
                <div className="perf-titulo-seccion">
                  {q.label}
                </div>
                {GROUP_META.map(({ id, label, Icon }) => {
                  const g = groups[id]
                  if (!g) return null
                  const items = g.text_by_question?.[q.key] || []
                  return (
                    <div key={id} className="perf-elemento-con-margen">
                      <div className="ds-row perf-fila-etiqueta-destacada">
                        <Icon size={11} /> {label}
                        {g.anonymized && (
                          <span className="perf-aviso-inline">
                            <Lock size={12} />{' '}{t('pagina_perf.oculto_umbral', { n: g.count, umbral: data.anonymity_threshold })}
                          </span>
                        )}
                      </div>
                      {!g.anonymized && items.length === 0 && <EmptyState compacto title={traducir('performancereviews.sin_respuestas')} />}
                      {!g.anonymized && items.map((it, idx: number) => (
                        <div key={idx} className="perf-respuesta-con-borde">
                          {String(it.text)}
                        </div>
                      ))}
                    </div>
                  )
                })}
              </div>
            ))}
          </div>
        )}

        <div className="perf-fila-entre-extremos">
          <div className="perf-fila-simple">
            {data.can_view_history !== false && (
            <Button variant="secondary"
              onClick={() => onOpenHistory?.(c.subject_id, c.subject_name ?? '')}>
              <TrendingUp /> {traducir('performancereviews.ver_evolucion_historica')}
            </Button>
            )}
            <Button variant="secondary" onClick={downloadPdf}>
              <FileDown />{' '}{t('pagina_perf.descargar_pdf')}
            </Button>
          </div>
          <Button variant="secondary" onClick={onClose}>
            <X />{' '}{t('pagina_perf.cerrar')}
          </Button>
        </div>
      </div>
    </Modal>
  )
}

// ── History360Modal: evolución del subject a lo largo de varios ciclos ────
export function History360Modal({ subjectId, subjectName, onClose }: {
  subjectId?: string; subjectName?: string; onClose: () => void
}) {
  const { t } = useAppLang()
  const traducir = useAppT()
  const { data, isLoading } = useQuery<History360>({
    queryKey: ['perf-360-history', subjectId],
    queryFn: () => performanceApi.history360(subjectId ?? '').then(r => r.data),
  })

  // useMemo (auditoría 2026-08, P1-6): con `?? []` / `|| []` esto creaba un
  // array nuevo en cada render, así que los useMemo/useEffect que lo tienen
  // como dependencia se reejecutaban SIEMPRE — no memoizaban nada.
  const series: HistoryPoint[] = useMemo(() => data?.series || [], [data?.series])
  // Recopilamos todas las question keys que aparecen al menos una vez
  const allQs = useMemo<HistoryQuestion[]>(() => {
    const map = new Map<string, HistoryQuestion>()
    for (const s of series) {
      for (const [k, v] of Object.entries(s.ratings || {})) {
        if (!map.has(k)) map.set(k, { key: k, label: v.label, max: v.scale_max })
      }
    }
    return [...map.values()]
  }, [series])

  return (
    <Modal open onClose={onClose}
      title={<span className="performance-reviews-page-etiqueta-en-linea">
        <TrendingUp size={16} /> {traducir('performancereviews.evolucion_360')} {subjectName || data?.subject_name}
      </span>}
      subtitle={t('pagina_perf.campanas_con_respuestas', { length: series.length })} size="lg">
      {isLoading ? <Spinner /> : series.length === 0 ? (
        <EmptyState icon={<History />}
          title={traducir('performancereviews.sin_historico_aun')}
          description={t('pagina_perf.cuando_se_cierren_campanas_con_respuestas')} />
      ) : (
        <div className="ds-stack perf-pila-separada">
          {/* Cabecera con cycles */}
          <div className="perf-rejilla-resultado performance-reviews-page-rejilla-dinamica" style={{ '--performance-reviews-page-grid-template-columns': `220px repeat(${series.length}, 1fr)` } as CSSProperties}>
            <div className="ds-eyebrow perf-pregunta-sin-sangria">{t('pagina_perf.pregunta_2')}</div>
            {series.map(s => (
              <div key={s.campaign_id} className="perf-columna-centrada">
                <div className="perf-nombre-truncado">
                  {s.cycle_name}
                </div>
                <div className="ds-muted perf-nota-minima">
                  {s.created_at}
                </div>
              </div>
            ))}
          </div>

          {/* Filas: una por pregunta de rating */}
          {allQs.map(q => (
            <div key={q.key} className="perf-rejilla-pregunta performance-reviews-page-rejilla-dinamica" style={{ '--performance-reviews-page-grid-template-columns': `220px repeat(${series.length}, 1fr)` } as CSSProperties}>
              <div className="performance-reviews-page-valor-medio">
                {q.label}
              </div>
              {series.map(s => {
                const r = s.ratings?.[q.key]
                if (!r) {
                  return <div key={s.campaign_id} className="ds-muted perf-nota-centrada"
                   >—</div>
                }
                const others = r.others
                const self   = r.self
                return (
                  <div key={s.campaign_id} className="perf-pila-compacta">
                    {others != null && (
                      <div className="perf-fila-compacta">
                        <span className="perf-etiqueta-minima">{t('pagina_perf.otros')}</span>
                        <div className="u-flex1">
                          <ScoreBar value={others} max={q.max} />
                        </div>
                      </div>
                    )}
                    {self != null && (
                      <div className="perf-fila-compacta">
                        <span className="perf-etiqueta-minima">{t('pagina_perf.autoevaluacion')}</span>
                        <div className="u-flex1">
                          <ScoreBar value={self} max={q.max} />
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          ))}
        </div>
      )}
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>
          <X />{' '}{t('pagina_perf.cerrar')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}

// ── CampaignsList: campañas 360° dentro de un ciclo ───────────────────────
export function CampaignsList({ cycle, isManager, onCreate, onOpenDashboard }: {
  cycle: Cycle; isManager: boolean; onCreate: (cycle: Cycle) => void; onOpenDashboard: (id: string) => void
}) {
  const { t } = useAppLang()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { mutate: cerrar, isPending: cerrando } = useMutation({
    mutationFn: (id: string) => performanceApi.closeCampaign(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['perf-campaigns', cycle.id] }); toast.success(t('pagina_perf.campana_cerrada')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { data: campaigns = [], isLoading } = useQuery<Campaign[]>({
    queryKey: ['perf-campaigns', cycle.id],
    queryFn: () => performanceApi.listCampaigns(cycle.id).then(r => r.data),
  })

  return (
    <div className="ds-card--inset perf-pila-tarjeta-interior">
      <div className="ds-row-between">
        <div className="ds-eyebrow performance-reviews-page-grupo-en-linea">
          <Target size={12} /> {traducir('performancereviews.campanas_360')}{campaigns.length})
        </div>
        {cycle.status !== 'closed' && isManager && (
          <Button size="sm" onClick={() => onCreate(cycle)}>
            <Plus /> {traducir('performancereviews.nueva_campana')}
          </Button>
        )}
      </div>
      {isLoading ? <Spinner /> : campaigns.length === 0 ? <EmptyState compacto title={traducir('performancereviews.sin_campanas_una_campana_agrupa_autoevaluacion_manager')} /> : (
        <div className="ds-stack-sm">
          {campaigns.map(camp => {
            const total = camp.total_reviewers || 0
            const submitted = camp.submitted || 0
            const pct = total ? Math.round((submitted / total) * 100) : 0
            return (
              // Auditoría 2026-08 (P1-6): fila clicable sin vía de teclado.
              <div key={camp.id} className="ds-row-between ds-card ds-card--inset performance-reviews-page-campana-clicable"
                role="button"
                tabIndex={0}
                aria-label={t('pagina_perf.abrir_campana_de', { subject_name: camp.subject_name })}
                onKeyDown={e => {
                  if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onOpenDashboard(camp.id) }
                }}
                onClick={() => onOpenDashboard(camp.id)}>
                <div className="performance-reviews-page-columna-flexible">
                  <div className="performance-reviews-page-valor-fuerte">
                    {camp.subject_name}
                  </div>
                  <div className="ds-muted u-xs">
                    {submitted}/{total}{' '}{t('pagina_perf.respuestas')}{pct}%) · {etiquetaDeCodigo(t, 'estado', camp.status)}
                    {' · '}
                    {Object.entries(camp.by_type || {})
                      .filter(([, n]) => n > 0)
                      .map(([t, n]) => `${t}:${n}`).join(' ')}
                  </div>
                </div>
                <div className="perf-enlace-acento">
                  <BarChart3 size={14} />
                  <span className="perf-etiqueta-panel">{t('pagina_perf.dashboard')}</span>
                  {isManager && camp.status !== 'closed' && (
                    <Button size="sm" variant="secondary" loading={cerrando}
                      onClick={async e => {
                        e.stopPropagation()
                        if (await confirmar({ message: t('pagina_perf.cerrar_campana_msg', { nombre: camp.subject_name ?? '' }) })) cerrar(camp.id)
                      }}>{t('pagina_perf.cerrar_campana')}</Button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
