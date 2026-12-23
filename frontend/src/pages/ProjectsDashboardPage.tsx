/**
 * ProjectsDashboardPage — panel de proyectos (/projects-dashboard).
 *
 * 16-11-2026: pasada de diseño. El título era «Cartera de Proyectos», igual que
 * /projects: ahora el del menú («Panel de proyectos»). KpiCard del kit (antes
 * la variante con borde superior de color), vacíos con EmptyState e icono
 * lucide (antes emoji desvaído) y el periodo con Tabs en una barra bajo la
 * cabecera (antes botones propios en la cabecera y «últimos N días» fijo en
 * castellano en el subtítulo). Proyectos críticos con StatusBadge.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { dashboardApi, analyticsApi, risksApi, projectsApi } from '../services/api'
import { Button, EmptyState, KpiCard, SelectorDePeriodo, Cargando } from '../components/ui'
import StatusBadge from '../components/ui/StatusBadge'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import {
  LayoutDashboard, Hexagon, Activity, AlertOctagon, Zap, AlertTriangle, ListTodo,
  AlertCircle, PieChart, BarChart3,
} from 'lucide-react'
import {
  COLOR, GaugeCard, BarRow, SectionCard, typePalette, KpiDelCatalogo,
} from '../components/dashboard/DashKit'
import { usePeriodo } from '../hooks/usePeriodo'
import { useTono } from '../hooks/useOrgSettings'
import { colorDeTono } from '../utils/umbrales'
import { SIN_HORA, codigoDeErrorDePeriodo } from '../utils/periodo'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import { colorDeEstado, etiquetaDeEstado } from '../constants/catalogos'
import { STALE_DEFAULT_MS } from '../constants/timings'
import type { FilaDeMetrica, KpisDelCuadroDeMando, SaludDeProyecto } from '../services/api/tipos-analitica'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import EnlaceARuta from '../components/fichas/EnlaceARuta'
import { useIr } from '../hooks/useIr'
import FiltroTipoDeCliente, { paramsDeTipo, type TipoDeCliente } from '../components/FiltroTipoDeCliente'
import './ProjectsDashboardPage.css'

// 19-11-2026: etiquetas y colores de estado de una sola fuente (`constants/catalogos.ts`).

export default function ProjectsDashboardPage() {
  const t = useAppT()
  const tono = useTono()
  const ir = useIr()
  const [enLista, setEnLista] = useState<'criticos' | 'riesgo'>('criticos')
  const [todos, setTodos] = useState(false)
  // Periodo libre (16-11-2026): antes 30/90/365 días propios. La métrica es por
  // día de calendario y sin serie: sin hora ni agrupación.
  const periodo = usePeriodo({ defecto: '30d', granularidades: SIN_HORA })
  const params = periodo.params

  // `/dashboard/projects-health` y `/dashboard/kpis` no filtran por fechas: son
  // la foto actual, y no dependen del periodo elegido.
  // Rev. 193: salud de los proyectos de clientes externos o de unidades internas.
  const [tipoCliente, setTipoCliente] = useState<TipoDeCliente>('')
  const { data: health = [], isLoading: lh } = useQuery<SaludDeProyecto[]>({
    queryKey: ['proj-dash-health', tipoCliente],
    queryFn: () => dashboardApi.projectsHealth(paramsDeTipo(tipoCliente)).then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  // PENDIENTE 138: total, activos y recuento por estado agregados en el servidor (antes, contando la lista entera).
  const { data: resumenDeProyectos } = useQuery({ queryKey: ['projects', 'resumen', {}], queryFn: () => projectsApi.resumen() })

  const { data: byTypeRaw, isLoading: lt, error: errorTipo } = useQuery<FilaDeMetrica[]>({
    queryKey: ['proj-dash-type', params],
    // Un periodo no válido (422 `periodo.*`) se explica en la página; el resto avisa por el toast global (23-11-2026).
    queryFn: () => analyticsApi.query('projects_by_type', { ...params }).then(r => r.data.rows),
    retry: false,
    staleTime: STALE_DEFAULT_MS,
  })
  const byType: FilaDeMetrica[] = byTypeRaw ?? []

  // 13-12-2026: los KPI globales exigen `panel.administrar`; sin él no se piden (antes un 403 y el toast «Acceso
  // denegado» a cada jefe de proyecto que abría su panel) y la tarjeta de tareas vencidas no sale con un 0 falso.
  const { puede } = useAuth()
  const veKpisGlobales = puede('panel.administrar')
  const { data: kpis } = useQuery<KpisDelCuadroDeMando | null>({
    queryKey: ['proj-dash-kpis'],
    queryFn: () => dashboardApi.kpis().then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
    enabled: veKpisGlobales,
  })

  const { data: risks = [] } = useQuery({
    queryKey: ['proj-dash-risks'],
    queryFn: () => risksApi.portfolioAll().then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  const errorDePeriodo = codigoDeErrorDePeriodo(errorTipo)

  const cabecera = (
    <PageHeader
      icon={<LayoutDashboard />}
      title={t('nav.projects_dashboard')}
      subtitle={t('projects_dashboard.subtitle')}
      showListExport={false}
    />
  )

  if (lh || lt) return (
    <PageShell>
      {cabecera}
      <Cargando />
    </PageShell>
  )

  const total = resumenDeProyectos?.total ?? 0
  const active = resumenDeProyectos?.activos ?? 0
  // 19-11-2026: el semáforo del presupuesto lo calcula el servidor (`budget_tone`,
  // UMBRAL_PRESUPUESTO_*); antes 100/80 aquí.
  const tonoPresupuesto = (p: SaludDeProyecto) => p.budget_tone ?? tono('presupuesto', p.budget_used_pct || 0)
  const isCrit = (p: SaludDeProyecto) => (p.schedule_deviation_days || 0) > 0 || tonoPresupuesto(p) === 'danger'
  const isWarn = (p: SaludDeProyecto) => !isCrit(p) && (tonoPresupuesto(p) === 'warning' || (p.alerts_count || 0) > 0)
  const criticos = health.filter(isCrit)
  const enRiesgo = health.filter(isWarn)
  const crit = criticos.length
  const warn = enRiesgo.length
  const verEnRiesgo = warn > 0 && (enLista === 'riesgo' || crit === 0)
  const listados = verEnRiesgo ? enRiesgo : criticos
  const mostrados = todos ? listados : listados.slice(0, 8)
  const ok = Math.max(health.length - crit - warn, 0)
  const onTimePct = health.length > 0 ? Math.round((ok / health.length) * 100) : 0
  const onTimeColor = onTimePct >= 80 ? COLOR.success : onTimePct >= 60 ? COLOR.warning : COLOR.danger

  const budgetTotal = Number(kpis?.total_budget) || 0
  const budgetSpent = Number(kpis?.total_spent) || 0
  const budgetPct = budgetTotal > 0 ? Math.round((budgetSpent / budgetTotal) * 100) : null
  const budgetColor = budgetPct == null ? COLOR.accent : colorDeTono(tono('presupuesto', budgetPct))

  const highRisks = risks.filter((r) => r.risk_level === 'high' || r.risk_level === 'critical').length
  const overdue = kpis?.tasks_overdue ?? 0

  const statusCounts: Record<string, number> = resumenDeProyectos?.por_estado ?? {}
  const statusRows = Object.entries(statusCounts)
    .sort((a, b) => b[1] - a[1])
    .map(([status, count]) => ({
      status,
      label: etiquetaDeEstado(t as never, status),
      count,
      color: colorDeEstado(status),
    }))

  const totalByType = byType.reduce((s, r) => s + (r.value || 0), 0)

  return (
    <PageShell>
      {cabecera}
      <div className="u-stack-16">
        <div className="ds-toolbar">
          <SelectorDePeriodo {...periodo.selector} sinGranularidad />
          <FiltroTipoDeCliente value={tipoCliente} onChange={setTipoCliente} />
        </div>
        {errorDePeriodo && (
          <EmptyState icon={<AlertTriangle />} title={t(`periodo_err.${errorDePeriodo.motivo}`, errorDePeriodo.params)} />
        )}

        {/* KPI row */}
        <div className="ds-grid-stats">
          <KpiCard icon={<Hexagon />} label={t('projects_dashboard.kpi_total')} value={total} onClick={ir('/projects')} />
          {/* D4: la cifra del catálogo (`proyectos_activos`), la misma que BI y Nexus; si no la sirve, la del panel. */}
          <KpiDelCatalogo icon={<Activity />} label={t('projects_dashboard.kpi_active')} respaldo={active} onClick={ir('/projects?status=active')}
            metrica={{ clave: 'proyectos_activos', origen: 'proyectos/activos' }} tono={() => ({ accent: true })} />
          <KpiCard icon={<AlertOctagon />} label={t('projects_dashboard.kpi_critical')} value={crit} danger={crit > 0}
            onClick={crit > 0 ? () => setEnLista('criticos') : undefined}
            sub={crit > 0 ? t('projects_dashboard.critical_sub_active') : t('projects_dashboard.critical_sub_none')} />
          <KpiCard icon={<Zap />} label={t('projects_dashboard.kpi_at_risk')} value={warn} warning={warn > 0}
            onClick={warn > 0 ? () => setEnLista('riesgo') : undefined}
            sub={t('projects_dashboard.at_risk_sub')} />
          <KpiCard icon={<AlertTriangle />} label={t('projects_dashboard.kpi_open_risks')} value={risks.length} onClick={ir('/risks')}
            danger={highRisks > 0} warning={highRisks === 0 && risks.length > 0}
            sub={highRisks > 0 ? `${highRisks} ${t('projects_dashboard.high_severity_sub')}` : undefined} />
          {kpis && <KpiCard icon={<ListTodo />} label={t('projects_dashboard.kpi_overdue_tasks')} value={overdue} warning={overdue > 0} onClick={ir('/tasks?view=list&overdue=1')} />}
        </div>

        {/* Gauges */}
        <div className="pdash-grid">
          <GaugeCard label={t('projects_dashboard.gauge_on_time')}
            value={onTimePct} color={onTimeColor}
            sub={onTimePct >= 80 ? t('projects_dashboard.excellent_performance') : onTimePct >= 60 ? t('projects_dashboard.acceptable') : t('projects_dashboard.needs_attention')} />
          {budgetPct != null && (
            <GaugeCard label={t('projects_dashboard.gauge_budget_usage')}
              value={budgetPct} color={budgetColor}
              sub={budgetPct > 90 ? t('projects_dashboard.budget_almost_depleted') : budgetPct > 70 ? t('projects_dashboard.budget_high_use') : t('projects_dashboard.budget_under_control')} />
          )}
        </div>

        {/* Charts */}
        <div className="pdash-rejilla-indicadores">
          <SectionCard title={t('projects_dashboard.section_by_type')}>
            {byType.length === 0
              ? <EmptyState icon={<PieChart />} title={t('projects_dashboard.no_type_data')} description={t('projects_dashboard.no_type_data_desc')} />
              : byType.map((row, i) => (
                  <BarRow key={row.label || i}
                    label={row.label || t('projects_dashboard.no_type')}
                    count={row.value || 0} total={totalByType}
                    color={typePalette[i % typePalette.length]} />
                ))
            }
          </SectionCard>

          <SectionCard title={t('projects_dashboard.section_by_status')}>
            {statusRows.length === 0
              ? <EmptyState icon={<BarChart3 />} title={t('projects_dashboard.no_status_data')} description={t('projects_dashboard.no_status_data_desc')} />
              : statusRows.map(row => (
                  <BarRow key={row.status}
                    label={<EnlaceARuta a={`/projects?status=${row.status}`}>{row.label}</EnlaceARuta>} count={row.count}
                    total={Math.max(total, 1)} color={row.color} />
                ))
            }
          </SectionCard>
        </div>

        {/* At-risk list */}
        {listados.length > 0 && (
          <SectionCard title={t(verEnRiesgo ? 'projects_dashboard.kpi_at_risk' : 'projects_dashboard.section_critical_projects')} badge={listados.length}>
            <div className="ds-stack-sm">
              {mostrados.map(p => {
                  const budPct = Math.round(p.budget_used_pct || 0)
                  const grave = budPct > 100
                  const RiskIcon = grave ? AlertOctagon : AlertCircle
                  return (
                    <div key={p.project_id} className={`ds-card--inset pdash-critico${grave ? ' pdash-critico--grave' : ''}`}>
                      <RiskIcon size={16} className="pdash-critico__icono" aria-hidden />
                      <div className="u-flex1-min0">
                        <div className="pdash-critico__nombre">
                          <EnlaceAFicha tipo="proyecto" id={p.project_id} codigo={p.project_code} nombre={p.project_name} />
                        </div>
                        <div className="ds-muted">
                          {t('projects_dashboard.budget_label')}: {budPct}% · {t('projects_dashboard.deviation_label')}: {(p.schedule_deviation_days ?? 0) > 0 ? t('projects_dashboard.desviacion_dias', { n: p.schedule_deviation_days ?? 0 }) : t('projects_dashboard.deviation_ok')}
                        </div>
                      </div>
                      <StatusBadge kind={grave ? 'danger' : 'warning'} caps={false}>{budPct}%</StatusBadge>
                    </div>
                  )
                })}
              {listados.length > 8 && (
                <div><Button size="sm" variant="ghost" aria-expanded={todos} onClick={() => setTodos(v => !v)}>
                  {todos ? t('projects_dashboard.ver_menos') : t('projects_dashboard.ver_todos', { n: listados.length })}
                </Button></div>
              )}
            </div>
          </SectionCard>
        )}
      </div>
    </PageShell>
  )
}
