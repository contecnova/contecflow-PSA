import { type CSSProperties, useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { currencyApi, pipelineApi, invoicesApi, profitabilityApi, userCostsApi, unwrapList } from '../services/api'
import type { Factura } from '../services/api/tipos-finanzas'
import { todasLasPaginas } from '../services/api/todasLasPaginas'
import { useAuth } from '../context/AuthContext'
import {
  DollarSign, TrendingUp, TrendingDown, CheckCircle2, Building2, Target, FileText,
  Calculator, AlertTriangle, Ruler, X, Plus, BarChart3, ArrowLeftRight, ArrowRight,
} from 'lucide-react'
import { useAppLang } from '../i18n/AppLangContext'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtDate } from '../utils/helpers'
import { useTono } from '../hooks/useOrgSettings'
import { Button, EmptyState, KpiCard, Page, SelectorDePeriodo, TablaSimple, Input } from '../components/ui'
import {
  COLOR, KpiCardSkeleton, GaugeCard, BarRow, SectionCard,
  typePalette, KpiDelCatalogo,
} from '../components/dashboard/DashKit'
import { usePeriodo } from '../hooks/usePeriodo'
import { SIN_HORA, codigoDeErrorDePeriodo } from '../utils/periodo'
import { alpha } from '../constants/theme'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { STALE_5_MIN_MS, STALE_DEFAULT_MS } from '../constants/timings'
import { INVOICES_BATCH_SIZE } from '../constants/pagination'
import './FinanceDashboardPage.css'
interface ClientItem { status?: string }
// Campos de `pipeline_service` (auditoria 2026-11: se leian `value`/`amount` y
// `status`, que no vienen: el pipeline salia a 0 y contaba ganadas y perdidas).
interface PipelineItem { stage?: string; expected_revenue?: number }
interface RateFormState {
  from_currency: string
  to_currency: string
  rate: string
}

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

  const { data: invoicesData = [], isError: e3 } = useQuery({
    queryKey: ['fin-dash-invoices'],
    queryFn: async () => {
      // `/invoices` pagina con skip/limit (máximo 500): se recorre entero.
      const todas: Factura[] = []
      for (let skip = 0; ; skip += 500) {
        const lote = (await invoicesApi.list({ skip, limit: INVOICES_BATCH_SIZE })).data
        todas.push(...lote)
        if (lote.length < 500) return todas
      }
    },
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
  const [rateForm, setRateForm] = useState<RateFormState>({ from_currency: fmtMoneda.moneda, to_currency: 'USD', rate: '' })
  const { data: rates = [], isError: e5 } = useQuery({
    queryKey: ['currency-rates'],
    queryFn: () => currencyApi.rates({}).then(r => r.data),
    staleTime: STALE_5_MIN_MS,
  })

  // Coste/hora real: sólo admin y hr (el endpoint da 403 al resto, que no lo pide).
  const { puede } = useAuth()
  const veCostes = puede('costes.ver')
  const puedeGuardarCambio = puede('org.administrar')
  const { data: costSummary = null, isError: e6 } = useQuery({
    queryKey: ['fin-dash-cost-summary'],
    enabled: veCostes,
    queryFn: () => userCostsApi.summary().then(r => r.data),
    staleTime: STALE_5_MIN_MS,
    retry: false,
  })
  const { mutate: upsertRate, isPending: savingRate } = useMutation({
    mutationFn: (d: { from_currency: string; to_currency: string; rate: number }) => currencyApi.upsert(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['currency-rates'] }); setShowRateForm(false); setRateForm({ from_currency: fmtMoneda.moneda, to_currency:'USD', rate:'' }) },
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
  }, [algunFallo, errorDePeriodo?.motivo]) // eslint-disable-line react-hooks/exhaustive-deps

  const revenue   = profitSummary?.portfolio?.total_revenue ?? 0
  const costs     = profitSummary?.portfolio?.total_cost ?? 0
  const margin    = revenue - costs
  const marginPct = revenue > 0 ? Math.round((margin / revenue) * 100) : null
  // 19-11-2026: UMBRAL_MARGEN_* de la empresa (antes 30/15 aquí y 50/30 en tarifas).
  const marginColor = marginPct == null ? COLOR.accent : COLOR[tono('margen', marginPct) ?? 'danger']

  const invoices = Array.isArray(invoicesData) ? invoicesData : []
  const pendingInvoices = invoices.filter(i => i.status === 'sent' || i.status === 'overdue')
  const overdueInvoices = invoices.filter(i => i.status === 'overdue')
  const pendingAmount   = pendingInvoices.reduce((s, i) => s + (i.total ?? 0), 0)
  const overdueAmount   = overdueInvoices.reduce((s, i) => s + (i.total ?? 0), 0)

  const activeClients    = clients.filter(c => c.status === 'active').length
  // F5b: abiertas = ni ganadas, ni perdidas, ni canceladas (la definición del catálogo, BI y Nexus).
  const abiertas         = pipeline.filter(o => o.stage !== 'won' && o.stage !== 'lost' && o.stage !== 'cancelled')
  const pipelineValue    = abiertas.reduce((s, o) => s + (o.expected_revenue || 0), 0)
  const openOpportunities = abiertas.length

  const revenueByClient = topProjects.reduce<Record<string, number>>((acc, p) => {
    const name = p.client_name || t('pagina_findash.sin_cliente')
    const rev = p.billing_revenue ?? 0
    if (rev > 0) acc[name] = (acc[name] || 0) + rev
    return acc
  }, {})
  const clientRows = Object.entries(revenueByClient)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([name, revenue]) => ({ name, revenue }))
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
              sub={t('pagina_findash.total_hoy', { length: clients.length })} />
            <KpiDelCatalogo icon={<Target />} label={t('pagina_findash.pipeline')} respaldo={pipelineValue}
              metrica={{ clave: 'pipeline_abierto', origen: 'finanzas/pipeline' }}
              formato={v => fmtMoneda(v, { decimales: 0 })}
              sub={t('pagina_findash.oportunidades_abiertas_hoy', { openOpportunities })} />
            <KpiDelCatalogo icon={<FileText />} label={t('pagina_findash.facturas_pendientes')} respaldo={pendingAmount}
              metrica={{ clave: 'facturas_pendientes_importe', origen: 'finanzas/facturas_pendientes' }}
              formato={v => fmtMoneda(v, { decimales: 0 })} tono={() => ({ danger: overdueAmount > 0 })}
              sub={overdueAmount > 0 ? t('pagina_findash.vencidas', { v1: fmtMoneda(overdueAmount, { decimales: 0 }) }) : t('pagina_findash.por_cobrar', { length: pendingInvoices.length })} />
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
          {pendingAmount > 0 && revenue > 0 && (
            <GaugeCard label={t('pagina_findash.cobrado_vs_facturado')}
              value={Math.round(((revenue - pendingAmount) / revenue) * 100)}
              color={COLOR.success}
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
      <div className="findash-grid-2">
        {/* Top clients */}
        <SectionCard title={t('financedashboard.top_clientes_por_ingresos')} badge={clientRows.length}>
          {clientRows.length === 0
            ? <EmptyState icon={<BarChart3 />} title={t('financedashboard.sin_datos_de_ingresos_por_cliente')} description={t('pagina_findash.asocia_proyectos_e_ingresos_a_clientes')} />
            : clientRows.map((c, i) => (
                <BarRow key={c.name}
                  label={c.name}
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
                  label={etiquetaDeEtapa(stage)}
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
                    <th key={col} className={`findash-th ${i === 0 ? 'financed-sx1' : 'financed-sx2'}`}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {topProjects.slice(0, 8).map((p, idx) => {
                  const rev  = p.billing_revenue ?? 0
                  const cost = p.total_cost ?? p.internal_cost ?? 0   // personal + gastos + subcontrata
                  const mgn  = rev - cost
                  const pct  = rev > 0 ? Math.round((mgn / rev) * 100) : 0
                  const mColor = pct >= 30 ? COLOR.success : pct >= 15 ? COLOR.warning : COLOR.danger
                  return (
                    <tr key={p.project_id} className={`u-border-b ${idx % 2 === 0 ? 'financed-sx3' : 'financed-sx4'}`}>
                      <td className="findash-td">
                        <div className="findash-box">
                          {p.project_name}
                        </div>
                        {p.client_name && (
                          <div className="u-text3-xs">{p.client_name}</div>
                        )}
                      </td>
                      <td className="findash-td-2">
                        {fmtMoneda(rev, { decimales: 0 })}
                      </td>
                      <td className="findash-td-3">
                        <span className="findash-card">
                          {fmtMoneda(cost, { decimales: 0 })}
                        </span>
                      </td>
                      <td className="findash-td-4 finance-dashboard-page-e1" style={{ '--finance-dashboard-page-color': mColor } as CSSProperties}>
                        {fmtMoneda(mgn, { decimales: 0 })}
                      </td>
                      <td className="findash-td-3">
                        <span className="findash-label financed-sx5 finance-dashboard-page-e2" style={{ '--finance-dashboard-page-color': mColor, '--finance-dashboard-page-background': alpha(mColor, '18'), '--finance-dashboard-page-border': `1px solid ${alpha(mColor, '30')}` } as CSSProperties}>{pct}%</span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </TablaSimple>
          </div>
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
          <div className="findash-row-2">
            {([['from_currency', t('pagina_findash.de'), 'EUR'], ['to_currency', t('pagina_findash.a'), 'USD']] as const).map(([k, l, ph]) => (
              <div key={k} className="findash-box-2">
                <div className="ds-eyebrow findash-box-3">{l}</div>
                <Input maxLength={3} aria-label={l} value={rateForm[k]} onChange={e => setRateForm(f => ({ ...f, [k]: e.target.value.toUpperCase() }))} placeholder={ph} />
              </div>
            ))}
            <div className="findash-box-4">
              <div className="ds-eyebrow findash-box-3">{t('pagina_findash.tasa')}</div>
              <Input type="number" step="0.0001" min="0" aria-label={t('pagina_findash.tasa')} value={rateForm.rate} onChange={e => setRateForm(f => ({ ...f, rate: e.target.value }))} placeholder="1.0850" />
            </div>
            <Button onClick={() => upsertRate({ from_currency: rateForm.from_currency, to_currency: rateForm.to_currency, rate: parseFloat(rateForm.rate) })}
              disabled={!rateForm.from_currency || !rateForm.to_currency || !rateForm.rate}
              loading={savingRate}>
              {t('pagina_findash.guardar')}
            </Button>
          </div>
        )}
        {rates.length === 0 ? (
          <EmptyState icon={<ArrowLeftRight />} title={t('financedashboard.sin_tipos_de_cambio')} description={t('pagina_findash.anade_tasas_de_conversion_para_gestionar')} />
        ) : (
          <div className="findash-row-3">
            {rates.map(r => (
              <div key={r.id} className="ds-card--inset findash-row-4">
                <span className="findash-label-2">{r.from_currency}</span>
                <ArrowRight size={12} className="ds-muted" aria-hidden />
                <span className="findash-label-2">{r.to_currency}</span>
                <span className="findash-label-3">{r.rate}</span>
                {r.effective_date && <span className="ds-muted findash-label-4">{fmtDate(r.effective_date)}</span>}
              </div>
            ))}
          </div>
        )}
      </SectionCard>
    </Page>
  )
}
