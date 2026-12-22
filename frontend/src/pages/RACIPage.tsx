/**
 * RACIPage — Matriz de responsabilidades por proyecto (R/A/C/I)
 * Permite definir quién es Responsable, Aprobador, Consultado e Informado
 * para cada entregable, milestone o fase del proyecto.
 *
 * 16-11-2026: pasada de diseño. «Añadir entrada» a la cabecera con icono
 * (antes en el cuerpo y con «+ » en el texto); selector de proyecto en una
 * Card con el campo del kit; vacíos con icono lucide (antes emojis); campos
 * del formulario del kit (antes grises propios); botón crudo `btn-primary`
 * cambiado por Button; tipo con StatusBadge. Dentro de la ficha del proyecto
 * (con `projectId`) ya no repite la cabecera de página.
 */
import { useState, useId } from 'react'
import type { ChangeEvent, CSSProperties, ReactNode } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { raciApi, usersApi } from '../services/api'
import type { PersonaVisible } from '../services/api'
import { Avatar, EmptyState, Button, Modal, Pulsable, Select, TablaSimple, useErroresDeCampo, Input, SelectorDeContexto, Cargando } from '../components/ui'
import StatusBadge from '../components/ui/StatusBadge'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Shield, Plus, X, FolderSearch, Grid3x3 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { extractErr } from '../utils/helpers'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { useAppT } from '../i18n/AppLangContext'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { alpha } from '../constants/theme'
import { STALE_DEFAULT_MS } from '../constants/timings'
import { useListaDeProyectos } from '../hooks/useListas'
import './RACIPage.css'

type IdType = string | number

interface ProjectItem {
  id: IdType
  code?: string
  name?: string
}

interface UserSlim {
  id: IdType
  full_name: string
  department?: string
  role?: string
}

interface RaciAssignment {
  user_id: IdType
  user?: UserSlim
  role?: string
  entry_id: IdType
}

type EntradaRaci = { item_type: string; item_label: string; user_id: string; role: string }

interface RaciItem {
  item_type: string
  item_label: string
  assignments: RaciAssignment[]
}

interface RaciResponse {
  items?: RaciItem[]
}

const ROLES_META: Record<string, { label: string; short: string; color: string; bg: string; desc: string }> = {
  R: { label: 'raci_ui.rol_r', short: 'R', color: 'var(--accent)',   bg: 'color-mix(in srgb, var(--accent) 15%, transparent)',  desc: 'raci_ui.rol_r_desc' },
  A: { label: 'raci_ui.rol_a', short: 'A', color: 'var(--success)',  bg: 'color-mix(in srgb, var(--success) 15%, transparent)', desc: 'raci_ui.rol_a_desc' },
  C: { label: 'raci_ui.rol_c', short: 'C', color: 'var(--warning)',  bg: 'color-mix(in srgb, var(--warning) 15%, transparent)', desc: 'raci_ui.rol_c_desc' },
  I: { label: 'raci_ui.rol_i', short: 'I', color: 'var(--text-2)',   bg: 'color-mix(in srgb, var(--text-2) 15%, transparent)', desc: 'raci_ui.rol_i_desc' },
}

const ITEM_TYPES = [
  { value: 'deliverable', label: 'raci_ui.tipo_deliverable' },
  { value: 'milestone',   label: 'raci_ui.tipo_milestone' },
  { value: 'phase',       label: 'raci_ui.tipo_phase' },
  { value: 'custom',      label: 'raci_ui.tipo_custom' },
]

function RoleCell({ role, onClick, editable }: { role?: string; onClick?: () => void; editable: boolean }) {
  const t = useAppT()
  const meta = (role && ROLES_META[role]) || null
  const titulo = meta ? t('raci_ui.rol_titulo', { rol: t(meta.label), desc: t(meta.desc) }) : t('raci_ui.sin_asignar')
  const variables = {
    '--raci-celda-cursor': editable ? 'pointer' : 'default',
    '--raci-celda-fondo': meta ? meta.bg : 'var(--surface-3)',
    '--raci-celda-color': meta ? meta.color : 'var(--text-3)',
    '--raci-celda-borde': `1px solid ${meta ? alpha(meta.color, '40') : 'var(--surface-4)'}`,
  } as CSSProperties

  if (editable) {
    return (
      <Pulsable
        className="raci-celda raci-celda--boton"
        onClick={onClick}
        title={titulo}
        aria-label={titulo}
        style={variables}
      >
        {meta ? meta.short : '—'}
      </Pulsable>
    )
  }

  return (
    <div
      className="raci-celda"
      title={titulo}
      style={variables}
    >
      {meta ? meta.short : '·'}
    </div>
  )
}

/** Alta de una entrada y cambio de papel: el servidor reconoce elemento y persona y solo cambia el papel. */
function AddEntryModal({ projectId, users, inicial, onClose, onSaved }: { projectId: IdType; users: PersonaVisible[]; inicial?: EntradaRaci; onClose: () => void; onSaved: () => void }) {
  const idCampo = useId()
  const traducir = useAppT()
  const t = useAppT()
  const toast = useToast()
  const [form, setForm] = useState<EntradaRaci>(inicial ?? { item_type: 'deliverable', item_label: '', user_id: '', role: 'R' })

  const camposB = useErroresDeCampo()
  const { mutate: save, isPending } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: () => raciApi.guardar(projectId, {
      entries: [{ item_type: form.item_type, item_label: form.item_label, user_id: form.user_id, role: form.role }]
    }),
    onSuccess: () => { onSaved(); onClose() },
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, t('raci_ui.error_guardar'))) },
  })

  const onField = (key: 'item_type' | 'item_label' | 'user_id' | 'role') => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setForm((f) => ({ ...f, [key]: e.target.value }))
  }

  return (
    <div className="u-stack-14">
      <div className="ui-rejilla-campos">
        <Select error={camposB.de('item_type')} label={t('raci_ui.tipo')} placeholder={false} id={`${idCampo}-1`} disabled={!!inicial} value={form.item_type} onChange={onField('item_type')}>
          {ITEM_TYPES.map(it => <option key={it.value} value={it.value}>{t(it.label)}</option>)}
        </Select>
        <Input error={camposB.de('item_label')} label={traducir('raci.nombre_del_elemento')} id={`${idCampo}-4`} disabled={!!inicial} value={form.item_label} onChange={onField('item_label')} placeholder={traducir('raci.nombre_del_elemento')} />
      </div>
      <div className="ui-rejilla-campos">
        <Select error={camposB.de('user_id')} label={t('raci_ui.persona')} placeholder={false} id={`${idCampo}-2`} disabled={!!inicial} value={form.user_id} onChange={onField('user_id')}>
          <option value="">{t('raci_ui.selecciona_persona')}</option>
          {users.map(u => <option key={u.id} value={u.id}>{u.full_name}{(u.job_title || u.role) ? ` (${u.job_title || u.role})` : ''}</option>)}
        </Select>
        <Select error={camposB.de('role')} label={t('raci_ui.rol_raci')} placeholder={false} id={`${idCampo}-3`} value={form.role} onChange={onField('role')}>
          {Object.entries(ROLES_META).map(([k, v]) => <option key={k} value={k}>{k} — {t(v.label)}</option>)}
        </Select>
      </div>
      <div className="u-actions-10">
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button icon={inicial ? undefined : <Plus />} onClick={() => save()} disabled={!form.item_label || !form.user_id} loading={isPending}>
          {isPending ? t('common.saving') : t(inicial ? 'common.save' : 'raci_ui.anadir_entrada')}
        </Button>
      </div>
    </div>
  )
}

/** Rev. 173: con `projectId` va dentro de la ficha del proyecto, con el proyecto fijo y sin selector. */
export default function RACIPage({ projectId }: { projectId?: string } = {}) {
  const traducir = useAppT()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [selectedProject, setSelectedProject] = useState<IdType | ''>(projectId ?? '')
  const [showAdd, setShowAdd] = useState(false)
  const [cambiando, setCambiando] = useState<EntradaRaci | null>(null)
  const cerrarModal = () => { setShowAdd(false); setCambiando(null) }
  // 15-12-2026: lo que la API reserva no se ofrece (antes el botón salía para todos y acababa en 403).
  const gestiona = useAuth().puede('proyectos.responsables')

  const { data: projRaw = [] } = useListaDeProyectos()
  const projects = (Array.isArray(projRaw) ? projRaw : []) as ProjectItem[]

  const { data: raciRaw, isLoading } = useQuery({
    queryKey: ['raci', selectedProject],
    queryFn: () => raciApi.obtener<RaciResponse>(String(selectedProject)).then(r => r.data),
    enabled: !!selectedProject,
  })
  const raci = (raciRaw ?? null) as RaciResponse | null

  // Selector de personas: `/users/directory` (ficha mínima) sirve a cualquier rol; `/users` da 403 al subcontratado.
  const { data: usersData = [] } = useQuery({
    queryKey: ['users', 'directory'],
    queryFn: () => usersApi.directory().then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  })

  const { mutate: deleteEntry } = useMutation({
    mutationFn: (entryId: IdType) => raciApi.borrar(String(selectedProject), entryId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['raci', selectedProject] }),
    onError: (e: unknown) => toast.error(extractErr(e, t('raci_ui.error_eliminar'))),
  })

  // Build matrix: rows = items, columns = unique users
  const items = (raci?.items || []) as RaciItem[]
  const allAssignments = items.flatMap((it) => it.assignments || [])
  const uniqueUsers = [...new Map(allAssignments.map((a) => [a.user_id, a.user])).values()].filter(Boolean) as UserSlim[]

  const botonAnadir = gestiona && selectedProject ? (
    <Button icon={<Plus />} onClick={() => setShowAdd(true)}>{traducir('raci.anadir_entrada')}</Button>
  ) : undefined

  const contenido: ReactNode = (
    <div className="u-stack-16">
      {/* Project selector (solo en la página suelta) o acción (dentro de la ficha) */}
      {!projectId ? (
        <SelectorDeContexto>
            <Select label={t('raci_ui.proyecto')} placeholder={false} id="raci-proyecto" value={String(selectedProject)} onChange={e => setSelectedProject(e.target.value)}>
              <option value="">{traducir('raci.selecciona_un_proyecto')}</option>
              {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
            </Select>
        </SelectorDeContexto>
      ) : (
        <div className="raci-acciones-ficha">{botonAnadir}</div>
      )}

      {/* Legend */}
      <div className="raci-leyenda">
        {Object.entries(ROLES_META).map(([k, v]) => (
          <div className="raci-leyenda__item" key={k}>
            <span className="raci-leyenda__letra" style={{ '--raci-color': v.color, '--raci-fondo': v.bg } as CSSProperties}>{k}</span>
            <span className="raci-leyenda__nombre">{t(v.label)}</span>
            <span className="raci-leyenda__desc">{t(v.desc)}</span>
          </div>
        ))}
      </div>

      {!selectedProject ? (
        <EmptyState icon={<FolderSearch />} title={traducir('raci.selecciona_un_proyecto_2')} description={t('raci_ui.selecciona_desc')} />
      ) : isLoading ? (
        <Cargando texto={t('common.loading')} />
      ) : items.length === 0 ? (
        <EmptyState icon={<Grid3x3 />} title={t('raci_ui.matriz_vacia')} description={t('raci_ui.matriz_vacia_desc')}
          ctaLabel={gestiona ? traducir('raci.anadir_primera_entrada') : undefined} onCta={() => setShowAdd(true)} />
      ) : (
        <div className="ds-card raci-tabla-card u-scroll-x">
          <TablaSimple claseTabla="raci-table">
            <thead>
              <tr>
                <th className="raci-th">{t('raci_ui.elemento')}</th>
                <th className="raci-cabecera-rol">{t('raci_ui.tipo')}</th>
                {uniqueUsers.map(u => (
                  <th className="raci-cabecera-rol-secundaria" key={u.id}>
                    <div className="raci-stack">
                      <Avatar name={u.full_name} size={22} url={undefined} />
                      <EnlaceAFicha tipo="persona" id={String(u.id)} className="raci-box" ariaLabel={u.full_name}>{u.full_name.split(' ')[0]}</EnlaceAFicha>
                    </div>
                  </th>
                ))}
                <th className="raci-cabecera-estrecha" aria-hidden="true" />
              </tr>
            </thead>
            <tbody>
              {items.map((item, idx) => {
                const assignMap = Object.fromEntries(item.assignments.map((a) => [a.user_id, a])) as Record<string, RaciAssignment>
                return (
                  <tr className="raci-tr" key={idx}>
                    <td className="raci-td-base">{item.item_label}</td>
                    <td className="raci-td">
                      <StatusBadge caps={false}>
                        {(() => { const tipo = ITEM_TYPES.find(it => it.value === item.item_type); return tipo ? t(tipo.label) : item.item_type })()}
                      </StatusBadge>
                    </td>
                    {uniqueUsers.map(u => {
                      const a = assignMap[String(u.id)]
                      return (
                        <td className="raci-celda-usuario" key={u.id}>
                          {a ? (
                            <div className="raci-fila-centrada">
                              <div className="raci-contenedor-relativo">
                                <RoleCell role={a.role} editable={gestiona} onClick={() => setCambiando({ item_type: item.item_type, item_label: item.item_label, user_id: String(u.id), role: a.role ?? 'R' })} />
                                {gestiona && <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: aspa de quitar dentro de una celda densa de la matriz RACI */ className="raci-btn-3xs" aria-label={t('raci_ui.quitar')} onClick={() => { openConfirmGlobal({ message: t('raci_ui.quitar_confirm'), onConfirm: () => deleteEntry(a.entry_id), danger: true }) }}
                                  title={t('raci_ui.quitar')}>
                                  <X size={12} aria-hidden />
                                </Pulsable>}
                              </div>
                            </div>
                          ) : (
                            <div className="raci-celda-vacia" />
                          )}
                        </td>
                      )
                    })}
                    <td className="raci-celda-relleno" aria-hidden="true" />
                  </tr>
                )
              })}
            </tbody>
          </TablaSimple>
        </div>
      )}
    </div>
  )

  const modal = (showAdd || cambiando) && (
        <Modal open title={t(cambiando ? 'raci_ui.cambiar_papel' : 'raci_ui.anadir_entrada_raci')} onClose={cerrarModal}>
          <AddEntryModal
            projectId={selectedProject}
            users={usersData}
            inicial={cambiando ?? undefined}
            onClose={cerrarModal}
            onSaved={() => qc.invalidateQueries({ queryKey: ['raci', selectedProject] })}
          />
        </Modal>
  )

  // Dentro de la ficha del proyecto la cabecera ya la pone la ficha.
  if (projectId) return <>{contenido}{modal}</>

  return (
    <PageShell>
      <PageHeader title={t('nav.raci')} subtitle={t('raci.subtitle')} icon={<Shield />} actions={botonAnadir} />
      {contenido}
      {modal}
    </PageShell>
  )
}
