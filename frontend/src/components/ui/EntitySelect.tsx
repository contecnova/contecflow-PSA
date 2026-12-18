/**
 * EntitySelect — Reusable select components for shared catalog entities.
 *
 * All modules use these components so that:
 *  - Client/User/Project lists come from the same API call and React Query cache
 *  - Changing a client's name in ClientsPage is immediately reflected everywhere
 *  - There is no free-text fallback for entities that must be referenced by ID
 *
 * Usage:
 *   <ClientSelect value={form.client_id} onChange={(id, client) => setForm(...)} />
 *   <UserSelect   value={form.user_id}   onChange={(id, user)   => setForm(...)} />
 *   <ProjectSelect value={form.project_id} onChange={(id, proj) => setForm(...)} />
 */
import { useId, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { Client, Contract, Epic, Sprint } from '../../services/api/tipos'
import type { HitoDeFacturacion } from '../../services/api/tipos-finanzas'
import {
  clientsApi, usersApi, projectsApi,
  sprintsApi, epicsApi, contractsApi,
  milestonesApi, tasksApi,
  assetsApi, licensesApi, vendorsApi,
  ticketsApi, problemsApi,
  subcontractorsApi,
} from '../../services/api'
import { useTextoUi } from './useTextoUi'
import { textoMarcaExterno } from './MarcaExterno'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { STALE_DEFAULT_MS, STALE_REFERENCE_DATA_MS } from '../../constants/timings'
import { documentosApi } from '../../services/api/documentosGestor'
import { Buscador } from './index'

// ── Shared entity shapes ─────────────────────────────────────────────────────
// Solo los campos que leen estos selectores (cada página pasa su propio tipo de dominio).
export interface BaseEntity {
  id: string
  name?: string
}

// Auditoria 2026-11 (#39): los de cliente, sprint, epica y contrato son ya los
// tipos de respuesta del cliente de API (services/api/tipos.ts).
export type ClientEntity = Client

export interface UserEntity {
  id: string
  full_name?: string
  role?: string | null
  is_active?: boolean
  /** Proveedor del recurso externo (rol `subcontractor`); null o ausente si es interno. */
  external_company?: string | null
}

export interface ProjectEntity extends BaseEntity {
  name: string
  code?: string
  status?: string
}

export interface NamedEntity extends BaseEntity {
  name: string
}

export type SprintEntity = Sprint
export type EpicEntity = Epic
export type ContractEntity = Contract
export type MilestoneEntity = HitoDeFacturacion

export interface TaskEntity {
  id: string
  title?: string
  name?: string
}

export interface AssetEntity extends NamedEntity {}

export interface LicenseEntity extends NamedEntity {
  /** LicenseSerializer manda `product_name` (no `product`). */
  product_name?: string | null
  vendor_name?: string | null
}

export interface VendorEntity extends NamedEntity {}

export interface TicketEntity {
  id: string
  number?: string | number
  title?: string
  subject?: string
}

export interface ProblemEntity {
  id: string
  title: string
}

export interface SubcontractorEntity {
  id: string
  name?: string
  /** serialize_subcontractor manda `company`, no `company_name`. */
  company?: string | null
}

/** Envuelve un selector de catálogo en un campo del kit (`ui-field` + etiqueta estándar) si lleva `label`. */
function ConEtiqueta({ label, id, children }: { label?: ReactNode; id: string; children: ReactNode }) {
  if (!label) return <>{children}</>
  return (
    <div className="ui-field">
      <label htmlFor={id} className="uiinde-estiloetiqueta">{label}</label>
      {children}
    </div>
  )
}

// ── ClientSelect ──────────────────────────────────────────────────────────────
export interface ClientSelectProps {
  value?: string
  onChange: (id: string, client: ClientEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
  className?: string
  /** Id del <select>, para asociarlo con una <label htmlFor>. */
  id?: string
  'aria-labelledby'?: string
  /** Etiqueta del campo (estándar del kit). */
  label?: ReactNode
  /** Nombre accesible cuando va sin etiqueta visible (p. ej. en una barra de filtros). */
  ariaLabel?: string
}

export function ClientSelect({ value = '', onChange, placeholder, required = false, className, style, id: idProp, 'aria-labelledby': ariaLabelledby, label, ariaLabel }: ClientSelectProps) {
  const t = useTextoUi()
  const generado = useId()
  const id = idProp ?? (label ? generado : undefined)
  const textoVacio = placeholder ?? t('uikit.sel_client')
  const { data: clients = [], isLoading } = useQuery<ClientEntity[]>({
    queryKey: ['clients'],
    queryFn: () => clientsApi.list(undefined).then((r: { data: { items?: ClientEntity[] } | ClientEntity[] }) => {
      const d = r.data
      if (Array.isArray(d)) return d
      return d?.items ?? []
    }),
    staleTime: STALE_REFERENCE_DATA_MS,
  })

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    const client = clients.find((c) => c.id === id) || null
    onChange(id, client)
  }

  return (
    <ConEtiqueta label={label} id={id ?? ''}>
    <select
      id={id}
      aria-labelledby={ariaLabelledby}
      aria-label={label || ariaLabelledby ? undefined : ariaLabel}
      value={value}
      onChange={handleChange}
      required={required}
      disabled={isLoading}
      className={`ui-entity-select${className ? ` ${className}` : ''}`}
      style={style}
    >
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {clients.map((c) => (
        <option key={c.id} value={c.id}>{c.name}</option>
      ))}
    </select>
    </ConEtiqueta>
  )
}

// ── UserSelect ────────────────────────────────────────────────────────────────
export interface UserSelectProps {
  value?: string
  onChange: (id: string, user: UserEntity | null) => void
  placeholder?: string
  filterRole?: string
  required?: boolean
  className?: string
  style?: CSSProperties
  filterFn?: (user: UserEntity) => boolean
  /** Etiqueta del campo (estándar del kit). */
  label?: ReactNode
  /** Nombre accesible cuando va sin etiqueta visible (p. ej. en una barra de filtros). */
  ariaLabel?: string
  id?: string
  disabled?: boolean
}

export function UserSelect({ value = '', onChange, placeholder, filterRole, required = false, disabled = false, className, style, filterFn, label, ariaLabel, id: idProp }: UserSelectProps) {
  const t = useTextoUi()
  const generado = useId()
  const id = idProp ?? generado
  const textoVacio = placeholder ?? t('uikit.sel_user')
  // Selector de personas: `/users/directory` (ficha mínima) sirve a cualquier rol; `/users` da 403 al subcontratado.
  const { data: rawUsers = [], isLoading } = useQuery<UserEntity[]>({
    queryKey: ['users', 'directory'],
    queryFn: () => usersApi.directory().then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })

  // El directorio ya trae solo personas activas.
  let users = filterRole ? rawUsers.filter((u) => u.role === filterRole) : rawUsers
  if (filterFn) users = users.filter(filterFn)

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    const user = users.find((u) => u.id === id) || null
    onChange(id, user)
  }

  return (
    <ConEtiqueta label={label} id={id}>
    <select
      id={id}
      aria-label={label ? undefined : ariaLabel}
      value={value}
      onChange={handleChange}
      required={required}
      disabled={disabled || isLoading}
      className={`ui-entity-select${className ? ` ${className}` : ''}`} style={style}
    >
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {users.map((u) => (
        // Un externo lleva «Externo · proveedor» en lugar del rol; el rol, traducido (nunca el código).
        <option key={u.id} value={u.id}>{u.full_name} ({textoMarcaExterno(t, u) ?? etiquetaCodigo(t as never, 'rol_usuario', u.role)})</option>
      ))}
    </select>
    </ConEtiqueta>
  )
}

// ── ProjectSelect ─────────────────────────────────────────────────────────────
export interface ProjectSelectProps {
  value?: string
  onChange: (id: string, project: ProjectEntity | null) => void
  placeholder?: string
  filterStatus?: string
  required?: boolean
  style?: CSSProperties
  /** Etiqueta del campo (estándar del kit). */
  label?: ReactNode
  id?: string
}

export function ProjectSelect({ value = '', onChange, placeholder, filterStatus, required = false, style, label, id: idProp }: ProjectSelectProps) {
  const t = useTextoUi()
  const generado = useId()
  const id = idProp ?? generado
  const textoVacio = placeholder ?? t('uikit.sel_project')
  const { data: rawProjects = [], isLoading } = useQuery<ProjectEntity[]>({
    queryKey: ['projects'],
    queryFn: () => projectsApi.list().then((r: { data: { items?: ProjectEntity[] } | ProjectEntity[] }) => {
      const d = r.data
      if (Array.isArray(d)) return d
      return d?.items ?? []
    }),
    staleTime: STALE_REFERENCE_DATA_MS,
  })

  const projects = filterStatus
    ? rawProjects.filter((p) => p.status === filterStatus)
    : rawProjects

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    const project = projects.find((p) => p.id === id) || null
    onChange(id, project)
  }

  return (
    <ConEtiqueta label={label} id={id}>
    <select
      id={id}
      value={value}
      onChange={handleChange}
      required={required}
      disabled={isLoading}
      className="ui-entity-select" style={style}
    >
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {projects.map((p) => (
        <option key={p.id} value={p.id}>{p.name}{p.code ? ` [${p.code}]` : ''}</option>
      ))}
    </select>
    </ConEtiqueta>
  )
}

// ── SprintSelect ──────────────────────────────────────────────────────────────
export interface SprintSelectProps {
  value?: string
  onChange: (id: string, sprint: SprintEntity | null) => void
  projectId?: string
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function SprintSelect({ value = '', onChange, projectId, placeholder, required = false, style }: SprintSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_sprint')
  const { data: sprints = [], isLoading } = useQuery<SprintEntity[]>({
    queryKey: ['sprints', projectId],
    queryFn: () => sprintsApi.list(projectId, undefined).then((r: { data: { items?: SprintEntity[] } | SprintEntity[] }) => {
      const d = r.data
      if (Array.isArray(d)) return d
      return d?.items ?? []
    }),
    enabled: !!projectId,
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, sprints.find((s) => s.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {sprints.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
    </select>
  )
}

// ── EpicSelect ────────────────────────────────────────────────────────────────
export interface EpicSelectProps {
  value?: string
  onChange: (id: string, epic: EpicEntity | null) => void
  projectId?: string
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function EpicSelect({ value = '', onChange, projectId, placeholder, required = false, style }: EpicSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_epic')
  const { data: epics = [], isLoading } = useQuery<EpicEntity[]>({
    queryKey: ['epics', projectId],
    queryFn: () => epicsApi.list(projectId ?? '').then((r: { data: EpicEntity[] }) => r.data),
    enabled: !!projectId,
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, epics.find((ep) => ep.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {epics.map((ep) => <option key={ep.id} value={ep.id}>{ep.title || String(ep.name ?? '')}</option>)}
    </select>
  )
}

// ── ContractSelect ────────────────────────────────────────────────────────────
export interface ContractSelectProps {
  value?: string
  onChange: (id: string, contract: ContractEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function ContractSelect({ value = '', onChange, placeholder, required = false, style }: ContractSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_contract')
  const { data: contracts = [], isLoading } = useQuery<ContractEntity[]>({
    queryKey: ['contracts'],
    queryFn: () => contractsApi.list(undefined).then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, contracts.find((c) => c.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {contracts.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
    </select>
  )
}

// ── MilestoneSelect ───────────────────────────────────────────────────────────
export interface MilestoneSelectProps {
  value?: string
  onChange: (id: string, milestone: MilestoneEntity | null) => void
  projectId?: string
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function MilestoneSelect({ value = '', onChange, projectId, placeholder, required = false, style }: MilestoneSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_milestone')
  const { data: milestones = [], isLoading } = useQuery<MilestoneEntity[]>({
    queryKey: ['milestones', projectId],
    queryFn: () => milestonesApi.list(projectId ?? '').then(r => r.data),
    enabled: !!projectId,
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, milestones.find((m) => m.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {milestones.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
    </select>
  )
}

// ── TaskSelect ────────────────────────────────────────────────────────────────
export interface TaskSelectProps {
  value?: string
  onChange: (id: string, task: TaskEntity | null) => void
  projectId?: string
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function TaskSelect({ value = '', onChange, projectId, placeholder, required = false, style }: TaskSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_task')
  const params: Record<string, string> = projectId ? { project_id: projectId } : {}
  const { data: tasks = [], isLoading } = useQuery<TaskEntity[]>({
    queryKey: ['tasks', params],
    queryFn: () => tasksApi.list(params).then((r: { data: { items?: TaskEntity[] } | TaskEntity[] }) => {
      const d = r.data
      if (Array.isArray(d)) return d
      return d?.items ?? []
    }),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, tasks.find((t) => t.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {tasks.map((t) => <option key={t.id} value={t.id}>{t.title || t.name}</option>)}
    </select>
  )
}

// ── AssetSelect ───────────────────────────────────────────────────────────────
export interface AssetSelectProps {
  value?: string
  onChange: (id: string, asset: AssetEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function AssetSelect({ value = '', onChange, placeholder, required = false, style }: AssetSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_asset')
  const { data: assets = [], isLoading } = useQuery<AssetEntity[]>({
    queryKey: ['alm-assets'],
    queryFn: () => assetsApi.list(undefined).then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, assets.find((a) => a.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {assets.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
    </select>
  )
}

// ── LicenseSelect ─────────────────────────────────────────────────────────────
export interface LicenseSelectProps {
  value?: string
  onChange: (id: string, license: LicenseEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function LicenseSelect({ value = '', onChange, placeholder, required = false, style }: LicenseSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_license')
  const { data: licenses = [], isLoading } = useQuery<LicenseEntity[]>({
    queryKey: ['alm-licenses'],
    queryFn: () => licensesApi.list(undefined).then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, licenses.find((l) => l.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {licenses.map((l) => <option key={l.id} value={l.id}>{l.name} ({l.product_name || l.vendor_name || ''})</option>)}
    </select>
  )
}

// ── VendorSelect ──────────────────────────────────────────────────────────────
export interface VendorSelectProps {
  value?: string
  onChange: (id: string, vendor: VendorEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function VendorSelect({ value = '', onChange, placeholder, required = false, style }: VendorSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_vendor')
  const { data: vendors = [], isLoading } = useQuery<VendorEntity[]>({
    queryKey: ['alm-vendors'],
    queryFn: () => vendorsApi.list(undefined).then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, vendors.find((v) => v.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
    </select>
  )
}

// ── TicketSelect ──────────────────────────────────────────────────────────────
export interface TicketSelectProps {
  value?: string
  onChange: (id: string, ticket: TicketEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function TicketSelect({ value = '', onChange, placeholder, required = false, style }: TicketSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_ticket')
  const { data: tickets = [], isLoading } = useQuery<TicketEntity[]>({
    queryKey: ['sd-tickets', {}],
    queryFn: () => ticketsApi.list(undefined).then((r: { data: TicketEntity[] }) => r.data),
    staleTime: STALE_DEFAULT_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, tickets.find((t) => t.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {tickets.map((t) => <option key={t.id} value={t.id}>{t.number ? `#${t.number} ` : ''}{t.title || t.subject}</option>)}
    </select>
  )
}

// ── ProblemSelect ─────────────────────────────────────────────────────────────
export interface ProblemSelectProps {
  value?: string
  onChange: (id: string, problem: ProblemEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function ProblemSelect({ value = '', onChange, placeholder, required = false, style }: ProblemSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_problem')
  const { data: problems = [], isLoading } = useQuery<ProblemEntity[]>({
    queryKey: ['sd-problems'],
    queryFn: () => problemsApi.list(undefined).then((r: { data: ProblemEntity[] }) => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, problems.find((p) => p.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {problems.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
    </select>
  )
}

// ── SubcontractorSelect ───────────────────────────────────────────────────────
export interface SubcontractorSelectProps {
  value?: string
  onChange: (id: string, subcontractor: SubcontractorEntity | null) => void
  placeholder?: string
  required?: boolean
  style?: CSSProperties
}

export function SubcontractorSelect({ value = '', onChange, placeholder, required = false, style }: SubcontractorSelectProps) {
  const t = useTextoUi()
  const textoVacio = placeholder ?? t('uikit.sel_subcontractor')
  const { data: subs = [], isLoading } = useQuery<SubcontractorEntity[]>({
    queryKey: ['subcontractors'],
    queryFn: () => subcontractorsApi.list(undefined).then(r => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value
    onChange(id, subs.find((s) => s.id === id) || null)
  }
  return (
    <select value={value} onChange={handleChange} required={required} disabled={isLoading} className="ui-entity-select" style={style}>
      <option value="">{isLoading ? t('uikit.cargando') : textoVacio}</option>
      {subs.map((s) => <option key={s.id} value={s.id}>{s.name || s.company}</option>)}
    </select>
  )
}

// ── DocumentoSelect ───────────────────────────────────────────────────────────
// Los documentos que la persona puede ver (`GET /documents` ya filtra por permisos): puede haber miles, así que se
// buscan por el título en el servidor en lugar de cargarlos todos.
export interface DocumentoSelectProps {
  value?: string
  onChange: (id: string) => void
  label?: ReactNode
  hint?: ReactNode
}

export function DocumentoSelect({ value = '', onChange, label, hint }: DocumentoSelectProps) {
  const t = useTextoUi()
  const id = useId()
  const [texto, setTexto] = useState('')
  const [elegido, setElegido] = useState<{ id: string; title: string } | null>(null)
  const { data: documentos = [], isLoading } = useQuery({
    queryKey: ['documentos', 'selector', texto.trim()],
    queryFn: () => documentosApi.lista({ page_size: 50, search: texto.trim() || undefined }),
    staleTime: STALE_DEFAULT_MS,
  })
  // El elegido no desaparece de la lista al buscar otra cosa.
  const opciones = elegido && elegido.id === value && !documentos.some(d => d.id === value) ? [elegido, ...documentos] : documentos
  return (
    <ConEtiqueta label={label} id={id}>
      <Buscador value={texto} onChange={setTexto} retardo={300} placeholder={t('uikit.buscar_document')} aria-label={t('uikit.buscar_document')} />
      <select id={id} aria-label={label ? undefined : t('uikit.sel_document')} value={value} disabled={isLoading} className="ui-entity-select"
        onChange={e => { const d = opciones.find(x => x.id === e.target.value); setElegido(d ? { id: d.id, title: d.title } : null); onChange(e.target.value) }}>
        <option value="">{isLoading ? t('uikit.cargando') : t('uikit.sel_document')}</option>
        {opciones.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
      </select>
      {hint && <div className="u-hint">{hint}</div>}
    </ConEtiqueta>
  )
}
