/**
 * Gestión de cambios del service desk (pestaña «Cambios»).
 *
 * 16-11-2026 (pasada de diseño): pestañas de vista con <Tabs> del kit (antes
 * botones a mano); estado y riesgo con <StatusBadge> (antes píldoras propias y
 * un «⚠»); botones de fila y del panel con <Button> e iconos lucide (antes
 * «✏» y botones teñidos a mano); vacío con icono lucide y acción; filtro de
 * estado en una barra con `ds-input`; fechas con el formateador de la app;
 * textos sin anglicismos («solicitud de cambio», «responsable», «vuelta atrás»).
 */
import { useId, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Ban, CalendarDays, GitPullRequest, List, Package, Pencil, Plus, Snowflake, Users, X } from 'lucide-react'

import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { confirmar } from '../../context/ConfirmContext'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'
import { changesApi, cmdbApi, sdChangePlanningApi } from '../../services/api'
import type { CambioItsm, CambioItsmDetalle, EstadoDeCambio } from '../../services/api/tipos-cambios'
import { CalendarioCambios, Congelaciones, PanelCab, Versiones } from './CambiosPlanificacion'
import { useAppT } from '../../i18n/AppLangContext'
import { Button, Drawer, Spinner, EmptyState, Modal, PieDeModal, StatusBadge, Tabs, IconButton, Pulsable, Select, SelectRico, TablaSimple, useSort, SortableTH, ariaSort, useErroresDeCampo, Input, Textarea, Chip } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui/StatusBadge'
import { useAppLang } from '../../i18n/AppLangContext'
import { etiquetaSd } from './sdUtils'
import DateInput from '../../components/ui/DateInput'
import { SELECTOR_LIST_SIZE } from '../../constants/pagination'
import './ChangeManagementTab.css'
import AnalisisDelCambio from '../../components/servicedesk/AnalisisDelCambio'
import PanelDelCab from '../../components/servicedesk/PanelDelCab'
import SeccionPir from '../../components/pir/SeccionPir'
import { cambiosEstandarApi } from '../../services/api/cambiosEstandar'

type ChangeId = string | number
/** El listado manda `serialize_change`; el detalle, ademas, los textos largos. */
type ChangeItem = CambioItsm & Partial<Omit<CambioItsmDetalle, keyof CambioItsm>>

interface ChangeFormData {
  title: string
  description: string
  change_type: string
  risk: string
  priority: string
  business_justification: string
  implementation_plan: string
  rollback_plan: string
  test_plan: string
  impact_description?: string
  planned_start: string
  planned_end: string
  downtime_minutes?: number
  affected_cis?: string[]
  release_id?: string | null
  /** Modelo del catálogo de cambios estándar (A-SD19): sin él, el cambio no es estándar. */
  standard_model_id?: string | null
}

interface StatusAction {
  label: string
  next?: EstadoDeCambio
  action?: 'approve' | 'reject' | 'open'
}

const CHANGE_STATUS_KIND: Record<string, StatusBadgeKind> = {
  draft: 'neutral',
  submitted: 'accent',
  cab_review: 'warning',
  approved: 'success',
  scheduled: 'purple',
  in_progress: 'accent',
  implemented: 'success',
  post_review: 'warning',
  closed_success: 'success',
  closed_failed: 'danger',
  cancelled: 'neutral',
}

const RISK_KIND: Record<string, StatusBadgeKind> = { low: 'success', medium: 'warning', high: 'orange', critical: 'danger' }

const RISKS = ['low', 'medium', 'high', 'critical'] as const
const CHANGE_TYPES = ['standard', 'normal', 'emergency'] as const
const ESTADOS_FILTRO = ['draft', 'submitted', 'cab_review', 'approved', 'scheduled', 'in_progress', 'implemented', 'post_review', 'closed_success', 'closed_failed', 'cancelled']
/** Implantado o cerrado ya no se cancela: el servidor responde 409. */
const CANCELABLES = ['draft', 'submitted', 'cab_review', 'approved', 'scheduled', 'in_progress']

function EstadoBadge({ status }: { status?: string | null }) {
  return <StatusBadge kind={CHANGE_STATUS_KIND[status ?? ''] ?? 'neutral'} caps={false} className="chgm-nowrap">{etiquetaSd('chg_st', status)}</StatusBadge>
}

function RiesgoBadge({ risk }: { risk?: string | null }) {
  const { t } = useAppLang()
  if (!risk) return null
  return <StatusBadge kind={RISK_KIND[risk] ?? 'neutral'} caps={false} className="chgm-nowrap">{t(`changemanagement.risk_${risk}`)}</StatusBadge>
}

function ChangeDetailPanel({
  change,
  onClose,
  onEdit,
  onAction,
  statusActions,
}: {
  change: ChangeItem
  onClose: () => void
  onEdit: (change: ChangeItem) => void
  onAction: (change: ChangeItem, action: StatusAction) => void
  statusActions: Record<string, StatusAction[]>
}) {
  const { t } = useAppLang()
  const { data: detail, isLoading } = useQuery({
    queryKey: ['sd-change-detail', change.id],
    queryFn: () => changesApi.get(change.id).then(r => r.data),
  })

  const c = detail || change

  const Section = ({ title, content: text }: { title: string; content?: string | null }) => text ? (
    <div className="u-mb-16">
      <div className="chgm-sec__title">{title}</div>
      <div className="chgm-sec__body">{text}</div>
    </div>
  ) : null

  const { puede } = useAuth()
  const gestiona = puede('sd.administrar')
  // El comité ya se ve aquí mismo: su botón solo sirve en la lista.
  const actions = gestiona ? (statusActions[c.status || ''] || []).filter(a => a.action !== 'open') : []
  const qc = useQueryClient()
  const toast = useToast()
  const { mutate: cancelar, isPending: cancelando } = useMutation({
    mutationFn: () => changesApi.delete(c.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-changes'] }); qc.invalidateQueries({ queryKey: ['sd-change-detail', c.id] }); toast.success(t('soporte88.cambio_cancelado')); onClose() },
    onError: (e: unknown) => toast.error(extractErr(e, t('changemanagement.error_actualizar'))),
  })
  const pedirCancelar = async () => {
    if (await confirmar({ message: t('soporte88.cancelar_cambio_confirmar', { n: c.number ?? '' }), danger: true })) cancelar()
  }

  // D-36 (duplicados, 30-11-2026): `Drawer` del kit (fondo, Esc, foco); antes un panel
  // fijo propio con `role="dialog"` sin trampa de foco ni Esc.
  return (
    <Drawer onClose={onClose} size="lg" ariaLabel={c.title || c.number} avisarSinGuardar={false}
      className="chgm-panel">
      <div className="chgm-panel__head">
        <div className="chgm-panel__top">
          <div className="chgm-panel__titlebox">
            <div className="chgm-panel__meta">
              <span className="chgm-panel__number">{c.number}</span>
              <EstadoBadge status={c.status} />
              <RiesgoBadge risk={c.risk} />
              <span className="u-text3-xs">{etiquetaSd('chg_type', c.change_type)}</span>
            </div>
            <div className="chgm-panel__title">{c.title}</div>
          </div>
          <IconButton ariaLabel={t('changemanagement.cerrar_detalle')} onClick={onClose} data-cierra-dialogo=""><X size={16} aria-hidden /></IconButton>
        </div>
        <div className="chgm-panel__actions">
          {gestiona && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => onEdit(c)}>{t('changemanagement.editar')}</Button>}
          {actions.map(a => (
            <Button size="sm" key={a.label} onClick={() => { onAction(c, a); onClose() }}>{a.label}</Button>
          ))}
          {puede('sd.gestionar') && CANCELABLES.includes(c.status ?? '') && (
            <Button size="sm" variant="ghost" icon={<Ban />} loading={cancelando} onClick={() => { void pedirCancelar() }}>{t('soporte88.cancelar_cambio')}</Button>
          )}
        </div>
      </div>

      <div className="chgm-panel__body">
        {isLoading ? <Spinner /> : <>
          {c.rejected_reason && (
            <div role="status" className="chgm-rejected">{c.rejected_reason}</div>
          )}
          <PanelCab changeId={c.id} />
          <AnalisisDelCambio cambio={c} />
          {/* Migración 206 (docs/PIR.md): revisión posterior a la implantación del cambio. */}
          <SeccionPir origen="change" origenId={c.id} compacta />
          <div className="chgm-facts">
            {[
              ['solicitante', c.requester || '—'],
              ['owner', c.owner || '—'],
              ['inicio_planif', fmtDateTime(c.planned_start)],
              ['fin_planif', fmtDateTime(c.planned_end)],
              ['inicio_real', fmtDateTime(c.actual_start)],
              ['fin_real', fmtDateTime(c.actual_end)],
              ['downtime', c.downtime_minutes ? t('changemanagement.n_min', { n: c.downtime_minutes }) : '—'],
              ['aprobado', fmtDateTime(c.approved_at)],
            ].map(([key, val]) => (
              <div key={key} className="chgm-fact">
                <div className="chgm-fact__label">{t(`changemanagement.${key}`)}</div>
                <div className="chgm-fact__value">{val}</div>
              </div>
            ))}
          </div>
          <Section title={t('changemanagement.descripcion')} content={c.description} />
          <Section title={t('changemanagement.justificacion_de_negocio')} content={c.business_justification} />
          <Section title={t('changemanagement.plan_de_implementacion')} content={c.implementation_plan} />
          <Section title={t('changemanagement.plan_de_rollback')} content={c.rollback_plan} />
          <Section title={t('changemanagement.plan_de_pruebas')} content={c.test_plan} />
          <Section title={t('changemanagement.descripcion_de_impacto')} content={c.impact_description} />
        </>}
      </div>
    </Drawer>
  )
}


function ChangeEditModal({ change, onClose, onSaved }: { change: ChangeItem; onClose: () => void; onSaved: () => void }) {
  const { t } = useAppLang()
  const idPrefix = useId()
  const toast = useToast()
  const [form, setForm] = useState<ChangeFormData>({
    title: change.title || '',
    description: change.description || '',
    change_type: change.change_type || 'normal',
    risk: change.risk || 'medium',
    priority: change.priority || 'p3_medium',
    business_justification: change.business_justification || '',
    implementation_plan: change.implementation_plan || '',
    rollback_plan: change.rollback_plan || '',
    test_plan: change.test_plan || '',
    impact_description: change.impact_description || '',
    planned_start: change.planned_start ? change.planned_start.replace(' ', 'T').slice(0, 16) : '',
    planned_end: change.planned_end ? change.planned_end.replace(' ', 'T').slice(0, 16) : '',
    downtime_minutes: change.downtime_minutes || 0,
    affected_cis: change.affected_cis ?? [],
    release_id: change.release_id ?? null,
  })
  const ts = useAppT()
  const { data: cis = [] } = useQuery<{ id: string; name: string; code?: string }[]>({
    queryKey: ['sd-cmdb-items'], queryFn: () => cmdbApi.sdList({ page_size: SELECTOR_LIST_SIZE }).then(r => r.data),
  })
  const { data: versiones = [] } = useQuery({
    queryKey: ['sd-releases'], queryFn: () => sdChangePlanningApi.releases().then(r => r.data),
  })
  const alternarCi = (id: string) => setForm(f => ({ ...f, affected_cis: (f.affected_cis ?? []).includes(id)
    ? (f.affected_cis ?? []).filter(x => x !== id) : [...(f.affected_cis ?? []), id] }))
  const camposB = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: (data: ChangeFormData) => changesApi.update(change.id, data),
    onSuccess: onSaved,
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, t('changemanagement.error_guardar'))) },
  })
  const set = (k: keyof ChangeFormData) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const rawValue = e.target.value
    const nextValue = k === 'downtime_minutes' ? Number(rawValue) : rawValue
    setForm((f) => ({ ...f, [k]: nextValue }))
  }

  return (
    <Modal open title={t('changemanagement.editar_titulo', { number: change.number })} onClose={onClose} size="lg">
      <div className="ui-rejilla-campos chgm-form--scroll">
        <Input error={camposB.de('title')} className="ui-rejilla-campos__ancho" label={t('changemanagement.titulo')} id={`${idPrefix}-title`} value={form.title} onChange={set('title')} />
        <Select error={camposB.de('change_type')} label={t('changemanagement.tipo_de_cambio')} placeholder={false} id={`${idPrefix}-change-type`} value={form.change_type} onChange={set('change_type')}>{CHANGE_TYPES.map(v => <option key={v} value={v}>{t(`changemanagement.opt_${v}`)}</option>)}</Select>
        <Select error={camposB.de('risk')} label={t('changemanagement.riesgo')} placeholder={false} id={`${idPrefix}-risk`} value={form.risk} onChange={set('risk')}>{RISKS.map(v => <option key={v} value={v}>{t(`changemanagement.risk_${v}`)}</option>)}</Select>
        <DateInput error={camposB.de('planned_start')} label={t('changemanagement.inicio_planificado')} id={`${idPrefix}-planned-start`} withTime value={form.planned_start} onChange={set('planned_start')} />
        <DateInput error={camposB.de('planned_end')} label={t('changemanagement.fin_planificado')} id={`${idPrefix}-planned-end`} withTime value={form.planned_end} onChange={set('planned_end')} />
        <Input error={camposB.de('downtime_minutes')} label={t('changemanagement.downtime_estimado')} id={`${idPrefix}-downtime`} type="number" value={form.downtime_minutes} onChange={set('downtime_minutes')} min="0" />
        <Select error={camposB.de('release_id')} label={ts('sd_cfg.chg_release')} placeholder={false} id={`${idPrefix}-release`} value={form.release_id ?? ''} onChange={e => { camposB.limpiar('release_id'); setForm(f => ({ ...f, release_id: e.target.value || null })) }}>
            <option value="">{ts('sd_cfg.chg_none')}</option>
            {versiones.filter(v => v.status !== 'released' && v.status !== 'cancelled').map(v => <option key={v.id} value={v.id}>{v.name}{v.version ? ` ${v.version}` : ''}</option>)}
          </Select>
        <div className="ui-rejilla-campos__ancho" role="group" aria-labelledby={`${idPrefix}-cis-et`}><span id={`${idPrefix}-cis-et`} className="chgm-label">{ts('sd_cfg.chg_affected_cis')}</span>
          <div className="chgm-cis">
            {cis.map(ci => {
              const on = (form.affected_cis ?? []).includes(ci.id)
              return <Chip key={ci.id} activo={on} onClick={() => alternarCi(ci.id)}>{ci.code ? `${ci.code} · ` : ''}{ci.name}</Chip>
            })}
          </div></div>
        <Textarea error={camposB.de('description')} className="ui-rejilla-campos__ancho" label={t('changemanagement.descripcion_2')} id={`${idPrefix}-description`} value={form.description} onChange={set('description')} rows={3} />
        <Textarea error={camposB.de('business_justification')} className="ui-rejilla-campos__ancho" label={t('changemanagement.justificacion_de_negocio')} id={`${idPrefix}-business-justification`} value={form.business_justification} onChange={set('business_justification')} rows={2} />
        <Textarea error={camposB.de('implementation_plan')} label={t('changemanagement.plan_de_implementacion')} id={`${idPrefix}-implementation-plan`} value={form.implementation_plan} onChange={set('implementation_plan')} rows={4} />
        <Textarea error={camposB.de('rollback_plan')} label={t('changemanagement.plan_de_rollback')} id={`${idPrefix}-rollback-plan`} value={form.rollback_plan} onChange={set('rollback_plan')} rows={4} />
        <Textarea error={camposB.de('test_plan')} label={t('changemanagement.plan_de_pruebas')} id={`${idPrefix}-test-plan`} value={form.test_plan} onChange={set('test_plan')} rows={3} />
        <Textarea error={camposB.de('impact_description')} label={t('changemanagement.descripcion_de_impacto')} id={`${idPrefix}-impact-description`} value={form.impact_description} onChange={set('impact_description')} rows={3} />
        <PieDeModal><Button variant="secondary" onClick={onClose}>{t('changemanagement.cancelar')}</Button><Button onClick={() => mutate(form)} disabled={isPending || !form.title} loading={isPending}>{t('changemanagement.guardar_cambios')}</Button></PieDeModal>
      </div>
    </Modal>
  )
}

function NewChangeModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const idCampo = useId()
  const { t } = useAppLang()
  const idPrefix = useId()
  const toast = useToast()
  const [form, setForm] = useState<ChangeFormData>({
    title: '', description: '', change_type: 'normal', risk: 'medium', priority: 'p3_medium', business_justification: '', implementation_plan: '', rollback_plan: '', test_plan: '', planned_start: '', planned_end: '',
  })
  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    // El tipo lo fija el servidor: `standard` solo con un modelo vigente del catálogo.
    mutationFn: (data: ChangeFormData) => changesApi.create(data.change_type === 'standard' ? data : { ...data, standard_model_id: null }),
    onSuccess: onSaved,
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const set = (k: keyof ChangeFormData) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const rawValue = e.target.value
    const nextValue = k === 'downtime_minutes' ? Number(rawValue) : rawValue
    setForm((f) => ({ ...f, [k]: nextValue }))
  }

  // Catálogo de cambios estándar (A-SD19): solo los modelos que hoy valen.
  const { data: modelos = [] } = useQuery({
    queryKey: ['sd-standard-changes', 'vigentes'],
    queryFn: () => cambiosEstandarApi.listar({ solo_vigentes: true }),
    enabled: form.change_type === 'standard',
  })
  const elegirModelo = (id: string) => {
    campos.limpiar('standard_model_id')
    const m = modelos.find(x => x.id === id)
    setForm(f => ({
      ...f, standard_model_id: id || null,
      implementation_plan: f.implementation_plan || m?.procedure || '',
      rollback_plan: f.rollback_plan || m?.rollback_plan || '',
      test_plan: f.test_plan || m?.test_plan || '',
    }))
  }

  return (
    <Modal open title={t('changemanagement.nuevo_change_request')} onClose={onClose} size="lg">
      <div className="ui-rejilla-campos">
        <Input error={campos.de('title')} className="ui-rejilla-campos__ancho" label={t('changemanagement.titulo')} id={`${idPrefix}-title`} value={form.title} onChange={set('title')} placeholder={t('changemanagement.titulo_del_cambio')} />
        <Select error={campos.de('change_type')} label={t('changemanagement.tipo_de_cambio')} placeholder={false} id={`${idCampo}-1`} value={form.change_type} onChange={set('change_type')}>{CHANGE_TYPES.map(v => <option key={v} value={v}>{t(`changemanagement.opt_${v}`)}</option>)}</Select>
        {form.change_type === 'standard' && (
          <div className="ui-rejilla-campos__ancho">
            <SelectRico label={t('changemanagement.modelo_estandar')} required valor={form.standard_model_id ?? ''} onChange={elegirModelo}
              placeholder={modelos.length ? t('changemanagement.elige_modelo_estandar') : t('changemanagement.sin_modelos_estandar')}
              hint={t('changemanagement.modelo_estandar_ayuda')} error={campos.de('standard_model_id')}
              opciones={modelos.map(m => ({ valor: m.id, etiqueta: m.name, descripcion: [t(`changemanagement.risk_${m.max_risk}`), m.description].filter(Boolean).join(' · ') }))} />
          </div>
        )}
        <Select error={campos.de('risk')} label={t('changemanagement.riesgo')} placeholder={false} id={`${idCampo}-2`} value={form.risk} onChange={set('risk')}>{RISKS.map(v => <option key={v} value={v}>{t(`changemanagement.risk_${v}`)}</option>)}</Select>
        <DateInput error={campos.de('planned_start')} label={t('changemanagement.inicio_planificado')} id={`${idCampo}-3`} withTime value={form.planned_start} onChange={set('planned_start')} />
        <DateInput error={campos.de('planned_end')} label={t('changemanagement.fin_planificado')} id={`${idCampo}-4`} withTime value={form.planned_end} onChange={set('planned_end')} />
        <Textarea error={campos.de('description')} className="ui-rejilla-campos__ancho" label={t('changemanagement.descripcion_2')} id={`${idCampo}-5`} value={form.description} onChange={set('description')} rows={3} />
        <Textarea error={campos.de('business_justification')} className="ui-rejilla-campos__ancho" label={t('changemanagement.justificacion_de_negocio')} id={`${idCampo}-6`} value={form.business_justification} onChange={set('business_justification')} rows={2} />
        <Textarea error={campos.de('implementation_plan')} label={t('changemanagement.plan_de_implementacion')} id={`${idCampo}-7`} value={form.implementation_plan} onChange={set('implementation_plan')} rows={3} />
        <Textarea error={campos.de('rollback_plan')} label={t('changemanagement.plan_de_rollback')} id={`${idCampo}-8`} value={form.rollback_plan} onChange={set('rollback_plan')} rows={3} />
        <PieDeModal><Button variant="secondary" onClick={onClose}>{t('changemanagement.cancelar')}</Button><Button onClick={() => mutate(form)} disabled={isPending || !form.title || !form.description || (form.change_type === 'standard' && !form.standard_model_id)} loading={isPending}>{t('changemanagement.crear_change_request')}</Button></PieDeModal>
      </div>
    </Modal>
  )
}

export default function ChangeManagementTab() {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const [showNew, setShowNew] = useState(false)
  const [editing, setEditing] = useState<ChangeItem | null>(null)
  // PENDIENTE 88: el cambio abierto vive en la dirección (`?cambio=`).
  const [abierto, abrir, cerrarDetalle] = useFichaEnUrl('cambio')
  const [filterStatus, setFilterStatus] = useState('')
  const ts = useAppT()
  // Crear, editar y mover un cambio: la misma capacidad que exige el servidor (16-12-2026).
  const { puede } = useAuth()
  const gestiona = puede('sd.administrar')
  const [vista, setVista] = useState<'list' | 'calendar' | 'releases' | 'blackouts' | 'cab'>('list')

  const { data: changes = [], isLoading } = useQuery<ChangeItem[]>({
    queryKey: ['sd-changes', filterStatus],
    queryFn: () => changesApi.list({ status: filterStatus || undefined }).then(r => r.data),
  })

  const { mutate: approve } = useMutation({
    mutationFn: ({ id, approved }: { id: ChangeId; approved: boolean }) => changesApi.approve(id, { approved }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-changes'] }); toast.success(t('changemanagement.change_actualizado')) },
    onError: (e: unknown) => toast.error(extractErr(e, t('changemanagement.error_actualizar'))),
  })

  const { sort: changeSort, setSort: setChangeSort, sortedData: sortedChanges } = useSort(changes, 'number')

  const STATUS_ACTIONS: Record<string, StatusAction[]> = {
    draft: [{ label: t('changemanagement.act_enviar_revision'), next: 'submitted' }],
    submitted: [{ label: t('changemanagement.act_enviar_cab'), next: 'cab_review' }],
    // Se vota en el panel del cambio: cada miembro del CAB, con motivo si es en contra.
    cab_review: [{ label: ts('sd_cfg.chg_cab'), action: 'open' }],
    approved: [{ label: t('changemanagement.act_programar'), next: 'scheduled' }],
    scheduled: [{ label: t('changemanagement.act_iniciar'), next: 'in_progress' }],
    in_progress: [{ label: t('changemanagement.act_implementado'), next: 'implemented' }],
    implemented: [{ label: t('changemanagement.act_cerrar_exito'), next: 'closed_success' }, { label: t('changemanagement.act_cerrar_fallo'), next: 'closed_failed' }],
  }

  const handleAction = (c: ChangeItem, action: StatusAction) => {
    if (action.action === 'open') { abrir(String(c.id)); return }
    if (action.action === 'approve') { approve({ id: c.id, approved: true }); return }
    if (action.action === 'reject') { approve({ id: c.id, approved: false }); return }
    changesApi.update(c.id, { status: action.next })
      .then(() => { qc.invalidateQueries({ queryKey: ['sd-changes'] }); toast.success(t('changemanagement.estado_actualizado')) })
        .catch((e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)))
  }

  const nuevo = gestiona && <Button icon={<Plus />} onClick={() => setShowNew(true)}>{t('changemanagement.nuevo_change_request_2')}</Button>

  return (
    <div className="u-stack-16">
      <Tabs
        ariaLabel={t('changemanagement.vistas')}
        active={vista}
        onChange={id => setVista(id as typeof vista)}
        items={[
          { id: 'list', label: ts('sd_cfg.chg_list'), icon: <List size={14} /> },
          { id: 'calendar', label: ts('sd_cfg.chg_calendar'), icon: <CalendarDays size={14} /> },
          { id: 'releases', label: ts('sd_cfg.chg_releases'), icon: <Package size={14} /> },
          { id: 'blackouts', label: ts('sd_cfg.chg_blackouts'), icon: <Snowflake size={14} /> },
          { id: 'cab', label: ts('sd_mercado.panel_cab'), icon: <Users size={14} /> },
        ]}
      />
      {vista === 'calendar' && <CalendarioCambios onOpen={abrir} />}
      {vista === 'releases' && <Versiones onOpen={abrir} />}
      {vista === 'blackouts' && <Congelaciones />}
      {vista === 'cab' && <PanelDelCab onOpen={abrir} />}
      {vista === 'list' && <>
      <div className="chgm-toolbar">
        <Select suelto placeholder={false} value={filterStatus} onChange={e => setFilterStatus(e.target.value)} aria-label={t('changemanagement.filtrar_estado')} className="chgm-filter">
          <option value="">{t('changemanagement.todos_los_estados')}</option>
          {ESTADOS_FILTRO.map(s => <option key={s} value={s}>{etiquetaSd('chg_st', s)}</option>)}
        </Select>
        {nuevo}
      </div>

      {isLoading ? <Spinner /> : changes.length === 0
        ? <EmptyState icon={<GitPullRequest />} title={t('changemanagement.sin_cambios_registrados')} description={t('changemanagement.sin_cambios_desc')} action={filterStatus ? undefined : nuevo || undefined} />
        : <div className="u-scroll-x">
          <TablaSimple claseTabla="u-table">
            <thead><tr className="chgm-head-row"><th aria-sort={ariaSort(changeSort, 'number')} className="ui-tabla__sin-salto"><SortableTH col="number" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.numero')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'title')} className="ui-tabla__sin-salto"><SortableTH col="title" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.titulo_2')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'change_type')} className="ui-tabla__sin-salto"><SortableTH col="change_type" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.tipo')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'risk')} className="ui-tabla__sin-salto"><SortableTH col="risk" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.riesgo')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'status')} className="ui-tabla__sin-salto"><SortableTH col="status" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.estado')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'planned_start')} className="ui-tabla__sin-salto"><SortableTH col="planned_start" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.inicio_planif')}</SortableTH></th><th aria-sort={ariaSort(changeSort, 'owner')} className="ui-tabla__sin-salto"><SortableTH col="owner" sort={changeSort} onSort={setChangeSort}>{t('changemanagement.owner')}</SortableTH></th><th className="chgm-th-plain">{t('changemanagement.acciones')}</th></tr></thead>
            <tbody>
              {sortedChanges.map(c => {
                // El comité se abre sin permiso de gestión: allí vota quien tiene voto.
                const actions = (STATUS_ACTIONS[c.status ?? ''] || []).filter(a => gestiona || a.action === 'open')
                return (
                  <tr key={c.id} className="u-border-b">
                    <td className="chgm-td chgm-td--number">{c.number}</td>
                    <td className="chgm-td chgm-td--title"><Pulsable onClick={() => abrir(String(c.id))} className="chgm-title-btn" title={c.title}>{c.title}</Pulsable></td>
                    <td className="chgm-td chgm-td--muted-xs">{etiquetaSd('chg_type', c.change_type)}</td>
                    <td className="chgm-td"><RiesgoBadge risk={c.risk} /></td>
                    <td className="chgm-td"><EstadoBadge status={c.status} /></td>
                    <td className="chgm-td chgm-td--muted-xs">{fmtDateTime(c.planned_start)}</td>
                    <td className="chgm-td chgm-td--owner">{c.owner || '—'}</td>
                    <td className="chgm-td"><div className="chgm-row-actions">
                      {gestiona && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEditing(c)}>{t('changemanagement.editar')}</Button>}
                      {actions.map(a => <Button size="sm" variant="secondary" key={a.label} onClick={() => handleAction(c, a)}>{a.label}</Button>)}
                    </div></td>
                  </tr>
                )
              })}
            </tbody>
          </TablaSimple>
        </div>}

      </>}
      {showNew && <NewChangeModal onClose={() => setShowNew(false)} onSaved={() => { qc.invalidateQueries({ queryKey: ['sd-changes'] }); setShowNew(false); toast.success(t('changemanagement.cr_creado')) }} />}
      {editing && <ChangeEditModal change={editing} onClose={() => setEditing(null)} onSaved={() => { qc.invalidateQueries({ queryKey: ['sd-changes'] }); setEditing(null); toast.success(t('changemanagement.cr_actualizado')) }} />}
      {abierto && <ChangeDetailPanel key={abierto} change={changes.find(c => String(c.id) === abierto) ?? { id: abierto } as ChangeItem} onClose={cerrarDetalle} onEdit={c => { setEditing(c); cerrarDetalle() }} onAction={handleAction} statusActions={STATUS_ACTIONS} />}
    </div>
  )
}
