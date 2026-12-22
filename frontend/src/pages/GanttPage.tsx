/**
 * GanttPage — delegated to GanttChart v2 component.
 * Keeps all data-fetching / mutate / project-filter logic;
 * drops the old 26px-column custom grid.
 */
import { useState, useCallback, useMemo } from 'react'
import { useToast } from '../context/ToastContext'
import { extractErr } from '../utils/helpers'
import { useListaDeProyectos } from '../hooks/useListas'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { taskDependenciesApi, aiCopilotApi, planificacionApi, type NodoDelPlan } from '../services/api'
import type { SugerenciaDelGantt, SugerenciasDelGantt } from '../services/api/tipos-analitica'
import type { CambioDeFechas, DependenciaDeTarea } from '../services/api/tipos-proyectos'
import { BarChart2, CalendarDays, CalendarCheck } from 'lucide-react'
import { Button, EmptyState, Tabs, Page, Buscador, FilterSelect, Cargando, Segmentado } from '../components/ui'
import PanelDelPlan from '../components/planificador/PanelDelPlan'
import PanelDeLineasBase from '../components/planificador/PanelDeLineasBase'
import EditorDeDependencias from '../components/planificador/EditorDeDependencias'
import PanelDeNivelacion from '../components/planificador/PanelDeNivelacion'
import { useInvalidate } from '../hooks/useInvalidate'
import { useAppT } from '../i18n/AppLangContext'
import GanttChart from '../components/GanttChart'
import { useAuth } from '../context/AuthContext'
import SmartScheduleModal from '../components/SmartScheduleModal'
import ModalAutoPlanificar from '../components/planificador/ModalAutoPlanificar'
import { STALE_DEFAULT_MS, STALE_NEAR_LIVE_MS, STALE_SHORT_MS } from '../constants/timings'
import './GanttPage.css'

/** Con «Todos los proyectos», tope de proyectos que se auto-planifican a la vez. */
const MAX_PLANES = 30
/** 15-12-2026: con «Todos los proyectos», ventana de fechas (vencimiento) alrededor de hoy: meses hacia atrás y
 *  opciones hacia delante. Con años de historia, sin ventana el Gantt pintaba 2017. */
const VENTANA_MESES_ATRAS = 1
const VENTANAS_MESES = [3, 6, 12] as const
const VENTANA_POR_DEFECTO = '6'
const isoLocal = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

interface DateOverride {
  start_date?: string
  due_date?: string
}

type AiSuggestion = SugerenciaDelGantt

/** Rev. 173: `projectId` fijo cuando el Gantt va dentro de la ficha del proyecto
 *  (sin selector de proyecto ni cabecera de página). */
export default function GanttPage({ projectId: proyectoFijo }: { projectId?: string } = {}): JSX.Element {
  const traducir = useAppT()
  const t            = useAppT()
  const toast         = useToast()
  const _qc           = useQueryClient()
  const { invalidate } = useInvalidate()

  // `?project=` desde la ficha del proyecto (revisión 2026-11: se ignoraba).
  const [projectIdElegido, setProjectId] = useState(() => new URLSearchParams(window.location.search).get('project') || '')
  const projectId = proyectoFijo ?? projectIdElegido
  const [panel, setPanel] = useState('plan')
  const [filter, setFilter]       = useState('')
  const [showBaseline, setShowBaseline] = useState(false)
  const [smartScheduleOpen, setSmartScheduleOpen] = useState(false)
  const [autoPlanOpen, setAutoPlanOpen] = useState(false)
  // Mover fechas y crear dependencias exige admin o pm en el servidor: para el
  // resto el Gantt es de consulta (revisión 2026-11; antes arrastraban y les daba 403).
  const puedeEditar = useAuth().puede('proyectos.gestionar')

  // ── data ────────────────────────────────────────────────────────────────────
  // 23-11-2026 (04 A8): lista compartida de proyectos.
  const { data: projects = [] } = useListaDeProyectos()

  // 15-12-2026: sin proyecto, solo las tareas que vencen en una ventana alrededor de hoy (antes las 300 primeras
  // de cualquier fecha, y el plan de cada proyecto que salía).
  const [meses, setMeses] = useState(VENTANA_POR_DEFECTO)
  const ventana = useMemo(() => {
    if (projectId) return null
    const hoy = new Date()
    return {
      due_date_from: isoLocal(new Date(hoy.getFullYear(), hoy.getMonth() - VENTANA_MESES_ATRAS, hoy.getDate())),
      due_date_to: isoLocal(new Date(hoy.getFullYear(), hoy.getMonth() + Number(meses), hoy.getDate())),
    }
  }, [projectId, meses])
  const { data: respuesta, isLoading } = useQuery({
    queryKey: ['gantt-tasks', projectId, ventana],
    // 16-12-2026: una petición con lo que se pinta (antes, /tasks página a página y el plan de cada proyecto).
    queryFn:  () => planificacionApi.gantt(projectId ? { project_id: projectId } : { ...ventana }),
    staleTime: STALE_NEAR_LIVE_MS,
  })
  const rawTasks = useMemo(() => respuesta?.items ?? [], [respuesta])
  const recortado = !!respuesta && respuesta.total > respuesta.items.length

  const { data: todasLasDependencias = [] } = useQuery({
    queryKey: ['task-deps', projectId],
    queryFn: () =>
      projectId
        ? taskDependenciesApi.getByProject(projectId).then(r => r.data) // 23-11-2026: sin `.catch` que pintaba un Gantt sin flechas como si no hubiera dependencias
        : Promise.resolve<DependenciaDeTarea[]>([]),
    staleTime: STALE_SHORT_MS,
  })
  // Rev. 173: los vínculos informativos (relacionada, duplicada…) no son flechas del Gantt.
  const dependencies = useMemo(
    () => todasLasDependencias.filter(d => (d.link_type ?? 'schedule') === 'schedule'),
    [todasLasDependencias],
  )

  // Item #47: sugerencias IA (overdue/stalled) por proyecto. Solo cargamos
  // cuando hay project_id seleccionado — sin él la heurística no puede
  // contextualizar y el endpoint requiere proyecto específico.
  const { data: aiSuggestionsResp } = useQuery<Pick<SugerenciasDelGantt, 'suggestions'>>({
    queryKey: ['ai-gantt-suggestions', projectId],
    queryFn: () =>
      projectId
        ? aiCopilotApi.ganttSuggestions(projectId)
            .then(r => r.data)
            .catch(() => ({ suggestions: [] })) // accesorio: las sugerencias de la IA son una ayuda; el Gantt funciona sin ellas
        : Promise.resolve({ suggestions: [] }),
    enabled: !!projectId,
    staleTime: STALE_DEFAULT_MS,
  })

  // Map task_id → suggestion para lookup O(1) en GanttChart.
  const aiSuggestionsByTask = useMemo(() => {
    const out: Record<string, AiSuggestion> = {}
    for (const s of (aiSuggestionsResp?.suggestions || [])) {
      if (s?.task_id) out[String(s.task_id)] = s
    }
    return out
  }, [aiSuggestionsResp])

  // 16-11-2026: plan del motor (camino crítico) del proyecto elegido. Las tareas sin fechas se pintan con las
  // tempranas como «planificadas (sin fijar)». Con todos los proyectos, la ruta crítica y la holgura son las del
  // último cálculo guardado, que ya vienen con las tareas.
  const idsDeProyecto = useMemo(() => projectId
    ? [projectId]
    : [...new Set(rawTasks.map(t => t.project_id).filter(Boolean))].slice(0, MAX_PLANES),
  [projectId, rawTasks])
  const { data: plan } = useQuery({
    queryKey: ['plan', projectId],
    queryFn: () => planificacionApi.plan(projectId),
    enabled: !!projectId,
    staleTime: STALE_SHORT_MS,
    retry: false,
  })
  const nodosPorTarea = useMemo(() => {
    const out: Record<string, NodoDelPlan> = {}
    for (const n of plan?.nodes ?? []) out[n.id] = n
    return out
  }, [plan])

  // Optimistic local overrides for in-flight drags
  const [localDates, setLocalDates] = useState<Record<string, DateOverride>>({})

  const tasks = useMemo(() => {
    const filtered = filter
      ? rawTasks.filter((t) => String(t.title || '').toLowerCase().includes(filter.toLowerCase()))
      : rawTasks
    return filtered.map(t => {
      const inicio = localDates[t.id]?.start_date ?? t.start_date ?? undefined
      const fin = localDates[t.id]?.due_date ?? t.due_date ?? undefined
      const nodo = nodosPorTarea[t.id]
      const planCompleto = !!nodo && !nodo.in_cycle
      // Sin alguna de las dos fechas: las del plan (sin fijar) si el motor las tiene.
      const usarPlan = (!inicio || !fin) && planCompleto && !!nodo.early_start && !!nodo.early_finish
      return {
        ...t,
        assignee_name: t.assignee_name ?? undefined,
        story_points: t.story_points ?? undefined,
        baseline_start: t.baseline_start ?? undefined,
        baseline_end: t.baseline_end ?? undefined,
        start_date: usarPlan ? nodo.early_start : (inicio ?? t.created_at?.slice(0, 10)),
        due_date: usarPlan ? nodo.early_finish : fin,
        is_planned: usarPlan,
        is_critical: nodo ? nodo.is_critical : t.is_critical,
        total_float_days: nodo ? nodo.total_float : t.total_float_days,
      }
    })
  }, [rawTasks, localDates, filter, nodosPorTarea])
  // Con todos los proyectos, una fila de cabecera por proyecto que pliega sus tareas (vienen ordenadas por proyecto).
  const filas = useMemo(() => {
    if (projectId) return tasks
    const proyectoPorId = new Map(projects.map(p => [String(p.id), p]))
    const out: Array<(typeof tasks)[number] | { id: string; title: string; is_group: true; ficha?: { tipo: 'proyecto'; id: string } }> = []
    let actual = ''
    for (const tarea of tasks) {
      const grupo = `proyecto-${tarea.project_id}`
      if (grupo !== actual) {
        actual = grupo
        const p = proyectoPorId.get(tarea.project_id)
        out.push({ id: grupo, title: p ? `${p.code} — ${p.name}` : '', is_group: true, ficha: p && { tipo: 'proyecto', id: p.id } })
      }
      out.push({ ...tarea, group_id: grupo } as (typeof tasks)[number])
    }
    return out
  }, [tasks, projects, projectId])
  // GanttChart pinta filas genéricas (con índice): la copia deja pasar el proyecto tal cual.
  const filasDeProyecto = useMemo(() => projects.map(p => ({ ...p })), [projects])

  // ── mutations ───────────────────────────────────────────────────────────────
  const { mutate: saveDates } = useMutation({
    mutationFn: (updates: CambioDeFechas[]) => taskDependenciesApi.bulkDates(updates),
    onSuccess:  () => { invalidate('tasks'); invalidate('gantt-tasks'); invalidate('plan'); setLocalDates({}); toast.success(t('gantt.dates_saved')) },
    onError:    (e: unknown) => {
      setLocalDates({})
      toast.error(extractErr(e, t('gantt.error_save')))
    },
  })

  const { mutate: createDep } = useMutation({
    mutationFn: (dep: { predecessor_id: string | number; successor_id: string | number; dependency_type?: string; lag_days?: number }) => taskDependenciesApi.create({
      predecessor_id: dep.predecessor_id,
      successor_id: dep.successor_id,
      dependency_type: dep.dependency_type || 'FS',
      lag_days: dep.lag_days || 0,
    }),
    onSuccess:  () => { invalidate('task-deps'); toast.success(t('gantt.dependency_created')) },
    onError:    (e: unknown) => {
      toast.error(extractErr(e, t('gantt.error_create_dependency')))
    },
  })

  // ── handlers ────────────────────────────────────────────────────────────────
  const handleTaskUpdate = useCallback(({ id, start, end }: { id: string; start: string; end: string }) => {
    setLocalDates(prev => ({ ...prev, [id]: { start_date: start, due_date: end } }))
    saveDates([{ id, start_date: start, due_date: end }])
  }, [saveDates])

  const handleDepCreate = useCallback(({ predecessor_id, successor_id }: { predecessor_id: string | number; successor_id: string | number }) => {
    createDep({ predecessor_id, successor_id, dependency_type: 'FS' })
  }, [createDep])

  const hasTasks = tasks.length > 0

  // ── render ───────────────────────────────────────────────────────────────────
  const paneles = [
    { id: 'plan', label: t('planificador.pestana_plan') },
    { id: 'dependencias', label: t('planificador.pestana_dependencias') },
    { id: 'lineas', label: t('planificador.pestana_lineas_base') },
    ...(puedeEditar ? [{ id: 'nivelacion', label: t('planificador.pestana_nivelacion') }] : []),
  ]

  // 16-11-2026 (pasada de diseño): los filtros van en una barra bajo la
  // cabecera (no en ella) y la página usa el contenedor estándar.
  const contenido = (
    <>
      <div className="ds-toolbar">
        <Buscador value={filter} onChange={setFilter} placeholder={t('gantt.filter_ph')} />
        {!proyectoFijo && (
          <FilterSelect
            value={projectId}
            onChange={setProjectId}
            placeholder={t('gantt.all_projects')}
            options={projects.map(p => ({ value: String(p.id), label: `${p.code} — ${p.name}` }))}
          />
        )}
        {!projectId && (
          <Segmentado aria-label={t('gantt.ventana')} valor={meses} onChange={setMeses}
            opciones={VENTANAS_MESES.map(m => ({ valor: String(m), etiqueta: t('gantt.ventana_meses', { n: m }) }))} />
        )}
        <Button size="sm" variant={showBaseline ? 'primary' : 'secondary'} onClick={() => setShowBaseline(b => !b)}>
          {t('gantt.baseline')}
        </Button>
      </div>
      {recortado && (
        <p className="gantt-aviso" role="status">
          {t('gantt.recortado', { n: respuesta?.items.length ?? 0, total: respuesta?.total ?? 0 })}
        </p>
      )}

      {isLoading ? (
        <Cargando />
      ) : !hasTasks ? (
        <EmptyState
          icon={<CalendarDays />}
          title={t('gantt.no_tasks')}
          description={t('gantt.no_tasks_desc')}
        />
      ) : (
        <div className="gantt-zona-desplazable">
          <GanttChart
            abre="tarea"
            tasks={filas}
            projects={filasDeProyecto}
            mode="project"
            onTaskUpdate={puedeEditar ? handleTaskUpdate : undefined}
            onDepCreate={puedeEditar ? handleDepCreate : undefined}
            showBaseline={showBaseline}
            dependencies={dependencies}
            aiSuggestions={aiSuggestionsByTask}
          />
        </div>
      )}
      {projectId && (
        <div>
          <Tabs items={paneles} active={panel} onChange={setPanel} ariaLabel={t('planificador.pestanas_del_plan')} />
          <div className="gantt-panel">
            {panel === 'plan' && <PanelDelPlan projectId={projectId} />}
            {panel === 'dependencias' && <EditorDeDependencias projectId={projectId} />}
            {panel === 'lineas' && <PanelDeLineasBase projectId={projectId} />}
            {panel === 'nivelacion' && puedeEditar && <PanelDeNivelacion projectId={projectId} />}
          </div>
        </div>
      )}
      {autoPlanOpen && (
        <ModalAutoPlanificar
          open={autoPlanOpen}
          onClose={() => setAutoPlanOpen(false)}
          projectIds={idsDeProyecto}
          projects={projects.map(p => ({ id: String(p.id), code: p.code, name: p.name }))}
          onSugerenciasIa={() => { setAutoPlanOpen(false); setSmartScheduleOpen(true) }}
        />
      )}
      <SmartScheduleModal
        open={smartScheduleOpen}
        onClose={() => setSmartScheduleOpen(false)}
        projectId={projectId || null}
        projectName={projects.find(p => p.id === projectId)?.name}
      />
    </>
  )

  if (proyectoFijo) return <div className="gantt-stack">{contenido}</div>

  return (
    <Page
      icon={<BarChart2 size={18} />}
      title={t('nav.gantt')}
      subtitle={t('gantt.subtitle')}
      actions={puedeEditar ? (
        // 16-11-2026: auto-planificar = motor determinista (vista previa → aplicar);
        // la sugerencia por IA queda como opción secundaria dentro de la vista previa.
        <Button icon={<CalendarCheck />} onClick={() => setAutoPlanOpen(true)}
          disabled={idsDeProyecto.length === 0}
          title={traducir('pagina_gantt.auto_planificar_ayuda')}>
          {t('pagina_gantt.auto_planificar')}
        </Button>
      ) : undefined}
    >
      {contenido}
    </Page>
  )
}
