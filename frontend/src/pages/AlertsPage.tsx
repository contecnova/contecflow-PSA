import { useState, type ReactNode } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { useToast } from '../context/ToastContext'
import { alertsApi, type PathId } from '../services/api'
import type { Alerta } from '../services/api/tipos-documentos'
import { BarraDeFiltros, Button, EmptyState, Tabs, KpiCard, Cargando, Segmentado } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { rutaDeFicha } from '../components/fichas/rutas'
import SmartAlertsPanel from '../components/bi/SmartAlertsPanel'
import {
  Bell, ExternalLink, Brain, Zap, CheckCircle2, Check, Flame, AlertTriangle, Wallet, Settings, Siren, CalendarClock,
  Lock, Timer, ClipboardList, AlertOctagon, Info, Gauge, Briefcase,
} from 'lucide-react'
import { fmtRelative, fmtNumber, extractErr } from '../utils/helpers'
import { useAuth } from '../context/AuthContext'
import { useAppT } from '../i18n/AppLangContext'
import { POLL_FREQUENT_MS } from '../constants/timings'
import { queryKeys } from '../constants/queryKeys'
import './AlertsPage.css'

type Alert = Alerta

function alertSourceUrl(alert: Alert) {
  if (alert.task?.id) return rutaDeFicha('tarea', alert.task.id)
  if (alert.project?.id) return rutaDeFicha('proyecto', alert.project.id)
  const t = alert.alert_type
  if (t === 'task_blocked' || t === 'hours_deviation') return '/tasks'
  if (t === 'overload' || t === 'burnout_risk' || t === 'no_imputation') return '/team-dashboard'
  return null
}

// Los colores de cada severidad viven en AlertsPage.css (.alr-sev--*).
const SEVERITY_CONFIG = {
  critical: { label: 'alerts.severity_critical' },
  warning:  { label: 'alerts.severity_warning' },
  info:     { label: 'alerts.severity_info' },
}

const TYPE_ICONS: Record<string, ReactNode> = {
  overload: <Flame size={16} />,
  burnout_risk: <AlertTriangle size={16} />,
  budget_exceeded: <Wallet size={16} />,
  automation: <Settings size={16} />,
  budget_critical: <Siren size={16} />,
  deadline_risk: <CalendarClock size={16} />,
  project_risk: <Gauge size={16} />,
  task_blocked: <Lock size={16} />,
  hours_deviation: <Timer size={16} />,
  no_imputation: <ClipboardList size={16} />,
  // PENDIENTE 75 (docs/FDE.md §3): la salud de una cuenta FDE pasa a rojo.
  fde_account_red: <Briefcase size={16} />,
}

export default function AlertsPage(): JSX.Element {
  const t = useAppT()
  // La unidad viene de Ajustes → Alertas: «days» se traduce, el resto («%») va tal cual.
  const unidad = (u?: string | null) => (u === 'days' ? ` ${t('alerts.dias')}` : u || '')
  // Tipos conocidos traducidos; uno nuevo del backend se enseña tal cual.
  const tipoAlerta = (tipo: string) => (tipo in TYPE_ICONS ? t(`alerts.alert_type_${tipo}`) : tipo)
  const { puede } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const navigate = useNavigate()
  const [tab, setTab] = useState<string>('operational')

  const [resueltas, setResueltas] = useState(false)
  const [severidad, setSeveridad] = useState<string | null>(null)
  const { data: alerts = [], isLoading } = useQuery<Alert[]>({
    queryKey: ['alerts-page', resueltas],
    queryFn: () => alertsApi.list({ resolved: resueltas }).then(r => r.data),
    refetchInterval: POLL_FREQUENT_MS,
    enabled: tab === 'operational',
  })

  const { mutate: runEngine, isPending: running } = useMutation({
    mutationFn: () => alertsApi.run(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['alerts-page'] }),
    onError: e => toast.error(extractErr(e, t('alerts.generic_error'))),
  })

  const { mutate: resolve } = useMutation({
    mutationFn: (id: PathId) => alertsApi.resolve(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['alerts-page'] }); qc.invalidateQueries({ queryKey: queryKeys.alerts.count() }) },
    onError: e => toast.error(extractErr(e, t('alerts.generic_error'))),
  })

  const { mutate: markRead } = useMutation({
    mutationFn: (id: PathId) => alertsApi.read(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['alerts-page'] }); qc.invalidateQueries({ queryKey: queryKeys.alerts.count() }) },
    onError: e => toast.error(extractErr(e, t('alerts.generic_error'))),
  })

  const unread = alerts.filter((a) => !a.is_read).length
  const bySeverity: Record<string, Alert[]> = {
    critical: alerts.filter((a) => a.severity === 'critical'),
    warning:  alerts.filter((a) => a.severity === 'warning'),
    info:     alerts.filter((a) => a.severity === 'info'),
  }

  const visibles = severidad ? bySeverity[severidad] ?? [] : alerts
  // Pulsar una cifra filtra la lista; volver a pulsarla la quita.
  const filtrar = (s: string) => setSeveridad(v => (v === s ? null : s))

  return (
    <PageShell>
      <PageHeader
        icon={<Bell />}
        title={t('alerts.title')}
        subtitle={tab === 'operational'
          ? t('alerts.subtitle_active_unread', { active: alerts.length, unread })
          : t('alerts.subtitle_smart')}
        actions={
          tab === 'operational' && puede('org.administrar') && (
            <Button onClick={() => runEngine()} disabled={running} loading={running} icon={<Zap />}>
              {running ? t('alerts.running_engine') : t('alerts.run_engine')}
            </Button>
          )
        }
        showListExport={tab === 'operational' && alerts.length > 0}
        exportTargetSelector='[data-export-table="alerts-list"]'
        exportFilePrefix='alerts'
      />

      <Tabs
        items={[
          { id: 'operational', label: t('alerts.tab_operational'), icon: <Bell size={14} />, count: alerts.length || undefined },
          { id: 'smart',       label: t('alerts.tab_smart'), icon: <Brain size={14} /> },
        ]}
        active={tab}
        onChange={setTab}
        ariaLabel={t('alerts.tabs_aria')}
      />

      {tab === 'smart' && <SmartAlertsPanel />}

      {tab === 'operational' && <>
      {/* Summary cards */}
      <div className="ds-grid-stats alr-summary">
        <KpiCard icon={<AlertOctagon />} label={t(SEVERITY_CONFIG.critical.label)} value={bySeverity.critical.length} danger={bySeverity.critical.length > 0} accent={severidad === 'critical'} onClick={() => filtrar('critical')} />
        <KpiCard icon={<AlertTriangle />} label={t(SEVERITY_CONFIG.warning.label)} value={bySeverity.warning.length} warning={bySeverity.warning.length > 0} accent={severidad === 'warning'} onClick={() => filtrar('warning')} />
        <KpiCard icon={<Info />} label={t(SEVERITY_CONFIG.info.label)} value={bySeverity.info.length} accent={severidad === 'info'} onClick={() => filtrar('info')} />
      </div>
      <BarraDeFiltros>
        <Segmentado aria-label={t('alerts.ver')} valor={resueltas ? 'resueltas' : 'abiertas'} onChange={v => { setResueltas(v === 'resueltas'); setSeveridad(null) }}
          opciones={[{ valor: 'abiertas', etiqueta: t('alerts.abiertas') }, { valor: 'resueltas', etiqueta: t('alerts.resueltas') }]} />
        {severidad && <Button size="sm" variant="ghost" onClick={() => setSeveridad(null)}>{t('alerts.quitar_filtro')}</Button>}
      </BarraDeFiltros>

      {isLoading ? (
        <Cargando texto={t('alerts.loading')} />
      ) : visibles.length === 0 ? (
        <div className="ds-card"><EmptyState icon={<CheckCircle2 />} title={t(resueltas ? 'alerts.sin_resueltas' : 'alerts.no_alerts')} description={resueltas || severidad ? undefined : t('alerts.empty_description')} /></div>
      ) : (
        <div data-export-table="alerts-list" className="u-stack-10">
          {visibles.map((alert) => {
            const sev = alert.severity && alert.severity in SEVERITY_CONFIG ? alert.severity : 'info'
            const sourceUrl = alertSourceUrl(alert)
            return (
              <div key={alert.id}
                className={`alr-item alr-sev--${sev}${alert.is_read ? ' is-read' : ''}${alert.is_resolved ? ' is-resolved' : ''}`}>
                {/* Dot */}
                <div className="alr-dot alr-dot--item" aria-hidden="true" />

                {/* Icon + content */}
                <div className="u-flex1-min0">
                  <div className="alr-item-head">
                    <div className="u-row-center-8">
                      <span className="alr-type-icon" aria-hidden="true">{TYPE_ICONS[alert.alert_type] || <Bell size={16} />}</span>
                      <div>
                        <div className="u-md-700">{alert.title}</div>
                        <div className="alr-meta">
                          {tipoAlerta(alert.alert_type)} · {fmtRelative(alert.created_at)}
                          {alert.project?.name && <span className="alr-meta-sep alr-meta-project">· <EnlaceAFicha tipo="proyecto" id={alert.project.id} nombre={alert.project.name} /></span>}
                          {alert.task && <span className="alr-meta-sep">· <EnlaceAFicha tipo="tarea" id={alert.task.id} codigo={alert.task.code} nombre={alert.task.title} /></span>}
                          {alert.user?.full_name && <span className="alr-meta-sep">· <EnlaceAFicha tipo="persona" id={alert.user.id} nombre={alert.user.full_name} /></span>}
                        </div>
                      </div>
                    </div>
                    <div className="alr-actions">
                      {sourceUrl && (
                        <Button variant="ghost" size="sm" icon={<ExternalLink />} onClick={() => navigate(sourceUrl)}>
                          {t('alerts.view_source')}
                        </Button>
                      )}
                      {!alert.is_read && !alert.is_resolved && (
                        <Button variant="secondary" size="sm" onClick={() => markRead(alert.id)}>
                          {t('alerts.mark_as_read')}
                        </Button>
                      )}
                      {puede('alertas.ver') && !alert.is_resolved && (
                        <Button variant="secondary" size="sm" icon={<Check />} onClick={() => resolve(alert.id)}>
                          {t('alerts.resolve')}
                        </Button>
                      )}
                    </div>
                  </div>
                  {alert.description && (
                    <p className="alr-desc">{alert.description}</p>
                  )}
                  {alert.value !== null && alert.threshold !== null && (
                    <div className="alr-values">
                      <span className="alr-value">
                        {fmtNumber(alert.value, 0)}{unidad(alert.unit)}
                      </span>
                      <span className="u-text3"> / {t('alerts.threshold_label')} {fmtNumber(alert.threshold, 0)}{unidad(alert.unit)}</span>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
      </>}
    </PageShell>
  )
}
