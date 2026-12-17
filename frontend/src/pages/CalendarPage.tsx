/**
 * CalendarPage v23 — Vista calendario global unificada
 * Muestra: tareas con fecha, milestones, sprints, ausencias
 * y, con `fde.trabajo` (PENDIENTE 75, docs/FDE.md §1.8), las estancias en cliente de la agenda de campo.
 */
import { useId, useMemo, useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { tasksApi, projectsApi, sprintsApi, absencesApi, unwrapList } from '../services/api'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Calendar, ChevronLeft, ChevronRight, ListChecks, Flag, RefreshCw, Palmtree, MapPin } from 'lucide-react'
import { Button, EstadoDeError, IconButton, Modal, Pulsable, Select } from '../components/ui'
import { useAppLang } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import { fdeApi } from '../services/api/fde'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { fmtDate, localeActivo } from '../utils/helpers'
import { CALENDAR_ABSENCES_LIMIT, CALENDAR_SPRINTS_LIMIT, CALENDAR_TASKS_LIMIT } from '../constants/pagination'
import './CalendarPage.css'

interface CalendarEvent {
  date: string
  type: keyof typeof EVENT_TYPES
  title: string
  id: string | number
  status?: string
  /** Lo que abre (PENDIENTE 88): una ficha encima o la ruta de su pantalla. */
  ficha?: { tipo: 'tarea' | 'persona'; id: string }
  ruta?: string
}

interface TaskItem { id: string | number; due_date?: string; title?: string; status?: string }
interface MilestoneItem { id: string | number; project_id?: string; due_date?: string; name?: string }
interface SprintItem { id: string | number; project_id?: string; project_code?: string; start_date?: string; end_date?: string; name?: string }

/** Tipos de evento: color (token), icono y clave i18n de la etiqueta. */
const EVENT_TYPES: Record<'task' | 'milestone' | 'sprint' | 'absence' | 'estancia', { color: string; icon: ReactNode; labelKey: string }> = {
  task:      { color: 'var(--success)', icon: <ListChecks size={12} />, labelKey: 'calendar.type_task' },
  milestone: { color: 'var(--accent)', icon: <Flag size={12} />, labelKey: 'calendar.type_milestone' },
  sprint:    { color: 'var(--purple)', icon: <RefreshCw size={12} />, labelKey: 'calendar.type_sprint' },
  absence:   { color: 'var(--warning)', icon: <Palmtree size={12} />, labelKey: 'calendar.type_absence' },
  // PENDIENTE 75 (docs/FDE.md §1.8): estancia de un FDE en un cliente (solo con `fde.trabajo`).
  estancia:  { color: 'var(--info)', icon: <MapPin size={12} />, labelKey: 'calendar.type_estancia' },
}
type EventType = keyof typeof EVENT_TYPES

/** Días de un tramo [desde, hasta] dentro del mes [dateFrom, dateTo] (ausencias y estancias: un evento por día). */
function diasDelMes(desde: string, hasta: string, dateFrom: string, dateTo: string): string[] {
  const ini = desde > dateFrom ? desde : dateFrom
  const fin = hasta < dateTo ? hasta : dateTo
  const dias: string[] = []
  for (let d = Number(ini.slice(8, 10)); d <= Number(fin.slice(8, 10)) && ini <= fin; d++) {
    dias.push(`${dateFrom.slice(0, 8)}${String(d).padStart(2, '0')}`)
  }
  return dias
}

/** Color del tipo como custom property, consumida por las clases .cal-*. */
const evColor = (color: string): CSSProperties => ({ '--ev-color': color } as CSSProperties)

function getDaysInMonth(year: number, month: number) {
  return new Date(year, month + 1, 0).getDate()
}
function getFirstDayOfMonth(year: number, month: number) {
  const d = new Date(year, month, 1).getDay()
  return d === 0 ? 6 : d - 1 // Lunes = 0
}

const rutaDeSprint = (s: SprintItem) => s.project_id && `/projects/${s.project_id}?tab=sprints&sprint=${s.id}`

function Evento({ evento: e, entero, alAbrir }: { evento: CalendarEvent; entero?: boolean; alAbrir?: () => void }) {
  const cfg = EVENT_TYPES[e.type]
  const contenido = <><span aria-hidden="true" className="cal-event__icon">{cfg.icon}</span> {e.title}</>
  return (
    <div title={e.title} className={`cal-event${entero ? ' cal-event--entero' : ''}`} style={evColor(cfg.color)}>
      {e.ficha ? <EnlaceAFicha tipo={e.ficha.tipo} id={e.ficha.id} className="cal-event__enlace">{contenido}</EnlaceAFicha>
        : e.ruta ? <Link to={e.ruta} className="cal-event__enlace" onClick={alAbrir}>{contenido}</Link>
        : contenido}
    </div>
  )
}

export default function CalendarPage(): JSX.Element {
  const { t, lang } = useAppLang()
  const verEstancias = useAuth().puede('fde.trabajo')
  const tipos = (Object.keys(EVENT_TYPES) as EventType[]).filter(k => k !== 'estancia' || verEstancias)
  const idFiltro = useId()
  const locale = localeActivo(lang)
  const now = new Date()
  const [year, setYear]   = useState<number>(now.getFullYear())
  const [month, setMonth] = useState<number>(now.getMonth())
  const [filter, setFilter] = useState<'all' | EventType>('all')
  const [dia, setDia] = useState<number | null>(null)

  const dateFrom = `${year}-${String(month+1).padStart(2,'0')}-01`
  const dateTo   = `${year}-${String(month+1).padStart(2,'0')}-${String(getDaysInMonth(year,month)).padStart(2,'0')}`

  // Nombre del mes y días de la semana (lunes primero) según el idioma activo.
  const monthLabel = useMemo(() => {
    const m = new Intl.DateTimeFormat(locale, { month: 'long' }).format(new Date(year, month, 1))
    return `${m.charAt(0).toLocaleUpperCase(locale)}${m.slice(1)} ${year}`
  }, [locale, year, month])
  const weekdays = useMemo(() => {
    const corto = new Intl.DateTimeFormat(locale, { weekday: 'narrow' })
    const largo = new Intl.DateTimeFormat(locale, { weekday: 'long' })
    // 2024-01-01 fue lunes.
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(2024, 0, 1 + i)
      return { short: corto.format(d), long: largo.format(d) }
    })
  }, [locale])

  // Tareas con fecha de vencimiento
  // 23-11-2026: las 4 consultas ya no se tragan el error con `.catch(() => [])`; el mes se pinta con un
  // aviso de error (y reintento) si alguna falla, en vez de un calendario vacío que parece correcto.
  const { data: tasks = [], isError: tasksError, error: tasksErr, refetch: refetchTasks } = useQuery<CalendarEvent[]>({
    queryKey: ['cal-tasks', year, month],
    queryFn: () => tasksApi.list({ due_date_from: dateFrom, due_date_to: dateTo, limit: CALENDAR_TASKS_LIMIT })
      .then(r => (unwrapList(r) as TaskItem[]).map((t): CalendarEvent => ({
        date: t.due_date ?? '', type: 'task', title: t.title ?? '', id: t.id, status: t.status, ficha: { tipo: 'tarea', id: String(t.id) },
      }))),
  })

  // Milestones
  const { data: milestones = [], isError: milestonesError, error: milestonesErr, refetch: refetchMilestones } = useQuery<CalendarEvent[]>({
    queryKey: ['cal-milestones', year, month],
    queryFn: () => projectsApi.milestones({ date_from: dateFrom, date_to: dateTo })
      .then(r => (unwrapList(r) as MilestoneItem[]).map((m): CalendarEvent => ({
        date: m.due_date ?? '', type: 'milestone', title: m.name ?? '', id: m.id, ruta: m.project_id && `/projects/${m.project_id}?tab=milestones`,
      }))),
  })

  // Sprints
  const { data: sprints = [], isError: sprintsError, error: sprintsErr, refetch: refetchSprints } = useQuery<CalendarEvent[]>({
    queryKey: ['cal-sprints', year, month, lang],
    queryFn: () => sprintsApi.list(undefined, { limit: CALENDAR_SPRINTS_LIMIT })
      .then(r => (unwrapList(r) as SprintItem[]).flatMap(s => [
        s.start_date ? { date: s.start_date, type: 'sprint', title: t('calendar.sprint_start', { name: s.name ?? '' }), id: s.id + '_s', ruta: rutaDeSprint(s) } : null,
        s.end_date   ? { date: s.end_date,   type: 'sprint', title: t('calendar.sprint_end', { name: s.name ?? '' }), id: s.id + '_e', ruta: rutaDeSprint(s) } : null,
      ].filter(Boolean) as CalendarEvent[])),
  })

  // Ausencias
  const { data: absences = [], isError: absencesError, error: absencesErr, refetch: refetchAbsences } = useQuery<CalendarEvent[]>({
    queryKey: ['cal-absences', year, month, lang],
    queryFn: () => absencesApi.list({ date_from: dateFrom, date_to: dateTo, limit: CALENDAR_ABSENCES_LIMIT })
      // Una ausencia ocupa todos sus días del mes, no sólo el primero (revisión 2026-11).
      .then(r => r.data.flatMap((a): CalendarEvent[] => {
        if (!a.start_date) return []
        return diasDelMes(a.start_date, a.end_date || a.start_date, dateFrom, dateTo).map(date => ({
          date, type: 'absence', id: `${a.id}_${date}`, ficha: a.user_id ? { tipo: 'persona', id: a.user_id } : undefined,
          title: t('calendar.absence_title', { user: a.user_name || t('calendar.team'), type: a.type_label || t('calendar.type_absence') }) }))
      })),
  })

  // Estancias en cliente (agenda de campo FDE): solo con `fde.trabajo`; sin ella no se consulta.
  const { data: estancias = [], isError: estanciasError, error: estanciasErr, refetch: refetchEstancias } = useQuery<CalendarEvent[]>({
    queryKey: ['cal-estancias', year, month],
    enabled: verEstancias,
    queryFn: () => fdeApi.estancias({ desde: dateFrom, hasta: dateTo })
      .then(filas => filas.flatMap(e => diasDelMes(e.desde, e.hasta || e.desde, dateFrom, dateTo).map((date): CalendarEvent => ({
        date, type: 'estancia', id: `${e.codigo}_${date}`, ruta: '/fde',
        title: `${e.usuario ?? t('calendar.team')} · ${e.cliente ?? ''}` })))),
  })
  const errorDeCarga = tasksError ? { e: tasksErr, r: refetchTasks }
    : milestonesError ? { e: milestonesErr, r: refetchMilestones }
    : sprintsError ? { e: sprintsErr, r: refetchSprints }
    : absencesError ? { e: absencesErr, r: refetchAbsences }
    : estanciasError ? { e: estanciasErr, r: refetchEstancias } : null

  // Todos los eventos del mes
  const allEvents = [...tasks, ...milestones, ...sprints, ...absences, ...(verEstancias ? estancias : [])]
    .filter(e => e.date && e.date.startsWith(`${year}-${String(month+1).padStart(2,'0')}`))
    .filter(e => filter === 'all' || e.type === filter)

  // Agrupar por día
  const eventsByDay: Record<number, CalendarEvent[]> = {}
  allEvents.forEach(e => {
    const day = parseInt(e.date.split('-')[2])
    if (!eventsByDay[day]) eventsByDay[day] = []
    eventsByDay[day].push(e)
  })

  const daysInMonth  = getDaysInMonth(year, month)
  const firstDay     = getFirstDayOfMonth(year, month)
  const today        = now.getDate()
  const isCurrentMonth = now.getFullYear() === year && now.getMonth() === month

  const prevMonth = () => { if (month === 0) { setYear(y => y-1); setMonth(11) } else setMonth(m => m-1) }
  const nextMonth = () => { if (month === 11) { setYear(y => y+1); setMonth(0) } else setMonth(m => m+1) }

  const cells = []
  for (let i = 0; i < firstDay; i++) cells.push(null)
  for (let d = 1; d <= daysInMonth; d++) cells.push(d)

  return (
    <PageShell>
      <PageHeader icon={<Calendar />} title={t('nav.calendar')} subtitle={t('calendar.subtitle')} showListExport={false} />

      {errorDeCarga && <EstadoDeError error={errorDeCarga.e} onReintentar={() => { void errorDeCarga.r() }} />}

      {/* Controles */}
      <div className="cal-controls">
        <div className="u-row-center-8">
          <IconButton onClick={prevMonth} ariaLabel={t('calendar.prev_month')}><ChevronLeft size={16} aria-hidden="true" /></IconButton>
          <div className="cal-month-label" aria-live="polite">{monthLabel}</div>
          <IconButton onClick={nextMonth} ariaLabel={t('calendar.next_month')}><ChevronRight size={16} aria-hidden="true" /></IconButton>
          <Button size="sm" variant="secondary" onClick={() => { setYear(now.getFullYear()); setMonth(now.getMonth()) }}>
            {t('calendar.today')}
          </Button>
        </div>

        {/* Filtro por tipo */}
        <div className="u-row-center-8">
          <Select label={t('calendar.filter_label')} placeholder={false} id={`${idFiltro}-tipo`} value={filter} onChange={e => setFilter(e.target.value as 'all' | EventType)}>
            <option value="all">{t('calendar.filter_all')}</option>
            {tipos.map(k => <option key={k} value={k}>{t(EVENT_TYPES[k].labelKey)}</option>)}
          </Select>
        </div>
      </div>

      {/* Leyenda */}
      <div className="cal-legend">
        {tipos.map(k => (
          <span key={k} className="cal-legend__item">
            <span className="cal-legend__dot" style={evColor(EVENT_TYPES[k].color)} aria-hidden="true" />
            {t(EVENT_TYPES[k].labelKey)}
          </span>
        ))}
        <span className="cal-legend__count">
          {t('calendar.events_this_month', { count: allEvents.length })}
        </span>
      </div>

      {/* Cabecera días */}
      <div className="cal-grid cal-grid--head">
        {weekdays.map((d, i) => (
          <div key={i} className="cal-weekday">
            <abbr title={d.long}>{d.short}</abbr>
          </div>
        ))}
      </div>

      {/* Grid del calendario */}
      <div className="cal-grid">
        {cells.map((day, i) => {
          if (day === null) return <div key={`empty-${i}`} className="cal-empty" />
          const isToday = isCurrentMonth && day === today
          const dayEvents = eventsByDay[day] || []
          return (
            <div key={day} className={`ds-card ds-card--compacto cal-day${isToday ? ' cal-day--today' : ''}`} aria-current={isToday ? 'date' : undefined}>
              <div className="cal-day__num">{day}</div>
              <div className="cal-day__events">
                {dayEvents.slice(0, 3).map(e => <Evento key={e.id} evento={e} />)}
                {dayEvents.length > 3 && (
                  <Pulsable className="cal-more" onClick={() => setDia(day)}>{t('calendar.more_count', { count: dayEvents.length - 3 })}</Pulsable>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {dia !== null && (
        <Modal open size="sm" onClose={() => setDia(null)} title={fmtDate(`${dateFrom.slice(0, 8)}${String(dia).padStart(2, '0')}`)}>
          <div className="ds-stack-sm">
            {(eventsByDay[dia] ?? []).map(e => <Evento key={e.id} evento={e} alAbrir={() => setDia(null)} entero />)}
          </div>
        </Modal>
      )}
    </PageShell>
  )
}
