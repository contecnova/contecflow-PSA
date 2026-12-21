import { useAppLang } from '../i18n/AppLangContext'
import { type CSSProperties, useState, useMemo, useId } from 'react'
import { useToast } from '../context/ToastContext'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { imputationsApi, tasksApi, aiCopilotApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { AnomaliasDeImputacion } from '../services/api/tipos-analitica'
import type { Imputacion, ResumenSemanal, SesionDeCronometro } from '../services/api/tipos-personas'
import { queueImputation } from '../services/offlineQueue'
import { Button, Card, Drawer, EmptyState, IconButton, Page, Select, Checkbox, useErroresDeCampo, Textarea, Input } from '../components/ui'
import { AlertTriangle, CalendarClock, Check, CheckCircle2, Clock, FolderX, Lightbulb, Timer, TrendingDown, X } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { fmtDate, fmtNumber, extractErr, localeActivo } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { NOTIFICATIONS_POLL_MS, STALE_5_MIN_MS, UI_FEEDBACK_SAVED_MS } from '../constants/timings'
import { useAppT } from '../i18n/AppLangContext'
import DateInput from '../components/ui/DateInput'
import { useOrgSettings, useTono } from '../hooks/useOrgSettings'
import AvisoDeHorasExtra from '../components/horas-extra/AvisoDeHorasExtra'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import AccionesDeImputacion from '../components/partes/AccionesDeImputacion'
import './ImputarPage.css'

const HOUR_OPTIONS = [0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 8]

/** Horas escritas a mano: «2,25», «2.25» o «2». Devuelve null si no es un número entre 0 y 24. */
export function leerHoras(texto: string): number | null {
  const limpio = texto.trim().replace(',', '.')
  if (!/^\d+(\.\d+)?$/.test(limpio)) return null
  const n = Number(limpio)
  return n > 0 && n <= 24 ? Math.round(n * 100) / 100 : null
}

type TFn = (moduleOrFullKey: string, keyOrParams?: string | Record<string, unknown>) => string

interface Anomaly {
  type?: string
  date?: string
  message?: string
  suggestion?: string
  [k: string]: unknown
}
type AnomaliesData = Partial<AnomaliasDeImputacion>
type WeekData = ResumenSemanal

interface TaskOption { id: string; code?: string; title?: string }

interface WeekGridProps {
  weekData: WeekData | undefined
  anomaliesByDate: Record<string, Anomaly>
  hasAnyAnomaly: boolean
  onOpenDrawer: () => void
  elegido: string
  hoy: string
  onDia: (dia: string) => void
  t: TFn
}

function WeekGrid({ weekData, anomaliesByDate, hasAnyAnomaly, onOpenDrawer, elegido, hoy, onDia, t }: WeekGridProps) {
  const traducir = useAppT()
  const tono = useTono()
  if (!weekData) return null
  // Iniciales de lunes a viernes en el idioma activo (el 1-1-2024 fue lunes).
  const days = [0, 1, 2, 3, 4].map(i => new Intl.DateTimeFormat(localeActivo(), { weekday: 'narrow' }).format(new Date(2024, 0, 1 + i)))
  const byDay = weekData.by_day || []

  return (
    <Card className="imputar-page-tarjeta-separada">
      <div className="u-row-between-mb16">
        <h3 className="imput-title">{t('imputa_page.week_title')}</h3>
        {/* Item #48: badge global de anomalías detectadas en los últimos 30 días.
            Click → abre drawer con detalle de high_hours/gaps/closed_project. */}
        {hasAnyAnomaly && (
          <Button size="sm" variant="secondary" icon={<AlertTriangle />} onClick={onOpenDrawer}
            title={traducir('imputar.ver_anomalias_detectadas_en_tus_imputaciones')}>
            {traducir('imputar.anomalias_detectadas')}
          </Button>
        )}
      </div>
      <div className="imput-row">
        {days.map((d, i) => {
          // Compute the ISO date for this weekday from week_start to avoid index-based mapping bugs
          let dayIso = null
          if (weekData.week_start) {
            const base = new Date(weekData.week_start + 'T12:00:00')
            base.setDate(base.getDate() + i)
            dayIso = base.toISOString().split('T')[0]
          }
          const entry = dayIso ? byDay.find((e) => e.date === dayIso) : byDay[i]
          const hasHours = entry && (entry.hours ?? 0) > 0
          const dayAnomaly = dayIso ? anomaliesByDate?.[dayIso] : null
          return (
            <div key={d} className="imput-box">
              <div className="imput-box-2">{d}</div>
              {/* Auditoría 2026-08 (P1-6): <button> de verdad cuando hace algo y <div> cuando no.
                  PENDIENTE 88: cada día (hasta hoy) abre sus imputaciones; la anomalía se lee en el propio día. */}
              {(() => {
                const abre = !!dayIso && dayIso <= hoy
                const Cell = abre ? 'button' : 'div'
                const interactiveProps = abre
                  ? {
                      type: 'button' as const,
                      onClick: () => onDia(dayIso!),
                      'aria-pressed': elegido === dayIso,
                      'aria-label': [t('imputa_page.ver_dia', { fecha: fmtDate(dayIso!) }), dayAnomaly?.message].filter(Boolean).join('. '),
                    }
                  : {}
                return (
              <Cell
                {...interactiveProps}
                className={`imputar-dia${abre ? ' imputar-dia--pulsable' : ''}${elegido === dayIso ? ' imputar-dia--elegido' : ''} ${dayAnomaly ? 'imputar-dia--anomalia' : hasHours ? 'imputar-dia--horas' : 'imputar-dia--vacio'}`}
                title={dayAnomaly ? dayAnomaly.message : undefined}
              >
                {hasHours ? `${fmtNumber(entry?.hours ?? 0, 2)}h` : '—'}
                {dayAnomaly && (
                  <span
                    className="imput-row-2"
                  >!</span>
                )}
              </Cell>
                )
              })()}
            </div>
          )
        })}
      </div>
      <div className="imput-row-3">
        <span>{t('imputa_page.total')}: <span className="imput-label">{fmtNumber(weekData.total_hours, 2)}h</span></span>
        <span>{t('imputa_page.capacity')}: <span className="u-text1">{weekData.capacity_hours}h</span></span>
        <span className="imput-label-2 imputar-page-carga-coloreada" style={{ '--imputar-page-color': `var(--${tono('carga', weekData.load_pct ?? 0)})` } as CSSProperties}>
          {weekData.load_pct?.toFixed(0)}{t('imputa_page.load_pct')}
        </span>
      </div>
    </Card>
  )
}


interface AnomaliesDrawerProps {
  open: boolean
  onClose: () => void
  anomaliesData: AnomaliesData | undefined
  onDia: (dia: string) => void
}

function AnomaliesDrawer({ open, onClose, anomaliesData, onDia }: AnomaliesDrawerProps) {
  const { t } = useAppLang()
  const traducir = useAppT()
  // Auditoría 2026-08 (P1-6): el panel NO se cerraba con Escape — sólo con el
  // ratón sobre el fondo o la X. <Drawer> da Escape, trampa de foco y
  // devolución del foco.
  const items: Anomaly[] = anomaliesData?.anomalies || []
  return (
    <Drawer
      open={open}
      onClose={onClose}
      ariaLabel={traducir('imputar.anomalias_en_imputaciones')}
      variant="borde"
      zIndex={1000}
      backdrop="var(--overlay-soft)"
      className="imputar-page-cajon"
    >
        <div className="u-row-between">
          <h3 className="imput-title-2">
            {traducir('imputar.anomalias_en_imputaciones_2')}
          </h3>
          <IconButton onClick={onClose} ariaLabel={t('pagina_imput.cerrar')} data-cierra-dialogo="">
            <X size={16} />
          </IconButton>
        </div>
        <div className="u-text3-sm">
          {t('pagina_imput.periodo_resumen', { desde: anomaliesData?.period?.from ? fmtDate(anomaliesData.period.from) : '', hasta: anomaliesData?.period?.to ? fmtDate(anomaliesData.period.to) : '', n: anomaliesData?.total_entries ?? 0 })}
        </div>
        {items.length === 0 ? (
          <EmptyState icon={<CheckCircle2 />} title={traducir('imputar.sin_anomalias_detectadas')} />
        ) : items.map((a: Anomaly, idx: number) => (
          <div key={idx} className="ds-card ds-card--compacto">
            <div className="imput-box-4">
              {a.type === 'high_hours' ? <CalendarClock size={14} aria-hidden /> : a.type === 'gap' ? <TrendingDown size={14} aria-hidden /> : <FolderX size={14} aria-hidden />}
              {a.type === 'high_hours'
                ? t('pagina_imput.dia_con_muchas_horas', { date: a.date ? fmtDate(a.date) : '' })
                : a.type === 'gap'
                  ? t('pagina_imput.periodo_sin_imputaciones')
                  : t('pagina_imput.proyectos_cerrados')}
            </div>
            <div className="imput-box-5">
              {a.message}
            </div>
            {a.suggestion && (
              <div className="u-text2-sm imput-sugerencia">
                <Lightbulb size={14} aria-hidden /><span>{a.suggestion}</span>
              </div>
            )}
            {a.date && (
              <Button size="sm" variant="secondary" icon={<CalendarClock />} onClick={() => onDia(a.date!)}>
                {t('imputa_page.ver_dia', { fecha: fmtDate(a.date) })}
              </Button>
            )}
          </div>
        ))}
    </Drawer>
  )
}

export default function ImputarPage(): JSX.Element {
  const idCampo = useId()
  const traducir = useAppT()
  const t = useAppT()
  const { user } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const today = new Date().toISOString().split('T')[0]

  const [form, setForm] = useState({
    project_id: '',
    task_id: '',
    date: today,
    hours: 0,
    description: '',
    is_billable: false,
  })
  const jornada = useOrgSettings().working_hours_per_day || 8
  // Horas escritas a mano (los botones son atajos). Coma o punto; >0 y ≤24.
  const [horasEscritas, setHorasEscritas] = useState('')
  const horasLeidas = leerHoras(horasEscritas)
  const [saved, setSaved] = useState(false)
  const [duplicateError, setDuplicateError] = useState<string | null>(null)
  const [forceDuplicate, setForceDuplicate] = useState(false)

  // 23-11-2026 (04 A8): lista compartida de proyectos.
  const { data: projects = [] } = useListaDeProyectos()

  const { data: tasks = [] } = useQuery<TaskOption[]>({
    queryKey: ['tasks-my', form.project_id],
    // Auditoría 2026-11 (#25): `GET /tasks` no tiene filtro `assigned_to` (lo ignoraba y salían
    // todas las tareas del proyecto); el suyo es `assigned_to_me`, como en TimerPage.
    queryFn: () => tasksApi.list({ project_id: form.project_id, assigned_to_me: true }).then(r => r.data),
    enabled: !!form.project_id,
  })

  const { data: weekData } = useQuery<WeekData>({
    queryKey: ['my-week'],
    queryFn: () => imputationsApi.myWeek({}).then(r => r.data),
  })

  const { data: activeTimer } = useQuery<SesionDeCronometro | null>({
    queryKey: ['timer-current'],
    // accesorio: el aviso del cronómetro se sondea cada pocos segundos; un fallo suelto no merece un toast cada vez.
    queryFn: () => imputationsApi.timerCurrent().then(r => r.data).catch(() => null),
    refetchInterval: NOTIFICATIONS_POLL_MS,
  })

  const { data: todayImputations = [] } = useQuery<Imputacion[]>({
    queryKey: ['imputations-today'],
    queryFn: () => imputationsApi.list({ date_from: today, date_to: today, user_id: user?.id }).then(r => r.data),
  })
  // PENDIENTE 88: la lista de abajo es la del día elegido (en el formulario, la semana o una anomalía).
  const dia = form.date || today
  const { data: delDiaElegido = [] } = useQuery<Imputacion[]>({
    queryKey: ['imputations-today', dia],
    queryFn: () => imputationsApi.list({ date_from: dia, date_to: dia, user_id: user?.id }).then(r => r.data),
    enabled: dia !== today,
  })
  const imputaciones = dia === today ? todayImputations : delDiaElegido

  // Item #48: anomalías de imputación del propio user (últimos 30 días).
  // Heurística + estadística (mean + 2σ con n≥7). Solo se invoca si hay user.
  const { data: anomaliesData } = useQuery<AnomaliesData>({
    queryKey: ['ai-timesheet-anomalies', user?.id],
    queryFn: () =>
      user?.id
        ? aiCopilotApi.timesheetSuggestions(user.id)
            .then(r => r.data)
            .catch(() => ({ anomalies: [] })) // accesorio: heurística suave de ayuda; sin ella la imputación funciona igual
        : Promise.resolve({ anomalies: [] }),
    enabled: !!user?.id,
    staleTime: STALE_5_MIN_MS,  // 5 min — heurística suave, no refrescar agresivamente
  })

  // Map ISO date → high_hours anomaly para badge inline en WeekGrid.
  const anomaliesByDate = useMemo(() => {
    const out: Record<string, Anomaly> = {}
    for (const a of (anomaliesData?.anomalies || [])) {
      if (a?.type === 'high_hours' && a?.date) out[a.date] = a
    }
    return out
  }, [anomaliesData])

  const hasAnyAnomaly = (anomaliesData?.anomalies?.length || 0) > 0

  const [anomaliesDrawerOpen, setAnomaliesDrawerOpen] = useState(false)
  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="imput-horas-error" role="alert">{campos.de(k)}</div> : null

  const { mutate, isPending } = useMutation({
    mutationFn: (data: Record<string, unknown>) => imputationsApi.create(data),
    onMutate: () => campos.limpiar(),
    onSuccess: () => {
      setSaved(true)
      setDuplicateError(null)
      setForceDuplicate(false)
      setTimeout(() => setSaved(false), UI_FEEDBACK_SAVED_MS)
      setForm(f => ({ ...f, task_id: '', hours: 0, description: '' })); setHorasEscritas('')
      qc.invalidateQueries({ queryKey: ['my-week'] })
      qc.invalidateQueries({ queryKey: ['imputations-today'] })
      qc.invalidateQueries({ queryKey: ['dash-hours-week'] })
      qc.invalidateQueries({ queryKey: ['timesheets-mine'] })
      qc.invalidateQueries({ queryKey: ['timesheets-pending'] })
      qc.invalidateQueries({ queryKey: ['timesheets-team'] })
    },
    onError: (e: unknown) => {
      const err = e as { response?: { status?: number } }
      if (err?.response?.status === 409) {
        // 23-11-2026: texto del servidor ya traducido por extractErr (antes `data.detail` crudo).
        setDuplicateError(extractErr(e, t('pagina_imput.ya_existe_una_imputacion_para_esta')))
      } else if (!campos.recoger(e)) {
        toast.error(extractErr(e, t('common.error') || GENERIC_ERROR_FALLBACK))
      }
    },
  })

  // Offline-aware submit: if offline, queue to IndexedDB instead
  const handleSubmit = async () => {
    if (!canSubmit) return
    if (!navigator.onLine) {
      try {
        await queueImputation(form)
        setSaved(true)
        setTimeout(() => setSaved(false), UI_FEEDBACK_SAVED_MS)
        setForm(f => ({ ...f, task_id: '', hours: 0, description: '' })); setHorasEscritas(''); setHorasEscritas('')
        toast.success(t('pagina_imput.sin_conexion_la_imputacion_se_sincronizara'))
      } catch {
        toast.error(t('imputa_page.offline_error'))
      }
      return
    }
    mutate({ ...form, force_duplicate: forceDuplicate })
  }

  const set = (k: string) => (v: unknown) => {
    campos.limpiar(k)
    setForm(f => ({ ...f, [k]: v }))
    if (k === 'task_id' || k === 'date') {
      setDuplicateError(null)
      setForceDuplicate(false)
    }
  }
  const suma = (lista: Imputacion[]) => lista.reduce((s, i) => s + i.hours, 0)
  const todayHours = suma(todayImputations)
  const horasDelDia = suma(imputaciones)
  const canSubmit = form.project_id && form.hours > 0 && form.date

  return (
    <Page
      icon={<Clock size={18} />}
      title={t('imputa_page.title')}
      subtitle={t('imputa_page.subtitle', { date: fmtDate(today), hours: fmtNumber(todayHours, 2) })}
    >

      {activeTimer && (
        <div className="imput-row-4">
          <Timer size={16} className="imput-label-3" aria-hidden />
          {t('imputa_page.timer_running')}
          {activeTimer.total_elapsed_seconds != null && (
            <span className="imput-label-4">
              · {Math.floor(activeTimer.total_elapsed_seconds / 3600)}h {Math.floor((activeTimer.total_elapsed_seconds % 3600) / 60)}m
            </span>
          )}
          <Link to="/timer" className="imput-link">
            {t('imputa_page.timer_link')}
          </Link>
        </div>
      )}

      <Card>
        {/* Project */}
        <div className="u-mb-20">
          <Select label={<>{t('imputa_page.project_label')}<span className="u-danger">*</span></>} placeholder={false} id={`${idCampo}-1`}
            value={form.project_id}
            onChange={e => {
              const id = e.target.value
              set('project_id')(id)
              // Facturable, lo que diga el proyecto; la persona lo puede cambiar (decisión del 16-12-2026).
              set('is_billable')(!!projects.find(p => p.id === id)?.is_billable)
            }}
          >
            <option value="">{t('imputa_page.project_placeholder')}</option>
            {projects.map(p => (
              <option key={p.id} value={p.id}>{p.code} — {p.name}</option>
            ))}
          </Select>
          {msg('project_id')}
        </div>

        {/* Task */}
        <div className="u-mb-20">
          <Select label={t('imputa_page.task_label')} placeholder={false} id={`${idCampo}-2`}
            value={form.task_id}
            onChange={e => set('task_id')(e.target.value)}
            disabled={!form.project_id}
          >
            <option value="">{t('imputa_page.task_none')}</option>
            {tasks.map(t => (
              <option key={t.id} value={t.id}>{t.code} — {t.title}</option>
            ))}
          </Select>
          {msg('task_id')}
        </div>

        {/* Date */}
        <div className="u-mb-20">
          <DateInput label={<>{t('imputa_page.date_label')}<span className="u-danger">*</span></>} id={`${idCampo}-3`}
            value={form.date}
            onChange={e => set('date')(e.target.value)}
            max={today}
          />
          {msg('date')}
        </div>

        {/* Hours */}
        <div className="u-mb-20">
          <label className="imput-label-5">
            {t('imputa_page.hours_label')} <span className="u-danger">*</span>
          </label>
          {/* 16-11-2026: los botones son atajos; la cantidad también se escribe
              a mano (coma o punto, en cuartos de hora como mínimo). */}
          <div className="imput-row-5">
            {HOUR_OPTIONS.map(h => (
              <Button key={h} size="sm" variant={form.hours === h ? 'primary' : 'secondary'}
                onClick={() => { set('hours')(h); setHorasEscritas('') }}>
                {`${fmtNumber(h, 1)}h`}
              </Button>
            ))}
            <Input
              inputClassName="ds-input imput-horas-a-mano"
              type="text"
              inputMode="decimal"
              aria-label={t('imputa_page.horas_a_mano')}
              placeholder={t('imputa_page.horas_a_mano')}
              value={horasEscritas}
              onChange={e => {
                const v = e.target.value
                setHorasEscritas(v)
                const n = leerHoras(v)
                set('hours')(n ?? 0)
              }}
            />
          </div>
          {horasEscritas !== '' && horasLeidas === null && (
            <div className="imput-horas-error" role="alert">{t('imputa_page.horas_invalidas')}</div>
          )}
          {msg('hours')}
          {form.hours > 0 && (
            <div className="imput-box-6">
              {dia === today ? t('imputa_page.total_today') : t('imputa_page.total_del_dia', { fecha: fmtDate(dia) })}: <span className={`imput-label-2 ${horasDelDia + form.hours > jornada ? 'imputar-page-texto-aviso' : 'imputar-page-texto-principal'}`}>
                {fmtNumber(horasDelDia + form.hours, 2)}h
              </span> / {fmtNumber(jornada, 2)}h
            </div>
          )}
          {/* 18-11-2026: horas fuera de horario sin autorizar (control de horas extra). */}
          <AvisoDeHorasExtra fecha={form.date} horas={form.hours} />
        </div>

        {/* Description */}
        <div className="u-mb-20">
          <Textarea label={t('imputa_page.description_label')} id={`${idCampo}-4`} value={form.description} onChange={e => set('description')(e.target.value)} placeholder={t('imputa_page.description_placeholder')} rows={3} />
          {msg('description')}
        </div>

        {/* Billable toggle */}
        <div className="imput-box-7">
          <label className="imput-label-7">
            <Checkbox
              checked={form.is_billable}
              aria-label={t('imputa_page.billable_label')}
              onChange={(_, e) => set('is_billable')(e.target.checked)}
              className="imput-input-4"
            />
            <div aria-hidden="true" className={`imput-box-8 ${form.is_billable ? 'imputar-page-interruptor-activo' : 'imputar-page-interruptor-inactivo'}`}>
              <div className={`imput-card-2 ${form.is_billable ? 'imputar-page-interruptor-pomo-derecha' : 'imputar-page-interruptor-pomo-izquierda'}`} />
            </div>
            <span className={`imput-label-8 ${form.is_billable ? 'imputar-page-facturable-si' : 'imputar-page-facturable-no'}`}>
              {t('imputa_page.billable_label')}
            </span>
            {form.is_billable && (
              <span className="imput-card-3">
                {t('imputa_page.billable_badge')}
              </span>
            )}
          </label>
        </div>

        {/* Duplicate error panel */}
        {duplicateError && (
          <div className="imput-card-4">
            <div className="imput-box-9">
              <AlertTriangle size={14} aria-hidden /><span>{duplicateError}</span>
            </div>
            <Checkbox
              checked={forceDuplicate}
              label={traducir('imputar.permitir_imputacion_duplicada_y_avisar_al_manager')}
              onChange={marcado => setForceDuplicate(marcado)}
            />
          </div>
        )}

        <div className="imput-enviar">
          <Button
            onClick={handleSubmit}
            disabled={!canSubmit || (!!duplicateError && !forceDuplicate)}
            loading={isPending}
            icon={saved ? <Check /> : <Clock />}
          >
            {saved ? t('imputa_page.saved') : isPending ? t('imputa_page.saving') : navigator.onLine ? t('imputa_page.submit') : t('imputa_page.submit_offline')}
          </Button>
        </div>
      </Card>

      {/* Imputaciones del día elegido */}
      {(imputaciones.length > 0 || dia !== today) && (
        <Card className="imputar-page-tarjeta-separada">
          <h3 className="imput-title-3">{dia === today ? t('imputa_page.today_entries') : t('imputa_page.entradas_del_dia', { fecha: fmtDate(dia) })}</h3>
          {imputaciones.length === 0 && <EmptyState compacto title={t('imputa_page.dia_sin_entradas')} />}
          {imputaciones.map(imp => (
            <div key={imp.id} className="imput-card-5">
                <div className="imput-row-7">
                  <div>
                    <span className="u-600"><EnlaceAFicha tipo="proyecto" id={imp.project?.id} codigo={imp.project?.code} nombre={imp.project?.name} /></span>
                    {imp.task && <span className="imput-label-12">· <EnlaceAFicha tipo="tarea" id={imp.task.id} codigo={imp.task.code} nombre={imp.task.title} /></span>}
                    {imp.description && <span className="imput-label-13">· {imp.description}</span>}
                    {imp.is_billable && (
                      <span className="imput-card-6">
                        {t('imputa_page.billable_badge')}
                      </span>
                    )}
                  </div>
                  <div className="u-row-center-8">
                    <span className="imput-label-14">{imp.hours}h</span>
                    <AccionesDeImputacion imputacion={imp} />
                  </div>
                </div>
            </div>
          ))}
          <div className="imput-row-8">
            {t('imputa_page.total')}: <span className="imput-label-15">{fmtNumber(horasDelDia, 2)}h</span>
          </div>
        </Card>
      )}

      <WeekGrid
        weekData={weekData}
        anomaliesByDate={anomaliesByDate}
        hasAnyAnomaly={hasAnyAnomaly}
        onOpenDrawer={() => setAnomaliesDrawerOpen(true)}
        elegido={dia}
        hoy={today}
        onDia={set('date')}
        t={t}
      />
      <AnomaliesDrawer
        open={anomaliesDrawerOpen}
        onClose={() => setAnomaliesDrawerOpen(false)}
        anomaliesData={anomaliesData}
        onDia={d => { set('date')(d); setAnomaliesDrawerOpen(false) }}
      />
    </Page>
  )
}
