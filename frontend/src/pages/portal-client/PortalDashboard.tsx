/**
 * PortalDashboard – pizarra del cliente totalmente rediseñada.
 *
 * Combina datos de varios endpoints existentes para mostrar métricas que
 * realmente importan al cliente: salud del proyecto, progreso, presupuesto,
 * calidad (UAT), service desk + SLA, factura­ción y acciones pendientes.
 */
import { type CSSProperties, type ReactNode, useState, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { LayoutDashboard, Activity, Clock, CheckCircle2, AlertTriangle, Wallet, Receipt, FileSignature, FlaskConical, Lightbulb, Headphones, TrendingUp, ArrowRight, CalendarDays, Target, Zap, ShieldCheck, TimerReset, ThumbsUp, FolderOpen, Pin } from 'lucide-react'
import { useIdiomaDelPortal, CLIENT_API, useLang, useClientAuth, rellenar, Badge, type SesionDeCliente } from './portalClientContext'
import { PortalPageHeader, PortalCard, PortalKpi, PortalSection, PortalEmpty, PortalProgress, PortalBadge, PortalButton, PortalBanner, PortalDonut, PortalSpark, PortalBars, formatDuration, formatMoney, type PortalIcon, metaItems } from './PortalUI'
import { localeActivo, fmtDate, fmtDateTime } from '../../utils/helpers'
import { tonoDe } from '../../utils/umbrales'
import type { ApiError } from '../../services/api'
import { STALE_DEFAULT_MS, STALE_SHORT_MS } from '../../constants/timings'
import TraduccionAutomatica from './TraduccionAutomatica'
import { px } from '../../utils/estilos'
import { Pulsable } from '../../components/ui'
import { type DashAnnouncement, type DashDocument, type DashFeatureRequest, type DashInvoice, type DashSurvey, type DashTicket, type DashUat, type PortalDashboardData, type PortalProjectFull } from './PortalDashboardTipos'
import { DataRow, MetricBlock, QuickLink } from './PortalDashboardPiezas'
import { calcularPanelDelPortal } from './PortalDashboardCalculos'
// 23-11-2026: este import se perdió al trocear el fichero y el panel salía sin estilos.
import './PortalDashboard.css'

const SECTION_GAP = 24

// 23-11-2026: el proyecto elegido se recuerda en localStorage, que puede estar bloqueado: nunca debe tumbar el panel.
const CLAVE_PROYECTO = 'portal_selected_project'
const proyectoGuardado = {
  leer: (): string | null => { try { return localStorage.getItem(CLAVE_PROYECTO) } catch { /* accesorio: sin almacenamiento */ return null } },
  guardar: (id: string) => { try { localStorage.setItem(CLAVE_PROYECTO, id) } catch { /* accesorio: no se recuerda la elección */ } },
  borrar: () => { try { localStorage.removeItem(CLAVE_PROYECTO) } catch { /* accesorio: sin almacenamiento */ } },
}

/**
 * `bajoLaCabecera` (PENDIENTE 152, 22-12-2026): lo que va justo debajo de la cabecera del inicio, como la guía de
 * «Primeros pasos». Antes se pintaba encima de la cabecera y el saludo quedaba debajo de la guía.
 */
export function PortalDashboard({ onNavigate, bajoLaCabecera }: { onNavigate?: (section: string) => void; bajoLaCabecera?: ReactNode }) {
  const traducir = useLang()
  const t = useLang()
  const idioma = useIdiomaDelPortal()
  const tf = (k: string, v?: Record<string, string | number | null | undefined>) => rellenar(t(k), v)
  const { client, isReady }: Partial<SesionDeCliente> = useClientAuth() ?? {}
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(
    () => proyectoGuardado.leer() || null
  )

  const allowedProjectIds = Array.isArray(client?.project_ids)
    ? client.project_ids.filter(Boolean) : []
  const hasList = isReady && allowedProjectIds.length > 0
  const valid = selectedProjectId && (!hasList || allowedProjectIds.includes(selectedProjectId))
  const effectiveProjectId = valid ? selectedProjectId : null

  useEffect(() => {
    if (!isReady || !selectedProjectId || !hasList || valid) return
    proyectoGuardado.borrar()
    setSelectedProjectId(null)
  }, [hasList, valid, isReady, selectedProjectId])

  const params = effectiveProjectId ? { project_id: effectiveProjectId } : {}

  const { data: dash, isLoading } = useQuery<PortalDashboardData, ApiError>({
    queryKey: ['portal-dashboard', effectiveProjectId],
    enabled: isReady,
    queryFn: async () => {
      try {
        const r = await CLIENT_API.get('/portal/dashboard', { params })
        return r.data
      } catch (e) {
        if ((e as ApiError)?.response?.status === 403 && effectiveProjectId) {
          proyectoGuardado.borrar()
          setSelectedProjectId(null)
          const fb = await CLIENT_API.get('/portal/dashboard')
          return fb.data
        }
        throw e
      }
    },
    retry: (n, e) => e?.response?.status !== 403 && n < 2,
    refetchOnWindowFocus: false,
  })

  // Datos auxiliares (sólo si tenemos proyecto)
  const projReady = !!dash?.project?.id
  const { data: projectFull } = useQuery<PortalProjectFull>({
    queryKey: ['portal-dashboard-project'],
    queryFn: () => CLIENT_API.get('/portal/project').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: invoices = [] } = useQuery<DashInvoice[]>({
    queryKey: ['portal-dashboard-invoices'],
    queryFn: () => CLIENT_API.get('/portal/invoices').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: tickets = [] } = useQuery<DashTicket[]>({
    queryKey: ['portal-dashboard-tickets'],
    queryFn: () => CLIENT_API.get('/sd/tickets/client/my').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: uats = [] } = useQuery<DashUat[]>({
    queryKey: ['portal-dashboard-uat'],
    queryFn: () => CLIENT_API.get('/portal/uat').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: frs = [] } = useQuery<DashFeatureRequest[]>({
    queryKey: ['portal-dashboard-frs'],
    queryFn: () => CLIENT_API.get('/portal/feature-requests').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: docs = [] } = useQuery<DashDocument[]>({
    queryKey: ['portal-dashboard-docs'],
    queryFn: () => CLIENT_API.get('/portal/documents').then(r => r.data),
    enabled: projReady, staleTime: STALE_SHORT_MS,
  })
  const { data: announcements = [] } = useQuery<DashAnnouncement[]>({
    queryKey: ['portal-dashboard-anns', idioma],
    queryFn: () => CLIENT_API.get('/sd/announcements', { params: { lang: idioma } }).then(r => r.data),
    enabled: projReady, staleTime: STALE_DEFAULT_MS,
  })
  const { data: surveys = [] } = useQuery<DashSurvey[]>({
    queryKey: ['portal-dashboard-surveys'],
    queryFn: () => CLIENT_API.get('/portal/surveys').then(r => r.data),
    enabled: projReady, staleTime: STALE_DEFAULT_MS,
  })

  // Loading skeleton
  if (isLoading) {
    return (
      <div>
        <PortalPageHeader title={traducir('chat.loading')} icon={LayoutDashboard} />
        <div className="ds-grid-stats">
          {Array.from({ length: 8 }).map((_, i) => (
            <PortalCard key={i} className="portal-dashboard-tarjeta-cargando">{null}</PortalCard>
          ))}
        </div>
      </div>
    )
  }
  if (!dash) return null

  // Project picker
  if (dash.needs_project_selection) {
    return (
      <div>
        <PortalPageHeader
          title={tf('pdash_welcome', { name: client?.full_name?.split(' ')[0] || '' })}
          subtitle={tf('pdash_pick_project', { n: dash.projects?.length || 0 })}
          icon={FolderOpen}
        />
        {bajoLaCabecera && <div className="portal-dashboard-bajo-cabecera">{bajoLaCabecera}</div>}
        <div className="portdash-rejilla-proyectos">
          {(dash.projects || []).map(p => (
            <PortalCard key={p.id} onClick={() => { setSelectedProjectId(p.id); proyectoGuardado.guardar(p.id) }}>
              <div className="portdash-codigo-proyecto">{p.code}</div>
              <div className="portdash-nombre-proyecto">{p.name}</div>
              <Badge status={p.status} />
            </PortalCard>
          ))}
        </div>
      </div>
    )
  }

  if (!dash.project) {
    return (
      <div>
        <PortalPageHeader title={traducir('portaldashboard.sin_proyecto_asignado')} icon={FolderOpen} />
        {bajoLaCabecera && <div className="portal-dashboard-bajo-cabecera">{bajoLaCabecera}</div>}
        <PortalEmpty
          icon={FolderOpen}
          title={traducir('portaldashboard.aun_no_tienes_acceso_a_ningun_proyecto')}
          description={dash.message || t('pdash_no_project_desc')}
        />
      </div>
    )
  }

  // ── Derived metrics ────────────────────────────────────────────────────────
  const project = dash.project
  const {
    kpis,
    sd,
    milestones,
    umbrales,
    horizonteHitos,
    hitoInminente,
    today,
    totalDays,
    elapsedDays,
    remainingDays,
    timePct,
    budgetPct,
    burnRate,
    burnRisk,
    spi,
    milestonesDone,
    milestonesTotal,
    milestonesPct,
    upcomingMilestones,
    delTotal,
    delAccepted,
    delDelivered,
    delRejected,
    delPlanned,
    uatPassed,
    uatFailed,
    uatPending,
    uatPassPct,
    uatOverdue,
    uatIssues,
    ticketsOpen,
    ticketsResolved,
    ticketsByPriority,
    ticketsByType,
    slaCompliance,
    csat,
    ticketTrend,
    invoicesPending,
    invoicesAwaiting,
    totalBilled,
    totalPaid,
    totalOverdue,
    collectionPct,
    currency,
    docsToSign,
    frsAwaitDecision,
    ticketsPendingClient,
    ticketsCSATPending,
    uatToRun,
    actionItems,
    totalActions,
    activity,
  } = calcularPanelDelPortal({ dash, project, projectFull, invoices, tickets, uats, frs, docs, surveys, t })

  // Helper navigation
  const go = (s: string) => onNavigate?.(s)

  // Active outage banners
  const outages = announcements.filter(a => a.show_to_clients && a.type === 'outage')

  // Multi-project switcher
  const showProjectSwitcher = ((client?.projects?.length ?? 0) > 1 || (client?.project_ids?.length ?? 0) > 1)

  return (
    <div>
      <PortalPageHeader
        title={tf('pdash_hello', { name: client?.full_name?.split(' ')[0] || '' })}
        subtitle={tf('pdash_summary_of', { name: project.name })}
        icon={LayoutDashboard}
        meta={metaItems([
          project.code && { icon: <Pin size={12} />, value: project.code, color: 'var(--accent)' },
          { icon: <CalendarDays size={12} />, value: today.toLocaleDateString(localeActivo(), { weekday: 'long', day: 'numeric', month: 'long' }) },
          remainingDays != null && remainingDays >= 0 && { icon: <Clock size={12} />, value: tf('pdash_days_left', { n: remainingDays }), color: remainingDays < 14 ? 'var(--warning)' : 'var(--text-2)' },
          remainingDays != null && remainingDays < 0 && { icon: <AlertTriangle size={12} />, value: tf('pdash_days_overdue', { n: Math.abs(remainingDays) }), color: 'var(--danger)' },
        ])}
        actions={
          showProjectSwitcher ? (
            <PortalButton variant="secondary" size="sm" icon={<FolderOpen />}
              onClick={() => { setSelectedProjectId(null); proyectoGuardado.borrar() }}>
              {traducir('portaldashboard.cambiar_proyecto')}
            </PortalButton>
          ) : null
        }
      />
      {bajoLaCabecera && <div className="portal-dashboard-bajo-cabecera">{bajoLaCabecera}</div>}

      {/* Outages */}
      {/* 16-11-2026: con la marca «Traducido automáticamente» si el servidor lo tradujo. */}
      {outages.map(a => (
        <TraduccionAutomatica key={a.id} item={a}>
          {texto => (
            <PortalBanner tone="danger" icon={<AlertTriangle size={18} />}
              title={texto('title', a.title)} body={texto('body', a.body)} />
          )}
        </TraduccionAutomatica>
      ))}

      {/* ── Action items hero ─────────────────────────────────────────── */}
      {totalActions > 0 && (
        <PortalCard accent className="portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
          <div className="portdash-cabecera-proyecto">
            <div className="u-row-center-12">
              <div className="portdash-icono-destacado"><Zap size={18} /></div>
              <div>
                <div className="portdash-cifra-grande">
                  {traducir('portaldashboard.acciones_pendientes', { n: totalActions })}
                </div>
                <div className="u-text2-sm">
                  {traducir('portaldashboard.estos_son_los_puntos_donde_el_proyecto')}
                </div>
              </div>
            </div>
          </div>
          <div className="portdash-rejilla-indicadores">
            {actionItems.map((it, i) => {
              const Icon = it.icon
              return (
                <Pulsable key={i} onClick={() => go(it.target)} className="ds-card ds-card--inset portdash-tarjeta-fila">
                  <div className={`portdash-icono-aviso ${it.tone === 'warning' ? 'portal-dashboard-insignia-aviso' : 'portal-dashboard-insignia-acento'}`}><Icon size={15} /></div>
                  <div className="u-flex1-min0">
                    <div className="u-sm-700">
                      <span className={`portdash-numero-tabular ${it.tone === 'warning' ? 'portal-dashboard-texto-aviso' : 'portal-dashboard-texto-acento'}`}>{it.count}</span> {it.label}
                    </div>
                  </div>
                  <ArrowRight size={14} aria-hidden="true" className="portal-dashboard-flecha" />
                </Pulsable>
              )
            })}
          </div>
        </PortalCard>
      )}

      {/* ── KPI grid ───────────────────────────────────────────────────── */}
      <div className="ds-grid-stats portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalKpi
          icon={Activity} tone="accent"
          onClick={() => go('roadmap')}
          label={traducir('portaldashboard.avance_temporal')}
          value={`${timePct}%`}
          sub={remainingDays != null ? (remainingDays >= 0 ? tf('pdash_days_to_delivery', { n: remainingDays }) : tf('pdash_days_past', { n: Math.abs(remainingDays) })) : t('pdash_no_dates')}
          footer={<PortalProgress value={timePct} color="var(--accent)" />}
        />
        {/* PENDIENTE 17 (06-12-2026): el presupuesto solo con `can_view_budget` (el servidor ya no lo manda sin él). */}
        {client?.can_view_budget && (
          <PortalKpi
            icon={Wallet}
            onClick={() => go('proyecto')}
            tone={tonoDe('presupuesto', budgetPct, umbrales)}
            label={traducir('uikit.presupuesto')}
            value={`${budgetPct}%`}
            sub={kpis.budget_total ? `${(kpis.budget_spent || 0).toLocaleString(localeActivo())}h / ${kpis.budget_total.toLocaleString(localeActivo())}h` : t('pdash_no_budget')}
            footer={<PortalProgress value={budgetPct} umbrales={umbrales} />}
          />
        )}
        <PortalKpi
          icon={Target} tone="accent"
          onClick={() => go('roadmap')}
          label={traducir('portaldashboard.hitos_completados')}
          value={`${milestonesDone}/${milestonesTotal}`}
          sub={tf('pdash_pct_of_plan', { n: milestonesPct })}
          footer={<PortalProgress value={milestonesPct} color="var(--accent)" />}
        />
        <PortalKpi
          icon={CheckCircle2}
          onClick={() => go('roadmap')}
          tone={delAccepted === delTotal && delTotal > 0 ? 'success' : 'default'}
          label={traducir('portaldashboard.entregables_aceptados')}
          value={`${delAccepted}/${delTotal}`}
          sub={tf('pdash_del_sub', { delivered: delDelivered, rejected: delRejected })}
        />
        <PortalKpi
          icon={FlaskConical}
          onClick={() => go('uat')}
          tone={uatPassPct >= 80 ? 'success' : uatPassPct >= 50 ? 'warning' : 'danger'}
          label={traducir('portaldashboard.uat_pasados')}
          value={`${uatPassPct}%`}
          sub={tf('pdash_uat_sub', { ok: uatPassed, ko: uatFailed, pending: uatPending })}
        />
        <PortalKpi
          icon={Headphones}
          onClick={() => go('support')}
          tone={ticketsOpen > 5 ? 'warning' : 'default'}
          label={traducir('bi.open_tickets')}
          value={ticketsOpen}
          sub={tf('pdash_tickets_sub', { closed: ticketsResolved, waiting: ticketsPendingClient })}
        />
        <PortalKpi
          icon={ShieldCheck}
          onClick={() => go('support')}
          tone={tonoDe('sla', slaCompliance, umbrales) ?? 'default'}
          label={traducir('reportes_presets.p14')}
          value={slaCompliance != null ? `${slaCompliance}%` : '—'}
          sub={tf('pdash_sla_sub', { resp: sd.response_breached_open || 0, resol: sd.resolution_breached_open || 0 })}
        />
        <PortalKpi
          icon={ThumbsUp}
          onClick={() => go('support')}
          tone={csat == null ? 'default' : csat >= 4 ? 'success' : csat >= 3 ? 'warning' : 'danger'}
          label={traducir('portaldashboard.satisfaccion_csat')}
          value={csat != null ? `${csat}/5` : '—'}
          sub={ticketsCSATPending ? tf('pdash_csat_pending', { n: ticketsCSATPending }) : t('pdash_csat_rated')}
        />
      </div>

      {/* ── Health & schedule ──────────────────────────────────────────── */}
      <div className="portdash-rejilla-kpis portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.salud_del_proyecto')} hint={t('pdash_health_hint')}>
            <div className="portdash-fila-resumen">
              <PortalDonut
                size={120} stroke={14}
                segments={[
                  { value: timePct,                       color: 'var(--accent)' },
                  { value: Math.max(0, 100 - timePct),    color: 'transparent' },
                ]}
                centerTop={`${timePct}%`}
                centerBottom={t('pdash_time')}
              />
              <div className="portdash-columna-proyecto">
                <DataRow label={traducir('bpm.inicio')} value={fmtDate(project.start_date)} />
                <DataRow label={traducir('project_detail.meta_end_planned')} value={fmtDate(project.end_date_planned)} />
                <DataRow label={traducir('portaldashboard.dias_transcurridos')} value={`${elapsedDays}${totalDays ? ` / ${totalDays}` : ''}`} />
                <DataRow label={traducir('portaldashboard.spi_eficiencia')} value={spi != null ? spi : '—'}
                  tone={spi == null ? 'default' : spi >= 1 ? 'success' : spi >= 0.85 ? 'warning' : 'danger'}
                  hint={spi == null ? null : spi >= 1 ? t('pdash_on_time') : spi >= 0.85 ? t('pdash_spi_slight') : t('pdash_spi_risk')} />
                {client?.can_view_budget && <DataRow label={traducir('portaldashboard.burn_rate')} value={burnRate ? tf('pdash_hours_per_day', { n: burnRate.toLocaleString(localeActivo(), { maximumFractionDigits: 1 }) }) : '—'} />}
                {client?.can_view_budget && burnRisk != null && (
                  <DataRow label={traducir('portaldashboard.desviacion_proyectada')} value={`${burnRisk > 0 ? '+' : ''}${burnRisk}%`}
                    tone={burnRisk > 10 ? 'danger' : burnRisk > 0 ? 'warning' : 'success'}
                    hint={burnRisk > 10 ? t('pdash_burn_over') : burnRisk > 0 ? t('pdash_burn_warn') : t('pdash_burn_ok')} />
                )}
              </div>
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.proximos_hitos')} hint={t('pdash_next60', { n: horizonteHitos })}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('roadmap')} icon={<ArrowRight />}>{t('nav_roadmap')}</PortalButton>}>
            {upcomingMilestones.length === 0 ? (
              <PortalEmpty icon={CalendarDays} title={traducir('portaldashboard.no_hay_hitos_previstos_a_corto_plazo')} />
            ) : (
              <div className="u-stack-10">
                {upcomingMilestones.map(m => {
                  const tone = m.days < 0 ? 'danger' : m.days < hitoInminente ? 'warning' : 'accent'
                  return (
                    <div key={m.id} className="u-row-center-12">
                      <div className={`portdash-icono-dias portal-dashboard-dias portal-dashboard-dias--${tone}`}>{m.days < 0 ? '!' : m.days}</div>
                      <div className="u-flex1-min0">
                        <div className="portdash-nombre-hito">{m.name}</div>
                        <div className="u-text3-xs">
                          {fmtDate(m.due_date)} · {m.days < 0 ? tf('pdash_overdue_ago', { n: Math.abs(m.days) }) : m.days === 0 ? t('pdash_today') : tf('pdash_in_days', { n: m.days })}
                          {m.billing_pct ? ` · ${tf('pdash_billing_pct', { n: m.billing_pct })}` : ''}
                        </div>
                      </div>
                      <PortalBadge tone={tone}>{m.days < 0 ? t('pdash_badge_overdue') : m.days < hitoInminente ? t('pdash_badge_soon') : t('pdash_on_time')}</PortalBadge>
                    </div>
                  )
                })}
              </div>
            )}
          </PortalSection>
        </PortalCard>
      </div>

      {/* ── Delivery quality (UAT + Deliverables) ──────────────────────── */}
      <div className="portdash-rejilla-kpis portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.calidad_de_entrega')}
            hint={t('pdash_quality_hint')}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('uat')} icon={<ArrowRight />}>{t('nav_uat')}</PortalButton>}>
            <div className="portdash-fila-resumen-ancha">
              <PortalDonut
                size={120} stroke={14}
                segments={[
                  { value: uatPassed, color: 'var(--success)' },
                  { value: uatPending, color: 'var(--accent)' },
                  { value: uatFailed, color: 'var(--danger)' },
                ]}
                centerTop={`${uatPassPct}%`}
                centerBottom={t('pdash_passed')}
              />
              <div className="portdash-columna-hito">
                <DataRow label={traducir('portaldashboard.sesiones_aprobadas')} value={uatPassed} tone="success" />
                <DataRow label={traducir('portaldashboard.en_curso_pendientes')} value={uatPending} tone="accent" />
                <DataRow label={traducir('portaldashboard.sesiones_rechazadas')} value={uatFailed} tone={uatFailed ? 'danger' : 'default'} />
                <DataRow label={traducir('portaldashboard.vencidas')} value={uatOverdue} tone={uatOverdue ? 'warning' : 'default'} />
                <DataRow label={traducir('portaldashboard.defectos_abiertos')} value={uatIssues} tone={uatIssues ? 'warning' : 'default'} />
              </div>
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.estado_de_entregables')} hint={tf('pdash_deliverables_total', { n: delTotal })}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('roadmap')} icon={<ArrowRight />}>{traducir('portaldashboard.ver_roadmap')}</PortalButton>}>
            {delTotal === 0 ? (
              <PortalEmpty icon={CheckCircle2} title={traducir('portaldashboard.todavia_no_se_han_definido_entregables')} />
            ) : (
              <PortalBars items={[
                { label: t('pdash_del_accepted'),  value: delAccepted,  color: 'var(--success)' },
                { label: t('pdash_del_delivered'), value: delDelivered, color: 'var(--accent)' },
                { label: t('pdash_del_planned'),   value: delPlanned,   color: 'var(--text-3)' },
                { label: t('pdash_del_rejected'),  value: delRejected,  color: 'var(--danger)' },
              ]} />
            )}
          </PortalSection>
        </PortalCard>
      </div>

      {/* ── Service desk ───────────────────────────────────────────────── */}
      <div className="portdash-rejilla-kpis portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.service_desk_sla')} hint={t('pdash_sd_hint')}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('support')} icon={<ArrowRight />}>{traducir('search_page.tickets')}</PortalButton>}>
            <div className="portdash-rejilla-paneles">
              <PortalBars items={[
                { label: t('pdash_p1'), value: ticketsByPriority.p1_critical, color: 'var(--danger)' },
                { label: t('pdash_p2'), value: ticketsByPriority.p2_high,     color: 'var(--orange)' },
                { label: t('pdash_p3'), value: ticketsByPriority.p3_medium,   color: 'var(--warning)' },
                { label: t('pdash_p4'), value: ticketsByPriority.p4_low,      color: 'var(--success)' },
              ]} />
              <PortalBars items={[
                { label: t('pdash_type_incident'), value: ticketsByType.incident,        color: 'var(--danger)' },
                { label: t('pdash_type_request'),  value: ticketsByType.service_request, color: 'var(--accent)' },
                { label: t('pdash_type_change'),   value: ticketsByType.change,          color: 'var(--warning)' },
                { label: t('pdash_type_question'), value: ticketsByType.question,        color: 'var(--text-3)' },
              ]} />
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.tiempos_de_respuesta_y_resolucion')} hint={t('pdash_times_hint')}>
            <div className="portdash-rejilla-paneles-inferior">
              <MetricBlock icon={TimerReset} label={traducir('portaldashboard.1_respuesta_media')} value={formatDuration(sd.avg_first_response_minutes)} tone="accent" />
              <MetricBlock icon={Clock}       label={traducir('portaldashboard.resolucion_media')}   value={formatDuration(sd.avg_resolution_minutes)}     tone="success" />
            </div>
            <DataRow label={traducir('reportes_presets.p14')} value={slaCompliance != null ? `${slaCompliance}%` : '—'} tone={tonoDe('sla', slaCompliance, umbrales) ?? 'default'} />
            <DataRow label={traducir('portaldashboard.riesgo_sla_respuesta')} value={sd.response_breached_open || 0} tone={sd.response_breached_open ? 'danger' : 'default'} />
            <DataRow label={traducir('portaldashboard.riesgo_sla_resolucion')} value={sd.resolution_breached_open || 0} tone={sd.resolution_breached_open ? 'danger' : 'default'} />
            <DataRow label={traducir('grc.retencion_tipo_tickets')} value={ticketsResolved} tone="default" />
          </PortalSection>
        </PortalCard>
      </div>

      {/* ── Trend & ageing ─────────────────────────────────────────────── */}
      <div className="portdash-rejilla-kpis portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.tendencia_de_tickets')} hint={t('pdash_last12')}>
            <div className="portdash-fila-cifras">
              <div className="u-flex1">
                <PortalSpark values={ticketTrend} width={280} height={56} color="var(--accent)" />
                <div className="portdash-fila-extremos">
                  <span>{traducir('portaldashboard.hace_12_sem')}</span>
                  <span>{traducir('portaldashboard.esta_semana')}</span>
                </div>
              </div>
              <div className="portdash-columna-estrecha">
                <DataRow label={traducir('portaldashboard.total_12_sem')} value={ticketTrend.reduce((s, n) => s + n, 0)} />
                <DataRow label={traducir('portaldashboard.ultima_sem')} value={ticketTrend[ticketTrend.length - 1] || 0} />
                <DataRow label={traducir('portaldashboard.pico')} value={Math.max(...ticketTrend, 0)} />
              </div>
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.solicitudes_de_cambio_fr')} hint={t('pdash_frs_hint')}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('requests')} icon={<ArrowRight />}>{traducir('portaldashboard.ver_todas')}</PortalButton>}>
            <div className="portdash-fila-resumen-ancha">
              <PortalDonut
                size={110} stroke={12}
                segments={[
                  { value: frs.filter(f => f.status === 'new').length,        color: 'var(--text-3)' },
                  { value: frs.filter(f => f.status === 'reviewing').length,  color: 'var(--accent)' },
                  { value: frs.filter(f => f.status === 'estimated').length,  color: 'var(--warning)' },
                  { value: frs.filter(f => f.status === 'approved').length,   color: 'var(--success)' },
                  { value: frs.filter(f => f.status === 'rejected').length,   color: 'var(--danger)' },
                ]}
                centerTop={frs.length}
                centerBottom={t('pdash_total_short')}
              />
              <div className="portdash-columna-hito">
                <DataRow label={traducir('portaldashboard.nuevas_en_revision')} value={frs.filter(f => ['new', 'reviewing'].includes(f.status)).length} />
                <DataRow label={traducir('portaldashboard.con_presupuesto')} value={frs.filter(f => f.status === 'estimated').length} tone="warning" />
                <DataRow label={traducir('approvals.approved')} value={frs.filter(f => f.status === 'approved').length} tone="success" />
                <DataRow label={traducir('approvals.rejected')} value={frs.filter(f => f.status === 'rejected').length} tone="default" />
                <DataRow label={traducir('portaldashboard.esperan_tu_decision')} value={frsAwaitDecision.length} tone={frsAwaitDecision.length ? 'warning' : 'default'} />
              </div>
            </div>
          </PortalSection>
        </PortalCard>
      </div>

      {/* ── Financial ──────────────────────────────────────────────────── */}
      <div className="portdash-rejilla-kpis portal-dashboard-tarjeta-margen-dinamico" style={{ '--portal-dashboard-margin-bottom': px(SECTION_GAP) } as CSSProperties}>
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.facturacion')} hint={tf('pdash_invoices_hint', { n: invoices.length, currency })}
            action={<PortalButton variant="ghost" size="sm" onClick={() => go('invoices')} icon={<ArrowRight />}>{traducir('portaldashboard.ver_facturas')}</PortalButton>}>
            <div className="portdash-fila-resumen">
              <PortalDonut
                size={120} stroke={14}
                segments={[
                  { value: totalPaid, color: 'var(--success)' },
                  { value: invoicesPending.reduce((s, i) => s + Number(i.total || 0), 0), color: 'var(--warning)' },
                  { value: totalOverdue, color: 'var(--danger)' },
                ]}
                centerTop={`${collectionPct}%`}
                centerBottom={t('pdash_collected')}
              />
              <div className="portdash-columna-proyecto">
                <DataRow label={traducir('portaldashboard.facturado_total')} value={formatMoney(totalBilled, currency)} />
                <DataRow label={traducir('invoices.total_paid')} value={formatMoney(totalPaid, currency)} tone="success" />
                <DataRow label={traducir('uat.pending')} value={formatMoney(invoicesPending.reduce((s, i) => s + Number(i.total || 0), 0), currency)} tone="warning" />
                <DataRow label={traducir('alm.status_expired')} value={formatMoney(totalOverdue, currency)} tone={totalOverdue ? 'danger' : 'default'} />
                <DataRow label={traducir('portaldashboard.por_aprobar')} value={tf('pdash_n_invoices', { n: invoicesAwaiting.length })} tone={invoicesAwaiting.length ? 'warning' : 'default'} />
              </div>
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.proximas_facturaciones_por_hito')}
            hint={t('pdash_billing_ms_hint')}>
            {milestones.filter(m => m.billing_pct).slice(0, 5).length === 0 ? (
              <PortalEmpty icon={Receipt} title={traducir('portaldashboard.no_hay_facturacion_por_hito_configurada_en')} />
            ) : (
              <div className="u-stack-10">
                {milestones.filter(m => m.billing_pct).slice(0, 5).map(m => (
                  <div key={m.id} className="u-row-center-10">
                    <div className={`portdash-marcador-hito ${m.is_completed ? 'portal-dashboard-insignia-exito' : 'portal-dashboard-insignia-neutra'}`}>{m.is_completed ? <CheckCircle2 size={14} /> : <Pin size={14} />}</div>
                    <div className="u-flex1-min0">
                      <div className="u-sm-700">{m.name}</div>
                      <div className="u-text3-xs">{fmtDate(m.due_date)}</div>
                    </div>
                    <PortalBadge tone={m.is_completed ? 'success' : 'warning'}>{m.billing_pct}{traducir('portaldashboard.factura')}</PortalBadge>
                  </div>
                ))}
              </div>
            )}
          </PortalSection>
        </PortalCard>
      </div>

      {/* ── Recent activity + quick links ──────────────────────────────── */}
      <div className="portdash-rejilla-kpis">
        <PortalCard>
          <PortalSection title={traducir('portaldashboard.actividad_reciente')} hint={t('pdash_activity_hint')}>
            {activity.length === 0 ? (
              <PortalEmpty icon={Activity} title={traducir('portaldashboard.sin_actividad_reciente')} />
            ) : (
              <div className="portdash-columna">
                {activity.map((it, i) => {
                  const ICONS: Record<string, PortalIcon> = { deliverable: CheckCircle2, message: Headphones, uat: FlaskConical, fr: Lightbulb }
                  const Icon = ICONS[it.type ?? ''] || Activity
                  return (
                    <div className={`portdash-fila-actividad ${i < activity.length - 1 ? 'portal-dashboard-fila-con-separador' : 'portal-dashboard-fila-sin-separador'}`} key={i}>
                      <div className="portdash-icono-pequeno"><Icon size={14} /></div>
                      <div className="u-flex1-min0">
                        <div className="portdash-descripcion-aviso">{it.description}</div>
                        <div className="u-text3-xs-mt2">{it.date ? fmtDateTime(it.date) : ''}</div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </PortalSection>
        </PortalCard>

        <PortalCard>
          <PortalSection title={traducir('portaldashboard.atajos_rapidos')}>
            <div className="u-grid2-10">
              <QuickLink onClick={() => go('support')} icon={Headphones} label={traducir('portaldashboard.abrir_ticket')} hint={t('pdash_ql_support_hint')} />
              <QuickLink onClick={() => go('requests')} icon={Lightbulb} label={traducir('portaldashboard.pedir_cambio')} hint={t('pdash_ql_requests_hint')} />
              <QuickLink onClick={() => go('uat')} icon={FlaskConical} label={traducir('client_portal.stat_pending_uat')} hint={tf('pdash_ql_uat_hint', { n: uatToRun })} />
              <QuickLink onClick={() => go('documents')} icon={FileSignature} label={traducir('docs.titulo')} hint={tf('pdash_ql_docs_hint', { n: docsToSign.length })} />
              <QuickLink onClick={() => go('invoices')} icon={Receipt} label={traducir('nav.invoices')} hint={tf('pdash_ql_invoices_hint', { n: invoicesAwaiting.length })} />
              <QuickLink onClick={() => go('roadmap')} icon={TrendingUp} label={t('nav_roadmap')} hint={t('pdash_ql_roadmap_hint')} />
            </div>
          </PortalSection>
        </PortalCard>
      </div>
    </div>
  )
}

export default PortalDashboard
