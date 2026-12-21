/**
 * TareasRecurrentes — pestaña «Recurrentes» de /tasks (PENDIENTE 90).
 *
 * Las reglas que generan tareas solas (cada día, semana, mes o cada N días): lista con lo que se repite, cada
 * cuánto, desde/hasta, la próxima vez y el proyecto (código y nombre); alta y edición en un Modal del kit y borrado
 * con confirmación. Las frecuencias las da el servidor (`/activity/recurring-tasks/options`, de su enumerado) y la
 * lista llega en UNA consulta con el proyecto, la persona y la próxima vez ya resueltos. Leer es de personal interno
 * (`colaboracion.usar`); crear, editar y borrar, de responsables (`colaboracion.gestionar`): sin permiso no hay botones.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Repeat, Trash2 } from 'lucide-react'
import {
  AccionesDeFila, Button, CampoFecha, EmptyState, GrupoDeOpciones, IconButton, Input, isoLocal, Modal, Select, SelectorDeContexto,
  StatusBadge, Switch, Tabla, Textarea, useErroresDeCampo,
} from '../../components/ui'
import type { ColumnaTabla } from '../../components/ui'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { tareasRecurrentesApi, type TareaRecurrente, type TareaRecurrenteIn } from '../../services/api'
import { extractErr, fmtDate } from '../../utils/helpers'
import { STALE_REFERENCE_DATA_MS } from '../../constants/timings'
import { nombreDePrioridadT, PRIORIDADES } from './compartido'

type Traductor = ReturnType<typeof useAppT>
interface Proyecto { id: string; code?: string | null; name: string }
interface Persona { id: string; full_name: string }

const CLAVE = ['tareas-recurrentes'] as const
/** Frecuencia cuyo intervalo se escribe en días (la única que usa `interval_days`, como en el servidor). */
const FRECUENCIA_EN_DIAS = 'custom'
const HOY = () => isoLocal(new Date())

/** Lunes..domingo en el idioma de la pantalla (bit 0 = lunes, como `weekday_mask` en el servidor). */
function diasDeLaSemana(lang: string): string[] {
  const fmt = new Intl.DateTimeFormat(lang, { weekday: 'short' })
  // 2024-01-01 fue lunes.
  return Array.from({ length: 7 }, (_, i) => fmt.format(new Date(Date.UTC(2024, 0, 1 + i, 12))))
}

const cadaCuanto = (t: Traductor, r: Pick<TareaRecurrente, 'freq' | 'interval_days'>) =>
  r.freq === FRECUENCIA_EN_DIAS ? t('tareas_recurrentes.cada_n_dias', { n: r.interval_days }) : t(`tareas_recurrentes.freq_${r.freq}`)

const nombreDeProyecto = (p: { code?: string | null; name?: string | null }) =>
  p.code ? `${p.code} — ${p.name ?? ''}` : (p.name ?? '')

interface Formulario {
  project_id: string; title: string; description: string; priority: string; assignee_id: string
  estimated_hours: string; story_points: string; freq: string; interval_days: string; dias: number[]
  start_date: string; end_date: string; due_offset_days: string; is_active: boolean
}

const deRegla = (r: TareaRecurrente | null, projectId: string, freqs: string[]): Formulario => ({
  project_id: r?.project_id ?? projectId,
  title: r?.title ?? '',
  description: r?.description ?? '',
  priority: r?.priority ?? 'medium',
  assignee_id: r?.assignee_id ?? '',
  estimated_hours: r?.estimated_hours != null ? String(r.estimated_hours) : '',
  story_points: r?.story_points != null ? String(r.story_points) : '',
  freq: r?.freq ?? freqs[0] ?? '',
  interval_days: String(r?.interval_days ?? 7),
  dias: Array.from({ length: 7 }, (_, i) => i).filter(i => ((r?.weekday_mask ?? 0) >> i) & 1),
  start_date: r?.start_date ?? HOY(),
  end_date: r?.end_date ?? '',
  due_offset_days: String(r?.due_offset_days ?? 0),
  is_active: r?.is_active ?? true,
})

const numero = (v: string) => (v.trim() === '' ? null : Number(v))

const aCuerpo = (f: Formulario): TareaRecurrenteIn => ({
  project_id: f.project_id,
  title: f.title.trim(),
  description: f.description.trim() || null,
  priority: f.priority,
  assignee_id: f.assignee_id || null,
  estimated_hours: numero(f.estimated_hours),
  story_points: numero(f.story_points),
  freq: f.freq,
  interval_days: Number(f.interval_days) || 1,
  weekday_mask: f.dias.length ? f.dias.reduce((m, i) => m | (1 << i), 0) : null,
  start_date: f.start_date,
  end_date: f.end_date || null,
  due_offset_days: Number(f.due_offset_days) || 0,
  is_active: f.is_active,
})

function FormularioDeRegla({ regla, projectId, proyectos, personas, freqs, onClose }: {
  regla: TareaRecurrente | null; projectId: string; proyectos: Proyecto[]; personas: Persona[]; freqs: string[]
  onClose: () => void
}) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [f, setF] = useState<Formulario>(() => deRegla(regla, projectId, freqs))
  const poner = <K extends keyof Formulario>(k: K, v: Formulario[K]) => setF(x => ({ ...x, [k]: v }))
  const dias = useMemo(() => diasDeLaSemana(lang), [lang])

  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (cuerpo: TareaRecurrenteIn): Promise<unknown> =>
      regla ? tareasRecurrentesApi.editar(regla.id, cuerpo) : tareasRecurrentesApi.crear(cuerpo),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: CLAVE })
      toast.success(t(regla ? 'tareas_recurrentes.guardada_ok' : 'tareas_recurrentes.creada_ok'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('tareas_recurrentes.error_guardar'))) },
  })
  const listo = !!f.project_id && !!f.title.trim() && !!f.freq && !!f.start_date

  return (
    <Modal open onClose={onClose} size="lg"
      title={t(regla ? 'tareas_recurrentes.editar_titulo' : 'tareas_recurrentes.nueva')}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={() => mutate(aCuerpo(f))} disabled={!listo || isPending} loading={isPending}>{t('common.save')}</Button>
      </>}>
      <div className="u-stack-14">
        <Select label={t('tareas_recurrentes.campo_proyecto')} required error={campos.de('project_id')} value={f.project_id}
          onChange={e => poner('project_id', e.target.value)}
          options={proyectos.map(p => ({ value: p.id, label: nombreDeProyecto(p) }))} />
        <Input label={t('tareas_recurrentes.campo_titulo')} required error={campos.de('title')} value={f.title}
          onChange={e => poner('title', e.target.value)} />
        <Textarea label={t('tareas_recurrentes.campo_descripcion')} error={campos.de('description')} value={f.description}
          onChange={e => poner('description', e.target.value)} />
        <div className="ui-rejilla-campos">
          <Select label={t('tareas_recurrentes.campo_frecuencia')} required placeholder={false} error={campos.de('freq')} value={f.freq}
            onChange={e => poner('freq', e.target.value)}
            options={freqs.map(v => ({ value: v, label: t(`tareas_recurrentes.freq_${v}`) }))} />
          {f.freq === FRECUENCIA_EN_DIAS && (
            <Input type="number" min={1} label={t('tareas_recurrentes.campo_intervalo')} error={campos.de('interval_days')}
              value={f.interval_days} onChange={e => poner('interval_days', e.target.value)} />
          )}
        </div>
        <GrupoDeOpciones tipo="checkbox" forma="chips" leyenda={t('tareas_recurrentes.campo_dias_semana')}
          opciones={dias.map((d, i) => ({ valor: String(i), titulo: d }))}
          valor={f.dias.map(String)} onChange={v => poner('dias', v.map(Number))} />
        <div className="ui-rejilla-campos">
          <CampoFecha label={t('tareas_recurrentes.campo_desde')} required error={campos.de('start_date')} value={f.start_date}
            onChange={v => poner('start_date', v)} />
          <CampoFecha label={t('tareas_recurrentes.campo_hasta')} error={campos.de('end_date')} value={f.end_date}
            min={f.start_date} onChange={v => poner('end_date', v)} />
        </div>
        <div className="ui-rejilla-campos">
          <Select label={t('tareas_recurrentes.campo_prioridad')} placeholder={false} value={f.priority}
            onChange={e => poner('priority', e.target.value)}
            options={PRIORIDADES.map(p => ({ value: p, label: nombreDePrioridadT(t, p) }))} />
          <Select label={t('tareas_recurrentes.campo_responsable')} placeholder={false} error={campos.de('assignee_id')}
            value={f.assignee_id} onChange={e => poner('assignee_id', e.target.value)}
            options={[{ value: '', label: t('tareas_recurrentes.sin_responsable') },
              ...personas.map(p => ({ value: p.id, label: p.full_name }))]} />
        </div>
        <div className="ui-rejilla-campos">
          <Input type="number" min={0} label={t('tareas_recurrentes.campo_plazo')} hint={t('tareas_recurrentes.campo_plazo_ayuda')}
            value={f.due_offset_days} onChange={e => poner('due_offset_days', e.target.value)} />
          <Input type="number" min={0} step={0.5} label={t('tareas_recurrentes.campo_horas')}
            value={f.estimated_hours} onChange={e => poner('estimated_hours', e.target.value)} />
          <Input type="number" min={0} label={t('tareas_recurrentes.campo_puntos')}
            value={f.story_points} onChange={e => poner('story_points', e.target.value)} />
        </div>
        <Switch label={t('tareas_recurrentes.campo_activa')} checked={f.is_active} onChange={m => poner('is_active', m)} />
      </div>
    </Modal>
  )
}

export function TareasRecurrentes({ projectId, onProyecto, proyectos, personas }: {
  projectId: string; onProyecto: (id: string) => void; proyectos: Proyecto[]; personas: Persona[]
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const gestiona = puede('colaboracion.gestionar')
  const [abierta, setAbierta] = useState<{ regla: TareaRecurrente | null } | null>(null)

  const { data: opciones } = useQuery({
    queryKey: [...CLAVE, 'opciones'], queryFn: tareasRecurrentesApi.opciones, staleTime: STALE_REFERENCE_DATA_MS,
  })
  const { data: reglas = [], isLoading } = useQuery({
    queryKey: [...CLAVE, projectId],
    queryFn: () => tareasRecurrentesApi.listar({ project_id: projectId || undefined }),
  })
  const { mutate: borrar } = useMutation({
    mutationFn: (id: string) => tareasRecurrentesApi.borrar(id),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVE }); toast.success(t('tareas_recurrentes.borrada_ok')) },
    onError: (e: unknown) => toast.error(extractErr(e, t('tareas_recurrentes.error_borrar'))),
  })

  const nueva = gestiona
    ? <Button icon={<Plus />} onClick={() => setAbierta({ regla: null })}>{t('tareas_recurrentes.nueva')}</Button>
    : undefined

  const columnas: Array<ColumnaTabla<TareaRecurrente>> = [
    { key: 'title', label: t('tareas_recurrentes.col_que'), cabeceraDeFila: true },
    { key: 'freq', label: t('tareas_recurrentes.col_cada'), render: (_, r) => cadaCuanto(t, r), valorOrden: r => cadaCuanto(t, r) },
    { key: 'start_date', label: t('tareas_recurrentes.col_desde'), sinSalto: true, render: (_, r) => fmtDate(r.start_date) },
    { key: 'end_date', label: t('tareas_recurrentes.col_hasta'), sinSalto: true,
      render: (_, r) => (r.end_date ? fmtDate(r.end_date) : t('tareas_recurrentes.sin_fin')) },
    { key: 'next_date', label: t('tareas_recurrentes.col_proxima'), sinSalto: true, render: (_, r) => fmtDate(r.next_date) },
    { key: 'project_code', label: t('tareas_recurrentes.col_proyecto'),
      render: (_, r) => nombreDeProyecto({ code: r.project_code, name: r.project_name }) },
    { key: 'assignee_name', label: t('tareas_recurrentes.col_responsable'), render: (_, r) => r.assignee_name || '—' },
    { key: 'is_active', label: t('tareas_recurrentes.col_estado'),
      render: (_, r) => <StatusBadge kind={r.is_active ? 'success' : 'neutral'}>{t(r.is_active ? 'tareas_recurrentes.activa' : 'tareas_recurrentes.pausada')}</StatusBadge> },
    ...(gestiona ? [{
      key: 'acciones', label: t('tareas_recurrentes.col_acciones'), sortable: false,
      render: (_: never, r: TareaRecurrente) => (
        <AccionesDeFila>
          <IconButton variante="caja" ariaLabel={t('common.edit')} title={t('common.edit')} onClick={() => setAbierta({ regla: r })}><Pencil aria-hidden /></IconButton>
          <IconButton variante="caja" tono="peligro" ariaLabel={t('common.delete')} title={t('common.delete')}
            onClick={() => openConfirmGlobal({ message: t('tareas_recurrentes.confirmar_borrar', { nombre: r.title }), onConfirm: () => borrar(r.id), danger: true })}>
            <Trash2 aria-hidden />
          </IconButton>
        </AccionesDeFila>
      ),
    }] : []),
  ]

  return (
    <>
      <SelectorDeContexto acciones={nueva}>
        <Select label={t('tareas_recurrentes.col_proyecto')} placeholder={false} value={projectId} onChange={e => onProyecto(e.target.value)}>
          <option value="">{t('tasks.all_projects')}</option>
          {proyectos.map(p => <option key={p.id} value={p.id}>{nombreDeProyecto(p)}</option>)}
        </Select>
      </SelectorDeContexto>
      {!isLoading && reglas.length === 0 ? (
        <EmptyState icon={<Repeat />} title={t('tareas_recurrentes.vacio_titulo')}
          description={t(gestiona ? 'tareas_recurrentes.vacio_desc_gestion' : 'tareas_recurrentes.vacio_desc')} action={nueva} />
      ) : (
        <Tabla etiqueta={t('tareas_recurrentes.titulo_lista')} filas={reglas} claveDeFila={r => r.id} columnas={columnas}
          ordenable cargando={isLoading} />
      )}
      {abierta && (
        <FormularioDeRegla regla={abierta.regla} projectId={projectId} proyectos={proyectos} personas={personas}
          freqs={opciones?.freqs ?? []} onClose={() => setAbierta(null)} />
      )}
    </>
  )
}
