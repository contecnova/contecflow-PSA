import { useAppT } from '../i18n/AppLangContext'
import { localeActivo } from '../utils/helpers'
import { etiquetaCodigo } from '../i18n/etiquetaCodigo'
import { Button, EmptyState, Pulsable, StatusBadge } from './ui'
import { BarChart3, ChevronDown, ChevronRight } from 'lucide-react'
/**
 * GanttChart v2 — Production-quality Interactive Gantt
 * Pure SVG + React — no Gantt library required.
 *
 * vs v1: sticky label column · two-tier header · 4 zoom levels ·
 *   milestone diamonds · phase/group rows · assignee avatar ·
 *   dep creation via Shift+drag · critical path amber · baseline bar ·
 *   progress % outside bar · keyboard +/−/Esc
 */
import { type CSSProperties, useState, useRef, useCallback, useMemo, useEffect, useId } from 'react'
import { alpha } from '../constants/theme'
import './GanttChart.css'
import { px } from '../utils/estilos'
import EnlaceAFicha from './fichas/EnlaceAFicha'
import type { TipoDeFicha } from './fichas/rutas'

type Zoom = 'day' | 'week' | 'month' | 'quarter'

interface GanttItem {
  [k: string]: unknown
  id: string
  title?: string
  name?: string
  status?: string
  start_date?: string | null
  due_date?: string | null
  end_date?: string | null
  end_date_planned?: string | null
  group_id?: string
  is_group?: boolean
  type?: string
  is_milestone?: boolean
  is_critical?: boolean
  story_points?: number | null
  assignee_name?: string
  progress_pct?: number | null
  baseline_start?: string
  baseline_end?: string
  /** Rev. 173: holgura total del CPM (días laborables), de /tasks. */
  total_float_days?: number | null
  /** 16-11-2026: fechas calculadas por el motor de planificación, aún sin guardar
   *  (la tarea no tiene start/due). Se pintan con trama y borde discontinuo;
   *  arrastrar la barra las fija. */
  is_planned?: boolean
  /** PENDIENTE 88: qué se abre al pulsar la fila, si no es lo que dice `abre`. */
  ficha?: { tipo: TipoDeFicha; id: string }
}

interface GanttDep {
  predecessor_id: string
  successor_id: string
  dependency_type?: string
}

interface AiSuggestion {
  severity?: string
  type?: string
  message?: string
  suggestions?: string[]
}

interface DragState { id: string; start: string; end: string; type: 'move' | 'resize' }
interface DepDraw { fromId: string; fromX: number; fromY: number; toX: number; toY: number }
interface RowLayout { item: GanttItem; y: number; h: number; isGroup: boolean }
interface Tooltip { item: GanttItem; x: number; y: number }

const ZOOM_PRESETS: Zoom[] = ['day', 'week', 'month', 'quarter']
const DAY_PX: Record<Zoom, number> = { day: 22, week: 12, month: 6, quarter: 3 }
const ROW_H    = 38
const GROUP_H  = 28
const HDR_TOP  = 28
const HDR_BOT  = 22
const HEADER_H = HDR_TOP + HDR_BOT
const LABEL_W  = 252
const BAR_PAD  = 7
const MS_R     = 7
/** Alto visible (el `max-height` de `.gantchar-area-desplazable` y `.gantchar-columna-etiquetas`) y margen que se pinta por encima y por debajo. */
const ALTO_VISIBLE = 540
const MARGEN_DE_FILAS = 400

const STATUS_COLOR: Record<string, string> = {
  todo: 'var(--text-3)',
  in_progress: 'var(--accent)',
  in_review: 'var(--warning)',
  done: 'var(--success)',
  blocked: 'var(--danger)',
  active: 'var(--accent)',
  planning: 'var(--purple)',
  paused: 'var(--warning)',
  closed: 'var(--success)',
  cancelled: 'var(--text-3)',
  on_hold: 'var(--warning)',
}

function parseDate(s: unknown): Date | null {
  if (!s) return null
  if (s instanceof Date) return s
  // Handle both 'YYYY-MM-DD' and 'YYYY-MM-DDTHH:mm:ss' formats
  const str = String(s)
  const d = new Date(str.length > 10 ? str : str + 'T00:00:00')
  return isNaN(d.getTime()) ? null : d
}
function addDays(d: Date, n: number): Date { const r = new Date(d); r.setDate(r.getDate() + n); return r }
function daysBetween(a: Date, b: Date): number { return Math.round((b.getTime() - a.getTime()) / 86400000) }
function fmtDate(d: Date | null): string { return d ? d.toISOString().slice(0, 10) : '' }
function weekNum(d: Date): number {
  const s = new Date(d.getFullYear(), 0, 1)
  return Math.ceil(((d.getTime() - s.getTime()) / 86400000 + s.getDay() + 1) / 7)
}
function startOfMonth(d: Date): Date { return new Date(d.getFullYear(), d.getMonth(), 1) }
function startOfQuarter(d: Date): Date { return new Date(d.getFullYear(), Math.floor(d.getMonth() / 3) * 3, 1) }
function startOfMonday(d: Date): Date { const r = new Date(d); const day = r.getDay(); r.setDate(r.getDate() - (day === 0 ? 6 : day - 1)); return r }

interface Tick { d: Date; label: string }
function getTopTicks(zoom: Zoom, minD: Date, maxD: Date): Tick[] {
  const ticks = []
  if (zoom === 'day' || zoom === 'week') {
    let d = startOfMonth(minD)
    while (d <= maxD) {
      ticks.push({ d: new Date(d), label: d.toLocaleString(localeActivo(), { month: 'long', year: 'numeric' }) })
      d = new Date(d.getFullYear(), d.getMonth() + 1, 1)
    }
  } else if (zoom === 'month') {
    let d = startOfQuarter(minD)
    while (d <= maxD) {
      const q = Math.floor(d.getMonth() / 3) + 1
      ticks.push({ d: new Date(d), label: `Q${q} ${d.getFullYear()}` })
      const m = d.getMonth() + 3
      d = new Date(d.getFullYear() + Math.floor(m / 12), m % 12, 1)
    }
  } else {
    let year = minD.getFullYear()
    while (year <= maxD.getFullYear()) {
      ticks.push({ d: new Date(year, 0, 1), label: String(year) })
      year++
    }
  }
  return ticks
}

function getBotTicks(zoom: Zoom, minD: Date, maxD: Date): Tick[] {
  const ticks = []
  if (zoom === 'day') {
    let d = new Date(minD)
    while (d <= maxD) {
      const day = d.getDay()
      if (day !== 0 && day !== 6) ticks.push({ d: new Date(d), label: d.getDate().toString() })
      d = addDays(d, 1)
    }
  } else if (zoom === 'week') {
    let d = startOfMonday(minD)
    while (d <= maxD) {
      ticks.push({ d: new Date(d), label: `W${weekNum(d)} · ${d.getDate()}/${d.getMonth() + 1}` })
      d = addDays(d, 7)
    }
  } else if (zoom === 'month') {
    let d = startOfMonth(minD)
    while (d <= maxD) {
      ticks.push({ d: new Date(d), label: d.toLocaleString(localeActivo(), { month: 'short' }) + " '" + d.getFullYear().toString().slice(2) })
      d = new Date(d.getFullYear(), d.getMonth() + 1, 1)
    }
  } else {
    let d = startOfQuarter(minD)
    while (d <= maxD) {
      ticks.push({ d: new Date(d), label: `Q${Math.floor(d.getMonth() / 3) + 1}` })
      const m = d.getMonth() + 3
      d = new Date(d.getFullYear() + Math.floor(m / 12), m % 12, 1)
    }
  }
  return ticks
}

function getWeekends(zoom: Zoom, minD: Date, maxD: Date, dateToX: (d: Date) => number, dayPx: number): { x: number; w: number }[] {
  if (zoom !== 'day' && zoom !== 'week') return []
  const result = []
  let d = new Date(minD)
  while (d <= maxD) {
    if (d.getDay() === 0 || d.getDay() === 6) result.push({ x: dateToX(d), w: dayPx })
    d = addDays(d, 1)
  }
  return result
}

interface GanttChartProps {
  tasks?: GanttItem[]
  projects?: GanttItem[]
  mode?: 'project' | 'portfolio'
  onTaskUpdate?: (update: { id: string; start: string; end: string; type: string }) => void
  onDepCreate?: (dep: { predecessor_id: string; successor_id: string }) => void
  showBaseline?: boolean
  dependencies?: GanttDep[]
  aiSuggestions?: Record<string, AiSuggestion>
  /** PENDIENTE 88: qué es cada fila; su título y su barra abren esa ficha. */
  abre?: TipoDeFicha
}

function fichaDe(item: GanttItem, abre?: TipoDeFicha) {
  return item.ficha ?? (abre ? { tipo: abre, id: item.id } : null)
}

function TituloDeFila({ item, abre }: { item: GanttItem; abre?: TipoDeFicha }) {
  const ficha = fichaDe(item, abre)
  const titulo = item.title || item.name
  return ficha ? <EnlaceAFicha tipo={ficha.tipo} id={ficha.id}>{titulo}</EnlaceAFicha> : <>{titulo}</>
}

function BarraQueAbre({ item, abre, arrastrada, children }: {
  item: GanttItem; abre?: TipoDeFicha; arrastrada: React.RefObject<boolean>; children: React.ReactNode
}) {
  const ficha = fichaDe(item, abre)
  if (!ficha) return <>{children}</>
  return (
    <g onClickCapture={e => { if (arrastrada.current) { e.preventDefault(); e.stopPropagation() } }}>
      <EnlaceAFicha tipo={ficha.tipo} id={ficha.id} ariaLabel={item.title || item.name}>{children}</EnlaceAFicha>
    </g>
  )
}

export default function GanttChart({
  tasks = [],
  projects = [],
  mode = 'project',
  onTaskUpdate,
  onDepCreate,
  showBaseline = false,
  dependencies = [],
  aiSuggestions = {},
  abre,
}: GanttChartProps) {
  const traducir = useAppT()
    const t = useAppT()
  const [zoom, setZoom]           = useState<Zoom>('month')
  const [dragState, setDragState] = useState<DragState | null>(null)
  const [depDraw, setDepDraw]     = useState<DepDraw | null>(null)
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set())
  const [tooltip, setTooltip]     = useState<Tooltip | null>(null)
  const [hoveredDep, setHoveredDep] = useState<number | null>(null)

  const tramaId = `gantt-trama-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`
  const scrollRef = useRef<HTMLDivElement>(null)
  const labelRef  = useRef<HTMLDivElement>(null)
  /** Soltar una barra arrastrada también es un clic: ese no abre la ficha. */
  const arrastrada = useRef(false)
  const dayPx = DAY_PX[zoom]

  const allItems: GanttItem[] = mode === 'portfolio' ? projects : tasks

  const { minDate, maxDate } = useMemo(() => {
    const dates: Date[] = []
    for (const item of allItems) {
      const s = parseDate(item.start_date)
      const e = parseDate(item.due_date || item.end_date_planned || item.end_date)
      if (s) dates.push(s)
      if (e) dates.push(e)
    }
    if (!dates.length) {
      const t = new Date()
      return { minDate: addDays(t, -30), maxDate: addDays(t, 60) }
    }
    const times = dates.map(d => d.getTime())
    return {
      minDate: addDays(new Date(Math.min(...times)), -14),
      maxDate: addDays(new Date(Math.max(...times)), 21),
    }
  }, [allItems])

  const totalDays = daysBetween(minDate, maxDate)
  const chartW    = Math.max(totalDays * dayPx, 600)

  const dateToX = useCallback((d: Date | null) => {
    if (!d) return 0
    return daysBetween(minDate, d) * dayPx
  }, [minDate, dayPx])

  const topTicks = useMemo(() => getTopTicks(zoom, minDate, maxDate), [zoom, minDate, maxDate])
  const botTicks = useMemo(() => getBotTicks(zoom, minDate, maxDate), [zoom, minDate, maxDate])
  const weekends = useMemo(() => getWeekends(zoom, minDate, maxDate, dateToX, dayPx), [zoom, minDate, maxDate, dateToX, dayPx])

  const today  = new Date()
  const todayX = dateToX(today)

  // 15-12-2026: la vista se abre en hoy (antes, en la primera fecha: con años de historia, en 2017). Solo al cambiar
  // el rango o el zoom, no en cada render (no pelea con el desplazamiento de la persona).
  const inicioDelRango = minDate.getTime()
  useEffect(() => {
    const caja = scrollRef.current
    if (!caja || todayX <= 0 || todayX >= chartW) return
    caja.scrollLeft = Math.max(0, todayX - caja.clientWidth / 3)
  // eslint-disable-next-line react-hooks/exhaustive-deps -- a propósito: solo con rango o zoom nuevos
  }, [inicioDelRango, zoom])

  const items = useMemo<GanttItem[]>(() => allItems.filter(item => {
    if (!item.group_id) return true
    return !collapsed.has(item.group_id)
  }), [allItems, collapsed])

  const rowsLayout = useMemo<RowLayout[]>(() => {
    const acc: { y: number; rows: RowLayout[] } = { y: 0, rows: [] }
    for (const item of items) {
      const isGroup = !!(item.is_group || item.type === 'group' || item.type === 'phase')
      const h = isGroup ? GROUP_H : ROW_H
      acc.rows.push({ item, y: acc.y, h, isGroup })
      acc.y += h
    }
    return acc.rows
  }, [items])

  const ultimaFila = rowsLayout[rowsLayout.length - 1]
  const totalContentH = ultimaFila ? ultimaFila.y + ultimaFila.h : 0

  // 16-12-2026: solo se pintan las filas a la vista (con miles de tareas, pintarlas todas bloqueaba la pantalla).
  // `tramo` cambia cada `MARGEN_DE_FILAS / 2` píxeles, no en cada evento de desplazamiento.
  const [tramo, setTramo] = useState(0)
  const visibles = useMemo(() => {
    const centro = tramo * (MARGEN_DE_FILAS / 2)
    return rowsLayout.filter(r => r.y + r.h >= centro - MARGEN_DE_FILAS && r.y <= centro + ALTO_VISIBLE + MARGEN_DE_FILAS)
  }, [rowsLayout, tramo])
  const huecoArriba = visibles[0]?.y ?? 0
  const ultimaVisible = visibles[visibles.length - 1]
  const huecoAbajo = ultimaVisible ? totalContentH - ultimaVisible.y - ultimaVisible.h : 0
  const svgHeight = HEADER_H + totalContentH + 16

  const itemYCenter = useMemo(() => {
    const map: Record<string, number> = {}
    rowsLayout.forEach(({ item, y, h }) => { map[item.id] = HEADER_H + y + h / 2 })
    return map
  }, [rowsLayout])

  const itemPorId = useMemo(() => new Map(items.map(i => [i.id, i])), [items])

  const onRightScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const alto = e.currentTarget.scrollTop
    if (labelRef.current) labelRef.current.scrollTop = alto
    setTramo(Math.round(alto / (MARGEN_DE_FILAS / 2)))
  }, [])

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as Element | null
      if (e.key === 'Escape') { setDragState(null); setDepDraw(null) }
      if ((e.key === '+' || e.key === '=') && !target?.closest('input,textarea')) {
        setZoom(z => { const i = ZOOM_PRESETS.indexOf(z); return i > 0 ? ZOOM_PRESETS[i - 1] : z })
      }
      if (e.key === '-' && !target?.closest('input,textarea')) {
        setZoom(z => { const i = ZOOM_PRESETS.indexOf(z); return i < ZOOM_PRESETS.length - 1 ? ZOOM_PRESETS[i + 1] : z })
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  const startDrag = useCallback((e: React.MouseEvent, item: GanttItem, type: 'move' | 'resize') => {
    arrastrada.current = false
    if (type === 'resize' && e.shiftKey && onDepCreate) {
      e.preventDefault(); e.stopPropagation()
      const svgR  = scrollRef.current?.getBoundingClientRect()
      const row   = rowsLayout.find(r => r.item.id === item.id)
      const fromX = dateToX(parseDate(item.due_date || item.end_date_planned)) + 8
      const fromY = HEADER_H + (row?.y || 0) + (row?.h || ROW_H) / 2
      setDepDraw({ fromId: item.id, fromX, fromY, toX: fromX, toY: fromY })
      const onMove = (me: MouseEvent) => {
        const scrollX = scrollRef.current?.scrollLeft || 0
        const scrollY = scrollRef.current?.scrollTop  || 0
        setDepDraw(d => d && ({ ...d,
          toX: me.clientX - (svgR?.left || 0) + scrollX,
          toY: me.clientY - (svgR?.top  || 0) + scrollY,
        }))
      }
      const onUp = (me: MouseEvent) => {
        document.removeEventListener('mousemove', onMove)
        document.removeEventListener('mouseup', onUp)
        setDepDraw(null)
        const svgR2   = scrollRef.current?.getBoundingClientRect()
        const scrollY2 = scrollRef.current?.scrollTop || 0
        const relY    = me.clientY - (svgR2?.top || 0) + scrollY2 - HEADER_H
        const hit     = rowsLayout.find(r => relY >= r.y && relY < r.y + r.h)
        if (hit && !hit.isGroup && hit.item.id !== item.id) onDepCreate({ predecessor_id: item.id, successor_id: hit.item.id })
      }
      document.addEventListener('mousemove', onMove)
      document.addEventListener('mouseup', onUp)
      return
    }
    if (!onTaskUpdate) return
    e.preventDefault(); e.stopPropagation()
    const startX = e.clientX
    const origS  = parseDate(item.start_date)
    const origE  = parseDate(item.due_date || item.end_date_planned || item.end_date)
    // 19-11-2026: lo último arrastrado se guarda aquí y se avisa al soltar FUERA
    // del actualizador de estado (llamar a `onTaskUpdate` dentro de
    // `setDragState(prev => ...)` actualizaba GanttPage durante el render de
    // GanttChart: aviso «Cannot update a component while rendering»).
    let ultimo: DragState | null = null
    const onMove = (me: MouseEvent) => {
      const dDays = Math.round((me.clientX - startX) / dayPx)
      if (dDays !== 0) arrastrada.current = true
      if (type === 'move') {
        ultimo = { id: item.id, start: fmtDate(origS ? addDays(origS, dDays) : null), end: fmtDate(origE ? addDays(origE, dDays) : null), type: 'move' }
        setDragState(ultimo)
      } else {
        if (!origE) return
        const rawE = addDays(origE, dDays)
        const minE = origS ? addDays(origS, 1) : rawE
        ultimo = { id: item.id, start: fmtDate(origS), end: fmtDate(rawE > minE ? rawE : minE), type: 'resize' }
        setDragState(ultimo)
      }
    }
    const onUp = () => {
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      setDragState(null)
      if (ultimo && arrastrada.current) onTaskUpdate(ultimo)
    }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }, [dayPx, dateToX, onTaskUpdate, onDepCreate, rowsLayout])

  const LBL_ZOOM: Record<Zoom, string> = {
    day: t('gantt.view_day'),
    week: t('gantt.view_week'),
    month: t('gantt.view_month'),
    quarter: t('gantt.view_quarter'),
  }

  // Check if we have any items with valid dates
  if (!allItems || allItems.length === 0) {
    const emptyMsg = mode === 'portfolio' ? traducir('ganttchart.sin_proyectos') : traducir('ganttchart.sin_tareas')
    return <EmptyState icon={<BarChart3 />} title={emptyMsg} />
  }

  return (
    <div className="gantchar-contenedor">
      {/* Controls */}
      <div className="gantchar-barra-herramientas">
        <span className="gantchar-rotulo-zoom">{t('gantt.zoom')}</span>
        {ZOOM_PRESETS.map(z => (
          <Button key={z} size="sm" variant={zoom === z ? 'primary' : 'secondary'} onClick={() => setZoom(z)}>
            {LBL_ZOOM[z]}
          </Button>
        ))}
        <div className="gantchar-leyenda">
          {([['var(--accent)', t('tasks.status_in_progress'), false], ['var(--success)', t('common.completed'), false], ['var(--danger)', t('tasks.status_blocked'), false], ['var(--orange)', t('ganttchart.ruta_critica'), false], ['var(--purple)', t('gantt.milestone'), true]] as [string, string, boolean][]).map(([c, l, rot]) => (
            <span key={l} className="gantchar-elemento-leyenda">
              <div className={`gantchar-leyenda-muestra gantt-chart-fondo-dinamico ${rot ? 'gantt-chart-planificada-girada' : 'gantt-chart-planificada-recta'}`} style={{ '--gantt-chart-background': c } as CSSProperties} />
              {l}
            </span>
          ))}
          <span className="gantchar-elemento-leyenda" title={t('ganttchart.planificada_ayuda')}>
            <div className="gantchar-leyenda-planificada" />{t('ganttchart.planificada_sin_fijar')}
          </span>
          {showBaseline && (
            <span className="gantchar-elemento-leyenda">
              <div className="gantt-chart-leyenda-linea-base" />{t('gantt.baseline')}
            </span>
          )}
          <span className="gantchar-escala-tiempo">
            {traducir('ganttchart.zoom_esc_cancelar')}{onDepCreate ? ` · ${traducir('ganttchart.mayus_arrastrar_dependencia')}` : ''}
          </span>
        </div>
      </div>

      {/* Main: 2-column CSS grid */}
      <div className="ds-card ds-card--plano gantchar-rejilla-principal gantt-chart-rejilla-dinamica" style={{ '--gantt-chart-grid-template-columns': `${LABEL_W}px 1fr` } as CSSProperties}>

        {/* Left: label column */}
        <div className="gantchar-columna-etiquetas">
          <div className="gantchar-cabecera-escala gantt-chart-fila-alto-dinamico" style={{ '--gantt-chart-height': px(HEADER_H), '--gantt-chart-min-height': px(HEADER_H) } as CSSProperties}>
            <span className="gantchar-rotulo-escala">
              {mode === 'portfolio' ? traducir('ganttchart.col_proyecto') : traducir('ganttchart.col_tarea_fase')}
            </span>
          </div>
          <div ref={labelRef} className="gantchar-lienzo-recortado"
            onWheel={e => { if (scrollRef.current) scrollRef.current.scrollBy({ top: e.deltaY, left: e.deltaX }) }}>
            <div className="gantchar-hueco" style={{ '--gantt-chart-height': px(huecoArriba) } as CSSProperties} />
            {visibles.map(({ item, h, isGroup }) => {
              const dueD = parseDate(item.due_date)
              const isOverdue = !isGroup && !!item.due_date && !!dueD && dueD < today &&
                !['done', 'closed', 'cancelled'].includes(item.status || '')
              const dotColor = isOverdue ? 'var(--danger)' : (STATUS_COLOR[item.status || ''] || 'var(--text-3)')
              return (
                <div className={`gantchar-fila-lienzo gantt-chart-lienzo-alto-dinamico ${isGroup ? 'gantt-chart-fila-resaltada' : 'gantt-chart-fila-normal'}`} key={item.id} style={{ '--gantt-chart-height': px(h) } as CSSProperties}>
                  {isGroup ? (
                    <>
                      <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: chevron de plegar grupo dentro del lienzo del Gantt */
                        onClick={() => setCollapsed(s => { const n = new Set(s); n.has(item.id) ? n.delete(item.id) : n.add(item.id); return n })}
                        aria-label={collapsed.has(item.id) ? traducir('ganttchart.expandir_grupo') : traducir('ganttchart.contraer_grupo')}
                        className="gantchar-boton-sin-estilo">
                        {collapsed.has(item.id) ? <ChevronRight size={12} aria-hidden /> : <ChevronDown size={12} aria-hidden />}
                      </Pulsable>
                      <span className="gantchar-codigo-fila" title={item.title || item.name}>
                        <TituloDeFila item={item} />
                      </span>
                    </>
                  ) : (
                    <>
                      <div className={`gantchar-punto-fila gantt-chart-fondo-dinamico ${item.is_milestone ? 'gantt-chart-hito-rombo' : 'gantt-chart-hito-circulo'}`} style={{ '--gantt-chart-background': dotColor } as CSSProperties} />
                      <span className={`gantchar-titulo-fila ${isOverdue ? 'gantt-chart-texto-peligro' : 'gantt-chart-texto-claro'}`} title={item.title || item.name}>
                        <TituloDeFila item={item} abre={abre} />
                      </span>
                      {(item.story_points ?? 0) > 0 && (
                        <StatusBadge className="gantchar-etiqueta-tipo" caps={false}>
                          {item.story_points}p
                        </StatusBadge>
                      )}
                      {item.assignee_name && (
                        <div className="gantchar-marcador-hoy">
                          {item.assignee_name.slice(0, 1).toUpperCase()}
                        </div>
                      )}
                    </>
                  )}
                </div>
              )
            })}
            <div className="gantchar-hueco" style={{ '--gantt-chart-height': px(huecoAbajo) } as CSSProperties} />
          </div>
        </div>

        {/* Right: SVG scroll area */}
        <div ref={scrollRef} onScroll={onRightScroll} className="gantchar-area-desplazable">
          <svg width={chartW} height={svgHeight} className="gantchar-lienzo-svg">
            <defs>
              <pattern id={tramaId} patternUnits="userSpaceOnUse" width={6} height={6} patternTransform="rotate(45)">
                <line x1={0} y1={0} x2={0} y2={6} stroke="var(--text-2)" strokeWidth={1.5} opacity={0.35} />
              </pattern>
            </defs>

            {/* Weekend shading */}
            {weekends.map((w, i) => (
              <rect key={i} x={w.x} y={0} width={w.w} height={svgHeight} fill="color-mix(in srgb, var(--text-1) 3%, transparent)" />
            ))}

            {/* Header */}
            <rect x={0} y={0} width={chartW} height={HEADER_H} fill="var(--surface-0)" />

            {/* Top ticks (months / quarters / years) */}
            {topTicks.map(({ d, label }, i) => {
              const x = Math.max(0, dateToX(d))
              return (
                <g key={i}>
                  <line x1={x} y1={0} x2={x} y2={HEADER_H} stroke="var(--surface-4)" />
                  <text x={x + 6} y={HDR_TOP / 2 + 5} fontSize={11} fill="var(--text-2)" fontFamily="inherit" fontWeight={600}>{label}</text>
                </g>
              )
            })}
            <line x1={0} y1={HDR_TOP} x2={chartW} y2={HDR_TOP} stroke="var(--surface-4)" />

            {/* Bottom ticks (weeks / days / months) */}
            {botTicks.map(({ d, label }, i) => {
              const x = dateToX(d)
              const isToday = fmtDate(d) === fmtDate(today)
              return (
                <g key={i}>
                  <line x1={x} y1={HDR_TOP} x2={x} y2={svgHeight} stroke="color-mix(in srgb, var(--surface-4) 50%, transparent)" />
                  <text x={x + 4} y={HDR_TOP + HDR_BOT / 2 + 5} fontSize={10}
                    fill={isToday ? 'var(--danger)' : 'var(--text-3)'} fontFamily="inherit" fontWeight={isToday ? 700 : 400}>
                    {label}
                  </text>
                </g>
              )
            })}
            <line x1={0} y1={HEADER_H} x2={chartW} y2={HEADER_H} stroke="var(--surface-4)" />

            {/* Today line */}
            {todayX >= 0 && todayX <= chartW && (
              <g>
                <line x1={todayX} y1={HEADER_H} x2={todayX} y2={svgHeight} stroke="var(--danger)" strokeWidth={1.5} strokeDasharray="3 3" opacity={0.65} />
                <rect x={todayX - 16} y={HEADER_H - 14} width={32} height={12} rx={3} fill="var(--danger)" />
                <text x={todayX} y={HEADER_H - 5} textAnchor="middle" fontSize={8} fontWeight={700} fill="white" fontFamily="inherit">{traducir('capacity.hoy')}</text>
              </g>
            )}

            {/* Bars */}
            {visibles.map(({ item, y: rowY, h, isGroup }) => {
              const svgY = HEADER_H + rowY
              if (isGroup) {
                return <rect key={item.id} x={0} y={svgY} width={chartW} height={h} fill="color-mix(in srgb, var(--accent) 4%, transparent)" />
              }

              const eff = dragState?.id === item.id
                ? { ...item, start_date: dragState.start, due_date: dragState.end, end_date_planned: dragState.end }
                : item
              const startD    = parseDate(eff.start_date)
              const endD      = parseDate(eff.due_date || eff.end_date_planned || eff.end_date)
              const isOverdue = endD && endD < today && !['done', 'closed', 'cancelled'].includes(item.status || '')
              const barColor  = isOverdue ? 'var(--danger)' : item.is_critical ? 'var(--orange)' : (STATUS_COLOR[item.status || ''] || 'var(--text-3)')
              const isDragging = dragState?.id === item.id
              const planificada = !!item.is_planned && !isDragging
              const progress   = item.progress_pct != null ? item.progress_pct / 100
                : item.status === 'done' ? 1 : item.status === 'in_progress' ? 0.4 : 0

              // Milestone diamond
              if (item.is_milestone && endD) {
                const mx = dateToX(endD)
                const my = svgY + h / 2
                return (
                  <g key={item.id} onMouseEnter={() => setTooltip({ item, x: mx, y: svgY })} onMouseLeave={() => setTooltip(null)}>
                    <rect x={0} y={svgY} width={chartW} height={h} fill="transparent" />
                    <line x1={0} y1={svgY + h} x2={chartW} y2={svgY + h} stroke="color-mix(in srgb, var(--surface-4) 40%, transparent)" />
                    <rect x={mx - MS_R} y={my - MS_R} width={MS_R * 2} height={MS_R * 2}
                      fill={alpha(barColor, '30')} stroke={barColor} strokeWidth={1.5}
                      transform={`rotate(45,${mx},${my})`} rx={1} className="gantchar-barra-clicable" />
                  </g>
                )
              }

              if (!startD || !endD) {
                // Show placeholder bar for items without dates
                const x1 = 40  // Fixed position for items without dates
                return (
                  <g key={item.id} onMouseEnter={() => setTooltip({ item, x: x1 + 80, y: svgY })} onMouseLeave={() => setTooltip(null)}>
                    <rect x={0} y={svgY} width={chartW} height={h} fill="transparent" />
                    <line x1={0} y1={svgY + h} x2={chartW} y2={svgY + h} stroke="color-mix(in srgb, var(--surface-4) 40%, transparent)" />
                    <rect x={x1} y={svgY + BAR_PAD} width={150} height={h - BAR_PAD * 2} rx={4}
                      fill="color-mix(in srgb, var(--surface-4) 50%, transparent)" stroke="color-mix(in srgb, var(--surface-4) 70%, transparent)" strokeWidth={1.5} strokeDasharray="3,2"
                      className="gantchar-barra-inactiva" />
                    <text x={x1 + 10} y={svgY + h / 2 + 3} fontSize={11} fill="var(--text-3)" fontFamily="inherit" fontWeight={500}
                      className="gantchar-texto-cursiva-sin-eventos">
                      {traducir('ganttchart.sin_fechas_definidas')}
                    </text>
                  </g>
                )
              }

              const x1 = dateToX(startD)
              const bW  = Math.max(dateToX(endD) - x1, 10)
              const bY  = svgY + BAR_PAD
              const bH  = h - BAR_PAD * 2

              return (
                <g key={item.id} onMouseEnter={() => setTooltip({ item, x: x1 + bW / 2, y: svgY })} onMouseLeave={() => setTooltip(null)}>
                  <rect x={0} y={svgY} width={chartW} height={h} fill={item.is_critical ? 'color-mix(in srgb, var(--orange) 5%, transparent)' : 'transparent'} />
                  <line x1={0} y1={svgY + h} x2={chartW} y2={svgY + h} stroke="color-mix(in srgb, var(--surface-4) 40%, transparent)" />

                  {/* Baseline */}
                  {showBaseline && item.baseline_start && item.baseline_end && (() => {
                    const bx1 = dateToX(parseDate(item.baseline_start))
                    const bx2 = dateToX(parseDate(item.baseline_end))
                    return <rect x={bx1} y={svgY + h - 5} width={Math.max(bx2 - bx1, 4)} height={4} rx={2} fill="color-mix(in srgb, var(--text-1) 22%, transparent)" />
                  })()}

                  {/* Main bar (planificada: trama + borde discontinuo) */}
                  <BarraQueAbre item={item} abre={abre} arrastrada={arrastrada}>
                  <rect x={x1} y={bY} width={bW} height={bH} rx={4}
                    fill={alpha(barColor, planificada ? '14' : '28')} stroke={barColor} strokeWidth={isDragging ? 2 : 1}
                    strokeDasharray={planificada ? '4 3' : undefined}
                    data-planificada={planificada ? 'true' : undefined}
                    className={`gantt-chart-barra-filtro-dinamico ${onTaskUpdate ? 'gantt-chart-barra-arrastrable' : 'gantt-chart-barra-fija'} ${isDragging ? 'gantt-chart-barra-atenuada' : 'gantt-chart-barra-opaca'}`} style={{ '--gantt-chart-filter': isDragging ? `drop-shadow(0 0 6px ${barColor})` : 'none' } as CSSProperties}
                    onMouseDown={e => startDrag(e, item, 'move')}>
                    {planificada && <title>{t('ganttchart.planificada_ayuda')}</title>}
                  </rect>
                  </BarraQueAbre>
                  {planificada && (
                    <rect x={x1} y={bY} width={bW} height={bH} rx={4} fill={`url(#${tramaId})`} className="gantchar-elemento-sin-eventos" />
                  )}

                  {/* Progress fill */}
                  {progress > 0 && (
                    <rect x={x1} y={bY} width={Math.max(bW * progress, 4)} height={bH} rx={4}
                      fill={alpha(barColor, '80')} className="gantchar-elemento-sin-eventos" />
                  )}

                  {/* Text label */}
                  {bW > 50 && (
                    <>
                      <clipPath id={`gc${item.id}`}><rect x={x1 + 4} y={bY} width={bW - 16} height={bH} /></clipPath>
                      <text x={x1 + 8} y={bY + bH / 2 + 4} fontSize={10} fill={planificada ? 'var(--text-1)' : 'white'} fontFamily="inherit"
                        className="gantchar-elemento-sin-eventos" clipPath={`url(#gc${item.id})`}>
                        {(item.title || item.name || '').slice(0, Math.ceil(bW / 7))}
                      </text>
                    </>
                  )}

                  {/* Progress % outside bar */}
                  {progress > 0 && bW > 38 && (
                    <text x={x1 + bW + 5} y={bY + bH / 2 + 4} fontSize={9} fill={barColor}
                      fontFamily="inherit" className="gantchar-elemento-sin-eventos">
                      {Math.round(progress * 100)}%
                    </text>
                  )}

                  {/* Resize handle */}
                  {onTaskUpdate && (
                    <rect x={x1 + bW - 8} y={bY + 2} width={8} height={bH - 4} rx={2}
                      fill={alpha(barColor, '55')} className="gantt-chart-asa-redimensionar"
                      {...{ title: onDepCreate ? `${traducir('ganttchart.redimensionar')} · ${traducir('ganttchart.mayus_arrastrar_dependencia')}` : traducir('ganttchart.redimensionar') } as object}
                      onMouseDown={e => { e.stopPropagation(); startDrag(e, item, 'resize') }} />
                  )}

                  {/* Item #47: badge IA si la tarea tiene sugerencia (overdue/stalled).
                      Color por severidad (high=danger, medium=warning). El tooltip
                      mostrará el detalle al hover sobre el bar entero. */}
                  {aiSuggestions[item.id] && (() => {
                    const sug = aiSuggestions[item.id]
                    const sevColor = sug.severity === 'high'
                      ? 'var(--danger)'
                      : 'var(--warning)'
                    return (
                      <g className="gantchar-elemento-sin-eventos">
                        <circle cx={x1 - 8} cy={bY + bH / 2} r={7}
                          fill={sevColor} stroke="var(--surface-0)" strokeWidth={1.5} />
                        <text x={x1 - 8} y={bY + bH / 2 + 3.5} fontSize={9}
                          fill="white" fontFamily="inherit" fontWeight={700}
                          textAnchor="middle">!</text>
                      </g>
                    )
                  })()}
                </g>
              )
            })}

            {/* Dependency arrows */}
            {dependencies.map((dep, di) => {
              const pred = itemPorId.get(dep.predecessor_id)
              const succ = itemPorId.get(dep.successor_id)
              if (!pred || !succ) return null
              const predEndD   = parseDate(pred.due_date || pred.end_date_planned)
              const succStartD = parseDate(succ.start_date)
              if (!predEndD || !succStartD) return null
              const x1 = dateToX(predEndD); const y1 = itemYCenter[pred.id]
              const x2 = dateToX(succStartD); const y2 = itemYCenter[succ.id]
              if (!y1 || !y2) return null
              const isHov = hoveredDep === di
              const col   = 'var(--warning)'
              const midX  = x1 + 16
              const path  = y1 === y2
                ? `M ${x1} ${y1} L ${x2} ${y2}`
                : `M ${x1} ${y1} L ${midX} ${y1} L ${midX} ${y2} L ${x2} ${y2}`
              return (
                <g key={di} className="gantchar-barra-clicable"
                  onMouseEnter={() => setHoveredDep(di)} onMouseLeave={() => setHoveredDep(null)}>
                  <path d={path} fill="none" stroke="transparent" strokeWidth={8} />
                  <path d={path} fill="none" stroke={col} strokeWidth={isHov ? 2 : 1.5} strokeDasharray="5 3" opacity={0.75} />
                  <polygon points={`${x2},${y2} ${x2 - 7},${y2 - 4} ${x2 - 7},${y2 + 4}`} fill={col} opacity={0.75} />
                  {isHov && (
                    <text x={(x1 + x2) / 2} y={Math.min(y1, y2) - 4} fontSize={9} fill={col}
                      textAnchor="middle" fontFamily="inherit" fontWeight={700}>
                      {dep.dependency_type || 'FS'}
                    </text>
                  )}
                </g>
              )
            })}

            {/* Dep creation ghost line */}
            {depDraw && (
              <g className="gantchar-elemento-sin-eventos">
                <line x1={depDraw.fromX} y1={depDraw.fromY} x2={depDraw.toX} y2={depDraw.toY}
                  stroke="var(--accent)" strokeWidth={1.5} strokeDasharray="5 3" opacity={0.85} />
                <circle cx={depDraw.toX} cy={depDraw.toY} r={5} fill="var(--accent)" opacity={0.85} />
              </g>
            )}

            {/* Tooltip — item #47: si la tarea tiene sugerencia IA, ampliamos
                la altura del tooltip y añadimos el mensaje + primera sugerencia. */}
            {tooltip && (() => {
              const { item, x, y } = tooltip
              const sug = aiSuggestions[item.id]
              const extra = item.is_planned ? 14 : 0
              const TW = sug ? 240 : 200
              const TH = (sug ? 92 : 50) + extra
              const tx = Math.min(Math.max(x - TW / 2, 4), chartW - TW - 4)
              const ty = y - (TH + 6)
              const sevColor = sug?.severity === 'high'
                ? 'var(--danger)'
                : sug?.severity === 'medium'
                  ? 'var(--warning)'
                  : 'var(--text-3)'
              return (
                <g className="gantchar-elemento-sin-eventos">
                  <rect x={tx} y={ty} width={TW} height={TH} rx={7} fill="var(--surface-1)" stroke="var(--surface-4)" />
                  <text x={tx + 8} y={ty + 16} fontSize={11} fill="var(--text-1)" fontFamily="inherit" fontWeight={600}>
                    {(item.title || item.name || '').slice(0, 32)}
                  </text>
                  <text x={tx + 8} y={ty + 30} fontSize={10} fill="var(--text-3)" fontFamily="inherit">
                    {item.start_date || '?'} {'→'} {item.due_date || item.end_date_planned || '?'}
                  </text>
                  <text x={tx + 8} y={ty + 44} fontSize={10} fill={STATUS_COLOR[item.status || ''] || 'var(--text-3)'} fontFamily="inherit">
                    {etiquetaCodigo(t, 'estado', item.status)}{item.progress_pct != null ? ` · ${item.progress_pct}%` : ''}{item.story_points ? ` · ${item.story_points}p` : ''}{typeof item.total_float_days === 'number' ? ` · ${t('planificador.holgura_corta', { n: item.total_float_days })}` : ''}
                  </text>
                  {item.is_planned && (
                    <text x={tx + 8} y={ty + 58} fontSize={10} fill="var(--accent)" fontFamily="inherit" fontWeight={600}>
                      {t('ganttchart.planificada_sin_fijar')}{item.is_critical ? ` · ${t('ganttchart.ruta_critica')}` : ''}
                    </text>
                  )}
                  {sug && (
                    <>
                      <line x1={tx + 8} y1={ty + 52 + extra} x2={tx + TW - 8} y2={ty + 52 + extra}
                        stroke="var(--surface-4)" strokeWidth={1} />
                      <text x={tx + 8} y={ty + 65 + extra} fontSize={10} fill={sevColor}
                        fontFamily="inherit" fontWeight={600}>
                        {sug.type === 'overdue' ? traducir('ganttchart.retraso') : traducir('ganttchart.estancada')} · {sug.message?.slice(0, 32)}
                      </text>
                      <text x={tx + 8} y={ty + 80 + extra} fontSize={9} fill="var(--text-2)" fontFamily="inherit">
                        {(sug.suggestions?.[0] || '').slice(0, 40)}
                      </text>
                    </>
                  )}
                </g>
              )
            })()}
          </svg>
        </div>
      </div>
    </div>
  )
}
