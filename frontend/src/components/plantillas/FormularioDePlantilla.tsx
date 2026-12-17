/**
 * Alta y edición de una plantilla de proyecto: datos, fases con sus tareas, riesgos y entregables.
 * Cada pieza se escribe en sus campos y se añade; pulsar una ya puesta la devuelve a los campos para cambiarla, y la
 * X la quita. Lo que se deja escrito sin añadir también se guarda.
 */
import { useState, type ReactNode } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Save } from 'lucide-react'
import { Aviso, Button, Chip, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useCatalogo } from '../../hooks/useCatalogo'
import { useToast } from '../../context/ToastContext'
import { templatesApi } from '../../services/api'
import type { PlantillaDeProyecto } from '../../services/api/tipos-proyectos'
import { extractErr } from '../../utils/helpers'
import './plantillas.css'

type Fase = PlantillaDeProyecto['phases'][number]
type Sin<T> = Omit<T, 'id'> & { id?: string }
type TareaF = Sin<Fase['tasks'][number]>
type FaseF = Omit<Sin<Fase>, 'tasks' | 'order'> & { tasks: TareaF[] }
type RiesgoF = Sin<NonNullable<PlantillaDeProyecto['risks']>[number]>
type EntregableF = Sin<NonNullable<PlantillaDeProyecto['deliverables']>[number]>

/** Lo que se está escribiendo: sus textos, la pieza de la que viene y el sitio que ocupaba. */
interface EnCurso<T> { textos: Record<string, string>; origen?: T; pos: number | null }

const TAREA = { title: '', estimated_hours: '', skill_required: '' }
const FASE = { name: '', description: '', estimated_weeks: '', estimated_hours: '' }
const RIESGO = { title: '', category: '', probability: 'medium', impact: 'moderate', mitigation_plan: '' }
const ENTREGABLE = { name: '', format: '', week_offset: '', billing_pct: '', acceptance_criteria: '' }

const num = (s: string) => (s.trim() ? Number(s) : null)
const vacio = <T,>(textos: Record<string, string>): EnCurso<T> => ({ textos, pos: null })
const textosDe = (molde: Record<string, string>, x: object) =>
  Object.fromEntries(Object.keys(molde).map(k => [k, String((x as Record<string, unknown>)[k] ?? '')]))
const quitar = <T,>(lista: T[], i: number) => lista.filter((_, j) => j !== i)
const poner = <T,>(lista: T[], x: T, pos: number | null) => (pos == null ? [...lista, x] : [...lista.slice(0, pos), x, ...lista.slice(pos)])

const aTarea = ({ textos: x, origen }: EnCurso<TareaF>): TareaF => ({ ...origen, title: x.title.trim(), estimated_hours: num(x.estimated_hours), skill_required: x.skill_required.trim() || null })
const aRiesgo = ({ textos: x, origen }: EnCurso<RiesgoF>): RiesgoF => ({ ...origen, title: x.title.trim(), category: x.category.trim() || null, probability: x.probability, impact: x.impact, mitigation_plan: x.mitigation_plan.trim() || null })
const aEntregable = ({ textos: x, origen }: EnCurso<EntregableF>): EntregableF => ({
  ...origen, name: x.name.trim(), format: x.format.trim() || null, week_offset: num(x.week_offset), billing_pct: num(x.billing_pct), acceptance_criteria: x.acceptance_criteria.trim() || null,
})

function Piezas<T>({ lista, texto, bloqueada, onEditar, onQuitar }: { lista: T[]; texto: (x: T) => string; bloqueada: boolean; onEditar: (x: T, i: number) => void; onQuitar: (i: number) => void }) {
  const t = useAppT()
  if (!lista.length) return null
  return (
    <div className="u-wrap-8">
      {lista.map((x, i) => (
        <Chip key={`${i}-${texto(x)}`} alternable={false} disabled={bloqueada} title={bloqueada ? t('plantillas_ui.termina_la_pieza') : t('common.edit')}
          onClick={() => onEditar(x, i)} onQuitar={() => onQuitar(i)} etiquetaQuitar={t('plantillas_ui.quitar_pieza', { nombre: texto(x) })}>{texto(x)}</Chip>
      ))}
    </div>
  )
}

function Bloque({ titulo, children }: { titulo: string; children: ReactNode }) {
  return <section className="ds-card ds-card--compacto"><h3 className="ptpl-bloque__titulo">{titulo}</h3>{children}</section>
}

export default function FormularioDePlantilla({ plantilla, onClose }: { plantilla?: PlantillaDeProyecto; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const tiposDeProyecto = useCatalogo('project-types')
  const [datos, setDatos] = useState<Record<string, string>>({
    name: plantilla?.name ?? '', description: plantilla?.description ?? '', project_type: plantilla?.project_type ?? (plantilla ? '' : 'consulting'),
    estimated_weeks: String(plantilla?.estimated_weeks ?? ''), estimated_hours: String(plantilla?.estimated_hours ?? ''),
  })
  const [fases, setFases] = useState<FaseF[]>(plantilla?.phases ?? [])
  const [riesgos, setRiesgos] = useState<RiesgoF[]>(plantilla?.risks ?? [])
  const [entregables, setEntregables] = useState<EntregableF[]>(plantilla?.deliverables ?? [])
  const [fase, setFase] = useState<EnCurso<FaseF>>(vacio(FASE))
  const [tareas, setTareas] = useState<TareaF[]>([])
  const [tarea, setTarea] = useState<EnCurso<TareaF>>(vacio(TAREA))
  const [riesgo, setRiesgo] = useState<EnCurso<RiesgoF>>(vacio(RIESGO))
  const [entregable, setEntregable] = useState<EnCurso<EntregableF>>(vacio(ENTREGABLE))
  const [error, setError] = useState('')

  const tareasConPendiente = () => (tarea.textos.title.trim() ? poner(tareas, aTarea(tarea), tarea.pos) : tareas)
  const aFase = (): FaseF => ({
    ...fase.origen, name: fase.textos.name.trim(), description: fase.textos.description.trim() || null,
    estimated_weeks: num(fase.textos.estimated_weeks), estimated_hours: num(fase.textos.estimated_hours), tasks: tareasConPendiente(),
  })
  const ponerFase = () => { setFases(x => poner(x, aFase(), fase.pos)); setFase(vacio(FASE)); setTareas([]); setTarea(vacio(TAREA)) }

  const guardar = useMutation({
    mutationFn: async (): Promise<void> => {
      const cuerpo = {
        name: datos.name.trim(), description: datos.description.trim() || null, project_type: datos.project_type || null,
        estimated_weeks: num(datos.estimated_weeks), estimated_hours: num(datos.estimated_hours),
        phases: fase.textos.name.trim() ? poner(fases, aFase(), fase.pos) : fases,
        risks: riesgo.textos.title.trim() ? poner(riesgos, aRiesgo(riesgo), riesgo.pos) : riesgos,
        deliverables: entregable.textos.name.trim() ? poner(entregables, aEntregable(entregable), entregable.pos) : entregables,
      }
      await (plantilla ? templatesApi.update(plantilla.id, cuerpo) : templatesApi.create(cuerpo))
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['project-templates'] }); toast.success(t(plantilla ? 'plantillas_ui.guardada' : 'plantillas_ui.creada')); onClose() },
    onError: (e: unknown) => setError(extractErr(e, t(plantilla ? 'plantillas_ui.error_guardar' : 'plantillas_ui.error_crear'))),
  })
  const enviar = () => {
    if (!datos.name.trim()) { setError(t('plantillas_ui.nombre_obligatorio')); return }
    if (!fase.textos.name.trim() && (tareas.length || tarea.textos.title.trim())) { setError(t('plantillas_ui.tareas_sin_fase')); return }
    guardar.mutate()
  }
  const campo = <T,>(estado: EnCurso<T>, cambiar: (x: EnCurso<T>) => void, clave: string) => ({
    value: estado.textos[clave], onChange: (e: { target: { value: string } }) => cambiar({ ...estado, textos: { ...estado.textos, [clave]: e.target.value } }),
  })
  const dato = (clave: string) => ({ value: datos[clave], onChange: (e: { target: { value: string } }) => setDatos(x => ({ ...x, [clave]: e.target.value })) })
  const textoTarea = (k: TareaF) => `${k.title}${k.estimated_hours ? ` (${k.estimated_hours} h)` : ''}`

  return (
    <Modal open onClose={onClose} size="lg" title={plantilla ? t('plantillas_ui.editar_plantilla', { nombre: plantilla.name }) : t('projecttemplates.nueva_plantilla_desde_cero')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input label={t('plantillas_ui.nombre_req')} maxLength={255} {...dato('name')} />
          <Select label={t('plantillas_ui.tipo')} options={tiposDeProyecto.opciones} {...dato('project_type')} />
          <Input label={t('plantillas_ui.semanas')} type="number" min={0} {...dato('estimated_weeks')} />
          <Input label={t('plantillas_ui.horas')} type="number" min={0} {...dato('estimated_hours')} />
        </div>
        <Textarea label={t('projecttemplates.descripcion')} rows={2} {...dato('description')} />

        <Bloque titulo={t('plantillas_ui.fases_n', { n: fases.length })}>
          <Piezas lista={fases} texto={f => f.name} bloqueada={!!fase.textos.name.trim()} onQuitar={i => setFases(x => quitar(x, i))}
            onEditar={(f, i) => { setFase({ textos: textosDe(FASE, f), origen: f, pos: i }); setTareas(f.tasks); setFases(x => quitar(x, i)) }} />
          <div className="ui-rejilla-campos">
            <Input label={t('plantillas_ui.nombre_fase')} maxLength={255} {...campo(fase, setFase, 'name')} />
            <Input label={t('projecttemplates.descripcion_fase')} {...campo(fase, setFase, 'description')} />
            <Input label={t('plantillas_ui.semanas')} type="number" min={0} {...campo(fase, setFase, 'estimated_weeks')} />
            <Input label={t('plantillas_ui.horas')} type="number" min={0} {...campo(fase, setFase, 'estimated_hours')} />
          </div>
          <div className="ui-rejilla-campos">
            <Input label={t('projecttemplates.titulo_tarea')} maxLength={255} {...campo(tarea, setTarea, 'title')} />
            <Input label={t('plantillas_ui.horas')} type="number" min={0} {...campo(tarea, setTarea, 'estimated_hours')} />
            <Input label={t('plantillas_ui.skill')} maxLength={100} {...campo(tarea, setTarea, 'skill_required')} />
          </div>
          <div>
            <Button variant="secondary" icon={<Plus />} disabled={!tarea.textos.title.trim()} onClick={() => { setTareas(tareasConPendiente()); setTarea(vacio(TAREA)) }}>{t('plantillas_ui.anadir_tarea')}</Button>
          </div>
          <Piezas lista={tareas} texto={textoTarea} bloqueada={!!tarea.textos.title.trim()} onQuitar={i => setTareas(x => quitar(x, i))}
            onEditar={(k, i) => { setTarea({ textos: textosDe(TAREA, k), origen: k, pos: i }); setTareas(x => quitar(x, i)) }} />
          <div>
            <Button variant="secondary" icon={<Plus />} disabled={!fase.textos.name.trim()} onClick={ponerFase}>{t('plantillas_ui.anadir_fase')}</Button>
          </div>
        </Bloque>

        <Bloque titulo={t('plantillas_ui.riesgos_n', { n: riesgos.length })}>
          <Piezas lista={riesgos} texto={r => r.title} bloqueada={!!riesgo.textos.title.trim()} onQuitar={i => setRiesgos(x => quitar(x, i))}
            onEditar={(r, i) => { setRiesgo({ textos: textosDe(RIESGO, r), origen: r, pos: i }); setRiesgos(x => quitar(x, i)) }} />
          <div className="ui-rejilla-campos">
            <Input label={t('projecttemplates.titulo_riesgo')} maxLength={255} {...campo(riesgo, setRiesgo, 'title')} />
            <Input label={t('projecttemplates.categoria')} maxLength={50} {...campo(riesgo, setRiesgo, 'category')} />
            <Select label={t('plantillas_ui.probabilidad')} placeholder={false} {...campo(riesgo, setRiesgo, 'probability')}
              options={['very_low', 'low', 'medium', 'high', 'very_high'].map(v => ({ value: v, label: t(`plantillas_ui.prob_${v}`) }))} />
            <Select label={t('plantillas_ui.impacto')} placeholder={false} {...campo(riesgo, setRiesgo, 'impact')}
              options={['negligible', 'minor', 'moderate', 'major', 'critical'].map(v => ({ value: v, label: t(`plantillas_ui.imp_${v}`) }))} />
          </div>
          <Textarea label={t('projecttemplates.mitigacion_opcional')} rows={2} {...campo(riesgo, setRiesgo, 'mitigation_plan')} />
          <div>
            <Button variant="secondary" icon={<Plus />} disabled={!riesgo.textos.title.trim()}
              onClick={() => { setRiesgos(x => poner(x, aRiesgo(riesgo), riesgo.pos)); setRiesgo(vacio(RIESGO)) }}>{t('plantillas_ui.anadir_riesgo')}</Button>
          </div>
        </Bloque>

        <Bloque titulo={t('plantillas_ui.entregables_n', { n: entregables.length })}>
          <Piezas lista={entregables} texto={d => d.name} bloqueada={!!entregable.textos.name.trim()} onQuitar={i => setEntregables(x => quitar(x, i))}
            onEditar={(d, i) => { setEntregable({ textos: textosDe(ENTREGABLE, d), origen: d, pos: i }); setEntregables(x => quitar(x, i)) }} />
          <div className="ui-rejilla-campos">
            <Input label={t('plantillas_ui.nombre')} maxLength={255} {...campo(entregable, setEntregable, 'name')} />
            <Input label={t('plantillas_ui.formato')} maxLength={100} {...campo(entregable, setEntregable, 'format')} />
            <Input label={t('plantillas_ui.semana')} type="number" min={0} {...campo(entregable, setEntregable, 'week_offset')} />
            <Input label={t('projecttemplates.facturacion')} type="number" min={0} max={100} {...campo(entregable, setEntregable, 'billing_pct')} />
          </div>
          <Textarea label={t('projecttemplates.criterio_aceptacion_opcional')} rows={2} {...campo(entregable, setEntregable, 'acceptance_criteria')} />
          <div>
            <Button variant="secondary" icon={<Plus />} disabled={!entregable.textos.name.trim()}
              onClick={() => { setEntregables(x => poner(x, aEntregable(entregable), entregable.pos)); setEntregable(vacio(ENTREGABLE)) }}>{t('plantillas_ui.anadir_entregable')}</Button>
          </div>
        </Bloque>

        {error && <Aviso tono="peligro">{error}</Aviso>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button icon={plantilla ? <Save /> : <Plus />} onClick={enviar} loading={guardar.isPending}>{t(plantilla ? 'common.save' : 'plantillas_ui.crear_plantilla')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
