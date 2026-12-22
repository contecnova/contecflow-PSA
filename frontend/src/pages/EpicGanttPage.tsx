import { useState, useId } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { epicsApi, epicDependenciesApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { DependenciaDeEpica, EpicaDelRoadmap } from '../services/api/tipos-proyectos'
import { Button, Spinner, EmptyState, Modal, IconButton, Pulsable, Select, useErroresDeCampo, Input, EstadoDeError, SelectorDeContexto, PieDeModal } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import GanttChart from '../components/GanttChart'
import { ArrowRight, BarChart2, CalendarRange, FolderKanban, GitMerge, Pencil, Plus, Target, Trash2 } from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import { alpha } from '../constants/theme'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import './EpicGanttPage.css'

/** epics_service.get_roadmap_data. */
type EpicItem = EpicaDelRoadmap
type EpicDependency = DependenciaDeEpica


const DEP_TYPES = [
  { value:'finish_to_start',  label:'pagina_egantt.fin_inicio',    color:'var(--danger)', symbol:'FS', desc:'pagina_egantt.b_no_empieza_hasta_que_a' },
  { value:'start_to_start',   label:'pagina_egantt.inicio_inicio', color:'var(--warning)', symbol:'SS', desc:'pagina_egantt.b_no_empieza_hasta_que_a_2' },
  { value:'finish_to_finish', label:'pagina_egantt.fin_fin',       color:'var(--accent)', symbol:'FF', desc:'pagina_egantt.b_no_termina_hasta_que_a' },
  { value:'relates_to',       label:'pagina_egantt.relacionada',     color:'var(--text-2)', symbol:'RE', desc:'pagina_egantt.sin_bloqueo_solo_vinculadas' },
]

/**
 * D-41 (DUPLICADOS.md, 30-11-2026): el roadmap de épicas usa el Gantt común
 * (`components/GanttChart`, el mismo de Tareas y Proyectos: zoom, hoy, retraso,
 * leyenda y flechas de dependencia) en vez de sus propias barras y flechas
 * aproximadas. Solo lectura: las fechas se editan en Épicas y las dependencias
 * con el formulario de abajo. La épica B «depende de» A: A es la predecesora.
 */
function GanttWithDeps({ epics, deps }: { epics: EpicItem[]; deps: EpicDependency[] }) {
  const t = useAppT()
  if (!epics.some((e) => e.start_date || e.end_date)) return (
    <EmptyState icon={<CalendarRange />} title={t('epicgantt.asigna_fechas_de_inicio_y_fin_a')} />
  )
  const filas = epics.map((e) => ({
    id: e.id, title: e.title, status: e.status,
    start_date: e.start_date ?? undefined, end_date: e.end_date ?? undefined,
    progress_pct: e.progress ?? null,
  }))
  const dependencias = deps.map((d) => ({
    predecessor_id: d.depends_on_id,
    successor_id: d.epic_id,
    dependency_type: DEP_TYPES.find((x) => x.value === d.dep_type)?.symbol,
  }))
  return <GanttChart abre="epica" tasks={filas} dependencies={dependencias} mode="project" />
}

/** Crear una dependencia o, con `dep`, cambiar su tipo y su desfase (las épicas son las suyas). */
function EpicDepForm({ projectId, epics, dep, onClose }: { projectId: string; epics: EpicItem[]; dep: EpicDependency | null; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const [form, setForm] = useState({ epic_id: dep?.epic_id ?? '', depends_on_id: dep?.depends_on_id ?? '', dep_type: dep?.dep_type as string ?? 'finish_to_start', lag_days: dep?.lag_days ?? 0 })
  const set = (k: 'epic_id' | 'depends_on_id' | 'dep_type' | 'lag_days') => (v: string | number) => { campos.limpiar(k); setForm((f) => ({...f, [k]: v})) }
  const _selType = DEP_TYPES.find(d => d.value === form.dep_type)

  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => (dep
      ? epicDependenciesApi.update(dep.id, { dep_type: form.dep_type, lag_days: form.lag_days })
      : epicDependenciesApi.create(form)).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['epic-deps', projectId] }); qc.invalidateQueries({ queryKey: ['epic-gantt', projectId] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('pagina_egantt.error_al_crear_dependencia'))) },
  })

  return (
    <Modal open onClose={onClose} title={t(dep ? 'epicgantt.editar_dependencia' : 'epicgantt.nueva_dependencia_entre_epicas')}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          {/* 15-12-2026: A es la predecesora (`depends_on_id`) y B la que espera (`epic_id`), como las pinta el Gantt.
              Antes se guardaban al revés de lo que decía la etiqueta. */}
          <Select error={campos.de('depends_on_id')} label={t('epicgantt.epica_a')} placeholder={false} id={`${idCampo}-1`} disabled={!!dep} value={form.depends_on_id} onChange={e => set('depends_on_id')(e.target.value)}>
            <option value="">{t('epicgantt.selecciona_epica')}</option>
            {epics.map(e => <option key={e.id} value={e.id}>{e.title}</option>)}
          </Select>
          <Select error={campos.de('epic_id')} label={t('epicgantt.epica_b_depende_de_a')} placeholder={false} id={`${idCampo}-2`} disabled={!!dep} value={form.epic_id} onChange={e => set('epic_id')(e.target.value)}>
            <option value="">{t('epicgantt.selecciona_epica')}</option>
            {epics.filter(e => e.id !== form.depends_on_id).map(e => (
              <option key={e.id} value={e.id}>{e.title}</option>
            ))}
          </Select>
        </div>

        <div>
          <label className="epic-gantt-page-etiqueta-campo">{t('epicgantt.tipo_de_dependencia')}</label>
          <div className="u-stack-6">
            {DEP_TYPES.map(dt => (
              <Pulsable type="button" key={dt.value} aria-pressed={form.dep_type===dt.value} onClick={() => set('dep_type')(dt.value)}
                className="egantt-btn epic-gantt-page-boton-redondeado epic-gantt-page-boton-dinamico" style={{ '--epic-gantt-page-border': `1px solid ${form.dep_type===dt.value ? alpha(dt.color, '50') : 'var(--surface-4)'}`, '--epic-gantt-page-background': form.dep_type===dt.value ? alpha(dt.color, '15') : 'transparent' } as CSSProperties}>
                <span className="egantt-etiqueta-tipo-grande epic-gantt-page-etiqueta-dinamica" style={{ '--epic-gantt-page-background': alpha(dt.color, '30'), '--epic-gantt-page-color': dt.color } as CSSProperties}>{dt.symbol}</span>
                <div className="u-flex1">
                  <div className={`egantt-opcion-tipo ${form.dep_type===dt.value ? 'epic-gantt-page-texto-fuerte' : 'epic-gantt-page-texto-normal'} epic-gantt-page-valor-coloreado`} style={{ '--epic-gantt-page-color': form.dep_type===dt.value ? dt.color : 'var(--text-1)' } as CSSProperties}>{t(dt.label)}</div>
                  <div className="u-text2-xs">{t(dt.desc)}</div>
                </div>
              </Pulsable>
            ))}
          </div>
        </div>

        <div>
          <Input label={t('epicgantt.lag_dias_de_retraso_adicional')} id={`${idCampo}-3`} type="number" value={form.lag_days} min={0} onChange={e => set('lag_days')(+e.target.value)} />{msg('lag_days')}
        </div>

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pagina_egantt.cancelar')}</Button>
          <Button onClick={() => mutate()} disabled={isPending || !form.epic_id || !form.depends_on_id} loading={isPending}>
            {dep ? t('common.save') : isPending ? t('pagina_egantt.creando') : t('pagina_egantt.crear_dependencia')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function EpicGanttPage(): JSX.Element {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [project,  setProject]  = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editando, setEditando] = useState<EpicDependency | null>(null)
  // 15-12-2026: lo que la API reserva no se ofrece (antes el botón salía para todos y acababa en 403).
  const dirige = useAuth().puede('proyectos.dirigir')

  // 23-11-2026 (04 A8 / M6): lista compartida de proyectos y sin `.catch` tragados; si falla el roadmap o las
  // dependencias se pinta el estado de error en vez de un Gantt vacío que parece correcto.
  const { data: projects = [] } = useListaDeProyectos()
  const { data: roadmap, isLoading: lRoadmap, error: errorRoadmap, refetch: refetchRoadmap } = useQuery({
    queryKey: ['epic-gantt', project],
    queryFn: () => epicsApi.roadmap(project).then(r => r.data),
    enabled: !!project,
  })
  const { data: epicDeps = [], isLoading: lDeps, error: errorDeps, refetch: refetchDeps } = useQuery({
    queryKey: ['epic-deps', project],
    queryFn: () => epicDependenciesApi.get(project).then(r => r.data),
    enabled: !!project,
  })
  const errorDeCarga = errorRoadmap ?? errorDeps ?? null

  const { mutate: deleteDep } = useMutation({
    mutationFn: (id: string | number) => epicDependenciesApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['epic-deps', project] }); qc.invalidateQueries({ queryKey: ['epic-gantt', project] }) },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const epics = roadmap?.epics || []
  const isLoading = lRoadmap || lDeps

  return (
    <PageShell>
      <PageHeader icon={<BarChart2 />} title={t('nav.epic_gantt')} subtitle={t('epics.subtitle')}
        actions={dirige && project && epics.length > 0 ? (
          <Button icon={<Plus />} onClick={() => setShowForm(true)}>{t('pagina_egantt.dependencia')}</Button>
        ) : undefined} showListExport={false} />

      <SelectorDeContexto>
        <Select label={t('pagina_egantt.proyecto')} placeholder={false} id={`${idCampo}-1`} value={project} onChange={e => setProject(e.target.value)}>
          <option value="">{t('epicgantt.selecciona_un_proyecto')}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
      </SelectorDeContexto>

      {!project && <EmptyState icon={<FolderKanban />} title={t('epicgantt.selecciona_un_proyecto_2')} description={t('pagina_egantt.elige_un_proyecto_para_ver_el')} />}
      {project && isLoading && <Spinner />}

      {project && errorDeCarga && <EstadoDeError error={errorDeCarga} onReintentar={() => { void refetchRoadmap(); void refetchDeps() }} />}

      {project && !isLoading && !errorDeCarga && epics.length === 0 && (
        <EmptyState icon={<Target />} title={t('epicgantt.sin_epicas')}
          description={<>{t('epicgantt.crea_epicas_con_fechas_en_la_seccion')} <strong>{t('epicgantt.epicas')}</strong> {t('epicgantt.para_verlas_en_el_gantt_con_dependencias')}</>} />
      )}

      {project && !isLoading && epics.length > 0 && (
        <div>
          {/* Gantt visual */}
          <div className="ds-card epic-gantt-page-bloque">
            <div className="egantt-titulo-seccion">
              {t('epicgantt.roadmap_con_dependencias')} {projects.find(p => p.id === project)?.name}
            </div>
            <GanttWithDeps epics={epics} deps={epicDeps} />
          </div>

          {/* Lista de dependencias */}
          <div className="ds-card epic-gantt-page-bloque-separado">
            <div className="u-row-between-mb16">
              <div className="u-md-600">
                {t('pagina_egantt.dependencias')}{epicDeps.length})
              </div>
            </div>
            {epicDeps.length === 0 ? (
              <EmptyState icon={<GitMerge />} title={t('epicgantt.sin_dependencias_entre_epicas_las_dependencias_aparecen')}
                action={dirige ? <Button icon={<Plus />} onClick={() => setShowForm(true)}>{t('pagina_egantt.dependencia')}</Button> : undefined} />
            ) : (
              <div className="u-stack-8">
                {epicDeps.map(dep => {
                  const dt = DEP_TYPES.find(d => d.value === dep.dep_type)
                  return (
                    <div key={dep.id} className="ds-card ds-card--compacto egantt-tarjeta-dependencia">
                      <span className="egantt-etiqueta-tipo epic-gantt-page-etiqueta-dinamica" style={{ '--epic-gantt-page-background': alpha(dt?.color, '30'), '--epic-gantt-page-color': dt?.color } as CSSProperties}>
                        {dt?.symbol}
                      </span>
                      <div className="u-flex1">
                        <span className="egantt-epica-origen"><EnlaceAFicha tipo="epica" id={dep.depends_on_id} nombre={dep.depends_on_title} /></span>
                        <span className="egantt-flecha-dependencia" aria-hidden><ArrowRight size={12} /></span>
                        <span className="egantt-epica-destino"><EnlaceAFicha tipo="epica" id={dep.epic_id} nombre={dep.epic_title} /></span>
                        <span className="egantt-tipo-dependencia">{dt && t(dt.label)}</span>
                        {dep.lag_days > 0 && <span className="egantt-retraso">+{dep.lag_days}d</span>}
                      </div>
                      {dirige && <IconButton variante="caja" ariaLabel={t('epicgantt.editar_dependencia')} onClick={() => setEditando(dep)}><Pencil aria-hidden /></IconButton>}
                      {dirige && <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_egantt.eliminar_dependencia')}
                        onClick={() => { openConfirmGlobal({ message: t('pagina_egantt.eliminar_dependencia'), onConfirm: () => deleteDep(dep.id), danger: true }) }}><Trash2 aria-hidden /></IconButton>}
                    </div>
                  )
                })}
              </div>
            )}

            {/* Leyenda tipos */}
            <div className="ds-card ds-card--compacto egantt-tarjeta-formulario">
              {DEP_TYPES.map(dt => (
                <div key={dt.value} className="egantt-fila-opcion">
                  <span className="egantt-etiqueta-tipo-pequena epic-gantt-page-etiqueta-dinamica" style={{ '--epic-gantt-page-background': alpha(dt.color, '30'), '--epic-gantt-page-color': dt.color } as CSSProperties}>{dt.symbol}</span>
                  <span className="u-text2">{t(dt.label)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {(showForm || editando) && (
        <EpicDepForm projectId={project} epics={epics} dep={editando}
          onClose={() => { setShowForm(false); setEditando(null) }} />
      )}
    </PageShell>
  )
}
