import { type CSSProperties, useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { currencyApi, pipelineApi, invoicesApi, profitabilityApi, userCostsApi, unwrapList } from '../services/api'
import { todasLasPaginas } from '../services/api/todasLasPaginas'
import { useAuth } from '../context/AuthContext'
import {
  DollarSign, TrendingUp, TrendingDown, CheckCircle2, Building2, Target, FileText,
  Calculator, AlertTriangle, Ruler, X, Plus, BarChart3, ArrowLeftRight, ArrowRight, Pencil, Trash2,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import DateInput from '../components/ui/DateInput'
import { useAppLang } from '../i18n/AppLangContext'
import { confirmar } from '../context/ConfirmContext'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtDate } from '../utils/helpers'
import { useTono } from '../hooks/useOrgSettings'
import { Button, EmptyState, IconButton, KpiCard, Page, SelectorDePeriodo, TablaSimple, Input } from '../components/ui'
import {
  COLOR, KpiCardSkeleton, GaugeCard, BarRow, SectionCard,
  typePalette, KpiDelCatalogo,
} from '../components/dashboard/DashKit'
import { usePeriodo } from '../hooks/usePeriodo'
import { SIN_HORA, codigoDeErrorDePeriodo } from '../utils/periodo'
import { alpha } from '../constants/theme'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { STALE_5_MIN_MS, STALE_DEFAULT_MS } from '../constants/timings'
import './FinanceDashboardPage.css'
interface ClientItem { status?: string }
// Campos de `pipeline_service` (auditoria 2026-11: se leian `value`/`amount` y
// `status`, que no vienen: el pipeline salia a 0 y contaba ganadas y perdidas).
interface PipelineItem { stage?: string; expected_revenue?: number }
interface RateFormState {
  from_currency: string
  to_currency: string
  rate: string
  /** Fecha desde la que vale: con la misma fecha se corrige el tipo; con otra, se añade uno. */
  effective_date: string
}

const PROYECTOS_VISIBLES = 8

// Mismas claves que la pantalla /pipeline.
const ETAPAS: Record<string, string> = {
  lead: 'pipeline.stage_lead',
  qualification: 'pipeline.stage_qualified',
  proposal: 'pipeline.stage_proposal',
  negotiation: 'pipeline.stage_negotiation',
  won: 'pipeline.stage_won',
  lost: 'pipeline.stage_lost',
}


export default function FinanceDashboardPage(): JSX.Element {
  const fmtMoneda = useFormatoMoneda()
  const { t } = useAppLang()
  const tono = useTono()
  const toast = useToast()
  // Periodo libre (16-11-2026): antes 30/90/365 días propios. Rentabilidad por
  // imputaciones e hitos (días de calendario): sin hora y sin serie.
  const periodo = usePeriodo({ defecto: '90d', granularidades: SIN_HORA })
  const params = periodo.params

  // El resumen trae los totales dentro de `portfolio` (auditoria 2026-11: se leian en la raiz).
  const { data: profitSummary = null, isLoading: lp, isError: profitError, error: errorProfit } = useQuery({
    queryKey: ['fin-dash-profit', params],
    queryFn: () => profitabilityApi.summary({ ...params }).then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
    retry: 1,
  })

  // Revisión 2026-11: clientes, pipeline y facturas son la foto de hoy (no del
  // periodo), completos y sin tragarse errores: antes se cortaban en 200/100 y un
  // fallo se veía como «sin datos».
  const { data: clientsRaw = [], isLoading: lc, isError: e1 } = useQuery({
    queryKey: ['fin-dash-clients'],
    queryFn: () => todasLasPaginas('/clients').then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })
  const clients = clientsRaw as ClientItem[]

  const { data: pipelineRaw = [], isError: e2 } = useQuery({
    queryKey: ['fin-dash-pipeline'],
    queryFn: () => pipelineApi.list().then(unwrapList),
    staleTime: STALE_DEFAULT_MS,
  })
  const pipeline = pipelineRaw as PipelineItem[]

  // PENDIENTE 89: los totales los da el servidor, en la moneda de la empresa y con los cobros parciales. Antes se
  // bajaban todas las facturas y se sumaban aquí, cada una en su moneda.
  const { data: facturas = null, isError: e3 } = useQuery({
    queryKey: ['fin-dash-invoices'],
    queryFn: () => invoicesApi.summary().then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  // Nombres de `calc_project_profitability` (auditoria 2026-11: se leian `revenue_actual`/`cost_actual`).
  const { data: topProjects = [], isError: e4 } = useQuery({
    queryKey: ['fin-dash-top-proj', params],
    queryFn: () => profitabilityApi.projects({ ...params }).then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  const qc = useQueryClient()
  const [showRateForm, setShowRateForm] = useState(false)
  const [rateForm, setRateForm] = useState<RateFormState>({ from_currency: fmtMoneda.moneda, to_currency: 'USD', rate: '', effective_date: '' })
  const [todosLosProyectos, setTodosLosProyectos] = useState(false)
  const navegar = useNavigate()
  const { data: rates = [], isError: e5 } = useQuery({
    queryKey: ['currency-rates'],
    queryFn: () => currencyApi.rates({}).then(r => r.data),
    staleTime: STALE_5_MIN_MS,
  })

  // Coste/hora real: sólo admin y hr (el endpoint da 403 al resto, que no lo pide).
  const { puede } = useAuth()
  const veCostes = puede('costes.ver')
  const puedeGuardarCambio = puede('divisas.administrar')
  const { data: costSummary = null, isError: e6 } = useQuery({
    queryKey: ['fin-dash-cost-summary'],
    enabled: veCostes,
    queryFn: () => userCostsApi.summary().then(r => r.data),
    staleTime: STALE_5_MIN_MS,
    retry: false,
  })
  const borrarCambio = useMutation({
    mutationFn: (id: string) => currencyApi.borrar(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['currency-rates'] }); toast.success(t('finanzas88.cambio_borrado')) },
    onError: (e: unknown) => toast.error(extractErr(e)),
  })
  const { mutate: upsertRate, isPending: savingRate } = useMutation({
    mutationFn: (d: { from_currency: string; to_currency: string; rate: number; effective_date: string | null }) => currencyApi.upsert(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['currency-rates'] }); setShowRateForm(false); setRateForm({ from_currency: fmtMoneda.moneda, to_currency:'USD', rate:'', effective_date: '' }) },
    onError: (e: unknown) => toast.error(extractErr(e, t('pagina_findash.error_al_guardar_tipo_de_cambio'))),
  })

  const algunFallo = profitError || e1 || e2 || e3 || e4 || e5 || e6
  // Un periodo no válido (422 `periodo.*`) se explica, no se queda en «no se pudo cargar».
  const errorDePeriodo = codigoDeErrorDePeriodo(errorProfit)
  useEffect(() => {
    if (!algunFallo) return
    toast.error(errorDePeriodo
      ? t(`periodo_err.${errorDePeriodo.motivo}`, errorDePeriodo.params)
      : t('pagina_findash.no_se_pudieron_cargar_todos_los'))
  }, [algunFallo, errorDePeriodo?.motivo]) // eslint-disable-line react-hooks/exhaustive-deps -- un aviso por fallo o motivo nuevo; `toast` y `t` no deben repetirlo

  const revenue   = profitSummary?.portfolio?.total_revenue ?? 0
  const costs     = profitSummary?.portfolio?.total_cost ?? 0
  const margin    = revenue - costs
  const marginPct = revenue > 0 ? Math.round((margin / revenue) * 100) : null
  // 19-11-2026: UMBRAL_MARGEN_* de la empresa (antes 30/15 aquí y 50/30 en tarifas).
  const marginColor = marginPct == null ? COLOR.accent : COLOR[tono('margen', marginPct) ?? 'danger']

  const pendingAmount   = facturas?.total_pending ?? 0
  const overdueAmount   = facturas?.overdue_amount ?? 0
  const porCobrar       = (facturas?.by_status?.sent?.count ?? 0) + (facturas?.by_status?.overdue?.count ?? 0)
  // Cobrado sobre lo emitido (sin borradores ni canceladas), no sobre los ingresos del periodo: daba porcentajes negativos.
  const emitido         = (facturas?.total_paid ?? 0) + pendingAmount
  const cobradoPct      = emitido > 0 ? Math.round(((facturas?.total_paid ?? 0) / emitido) * 100) : null

  const activeClients    = clients.filter(c => c.status === 'active').length
  // F5b: abiertas = ni ganadas, ni perdidas, ni canceladas (la definición del catálogo, BI y Nexus).
  const abiertas         = pipeline.filter(o => o.stage !== 'won' && o.stage !== 'lost' && o.stage !== 'cancelled')
  const pipelineValue    = abiertas.reduce((s, o) => s + (o.expected_revenue || 0), 0)
  const openOpportunities = abiertas.length

  const revenueByClient = topProjects.reduce<Record<string, { id?: string | null; name: string; revenue: number }>>((acc, p) => {
    const name = p.client_name || t('pagina_findash.sin_cliente')
    const rev = p.billing_revenue ?? 0
    const clave = p.client_id || name
    if (rev > 0) acc[clave] = { id: p.client_id, name, revenue: (acc[clave]?.revenue ?? 0) + rev }
    return acc
  }, {})
  const clientRows = Object.values(revenueByClient)
    .sort((a, b) => b.revenue - a.revenue)
    .slice(0, 6)
  const maxRevenue = clientRows[0]?.revenue || 1

  const pipelineByStage = pipeline.reduce<Record<string, { count: number; value: number }>>((acc, o) => {
    const stage = o.stage || t('pagina_findash.sin_etapa')
    if (!acc[stage]) acc[stage] = { count: 0, value: 0 }
    acc[stage].count += 1
    acc[stage].value += (o.expected_revenue || 0)
    return acc
  }, {})
  const stageRows = Object.entries(pipelineByStage)
    .sort((a, b) => b[1].value - a[1].value)
  const maxStageValue = Math.max(...stageRows.map(([, v]) => v.value), 1)

  // Etapas del pipeline: código del backend → etiqueta (las mismas claves que /pipeline).
  const etiquetaDeEtapa = (stage: string): string => {
    const clave = ETAPAS[stage]
    return clave ? t(clave) : stage
  }

  return (
    <Page
      icon={<DollarSign size={18} />}
      title={t('nav.finance_dashboard')}
      subtitle={t('pagina_findash.rentabilidad_facturacion_cartera_de_clientes_y')}
    >
        {/* Periodo: filtro bajo la cabecera, no en ella. */}
        <div className="ds-toolbar" role="group" aria-label={t('pagina_findash.periodo')}>
          <span className="findash-periodo">{t('pagina_findash.periodo')}</span>
          <SelectorDePeriodo {...periodo.selector} sinGranularidad />
        </div>

        {/* KPI row */}
        <div className="ds-grid-stats">
          {(lp || lc) ? Array.from({ length: 6 }).map((_, i) => <KpiCardSkeleton key={i} />) : <>
            {/* F5b (30-11-2026, D4): las seis teselas leen del catálogo (`useCifraDelCatalogo`), la misma cifra
                que BI y Nexus; si el catálogo no la sirve, la del panel con su motivo (docs/MOTOR_ANALITICO.md §17.2). */}
            <KpiDelCatalogo icon={<TrendingUp />} label={t('pagina_findash.ingresos')} respaldo={revenue}
              metrica={{ clave: 'ingresos_cartera', origen: 'finanzas/ingresos', ...periodo.fechas }}
              formato={v => fmtMoneda(v, { decimales: 0 })} />
            <KpiDelCatalogo icon={<TrendingDown />} label={t('pagina_findash.costes')} respaldo={costs}
              metrica={{ clave: 'costes_cartera', origen: 'finanzas/costes', ...periodo.fechas }}
              formato={v => fmtMoneda(v, { decimales: 0 })} />
            <KpiDelCatalogo icon={<CheckCircle2 />} label={t('pagina_findash.margen_bruto')} respaldo={margin}
              metrica={{ clave: 'margen_bruto_cartera', origen: 'finanzas/margen_bruto', ...periodo.fechas }}
              formato={v => fmtMoneda(v, { decimales: 0 })} tono={v => ({ danger: v != null && v < 0 })}
              sub={marginPct != null ? t('pagina_findash.de_margen', { marginPct }) : undefined} />
            <KpiDelCatalogo icon={<Building2 />} label={t('pagina_findash.clientes_activos')} respaldo={activeClients}
              metrica={{ clave: 'clientes_activos', origen: 'finanzas/clientes_activos' }}
              sub={t('pagina_findash.total_hoy', { length: clients.length })} onClick={() => navegar('/clients')} />
            <KpiDelCatalogo icon={<Target />} label={t('pagina_findash.pipeline')} respaldo={pipelineValue}
              metrica={{ clave: 'pipeline_abierto', origen: 'finanzas/pipeline' }}
              formato={v => fmtMoneda(v, { decimales: 0 })}
              sub={t('pagina_findash.oportunidades_abiertas_hoy', { openOpportunities })} onClick={() => navegar('/pipeline')} />
            <KpiDelCatalogo icon={<FileText />} label={t('pagina_findash.facturas_pendientes')} respaldo={pendingAmount}
              metrica={{ clave: 'facturas_pendientes_importe', origen: 'finanzas/facturas_pendientes' }}
              formato={v => fmtMoneda(v, { decimales: 0 })} tono={() => ({ danger: overdueAmount > 0 })}
              sub={overdueAmount > 0 ? t('pagina_findash.vencidas', { v1: fmtMoneda(overdueAmount, { decimales: 0 }) }) : t('pagina_findash.por_cobrar', { length: porCobrar })} onClick={() => navegar('/invoices')} />
          </>}
        </div>

        {/* Cost-structure KPIs (admin/hr only) */}
        {costSummary && (
          <div className="ds-grid-stats">
            <KpiCard icon={<Calculator />} label={t('pagina_findash.coste_hora_medio')}
              value={fmtMoneda(costSummary.avg_cost_per_hour, { decimales: 0 })}
              sub={t('pagina_findash.de_personas', { users_with_cost: costSummary.users_with_cost, total_users: costSummary.total_users })} />
            <KpiCard icon={<AlertTriangle />} label={t('financedashboard.sin_estructura_de_coste')}
              value={costSummary.users_missing_cost} warning={costSummary.users_missing_cost > 0}
              sub={costSummary.users_missing_cost > 0 ? t('pagina_findash.margen_real_incompleto') : t('pagina_findash.margen_real_fiable')} />
            {revenue > 0 && costSummary.avg_cost_per_hour > 0 && (
              <KpiCard icon={<Ruler />} label={t('pagina_findash.margen_real_estimado')}
                value={`${Math.round(((revenue - costs) / revenue) * 100)}%`}
                sub={t('pagina_findash.snapshots_actualizados_con_coste_real_al')} />
            )}
          </div>
        )}

      {/* Gauges */}
      {!lp && marginPct != null && (
        <div className="findash-grid">
          <GaugeCard label={t('pagina_findash.margen_bruto')}
            value={marginPct} color={marginColor}
            sub={marginPct >= 30 ? t('pagina_findash.rentabilidad_excelente') : marginPct >= 15 ? t('pagina_findash.rentabilidad_aceptable') : t('pagina_findash.margen_bajo_revisar_costes')} />
          {cobradoPct != null && (
            <GaugeCard label={t('pagina_findash.cobrado_vs_facturado')}
              value={cobradoPct}
              color={overdueAmount > 0 ? COLOR.warning : COLOR.success}
              sub={t('pagina_findash.pendiente_de_cobro', { v1: fmtMoneda(pendingAmount, { decimales: 0 }) })} />
          )}
          {pipelineValue > 0 && revenue > 0 && (
            <GaugeCard label={t('pagina_findash.pipeline_ingresos')}
              value={Math.min(Math.round((pipelineValue / revenue) * 100), 999)}
              suffix="%" color={COLOR.accent}
              sub={t('pagina_findash.ratio_pipeline_sobre_ingresos_actuales')} />
          )}
        </div>
      )}

      {/* Charts */}
      <div className="findash-rejilla-indicadores">
        {/* Top clients */}
        <SectionCard title={t('financedashboard.top_clientes_por_ingresos')} badge={clientRows.length}>
          {clientRows.length === 0
            ? <EmptyState icon={<BarChart3 />} title={t('financedashboard.sin_datos_de_ingresos_por_cliente')} description={t('pagina_findash.asocia_proyectos_e_ingresos_a_clientes')} />
            : clientRows.map((c, i) => (
                <BarRow key={c.id ?? c.name}
                  label={<EnlaceAFicha tipo="cliente" id={c.id} nombre={c.name} />}
                  count={c.revenue}
                  total={maxRevenue}
                  color={typePalette[i % typePalette.length]}
                  displayValue={fmtMoneda(c.revenue, { decimales: 0 })} />
              ))
          }
        </SectionCard>

        {/* Pipeline by stage */}
        <SectionCard title={t('financedashboard.pipeline_por_etapa')} badge={openOpportunities}>
          {stageRows.length === 0
            ? <EmptyState icon={<Target />} title={t('financedashboard.sin_oportunidades_en_pipeline')} />
            : stageRows.map(([stage, data], i) => (
                <BarRow key={stage}
                  label={<Link className="ficha-enlace" to="/pipeline">{etiquetaDeEtapa(stage)}</Link>}
                  count={data.value}
                  total={maxStageValue}
                  color={typePalette[i % typePalette.length]}
                  displayValue={`${fmtMoneda(data.value, { decimales: 0 })} (${data.count})`} />
              ))
          }
        </SectionCard>
      </div>

      {/* Top projects by margin */}
      {topProjects.length > 0 && (
        <SectionCard title={t('financedashboard.rentabilidad_por_proyecto')} badge={topProjects.length}>
          <div className="u-scroll-x">
            <TablaSimple claseTabla="u-table">
              <thead>
                <tr className="findash-row">
                  {[t('pagina_findash.proyecto'), t('pagina_findash.ingresos'), t('pagina_findash.costes'), t('pagina_findash.margen'), '%'].map((col, i) => (
                    <th key={col} className={`findash-th ${i === 0 ? 'finance-dashboard-page-cabecera-izquierda' : 'finance-dashboard-page-cabecera-centrada'}`}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(todosLosProyectos ? topProjects : topProjects.slice(0, PROYECTOS_VISIBLES)).map((p, idx) => {
                  const rev  = p.billing_revenue ?? 0
                  const cost = p.total_cost ?? p.internal_cost ?? 0   // personal + gastos + subcontrata
                  const mgn  = rev - cost
                  const pct  = rev > 0 ? Math.round((mgn / rev) * 100) : 0
                  const mColor = pct >= 30 ? COLOR.success : pct >= 15 ? COLOR.warning : COLOR.danger
                  return (
                    <tr key={p.project_id} className={`u-border-b ${idx % 2 === 0 ? 'finance-dashboard-page-fila-normal' : 'finance-dashboard-page-fila-alterna'}`}>
                      <td className="findash-td">
                        <div className="findash-box">
                          <EnlaceAFicha tipo="proyecto" id={p.project_id} codigo={p.project_code} nombre={p.project_name} />
                        </div>
                        {p.client_name && (
                          <div className="u-text3-xs"><EnlaceAFicha tipo="cliente" id={p.client_id} nombre={p.client_name} /></div>
                        )}
                      </td>
                      <td className="findash-celda-valor">
                        {fmtMoneda(rev, { decimales: 0 })}
                      </td>
                      <td className="findash-celda-centrada">
                        <span className="findash-card">
                          {fmtMoneda(cost, { decimales: 0 })}
                        </span>
                      </td>
                      <td className="findash-celda-coloreada finance-dashboard-page-celda-coloreada" style={{ '--finance-dashboard-page-color': mColor } as CSSProperties}>
                        {fmtMoneda(mgn, { decimales: 0 })}
                      </td>
                      <td className="findash-celda-centrada">
                        <span className="findash-label finance-dashboard-page-etiqueta-redondeada finance-dashboard-page-etiqueta-dinamica" style={{ '--finance-dashboard-page-color': mColor, '--finance-dashboard-page-background': alpha(mColor, '18'), '--finance-dashboard-page-border': `1px solid ${alpha(mColor, '30')}` } as CSSProperties}>{pct}%</span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </TablaSimple>
          </div>
          {topProjects.length > PROYECTOS_VISIBLES && (
            <Button size="sm" variant="ghost" onClick={() => setTodosLosProyectos(v => !v)}>
              {todosLosProyectos ? t('finanzas88.ver_menos') : t('finanzas88.ver_todos', { n: topProjects.length })}
            </Button>
          )}
        </SectionCard>
      )}

      {/* Currency exchange rates */}
      <SectionCard title={t('financedashboard.tipos_de_cambio')}
        badge={puedeGuardarCambio && (
          <Button size="sm" variant="ghost" onClick={() => setShowRateForm(v => !v)}
            icon={showRateForm ? <X /> : <Plus />}>
            {showRateForm ? t('pagina_findash.cerrar') : t('financedashboard.anadir')}
          </Button>
        )}
      >
        {showRateForm && (
          <div className="findash-fila-formulario">
            {([['from_currency', t('pagina_findash.de'), 'EUR'], ['to_currency', t('pagina_findash.a'), 'USD']] as const).map(([k, l, ph]) => (
              <div key={k} className="findash-columna-estrecha">
                <div className="ds-eyebrow findash-rotulo-columna">{l}</div>
                <Input maxLength={3} aria-label={l} value={rateForm[k]} onChange={e => setRateForm(f => ({ ...f, [k]: e.target.value.toUpperCase() }))} placeholder={ph} />
              </div>
            ))}
            <div className="findash-columna-media">
              <div className="ds-eyebrow findash-rotulo-columna">{t('pagina_findash.tasa')}</div>
              <Input type="number" step="0.0001" min="0" aria-label={t('pagina_findash.tasa')} value={rateForm.rate} onChange={e => setRateForm(f => ({ ...f, rate: e.target.value }))} placeholder="1.0850" />
            </div>
            <div className="findash-columna-media">
              <div className="ds-eyebrow findash-rotulo-columna">{t('finanzas88.vale_desde')}</div>
              <DateInput aria-label={t('finanzas88.vale_desde')} value={rateForm.effective_date} onChange={e => setRateForm(f => ({ ...f, effective_date: e.target.value }))} />
            </div>
            <Button onClick={() => upsertRate({ from_currency: rateForm.from_currency, to_currency: rateForm.to_currency, rate: parseFloat(rateForm.rate), effective_date: rateForm.effective_date || null })}
              disabled={!rateForm.from_currency || !rateForm.to_currency || !rateForm.rate}
              loading={savingRate}>
              {t('pagina_findash.guardar')}
            </Button>
          </div>
        )}
        {rates.length === 0 ? (
          <EmptyState icon={<ArrowLeftRight />} title={t('financedashboard.sin_tipos_de_cambio')} description={t('pagina_findash.anade_tasas_de_conversion_para_gestionar')} />
        ) : (
          <div className="findash-fila-etiquetas">
            {rates.map(r => (
              <div key={r.id} className="ds-card--inset findash-tarjeta-tasa">
                <span className="findash-moneda">{r.from_currency}</span>
                <ArrowRight size={12} className="ds-muted" aria-hidden />
                <span className="findash-moneda">{r.to_currency}</span>
                <span className="findash-tasa">{r.rate}</span>
                {r.effective_date && <span className="ds-muted findash-fecha-tasa">{fmtDate(r.effective_date)}</span>}
                {puedeGuardarCambio && (
                  <IconButton ariaLabel={t('finanzas88.editar_cambio', { de: r.from_currency, a: r.to_currency })}
                    onClick={() => { setRateForm({ from_currency: r.from_currency, to_currency: r.to_currency, rate: String(r.rate), effective_date: r.effective_date }); setShowRateForm(true) }}>
                    <Pencil size={14} />
                  </IconButton>
                )}
                {puedeGuardarCambio && r.own && (
                  <IconButton tono="peligro" ariaLabel={t('finanzas88.borrar_cambio', { de: r.from_currency, a: r.to_currency })}
                    onClick={async () => { if (await confirmar({ message: t('finanzas88.borrar_cambio_confirmar', { de: r.from_currency, a: r.to_currency, fecha: fmtDate(r.effective_date) }), danger: true })) borrarCambio.mutate(r.id) }}>
                    <Trash2 size={14} />
                  </IconButton>
                )}
              </div>
            ))}
          </div>
        )}
      </SectionCard>
    </Page>
  )
}
