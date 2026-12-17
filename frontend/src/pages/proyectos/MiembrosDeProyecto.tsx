/** El equipo de un proyecto (PENDIENTE 88): se abre cada persona y, quien dirige, la añade, la corrige o la quita. */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Users, X } from 'lucide-react'
import { projectsApi, usersApi } from '../../services/api'
import type { MemberAddPayload } from '../../services/api'
import { Avatar, Button, EmptyState, IconButton, Input, MarcaExterno, Modal, Select, Spinner, Textarea, etiquetaDePersona } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormValidation } from '../../hooks/useFormValidation'
import { extractErr, fmtDate } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { makeProjectMemberSchema, MEMBER_ROLES, type ProjectMember } from './compartido'

const CLAVES = [['project-members'], ['project'], ['capacity-board'], ['forecast-heatmap'], ['forecast-summary']]

export default function MiembrosDeProyecto({ projectId }: { projectId: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const dirige = useAuth().puede('proyectos.dirigir')
  const [editando, setEditando] = useState<ProjectMember | 'nuevo' | null>(null)
  const { data: miembros = [], isLoading } = useQuery({
    queryKey: ['project-members', projectId], queryFn: () => projectsApi.members(projectId).then(r => r.data as ProjectMember[]),
  })
  const refrescar = () => CLAVES.forEach(queryKey => qc.invalidateQueries({ queryKey }))
  const quitar = useMutation({
    mutationFn: (id: string) => projectsApi.removeMember(projectId, id), onSuccess: refrescar,
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  if (isLoading) return <Spinner />
  const anadir = dirige && <Button icon={<Plus />} onClick={() => setEditando('nuevo')}>{t('proyectos_ui.anadir_miembro')}</Button>
  return (
    <div className="u-stack-10">
      <div className="u-row-between-mb16">
        <p className="u-text2-sm">{t('projects.personas_asignadas_explicitamente_a_este_proyecto')}</p>
        {miembros.length > 0 && anadir}
      </div>
      {miembros.length === 0 && (
        <EmptyState icon={<Users />} title={t('projects.todavia_no_hay_miembros_asignados')}
          description={dirige ? t('projects.usa_el_boton_anadir_miembro_para_asignar') : undefined} action={anadir || undefined} />
      )}
      {miembros.map(m => (
        <div key={m.id} className="ds-card ds-card--compacto">
          <div className="u-row-center-10">
            <Avatar name={m.full_name} size={36} />
            <div className="u-flex1-min0">
              <div className="u-md-600"><EnlaceAFicha tipo="persona" id={m.user_id} nombre={m.full_name} /> <MarcaExterno persona={{ external_company: m.external_company }} /></div>
              <div className="u-text2-sm">
                {[MEMBER_ROLES[m.role] ? t(MEMBER_ROLES[m.role]) : m.role, periodo(m, t), m.email].filter(Boolean).join(' · ')}
              </div>
              {m.notes && <div className="u-text2-sm">{m.notes}</div>}
            </div>
            {typeof m.allocation_pct === 'number' && <strong>{m.allocation_pct}%</strong>}
            {dirige && (
              <>
                <IconButton variante="caja" ariaLabel={t('proyectos_ui.editar_miembro', { nombre: m.full_name })} onClick={() => setEditando(m)}><Pencil /></IconButton>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('proyectos_ui.quitar_miembro')}
                  onClick={() => openConfirmGlobal({ message: t('proyectos_ui.quitar_miembro_confirm', { nombre: m.full_name }), onConfirm: () => quitar.mutate(m.id), danger: true })}><X /></IconButton>
              </>
            )}
          </div>
        </div>
      ))}
      {editando && <FormularioDeMiembro projectId={projectId} miembro={editando === 'nuevo' ? null : editando}
        ocupados={miembros.map(m => m.user_id)} onClose={() => setEditando(null)} onGuardado={() => { setEditando(null); refrescar() }} />}
    </div>
  )
}

function periodo(m: ProjectMember, t: (k: string, p?: Record<string, string>) => string): string | null {
  if (m.start_date && m.end_date) return `${fmtDate(m.start_date)} → ${fmtDate(m.end_date)}`
  if (m.start_date) return t('proyectos_ui.desde_fecha', { fecha: fmtDate(m.start_date) })
  return m.end_date ? t('proyectos_ui.hasta_fecha', { fecha: fmtDate(m.end_date) }) : null
}

function FormularioDeMiembro({ projectId, miembro, ocupados, onClose, onGuardado }: {
  projectId: string; miembro: ProjectMember | null; ocupados: string[]; onClose: () => void; onGuardado: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const esquema = useMemo(() => makeProjectMemberSchema(t), [t])
  const validacion = useFormValidation(esquema)
  const [f, setF] = useState({
    user_id: miembro?.user_id ?? '', role: miembro?.role ?? 'developer', allocation_pct: String(miembro?.allocation_pct ?? 100),
    start_date: miembro?.start_date ?? '', end_date: miembro?.end_date ?? '', notes: miembro?.notes ?? '',
  })
  const poner = (k: keyof typeof f) => (e: { target: { value: string } }) => { setF(v => ({ ...v, [k]: e.target.value })); validacion.clearFieldError(k) }
  // Selector de personas: `/users/directory` (ficha mínima) sirve a cualquier rol; `/users` da 403 al subcontratado.
  const { data: personas = [] } = useQuery({ queryKey: ['users', 'directory'], queryFn: () => usersApi.directory().then(r => r.data), enabled: !miembro })
  const guardar = useMutation({
    mutationFn: async () => {
      const datos = { role: f.role, allocation_pct: Number(f.allocation_pct), start_date: f.start_date || null, end_date: f.end_date || null, notes: f.notes.trim() || null }
      if (miembro) await projectsApi.updateMember(projectId, miembro.id, datos)
      else await projectsApi.addMember(projectId, { user_id: f.user_id, ...datos } as MemberAddPayload)
    },
    onSuccess: onGuardado,
    onError: e => toast.error(extractErr(e, t('proyectos_ui.error_anadir_miembro'))),
  })
  return (
    <Modal open onClose={onClose} title={miembro ? t('proyectos_ui.editar_miembro', { nombre: miembro.full_name }) : t('proyectos_ui.anadir_miembro')} size="sm"
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button loading={guardar.isPending} onClick={() => { if (validacion.validateForm(f).success) guardar.mutate() }}>{t(miembro ? 'common.save' : 'proyectos_ui.confirmar_asignacion')}</Button>
      </>}>
      <div className="ui-rejilla-campos">
        {!miembro && (
          <Select className="ui-rejilla-campos__ancho" label={t('proyectos_ui.persona_req')} placeholder={false} value={f.user_id} onChange={poner('user_id')} error={validacion.errors.user_id}>
            <option value="">{t('proyectos_ui.seleccionar_persona')}</option>
            {personas.filter(u => !ocupados.includes(u.id)).map(u => <option key={u.id} value={u.id}>{etiquetaDePersona(t, u)}{u.job_title ? ` (${u.job_title})` : ''}</option>)}
          </Select>
        )}
        <Select label={t('proyectos_ui.rol')} placeholder={false} value={f.role} onChange={poner('role')}>
          {Object.entries(MEMBER_ROLES).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}
        </Select>
        <Input label={t('proyectos_ui.dedicacion')} type="number" min="1" max="100" value={f.allocation_pct} onChange={poner('allocation_pct')} error={validacion.errors.allocation_pct} />
        <DateInput label={t('proyectos_ui.desde')} value={f.start_date} onChange={poner('start_date')} />
        <DateInput label={t('proyectos_ui.hasta')} value={f.end_date} onChange={poner('end_date')} />
        <Textarea className="ui-rejilla-campos__ancho" label={t('proyectos_ui.notas')} value={f.notes} onChange={poner('notes')} rows={2} maxLength={500} />
      </div>
    </Modal>
  )
}
