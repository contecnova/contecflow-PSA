/**
 * BiGovernancePanel.jsx — BI Governance management.
 *
 * Endpoints:
 *   GET  /bi/governance/rules                    -> dict { policy_name: {policy_type, enabled, ...} }
 *   PATCH /bi/governance/rules                   merge update
 *   GET  /bi/governance/audit/access?desde&hasta|days -> { items: [{action, resource|dataset_id, user_id, accessed_at, ...}], count }
 *   GET  /bi/governance/overview                 -> overview snapshot
 */
import { etiquetaDeTipo } from '../../lib/legible'
import React, { type CSSProperties, useEffect, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { biCollaborationApi, biGovernanceAuditApi } from '../../services/api'
import type { AccesoBi as AuditEvent, ReglasDeGobiernoBi, ResumenDeGobiernoBi as OverviewData } from '../../services/api/tipos-grc'
import { useAppT } from '../../i18n/AppLangContext'
import { Shield, RefreshCw, Database, MessageCircle, Calendar, Zap, Clock, History, LayoutDashboard, ListChecks } from 'lucide-react'
import { Card, Button, Tabs, EmptyState, SelectorDePeriodo, Checkbox, Input, Cargando, UserSelect } from '../ui'
import { usePeriodo } from '../../hooks/usePeriodo'
import { CON_HORA, codigoDeErrorDePeriodo } from '../../utils/periodo'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import RefrescoDelPanel from './gobierno/RefrescoDelPanel'
import './BiGovernancePanel.css'
import { chipColor } from '../../utils/estilos'


// ── Overview structured renderer ──────────────────────────────────────────────

interface OverviewSectionProps {
  icon: React.ComponentType<{ size?: number | string; className?: string; style?: React.CSSProperties }>
  iconColor: string
  title: string
  children?: React.ReactNode
  badge?: React.ReactNode
}

function OverviewSection({ icon: Icon, iconColor, title, children, badge }: OverviewSectionProps) {
  return (
    <div className="ds-card ds-card--inset bigopa-tarjeta-resumen">
      <div className="bigopa-cabecera-panel">
        <div className="u-row-center-8">
          <Icon size={14} className="u-dato-color" style={{ '--dato-color': iconColor } as CSSProperties} />
          <span className="bigopa-rotulo-tarjeta">{title}</span>
        </div>
        {badge != null && badge}
      </div>
      {children}
    </div>
  )
}

interface MetricRowProps {
  label: string
  value: React.ReactNode
}

function MetricRow({ label, value }: MetricRowProps) {
  return (
    <div className="bigopa-fila-extremos">
      <span className="u-text3">{label}</span>
      <span className="bigopa-texto-derecha-destacado bi-governance-panel-texto-normal">{value}</span>
    </div>
  )
}

function OverviewView({ data }: { data?: OverviewData | null }) {
  const t = useAppT()
  const d: Partial<OverviewData> = data ?? {}
  const ts = d.timestamp || null
  const olap: Partial<OverviewData['olap']> = d.olap || {}
  const sched: Partial<OverviewData['scheduled_reports']> = d.scheduled_reports || {}
  const collab: Partial<OverviewData['collaboration']> = d.collaboration || {}
  const cache: Partial<OverviewData['cache_policy']> = d.cache_policy || {}

  const olapAvailable = !!olap.available
  const olapColor = olapAvailable ? 'var(--success)' : 'var(--danger)'
  const olapStaleness = olap.staleness_hours
  const stalenessColor = olapStaleness == null
    ? 'var(--text-3)'
    : olapStaleness < 6 ? 'var(--success)'
    : olapStaleness < 24 ? 'var(--warning)' : 'var(--danger)'

  const schedActive = sched.active || 0
  const schedError = sched.error || 0
  const schedColor = schedError > 0 ? 'var(--danger)' : schedActive > 0 ? 'var(--success)' : 'var(--text-3)'

  const unresolved = collab.unresolved_comments || 0
  const collabColor = unresolved > 10 ? 'var(--warning)' : unresolved > 0 ? 'var(--accent)' : 'var(--success)'

  return (
    <div className="u-stack-12">
      {/* Snapshot timestamp */}
      {ts && (
        <div className="bigopa-fila-metadatos">
          <Clock size={12} />
          {t('bigovernance.snapshot_generado')} <span className="u-text2">{fmtDateTime(ts)}</span>
        </div>
      )}

      <div className="bigopa-rejilla-resumen">
        {/* OLAP */}
        <OverviewSection
          icon={Database}
          iconColor={olapColor}
          title={t('bigovernance.almacen_olap')}
          badge={<span className="chip-dato" style={chipColor(olapColor)}>{olapAvailable ? t('bigovernance.disponible') : t('bigovernance.no_disponible')}</span>}
        >
          <MetricRow
            label={t('bigovernance.antiguedad')}
            value={olapStaleness == null
              ? '—'
              : <span className="bigopa-valor-negrita bi-governance-panel-valor-coloreado" style={{ '--bi-governance-panel-color': stalenessColor } as CSSProperties}>
                  {olapStaleness < 1 ? `${Math.round(olapStaleness * 60)}min` : `${olapStaleness}h`}
                </span>}
          />
        </OverviewSection>

        {/* Scheduled reports */}
        <OverviewSection
          icon={Calendar}
          iconColor={schedColor}
          title={t('bigovernance.reports_programados')}
          badge={<span className="chip-dato" style={chipColor(schedColor)}>{schedActive} {t('bigovernance.activos')}</span>}
        >
          <MetricRow label={t('bigovernance.activos_titulo')} value={schedActive} />
          <MetricRow
            label={t('bigovernance.con_error')}
            value={<span className={`bigopa-valor-negrita ${schedError > 0 ? 'bi-governance-panel-colaboracion-desactivada' : 'bi-governance-panel-colaboracion-activa'}`}>{schedError}</span>}
          />
        </OverviewSection>

        {/* Collaboration */}
        <OverviewSection
          icon={MessageCircle}
          iconColor={collabColor}
          title={t('bigovernance.colaboracion')}
          badge={<span className="chip-dato" style={chipColor(collabColor)}>{unresolved} {t('bigovernance.sin_resolver')}</span>}
        >
          <MetricRow
            label={t('bigovernance.comentarios_sin_resolver')}
            value={<span className="bigopa-valor-negrita bi-governance-panel-valor-coloreado" style={{ '--bi-governance-panel-color': collabColor } as CSSProperties}>{unresolved}</span>}
          />
        </OverviewSection>

        {/* Cache policy */}
        <OverviewSection
          icon={Zap}
          iconColor="var(--purple)"
          title={t('bigovernance.politica_de_cache_ttl')}
          badge={<span className="chip-dato" style={chipColor('var(--purple)')}>{cache.metric_count ?? 0} {t('bigovernance.metricas')}</span>}
        >
          <MetricRow label={t('bigovernance.ttl_por_defecto')} value={`${cache.default_ttl_seconds ?? '—'}s`} />
          <MetricRow label={t('bigovernance.ttl_minimo')} value={`${cache.min_ttl_seconds ?? '—'}s`} />
          <MetricRow label={t('bigovernance.ttl_maximo')} value={`${cache.max_ttl_seconds ?? '—'}s`} />
          <RefrescoDelPanel />
        </OverviewSection>
      </div>
    </div>
  )
}

/** Lo que se edita de las reglas: el PATCH acepta cualquier subconjunto. */
type Reglas = Partial<ReglasDeGobiernoBi>

export default function BiGovernancePanel() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [tab, setTab] = useState<string>('policies')
  // Periodo libre (16-11-2026): antes 7/30/60/90 días propio. Los accesos son
  // instantes (admite hora); prefijo propio porque vive dentro de otra página.
  const periodo = usePeriodo({ defecto: '30d', granularidades: CON_HORA, prefijo: 'biaud' })
  const auditDays = Math.max(1, Math.round((periodo.rango.hasta.getTime() - periodo.rango.desde.getTime()) / 86_400_000))
  const [auditUserFilter, setAuditUserFilter] = useState<string>('')
  const [auditUserName, setAuditUserName] = useState<string>('')

  const { data: policiesData, isLoading: policiesLoading } = useQuery({
    queryKey: ['bi-gov-policies'],
    queryFn: () => biCollaborationApi.governanceRules().then(r => r.data),
  })

  const { data: auditData, isLoading: auditLoading, refetch: refetchAudit, error: auditError } = useQuery({
    queryKey: ['bi-gov-audit', periodo.params, auditUserFilter],
    queryFn: () => biGovernanceAuditApi.getAccessHistory({ ...periodo.params, ...(auditUserFilter ? { user_id: auditUserFilter } : {}) }).then(r => r.data),
    // 23-11-2026: ya no se traga el error: los de periodo se pintan traducidos (auditErrorDePeriodo) y el resto avisa por el aviso global de consultas.
    enabled: tab === 'audit',
  })
  const auditErrorDePeriodo = codigoDeErrorDePeriodo(auditError)

  const { data: overviewData, isLoading: overviewLoading } = useQuery({
    queryKey: ['bi-gov-overview'],
    queryFn: () => biCollaborationApi.governanceOverview().then(r => r.data),
    enabled: tab === 'overview',
  })

  const [reglas, setReglas] = useState<Reglas>({})
  useEffect(() => { if (policiesData) setReglas(policiesData) }, [policiesData])
  const guardarReglas = useMutation({
    mutationFn: (r: Reglas) => biCollaborationApi.updateGovernanceRules(r).then(x => x.data),
    onSuccess: () => { toast.success(t('bigovernance.reglas_guardadas')); qc.invalidateQueries({ queryKey: ['bi-gov-policies'] }) },
    onError: (e: unknown) => toast.error(extractErr(e, t('bigovernance.error_guardar'))),
  })

  const auditItems = auditData?.items ?? []

  return (
    <Card className="bi-governance-panel-tarjeta">
      <div className="bigopa-fila-entre-extremos">
        <div className="u-row-center-8">
          <Shield size={18} className="bi-governance-panel-icono-titulo" />
          <h2 className="bigopa-titulo-panel">
            {t('bigovernance.titulo')}
          </h2>
        </div>
      </div>

      <Tabs
        items={[
          { id: 'policies',  label: t('bigovernance.reglas'), icon: <ListChecks size={14} /> },
          { id: 'audit',     label: t('bigovernance.tab_auditoria'), icon: <History size={14} /> },
          { id: 'overview',  label: t('bigovernance.tab_resumen'), icon: <LayoutDashboard size={14} /> },
        ]}
        active={tab}
        onChange={setTab}
        ariaLabel={t('bigovernance.titulo')}
      />

      {tab === 'policies' && (
        // Revisión 2026-11: antes había un «editor de políticas» que escribía
        // nombres libres en este mismo JSON; el servidor sólo guarda estas tres
        // reglas (las que usan las comprobaciones) y lo demás se perdía.
        <div>
          <div className="bigopa-fieldlabel2">{t('bigovernance.reglas_de_las_comprobaciones')}</div>
          {policiesLoading ? (
            <Cargando compacto />
          ) : (
            <div className="ui-rejilla-campos">
              <Input label={t('bigovernance.horas_max_olap')} type="number" aria-label={t('bigovernance.horas_max_olap')} min={1} max={240} value={reglas.olap_max_staleness_hours ?? ''} onChange={e => setReglas(r => ({ ...r, olap_max_staleness_hours: e.target.value === '' ? undefined : Number(e.target.value) }))} />
              <Input label={t('bigovernance.informes_en_error_max')} type="number" aria-label={t('bigovernance.informes_en_error_max')} min={0} max={100} value={reglas.max_error_reports ?? ''} onChange={e => setReglas(r => ({ ...r, max_error_reports: e.target.value === '' ? undefined : Number(e.target.value) }))} />
              <Checkbox className="bigopa-casilla-fila" label={t('bigovernance.exigir_informes_activos')} checked={!!reglas.require_active_schedules} onChange={m => setReglas(r => ({ ...r, require_active_schedules: m }))} />
            </div>
          )}
          <div className="bigopa-fila-acciones">
            <Button onClick={() => guardarReglas.mutate(reglas)} loading={guardarReglas.isPending}>{t('common.save')}</Button>
          </div>
          <p className="bigopa-nota-panel">
            {t('bigovernance.otras_politicas')}
          </p>
        </div>
      )}

      {tab === 'audit' && (
        <div>
          <div className="bigopa-fila-filtros">
            <div className="bigopa-columna-estrecha">
              <div className="bigopa-fieldlabel">{t('approvals.ventana')}</div>
              <SelectorDePeriodo {...periodo.selector} sinGranularidad />
            </div>
            <div className="bigopa-columna-flexible">
              <div className="bigopa-fieldlabel">{t('bigovernance.filtrar_por_user_id')}</div>
              <UserSelect ariaLabel={t('bigovernance.filtrar_por_user_id')} placeholder={t('bigovernance.user_id_opcional')} value={auditUserFilter} onChange={(id, persona) => { setAuditUserFilter(id); setAuditUserName(persona?.full_name ?? '') }} />
            </div>
            <Button size="sm" variant="secondary" icon={<RefreshCw />} onClick={() => refetchAudit()}>
              {t('common.update')}
            </Button>
          </div>

          {auditLoading ? (
            <Cargando compacto />
          ) : auditErrorDePeriodo ? (
            <EmptyState icon={<History />} title={t(`periodo_err.${auditErrorDePeriodo.motivo}`, auditErrorDePeriodo.params)} />
          ) : auditItems.length === 0 ? (
            <EmptyState icon={<History />} title={t('bigovernance.sin_eventos_de_auditoria')} description={t('bigovernance.sin_eventos_desc', { n: auditDays })} />
          ) : (
            <div className="bigopa-lista-desplazable">
              <div className="bigopa-rotulo-columna">
                {auditItems.length} {t('bigovernance.evento_s')} {auditUserFilter && t('bigovernance.filtro_usuario', { usuario: auditUserName })}
              </div>
              {auditItems.map((ev: AuditEvent, i: number) => {
                const action = ev.action || 'view'
                const actionColor = action === 'delete' ? 'var(--danger)'
                  : action === 'create' || action === 'update' ? 'var(--warning)'
                  : 'var(--accent)'
                return (
                  <div key={i} className="ds-card ds-card--inset bigopa-tarjeta-fila">
                    <span className="chip-dato" style={chipColor(actionColor)}>{etiquetaCodigo(t, 'datagovernance.accion', action)}</span>
                    <span className="bigopa-texto-truncado">
                      {ev.entity_label || etiquetaDeTipo(t, ev.entity_type)}
                    </span>
                    <span className="bigopa-valor-tabular">
                      {ev.user_name || (ev.user_id ? t('legible.persona_no_disponible') : '—')}
                    </span>
                    <span className="bigopa-valor-fijo">
                      {ev.timestamp ? fmtDateTime(ev.timestamp) : ''}
                    </span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {tab === 'overview' && (
        overviewLoading ? (
          <Cargando compacto />
        ) : !overviewData ? (
          <EmptyState icon={<Database />} title={t('bigovernance.sin_overview')} />
        ) : (
          <OverviewView data={overviewData} />
        )
      )}
    </Card>
  )
}
