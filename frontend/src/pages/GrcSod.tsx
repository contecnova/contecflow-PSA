// Pestañas de segregacion de funciones (reglas SoD) y violaciones de GRC. 23-11-2026: troceado de GrcPage sin cambio de comportamiento.
import { useAppLang, useAppT } from '../i18n/AppLangContext'
import { useState, useId } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal, pedirTexto } from '../context/ConfirmContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from '../context/ToastContext'
import { grcApi, approvalsApi } from '../services/api'
import type { ReglaSod as SodRule, ConflictoSod as SodViolation, ViolacionSod as ViolationRecord } from '../services/api/tipos-grc'
import { AlertOctagon, Check, CheckCircle2, Pause, Pencil, Play, Plus, RefreshCw, Search, ShieldAlert, ShieldCheck, Trash2 } from 'lucide-react'
import { Button, Spinner, EmptyState, Modal, PieDeModal, KpiCard, StatusBadge, IconButton, Pulsable, Select, useErroresDeCampo, Input, Toolbar, Aviso } from '../components/ui'
import { extractErr, fmtDateTime } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { alpha } from '../constants/theme'
import { POLL_DEFAULT_MS, STALE_SHORT_MS } from '../constants/timings'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { ACTIONS, MODULE_LABELS, RIESGOS, RISK_COLOR, type Role, accionDe, moduleInfo, rolesDeReserva, usePermisos } from './GrcComun'

// ═══════════════════════════════════════════════════════════════════════════════
// 2. SEGREGACIÓN SoD (wired to API + CRUD)
// ═══════════════════════════════════════════════════════════════════════════════
export type Workflow = {
  [k: string]: unknown
  id: string
  name?: string
  entity_type?: string
  is_active?: boolean
  steps?: { id: string; name?: string; approver_role?: string | null; approver_user_name?: string | null }[]
}

function SodRuleModal({ rule, workflows, onClose, roles }: { rule: SodRule | null; workflows: Workflow[]; onClose: () => void; roles: Role[] }) {
  const idCampo = useId()
  const traducir = useAppT()
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const isEdit = !!rule
  const { data: permisos } = usePermisos()
  const MODULES = (permisos?.modules || Object.keys(MODULE_LABELS)).map(moduleInfo(t))
  const acciones = permisos?.actions || ACTIONS
  // Revisión GRC 16-11-2026: sólo los roles que gobierna la matriz (la API rechaza otros con 422).
  const rolesDeLaMatriz: Role[] = (permisos?.roles || roles.map(r => r.id)).map(id =>
    roles.find(r => r.id === id) || rolesDeReserva(t).find(r => r.id === id) || { id, label: id, color: 'var(--text-2)' })
  const [form, setForm] = useState<{
    name: string; module_a: string; action_a: string; module_b: string; action_b: string;
    risk: string; description: string; roles_conflict: string[]; mitigated_by_workflow_id: string | null;
  }>({
    name: rule?.name || '',
    module_a: rule?.module_a || 'invoices',
    action_a: rule?.action_a || 'crear',
    module_b: rule?.module_b || 'invoices',
    action_b: rule?.action_b || 'aprobar',
    risk: rule?.risk || 'high',
    description: rule?.description || '',
    roles_conflict: rule?.roles_conflict || [],
    mitigated_by_workflow_id: rule?.mitigated_by_workflow_id || '',
  })

  const camposB = useErroresDeCampo()
  const msgB = (k: string) => camposB.de(k) ? <div className="u-field-error">{camposB.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: (d: typeof form) => isEdit ? grcApi.updateSodRule(rule!.id, d) : grcApi.createSodRule(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['grc-sod-rules'] }); qc.invalidateQueries({ queryKey: ['grc-sod-check'] }); onClose() },
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  const toggleRole = (r: string) => setForm(f => ({
    ...f,
    roles_conflict: f.roles_conflict.includes(r) ? f.roles_conflict.filter((x: string) => x !== r) : [...f.roles_conflict, r],
  }))

  return (
    <Modal open title={isEdit ? `${t('grc.edit_sod_rule')} · ${rule!.code}` : t('grc.new_sod_rule')} onClose={onClose}>
      <div className="u-stack-14">
        <div className="grc-card">
          {t('grc.sod_rule_desc1')} <strong className="u-text1">{t('grc.sod_rule_desc2')}</strong>. {t('grc.sod_rule_desc3')}
        </div>

        <Input required error={camposB.de('name')} label={t('grc.sod_nombre')} id={`${idCampo}-nombre`} maxLength={200} value={form.name} onChange={e => { camposB.limpiar('name'); setForm(f => ({ ...f, name: e.target.value })) }} placeholder={t('grc.sod_nombre_ejemplo')} />

        <div className="ui-rejilla-campos grc-grid">
          <Select error={camposB.de('module_a')} label={t('grc.module_a')} placeholder={false} id={`${idCampo}-1`} value={form.module_a} onChange={e => { camposB.limpiar('module_a'); setForm(f => ({ ...f, module_a: e.target.value })) }}>
            {MODULES.map(m => <option key={m.id} value={m.id}>{m.label}</option>)}
          </Select>
          <Select error={camposB.de('action_a')} label={t('grc.action_a')} placeholder={false} id={`${idCampo}-2`} value={form.action_a} onChange={e => { camposB.limpiar('action_a'); setForm(f => ({ ...f, action_a: e.target.value })) }}>
            {acciones.map(a => <option key={a} value={a}>{accionDe(t)(a)}</option>)}
          </Select>
        </div>
        <div className="grc-box">{traducir('grc.en_conflicto_con')}</div>
        <div className="ui-rejilla-campos grc-rejilla-formulario-regla">
          <Select error={camposB.de('module_b')} label={t('grc.module_b')} placeholder={false} id={`${idCampo}-3`} value={form.module_b} onChange={e => { camposB.limpiar('module_b'); setForm(f => ({ ...f, module_b: e.target.value })) }}>
            {MODULES.map(m => <option key={m.id} value={m.id}>{m.label}</option>)}
          </Select>
          <Select error={camposB.de('action_b')} label={t('grc.action_b')} placeholder={false} id={`${idCampo}-4`} value={form.action_b} onChange={e => { camposB.limpiar('action_b'); setForm(f => ({ ...f, action_b: e.target.value })) }}>
            {acciones.map(a => <option key={a} value={a}>{accionDe(t)(a)}</option>)}
          </Select>
        </div>

        <div className="ui-rejilla-campos">
          <Select error={camposB.de('risk')} label={t('grc.risk_level')} placeholder={false} id={`${idCampo}-5`} value={form.risk} onChange={e => { camposB.limpiar('risk'); setForm(f => ({ ...f, risk: e.target.value })) }}>
            {RIESGOS.map(r => <option key={r} value={r}>{t(`grc.riesgo_${r}`)}</option>)}
          </Select>
          <Select error={camposB.de('mitigated_by_workflow_id')} label={t('grc.mitigation_flow')} placeholder={false} id={`${idCampo}-6`} value={form.mitigated_by_workflow_id || ''} onChange={e => { camposB.limpiar('mitigated_by_workflow_id'); setForm(f => ({ ...f, mitigated_by_workflow_id: e.target.value })) }}>
            <option value="">{t('grc.no_mitigation')}</option>
            {(workflows || []).map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
          </Select>
        </div>

        <div>
          <Input label={t('grc.risk_description')} value={form.description} onChange={e => { camposB.limpiar('description'); setForm(f => ({ ...f, description: e.target.value })) }} placeholder={traducir('grc.descripcion_de_la_regla_sod')} aria-label={traducir('grc.descripcion_de_la_regla_sod')} />{msgB('description')}
        </div>

        <div>
          <label className="grc-page-etiqueta-roles">{t('grc.conflicting_roles')}</label>
          <div className="grc-fila-roles">
            {rolesDeLaMatriz.map(r => (
              <Button key={r.id} size="sm" variant={form.roles_conflict.includes(r.id) ? 'primary' : 'secondary'}
                icon={form.roles_conflict.includes(r.id) ? <Check /> : undefined} onClick={() => toggleRole(r.id)}>
                {r.label}
              </Button>
            ))}
          </div>
        </div>

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('grc.cancel')}</Button>
          <Button onClick={() => mutate({ ...form, mitigated_by_workflow_id: form.mitigated_by_workflow_id || null })} loading={isPending} disabled={isPending || !form.name.trim()}>
            {isPending ? t('grc.saving') : isEdit ? t('grc.save_changes') : t('grc.create_rule')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function SodTab({ roles }: { roles: Role[] }) {
  const traducir = useAppT()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [showModal, setShowModal] = useState(false)
  const [editingRule, setEditingRule] = useState<SodRule | null>(null)
  const [soloActivas, setSoloActivas] = useState(false)
  const [soloCriticos, setSoloCriticos] = useState(false)

  const { data: rules = [], isLoading } = useQuery<SodRule[]>({
    queryKey: ['grc-sod-rules'],
    queryFn: () => grcApi.sodRules().then(r => r.data),
  })
  const { data: checkData } = useQuery<{ violations: SodViolation[]; not_evaluable_rule_ids?: string[] }>({
    queryKey: ['grc-sod-check'],
    queryFn: () => grcApi.sodCheck().then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })
  const { data: workflows = [] } = useQuery<Workflow[]>({
    queryKey: ['approval-workflows-grc'],
    queryFn: () => approvalsApi.listWorkflows(undefined).then(r => r.data),
  })

  const { mutate: del } = useMutation({
    mutationFn: (id: string) => grcApi.deleteSodRule(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['grc-sod-rules'] }); qc.invalidateQueries({ queryKey: ['grc-sod-check'] }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: toggle } = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => grcApi.updateSodRule(id, { is_active: active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['grc-sod-rules'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const violations = checkData?.violations || []
  const criticalCount = violations.filter((v: SodViolation) => v.risk === 'critical').length

  return (
    <div>
      <div className="ds-grid-stats grc-mb">
        <KpiCard icon={<ShieldCheck />} label={t('grc.active_sod_rules')} value={rules.filter((r: SodRule) => r.is_active).length}
          accent={soloActivas} onClick={() => setSoloActivas(v => !v)} />
        <KpiCard icon={<Search />} label={t('grc.detected_conflicts')} value={violations.length} warning={violations.length > 0}
          onClick={soloCriticos ? () => setSoloCriticos(false) : undefined} />
        <KpiCard icon={<ShieldAlert />} label={t('grc.critical_conflicts')} value={criticalCount} danger={criticalCount > 0}
          onClick={criticalCount > 0 ? () => setSoloCriticos(v => !v) : undefined} sub={soloCriticos ? t('grc.solo_criticos') : undefined} />
      </div>

      {violations.length > 0 && (
        <Aviso tono="peligro" className="grc-aviso-conflictos" icono={<AlertOctagon size={14} aria-hidden="true" />} titulo={t('grc.sod_conflicts_detected')}>
          <div className="u-stack-6">
            {violations.filter(v => !soloCriticos || v.risk === 'critical').map((v: SodViolation, i: number) => (
              <div key={i} className="grc-fila-detalle">
                <span className="grc-etiqueta-permiso-pequena grc-page-etiqueta-permiso" style={{ '--grc-page-background': alpha(RISK_COLOR[v.risk || ''], '20'), '--grc-page-color': RISK_COLOR[v.risk || ''] } as CSSProperties}>{t(`grc.riesgo_${v.risk}`)}</span>
                {v.rule_code && <span className="u-text1-base-600">{v.rule_code} · {v.rule_name}</span>}
                <span className="u-text1"><strong>{roles.find(r => r.id === v.conflicting_role)?.label || v.conflicting_role}</strong> {t('grc.can')} {accionDe(t)(v.action_a)} <em>{moduleInfo(t)(v.module_a).label}</em> {t('grc.and')} {accionDe(t)(v.action_b)} <em>{moduleInfo(t)(v.module_b).label}</em></span>
                {v.source === 'declared' && <StatusBadge kind="neutral" caps={false}>{t('grc.conflicto_declarado')}</StatusBadge>}
                {v.mitigated && <StatusBadge kind="success" caps={false}>{t('grc.mitigated')}</StatusBadge>}
                {rules.some(r => r.id === v.rule_id) && <Pulsable className="ficha-enlace" onClick={() => setEditingRule(rules.find(r => r.id === v.rule_id) ?? null)}>{t('grc.ver_regla')}</Pulsable>}
              </div>
            ))}
          </div>
        </Aviso>
      )}

      {(checkData?.not_evaluable_rule_ids?.length ?? 0) > 0 && (
        <div className="u-text3-sm">{t('grc.sod_no_evaluables', { n: checkData?.not_evaluable_rule_ids?.length ?? 0 })}</div>
      )}

      <Toolbar dense right={<Button icon={<Plus />} onClick={() => setShowModal(true)}>{t('grc.new_sod_rule')}</Button>} />

      {isLoading ? <Spinner /> : rules.length === 0 ? (
        <EmptyState icon={<ShieldCheck />} title={traducir('grc.sin_reglas_sod')} description={t('pagina_grc.crea_reglas_para_detectar_conflictos_de')}
          action={<Button icon={<Plus />} onClick={() => setShowModal(true)}>{t('grc.new_sod_rule')}</Button>} />
      ) : (
        <div className="u-stack-10">
          {rules.filter(r => !soloActivas || r.is_active).map((rule: SodRule) => {
            const rc = RISK_COLOR[rule.risk || ''] || 'var(--text-3)'
            const modA = moduleInfo(t)(rule.module_a)
            const modB = moduleInfo(t)(rule.module_b)
            return (
              <div key={rule.id} className={`ds-card ds-card--compacto grc-page-bloque-borde-dinamico ${rule.is_active ? 'grc-page-bloque-opaco' : 'grc-page-bloque-atenuado'}`} style={{ '--grc-page-border-left': `4px solid ${rc}` } as CSSProperties}>
                <div className="u-text1-base-600">{rule.code} · {rule.name}</div>
                <div className="grc-cabecera-conflicto">
                  <div className="u-wrap-center-8">
                    <span className="grc-etiqueta-permiso grc-page-etiqueta-permiso" style={{ '--grc-page-background': alpha(rc, '20'), '--grc-page-color': rc } as CSSProperties}>{t(`grc.riesgo_${rule.risk}`)}</span>
                    <span className="u-text1-base-600">{modA?.label} · {accionDe(t)(rule.action_a)}</span>
                    <span className="u-text3-sm">{traducir('grc.conflicto_con')}</span>
                    <span className="u-text1-base-600">{modB?.label} · {accionDe(t)(rule.action_b)}</span>
                    {rule.mitigated_by_workflow_id && <StatusBadge kind="success" caps={false}>{t('pagina_grc.mitigado')}</StatusBadge>}
                    {!rule.is_active && <StatusBadge caps={false}>{t('pagina_grc.inactiva')}</StatusBadge>}
                    {checkData?.not_evaluable_rule_ids?.includes(rule.id) && <StatusBadge caps={false}>{t('grc.sod_no_evaluable')}</StatusBadge>}
                  </div>
                  <div className="u-row-6">
                    <IconButton onClick={() => toggle({ id: rule.id, active: !rule.is_active })}
                      ariaLabel={rule.is_active ? t('pagina_grc.desactivar_regla_sod') : t('pagina_grc.activar_regla_sod')}>
                      {rule.is_active ? <Pause size={14} /> : <Play size={14} />}
                    </IconButton>
                    <IconButton variante="caja" onClick={() => setEditingRule(rule)} ariaLabel={t('pagina_grc.editar_regla_sod')}>
                      <Pencil />
                    </IconButton>
                    <IconButton variante="caja" tono="peligro" onClick={() => { openConfirmGlobal({ message: t('pagina_grc.eliminar_esta_regla_sod'), onConfirm: () => del(rule.id), danger: true }) }}
                      ariaLabel={t('pagina_grc.eliminar_regla_sod')}>
                      <Trash2 />
                    </IconButton>
                  </div>
                </div>
                <div className={`u-text2-sm ${(rule.roles_conflict?.length ?? 0) > 0 ? 'grc-page-bloque-aire' : 'grc-page-bloque-sin-aire'}`}>{rule.description}</div>
                {(rule.roles_conflict?.length ?? 0) > 0 && (
                  <div className="grc-fila-acciones">
                    <span className="u-text3-xs">{traducir('grc.roles_con_conflicto')}</span>
                    {rule.roles_conflict?.map((r: string) => {
                      const role = roles.find((x: Role) => x.id === r)
                      return role ? <StatusBadge color={role.color} caps={false} key={r}>{role.label}</StatusBadge> : <StatusBadge caps={false} key={r}>{r}</StatusBadge>
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {(showModal || editingRule) && (
        <SodRuleModal rule={editingRule} workflows={workflows} roles={roles} onClose={() => { setShowModal(false); setEditingRule(null) }} />
      )}
    </div>
  )
}

// ═══════════════════════════════════════════════════════════════════════════════
// 3. VIOLACIONES SoD
// ═══════════════════════════════════════════════════════════════════════════════
export function ViolationsTab({ roles }: { roles: Role[] }) {
  const { t } = useAppLang()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [filter, setFilter] = useState<boolean | null>(false)
  const { data: reglas = [] } = useQuery<SodRule[]>({ queryKey: ['grc-sod-rules'], queryFn: () => grcApi.sodRules().then(r => r.data) })
  /** La regla que se incumplió: qué dos acciones chocan y por qué. */
  const reglaDe = (v: ViolationRecord) => {
    const r = reglas.find(x => x.id === v.rule_id)
    const nombre = v.rule_code ? `${v.rule_code} · ${v.rule_name}` : null
    if (!r) return nombre
    const parte = (modulo: string, accion: string) => `${moduleInfo(traducir)(modulo).label} · ${accionDe(traducir)(accion)}`
    return `${nombre ? `${nombre}: ` : ''}${parte(r.module_a, r.action_a)} / ${parte(r.module_b, r.action_b)}${r.description ? ` — ${r.description}` : ''}`
  }

  const { data: violations = [], isLoading, refetch } = useQuery<ViolationRecord[]>({
    queryKey: ['grc-violations', filter],
    queryFn: () => grcApi.violations(filter === null ? {} : { resolved: filter }).then(r => r.data),
    refetchInterval: POLL_DEFAULT_MS,
  })

  const { mutate: resolve } = useMutation({
    mutationFn: ({ id, note }: { id: string; note: string }) => grcApi.resolveViolation(id, { resolution_note: note }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['grc-violations'] }); toast.success(t('pagina_grc.violacion_marcada_como_resuelta')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  return (
    <div>
      <Aviso tono="peligro" className="grc-aviso-violacion" titulo={t('pagina_grc.violaciones_sod_en_tiempo_real')}>
        {traducir('grc.registradas_cuando_el_mismo_usuario_intenta_realizar')}
      </Aviso>

      <div className="grc-barra-pestanas">
        {([[false, t('pagina_grc.pendientes')], [null, t('pagina_grc.todas')], [true, t('pagina_grc.resueltas')]] as [boolean | null, string][]).map(([val, label]) => (
          <Button key={String(val)} size="sm" variant={filter === val ? 'primary' : 'secondary'} onClick={() => setFilter(val)}>
            {label}
          </Button>
        ))}
        <IconButton onClick={() => refetch()} ariaLabel={t('pagina_grc.refrescar_violaciones_sod')}><RefreshCw size={14} /></IconButton>
      </div>

      {isLoading ? <Spinner /> : violations.length === 0 ? (
        <EmptyState icon={filter === false ? <CheckCircle2 /> : <Search />} title={filter === false ? t('pagina_grc.sin_violaciones_pendientes') : t('pagina_grc.sin_violaciones_registradas')} description={filter === false ? t('pagina_grc.no_hay_violaciones_sod_pendientes_de') : t('pagina_grc.no_hay_violaciones_registradas')} />
      ) : (
        <div className="u-stack-10">
          {violations.map(v => (
            <div key={v.id} className={`ds-card ds-card--compacto grc-page-incompatibilidad${v.resolved ? ' grc-page-incompatibilidad--resuelta' : ''}`}>
              <div className="grc-cabecera-regla">
                <div>
                  <div className="grc-fila-regla-nombre">
                    <span className={`u-sm-700 ${v.resolved ? 'grc-page-estado-correcto' : 'grc-page-estado-pendiente'}`}>{v.resolved ? t('pagina_grc.resuelta') : t('pagina_grc.pendiente')}</span>
                    {v.role && <StatusBadge caps={false}>{roles.find(r => r.id === v.role)?.label || v.role}</StatusBadge>}
                  </div>
                  <div className="grc-texto-principal">
                    {t('pagina_grc.usuario')}{' '}<strong><EnlaceAFicha tipo="persona" id={v.user_id} nombre={v.user_name} /></strong>{' '}{t('pagina_grc.contexto')}{' '}{v.context_type === 'approval_request' ? t('pagina_grc.aprobaciones') : moduleInfo(traducir)(v.context_type || '').label}
                  </div>
                  {reglaDe(v) && <div className="u-text2-sm">{reglaDe(v)}</div>}
                  <div className="u-text3-xs-mt2">{t('pagina_grc.detectada')}{' '}{fmtDateTime(v.detected_at)}</div>
                  {v.resolved_by_name && <div className="u-text3-xs-mt2">{t('pagina_grc.resuelta_por', { nombre: v.resolved_by_name })}</div>}
                  {v.resolution_note && <div className="grc-nota-resolucion">{traducir('grc.resolucion')} {v.resolution_note}</div>}
                </div>
                {!v.resolved && (
                  <Button size="sm" variant="secondary" icon={<Check />} onClick={async () => {
                    const note = await pedirTexto({ title: t('pagina_grc.resolver_violacion'), message: t('pagina_grc.puedes_anadir_una_nota_de_resolucion'), label: t('pagina_grc.nota_de_resolucion_opcional'), multiline: true, confirmLabel: t('pagina_grc.resolver') })
                    if (note === null) return
                    resolve({ id: v.id, note })
                  }}>
                    {t('pagina_grc.resolver_2')}
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
