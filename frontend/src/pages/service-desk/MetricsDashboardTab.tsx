/**
 * MetricsDashboardTab — métricas ITIL del service desk (se muestra en
 * /support-dashboard, bajo la cabecera de SupportDashboardPage).
 *
 * 16-11-2026 (pasada de diseño):
 * - Sin cabecera propia (h2 "Métricas ITIL" duplicaba la de la página) ni
 *   PageShell anidado: el contenido va directamente bajo la cabecera.
 * - Periodo con las pestañas del kit (antes botones propios).
 * - KPIs con el KpiCard del kit en .ds-grid-stats e iconos lucide (antes emojis
 *   y barra superior de color).
 * - SLA y FCR sin tickets: "—" y "Sin tickets en este periodo" (antes 100 %
 *   "Excelente" con 0 tickets por el `?? 100`).
 * - Bloques con Card + Section, vacíos con EmptyState, avatares con Avatar,
 *   incumplimientos con StatusBadge (antes ⚠/✓), y todos los textos por t()
 *   (prioridades, tipos, cabeceras de tabla y subtítulos estaban fijos).
 */
import type { CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import EnlaceARuta from '../../components/fichas/EnlaceARuta'
import { AlertTriangle, BarChart3, CheckCircle2, FolderOpen, Star, Ticket, Timer, Users } from 'lucide-react'
import { sdMetricsApi } from '../../services/api'
import type { SdRendimientoDeAgente } from '../../services/api/tipos-sd'
import { Avatar, Card, EmptyState, Section, SelectorDePeriodo, StatusBadge, TablaSimple, useSort, SortableTH, ariaSort, Cargando, BarraDeProgreso } from '../../components/ui'
import { BarRow, GaugeCard, GaugeDelCatalogo, KpiDelCatalogo, typePalette } from '../../components/dashboard/DashKit'
import { usePeriodo } from '../../hooks/usePeriodo'
import { MOTIVO_SIN_DATOS } from '../../hooks/useCifraDelCatalogo'
import { CON_HORA, codigoDeErrorDePeriodo } from '../../utils/periodo'
import { COLOR } from '../../constants/theme'
import { useAppLang } from '../../i18n/AppLangContext'
import { STALE_DEFAULT_MS } from '../../constants/timings'
import { useTono } from '../../hooks/useOrgSettings'
import { TIPOS_DE_TICKET } from '../../constants/catalogos'
import './MetricsDashboardTab.css'
import { useAuth } from '../../context/AuthContext'
import { fmtFijo } from '../../utils/helpers'

/* ── Helpers ──────────────────────────────────────────────────────────────── */
function fmtMinutes(m: number | null | undefined) {
  if (m == null || m === 0) return '—'
  if (m < 60) return `${Math.round(m)}m`
  const h = Math.floor(m / 60)
  const min = Math.round(m % 60)
  return min > 0 ? `${h}h ${min}m` : `${h}h`
}

const PRIORIDADES: Record<string, string> = {
  p1_critical: COLOR.danger,
  p2_high: 'var(--orange)',
  p3_medium: COLOR.warning,
  p4_low: COLOR.text3,
}
const TIPOS = TIPOS_DE_TICKET  // 19-11-2026: una sola fuente (constants/catalogos)

/* ── Sub-components ───────────────────────────────────────────────────────── */
function ResolutionBar({ resolved, total }: { resolved: number; total: number }) {
  const pct = total > 0 ? Math.round((resolved / total) * 100) : 0
  const color = pct >= 80 ? COLOR.success : pct >= 60 ? COLOR.warning : COLOR.danger
  return (
    <div className="medata-barra-resolucion">
      <BarraDeProgreso className="medata-pista-barra" valor={pct} color={color} />
      <span className="medata-porcentaje metrics-dashboard-tab-valor-coloreado" style={{ '--metrics-dashboard-tab-color': color } as CSSProperties}>{pct}%</span>
    </div>
  )
}

function StarRating({ value }: { value: number | null }) {
  if (value == null) return <span className="u-text3-sm">—</span>
  const filled = Math.round(value)
  const color = value >= 4 ? COLOR.success : value >= 3 ? COLOR.warning : COLOR.danger
  return (
    <div className="medata-estrellas-csat">
      <div className="medata-grupo-estrellas" aria-hidden>
        {Array.from({ length: 5 }, (_, i) => (
          <svg key={i} width="10" height="10" viewBox="0 0 10 10">
            <polygon
              points="5,1 6.2,3.5 9,3.8 7,5.7 7.6,8.5 5,7 2.4,8.5 3,5.7 1,3.8 3.8,3.5"
              fill={i < filled ? color : 'var(--surface-4)'}
            />
          </svg>
        ))}
      </div>
      <span className="medata-valor-coloreado metrics-dashboard-tab-valor-coloreado" style={{ '--metrics-dashboard-tab-color': color } as CSSProperties}>{fmtFijo(value, 1)}</span>
    </div>
  )
}

/* ── Main component ───────────────────────────────────────────────────────── */
type AgentPerf = SdRendimientoDeAgente

export default function MetricsDashboardTab() {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const navigate = useNavigate()
  const tono = useTono()
  // Periodo libre (16-11-2026): antes 7/30/90 propio con date_from/date_to.
  // Los tickets tienen instante: admite agrupación por hora.
  const periodoSel = usePeriodo({ defecto: '30d', granularidades: CON_HORA })

  const { data: metrics, isLoading, error } = useQuery({
    queryKey: ['sd-itil-metrics', periodoSel.params],
    queryFn: () => sdMetricsApi.itil({ ...periodoSel.params }).then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  // PENDIENTE 59 (09-12-2026): el rendimiento por persona (resueltos, CSAT, SLA) pide `sd.gestionar`.
  const verAgentes = puede('sd.gestionar')
  const { data: agents } = useQuery({
    queryKey: ['sd-agent-perf', periodoSel.params],
    queryFn: () => sdMetricsApi.agentPerformance({ ...periodoSel.params }).then(r => r.data),
    enabled: verAgentes,
    staleTime: STALE_DEFAULT_MS,
  })
  const errorDePeriodo = codigoDeErrorDePeriodo(error)

  const { sort: agentSort, setSort: setAgentSort, sortedData: sortedAgents } = useSort<AgentPerf>(agents || [], 'total', 'desc')

  const periodo = (
    <div className="medata-periodo">
      <SelectorDePeriodo {...periodoSel.selector} />
    </div>
  )

  if (isLoading) {
    return (
      <div className="medata-cuerpo">
        {periodo}
        <Cargando />
      </div>
    )
  }

  if (errorDePeriodo) {
    return (
      <div className="medata-cuerpo">
        {periodo}
        <Card>
          <EmptyState icon={<AlertTriangle />} title={t(`periodo_err.${errorDePeriodo.motivo}`, errorDePeriodo.params)} />
        </Card>
      </div>
    )
  }

  if (!metrics) {
    return (
      <div className="medata-cuerpo">
        {periodo}
        <Card>
          <EmptyState icon={<BarChart3 />} title={t('metricsdashboard.sin_datos_de_metricas')} description={t('metricsdashboard.crea_y_gestiona_tickets_para_ver_las')} />
        </Card>
      </div>
    )
  }

  const total = metrics.volume?.total ?? 0
  const sinTickets = total === 0
  // Sin tickets no hay cumplimiento que medir: "—", no un 100 % "Excelente".
  const slaPct = sinTickets ? null : (metrics.sla_compliance_pct ?? null)
  const fcrPct = sinTickets ? null : (metrics.fcr_percent ?? null)

  // 19-11-2026: los cortes de SLA de la empresa (antes 95/80 aquí).
  // El color y el texto del SLA se calculan en `GaugeDelCatalogo` sobre la cifra que se muestra.

  const fcrColor = fcrPct == null ? COLOR.text3
    : fcrPct >= 70 ? COLOR.success : fcrPct >= 50 ? COLOR.warning : COLOR.danger

  const open = metrics.volume?.open ?? 0
  // Ventana de las teselas del catálogo: el mismo `[desde, hasta)` que el panel.
  const ventana = { desde: periodoSel.rango.desde.toISOString(), hasta: periodoSel.rango.hasta.toISOString() }
  // PENDIENTE 88: cada cifra lleva a la lista de la mesa con ese filtro y el mismo periodo.
  const aTickets = (filtro: Record<string, string>) => `/service-desk?${new URLSearchParams({ tab: 'all', ...filtro, ...ventana })}`
  const abrir = (filtro: Record<string, string>) => (puede('sd.ver') ? () => navigate(aTickets(filtro)) : undefined)
  const breached = metrics.volume?.breached_sla ?? 0
  const csat = metrics.avg_csat != null ? Number(metrics.avg_csat) : null

  const typeEntries = Object.entries<number>(metrics.by_type || {}).sort((a, b) => b[1] - a[1])
  const priorityEntries = Object.entries<number>(metrics.by_priority || {})
  const totalTickets = total || 1

  const nombreDeTipo = (tipo: string) => TIPOS.includes(tipo) ? t(`metricsdashboard.tipo_${tipo}`) : tipo.replace(/_/g, ' ')
  const nombreDePrioridad = (p: string) => PRIORIDADES[p] ? t(`metricsdashboard.prio_${p}`) : p.replace(/_/g, ' ')

  const columnas = [
    { col: 'agent_name', label: t('metricsdashboard.col_agente') },
    { col: 'total', label: t('metricsdashboard.col_total') },
    { col: 'resolved', label: t('metricsdashboard.col_tasa_resolucion') },
    { col: 'mttr_minutes', label: t('metricsdashboard.col_mttr') },
    { col: 'avg_csat', label: t('metricsdashboard.col_csat') },
    { col: 'sla_breaches', label: t('metricsdashboard.col_incumplimientos') },
  ]

  return (
    <div className="medata-cuerpo">
      {periodo}

      {/* ── KPIs ── */}
      <div className="ds-grid-stats">
        {/* D4: total y CSAT del catálogo (`tickets_creados`, `satisfaccion_media` en el mismo periodo). */}
        <KpiDelCatalogo icon={<Ticket />} label={t('metricsdashboard.tickets_totales')} respaldo={total}
          metrica={{ clave: 'tickets_creados', origen: 'service_desk/metricas/tickets', ...ventana }} onClick={abrir({})} />
        {/* F5b (30-11-2026): abiertos, resueltos, MTTR y brechas también del catálogo, mismo `[desde, hasta)`. */}
        <KpiDelCatalogo icon={<FolderOpen />} label={t('metricsdashboard.abiertos')} respaldo={open}
          metrica={{ clave: 'tickets_en_curso', origen: 'service_desk/metricas/abiertos', ...ventana }} onClick={abrir({ abiertos: '1' })}
          tono={v => ({ warning: v != null && v > 20 })} />
        <KpiDelCatalogo icon={<CheckCircle2 />} label={t('metricsdashboard.resueltos')} respaldo={metrics.volume?.resolved ?? 0}
          metrica={{ clave: 'tickets_resueltos', origen: 'service_desk/metricas/resueltos', ...ventana }} />
        <KpiDelCatalogo icon={<Timer />} label={t('metricsdashboard.mttr')} respaldo={metrics.mttr_minutes ?? null}
          metrica={{ clave: 'mttr_minutos', origen: 'service_desk/metricas/mttr', ...ventana }}
          formato={v => fmtMinutes(v)} sub={t('metricsdashboard.tiempo_medio_resolucion')} />
        <KpiDelCatalogo icon={<Star />} label={t('metricsdashboard.csat_medio')} respaldo={csat}
          metrica={{ clave: 'satisfaccion_media', origen: 'service_desk/metricas/csat', ...ventana }}
          formato={v => (v ? `${fmtFijo(v, 1)}/5` : '—')}
          tono={v => ({ danger: v != null && v > 0 && v < 3, warning: v != null && v >= 3 && v < 4 })} />
        <KpiDelCatalogo icon={<AlertTriangle />} label={t('metricsdashboard.brechas_sla')} respaldo={breached}
          metrica={{ clave: 'sla_brechas_resolucion', origen: 'service_desk/metricas/brechas_sla', ...ventana }} onClick={abrir({ incumplido: '1' })}
          tono={v => ({ danger: v != null && v > 0 })} />
      </div>

      {/* ── SLA + FCR ── */}
      <div className="medata-rejilla-kpis">
        {/* SLA con la base del panel (resueltos con el SLA de resolución cumplido / resueltos), del catálogo. */}
        <GaugeDelCatalogo label={t('metricsdashboard.cumplimiento_sla')} respaldo={slaPct}
          metrica={{ clave: 'sla_cumplimiento_resueltos', origen: 'service_desk/metricas/sla', ...ventana, activa: !sinTickets,
            motivoInactiva: MOTIVO_SIN_DATOS }}
          color={v => { const k = sinTickets ? null : tono('sla', v); return k == null ? COLOR.text3 : COLOR[k] }}
          sub={v => { const k = sinTickets ? null : tono('sla', v)
            return k == null ? t('metricsdashboard.sin_tickets_periodo') : k === 'success' ? t('metricsdashboard.sla_excelente')
              : k === 'warning' ? t('metricsdashboard.sla_aceptable') : t('metricsdashboard.sla_bajo_objetivo') }} />
        <GaugeCard label={t('metricsdashboard.fcr_1er_contacto')} value={fcrPct} color={fcrColor}
          sub={fcrPct == null ? t('metricsdashboard.sin_tickets_periodo') : t('metricsdashboard.fcr_desc')} />
      </div>

      {/* ── Distribución ── */}
      <div className="medata-rejilla-graficos">
        <Card>
          <Section title={t('metricsdashboard.volumen_por_tipo')}>
            {typeEntries.length === 0 ? (
              <EmptyState icon={<BarChart3 />} title={t('metricsdashboard.sin_datos')} description={t('metricsdashboard.sin_tickets_periodo')} />
            ) : typeEntries.map(([type, count], i) => (
              <BarRow key={type} label={<EnlaceARuta a={aTickets({ type })}>{nombreDeTipo(type)}</EnlaceARuta>} count={count} total={totalTickets} color={typePalette[i % typePalette.length]} />
            ))}
          </Section>
        </Card>

        <Card>
          <Section title={t('metricsdashboard.distribucion_por_prioridad')}>
            {priorityEntries.length === 0 ? (
              <EmptyState icon={<BarChart3 />} title={t('metricsdashboard.sin_datos')} description={t('metricsdashboard.sin_tickets_periodo')} />
            ) : priorityEntries.map(([prio, count]) => (
              <BarRow key={prio} label={<EnlaceARuta a={aTickets({ priority: prio })}>{nombreDePrioridad(prio)}</EnlaceARuta>} count={count} total={totalTickets} color={PRIORIDADES[prio] ?? COLOR.text3} />
            ))}
          </Section>
        </Card>
      </div>

      {/* ── Rendimiento de agentes ── */}
      {verAgentes && (
      <Card>
        <Section
          title={t('metricsdashboard.rendimiento_de_agentes')}
          actions={sortedAgents.length > 0 ? <StatusBadge caps={false}>{sortedAgents.length}</StatusBadge> : undefined}
        >
          {sortedAgents.length === 0 ? (
            <EmptyState icon={<Users />} title={t('metricsdashboard.sin_datos_de_agentes_en_este_periodo')} description={t('metricsdashboard.sin_agentes_desc')} />
          ) : (
            <div className="u-scroll-x">
              <TablaSimple claseTabla="u-table">
                <thead>
                  <tr className="medata-fila-agente-cabecera">
                    {columnas.map(({ col, label }) => (
                      <th className={`medata-cabecera-columna ${col === 'agent_name' ? 'metrics-dashboard-tab-cabecera-izquierda' : 'metrics-dashboard-tab-cabecera-centrada'}`} aria-sort={ariaSort(agentSort, col)} key={col}>
                        <SortableTH col={col} sort={agentSort} onSort={setAgentSort}>{label}</SortableTH>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {sortedAgents.map(a => (
                    <tr className="medata-fila-agente" key={a.agent_id}>
                      <td className="medata-celda">
                        <div className="u-row-center-10">
                          <Avatar name={a.agent_name} size={32} />
                          <span className="medata-nombre-agente"><EnlaceARuta a={`/agent-dashboard?id=${a.agent_id}`}>{a.agent_name}</EnlaceARuta></span>
                        </div>
                      </td>
                      <td className="medata-celda-centrada"><span className="medata-total-tickets"><EnlaceARuta a={aTickets({ assigned_to: a.agent_id })}>{a.total}</EnlaceARuta></span></td>
                      <td className="medata-celda-barra">
                        <div className="medata-celda-barra-resolucion"><ResolutionBar resolved={a.resolved} total={a.total} /></div>
                      </td>
                      <td className="medata-celda-centrada"><span className="medata-valor-mttr">{fmtMinutes(a.mttr_minutes)}</span></td>
                      <td className="medata-celda">
                        <div className="medata-celda-estrellas"><StarRating value={a.avg_csat ? Number(a.avg_csat) : null} /></div>
                      </td>
                      <td className="medata-celda-centrada">
                        <StatusBadge kind={a.sla_breaches > 0 ? 'danger' : 'success'} caps={false}>{a.sla_breaches > 0 ? <EnlaceARuta a={aTickets({ assigned_to: a.agent_id, incumplido: '1' })}>{a.sla_breaches}</EnlaceARuta> : 0}</StatusBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </TablaSimple>
            </div>
          )}
        </Section>
      </Card>
      )}
    </div>
  )
}
