/**
 * Secciones de usuarios y roles con sus modales y esquemas.
 * Troceado de SettingsPageSections.tsx sin cambio de comportamiento (23-11-2026).
 */
import React, { useState, type CSSProperties, type SetStateAction, type FormEvent } from 'react'
import { z } from 'zod'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { settingsApi, advancedConfigApi, type DepartmentOut, type CustomRole, type ModuleOption } from '../../services/api/settings'
import { useAuth } from '../../context/AuthContext'
import { usersApi, organizationsApi, esFichaCompleta, type UserCreatePayload, type UserUpdatePayload } from '../../services/api'
import type { Organizacion } from '../../services/api/tipos-plataforma'
import {
  Buscador,
  Button,
  Checkbox,
  GrupoDeOpciones,
  Input,
  Modal, PieDeModal,
  Pulsable,
  Select,
  Spinner,
  MarcaExterno,
  useErroresDeCampo,
  type ErroresDeCampo, IconButton, MenuDeAcciones,
} from '../../components/ui'
import { Pencil, Trash2, Plus, Pause, Play, KeyRound, MoreHorizontal } from 'lucide-react'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { useFormValidation } from '../../hooks/useFormValidation'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import SeccionDeAjustes from './SeccionDeAjustes'
import BotonImportar from '../../components/importar/BotonImportar'
import ConfirmarBajaModal from '../../components/alm/ConfirmarBajaModal'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { timezoneOptions } from '../../constants/timezones'
import { COLOR_DATO_POR_DEFECTO } from '../../constants/theme'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useRolesReales } from '../../hooks/useRolesReales'
import { type InputChange, type RoleForm, type UserFormPayload, type UserFormValues, type UserRow } from './tiposDeAjustes'

/** Campos opcionales del formulario de usuario en los que '' significa «sin valor». */
const CAMPOS_USUARIO_VACIABLES = ['hourly_rate', 'timezone', 'custom_role_id'] as const

function limpiarUsuario(data: UserFormPayload, modo: 'omitir' | 'anular'): Record<string, unknown> {
  const limpio: Record<string, unknown> = { ...data }
  for (const campo of CAMPOS_USUARIO_VACIABLES) {
    if (limpio[campo] !== '') continue
    if (modo === 'omitir') delete limpio[campo]
    else limpio[campo] = null
  }
  return limpio
}

// ── Users section ─────────────────────────────────────────────────────────────
export function UsersSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  type UsersUi = { showCreate: boolean; editUser: UserRow | null; search: string; orgFilter: string }
  const [ui, setUi] = React.useReducer(
    (s: UsersUi, p: Partial<UsersUi> | ((s: UsersUi) => Partial<UsersUi>)): UsersUi => {
      const next = typeof p === 'function' ? p(s) : p
      return { ...s, ...next }
    },
    { showCreate: false, editUser: null, search: '', orgFilter: '' },
  )
  const { showCreate, editUser, search, orgFilter } = ui
  const setShowCreate = (v: SetStateAction<boolean>) => setUi(typeof v === 'function' ? (s: UsersUi) => ({ showCreate: v(s.showCreate) }) : { showCreate: v })
  // Fase 4 de licencias y hardware: desactivar enseña antes qué se libera y qué equipo debe volver.
  const [bajaDe, setBajaDe] = useState<{ id: string; nombre: string } | null>(null)
  const setEditUser = (v: SetStateAction<UserRow | null>) => setUi(typeof v === 'function' ? (s: UsersUi) => ({ editUser: v(s.editUser) }) : { editUser: v })
  const setSearch = (v: SetStateAction<string>) => setUi(typeof v === 'function' ? (s: UsersUi) => ({ search: v(s.search) }) : { search: v })
  const setOrgFilter = (v: SetStateAction<string>) => setUi(typeof v === 'function' ? (s: UsersUi) => ({ orgFilter: v(s.orgFilter) }) : { orgFilter: v })
  const { data: users = [], isLoading } = useQuery<UserRow[]>({ queryKey: ['users', 'fichas'], queryFn: () => usersApi.list().then(r => r.data.filter(esFichaCompleta)) })
  const { data: roles = [] } = useQuery({ queryKey: ['custom-roles'], queryFn: () => advancedConfigApi.getRoles().then(r => r.data) })
  const { data: departments = [] } = useQuery({ queryKey: ['departments-select'], queryFn: () => settingsApi.getDepartments().then(r => r.data) })
  // La lista de empresas y asignar a otras es del superadmin (la API la sirve
  // sólo a él); un admin de empresa da de alta en la suya (revisión 2026-11).
  const { puede } = useAuth()
  const esSuperadmin = puede('plataforma.empresas')
  // 18-11-2026: alta, baja y borrado son `require_admin` (app/api/v1/endpoints/users.py);
  // RRHH veía los botones y recibía 403. RRHH sigue editando fichas.
  const esAdmin = puede('org.administrar')
  const { data: organizations = [] } = useQuery<Organizacion[]>({ queryKey: ['orgs-for-users'], queryFn: () => organizationsApi.list().then(r => r.data), enabled: esSuperadmin })
  const roleMap = Object.fromEntries(roles.map(r => [r.name, r]))
  // El formulario envía los campos tal como los tiene (la tarifa y las horas como
  // texto; pydantic los convierte). Un '' en la tarifa o la zona horaria es «sin valor»:
  // en el alta se omite y al editar viaja como null (un '' en la tarifa daba 422).
  // Auditoría 2026-11 (#25).
  const camposAlta = useErroresDeCampo()
  const camposEdicion = useErroresDeCampo()
  const { mutate: createUser, isPending: creating } = useMutation({ onMutate: () => camposAlta.limpiar(), mutationFn: (data: UserFormPayload) => usersApi.create(limpiarUsuario(data, 'omitir') as unknown as UserCreatePayload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); setShowCreate(false) } , onError: e => { if (!camposAlta.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }})
  const { mutate: updateUser, isPending: updating } = useMutation({ onMutate: () => camposEdicion.limpiar(), mutationFn: ({ id, data }: { id: string; data: UserFormPayload }) => usersApi.update(id, limpiarUsuario(data, 'anular') as UserUpdatePayload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); qc.invalidateQueries({ queryKey: ['user-detail'] }); setEditUser(null) } , onError: e => { if (!camposEdicion.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }})
  // `GET /users` (`UserPublic`) no lleva la tarifa, que es confidencial: la ficha la
  // pide a `GET /users/{id}` (`UserWithRate`) al abrirse.
  const { data: editUserDetail, isFetched: editUserFetched } = useQuery({
    queryKey: ['user-detail', editUser?.id],
    queryFn: () => usersApi.get(editUser?.id ?? '').then(r => r.data),
    enabled: !!editUser,
  })
  // Auditoría 22-11-2026 (A1 del 04b): «Activar» llamaba a desactivar (DELETE) y relanzaba la baja de ALM.
  const { mutate: reactivate } = useMutation({ mutationFn: (id: string) => usersApi.reactivate(id), onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }) , onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))})
  const { mutate: deletePermanent } = useMutation({ mutationFn: usersApi.deletePermanent, onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); qc.invalidateQueries({ queryKey: ['users-settings'] }); qc.invalidateQueries({ queryKey: ['resources'] }); } , onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))})
  const filtered = users.filter(u => {
    const bySearch = !search
      || u.full_name?.toLowerCase().includes(search.toLowerCase())
      || u.username?.toLowerCase().includes(search.toLowerCase())

    if (!bySearch) return false
    if (!orgFilter) return true

    const orgs = Array.isArray(u.organizations) ? u.organizations : []
    const hasInMemberships = orgs.some(o => String(o.id) === String(orgFilter))
    const hasPrimary = String(u.organization_id || '') === String(orgFilter)
    return hasInMemberships || hasPrimary
  })
  return (
    <SeccionDeAjustes title={t('settings.users')} description={t('settings_sections.users_desc')}>
      <div className="ds-toolbar set-toolbar">
        <Buscador className="set-search" value={search} onChange={setSearch} placeholder={t('settings.buscar_usuario_por_nombre_o_alias')} aria-label={t('settings.buscar_usuario_por_nombre_o_alias')} />
        <Select suelto placeholder={t('settings.todas_las_organizaciones')} value={orgFilter} onChange={(e) => setOrgFilter(e.target.value)} className="set-org-filter" aria-label={t('settings.filtrar_usuarios_por_organizacion')}>
          {organizations.filter(o => o.is_active !== false).map(o => (
            <option key={o.id} value={o.id}>{o.name}</option>
          ))}
        </Select>
        {(search || orgFilter) && (
          <Button
            variant="secondary"
            onClick={() => {
              setSearch('')
              setOrgFilter('')
            }}
          >
            {t('settings_sections.limpiar_filtros')}
          </Button>
        )}
        {puede('personas.administrar') && <BotonImportar tipo="personas" />}
        {esAdmin && <Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('settings.nuevo_usuario')}</Button>}
      </div>
      {isLoading ? <Spinner /> : (
        <div className="u-stack-8">
          {filtered.map(u => {
            const roleColor = roleMap[u.role]?.color || 'var(--text-2)'
            const roleLabel = roleMap[u.role]?.description || etiquetaCodigo(t, 'rol_usuario', u.role)
            const orgs = Array.isArray(u.organizations) ? u.organizations : []
            const primaryOrgId = u.organization_id || ''
            const principal = ` (${t('settings_sections.principal')})`
            return (
            <div key={u.id} className={`ds-card ds-card--compacto set-item${u.is_active ? '' : ' set-item--inactive'}`} style={{ '--set-color': roleColor } as CSSProperties}>
              <div className="set-avatar" aria-hidden="true">
                {u.full_name?.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase()}
              </div>
              <div className="u-flex1">
                <div className="u-base-600">{u.full_name} <MarcaExterno persona={u} /></div>
                <div className="u-text2-xs">{u.username} · {u.email}</div>
              </div>
              <span className="set-role-badge">{roleLabel}</span>
              {orgs.length > 0 && (
                <div className="u-wrap-center-8">
                  {orgs.slice(0, 3).map(org => {
                    const isPrimary = String(org.id || '') === String(primaryOrgId)
                    return (
                      <span key={org.id} className={`set-org-chip${isPrimary ? ' set-org-chip--primary' : ''}`}>
                        {org.name || org.slug || t('legible.sin_nombre')}{isPrimary ? principal : ''}
                      </span>
                    )
                  })}
                  {orgs.length > 3 && (
                    <span
                      title={orgs.map(org => `${org.name || org.slug || t('legible.sin_nombre')}${String(org.id || '') === String(primaryOrgId) ? principal : ''}`).join('\n')}
                      className="set-more"
                    >
                      +{orgs.length - 3}
                    </span>
                  )}
                </div>
              )}
              {u.department && <span className="u-text2-xs">{u.department}</span>}
              {!u.is_active && <span className="set-inactive">{t('settings_sections.inactivo')}</span>}
              <Button variant="secondary" size="sm" icon={<Pencil aria-hidden />} onClick={() => setEditUser(u)}>{t('common.edit')}</Button>
              {esAdmin && (u.is_active ? <Button variant="secondary" size="sm" icon={<Pause aria-hidden />} onClick={() => setBajaDe({ id: u.id, nombre: u.full_name })}>{t('settings_sections.desactivar')}</Button>
                : <Button variant="secondary" size="sm" icon={<Play aria-hidden />} onClick={() => openConfirmGlobal({ title: t('settings_sections.activar'), message: t('settings_sections.confirmar_reactivar_usuario', { nombre: u.full_name ?? '' }), confirmLabel: t('settings_sections.activar'), onConfirm: () => reactivate(u.id) })}>{t('settings_sections.activar')}</Button>)}
              {/* PENDIENTE 152: «Eliminar» (irreversible) no va en rojo junto a «Desactivar», que es lo que se usa: va al
                  menú de más acciones del kit, con su confirmación de siempre. */}
              {esAdmin && (
                <MenuDeAcciones variante="caja" alinear="derecha" icono={<MoreHorizontal aria-hidden />}
                  etiqueta={t('settings_sections.mas_acciones_de', { nombre: u.full_name ?? '' })}
                  opciones={[{ id: 'eliminar', label: t('common.delete'), icon: <Trash2 aria-hidden />, peligro: true,
                    onSelect: () => openConfirmGlobal({ title: t('settings_sections.eliminar_permanentemente'), message: t('settings_sections.confirmar_eliminar_usuario', { nombre: u.full_name }), onConfirm: () => deletePermanent(u.id), danger: true }) }]} />
              )}
            </div>
          )})}
        </div>
      )}
      <UserFormModal open={showCreate} roles={roles} departments={departments} organizations={organizations} esSuperadmin={esSuperadmin} campos={camposAlta} onClose={() => setShowCreate(false)} onSave={createUser} isPending={creating} />
      {bajaDe && <ConfirmarBajaModal userId={bajaDe.id} nombre={bajaDe.nombre} onClose={() => setBajaDe(null)} />}
      {editUser && editUserFetched && <UserFormModal open roles={roles} departments={departments} organizations={organizations} esSuperadmin={esSuperadmin} campos={camposEdicion} user={editUserDetail ? { ...editUser, ...editUserDetail } : editUser} onClose={() => setEditUser(null)} onSave={data => updateUser({ id: editUser.id, data })} isPending={updating} />}
    </SeccionDeAjustes>
  )
}

// Zod schema mirroring backend UserBase/UserCreate (app/schemas/users.py).
// Los mensajes son claves de i18n: `errField` los traduce al pintarlos.
const userFormSchemaBase = z.object({
  username: z.string().trim().min(1, 'settings_sections.err_usuario_obligatorio').max(150, 'settings_sections.err_max_150'),
  email: z.string().trim().min(1, 'settings_sections.err_email_obligatorio').pipe(z.email('settings_sections.err_email_invalido').max(200, 'settings_sections.err_max_200')),
  full_name: z.string().trim().min(1, 'settings_sections.err_nombre_obligatorio').max(255, 'settings_sections.err_max_255'),
  role: z.string().min(1, 'settings_sections.err_selecciona_rol'),
  department: z.union([z.literal(''), z.string().max(100)]).optional(),
  job_title: z.union([z.literal(''), z.string().max(150)]).optional(),
  grade: z.union([z.literal(''), z.string().max(60)]).optional(),
  weekly_capacity_hours: z.coerce.number({ error: 'settings_sections.err_numero' })
    .min(0, 'settings_sections.err_no_negativo')
    .max(168, 'settings_sections.err_max_168h'),
  hourly_rate: z.union([
    z.literal(''),
    z.coerce.number({ error: 'settings_sections.err_numero' }).nonnegative('settings_sections.err_no_negativo'),
  ]).optional(),
  timezone: z.union([z.literal(''), z.string()]).optional(),
  organization_ids: z.array(z.string()).optional(),
  organization_id: z.union([z.literal(''), z.string()]).optional(),
  custom_role_id: z.union([z.literal(''), z.string()]).optional(),
})

const userCreateSchema = userFormSchemaBase.extend({
  password: z.string().min(6, 'settings_sections.err_min_6').max(128, 'settings_sections.err_max_128'),
})

const userEditSchema = userFormSchemaBase.extend({
  password: z.union([z.literal(''), z.string().min(6, 'settings_sections.err_min_6')]).optional(),
})

interface UserFormModalProps {
  open: boolean
  onClose: () => void
  user?: UserRow | null
  onSave: (data: UserFormPayload) => void
  isPending?: boolean
  roles?: CustomRole[]
  departments?: DepartmentOut[]
  organizations?: Organizacion[]
  esSuperadmin?: boolean
  campos: ErroresDeCampo
}

function UserFormModal({ open, onClose, user, onSave, isPending, roles = [], departments = [], organizations = [], esSuperadmin = false, campos }: UserFormModalProps) {
  const fmtMoneda = useFormatoMoneda()
  const idCampo = React.useId()
  const { t } = useAppLang()
  const isEdit = !!user
  const [form, setForm] = useState<UserFormValues>({
    username: user?.username || '',
    email: user?.email || '',
    full_name: user?.full_name || '',
    role: user?.role || 'employee',
    department: user?.department || '',
    job_title: user?.job_title || '',
    grade: user?.grade || '',
    weekly_capacity_hours: user?.weekly_capacity_hours || 40,
    hourly_rate: user?.hourly_rate || '',
    timezone: user?.timezone || '',
    organization_ids: (Array.isArray(user?.organization_ids) && user.organization_ids.length > 0)
      ? user.organization_ids
      : (user?.organization_id ? [user.organization_id] : []),
    organization_id: user?.organization_id || '',
    custom_role_id: user?.custom_role_id || '',
    password: '',
  })
  const validation = useFormValidation(isEdit ? userEditSchema : userCreateSchema)
  // 19-11-2026: roles reales del backend (`GET /auth/roles`), no una lista escrita aquí.
  const rolesReales = useRolesReales()
  const set = (k: keyof UserFormValues) => (e: InputChange) => {
    setForm(f => ({ ...f, [k]: e.target.value }))
    validation.clearFieldError(k)
    campos.limpiar(k)
  }
  const setOrganizations = (values: string[]) => {
    setForm((f) => {
      const nextPrimary = values.includes(f.organization_id)
        ? f.organization_id
        : (values[0] || '')
      return { ...f, organization_ids: values, organization_id: nextPrimary }
    })
    validation.clearFieldError('organization_ids')
    campos.limpiar('organization_ids')
  }
  const textoError = (key: string) => (validation.errors[key] ? t(validation.errors[key]) : campos.de(key))
  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const result = validation.validateForm(form)
    if (!result.success) return
    if (esSuperadmin) { onSave(form); return }
    // Sin superadmin, las empresas no se tocan: el servidor da de alta en la propia.
    const { organization_ids: _ids, organization_id: _principal, ...resto } = form
    onSave(resto)
  }
  return (
    <Modal open={open} onClose={onClose} title={isEdit ? t('settings_sections.editar_usuario', { nombre: user.full_name }) : t('settings_sections.nuevo_usuario_titulo')}>
      <form onSubmit={handleSubmit}>
        <div className="ui-rejilla-campos">
          <Input className="ui-rejilla-campos__ancho" error={textoError('full_name')} label={<>{t('settings_sections.nombre_completo')}*</>} id={`${idCampo}-1`} value={form.full_name} onChange={set('full_name')} />
          <Input error={textoError('username')} label={<>{t('settings_sections.usuario')}*</>} id={`${idCampo}-2`} value={form.username} onChange={set('username')} />
          <Input error={textoError('email')} label={<>{t('settings_sections.email')}*</>} id={`${idCampo}-3`} type="email" value={form.email} onChange={set('email')} />
          <Select error={textoError('role')} label={t('settings_sections.rol')} placeholder={false} id={`${idCampo}-4`} value={form.role} onChange={set('role')}>
          {/* Un externo se da de alta desde su proveedor (Recursos o Subcontratistas): aquí solo se muestra si ya lo es. */}
          {rolesReales.filter(r => r.interno || form.role === r.id).map(r => <option key={r.id} value={r.id}>{r.etiqueta}</option>)}
          </Select>
          <Select error={textoError('custom_role_id')} label={t('settings_sections.rol_personalizado')} placeholder={t('settings_sections.ninguno_rol_base')} id={`${idCampo}-5`} value={form.custom_role_id} onChange={set('custom_role_id')}>
          {roles.filter(r => !r.is_system).map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
          </Select>
          <Select error={textoError('department')} label={t('settings_sections.departamento')} placeholder={t('settings.sin_departamento')} id={`${idCampo}-6`} value={form.department} onChange={set('department')}>
          {departments.filter(d => d.is_active !== false).map(d => <option key={d.id} value={d.name}>{d.name}</option>)}
          </Select>
          <Input error={textoError('job_title')} label={t('settings_sections.cargo')} id={`${idCampo}-7`} value={form.job_title} onChange={set('job_title')} />
          <Input error={textoError('grade')} hint={t('settings_sections.grado_ayuda')} label={t('settings_sections.grado')} id={`${idCampo}-grado`} value={form.grade} onChange={set('grade')} maxLength={60} />
          <Input error={textoError('weekly_capacity_hours')} label={t('settings_sections.horas_semanales')} id={`${idCampo}-8`} type="number" value={form.weekly_capacity_hours} onChange={set('weekly_capacity_hours')} />
          <Input error={textoError('hourly_rate')} label={t('settings_sections.tarifa_hora', { simbolo: fmtMoneda.simbolo })} id={`${idCampo}-9`} type="number" value={form.hourly_rate} onChange={set('hourly_rate')} />
          {esSuperadmin && <>
          <GrupoDeOpciones tipo="checkbox" forma="lista" className="ui-rejilla-campos__ancho set-input--multi"
            leyenda={t('settings.organizaciones_seleccion_multiple')}
            valor={form.organization_ids} onChange={setOrganizations}
            opciones={organizations.filter(o => o.is_active !== false).map(o => ({ valor: String(o.id), titulo: `${o.name} (${o.slug})` }))} />
          <Select className="ui-rejilla-campos__ancho" error={textoError('organization_id')} label={t('settings.organizacion_principal')} placeholder={t('settings.sin_organizacion_principal')} id={`${idCampo}-11`} value={form.organization_id} onChange={set('organization_id')}>
            {form.organization_ids.map(orgId => {
              const org = organizations.find(o => o.id === orgId)
              return <option key={orgId} value={orgId}>{org?.name || orgId}</option>
            })}
          </Select>
          </>}
          <Select className="ui-rejilla-campos__ancho" error={textoError('timezone')} label={t('settings.timezone')} placeholder={t('settings.usa_la_zona_de_la_organizacion')} id={`${idCampo}-12`} value={form.timezone} onChange={set('timezone')}>
            {timezoneOptions(form.timezone).map(tz => <option key={tz} value={tz}>{tz}</option>)}
          </Select>
          {!isEdit && <Input className="ui-rejilla-campos__ancho" error={textoError('password')} label={t('settings.contrasena')} id={`${idCampo}-13`} type="password" value={form.password} onChange={set('password')} />}
        </div>
        <PieDeModal>
          <Button variant="secondary" type="button" onClick={onClose}>{t('common.cancel')}</Button>
          <Button type="submit" disabled={isPending}>
            {isPending ? t('common.saving') : isEdit ? t('common.save') : t('settings_sections.crear')}
          </Button>
        </PieDeModal>
      </form>
    </Modal>
  )
}

// ── Roles section ─────────────────────────────────────────────────────────────
export function RolesSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [ui, setUi] = useState<{ showCreate: boolean; editRole: CustomRole | null }>({ showCreate: false, editRole: null })
  const { showCreate, editRole } = ui
  const setShowCreate = (v: SetStateAction<boolean>) => setUi(s => ({ ...s, showCreate: typeof v === 'function' ? v(s.showCreate) : v }))
  const setEditRole = (v: SetStateAction<CustomRole | null>) => setUi(s => ({ ...s, editRole: typeof v === 'function' ? v(s.editRole) : v }))
  const { data: roles = [], isLoading } = useQuery({ queryKey: ['custom-roles'], queryFn: () => advancedConfigApi.getRoles().then(r => r.data) })
  const { data: modules = [] } = useQuery({ queryKey: ['modules-list'], queryFn: () => advancedConfigApi.getModules().then(r => r.data) })
  const { mutate: deleteRole } = useMutation({ mutationFn: advancedConfigApi.deleteRole, onSuccess: () => qc.invalidateQueries({ queryKey: ['custom-roles'] }) , onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))})

  return (
    <SeccionDeAjustes icon={<KeyRound size={18} />} title={t('settings_sections.roles_titulo')} description={t('settings_sections.roles_desc')}>
      <div className="u-stack-8">
        {isLoading ? <Spinner /> : roles.map(r => {
          const activos = Object.values(r.module_access || {}).filter(Boolean).length
          return (
          <div key={r.id} className="ds-card ds-card--compacto set-item set-item--lg set-item--tinted" style={{ '--set-color': r.color } as CSSProperties}>
            <div className="set-dot" aria-hidden="true" />
            <div className="u-flex1">
              <div className="u-base-700">{r.name}</div>
              {r.description && <div className="u-text2-sm">{r.description}</div>}
              <div className="set-modules">
                {Object.entries(r.module_access || {}).filter(([, v]) => v).slice(0, 8).map(([m]) => (
                  // PENDIENTE 75: el módulo con su nombre traducido (`settings_sections.modulo_<clave>`), nunca la clave.
                  <span key={m} className="set-module-tag">{t(`settings_sections.modulo_${m}`, m.replace(/_/g, ' '))}</span>
                ))}
                {activos > 8 && <span className="set-module-more">+{activos - 8}</span>}
              </div>
            </div>
            {r.is_system && <span className="set-chip">{t('settings_sections.sistema')}</span>}
            <Button variant="secondary" size="sm" icon={<Pencil aria-hidden />} onClick={() => setEditRole(r)}>{t('common.edit')}</Button>
            {!r.is_system && <IconButton variante="caja" tono="peligro" onClick={() => openConfirmGlobal({ title: t('settings_sections.eliminar_x', { nombre: r.name }), message: t('settings_sections.confirmar_eliminar_x', { nombre: r.name }), danger: true, onConfirm: () => deleteRole(r.id) })} ariaLabel={t('settings_sections.eliminar_x', { nombre: r.name })} title={t('common.delete')}><Trash2 aria-hidden /></IconButton>}
          </div>
        )})}
        <Pulsable onClick={() => setShowCreate(true)} className="set-btn-dashed"><Plus size={14} aria-hidden /> {t('settings_sections.crear_rol')}</Pulsable>
      </div>
      {(showCreate || editRole) && (
        <RoleFormModal role={editRole} modules={modules} onClose={() => { setShowCreate(false); setEditRole(null) }}
          onSave={data => { const fn = editRole ? () => advancedConfigApi.updateRole(editRole.id, data) : () => advancedConfigApi.createRole(data); fn().then(() => { qc.invalidateQueries({ queryKey: ['custom-roles'] }); setShowCreate(false); setEditRole(null) }) }} />
      )}
    </SeccionDeAjustes>
  )
}

function RoleFormModal({ role, modules, onClose, onSave }: { role: CustomRole | null; modules: ModuleOption[]; onClose: () => void; onSave: (data: RoleForm) => void }) {
  const idCampo = React.useId()
  const { t } = useAppLang()
  const [form, setForm] = useState<RoleForm>({ name: role?.name || '', description: role?.description || '', color: /^#[0-9a-fA-F]{6}$/.test(role?.color ?? '') ? (role?.color ?? COLOR_DATO_POR_DEFECTO) : COLOR_DATO_POR_DEFECTO, module_access: role?.module_access || {} })
  const toggleModule = (m: string) => setForm(f => ({ ...f, module_access: { ...f.module_access, [m]: !f.module_access[m] } }))
  const allOn = modules.every(m => form.module_access[m.id])
  return (
    <Modal open title={role ? t('settings_sections.editar_rol', { nombre: role.name }) : t('settings_sections.nuevo_rol')} onClose={onClose}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          <Input label={<>{t('common.name')}*</>} id={`${idCampo}-1`} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} disabled={role?.is_system} />
          <div><label id={`${idCampo}-etc613`} htmlFor={`${idCampo}-c613`} className="uiinde-estiloetiqueta">{t('settings_sections.color')}</label><div className="u-row-8"><input id={`${idCampo}-c613`} aria-labelledby={`${idCampo}-etc613`} type="color" value={/^#[0-9a-fA-F]{6}$/.test(form.color) ? form.color : COLOR_DATO_POR_DEFECTO} onChange={e => setForm(f => ({ ...f, color: e.target.value }))} className="set-color-input" /><Input aria-labelledby={`${idCampo}-etc613`} value={form.color} onChange={e => setForm(f => ({ ...f, color: e.target.value }))} className="set-input--flex" /></div></div>
        </div>
        <Input label={t('settings.descripcion')} id={`${idCampo}-2`} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} />
        <div role="group" aria-labelledby={`${idCampo}-mods`}>
          <div className="set-row-label">
            <span id={`${idCampo}-mods`} className="set-label">{t('settings.modulos_accesibles')}</span>
            <Button variant="link" onClick={() => setForm(f => ({ ...f, module_access: modules.reduce<Record<string, unknown>>((a, m) => ({ ...a, [m.id]: !allOn }), {}) }))}>
              {allOn ? t('settings_sections.desactivar_todos') : t('settings_sections.activar_todos')}
            </Button>
          </div>
          <div className="ds-opciones">
            {modules.map(m => (
              <Checkbox key={m.id} className={`set-check-tile${form.module_access[m.id] ? ' set-check-tile--on' : ''}`} label={t(`settings_sections.modulo_${m.id}`, m.label)} checked={!!form.module_access[m.id]} onChange={() => toggleModule(m.id)} />
            ))}
          </div>
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => onSave(form)} disabled={!form.name}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
