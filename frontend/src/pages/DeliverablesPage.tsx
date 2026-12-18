import { useState, useId } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal, pedirTexto } from '../context/ConfirmContext'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { deliverablesApi } from '../services/api'
import { useListaDeProyectos, useListaDeUsuarios } from '../hooks/useListas'
import type { Entregable } from '../services/api/tipos-alm'
import { Button, Modal, PieDeModal, Spinner, EmptyState, KpiCard, IconButton, useSort, SortableTH, Tabs, Pulsable, Select, useErroresDeCampo, Input, Textarea, SelectorDeContexto } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertTriangle, Building2, CalendarDays, Check, CheckCircle2, ChevronDown, ClipboardList, Eye, FolderKanban, Globe, MessageSquare, Package, Pencil, Plus, RefreshCw, Send, Trash2, User, XCircle } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { fmtDate, fmtNumber, extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import FichaDeEntregable from '../components/entregables/FichaDeEntregable'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { useAppT } from '../i18n/AppLangContext'
import DateInput from '../components/ui/DateInput'
import { FULL_LIST_SIZE } from '../constants/pagination'
import './DeliverablesPage.css'

interface DeliverableFormState {
  name: string
  description: string
  format: string
  planned_date: string
  owner_id: string
  client_contact: string
  acceptance_criteria: string
  document_url: string
  sort_order: number
}

/** Estados del entregable; la etiqueta es `deliverables.estado_<clave>`. */
const STATUS_CFG = {
  planned:     { color: 'var(--text-2)', Icon: ClipboardList as LucideIcon },
  in_progress: { color: 'var(--accent)', Icon: RefreshCw as LucideIcon },
  in_review:   { color: 'var(--warning)', Icon: Eye as LucideIcon },
  delivered:   { color: 'var(--purple)', Icon: Send as LucideIcon },
  accepted:    { color: 'var(--success)', Icon: CheckCircle2 as LucideIcon },
  rejected:    { color: 'var(--danger)', Icon: XCircle as LucideIcon },
}
type EstadoEntregable = keyof typeof STATUS_CFG
const estadoDe = (s?: string | null): EstadoEntregable => (s && s in STATUS_CFG ? s : 'planned') as EstadoEntregable
const colorVar = (color: string) => ({ '--dlv-color': color } as CSSProperties)

function EstadoDeEntregable({ estado }: { estado?: string | null }) {
  const t = useAppT()
  const clave = estadoDe(estado)
  const { color, Icon } = STATUS_CFG[clave]
  return <span className="dlv-ov__status" style={colorVar(color)}><Icon size={12} aria-hidden />{t(`deliverables.estado_${clave}`)}</span>
}

function StatusDropdown({ del, onUpdate }: { del: Entregable; onUpdate: (status: string) => void }) {
  const t = useAppT()
  const [open, setOpen] = useState(false)
  const estado = estadoDe(del.status)
  const cfg = STATUS_CFG[estado]
  return (
    <div className="dlv-status">
      <Pulsable type="button" className="dlv-status__btn" style={colorVar(cfg.color)}
        aria-haspopup="menu" aria-expanded={open}
        onKeyDown={e => { if (e.key === 'Escape') setOpen(false) }}
        aria-label={t('deliverables.cambiar_estado', { estado: t(`deliverables.estado_${estado}`) })}
        onClick={e => { e.stopPropagation(); setOpen(o => !o) }}>
        <cfg.Icon size={12} aria-hidden /> {t(`deliverables.estado_${estado}`)} <ChevronDown size={12} aria-hidden />
      </Pulsable>
      {open && (
        <>
          <div role="presentation" className="dlv-status__backdrop" onMouseDown={() => setOpen(false)} />
          <div className="dlv-status__menu" role="menu" tabIndex={-1} onKeyDown={e => { if (e.key === 'Escape') setOpen(false) }}>
            {(Object.keys(STATUS_CFG) as EstadoEntregable[]).map((s) => { const Icono = STATUS_CFG[s].Icon; return (
              <Pulsable key={s} type="button" role="menuitemradio" aria-checked={del.status === s} className="dlv-status__item"
                onClick={() => { onUpdate(s); setOpen(false) }}>
                <Icono size={13} aria-hidden /> {t(`deliverables.estado_${s}`)}
              </Pulsable>
            ) })}
          </div>
        </>
      )}
    </div>
  )
}

function DeliverableFormModal({ del, projectId, onClose }: { del?: Entregable | null; projectId: string; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const isEdit = !!del?.id
  // 23-11-2026 (04 A8): lista compartida; el tamaño de página entra en la clave (antes `['users']` a secas).
  const { data: users = [] } = useListaDeUsuarios({ page_size: FULL_LIST_SIZE })
  const [form, setForm] = useState<DeliverableFormState>({
    name: del?.name || '',
    description: del?.description || '',
    format: del?.format || '',
    planned_date: del?.planned_date || '',
    owner_id: del?.owner_id != null ? String(del.owner_id) : '',
    client_contact: del?.client_contact || '',
    acceptance_criteria: del?.acceptance_criteria || '',
    document_url: del?.document_url || '',
    sort_order: del?.sort_order || 0,
  })
  const set = <K extends keyof DeliverableFormState>(k: K) => (e: { target: { value: string } }) => { campos.limpiar(k); setForm((f) => ({ ...f, [k]: e.target.value as DeliverableFormState[K] })) }

  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: ({ document_url, ...resto }: DeliverableFormState) => {
      const data = { ...resto, planned_date: resto.planned_date || null, owner_id: resto.owner_id || null }
      return isEdit ? deliverablesApi.updateInProject(projectId, del!.id, { ...data, document_url: document_url.trim() || null }) : deliverablesApi.createForProject(projectId, data)
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['deliverables'] }); qc.invalidateQueries({ queryKey: ['deliverables-overview'] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  return (
    <Modal open title={isEdit ? t('deliverables.editar_entregable') : t('deliverables.nuevo_entregable')} onClose={onClose}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" error={campos.de('name')} label={t('deliverables.nombre_obligatorio')} id={`${idCampo}-a139`} value={form.name} onChange={set('name')} placeholder={t('deliverables.nombre_del_entregable')} />
        <Input error={campos.de('format')} label={t('deliverables.formato')} id={`${idCampo}-a143`} value={form.format} onChange={set('format')} placeholder={t('deliverables.formato_de_entrega')} />
        <DateInput error={campos.de('planned_date')} label={t('deliverables.fecha_planificada')} id={`${idCampo}-1`} value={form.planned_date} onChange={set('planned_date')} />
        <Select error={campos.de('owner_id')} label={t('deliverables.responsable')} placeholder={false} id={`${idCampo}-2`} value={form.owner_id} onChange={set('owner_id')}>
          <option value="">{t('deliverables.sin_asignar')}</option>
          {users.map(u => <option key={u.id} value={u.id}>{u.full_name}</option>)}
        </Select>
        <Input error={campos.de('client_contact')} label={t('deliverables.contacto_cliente')} id={`${idCampo}-a158`} value={form.client_contact} onChange={set('client_contact')} placeholder={t('deliverables.contacto_del_cliente')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('description')} label={t('deliverables.descripcion')} id={`${idCampo}-3`} value={form.description} onChange={set('description')} rows={2} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('acceptance_criteria')} label={t('deliverables.criterios_de_aceptacion')} id={`${idCampo}-4`} value={form.acceptance_criteria} onChange={set('acceptance_criteria')} rows={2} placeholder={t('deliverables.criterios_de_aceptacion')} />
        {isEdit && <Input className="ui-rejilla-campos__ancho" type="url" error={campos.de('document_url')} label={t('deliverables.documento_url')} value={form.document_url} onChange={set('document_url')} />}
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('deliverables.cancelar')}</Button>
        <Button onClick={() => mutate(form)} disabled={isPending || !form.name} loading={isPending}>
          {isPending ? t('deliverables.guardando') : isEdit ? t('deliverables.guardar') : t('deliverables.crear_entregable')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}

export default function DeliverablesPage(): JSX.Element {
  const t = useAppT()
  const toast = useToast()
  const { puede, user } = useAuth()
  const qc = useQueryClient()
  const [selectedProject, setSelectedProject] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [editing, setEditing] = useState<Entregable | null>(null)
  const [tab, setTab] = useState<'project' | 'overview'>('project')

  const { data: projects = [] } = useListaDeProyectos()

  const { data: delivData, isLoading } = useQuery({
    queryKey: ['deliverables', selectedProject],
    queryFn: () => deliverablesApi.listByProject(selectedProject).then(r => r.data),
    enabled: !!selectedProject,
  })

  const { data: overview = [], isLoading: cargandoOverview } = useQuery({
    queryKey: ['deliverables-overview'],
    queryFn: () => deliverablesApi.overviewAll().then(r => r.data),
    enabled: tab === 'overview',
  })

  const [abierto, abrirFicha, cerrarFicha] = useFichaEnUrl()
  const [filtro, setFiltro] = useState('')
  const gestiona = puede('proyectos.gestionar')
  const refrescar = () => {
    qc.invalidateQueries({ queryKey: ['deliverables'], predicate: c => c.queryKey[1] !== 'ficha' || c.queryKey[2] === abierto })
    qc.invalidateQueries({ queryKey: ['deliverables-overview'] })
    qc.invalidateQueries({ queryKey: ['deliverables-uat'] })
  }
  const { mutate: updateStatus } = useMutation({
    mutationFn: ({ d, status }: { d: Entregable; status: string }) => deliverablesApi.updateInProject(d.project_id, d.id, { status }),
    onSuccess: refrescar,
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: accept } = useMutation({
    mutationFn: (d: Entregable) => deliverablesApi.accept(d.project_id, d.id),
    onSuccess: refrescar,
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: reject } = useMutation({
    mutationFn: ({ d, reason }: { d: Entregable; reason: string }) => deliverablesApi.reject(d.project_id, d.id, reason),
    onSuccess: refrescar,
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: del } = useMutation({
    mutationFn: (d: Entregable) => deliverablesApi.deleteFromProject(d.project_id, d.id),
    onSuccess: () => { cerrarFicha(); refrescar() },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const todos = delivData?.deliverables || []
  const deliverables = !filtro ? todos : todos.filter(d => (filtro === 'retraso' ? d.overdue : d.status === filtro))
  const filtrar = (f: string) => () => setFiltro(v => (v === f ? '' : f))
  const summary = delivData?.summary
  const { sort: ovSort, setSort: setOvSort, sortedData: sortedOverview } = useSort(overview, 'name')

  const acciones = (d: Entregable) => {
    const loEntregoYo = !!d.delivered_by && d.delivered_by === user?.id
    const aviso = loEntregoYo ? t('deliverables.sod_lo_entregaste_tu') : undefined
    const rechazar = async () => {
      const reason = await pedirTexto({ title: t('deliverables.rechazar_titulo'), message: t('deliverables.rechazar_mensaje'), label: t('deliverables.rechazar_motivo'), required: true, multiline: true, danger: true, confirmLabel: t('deliverables.rechazar_confirmar') })
      if (reason) reject({ d, reason })
    }
    if (!gestiona) return <EstadoDeEntregable estado={d.status} />
    return (
      <>
        <StatusDropdown del={d} onUpdate={status => updateStatus({ d, status })} />
        <div className="u-row-6">
          {d.status === 'delivered' && (
            <>
              <Button size="sm" disabled={loEntregoYo} title={aviso} onClick={() => accept(d)}>{t('deliverables.aceptar')}</Button>
              <Button size="sm" variant="danger" disabled={loEntregoYo} title={aviso} onClick={() => { void rechazar() }}>{t('deliverables.rechazar')}</Button>
            </>
          )}
          <IconButton variante="caja" onClick={() => setEditing(d)} ariaLabel={t('deliverables.editar_n', { nombre: d.name })}><Pencil aria-hidden /></IconButton>
          <IconButton variante="caja" tono="peligro" onClick={() => openConfirmGlobal({ message: t('deliverables.confirmar_eliminar'), onConfirm: () => del(d), danger: true })}
            ariaLabel={t('deliverables.eliminar_n', { nombre: d.name })}><Trash2 aria-hidden /></IconButton>
        </div>
      </>
    )
  }

  return (
    <PageShell>
      <PageHeader icon={<Package />} title={t('nav.deliverables')} subtitle={t('deliverables.subtitle')}
        actions={tab === 'project' && selectedProject && puede('proyectos.gestionar')
          ? <Button onClick={() => setShowCreate(true)} icon={<Plus />}>{t('deliverables.new_deliverable')}</Button>
          : undefined} />

      <Tabs
        items={[
          { id: 'project',  label: t('deliverables.tab_por_proyecto'), icon: <FolderKanban size={14} /> },
          { id: 'overview', label: t('deliverables.tab_vista_global'), icon: <Globe size={14} /> },
        ]}
        active={tab}
        onChange={(id) => setTab(id as 'project' | 'overview')}
        className="deliv-tabs"
      />

      {tab === 'project' && (
        <>
          <SelectorDeContexto>
            <Select label={t('uikit.etiqueta_proyecto')} placeholder={false} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
              <option value="">{t('deliverables.seleccionar_proyecto')}</option>
              {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
            </Select>
          </SelectorDeContexto>

          {selectedProject && summary && (summary.total ?? 0) > 0 && (
            <div className="ds-grid-stats dlv-kpis">
              <KpiCard icon={<Package />} label={t('deliverables.kpi_total')} value={fmtNumber(summary.total, 0)} onClick={() => setFiltro('')} />
              <KpiCard icon={<CheckCircle2 />} label={t('deliverables.kpi_aceptados')} value={fmtNumber(summary.accepted, 0)} accent={filtro === 'accepted'} onClick={filtrar('accepted')} />
              <KpiCard icon={<Send />} label={t('deliverables.kpi_entregados')} value={fmtNumber(summary.delivered, 0)} accent={filtro === 'delivered'} onClick={filtrar('delivered')} />
              <KpiCard icon={<AlertTriangle />} label={t('deliverables.kpi_en_retraso')} value={fmtNumber(summary.overdue, 0)} danger={(summary.overdue ?? 0) > 0} onClick={filtrar('retraso')} />
              <KpiCard label={t('deliverables.kpi_completado')} value={`${fmtNumber(summary.completion_pct, 0)}%`} accent />
            </div>
          )}

          {!selectedProject ? (
            <EmptyState icon={<FolderKanban />} title={t('deliverables.selecciona_un_proyecto')} description={t('deliverables.elige_proyecto_desc')} />
          ) : isLoading ? <Spinner /> : filtro && deliverables.length === 0 ? (
            <EmptyState icon={<Package />} title={t('deliverables.nada_con_filtro')} action={<Button variant="secondary" onClick={() => setFiltro('')}>{t('deliverables.ver_todos')}</Button>} />
          ) : deliverables.length === 0 ? (
            <EmptyState icon={<Package />} title={t('deliverables.no_deliverables')} description={t('deliverables.sin_entregables_desc')}
              action={puede('proyectos.gestionar') ? <Button onClick={() => setShowCreate(true)} icon={<Plus />}>{t('deliverables.new_deliverable')}</Button> : undefined} />
          ) : (
            <div className="u-stack-10">
              {deliverables.map(d => {
                const cfg = STATUS_CFG[estadoDe(d.status)]
                return (
                  <div key={d.id} className={d.overdue ? 'ds-card dlv-card dlv-card--overdue' : 'ds-card dlv-card'} style={colorVar(cfg.color)}>
                    <div className="dlv-card__body">
                      <div className="u-flex1">
                        <div className="dlv-card__head">
                          <span className="u-text2-mono-xs">{d.code}</span>
                          <Pulsable className="u-md-700 ficha-enlace" onClick={() => abrirFicha(d.id)}>{d.name}</Pulsable>
                          {d.format && <span className="dlv-card__format">{d.format}</span>}
                          {d.overdue && <span className="dlv-overdue"><AlertTriangle size={12} aria-hidden />{t('deliverables.en_retraso')}</span>}
                        </div>
                        {d.description && <p className="dlv-card__desc">{d.description}</p>}
                        <div className="dlv-card__dates">
                          {d.planned_date && <span className={d.overdue ? 'dlv-date--overdue' : undefined}><CalendarDays size={14} aria-hidden />{t('deliverables.planificado_el', { fecha: fmtDate(d.planned_date) })}</span>}
                          {d.delivered_date && <span className="dlv-date--delivered"><Send size={14} aria-hidden />{t('deliverables.entregado_el', { fecha: fmtDate(d.delivered_date) })}</span>}
                          {d.accepted_date && <span className="u-success"><CheckCircle2 size={14} aria-hidden />{t('deliverables.aceptado_el', { fecha: fmtDate(d.accepted_date) })}</span>}
                          {d.owner_name && <span className="u-text2"><User size={14} aria-hidden /><EnlaceAFicha tipo="persona" id={d.owner_id} nombre={d.owner_name} /></span>}
                          {d.client_contact && <span className="u-text2"><Building2 size={14} aria-hidden />{d.client_contact}</span>}
                        </div>
                        {d.rejection_reason && <div className="dlv-card__rejection"><MessageSquare size={14} aria-hidden />{d.rejection_reason}</div>}
                        {d.acceptance_criteria && <div className="dlv-card__criteria"><Check size={14} aria-hidden />{d.acceptance_criteria}</div>}
                      </div>
                      <div className="dlv-card__actions">{acciones(d)}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </>
      )}

      {tab === 'overview' && (
        cargandoOverview ? <Spinner /> : overview.length === 0 ? (
          <EmptyState icon={<Package />} title={t('deliverables.sin_entregables_en_la_vista_global')} description={t('deliverables.sin_entregables_global_desc')} />
        ) : (
          <div className="ds-card ds-card--plano u-scroll-x">
            <div className="dlv-ov">
              <div className="dlv-ov__row dlv-ov__row--head">
                <SortableTH col="name" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_entregable')}</SortableTH>
                <SortableTH col="project_code" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_proyecto')}</SortableTH>
                <SortableTH col="owner_name" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_responsable')}</SortableTH>
                <SortableTH col="planned_date" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_planificado')}</SortableTH>
                <SortableTH col="delivered_date" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_entregado')}</SortableTH>
                <SortableTH col="status" sort={ovSort} onSort={setOvSort}>{t('deliverables.col_estado')}</SortableTH>
              </div>
              {sortedOverview.map(d => {
                return (
                  <div key={d.id} className="dlv-ov__row">
                    <div>
                      <Pulsable className="u-base-600 ficha-enlace" onClick={() => abrirFicha(d.id)}>{d.name}</Pulsable>
                      {d.overdue && <span className="dlv-overdue dlv-overdue--sm"><AlertTriangle size={12} aria-hidden />{t('deliverables.en_retraso')}</span>}
                    </div>
                    <span className="u-text2-sm"><EnlaceAFicha tipo="proyecto" id={d.project_id} codigo={d.project_code} nombre={d.project_name} /></span>
                    <span className="u-sm"><EnlaceAFicha tipo="persona" id={d.owner_id} nombre={d.owner_name} /></span>
                    <span className={d.overdue ? 'dlv-ov__date dlv-ov__date--overdue' : 'dlv-ov__date'}>{d.planned_date ? fmtDate(d.planned_date) : '—'}</span>
                    <span className="dlv-ov__date dlv-ov__date--delivered">{d.delivered_date ? fmtDate(d.delivered_date) : '—'}</span>
                    <EstadoDeEntregable estado={d.status} />
                  </div>
                )
              })}
            </div>
          </div>
        )
      )}

      {abierto && !editing && <FichaDeEntregable key={abierto} id={abierto} onClose={cerrarFicha} acciones={acciones} />}
      {showCreate && selectedProject && <DeliverableFormModal projectId={selectedProject} onClose={() => setShowCreate(false)} />}
      {editing && <DeliverableFormModal del={editing} projectId={String(editing.project_id || selectedProject)} onClose={() => setEditing(null)} />}
    </PageShell>
  )
}