/**
 * Tipos, constantes y utilidades compartidas de la página de tareas.
 * Troceado de TasksPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import type { CSSProperties, ReactNode } from 'react'
import {
  tasksApi,
  type TaskCreatePayload,
  type TaskUpdatePayload,
  type TaskBulkUpdatePayload,
  type TaskListParams,
} from '../../services/api'
import type {
  CampoPersonalizado,
  ConfigDelTablero,
  EstimacionDeEsfuerzo,
  SugerenciaDeAsignacion,
  TipoDeIncidencia,
  ValorDeCampoPersonalizado,
} from '../../services/api/tipos-rendimiento'
import { CalendarRange, GanttChartSquare, Table2, Users } from 'lucide-react'
import { useCatalogo } from '../../hooks/useCatalogo'
import { useAppT } from '../../i18n/AppLangContext'
import type { TaskListItem } from '../../services/api/tasks'
import type { Sprint as SprintDeLaApi } from '../../services/api/tipos'

export type Traductor = ReturnType<typeof useAppT>

/** `UserPublic` (app/schemas/users.py): la persona que el servidor anida en tareas y comentarios. */
type PersonaRef = { id: string; full_name: string; email?: string; avatar_url?: string | null }

/** `TaskCommentOut` (app/schemas/tasks.py). */
type TaskComment = { id: string; task_id: string; author?: PersonaRef | null; content: string; created_at: string }

/** `TaskOut` (app/schemas/tasks.py) tal como la usa la pantalla. D-37 (duplicados, 30-11-2026): sale de
 *  la definición única `TaskListItem` (services/api/tasks.ts); aquí solo se relaja lo que la pantalla
 *  maneja como texto (estado, prioridad) y lo que lee aunque el esquema no lo declare (`tags`,
 *  `completed_at`). */
export type Task = Partial<Omit<TaskListItem, 'id' | 'title' | 'project_id' | 'status' | 'priority' | 'assignee' | 'comments' | 'real_hours'>>
  & Pick<TaskListItem, 'id' | 'title' | 'project_id'>
  & {
    status: string
    priority?: string | null
    assignee?: PersonaRef | null
    real_hours?: number | null
    comments?: TaskComment[]
    tags?: string | null
    completed_at?: string | null
  }

/** Formulario de edición del panel de detalle. */
export type TaskForm = {
  title: string
  description: string
  status: string
  priority: string
  assignee_id: string
  supplier_id: string
  supplier_work_package_id: string
  estimated_hours: string | number
  start_date: string
  due_date: string
  blocked_reason: string
  tags: string
  issue_type: string
  phase_id: string
  progress_pct: string | number
  constraint_type: string
  constraint_date: string
}

/** El formulario de una tarea ya creada: al abrirla y al cancelar la edición. */
export const formularioDe = (task: Task): TaskForm => ({
  title: task.title || '',
  description: task.description || '',
  status: task.status || 'todo',
  priority: task.priority || 'medium',
  assignee_id: task.assignee_id || task.assignee?.id || '',
  supplier_id: task.supplier_id || '',
  supplier_work_package_id: task.supplier_work_package_id || '',
  estimated_hours: task.estimated_hours ?? '',
  start_date: task.start_date?.split('T')[0] ?? '',
  due_date: task.due_date?.split('T')[0] ?? '',
  blocked_reason: task.blocked_reason || '',
  tags: task.tags || '',
  issue_type: task.issue_type || '',
  phase_id: task.phase_id || '',
  progress_pct: task.progress_pct ?? '',
  constraint_type: task.constraint_type || '',
  constraint_date: task.constraint_date?.split('T')[0] ?? '',
})

/** Formulario de alta. */
export type NewTaskForm = {
  title: string
  project_id: string
  status: string
  priority: string
  estimated_hours: string
  start_date: string
  due_date: string
  description: string
  assignee_id: string
  supplier_id: string
  supplier_work_package_id: string
}

// Respuestas del backend: services/api/tipos-rendimiento.ts.
export type CustomField = CampoPersonalizado

export type CustomFieldValue = ValorDeCampoPersonalizado

export type CustomValues = Record<string, string | number>

/** Etiqueta de un campo personalizado para la prop `label` del kit (con «*» si es obligatorio). */
export const etiquetaDeCampo = (f: Pick<CustomField, 'name' | 'is_required'>): string => `${f.name}${f.is_required ? ' *' : ''}`

export type StatusOption = { value: string; icon: string; label: string }

export type IssueType = TipoDeIncidencia

/** Respuesta de `/semantic/suggest/task` (o el error que se guarda en su lugar). */
export type SemSuggestion = Partial<SugerenciaDeAsignacion> & { error?: string }

export type SemEffort = EstimacionDeEsfuerzo

/** D-37: el sprint de services/api/tipos (aquí solo id y nombre). */
export type Sprint = Pick<SprintDeLaApi, 'id' | 'name'>

export type KanbanConfig = ConfigDelTablero

export type DragStartHandler = (e: React.MouseEvent, task: Task, onStarted: () => void) => void

// Tipos de la pantalla para lo que manda: los estados y prioridades salen de la URL y de
// los <select> como `string` (el servidor los valida contra sus enums), así que la
// adaptación al slice (`services/api/tasks.ts`, que sigue a app/schemas/tasks.py) es un
// `as` acotado en un único sitio (`tareas`). Auditoría 2026-11 (#25): el formulario guarda
// '' en horas, fechas y asignado vacíos, y el servidor responde 422 a un '' en un número,
// una fecha o un id. `tareas` los limpia: al crear los omite y al editar los manda como
// null (así se puede borrar el valor).
export type TaskBody = Partial<Omit<TaskForm, 'issue_type'>> & { issue_type?: string | null; project_id?: string; move_reason?: string }

/** Campos opcionales en los que '' significa «sin valor». */
const CAMPOS_VACIABLES = ['estimated_hours', 'start_date', 'due_date', 'assignee_id', 'supplier_id', 'supplier_work_package_id', 'phase_id', 'progress_pct', 'constraint_type', 'constraint_date'] as const

function limpiarVacios(body: TaskBody, modo: 'omitir' | 'anular'): Record<string, unknown> {
  const limpio: Record<string, unknown> = { ...body }
  for (const campo of CAMPOS_VACIABLES) {
    if (limpio[campo] !== '') continue
    if (modo === 'omitir') delete limpio[campo]
    else limpio[campo] = null
  }
  return limpio
}

type TaskListQuery = {
  project_id?: string
  status?: string
  search?: string
  priority?: string
  assignee_id?: string
  overdue_only?: boolean
  assigned_to_me?: boolean
  sprint_id?: string
  /** PENDIENTE 79: filtro «Archivado» del kit (`activos` | `archivados` | `todos`). */
  archivo?: 'activos' | 'archivados' | 'todos'
  /** Con `page`, una sola petición de `page_size` (PENDIENTE 78); sin ella, `todasLasPaginas` lo recorre todo. */
  page?: number
  page_size?: number
}

export type BulkBody = { task_ids: string[]; status?: string; assignee_id?: string; priority?: string }

export type BulkResult = { updated?: number; skipped?: unknown[] }

export const tareas = {
  list:       (q: TaskListQuery) => tasksApi.list(q as TaskListParams),
  create:     (body: TaskBody) => tasksApi.create(limpiarVacios(body, 'omitir') as unknown as TaskCreatePayload),
  update:     (id: string, body: TaskBody) => tasksApi.update(id, limpiarVacios(body, 'anular') as TaskUpdatePayload),
  comment:    (id: string, content: string) => tasksApi.comment(id, { content }),
  bulkUpdate: (body: BulkBody) => tasksApi.bulkUpdate(body as TaskBulkUpdatePayload),
}

// Revisión 2026-11: las cabeceras del tablero salían en castellano con la interfaz en
// otro idioma (tabla fija de helpers.ts, borrada el 19-11-2026); estas son las claves de i18n.
export const CLAVE_DE_ESTADO: Record<string, string> = {
  backlog: 'tasks.status_backlog', todo: 'tasks.status_todo', in_progress: 'tasks.status_in_progress',
  in_review: 'tasks.status_review', blocked: 'tasks.status_blocked', done: 'tasks.status_done', cancelled: 'tasks.status_cancelled',
}

// AIInlineEditor y Tabs solo aceptan `style` (pintan su propio estilo en linea).
const ESTILO_EDITOR: CSSProperties = { width: '100%', background: 'var(--surface-3)', border: '1px solid var(--surface-4)', borderRadius: 8, color: 'var(--text-1)', fontSize: 'var(--text-base)', outline: 'none', fontFamily: 'inherit', boxSizing: 'border-box', resize: 'vertical' }

export const ESTILO_EDITOR_DETALLE: CSSProperties = { ...ESTILO_EDITOR, padding: '9px 13px', lineHeight: 1.6 }

export const ESTILO_EDITOR_ALTA: CSSProperties = { ...ESTILO_EDITOR, padding: '10px 14px' }

/** Icono de cada vista de trabajo del planificador en la barra de pestañas. */
export const ICONO_DE_VISTA: Record<string, ReactNode> = {
  table: <Table2 size={14} />, timeline: <GanttChartSquare size={14} />,
  calendar: <CalendarRange size={14} />, workload: <Users size={14} />,
}

/** Pulsación dentro de la casilla de selección de una fila: no abre la tarea. */
export const desdeCasilla = (event: { target: EventTarget }) => !!(event.target as HTMLElement).closest?.('.ui-casilla')

export function onKeyboardActivate(event: React.KeyboardEvent, action: () => void) {
  if (desdeCasilla(event)) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    action()
  }
}

// 19-11-2026: las columnas salen del catálogo de estados de tarea de la empresa
// (`useCatalogo('task-statuses')`); `COLUMNAS_DE_TABLERO` es el respaldo.
/** «Abiertas»: lo que el servidor entiende por el filtro rápido de estado (todo menos hecho). */
export const ESTADOS_ABIERTOS = 'backlog,todo,in_progress,blocked,in_review'

// Tope de tareas que se piden (el máximo del endpoint); si hay más, se avisa.
export const TAREAS_MAXIMAS = 500

export const PRIORIDADES = ['critical', 'high', 'medium', 'low']

const CLAVE_DE_PRIORIDAD: Record<string, string> = {
  critical: 'tasks.priority_critical', high: 'tasks.priority_high', medium: 'tasks.priority_medium', low: 'tasks.priority_low',
}

/** Nombre del estado en el idioma activo. PENDIENTE 35 (09-12-2026): uno propio de la empresa sale con el nombre
 *  de su catálogo (`deCatalogo`, de `useCatalogo('task-statuses').etiqueta`); antes salía su código. */
export const nombreDeEstado = (t: Traductor, status: string, deCatalogo: (clave: string) => string) =>
  CLAVE_DE_ESTADO[status] ? t(CLAVE_DE_ESTADO[status]) : deCatalogo(status)

/** `nombreDeEstado` con el catálogo de estados de tarea de la empresa ya leído (una consulta en caché para toda la
 *  página). Con `flujo` (los estados del flujo de un proyecto), un estado propio del flujo sale con su nombre. */
export function useNombreDeEstado(flujo?: StatusOption[]): (status: string | null | undefined) => string {
  const t = useAppT()
  const { etiqueta } = useCatalogo('task-statuses')
  const delFlujo = (clave: string) => flujo?.find(o => o.value === clave)?.label || etiqueta(clave)
  return status => (status ? nombreDeEstado(t, status, delFlujo) : '')
}

export const nombreDePrioridadT = (t: Traductor, p?: string | null) => (p && CLAVE_DE_PRIORIDAD[p]) ? t(CLAVE_DE_PRIORIDAD[p]) : (p || '')

/** Complejidad que devuelve /semantic/estimate (simple | medium | complex). */
const COMPLEJIDADES = ['simple', 'medium', 'complex']

export const nombreDeComplejidad = (t: Traductor, c?: string | null) => c && COMPLEJIDADES.includes(c) ? t(`tasks.complejidad_${c}`) : (c || '')
