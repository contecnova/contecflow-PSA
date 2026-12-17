/**
 * Lo que sitúa una tarea (PENDIENTE 88): su proyecto, fase, épica y sprint enlazados, su avance y su restricción de
 * fecha; los campos para cambiarlos, y sus comentarios, que quien los escribió puede corregir.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Pencil } from 'lucide-react'
import { mentionsApi, projectsApi } from '../../services/api'
import type { TaskListItem } from '../../services/api'
import { Avatar, Button, EmptyState, IconButton, Input, Select, Textarea } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import type { Task, TaskForm } from './compartido'

export const RESTRICCIONES = ['', 'snet', 'mso', 'fnlt', 'mfo'] as const

export function UbicacionDeTarea({ tarea }: { tarea?: TaskListItem }) {
  const t = useAppT()
  if (!tarea) return null
  const datos = [
    { clave: 'proyecto', etiqueta: t('tasks.project'), valor: <EnlaceAFicha tipo="proyecto" id={tarea.project_id} codigo={tarea.project_code} nombre={tarea.project_name} /> },
    { clave: 'fase', etiqueta: t('tasks.fase'), valor: tarea.phase_name },
    { clave: 'epica', etiqueta: t('tasks.epica'), valor: tarea.epic_id && <EnlaceAFicha tipo="epica" id={tarea.epic_id} nombre={tarea.epic_title} /> },
    { clave: 'sprint', etiqueta: t('tasks.sprint'), valor: tarea.sprint_id && <Link className="ficha-enlace" to={`/projects/${tarea.project_id}?tab=sprints&sprint=${tarea.sprint_id}`}>{tarea.sprint_name}</Link> },
    { clave: 'avance', etiqueta: t('tasks.avance'), valor: tarea.progress_pct != null && `${Math.round(tarea.progress_pct)} %` },
    { clave: 'restriccion', etiqueta: t('planificador.col_restriccion'), valor: tarea.constraint_type && `${t(`planificador.restriccion_${tarea.constraint_type}`)} ${fmtDate(tarea.constraint_date)}` },
    { clave: 'informa', etiqueta: t('tasks.informador'), valor: tarea.reporter && <EnlaceAFicha tipo="persona" id={tarea.reporter.id} nombre={tarea.reporter.full_name} /> },
  ].filter(d => d.valor)
  return (
    <div className="tsk-info-grid">
      {datos.map(d => <div key={d.clave} className="tsk-info"><div className="tsk-eyebrow">{d.etiqueta}</div><span className="tsk-base">{d.valor}</span></div>)}
    </div>
  )
}

type Campo = 'phase_id' | 'progress_pct' | 'constraint_type' | 'constraint_date'

export function CamposDePlan({ projectId, form, poner, error }: {
  projectId: string; form: TaskForm; poner: (k: Campo) => (e: { target: { value: string } }) => void; error: (k: string) => string | undefined
}) {
  const t = useAppT()
  const { data: proyecto } = useQuery({ queryKey: ['project', projectId, 'fases'], queryFn: () => projectsApi.get(projectId).then(r => r.data), enabled: !!projectId, retry: false })
  const fases = proyecto?.phases ?? []
  return (
    <>
      {fases.length > 0 && (
        <Select error={error('phase_id')} label={t('tasks.fase')} placeholder={false} value={form.phase_id} onChange={poner('phase_id')}>
          <option value="">{t('tasks.sin_fase')}</option>
          {fases.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}
        </Select>
      )}
      <Input error={error('progress_pct')} label={t('tasks.avance_pct')} type="number" min="0" max="100" value={form.progress_pct} onChange={poner('progress_pct')} />
      <Select error={error('constraint_type')} label={t('planificador.col_restriccion')} placeholder={false} value={form.constraint_type} onChange={poner('constraint_type')}>
        {RESTRICCIONES.map(r => <option key={r} value={r}>{t(`planificador.restriccion_${r || 'ninguna'}`)}</option>)}
      </Select>
      {form.constraint_type && (
        <DateInput error={error('constraint_date')} label={t('planificador.fecha_restriccion')} value={form.constraint_date} onChange={poner('constraint_date')} />
      )}
    </>
  )
}

type Comentario = NonNullable<Task['comments']>[number]

function ComentarioDeTarea({ comentario: c }: { comentario: Comentario }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const mio = useAuth().user?.id === c.author?.id
  const [texto, setTexto] = useState<string | null>(null)
  const guardar = useMutation({
    mutationFn: () => mentionsApi.editComment(c.id, (texto ?? '').trim()),
    onSuccess: () => { setTexto(null); qc.invalidateQueries({ queryKey: ['tasks'] }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <div className="u-row-10">
      <Avatar name={c.author?.full_name || '?'} size={28} />
      <div className="tsk-comment">
        <div className="u-text2-xs-mb4 ds-row-between">
          <span><EnlaceAFicha tipo="persona" id={c.author?.id} nombre={c.author?.full_name} /> · {fmtDate(c.created_at)}</span>
          {mio && texto === null && <IconButton ariaLabel={t('tasks.editar_comentario')} onClick={() => setTexto(c.content)}><Pencil size={14} /></IconButton>}
        </div>
        {texto === null ? <div className="tsk-comment-body">{c.content}</div> : (
          <div className="u-stack-8">
            <Textarea aria-label={t('tasks.editar_comentario')} rows={3} value={texto} onChange={e => setTexto(e.target.value)} />
            <div className="u-row-6">
              <Button size="sm" disabled={!texto.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
              <Button size="sm" variant="secondary" onClick={() => setTexto(null)}>{t('common.cancel')}</Button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function ComentariosDeTarea({ comentarios }: { comentarios: Comentario[] }) {
  const t = useAppT()
  if (comentarios.length === 0) return <EmptyState compacto title={t('tasks.no_comments')} />
  return <div className="tsk-comments">{comentarios.map(c => <ComentarioDeTarea key={c.id} comentario={c} />)}</div>
}
