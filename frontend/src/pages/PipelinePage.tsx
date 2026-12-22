/**
 * PipelinePage — embudo comercial (oportunidades por etapa).
 *
 * 16-11-2026: título = el del menú; "Nueva oportunidad" en la cabecera (antes
 * dentro de la tarjeta de filtros); KPIs con KpiCard (antes etiqueta encima de
 * la cifra) y "Win rate" traducido; vacíos y error con EmptyState e icono
 * lucide; columnas y botones de icono con Card/IconButton del kit; etapa y
 * propuesta con StatusBadge; fechas de la propuesta con fmtDateTime (antes
 * ISO); campos con ds-input.
 */
import { useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import {
  AlertTriangle, Megaphone, Plus, Trash2, FileText, Briefcase, Wallet, Scale, Trophy, RotateCcw, Ban,
} from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Button, Card, DataTable, EmptyState, IconButton, Input, KpiCard, Modal, PieDeModal, Pulsable, Select, Spinner, useErroresDeCampo, ViewToggle } from '../components/ui'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import CamposDeOportunidad, { cuerpoDe, emptyForm } from '../components/pipeline/CamposDeOportunidad'
import FichaDeOportunidad from '../components/pipeline/FichaDeOportunidad'
import InsigniaDePropuesta from '../components/pipeline/InsigniaDePropuesta'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { useCreateOpportunity, useDeleteOpportunity, usePipeline, useUpdateOpportunity } from '../hooks/usePipeline'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtCurrency, fmtDate, fmtPct } from '../utils/helpers'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import type { Oportunidad } from '../services/api/tipos-personas'
import { openConfirmGlobal } from '../context/ConfirmContext'
import StatusBadge from '../components/ui/StatusBadge'
import {
  ETAPAS_PIPELINE, FILTROS_ESTADO, cumpleFiltroEstado, resumirPipeline,
} from '../constants/pipelineStages'
import type { FiltroEstadoPipeline } from '../constants/pipelineStages'
import './PipelinePage.css'

// 23-11-2026 (auditoría 04b M9): etapas y regla de totales en constants/pipelineStages.
const STAGES = ETAPAS_PIPELINE

/** `serialize_opportunity` (app/services/pipeline_service.py). */
type Opp = Oportunidad

const STAGE_TRANSLATION_KEYS: Record<string, string> = {
  lead: 'pipeline.stage_lead',
  qualification: 'pipeline.stage_qualified',
  proposal: 'pipeline.stage_proposal',
  negotiation: 'pipeline.stage_negotiation',
  won: 'pipeline.stage_won',
  lost: 'pipeline.stage_lost',
  cancelled: 'common.cancel',
}

const STAGE_COLORS: Record<string, string> = {
  lead: 'var(--accent)',
  qualification: 'var(--sky-blue)',
  proposal: 'var(--warning)',
  negotiation: 'var(--orange)',
  won: 'var(--success)',
  lost: 'var(--danger)',
  cancelled: 'var(--text-3)',
}

const STAGE_TRANSITIONS: Record<string, string[]> = {
  lead: ['qualification', 'proposal', 'lost', 'cancelled'],
  qualification: ['lead', 'proposal', 'lost', 'cancelled'],
  proposal: ['qualification', 'negotiation', 'lost', 'cancelled'],
  negotiation: ['proposal', 'won', 'lost', 'cancelled'],
  won: [],
  lost: ['lead'],
  cancelled: [],
}

export default function PipelinePage() {
  const t = useAppT()
  // Las oportunidades no tienen moneda propia: importes en la de la empresa.
  const monedaEmpresa = useFormatoMoneda().moneda
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [ownerFilter, setOwnerFilter] = useState('')
  // Auditoría 04b M9: filtro por estado (abiertas / ganadas / perdidas / canceladas / todas).
  const [filtroEstado, setFiltroEstado] = useState<FiltroEstadoPipeline>('all')
  // 23-11-2026 (M9 del 04b): tablero por etapas y lista ordenable (importe, probabilidad, cierre).
  const [vista, setVista] = useState<'kanban' | 'list'>(() => {
    try { return localStorage.getItem('pipeline_vista') === 'list' ? 'list' : 'kanban' } catch { return 'kanban' }
  })
  const cambiarVista = (v: string) => {
    const nueva = v === 'list' ? 'list' : 'kanban'
    setVista(nueva)
    try { localStorage.setItem('pipeline_vista', nueva) } catch { /* accesorio: preferencia de vista */ }
  }
  const [crear, abrirAlta, cerrarAlta] = useFichaEnUrl('create')
  const showCreate = !!crear
  const [form, setForm] = useState(() => emptyForm())
  const [idAbierto, abrirFicha, cerrarFicha] = useFichaEnUrl()

  const { data: rawData, isLoading, isError, error, refetch, isFetching } = usePipeline()
  // useMemo (auditoría 2026-08, P1-6): con `?? []` / `|| []` esto creaba un
  // array nuevo en cada render, así que los useMemo/useEffect que lo tienen
  // como dependencia se reejecutaban SIEMPRE — no memoizaban nada.
  const data: Opp[] = useMemo(() => rawData ?? [], [rawData])
  const createOpportunity = useCreateOpportunity()
  const updateOpportunity = useUpdateOpportunity()
  const deleteOpportunity = useDeleteOpportunity()
  const camposNueva = useErroresDeCampo()

  const stageLabels = useMemo<Record<string, string>>(() => ({
    lead: t(STAGE_TRANSLATION_KEYS.lead),
    qualification: t(STAGE_TRANSLATION_KEYS.qualification),
    proposal: t(STAGE_TRANSLATION_KEYS.proposal),
    negotiation: t(STAGE_TRANSLATION_KEYS.negotiation),
    won: t(STAGE_TRANSLATION_KEYS.won),
    lost: t(STAGE_TRANSLATION_KEYS.lost),
    cancelled: t('pagina_pipe.cancelada'),
  }), [t])

  const owners = useMemo(() => {
    const seen = new Map<string, string>()
    data.forEach((opportunity) => {
      if (opportunity.owner_id && !seen.has(opportunity.owner_id)) {
        seen.set(opportunity.owner_id, opportunity.owner_name || t('pagina_pipe.sin_asignar'))
      }
    })
    return Array.from(seen.entries()).map(([value, label]) => ({ value, label }))
  }, [data, t])

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase()
    return data.filter((opportunity) => {
      if (ownerFilter && opportunity.owner_id !== ownerFilter) return false
      if (!needle) return true
      return [
        opportunity.name,
        opportunity.client_name,
        opportunity.code,
        opportunity.owner_name,
      ].filter(Boolean).some((value) => String(value).toLowerCase().includes(needle))
    })
  }, [data, ownerFilter, search])

  // El filtro de estado decide qué se ve (tablero y lista); los KPIs se
  // calculan sobre búsqueda + responsable, para que no se vacíen al filtrar.
  const visibles = useMemo(
    () => filtered.filter((opportunity) => cumpleFiltroEstado(opportunity.stage, filtroEstado)),
    [filtered, filtroEstado],
  )
  const columnas = useMemo(() => STAGES.filter((stage) => cumpleFiltroEstado(stage, filtroEstado)), [filtroEstado])

  const grouped = useMemo(() => {
    const buckets: Record<string, Opp[]> = Object.fromEntries(STAGES.map((stage) => [stage, [] as Opp[]]))
    visibles.forEach((opportunity) => {
      const stage = opportunity.stage && STAGES.includes(opportunity.stage) ? opportunity.stage : 'lead'
      buckets[stage].push(opportunity)
    })
    return buckets
  }, [visibles])

  // Auditoría 04b M9: pipeline y ponderado solo de abiertas; tasa de éxito =
  // ganadas / (ganadas + perdidas); canceladas («sin decisión») aparte.
  const summary = useMemo(() => resumirPipeline(filtered), [filtered])

  const opcionesEstado = useMemo(() => {
    const etiquetas: Record<FiltroEstadoPipeline, string> = {
      all: t('pagina_pipe.estado_todas'),
      open: t('pagina_pipe.estado_abiertas'),
      won: t('pagina_pipe.estado_ganadas'),
      lost: t('pagina_pipe.estado_perdidas'),
      cancelled: t('pagina_pipe.estado_canceladas'),
    }
    return FILTROS_ESTADO.map((value) => ({ value, label: etiquetas[value] }))
  }, [t])

  // La lista trae todas las oportunidades: la ficha sale de ella y se refresca con ella.
  const detailOppFresh = idAbierto ? data.find(o => o.id === idAbierto) : undefined

  async function handleCreate(event: { preventDefault: () => void }) {
    event.preventDefault()
    if (!form.name.trim() || !form.client_name.trim()) {
      toast.error(t('pagina_pipe.nombre_y_cliente_son_obligatorios'))
      return
    }

    camposNueva.limpiar()
    try {
      await createOpportunity.mutateAsync({ ...cuerpoDe(form), stage: form.stage })
      toast.success(t('pagina_pipe.oportunidad_creada'))
      setForm(emptyForm())
      cerrarAlta()
    } catch (mutationError) {
      if (!camposNueva.recoger(mutationError)) toast.error(extractErr(mutationError, t('pagina_pipe.no_se_pudo_crear_la_oportunidad')))
    }
  }

  async function handleStageChange(opportunity: Opp, nextStage: string, selectElement: HTMLSelectElement | null) {
    if (!nextStage || nextStage === opportunity.stage) return
    try {
      await updateOpportunity.mutateAsync({ id: opportunity.id, data: { stage: nextStage } })
      toast.success(t('pagina_pipe.etapa_actualizada_a', { v1: stageLabels[nextStage] || nextStage }))
    } catch (mutationError) {
      if (selectElement) selectElement.value = opportunity.stage || ''
      toast.error(extractErr(mutationError, t('pagina_pipe.no_se_pudo_actualizar_la_etapa')))
    }
  }

  function handleDelete(opportunity: Opp) {
    openConfirmGlobal({
      message: t('pagina_pipe.eliminar_la_oportunidad_esta_accion_no', { name: opportunity.name }),
      danger: true,
      onConfirm: async () => {
        try {
          await deleteOpportunity.mutateAsync(opportunity.id)
          toast.success(t('pagina_pipe.oportunidad_eliminada'))
        } catch (mutationError) {
          toast.error(extractErr(mutationError, t('pagina_pipe.no_se_pudo_eliminar_la_oportunidad')))
        }
      },
    })
  }

  return (
    <PageShell>
      <PageHeader
        icon={<Megaphone />}
        title={t('nav.pipeline')}
        subtitle={t('pipeline.subtitle')}
        showListExport={visibles.length > 0}
        exportTargetSelector='[data-export-table="pipeline-list"]'
        exportFilePrefix='pipeline'
        actions={<Button onClick={() => abrirAlta('1')} icon={<Plus />}>{t('pipeline.new_opportunity')}</Button>}
      />

      <div className="u-stack-16">
      <div className="ds-grid-stats">
        <KpiCard icon={<Wallet />} label={t('pipeline.total_pipeline')} value={fmtCurrency(summary.openValue, monedaEmpresa)} sub={t('pagina_pipe.valor_abierto_sub')} onClick={() => setFiltroEstado('open')} />
        <KpiCard icon={<Scale />} label={t('pipeline.weighted_value')} value={fmtCurrency(summary.weightedValue, monedaEmpresa)} />
        <KpiCard icon={<Briefcase />} label={t('pagina_pipe.oportunidades_abiertas')} value={summary.openCount} sub={t('pagina_pipe.totales', { length: filtered.length })} onClick={() => setFiltroEstado('open')} />
        <div className="pipe-kpi-ayuda" title={t('pagina_pipe.win_rate_ayuda')}>
          <KpiCard icon={<Trophy />} label={t('pagina_pipe.win_rate')} value={fmtPct(summary.winRate)}
            sub={t('pagina_pipe.win_rate_sub', { won: summary.wonCount, lost: summary.lostCount })} onClick={() => setFiltroEstado('won')} />
        </div>
        <KpiCard icon={<Ban />} label={t('pagina_pipe.sin_decision')} value={fmtCurrency(summary.cancelledValue, monedaEmpresa)}
          sub={t('pagina_pipe.sin_decision_sub', { n: summary.cancelledCount })} onClick={() => setFiltroEstado('cancelled')} />
      </div>

      <Card>
        <div className="pipe-filtros">
          <Input
            label={t('pagina_pipe.buscar')}
            value={search}
            onChange={(event: { target: { value: string } }) => setSearch(event.target.value)}
            placeholder={t('pipeline.nombre_cliente_codigo_o_responsable')}
            className="pipe-filtros__buscar"
          />
          <Select
            label={t('pagina_pipe.responsable')}
            value={ownerFilter}
            onChange={(event: { target: { value: string } }) => setOwnerFilter(event.target.value)}
            options={owners}
            className="pipe-filtros__responsable"
          />
          <Select
            label={t('pagina_pipe.filtro_estado')}
            value={filtroEstado}
            onChange={(event: { target: { value: string } }) => setFiltroEstado(event.target.value as FiltroEstadoPipeline)}
            options={opcionesEstado}
            placeholder={false}
            className="pipe-filtros__responsable"
          />
          <Button variant="secondary" icon={<RotateCcw />} onClick={() => { setSearch(''); setOwnerFilter(''); setFiltroEstado('all') }}>
            {t('pagina_pipe.limpiar')}
          </Button>
          <ViewToggle view={vista} onChange={cambiarVista} views={['kanban', 'list']} />
        </div>
      </Card>

      {isLoading ? <Spinner size={28} /> : null}

      {isError ? (
        <Card>
          <EmptyState icon={<AlertTriangle />} title={t('pipeline.no_se_pudo_cargar_el_pipeline')}
            description={extractErr(error, t('pagina_pipe.error_inesperado'))}
            action={<Button variant="secondary" icon={<RotateCcw />} onClick={() => refetch()} loading={isFetching}>{t('pagina_pipe.reintentar')}</Button>} />
        </Card>
      ) : null}

      {!isLoading && !isError && visibles.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Megaphone />}
            title={t('pipeline.no_hay_oportunidades_visibles')}
            description={data.length === 0 ? t('pagina_pipe.crea_la_primera_oportunidad_para_empezar') : t('pagina_pipe.ajusta_los_filtros_o_crea_una')}
            action={<Button icon={<Plus />} onClick={() => abrirAlta('1')}>{t('pipeline.new_opportunity')}</Button>}
          />
        </Card>
      ) : null}

      {!isLoading && !isError && visibles.length > 0 && vista === 'list' ? (
        <div data-export-table="pipeline-list">
          <DataTable<Opp>
            data={visibles}
            columns={[
              { key: 'name', label: t('pipeline.opportunity_name'), render: (_v, o) => (
                <Pulsable className="pipe-lista__nombre" onClick={() => abrirFicha(o.id)}>{o.name}</Pulsable>
              ) },
              { key: 'client_name', label: t('pagina_pipe.cliente'), render: (_v, o) => <EnlaceAFicha tipo="cliente" id={o.client_id} nombre={o.client_name || t('pagina_pipe.sin_cliente')} /> },
              { key: 'stage', label: t('pagina_pipe.etapa'), render: (_v, o) => (
                <StatusBadge color={STAGE_COLORS[o.stage || 'lead']} caps={false}>{stageLabels[o.stage || 'lead'] || o.stage}</StatusBadge>
              ) },
              { key: 'expected_revenue', label: t('pagina_pipe.valor'), render: (_v, o) => fmtCurrency(o.expected_revenue, monedaEmpresa) },
              { key: 'probability', label: t('pagina_pipe.probabilidad'), render: (_v, o) => fmtPct(o.probability) },
              { key: 'weighted_revenue', label: t('pagina_pipe.ponderado'), render: (_v, o) => fmtCurrency(o.weighted_revenue, monedaEmpresa) },
              { key: 'expected_close_date', label: t('pagina_pipe.cierre'), render: (_v, o) => fmtDate(o.expected_close_date) },
              { key: 'owner_name', label: t('pagina_pipe.responsable'), render: (_v, o) => <EnlaceAFicha tipo="persona" id={o.owner_id} nombre={o.owner_name || t('pagina_pipe.sin_asignar')} /> },
              { key: 'acciones', label: '', sortable: false, render: (_v, o) => (
                <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_pipe.eliminar_oportunidad')} onClick={() => handleDelete(o)}><Trash2 /></IconButton>
              ) },
            ]}
          />
        </div>
      ) : null}

      {!isLoading && !isError && visibles.length > 0 && vista === 'kanban' ? (
        <div data-export-table="pipeline-list" className="pipe-tablero">
          {columnas.map((stage) => {
            const opportunities = grouped[stage] || []
            const totalStageRevenue = opportunities.reduce((acc, item) => acc + (item.expected_revenue || 0), 0)
            return (
              <section key={stage} className="ds-card ds-card--compacto pipe-columna" style={{ '--pipe-color': STAGE_COLORS[stage] } as CSSProperties}>
                <div className="pipe-columna__cab">
                  <div className="u-min0">
                    <div className="pipe-columna__titulo">{stageLabels[stage] || stage}</div>
                    <div className="pipe-columna__meta">
                      {opportunities.length}{' '}{t('pagina_pipe.oportunidad_es')}{' '}{fmtCurrency(totalStageRevenue, monedaEmpresa)}
                    </div>
                  </div>
                  <StatusBadge color={STAGE_COLORS[stage]} caps={false}>{opportunities.length}</StatusBadge>
                </div>

                <div className="pipe-columna__lista">
                  {opportunities.length === 0 ? <EmptyState compacto title={t('pipeline.sin_oportunidades_en_esta_etapa')} /> : opportunities.map((opportunity) => {
                    const allowedStages = [opportunity.stage, ...(STAGE_TRANSITIONS[opportunity.stage || ''] || [])]
                    const proposalStatus = opportunity.proposal_status || 'none'
                    return (
                      <Card tamano="compacto" key={opportunity.id} className="pipe-op">
                        <div className="pipe-op__cab">
                          <div className="u-flex1-min0">
                            <Pulsable className="ficha-enlace pipe-op__nombre" onClick={() => abrirFicha(opportunity.id)}>{opportunity.name}</Pulsable>
                            <div className="pipe-op__cliente"><EnlaceAFicha tipo="cliente" id={opportunity.client_id} nombre={opportunity.client_name || t('pagina_pipe.sin_cliente')} /></div>
                            <div className="pipe-op__codigo">{opportunity.code || t('pagina_pipe.sin_codigo')}</div>
                          </div>
                          <div className="pipe-op__iconos">
                            <IconButton ariaLabel={t('pagina_pipe.ver_detalles_y_gestionar_propuesta')} onClick={() => abrirFicha(opportunity.id)}>
                              <FileText size={14} />
                            </IconButton>
                            <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_pipe.eliminar_oportunidad')} onClick={() => handleDelete(opportunity)}>
                              <Trash2 />
                            </IconButton>
                          </div>
                        </div>

                        <dl className="pipe-op__datos">
                          <div><dt>{t('pagina_pipe.valor')}</dt><dd>{fmtCurrency(opportunity.expected_revenue, monedaEmpresa)}</dd></div>
                          <div><dt>{t('pagina_pipe.probabilidad')}</dt><dd>{fmtPct(opportunity.probability)}</dd></div>
                          <div><dt>{t('pagina_pipe.ponderado')}</dt><dd>{fmtCurrency(opportunity.weighted_revenue, monedaEmpresa)}</dd></div>
                          <div><dt>{t('pagina_pipe.cierre')}</dt><dd>{fmtDate(opportunity.expected_close_date)}</dd></div>
                        </dl>

                        {proposalStatus !== 'none' && <div><InsigniaDePropuesta status={proposalStatus} /></div>}

                        <div className="pipe-op__pie">
                          <div className="pipe-op__responsable">
                            {t('pagina_pipe.responsable_2')}{' '}<EnlaceAFicha tipo="persona" id={opportunity.owner_id} nombre={opportunity.owner_name || t('pagina_pipe.sin_asignar')} />
                          </div>
                          <Select label={t('pagina_pipe.mover_a_etapa')}
                              placeholder={false}
                              key={`${opportunity.id}:${opportunity.stage}`}
                              value={opportunity.stage || ''}
                              onChange={(event) => handleStageChange(opportunity, event.target.value, event.target)}
                              disabled={updateOpportunity.isPending}
                            >
                              {allowedStages.map((allowedStage) => (
                                <option key={allowedStage || ''} value={allowedStage || ''}>
                                  {stageLabels[allowedStage || ''] || allowedStage}
                                </option>
                              ))}
                            </Select>
                        </div>

                        {opportunity.description ? (
                          <div className="pipe-op__descripcion">
                            {opportunity.description}
                          </div>
                        ) : null}
                      </Card>
                    )
                  })}
                </div>
              </section>
            )
          })}
        </div>
      ) : null}
      </div>

      {/* Create modal */}
      <Modal open={showCreate} onClose={cerrarAlta} title={t('pipeline.new_opportunity')} size="md">
        <form onSubmit={handleCreate} className="pipe-rejilla-formulario">
          <CamposDeOportunidad form={form} setForm={setForm} campos={camposNueva} />
          <Select
            label={t('pipeline.stage')}
            value={form.stage}
            onChange={(event: { target: { value: string } }) => { camposNueva.limpiar('stage'); setForm((current) => ({ ...current, stage: event.target.value })) }}
            error={camposNueva.de('stage')}
            options={STAGES.map((stage) => ({ value: stage, label: stageLabels[stage] || stage }))}
          />

          <PieDeModal>
            <Button variant="secondary" onClick={cerrarAlta}>
              {t('pagina_pipe.cancelar')}
            </Button>
            <Button type="submit" loading={createOpportunity.isPending}>
              {t('pagina_pipe.crear_oportunidad')}
            </Button>
          </PieDeModal>
        </form>
      </Modal>

      {/* Detail + proposal + convert modal */}
      {detailOppFresh && (
        <FichaDeOportunidad
          opp={detailOppFresh}
          stageLabels={stageLabels}
          onClose={cerrarFicha}
          onUpdate={() => {}}
        />
      )}
    </PageShell>
  )
}
