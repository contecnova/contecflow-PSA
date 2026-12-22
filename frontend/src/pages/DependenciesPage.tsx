import { CSSProperties, useState, useMemo, useId } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { tasksApi, taskDependenciesApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { DependenciaDeTarea } from '../services/api/tipos-proyectos'
import { Button, Spinner, EmptyState, Modal, KpiCard, IconButton, Tabs, Pulsable, Select, TablaSimple, useErroresDeCampo, Input, EstadoDeError, SelectorDeContexto, PieDeModal } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { ArrowLeft, ArrowRight, Check, FolderKanban, GitMerge, List, Network, Pencil, Plus, Trash2 } from 'lucide-react'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { etiquetaCodigo } from '../i18n/etiquetaCodigo'
import { useAppT } from '../i18n/AppLangContext'
import { alpha } from '../constants/theme'
import { FULL_LIST_SIZE } from '../constants/pagination'
import './DependenciesPage.css'

// Los tipos del Gantt y el autoplanificador (revisión 2026-11): antes ofrecía tipos de Jira que no se podían guardar.
type DependencyType = DependenciaDeTarea['dependency_type']
const DE_ORDEN = new Set(['FS', 'SS', 'FF', 'SF'])
type TaskStatus = 'todo' | 'in_progress' | 'done' | 'blocked' | 'in_review' | string

type TaskItem = {
  id: string | number
  code?: string
  title?: string
  status?: TaskStatus
}

/** task_service.list_task_dependencies (sin nota: la tabla `task_dependencies` no la tiene). */
type DependencyItem = DependenciaDeTarea

type EdgeItem = DependencyItem & {
  from_task_id: string | number
  to_task_id: string | number
  dep_type: DependencyType
  from_task_title: string | number
  from_task_status?: TaskStatus
  to_task_title: string | number
  to_task_status?: TaskStatus
}

type DepFormState = {
  predecessor_id: string
  successor_id: string
  dependency_type: DependencyType
  lag_days: number
}


const DEP_TYPES: Array<{ value: DependencyType; label: string; color: string; desc: string }> = [
  { value:'FS', label: 'pagina_deps.bloquea_fin_inicio', color:'var(--danger)', desc: 'pagina_deps.la_siguiente_no_empieza_hasta_que' },
  { value:'SS', label: 'pagina_deps.inicio_inicio',        color:'var(--warning)', desc: 'pagina_deps.la_siguiente_empieza_cuando_empieza_la' },
  { value:'FF', label: 'pagina_deps.fin_fin',              color:'var(--warning)', desc: 'pagina_deps.la_siguiente_acaba_cuando_acaba_la' },
  { value:'SF', label: 'pagina_deps.inicio_fin',           color:'var(--warning)', desc: 'pagina_deps.la_siguiente_acaba_cuando_empieza_la' },
];

const STATUS_COLOR: Record<string, string> = {todo:'var(--text-2)',in_progress:'var(--accent)',done:'var(--success)',blocked:'var(--danger)',in_review:'var(--warning)'}

/** Alta y corrección. Las tareas de una dependencia no cambian: con otras tareas es otra dependencia. */
function DepForm({ projectId, tasks, dep, onClose }: { projectId: string; tasks: TaskItem[]; dep?: DependencyItem | null; onClose: () => void }) {
  const nombre = (tk?: TaskItem) => [tk?.code, tk?.title].filter(Boolean).join(' — ')
  const idCampo = useId()
  const t = useAppT();
  const qc = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState<DepFormState>({ predecessor_id: dep?.predecessor_id ?? '', successor_id: dep?.successor_id ?? '', dependency_type: dep?.dependency_type ?? 'FS', lag_days: dep?.lag_days ?? 0 });
  const set = <K extends keyof DepFormState>(k: K) => (v: DepFormState[K]) => setForm(f => ({...f, [k]: v}));
  const selType = DEP_TYPES.find(d => d.value === form.dependency_type);

  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => {
      const { dependency_type, lag_days } = form
      return (dep ? taskDependenciesApi.update(dep.id, { dependency_type, lag_days }) : taskDependenciesApi.create(form)).then(r => r.data)
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['task-deps', projectId] }); onClose(); },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('dependencies.error_create'))) },
  });

  return (
    <Modal open onClose={onClose} title={t(dep ? 'dependencies.editar_dependencia' : 'dependencies.nueva_dependencia')}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          <Select error={campos.de('predecessor_id')} label={t('dependencies.from_task')} placeholder={false} id={`${idCampo}-1`} disabled={!!dep} value={form.predecessor_id} onChange={e => set('predecessor_id')(e.target.value)}>
            <option value="">{t('dependencies.select')}</option>
            {tasks.map(tk => <option key={tk.id} value={String(tk.id)}>{nombre(tk)}</option>)}
          </Select>
          <Select error={campos.de('successor_id')} label={t('dependencies.to_task')} placeholder={false} id={`${idCampo}-2`} disabled={!!dep} value={form.successor_id} onChange={e => set('successor_id')(e.target.value)}>
            <option value="">{t('dependencies.select')}</option>
            {tasks.filter(tk => String(tk.id) !== form.predecessor_id).map(tk => (
              <option key={tk.id} value={String(tk.id)}>{nombre(tk)}</option>))}
          </Select>
        </div>

        <div>
          <label className="dependencies-page-etiqueta-campo">{t('dependencies.tipo_de_dependencia')}</label>
          <div className="u-stack-6">
            {DEP_TYPES.map(dt => (
              <Pulsable type="button" key={dt.value} aria-pressed={form.dependency_type===dt.value} onClick={() => set('dependency_type')(dt.value)}
                className="deps-btn dependencies-page-boton-redondeado dependencies-page-boton-dinamico" style={{ '--dependencies-page-border': `1px solid ${form.dependency_type===dt.value ? alpha(dt.color, '50') : 'var(--surface-4)'}`, '--dependencies-page-background': form.dependency_type===dt.value ? alpha(dt.color, '15') : 'transparent' } as CSSProperties}>
                <div className="deps-box dependencies-page-fondo-dinamico" style={{ '--dependencies-page-background': dt.color } as CSSProperties} />
                <div className="u-flex1">
                  <div className={`deps-opcion-tipo ${form.dependency_type===dt.value ? 'dependencies-page-texto-fuerte' : 'dependencies-page-texto-normal'} dependencies-page-valor-coloreado`} style={{ '--dependencies-page-color': form.dependency_type===dt.value?dt.color:'var(--text-1)' } as CSSProperties}>{t(dt.label)}</div>
                  <div className="u-text2-xs">{t(dt.desc)}</div>
                </div>
                {form.dependency_type===dt.value && <span className="dependencies-page-icono-coloreado" style={{ '--dependen-v4': dt.color } as CSSProperties}><Check size={16} aria-hidden /></span>}
              </Pulsable>
            ))}
          </div>
        </div>

        <div className="ui-rejilla-campos">
          <Input error={campos.de('lag_days')} hint={t('dependencies.dias_extra_tras_cumplir_la_condicion')} label={t('dependencies.dias_de_lag_retraso')} id={`${idCampo}-3`} type="number" value={form.lag_days} min={0} onChange={e => set('lag_days')(+e.target.value)} />
        </div>

        {form.predecessor_id && form.successor_id && (
          <div className="ds-card ds-card--compacto deps-card">
            <span className="u-600 dependencies-page-valor-coloreado" style={{ '--dependencies-page-color': selType?.color } as CSSProperties}>
              &quot;{nombre(tasks.find(task=>String(task.id)===form.predecessor_id))}&quot;
            </span>
            <span className="u-text2"> {selType && t(selType.label).toLowerCase()} </span>
            <span className="deps-label">
              &quot;{nombre(tasks.find(task=>String(task.id)===form.successor_id))}&quot;
            </span>
            {form.lag_days > 0 && <span className="u-text2"> + {form.lag_days}d</span>}
          </div>
        )}

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => mutate()} disabled={isPending || !form.predecessor_id || !form.successor_id} loading={isPending}>
            {dep ? t('common.save') : isPending ? t('pagina_deps.creando') : t('pagina_deps.crear_dependencia')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function GanttDepsView({ nodes, edges }: { nodes: TaskItem[]; edges: EdgeItem[] }) {
  const t = useAppT()
  if (!nodes.length) return <EmptyState icon={<GitMerge />} title={t('dependencies.sin_tareas')} description={t('pagina_deps.este_proyecto_no_tiene_tareas_para')} />
  if (!edges.length) return (
    <EmptyState icon={<GitMerge />} title={t('dependencies.sin_dependencias_2')} description={t('dependencies.sin_dependencias_definidas_crea_dependencias_entre_tareas')} />
  )

  const nodeMap: Record<string, TaskItem> = Object.fromEntries(nodes.map(n => [String(n.id), n]))
  const _blockedIds = new Set(edges.map(e => e.to_task_id))
  const _blockingIds = new Set(edges.map(e => e.from_task_id))

  return (
    <div className="u-scroll-x">
      <div className="deps-hoja-ancho-minimo">
        {/* Cabecera */}
        <div className="deps-grid">
          <div>{t('pagina_deps.tarea')}</div><div>{t('pagina_deps.estado')}</div><div>{t('pagina_deps.dependencias')}</div><div>{t('pagina_deps.tipo')}</div>
        </div>
        {nodes.map(node => {
          const outEdges = edges.filter(e => e.from_task_id === node.id)
          const inEdges  = edges.filter(e => e.to_task_id   === node.id)
          const isBlocking = outEdges.length > 0
          const isBlocked  = inEdges.filter(e => DE_ORDEN.has(String(e.dep_type))).length > 0
          const sc = STATUS_COLOR[node.status ?? ''] || 'var(--text-2)'
          return (
            <div key={node.id} className={`deps-fila-nodo ${isBlocked ? 'dependencies-page-fila-bloqueada' : 'dependencies-page-fila-normal'}`}>
              <div className="deps-texto-truncado">
                <EnlaceAFicha tipo="tarea" id={String(node.id)} codigo={node.code} nombre={node.title} />
              </div>
              <div>
                <span className="deps-etiqueta-tipo dependencies-page-etiqueta-dinamica" style={{ '--dependencies-page-background': alpha(sc, '20'), '--dependencies-page-color': sc } as CSSProperties}>{etiquetaCodigo(t, 'estado', node.status)}</span>
              </div>
              <div className="deps-stack">
                {outEdges.map(e => {
                  const dt = DEP_TYPES.find(d => d.value === e.dep_type)
                  const target = nodeMap[String(e.to_task_id)]
                  return (
                    <div key={e.id} className="deps-fila-dependencia">
                      <span className="u-600 dependencies-page-valor-coloreado deps-flecha" style={{ '--dependencies-page-color': dt?.color || 'var(--text-2)' } as CSSProperties}><ArrowRight size={12} aria-hidden /></span>
                      <span className="deps-nombre-nodo">
                        <EnlaceAFicha tipo="tarea" id={e.successor_id} codigo={target?.code} nombre={target?.title ?? t('legible.tarea_no_disponible')} />
                      </span>
                      {(e.lag_days ?? 0) > 0 && <span className="u-text3">+{e.lag_days}d</span>}
                    </div>
                  )
                })}
                {inEdges.map(e => {
                  const dt = DEP_TYPES.find(d => d.value === e.dep_type)
                  const source = nodeMap[String(e.from_task_id)]
                  return (
                    <div key={e.id} className="deps-fila-dependencia-alt">
                      <span className="dependencies-page-texto-coloreado deps-flecha" style={{ '--dependen-v8': dt?.color || 'var(--text-2)' } as CSSProperties}><ArrowLeft size={12} aria-hidden /></span>
                      <span className="deps-texto-secundario-truncado">
                        <EnlaceAFicha tipo="tarea" id={e.predecessor_id} codigo={source?.code} nombre={source?.title ?? t('legible.tarea_no_disponible')} />
                      </span>
                    </div>
                  )
                })}
                {outEdges.length===0 && inEdges.length===0 && (
                  <span className="deps-aviso-sin-dependencias">{t('dependencies.sin_dependencias')}</span>
                )}
              </div>
              <div className="u-text2-2xs">
                {isBlocking && <div className="u-danger">{t('pagina_deps.bloquea')}</div>}
                {isBlocked  && <div className="u-warning">{t('pagina_deps.bloqueada')}</div>}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function DependenciesPage(): JSX.Element {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [project, setProject] = useState('')
  const [view,    setView]    = useState<'list' | 'visual'>('list')
  const [showForm,setShowForm]= useState(false)
  const [editando, setEditando] = useState<DependencyItem | null>(null)
  // 15-12-2026: lo que la API reserva no se ofrece (antes el botón salía para todos y acababa en 403).
  const dirige = useAuth().puede('tareas.dirigir')

  // 23-11-2026 (04 A8 / M6): lista compartida de proyectos y sin `.catch` tragados; si fallan las
  // dependencias o las tareas se pinta el estado de error en vez de un mapa vacío que parece correcto.
  const { data: projects = [] } = useListaDeProyectos()
  // Usar siempre el endpoint correcto y nunca llamar sin projectId
  const { data: tasks = [], error: errorTareas, refetch: refetchTareas } = useQuery<TaskItem[]>({
    queryKey: ['tasks-list', project],
    queryFn: () => project
      ? tasksApi.list({ project_id: project, limit: FULL_LIST_SIZE })
          .then(r => Array.isArray(r.data) ? r.data : [])
      : Promise.resolve([]),
    enabled: !!project,
  })

  const { data: deps = [], isLoading, error: errorDeps, refetch: refetchDeps } = useQuery({
    queryKey: ['task-deps', project],
    queryFn: () => project
      ? taskDependenciesApi.getByProject(project).then(r => r.data)
      : Promise.resolve<DependencyItem[]>([]),
    enabled: !!project,
  })
  const errorDeCarga = errorDeps ?? errorTareas ?? null

  const { mutate: deleteEdge } = useMutation({
    mutationFn: (id: string | number) => taskDependenciesApi.delete(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['task-deps', project] }),
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const taskMap = useMemo<Record<string, TaskItem>>(() => Object.fromEntries(tasks.map(task => [String(task.id), task])), [tasks])

  // Enrich flat deps with task titles/statuses using legacy field names for UI compatibility
  const edges = useMemo<EdgeItem[]>(() => deps.map(d => ({
    ...d,
    from_task_id: d.predecessor_id,
    to_task_id: d.successor_id,
    dep_type: d.dependency_type,
    from_task_title: taskMap[String(d.predecessor_id)]?.title ?? t('legible.tarea_no_disponible'),
    from_task_status: taskMap[String(d.predecessor_id)]?.status,
    to_task_title: taskMap[String(d.successor_id)]?.title ?? t('legible.tarea_no_disponible'),
    to_task_status: taskMap[String(d.successor_id)]?.status,
  })), [deps, taskMap, t])

  const nodes = tasks
  const blocked = edges.filter(e => DE_ORDEN.has(String(e.dep_type)))

  return (
    <PageShell>
      <PageHeader icon={<GitMerge />} title={t('nav.dependencies')} subtitle={t('dependencies.subtitle')}
        actions={dirige && project ? (
          <Button icon={<Plus />} onClick={() => setShowForm(true)}>{t('dependencies.nueva_dependencia')}</Button>
        ) : undefined} />

      <SelectorDeContexto>
        <Select label={t('pagina_deps.proyecto')} placeholder={false} id={`${idCampo}-1`} value={project} onChange={e => setProject(e.target.value)}>
          <option value="">{t('dependencies.selecciona_un_proyecto')}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
        </Select>
      </SelectorDeContexto>

      {project && (
        <Tabs
          items={[
            { id: 'list', label: t('pagina_deps.lista'), icon: <List size={14} /> },
            { id: 'visual', label: t('pagina_deps.mapa_visual'), icon: <Network size={14} /> },
          ]}
          active={view}
          onChange={(id) => setView(id as 'list' | 'visual')}
          className="deps-tabs"
        />
      )}

      {!project && <EmptyState icon={<FolderKanban />} title={t('dependencies.selecciona_un_proyecto_2')} description={t('pagina_deps.elige_un_proyecto_para_ver_o')} />}
      {project && isLoading && <Spinner />}

      {project && errorDeCarga && <EstadoDeError error={errorDeCarga} onReintentar={() => { void refetchDeps(); void refetchTareas() }} />}

      {project && !isLoading && !errorDeCarga && (
        <>
          {/* KPIs */}
          {edges.length > 0 && (
            <div className="ds-grid-stats deps-kpis">
              <KpiCard label={t('pagina_deps.total_deps')} value={edges.length} />
              <KpiCard label={t('pagina_deps.bloqueos')} value={blocked.length} danger={blocked.length > 0} />
              <KpiCard label={t('pagina_deps.tareas_bloqueadas')} value={new Set(blocked.map(e=>e.to_task_id)).size} warning={blocked.length > 0} />
              <KpiCard label={t('pagina_deps.tareas_bloqueantes')} value={new Set(blocked.map(e=>e.from_task_id)).size} />
            </div>
          )}

          {view === 'visual' && <div className="ds-card dependencies-page-bloque"><GanttDepsView nodes={nodes} edges={edges} /></div>}

          {view === 'list' && edges.length === 0 && (
            <EmptyState icon={<GitMerge />} title={t('dependencies.sin_dependencias_2')}
              description={t('dependencies.define_que_tareas_bloquean_a_otras_para')}
              action={dirige ? <Button icon={<Plus />} onClick={() => setShowForm(true)}>{t('dependencies.nueva_dependencia')}</Button> : undefined} />
          )}
          {view === 'list' && edges.length > 0 && (
            <div className="ds-card dependencies-page-bloque">
              {(
                <TablaSimple claseTabla="deps-table">
                  <thead>
                    <tr className="u-border-b">
                      {[t('pagina_deps.tarea_a'),t('pagina_deps.tipo'),t('pagina_deps.tarea_b'),t('pagina_deps.lag'),''].map((h, i) => (
                        <th key={i} className="deps-th">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {edges.map((e, i) => {
                      const dt = DEP_TYPES.find(d => d.value === e.dep_type)
                      return (
                        <tr key={e.id} className={`u-border-b ${i%2===0 ? 'dependencies-page-fila-normal' : 'dependencies-page-fila-alterna'}`}>
                          <td className="deps-td">
                            <div className="deps-texto-truncado-fila">
                              <EnlaceAFicha tipo="tarea" id={e.predecessor_id} codigo={taskMap[e.predecessor_id]?.code} nombre={String(e.from_task_title)} />
                            </div>
                            <div className="u-xs dependencies-page-valor-coloreado" style={{ '--dependencies-page-color': STATUS_COLOR[e.from_task_status ?? '']||'var(--text-2)' } as CSSProperties}>
                              {etiquetaCodigo(t, 'estado', e.from_task_status)}
                            </div>
                          </td>
                          <td>
                            <span className="deps-etiqueta-estado dependencies-page-etiqueta-dinamica" style={{ '--dependencies-page-background': alpha((dt?.color||'var(--text-2)'), '20'), '--dependencies-page-color': dt?.color||'var(--text-2)' } as CSSProperties}>
                              {dt && t(dt.label)}
                            </span>
                          </td>
                          <td className="deps-td">
                            <div className="deps-texto-truncado-fila">
                              <EnlaceAFicha tipo="tarea" id={e.successor_id} codigo={taskMap[e.successor_id]?.code} nombre={String(e.to_task_title)} />
                            </div>
                            <div className="u-xs dependencies-page-valor-coloreado" style={{ '--dependencies-page-color': STATUS_COLOR[e.to_task_status ?? '']||'var(--text-2)' } as CSSProperties}>
                              {etiquetaCodigo(t, 'estado', e.to_task_status)}
                            </div>
                          </td>
                          <td className="deps-celda">
                            {(e.lag_days ?? 0) > 0 ? t('pagina_deps.d', { lag_days: e.lag_days }) : '—'}
                          </td>
                          <td>
                            {dirige && <IconButton variante="caja" ariaLabel={t('dependencies.editar_dependencia')} onClick={() => setEditando(e)}><Pencil aria-hidden /></IconButton>}
                            {dirige && <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_deps.eliminar_esta_dependencia')}
                              onClick={() => { openConfirmGlobal({ message: t('pagina_deps.eliminar_esta_dependencia'), onConfirm: () => deleteEdge(e.id), danger: true }) }}>
                              <Trash2 aria-hidden />
                            </IconButton>}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </TablaSimple>
              )}
            </div>
          )}
        </>
      )}

      {showForm && (
        <DepForm projectId={project} tasks={tasks}
          onClose={() => setShowForm(false)} />
      )}
      {editando && <DepForm projectId={project} tasks={tasks} dep={editando} onClose={() => setEditando(null)} />}
    </PageShell>
  )
}
