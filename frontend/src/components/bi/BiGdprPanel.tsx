/**
 * BiGdprPanel.jsx — GDPR Compliance panel end-to-end.
 *
 * Tabs:
 *   DSR            — Data Subject Requests (erasure/portability/rectification/restriction)
 *                    with SLA deadline indicator, execute erasure, portability download,
 *                    status filter.
 *   Consentimiento — Full consent list, toggle per-user, per-user audit history.
 *   Máscaras       — Field-level masking rules (hash/redact/partial/suppress/pseudonymize).
 *   Estadísticas   — KPI dashboard: pending DSRs, SLA overdue, consent totals, type breakdown.
 */
import { useState, useMemo } from 'react'
import type { CSSProperties } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { biGdprApi } from '../../services/api'
import type { ConsentimientoBi, InformeDeBorradoRgpd, SolicitudDsr } from '../../services/api/tipos-bi'
import { useAppT } from '../../i18n/AppLangContext'
import { useConfirm } from '../../context/ConfirmContext'
import {
  Shield, AlertTriangle, CheckCircle, Download, Trash2,
  Clock, Users, ToggleLeft, ToggleRight, ChevronDown, ChevronUp, X, Plus, FileText, UserCheck, EyeOff, BarChart3,
} from 'lucide-react'
import { downloadBlob, fmtDate } from '../../utils/helpers'
import { Button, EmptyState, IconButton, KpiCard, Spinner, Tabs, Select, Segmentado, Pulsable, UserSelect, BarraDeProgreso } from '../ui'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import useMediaQuery from '../../hooks/useMediaQuery'
import { hasta } from '../../components/ui/puntosDeCorte'
import { POLL_DEFAULT_MS } from '../../constants/timings'
import './BiGdprPanel.css'
import { Input } from '../ui'

// ── Styles ────────────────────────────────────────────────────────────────────
/** Color del dato de una insignia: la clase `bi-gdpr-panel-badge` lo consume. */
const varsBadge = (color: string) => ({ '--bi-gdpr-badge-color': color } as CSSProperties)


const TYPE_COLOR: Record<string, string>  = { erasure: 'var(--danger)', portability: 'var(--accent)', rectification: 'var(--warning)', restriction: 'var(--purple)' }
const STATUS_COLOR: Record<string, string>= { pending: 'var(--warning)', completed: 'var(--success)', rejected: 'var(--danger)' }

const fmt = (iso?: string | null): string => fmtDate(iso)

function isOverdue(dsr: SolicitudDsr): boolean {
  if (dsr.status !== 'pending') return false
  // El servidor fija `deadline` al crearla (COMPLIANCE_GDPR_MAX_DAYS): sin plazo en duro aquí.
  return Date.now() > new Date(dsr.deadline).getTime()
}

// ── Tab DSR ───────────────────────────────────────────────────────────────────
interface DsrForm {
  user_id: string
  request_type: string
  notes: string
}

/**
 * Sin ids a la vista (30-11-2026): la persona se elige con el selector del kit
 * (`UserSelect`, directorio de la organización: solo personas activas del propio
 * inquilino); el correo queda para quien no tiene cuenta. La API sigue
 * aceptando `user_id` (id o correo) como antes.
 */
interface PersonaElegida { persona: string; correo: string }
const sujetoDe = (p: PersonaElegida): string => p.persona || p.correo.trim()

function DsrTab({ filtro: statusFilter, onFiltro: setFilter }: { filtro: string; onFiltro: (f: string) => void }) {
  const t  = useAppT()
  const isNarrow = useMediaQuery(hasta('tabletaAncha'))
  const qc = useQueryClient()
  const { confirmar, pedirTexto } = useConfirm()
  const [form, setForm]         = useState<Omit<DsrForm, 'user_id'> & PersonaElegida>({ persona: '', correo: '', request_type: 'erasure', notes: '' })
  const [expandedId, setExpanded] = useState<string | null>(null)
  // `erasure-execute` devuelve el informe pero no lo guarda en la solicitud: se conserva aquí.
  const [informes, setInformes] = useState<Record<string, InformeDeBorradoRgpd>>({})

  const { data: dsrs = [], isLoading } = useQuery({
    queryKey: ['bi-gdpr-dsr', statusFilter],
    queryFn:  () => biGdprApi.listDsr(statusFilter ? { status: statusFilter } : {}).then(r => r.data),
  })

  const createMut = useMutation({
    mutationFn: (p: DsrForm) => biGdprApi.createDsr(p).then(r => r.data),
    onSuccess:  () => {
      qc.invalidateQueries({ queryKey: ['bi-gdpr-dsr'] })
      qc.invalidateQueries({ queryKey: ['bi-gdpr-stats'] })
      setForm({ persona: '', correo: '', request_type: 'erasure', notes: '' })
    },
  })
  const resolveMut = useMutation({
    mutationFn: ({ id, nota }: { id: string; nota: string }) => biGdprApi.resolveDsr(id, { resolution_notes: nota }).then(r => r.data),
    onSuccess:  () => { qc.invalidateQueries({ queryKey: ['bi-gdpr-dsr'] }); qc.invalidateQueries({ queryKey: ['bi-gdpr-stats'] }) },
  })
  const resolver = async (id: string) => {
    const nota = await pedirTexto({ title: t('bigdpr.resolver'), message: t('bigdpr.resolver_aviso'), label: t('bigdpr.como_se_resolvio'), required: true })
    if (nota?.trim()) resolveMut.mutate({ id, nota: nota.trim() })
  }
  const erasureMut = useMutation({
    mutationFn: (id: string) => biGdprApi.executeDsrErasure(id).then(r => r.data),
    onSuccess:  (data) => { setInformes(x => ({ ...x, [data.dsr_id]: data.erasure_report })); setExpanded(data.dsr_id); qc.invalidateQueries({ queryKey: ['bi-gdpr-dsr'] }); qc.invalidateQueries({ queryKey: ['bi-gdpr-stats'] }) },
  })
  const portMut = useMutation({
    mutationFn: (id: string) => biGdprApi.executeDsrPortability(id).then(r => r.data),
    onSuccess:  (data) => {
      qc.invalidateQueries({ queryKey: ['bi-gdpr-dsr'] })
      const blob = new Blob([JSON.stringify(data.export, null, 2)], { type: 'application/json' })
      downloadBlob(blob, `portability-${data.dsr_id}.json`)
    },
  })

  return (
    <div>
      {/* Create form */}
      <div className="bigdpa-rejilla-campos-separada ui-rejilla-campos">
        <UserSelect value={form.persona} placeholder={t('bigdpr.persona_interesada')} onChange={id => setForm(f => ({ ...f, persona: id, correo: id ? '' : f.correo }))} />
        {!form.persona && (
          <Input type="email" aria-label={t('bigdpr.correo_sin_cuenta')} placeholder={t('bigdpr.correo_sin_cuenta')} value={form.correo} onChange={e => setForm(f => ({ ...f, correo: e.target.value }))} />
        )}
        <Select suelto value={form.request_type} onChange={e => setForm(f => ({ ...f, request_type: e.target.value }))} className="bi-gdpr-panel-selector-tipo" placeholder={false}>
          {['erasure', 'portability', 'rectification', 'restriction'].map(rt => <option key={rt} value={rt}>{etiquetaCodigo(t, 'bigdpr.tipo', rt)}</option>)}
        </Select>
        <Input aria-label={t('absences.notes_optional')} placeholder={t('absences.notes_optional')} value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
        <Button icon={<Plus />} onClick={() => createMut.mutate({ user_id: sujetoDe(form), request_type: form.request_type, notes: form.notes || '' })}
          disabled={createMut.isPending || !sujetoDe(form)} loading={createMut.isPending}>
          {t('bigdpr.nueva_solicitud')}
        </Button>
      </div>

      {/* Status filter */}
      <div className="bigdpa-fila-etiquetas">
        <Segmentado aria-label={t('bigdpr.filtrar_estado')} valor={statusFilter} onChange={setFilter}
          opciones={['', 'pending', 'completed'].map(s => ({ valor: s, etiqueta: s ? etiquetaCodigo(t, 'bigdpr.estado', s) : t('bigdpr.todos') }))} />
      </div>

      {isLoading ? (
        <Spinner />
      ) : (
        <div className="u-stack-6">
          {dsrs.map((dsr) => {
            const overdue  = isOverdue(dsr)
            const expanded = expandedId === dsr.id
            const informe  = dsr.erasure_report ?? informes[dsr.id]
            return (
              <div key={dsr.id} className="ds-card ds-card--compacto">
                <div className={`bigdpa-fila-consentimiento ${isNarrow ? 'bi-gdpr-panel-fila-envolvente' : ''}`}>
                  <div className="u-flex1-min0">
                    <div className="u-wrap-center-8">
                      <span className="u-text1-base-600">{dsr.subject_label || t('legible.persona_no_disponible')}</span>
                      <span className="bi-gdpr-panel-badge" style={varsBadge(TYPE_COLOR[dsr.request_type] ?? 'var(--text-3)')}>{etiquetaCodigo(t, 'bigdpr.tipo', dsr.request_type)}</span>
                      <span className="bi-gdpr-panel-badge" style={varsBadge(STATUS_COLOR[dsr.status] ?? 'var(--text-3)')}>{etiquetaCodigo(t, 'bigdpr.estado', dsr.status)}</span>
                      {overdue && <span className="bi-gdpr-panel-badge" style={varsBadge('var(--danger)')}><AlertTriangle size={12} className="bi-gdpr-panel-icono-vencido" />{t('governedconversations.sla_vencido')}</span>}
                    </div>
                    <div className="bigdpa-pie-fila">
                      <span>{t('portalsupportdesk.creado')} {fmt(dsr.created_at)}</span>
                      {dsr.deadline && <span>{t('bigdpr.limite')} {fmt(dsr.deadline)}</span>}
                      {dsr.resolved_at && <span>{t('bigdpr.resuelto')} {fmt(dsr.resolved_at)}</span>}
                    </div>
                    {dsr.notes && <div className="u-text3-xs-mt2">{dsr.notes}</div>}
                    {dsr.resolution_notes && <div className="u-text2-sm u-prewrap">{t('bigdpr.como_se_resolvio')}: {dsr.resolution_notes}</div>}
                  </div>
                  <div className="bigdpa-grupo-fijo">
                    {dsr.status === 'pending' && (
                      <>
                        {dsr.request_type === 'erasure' && (
                          <Button size="sm" variant="danger" icon={<Trash2 />} onClick={async () => {
                              const ok = await confirmar({
                                title: t('bigdpr.borrado_titulo'),
                                message: t('bigdpr.borrado_msg', { usuario: dsr.subject_label || t('legible.persona_no_disponible') }),
                                danger: true,
                                confirmLabel: t('bigdpr.borrar_pii'),
                                palabraConfirmacion: t('bigdpr.borrado_palabra'),
                              })
                              if (ok) erasureMut.mutate(dsr.id)
                            }}
                            disabled={erasureMut.isPending} loading={erasureMut.isPending}>
                            {t('bigdpr.borrar_pii')}
                          </Button>
                        )}
                        {dsr.request_type === 'portability' && (
                          <Button size="sm" variant="secondary" icon={<Download />} onClick={() => portMut.mutate(dsr.id)} disabled={portMut.isPending} loading={portMut.isPending}>
                            {t('bigdpr.exportar')}
                          </Button>
                        )}
                        <Button size="sm" variant="secondary" icon={<CheckCircle />} onClick={() => void resolver(dsr.id)} disabled={resolveMut.isPending}>
                          {t('bigdpr.resolver')}
                        </Button>
                      </>
                    )}
                    {informe ? (
                      <IconButton onClick={() => setExpanded(expanded ? null : dsr.id)} aria-expanded={expanded}
                        ariaLabel={expanded ? t('bigdpr.ocultar_informe') : t('bigdpr.ver_informe')}>
                        {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                      </IconButton>
                    ) : null}
                  </div>
                </div>
                {expanded && informe ? (
                  <div className="bigdpa-pista-barra-resumen">
                    <pre className="ds-codigo ds-codigo--bloque bigdpa-bloque-codigo">{JSON.stringify(informe, null, 2)}</pre>
                  </div>
                ) : null}
              </div>
            )
          })}
          {!dsrs.length && (
            <EmptyState icon={<FileText />} title={t('bigdpr.sin_solicitudes')} />
          )}
        </div>
      )}
    </div>
  )
}

// ── Tab Consent ───────────────────────────────────────────────────────────────
function ConsentTab() {
  const t  = useAppT()
  const qc = useQueryClient()
  const [form, setForm]         = useState<PersonaElegida & { purpose: string; channel: string }>({ persona: '', correo: '', purpose: 'analytics', channel: 'web' })
  const [histUserId, setHistUser] = useState<string | null>(null)

  const { data: consents = [], isLoading } = useQuery({
    queryKey: ['bi-gdpr-consents'],
    queryFn:  () => biGdprApi.listConsents().then(r => r.data),
  })
  const { data: propositos = [] } = useQuery({
    queryKey: ['bi-gdpr-purposes'],
    queryFn:  () => biGdprApi.listPurposes().then(r => r.data),
    staleTime: Infinity,
  })

  const { data: historyData } = useQuery({
    queryKey: ['bi-gdpr-consent-history', histUserId],
    queryFn:  () => biGdprApi.getConsentHistory(histUserId ?? '').then(r => r.data),
    enabled:  !!histUserId,
  })

  const toggleMut = useMutation({
    // El consentimiento es por usuario y finalidad: se cambia el de la fila, no siempre `analytics`.
    mutationFn: ({ c, consented }: { c: ConsentimientoBi; consented: boolean }) => biGdprApi.recordConsent({ user_id: c.user_id, granted: consented, purpose: c.purpose, channel: c.channel }).then(r => r.data),
    onSuccess:  () => qc.invalidateQueries({ queryKey: ['bi-gdpr-consents'] }),
  })

  const addMut = useMutation({
    mutationFn: (p: { user_id: string; purpose: string; channel: string }) => biGdprApi.recordConsent({ user_id: p.user_id, granted: true, purpose: p.purpose, channel: p.channel }).then(r => r.data),
    onSuccess:  () => { qc.invalidateQueries({ queryKey: ['bi-gdpr-consents'] }); setForm({ persona: '', correo: '', purpose: 'analytics', channel: 'web' }) },
  })

  return (
    <div>
      {/* Add form */}
      <div className="ds-card ds-card--compacto bi-gdpr-panel-bloque-consentimiento">
        <div className="bi-gdpr-panel-titulo-bloque">{t('bigdpr.registrar_consentimiento')}</div>
        <div className="bigdpa-rejilla-campos ui-rejilla-campos">
          <UserSelect value={form.persona} placeholder={t('bigdpr.persona_interesada')} onChange={id => setForm(f => ({ ...f, persona: id, correo: id ? '' : f.correo }))} />
          {!form.persona && (
            <Input type="email" aria-label={t('bigdpr.correo_sin_cuenta')} placeholder={t('bigdpr.correo_sin_cuenta')} value={form.correo} onChange={e => setForm(f => ({ ...f, correo: e.target.value }))} />
          )}
          <Select suelto value={form.purpose} onChange={e => setForm(f => ({ ...f, purpose: e.target.value }))} className="bi-gdpr-panel-selector-tipo" placeholder={false}>
            {propositos.map(p => <option key={p} value={p}>{etiquetaCodigo(t, 'bigdpr.finalidad', p)}</option>)}
          </Select>
          <Select suelto value={form.channel} onChange={e => setForm(f => ({ ...f, channel: e.target.value }))} className="bi-gdpr-panel-selector-tipo" placeholder={false}>
            {['web', 'email', 'api', 'mobile'].map(c => <option key={c} value={c}>{etiquetaCodigo(t, 'bigdpr.canal', c)}</option>)}
          </Select>
          <Button icon={<Plus />} onClick={() => addMut.mutate({ user_id: sujetoDe(form), purpose: form.purpose, channel: form.channel })} disabled={addMut.isPending || !sujetoDe(form)} loading={addMut.isPending}>
            {t('bigdpr.anadir')}
          </Button>
        </div>
      </div>

      {isLoading ? (
        <Spinner />
      ) : (
        <div className="u-stack-6">
          {consents.map((c) => (
            <div key={`${c.user_id}:${c.purpose}`} className="ds-card ds-card--inset bi-gdpr-panel-grupo-en-fila">
              <div className="u-flex1-min0">
                <div className="u-text1-base-600">{c.user_name || t('legible.persona_no_disponible')}</div>
                <div className="u-text3-xs-mt2">
                  {c.purpose && <span className="bigdpa-etiqueta-codigo">{etiquetaCodigo(t, 'bigdpr.finalidad', c.purpose)}</span>}
                  {c.channel && <span className="bigdpa-etiqueta-codigo">{etiquetaCodigo(t, 'bigdpr.canal', c.channel)}</span>}
                  {c.updated_at && <span>{t('bigdpr.actualizado')} {fmt(c.updated_at)}</span>}
                </div>
              </div>
              <span className="bi-gdpr-panel-badge" style={varsBadge(c.consented ? 'var(--success)' : 'var(--danger)')}>{c.consented ? t('bigdpr.concedido') : t('bigdpr.revocado')}</span>
              <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: interruptor conceder/revocar (icono de palanca), no es una acción de fila */ className={`bigdpa-boton-consentimiento ${c.consented ? 'bi-gdpr-panel-accion-revocar' : 'bi-gdpr-panel-accion-conceder'}`} onClick={() => toggleMut.mutate({ c, consented: !c.consented })} disabled={toggleMut.isPending}
                title={c.consented ? t('bigdpr.revocar') : t('bigdpr.conceder')} aria-label={c.consented ? t('bigdpr.revocar') : t('bigdpr.conceder')}>
                {c.consented ? <ToggleRight size={18} /> : <ToggleLeft size={18} />}
              </Pulsable>
              <IconButton variante="caja" ariaLabel={t('bigdpr.ver_historial')} onClick={() => setHistUser(histUserId === c.user_id ? null : c.user_id)}
                title={t('bigdpr.ver_historial')}>
                <Clock />
              </IconButton>
            </div>
          ))}
          {!consents.length && (
            <EmptyState icon={<UserCheck />} title={t('bigdpr.sin_consentimientos')} />
          )}
        </div>
      )}

      {/* History panel */}
      {histUserId && historyData && (
        <div className="ds-card ds-card--compacto bi-gdpr-panel-bloque-separado">
          <div className="bigdpa-cabecera-fila">
            <span className="bigdpa-titulo-fila">
              {t('bigdpr.historial')} {consents.find(c => c.user_id === histUserId)?.user_name || t('legible.persona_no_disponible')}
            </span>
            <IconButton onClick={() => setHistUser(null)} ariaLabel={t('bigdpr.cerrar_historial')}><X size={14} /></IconButton>
          </div>
          {!historyData.history.length ? <EmptyState compacto title={t('bigdpr.sin_historial')} /> : (
            <div className="bigdpa-pila-compacta">
              {historyData.history.map((h, idx) => (
                <div key={idx} className="bigdpa-fila-historial">
                  <span className={`bigdpa-etiqueta-accion ${h.action === 'granted' ? 'bi-gdpr-panel-accion-conceder' : 'bi-gdpr-panel-accion-revocar'}`}>{etiquetaCodigo(t, 'bigdpr.accion', h.action)}</span>
                  <span>{etiquetaCodigo(t, 'bigdpr.finalidad', h.purpose)}</span>
                  <span>{etiquetaCodigo(t, 'bigdpr.canal', h.channel)}</span>
                  <span className="bigdpa-fecha-historial">{fmt(h.timestamp)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Tab Masks ─────────────────────────────────────────────────────────────────
function MasksTab() {
  const t  = useAppT()
  const qc = useQueryClient()
  const [form, setForm] = useState<{ entity: string; field: string; mask_type: string }>({ entity: 'user', field: 'email', mask_type: 'hash' })

  const { data: masks = [] } = useQuery({
    queryKey: ['bi-gdpr-masks'],
    queryFn:  () => biGdprApi.getFieldMasks().then(r => r.data),
  })

  const addMut = useMutation({
    mutationFn: (p: { entity: string; field: string; mask_type: string }) => biGdprApi.setFieldMask(p).then(r => r.data),
    onSuccess:  () => qc.invalidateQueries({ queryKey: ['bi-gdpr-masks'] }),
  })

  const MASK_COLOR: Record<string, string> = { hash: 'var(--accent)', redact: 'var(--danger)', partial: 'var(--warning)', suppress: 'var(--purple)', pseudonymize: 'var(--text-2)' }

  return (
    <div>
      <div className="bigdpa-rejilla-campos-separada ui-rejilla-campos">
        <Input aria-label={t('bigdpr.entidad_ej_user')} placeholder={t('bigdpr.entidad_ej_user')} value={form.entity} onChange={e => setForm(f => ({ ...f, entity: e.target.value }))} />
        <Input aria-label={t('bigdpr.campo_ej_email')} placeholder={t('bigdpr.campo_ej_email')} value={form.field} onChange={e => setForm(f => ({ ...f, field: e.target.value }))} />
        <Select suelto value={form.mask_type} onChange={e => setForm(f => ({ ...f, mask_type: e.target.value }))} className="bi-gdpr-panel-selector-tipo" placeholder={false}>
          {['hash', 'redact', 'suppress', 'pseudonymize'].map(mt => <option key={mt} value={mt}>{etiquetaCodigo(t, 'bigdpr.mascara', mt)}</option>)}
        </Select>
        <Button icon={<Plus />} onClick={() => addMut.mutate(form)} disabled={addMut.isPending || !form.field} loading={addMut.isPending}>
          {t('bigdpr.anadir_mascara')}
        </Button>
      </div>
      <div className="u-stack-6">
        {masks.map((m, i) => (
          <div key={i} className="ds-card ds-card--inset bi-gdpr-panel-cabecera-fila">
            <span className="ds-codigo bigdpa-campo-dataset">{m.dataset}.{m.field}</span>
            <span className="bi-gdpr-panel-badge" style={varsBadge(MASK_COLOR[m.mask_type] ?? 'var(--text-3)')}>{etiquetaCodigo(t, 'bigdpr.mascara', m.mask_type)}</span>
            <span className="bigdpa-fecha-actualizacion">{fmt(m.updated_at)}</span>
          </div>
        ))}
        {!masks.length && (
          <EmptyState icon={<EyeOff />} title={t('bigdpr.sin_mascaras')} />
        )}
      </div>
    </div>
  )
}

// ── Tab Stats ─────────────────────────────────────────────────────────────────
function StatsTab({ onVer }: { onVer: (pestana: 'dsr' | 'consent', filtro?: string) => void }) {
  const t = useAppT()
  const { data, isLoading } = useQuery({
    queryKey: ['bi-gdpr-stats'],
    queryFn:  () => biGdprApi.getStats().then(r => r.data),
    refetchInterval: POLL_DEFAULT_MS,
  })

  const byType = useMemo(() => {
    if (!data?.by_type) return []
    return Object.entries(data.by_type).map(([type, count]) => ({ type, count }))
  }, [data])

  if (isLoading) return <Spinner label={t('bigdpr.cargando_estadisticas')} />

  return (
    <div>
      <div className="ds-grid-stats bigdpa-kpis">
        <KpiCard icon={<Clock />}         label={t('bigdpr.dsrs_pendientes')} value={data?.pending ?? 0} warning={(data?.pending ?? 0) > 0} ariaLabel={t('bigdpr.dsrs_pendientes')} onClick={() => onVer('dsr', 'pending')} />
        <KpiCard icon={<AlertTriangle />} label={t('bigdpr.sla_vencidos')}    value={data?.overdue ?? 0} danger={(data?.overdue ?? 0) > 0} ariaLabel={t('bigdpr.sla_vencidos')} onClick={() => onVer('dsr', 'pending')} />
        <KpiCard icon={<CheckCircle />}   label={t('bigdpr.completadas')}     value={data?.completed ?? 0} ariaLabel={t('bigdpr.completadas')} onClick={() => onVer('dsr', 'completed')} />
        <KpiCard icon={<Users />}         label={t('bigdpr.consentidos')}     value={data?.consented ?? 0} ariaLabel={t('bigdpr.consentidos')} onClick={() => onVer('consent')} />
        <KpiCard icon={<Shield />}        label={t('bigdpr.revocados')}       value={data?.revoked ?? 0} ariaLabel={t('bigdpr.revocados')} onClick={() => onVer('consent')} />
      </div>

      {byType.length > 0 && (
        <div className="ds-card ds-card--compacto bi-gdpr-panel-titulo-tipos">
          <div className="bi-gdpr-panel-titulo-bloque">{t('bigdpr.dsrs_por_tipo')}</div>
          <div className="u-stack-8">
            {byType.map(({ type, count }) => (
              <div key={type} className="u-row-center-12">
                <span className="bi-gdpr-panel-badge bi-gdpr-panel-badge--tipo" style={varsBadge(TYPE_COLOR[type] ?? 'var(--text-3)')}>{etiquetaCodigo(t, 'bigdpr.tipo', type)}</span>
                <BarraDeProgreso className="bigdpa-pista-barra" alto="grueso" valor={count} max={data?.total_dsrs || 1} color={TYPE_COLOR[type] ?? 'var(--accent)'} etiqueta={etiquetaCodigo(t, 'bigdpr.tipo', type)} />
                <span className="bigdpa-contador">{count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {(data?.overdue ?? 0) > 0 && (
        <div className="ds-card ds-card--compacto bi-gdpr-panel-fila-borde-peligro">
          <div className="bigdpa-titulo-riesgo">
            <AlertTriangle size={14} className="bi-gdpr-panel-icono-sin-persona" />
            {t(data?.overdue === 1 ? 'bigdpr.dsr_vencida_uno' : 'bigdpr.dsr_vencidas_otros', { n: data?.overdue ?? 0 })}
          </div>
          <div className="u-text3-xs-mt2">
            {(data?.overdue_labels ?? []).map(n => n || t('legible.persona_no_disponible')).join(', ')}
          </div>
        </div>
      )}
    </div>
  )
}

// ── Main ───────────────────────────────────────────────────────────────────────
export default function BiGdprPanel() {
  const t   = useAppT()
  const [tab, setTab] = useState<string>('dsr')
  const [filtro, setFiltro] = useState('')

  const TAB_NAV = [
    { id: 'dsr',     label: t('bigdpr.tab_solicitudes'), icon: <FileText size={14} /> },
    { id: 'consent', label: t('bigdpr.tab_consentimiento'), icon: <UserCheck size={14} /> },
    { id: 'masks',   label: t('bigdpr.tab_mascaras'), icon: <EyeOff size={14} /> },
    { id: 'stats',   label: t('bigdpr.tab_estadisticas'), icon: <BarChart3 size={14} /> },
  ]

  return (
    <div className="ds-card bi-gdpr-panel-grupo-en-bloque">
      <div className="bigdpa-fila-resumen">
        <div className="bigdpa-icono-resumen">
          <Shield size={16} />
        </div>
        <h3 className="bigdpa-titulo-seccion">
          {t('bigdpr.titulo')}
        </h3>
      </div>

      <Tabs items={TAB_NAV} active={tab} onChange={setTab} ariaLabel={t('bigdpr.titulo')} className="bigdpa-tabs" />

      {tab === 'dsr'     && <DsrTab filtro={filtro} onFiltro={setFiltro} />}
      {tab === 'consent' && <ConsentTab />}
      {tab === 'masks'   && <MasksTab />}
      {tab === 'stats'   && <StatsTab onVer={(pestana, f = '') => { setFiltro(f); setTab(pestana) }} />}
    </div>
  )
}
