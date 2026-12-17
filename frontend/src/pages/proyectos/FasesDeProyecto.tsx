/** Las fases de un proyecto (PENDIENTE 88): se leen enteras y, quien dirige, las añade y las corrige. */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Layers, Pencil, Plus } from 'lucide-react'
import { projectsApi, type ProjectPhase, type ProjectStatus } from '../../services/api'
import { Badge, Button, EmptyState, IconButton, Input, Modal, Select, Textarea, useErroresDeCampo } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate, fmtHours } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { PROJECT_STATUSES } from './compartido'

const etiquetaDeEstado = (estado: string) => PROJECT_STATUSES.find(s => s.value === estado)?.label ?? estado

export default function FasesDeProyecto({ projectId, fases }: { projectId: string; fases: ProjectPhase[] }) {
  const t = useAppT()
  const dirige = useAuth().puede('proyectos.dirigir')
  const [editando, setEditando] = useState<ProjectPhase | 'nueva' | null>(null)
  const anadir = dirige && <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setEditando('nueva')}>{t('proyectos_ui.anadir_fase')}</Button>
  return (
    <div className="u-stack-8">
      {fases.length === 0 && <EmptyState compacto icon={<Layers />} title={t('projects.no_phases')} action={anadir || undefined} />}
      {[...fases].sort((a, b) => (a.order ?? 0) - (b.order ?? 0)).map(f => (
        <div key={f.id} className="ds-card ds-card--compacto">
          <div className="u-row-center-10">
            <div className="u-flex1-min0">
              <div className="u-600">{f.name}</div>
              <div className="u-text2-xs-mt2">
                {[(f.start_date || f.end_date) && `${f.start_date ? fmtDate(f.start_date) : '—'} → ${f.end_date ? fmtDate(f.end_date) : '—'}`, f.budget_hours && fmtHours(f.budget_hours)].filter(Boolean).join(' · ')}
              </div>
              {f.description && <p className="ds-ficha__texto u-text2-sm">{f.description}</p>}
            </div>
            <Badge label={f.status} display={t(etiquetaDeEstado(f.status))} _color={undefined} />
            {dirige && <IconButton variante="caja" ariaLabel={t('proyectos_ui.editar_fase', { nombre: f.name })} onClick={() => setEditando(f)}><Pencil /></IconButton>}
          </div>
        </div>
      ))}
      {fases.length > 0 && anadir && <div>{anadir}</div>}
      {editando && <FormularioDeFase projectId={projectId} fase={editando === 'nueva' ? null : editando} orden={fases.length} onClose={() => setEditando(null)} />}
    </div>
  )
}

function FormularioDeFase({ projectId, fase, orden, onClose }: { projectId: string; fase: ProjectPhase | null; orden: number; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [f, setF] = useState({
    name: fase?.name ?? '', status: fase?.status ?? 'planning', start_date: fase?.start_date ?? '', end_date: fase?.end_date ?? '',
    budget_hours: String(fase?.budget_hours ?? ''), description: fase?.description ?? '',
  })
  const poner = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(v => ({ ...v, [k]: e.target.value })) }
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: async () => {
      const datos = {
        name: f.name.trim(), status: f.status as ProjectStatus, start_date: f.start_date || null, end_date: f.end_date || null,
        budget_hours: f.budget_hours === '' ? null : Number(f.budget_hours), description: f.description.trim() || null, order: fase?.order ?? orden,
      }
      await (fase ? projectsApi.updatePhase(projectId, fase.id, datos) : projectsApi.addPhase(projectId, datos))
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['project'] }); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open onClose={onClose} size="sm" title={fase ? t('proyectos_ui.editar_fase', { nombre: fase.name }) : t('proyectos_ui.anadir_fase')}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button loading={guardar.isPending} disabled={!f.name.trim()} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </>}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" label={t('proyectos_ui.nombre_req')} value={f.name} onChange={poner('name')} error={campos.de('name')} />
        <Select label={t('proyectos_ui.col_estado')} placeholder={false} value={f.status} onChange={poner('status')} error={campos.de('status')}>
          {PROJECT_STATUSES.map(s => <option key={s.value} value={s.value}>{t(s.label)}</option>)}
        </Select>
        <Input label={t('proyectos_ui.horas_presupuestadas')} type="number" min="0" value={f.budget_hours} onChange={poner('budget_hours')} error={campos.de('budget_hours')} />
        <DateInput label={t('proyectos_ui.fecha_inicio')} value={f.start_date} onChange={poner('start_date')} error={campos.de('start_date')} />
        <DateInput label={t('proyectos_ui.fecha_fin_planificada')} value={f.end_date} onChange={poner('end_date')} error={campos.de('end_date')} />
        <Textarea className="ui-rejilla-campos__ancho" label={t('projects.label_description')} value={f.description} onChange={poner('description')} rows={3} />
      </div>
    </Modal>
  )
}
