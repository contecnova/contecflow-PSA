/**
 * NexusAgentPage — el agente que ejecuta instrucciones en lenguaje natural.
 *
 * 16-11-2026: título = el del menú; tarjetas con Card/Section del kit (antes
 * cajas propias); ejemplos y herramientas con iconos lucide en vez de emojis;
 * las herramientas ya no enseñan su nombre técnico (search_projects…), solo la
 * descripción traducida; el proveedor sintético del servidor ya no enseña
 * "(.env)": se dice en llano que lo configura el administrador; estados con
 * StatusBadge; fechas con fmtDateTime según idioma; vacío con icono lucide;
 * campo de instrucción con ds-input.
 *
 * 23-11-2026 (auditoría 22-11-2026, A7): aprobación humana. Las escrituras que
 * el agente propone sin «permitir escritura» quedan pendientes; aquí se ven en
 * la bandeja «Pendientes de tu aprobación» y en el resultado, con los datos que
 * se enviarán, y se aprueban o rechazan paso a paso
 * (`POST /ai/agent/{id}/steps/{step_id}/approve|reject`). El servidor ejecuta
 * exactamente la herramienta y los argumentos guardados, con los permisos de
 * quien aprueba, y lo audita.
 *
 * 30-11-2026 (F4 del gestor documental): las citas que devuelven `buscar_documentos` y
 * `preguntar_documentos` salen bajo el resultado; cada una con `enlace` lleva a su sitio
 * (documento y página, artículo de la KB, página de la wiki, lección o página del cuaderno), y cada
 * `[n]` del texto lleva a la cita n.
 * F5: el servidor numera las citas en UNA serie por ejecución; aquí se juntan las de todos los pasos (también los
 * del directo) en un solo mapa por `n`.
 */
import React, { useState, useRef, useCallback, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import type { ReactNode } from 'react'
import { extractErr, fmtDateTime } from '../utils/helpers'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation } from '@tanstack/react-query'
import { confirmar } from '../context/ConfirmContext'
import { aiProvidersApi, nexusAgentApi, apiStream } from '../services/api'
import type { EjecucionDelAgente, EjecucionDelAgenteResumen, PasoDelAgente } from '../services/api/tipos-analitica'
import { AvisoDeConfiguracion, usePuedeConfigurar, Button, Card, Checkbox, EmptyState, Pulsable, Section, Spinner, Textarea, Cargando } from '../components/ui'
import StatusBadge from '../components/ui/StatusBadge'
import type { StatusBadgeKind } from '../components/ui/StatusBadge'
import MarkdownText from '../components/ui/MarkdownText'
import { FilaDeMensaje } from '../components/chat'
import { CitaConEnlace } from '../components/documentos/comun'
import type { Cita } from '../services/api/documentosGestor'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import {
  Activity, AlarmClock, AlertTriangle, BarChart3, Bot, Check, ChevronRight, Clock, FolderSearch, History, LayoutDashboard,
  ListPlus, Pencil, Play, Repeat, Search, ShieldAlert, ShieldQuestion, Ticket, TrendingUp, Users, Wallet, Wrench, X, Zap,
} from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import useMediaQuery from '../hooks/useMediaQuery'
import { hasta } from '../components/ui/puntosDeCorte'
import { POLL_JOB_STATUS_MS } from '../constants/timings'
import './NexusAgentPage.css'

const STATUS_KIND: Record<string, StatusBadgeKind> = {
  done: 'success',
  failed: 'danger',
  running: 'warning',
  pending: 'neutral',
  queued: 'neutral',
  awaiting_approval: 'warning',
}
// Tools alineados con los nombres reales del backend (AGENT_TOOLS en
// app/services/ai_chat/tool_execution_service.py). Antes los 10 mostrados
// aquí no coincidían con los 37 reales del backend → user confundido.
const TOOLS: { icon: ReactNode; name: string; desc: string }[] = [
  { icon: <FolderSearch size={14} />,    name: 'search_projects',       desc: 'nexusagent.herramienta_search_projects' },
  { icon: <Activity size={14} />,        name: 'get_project_status',    desc: 'nexusagent.herramienta_get_project_status' },
  { icon: <LayoutDashboard size={14} />, name: 'get_dashboard_summary', desc: 'nexusagent.herramienta_get_dashboard_summary' },
  { icon: <Wallet size={14} />,          name: 'get_budget_status',     desc: 'nexusagent.herramienta_get_budget_status' },
  { icon: <AlertTriangle size={14} />,   name: 'get_project_risks',     desc: 'nexusagent.herramienta_get_project_risks' },
  { icon: <AlarmClock size={14} />,      name: 'get_overdue_tasks',     desc: 'nexusagent.herramienta_get_overdue_tasks' },
  { icon: <Ticket size={14} />,          name: 'get_open_tickets',      desc: 'nexusagent.herramienta_get_open_tickets' },
  { icon: <Users size={14} />,           name: 'get_users_list',        desc: 'nexusagent.herramienta_get_users_list' },
  { icon: <Clock size={14} />,           name: 'get_imputations',       desc: 'nexusagent.herramienta_get_imputations' },
  { icon: <TrendingUp size={14} />,      name: 'get_profitability',     desc: 'nexusagent.herramienta_get_profitability' },
  { icon: <ListPlus size={14} />,        name: 'create_task',           desc: 'nexusagent.herramienta_create_task' },
  { icon: <Pencil size={14} />,          name: 'update_task',           desc: 'nexusagent.herramienta_update_task' },
  { icon: <ShieldAlert size={14} />,     name: 'create_risk',           desc: 'nexusagent.herramienta_create_risk' },
  { icon: <Repeat size={14} />,          name: 'reassign_tickets',      desc: 'nexusagent.herramienta_reassign_tickets' },
  { icon: <Search size={14} />,          name: 'search_all',            desc: 'nexusagent.herramienta_search_all' },
]
const EXAMPLES: { icon: ReactNode; text: string }[] = [
  { icon: <BarChart3 size={14} />,     text: 'nexusagent.ejemplo_1' },
  { icon: <AlertTriangle size={14} />, text: 'nexusagent.ejemplo_2' },
  { icon: <ListPlus size={14} />,      text: 'nexusagent.ejemplo_3' },
  { icon: <Users size={14} />,         text: 'nexusagent.ejemplo_4' },
  { icon: <Ticket size={14} />,        text: 'nexusagent.ejemplo_5' },
  { icon: <TrendingUp size={14} />,    text: 'nexusagent.ejemplo_6' },
]



/** Un paso que el agente ejecuto: el del detalle (`/ai/agent/{id}`) o el del flujo SSE. */
type PasoDeAgente = Partial<PasoDelAgente>

/** Lo que se pinta como resultado: la ejecución en cola, su detalle o el final del flujo. */
type ResultadoDeAgente = Omit<Partial<EjecucionDelAgente>, 'steps'> & { steps?: PasoDeAgente[] }

/** Un evento del flujo SSE del agente. Los cuatro tipos llevan campos
 *  distintos, y por eso la union esta discriminada por `type`: sin eso el
 *  codigo tendria que confiar en que el campo que lee existe en el evento que
 *  llego. */
type EventoDeAgente =
  | { type: 'token'; text: string }
  | { type: 'step'; step?: number; tool?: string; output?: string }
  | { type: 'done'; result?: string; steps?: PasoDeAgente[] }
  // 19-11-2026: `code`/`params` cuando el corte tiene causa (tope de gasto de IA de la empresa).
  | { type: 'error'; message?: string; code?: string; params?: Record<string, string | number> }

/** Paso pendiente de aprobación humana: el servidor lo marca con `requires_approval` y `is_approved` null. */
const estaPendiente = (p: PasoDeAgente) => !!p.id && !!p.requires_approval && p.is_approved == null

function StepBadge({ step, ejecucionId, onDecidido }: { step: PasoDeAgente; ejecucionId?: string; onDecidido?: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const herramienta = TOOLS.find(x => x.name === step.tool)
  const pendiente = estaPendiente(step) && !!ejecucionId
  const decidir = useMutation({
    mutationFn: (aprobar: boolean) => (aprobar ? nexusAgentApi.approveStep : nexusAgentApi.rejectStep)(ejecucionId as string, step.id as string).then(r => r.data),
    onSuccess: d => {
      if (d.approved) toast.success(t('nexusagent.aprobacion_aprobada'))
      else toast.info(t('nexusagent.aprobacion_rechazada'))
      onDecidido?.()
    },
    onError: e => toast.error(extractErr(e, t('nexusagent.error_agente'))),
  })
  const aprobar = async () => {
    if (await confirmar({ title: t('nexusagent.aprobacion_aprobar'), message: t('nexusagent.aprobacion_confirmar') })) decidir.mutate(true)
  }
  const salida = typeof step.output === 'string' ? step.output : JSON.stringify(step.output ?? '', null, 2)
  if (pendiente) {
    return (
      <div className="nexus-paso nexus-paso--pendiente">
        <span className="nexus-paso__num">{step.step}</span>
        <div className="u-flex1-min0">
          <div className="nexus-paso__herramienta">
            <ShieldQuestion size={14} aria-hidden />
            {t('nexusagent.aprobacion_paso')}: {herramienta ? t(herramienta.desc) : step.tool}
          </div>
          <div className="nexus-etiqueta">{t('nexusagent.aprobacion_argumentos')}</div>
          <pre className="nexus-paso__datos u-mono">{JSON.stringify(step.input ?? {}, null, 2)}</pre>
          <div className="nexus-paso__acciones">
            <Button size="sm" icon={<Check />} loading={decidir.isPending && decidir.variables === true}
              disabled={decidir.isPending} onClick={aprobar}>{t('nexusagent.aprobacion_aprobar')}</Button>
            <Button size="sm" variant="secondary" icon={<X />} loading={decidir.isPending && decidir.variables === false}
              disabled={decidir.isPending} onClick={() => decidir.mutate(false)}>{t('nexusagent.aprobacion_rechazar')}</Button>
          </div>
        </div>
      </div>
    )
  }
  return (
    <div className="nexus-paso">
      <span className="nexus-paso__num">{step.step}</span>
      <div className="u-flex1-min0">
        <div className="nexus-paso__herramienta">
          {herramienta ? <>{herramienta.icon}{t(herramienta.desc)}</> : <><Wrench size={14} />{step.tool}</>}
          {step.requires_approval && step.is_approved != null && (
            <StatusBadge kind={step.is_approved ? 'success' : 'neutral'} caps={false}>
              {t(step.is_approved ? 'nexusagent.aprobacion_estado_aprobado' : 'nexusagent.aprobacion_estado_rechazado')}
            </StatusBadge>
          )}
        </div>
        {step.output != null && step.output !== '' && (
          salida.length > CORTE_DE_SALIDA
            ? (
              <details className="nexus-paso__salida">
                <summary>{salida.slice(0, CORTE_DE_SALIDA)}…</summary>
                <pre className="nexus-paso__datos u-mono">{salida}</pre>
              </details>
            )
            : <div className="nexus-paso__salida">{salida}</div>
        )}
      </div>
    </div>
  )
}

/** Con más texto, la salida de un paso se pliega y se abre entera. */
const CORTE_DE_SALIDA = 120

type CitaDeNexus = Partial<Cita> & { n: number }
const HERRAMIENTAS_DE_DOCUMENTOS = new Set(['buscar_documentos', 'preguntar_documentos'])

/** Las citas de los pasos de documentos (`citas` de preguntar, `resultados` de buscar) de TODA la ejecución en un
 *  solo mapa por número. F5: el servidor numera en una sola serie por ejecución (el mismo fragmento repite número),
 *  así que `[n]` del texto final es la cita n venga del paso que venga; si un paso trae más datos de la misma
 *  cita (extracto, enlace…), se completan. Acepta varias listas de pasos (los del resultado y los del directo). */
function citasDeLosPasos(...listas: (PasoDeAgente[] | undefined)[]): CitaDeNexus[] {
  const porNumero = new Map<number, CitaDeNexus>()
  for (const p of listas.flatMap(l => l ?? [])) {
    if (!p.tool || !HERRAMIENTAS_DE_DOCUMENTOS.has(p.tool)) continue
    let salida: unknown = p.output
    if (typeof salida === 'string') { try { salida = JSON.parse(salida) } catch { continue } }
    const o = (salida && typeof salida === 'object' ? salida : {}) as { citas?: unknown; resultados?: unknown }
    const lista = Array.isArray(o.citas) ? o.citas : Array.isArray(o.resultados) ? o.resultados : []
    for (const c of lista as CitaDeNexus[]) {
      if (!c || typeof c.n !== 'number') continue
      const previa = porNumero.get(c.n)
      if (!previa) { porNumero.set(c.n, c); continue }
      // Completa lo que faltaba sin pisar lo que ya había.
      const completa: Record<string, unknown> = { ...previa }
      for (const [k, v] of Object.entries(c)) if ((completa[k] === undefined || completa[k] === null || completa[k] === '') && v != null) completa[k] = v
      porNumero.set(c.n, completa as CitaDeNexus)
    }
  }
  return [...porNumero.values()].sort((a, b) => a.n - b.n)
}

/** Quita la marca de markdown para la vista previa de una línea. */
const sinMarkdown = (texto = '') => texto.replace(/[*_`#>]+/g, '').replace(/\s+/g, ' ').trim()

/** Una ejecución del historial. */
function FilaDeHistorial({ ejecucion: e, seleccionada, onAbrir }: { ejecucion: EjecucionDelAgenteResumen; seleccionada: boolean; onAbrir: () => void }) {
  const t = useAppT()
  const estado = e.status && STATUS_KIND[e.status] ? e.status : 'pending'
  const pasos = e.steps_count ?? 0
  return (
    <div role="listitem">
    <Pulsable onClick={onAbrir} aria-current={seleccionada || undefined}
      className={`nexus-hist${seleccionada ? ' nexus-hist--activa' : ''}`}>
      <span className="nexus-hist__cuerpo">
        <span className="nexus-hist__instruccion">{e.instruction}</span>
        {e.result && <span className="nexus-hist__resultado">{sinMarkdown(e.result)}</span>}
        <span className="nexus-hist__meta">
          <StatusBadge kind={STATUS_KIND[estado]} caps={false}>{t(`nexusagent.estado_${estado}`)}</StatusBadge>
          {e.created_at && <time dateTime={e.created_at}>{fmtDateTime(e.created_at)}</time>}
          {pasos > 0 && <><span aria-hidden>·</span><span>{t('nexusagent.n_pasos', { n: pasos })}</span></>}
        </span>
      </span>
      <ChevronRight size={16} aria-hidden className="nexus-hist__flecha" />
    </Pulsable>
    </div>
  )
}

export default function ContecflowAgentPage() {
  const t = useAppT()
  const puedeConfigurarIa = usePuedeConfigurar('ai-hub')
  const navegar = useNavigate()
  const isNarrow = useMediaQuery(hasta('tabletaAncha'))
  const toast = useToast()
  const [instruction, setInstruction] = useState('')
  const [result, setResult] = useState<ResultadoDeAgente | null>(null)
  const [showTools, setShowTools] = useState(false)
  // Auditoría 2026-11: las dos vías mandaban `auto_approve: true` siempre, así
  // que el agente escribía (crear, cambiar, borrar) sin que nadie lo pidiera.
  const [permitirEscritura, setPermitirEscritura] = useState(false)
  const [streaming, setStreaming] = useState(true)
  const [liveSteps, setLiveSteps] = useState<PasoDeAgente[]>([])
  const [liveText, setLiveText] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  // Citas de los documentos (F4): `[n]` del texto lleva a la cita n de la lista.
  // F5: una sola serie por ejecución; con el flujo, también los pasos que llegaron en directo.
  const citas = useMemo(() => citasDeLosPasos(result?.steps, liveSteps), [result?.steps, liveSteps])
  const irACita = (n: number) => {
    const el = document.getElementById(`nexus-cita-${n}`)
    el?.scrollIntoView?.({ block: 'nearest' })
    el?.querySelector<HTMLElement>('button')?.focus()
  }

  const { data: providers = [] } = useQuery({
    queryKey: ['ai-providers'],
    queryFn: () => aiProvidersApi.list().then(r => r.data),
  })
  const defaultProvider = providers.find(p => p.is_default) || providers[0]
  const proveedorDelServidor = defaultProvider?.source === 'env'
  const nombreProveedor = defaultProvider?.name ?? ''

  const { data: history = [], refetch } = useQuery({
    queryKey: ['agent-history'],
    queryFn: () => nexusAgentApi.history().then(r => r.data),
  })

  // Revisión 2026-11: sin streaming la ejecución se encola y vuelve «queued»;
  // antes se pintaba eso como resultado y no se volvía a preguntar. Ahora se
  // sondea su estado hasta que termina y se abre la ejecución completa.
  const [enCola, setEnCola] = useState<string | null>(null)
  useQuery({
    queryKey: ['agent-status', enCola],
    enabled: !!enCola,
    refetchInterval: POLL_JOB_STATUS_MS,
    queryFn: async () => {
      const estado = (await nexusAgentApi.status(enCola as string)).data
      if (estado?.status === 'done' || estado?.status === 'failed' || estado?.status === 'awaiting_approval') {
        setResult((await nexusAgentApi.detail(enCola as string)).data)
        setEnCola(null)
        refetch()
      }
      return estado
    },
  })
  const { mutate: run, isPending } = useMutation({
    mutationFn: (inst: string) => nexusAgentApi.run(inst, permitirEscritura).then(r => r.data),
    onSuccess: data => { setResult(data); if (data?.execution_id) setEnCola(String(data.execution_id)); refetch() },
    onError: e => toast.error(extractErr(e, t('nexusagent.error_ejecutar'))),
  })

  // El historial trae un resumen (instrucción recortada, sin pasos): se pinta
  // al momento y se sustituye por la ejecución completa en cuanto llega.
  const abrirEjecucion = (e: EjecucionDelAgenteResumen) => {
    setResult({ ...e, steps: [] })
    nexusAgentApi.detail(e.execution_id)
      .then(r => setResult(r.data))
      .catch(err => toast.error(extractErr(err, t('nexusagent.error_ejecutar'))))
  }

  // Tras aprobar o rechazar: se recarga la ejecución abierta y el historial (la bandeja sale de él).
  const recargarEjecucion = (id?: string) => {
    refetch()
    if (!id) return
    nexusAgentApi.detail(id)
      .then(r => setResult(r.data))
      .catch(err => toast.error(extractErr(err, t('nexusagent.error_ejecutar'))))
  }
  const pendientesDeAprobar = history.filter(e => e.status === 'awaiting_approval')

  const runStream = useCallback(async (inst: string) => {
    if (isStreaming) return
    setIsStreaming(true)
    setLiveSteps([])
    setLiveText('')
    setResult(null)

    const ctrl = new AbortController()
    abortRef.current = ctrl

    try {
      // apiStream: el cliente API en versión flujo (CSRF, cookies, refresco de sesión).
      const resp = await apiStream('/ai/agent/stream', {
        body: { instruction: inst, auto_approve: permitirEscritura },
        signal: ctrl.signal,
      })
      if (!resp.ok) {
        // 23-11-2026: el cuerpo del error pasa por extractErr (código traducido o detalle), no se pinta crudo.
        const err = await resp.json().catch(() => null)
        toast.error(extractErr({ response: { data: err } }, t('nexusagent.error_streaming')))
        setIsStreaming(false)
        return
      }

      if (!resp.body) {
        toast.error(t('nexusagent.error_sin_flujo'))
        setIsStreaming(false)
        return
      }
      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buf = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buf += decoder.decode(value, { stream: true })
        const lines = buf.split('\n')
        buf = lines.pop() ?? ''
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          try {
            const evt = JSON.parse(line.slice(6)) as EventoDeAgente
            if (evt.type === 'token') {
              setLiveText(prev => prev + evt.text)
            } else if (evt.type === 'step') {
              setLiveSteps(prev => [...prev, { step: evt.step, tool: evt.tool, output: evt.output }])
            } else if (evt.type === 'done') {
              setResult({ status: 'done', result: evt.result, steps: evt.steps || [] })
              refetch()
            } else if (evt.type === 'error') {
              toast.error(evt.code ? t(`err_srv.${evt.code}`, evt.params) : (evt.message || t('nexusagent.error_agente')))
            }
          } catch { /* accesorio: una línea del flujo que no es JSON válido se salta; el resto sigue llegando */ }
        }
      }
    } catch (e) {
      if ((e as { name?: string })?.name !== 'AbortError') toast.error(t('nexusagent.error_conexion'))
    } finally {
      setIsStreaming(false)
    }
  }, [isStreaming, permitirEscritura, refetch, toast, t])

  const execute = () => {
    if (!instruction.trim()) return
    setResult(null); setLiveSteps([])
    if (streaming) runStream(instruction)
    else run(instruction)
  }

  const isRunning = isPending || isStreaming

  const handleKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && instruction.trim() && !isRunning) {
      execute()
    }
  }

  const estadoResultado = result?.status && STATUS_KIND[result.status] ? result.status : null

  return (
    <PageShell>
      <PageHeader
        icon={<Bot />}
        title={t('nav.nexus_agent')}
        subtitle={t('nexusagent.subtitulo')}
        showListExport={false}
      />

      <div className="u-stack-16">
        {/* Proveedor en uso */}
        {defaultProvider && (
          <div className="nexus-proveedor">
            <span className="nexus-proveedor__punto" aria-hidden />
            <span>
              {t('nexusagent.usando')} <strong className="u-text1">{nombreProveedor}</strong>
              {defaultProvider.default_model && <> — {defaultProvider.default_model}</>}
              {proveedorDelServidor && <> ({t('nexusagent.config_servidor')})</>}
            </span>
            <span className="nexus-proveedor__pista">· {puedeConfigurarIa ? <AvisoDeConfiguracion seccion="ai-hub" variante="enlace" className="u-accent" texto={t('nexusagent.configura_proveedores')} /> : t('nexusagent.configura_proveedores')}</span>
          </div>
        )}

        <div className={`nexus-layout${isNarrow ? ' nexus-layout--estrecho' : ''}`}>
          <div className="u-stack-16 u-min0">
            {/* Instrucción */}
            <Card>
              <Textarea label={t('nexusagent.instruccion')} id="nexus-instruccion" ref={textareaRef} value={instruction} onChange={e => setInstruction(e.target.value)} onKeyDown={handleKey} placeholder={t('nexusagent.ej_resume_el_estado_de_todos_los')} rows={4} />
              <div className="nexus-controles">
                <div className="nexus-opciones">
                  <span className="nexus-pista">{t('nexusagent.enter_para_ejecutar')}</span>
                  <Checkbox className="nexus-check" checked={!!streaming} onChange={setStreaming} label={t('nexusagent.streaming')} />
                  <Checkbox className="nexus-check" checked={!!permitirEscritura} onChange={setPermitirEscritura} label={t('nexusagent.permitir_escritura')} />
                </div>
                <Button icon={<Play />} onClick={execute} disabled={!instruction.trim()} loading={isRunning}>
                  {isRunning ? t('nexusagent.ejecutando') : t('nexusagent.ejecutar')}
                </Button>
              </div>
            </Card>

            {/* Pasos en directo */}
            {isStreaming && (
              <Card>
                <div className="nexus-directo">
                  <span className="nexus-directo__punto" aria-hidden />
                  <span>{t('nexusagent.en_tiempo_real')}</span>
                </div>
                {liveSteps.length === 0 && !liveText && (
                  <Cargando compacto texto={t('nexusagent.analizando_instruccion')} />
                )}
                {liveText && <div className="ds-card ds-card--compacto nexus-texto-vivo">{liveText}</div>}
                {liveSteps.map((s, i) => <StepBadge key={i} step={s} />)}
              </Card>
            )}

            {/* Resultado */}
            {isPending && !isStreaming && (
              <Card>
                <div className="nexus-procesando">
                  <Spinner />
                  <div className="nexus-pista">{t('nexusagent.el_agente_esta_procesando_tu_instruccion')}</div>
                </div>
              </Card>
            )}

            {result && !isPending && (
              <Card>
                <Section
                  title={t('nexusagent.resultado')}
                  actions={result.status ? (
                    <StatusBadge kind={estadoResultado ? STATUS_KIND[estadoResultado] : 'neutral'} caps={false}>
                      {estadoResultado ? t(`nexusagent.estado_${estadoResultado}`) : result.status}
                    </StatusBadge>
                  ) : undefined}
                >
                  {/* 24-11-2026 (burbujas «como WhatsApp»): la instrucción (tuya) a la derecha y la
                      respuesta del agente a la izquierda, con la fila de todos los chats. */}
                  {(result.instruction ?? instruction).trim() && (
                    <FilaDeMensaje propio autor={t('chat.tu')} fecha={result.created_at}
                      textos={{ mensajeDe: t('chat.message_from', { author: t('chat.tu') }) }}
                      cuerpo={<div className="chat-msg__body">{result.instruction ?? instruction}</div>} />
                  )}
                  <FilaDeMensaje autor="Nexus Agent" fecha={null} esBot
                    textos={{ mensajeDe: t('chat.message_from', { author: 'Nexus Agent' }) }}
                    cuerpo={(
                      <div className="nexus-resultado u-stack-8">
                        <MarkdownText text={result.result ?? ''} citas={citas.length ? {
                          citas: new Set(citas.map(c => c.n)),
                          onCita: irACita,
                          etiqueta: n => t('documentos.ir_a_cita', { n }),
                        } : undefined} />
                        {citas.length > 0 && (
                          <div className="u-stack-6" role="list" aria-label={t('documentos.citas')}>
                            {citas.map(c => <CitaConEnlace key={c.n} id={`nexus-cita-${c.n}`} cita={c} onIr={enlace => navegar(enlace)} />)}
                          </div>
                        )}
                      </div>
                    )} />
                  {(result.steps?.length ?? 0) > 0 && (
                    <div className="nexus-pasos">
                      <div className="nexus-etiqueta">{t('nexusagent.pasos_ejecutados', { n: result.steps?.length ?? 0 })}</div>
                      {(result.steps ?? []).map((s: PasoDeAgente, i: number) => (
                        <StepBadge key={s.id ?? i} step={s} ejecucionId={result.execution_id}
                          onDecidido={() => recargarEjecucion(result.execution_id)} />
                      ))}
                    </div>
                  )}
                </Section>
              </Card>
            )}

            {/* Bandeja de aprobación humana (A7) */}
            {pendientesDeAprobar.length > 0 && (
              <Card>
                <Section title={<span className="nexus-titulo"><ShieldQuestion size={16} aria-hidden />{t('nexusagent.aprobacion_titulo')}
                  <StatusBadge kind="warning" caps={false}>{pendientesDeAprobar.length}</StatusBadge></span>}>
                  <p className="nexus-pista">{t('nexusagent.aprobacion_ayuda')}</p>
                  <div role="list" className="nexus-historial">
                    {pendientesDeAprobar.map(e => (
                      <FilaDeHistorial key={e.execution_id} ejecucion={e} seleccionada={e.execution_id === result?.execution_id}
                        onAbrir={() => abrirEjecucion(e)} />
                    ))}
                  </div>
                </Section>
              </Card>
            )}

            {/* Historial */}
            <Card>
              <Section title={<span className="nexus-titulo"><History size={16} aria-hidden />{t('nexusagent.historial_de_ejecuciones')}
                {history.length > 0 && <StatusBadge kind="neutral" caps={false}>{history.length}</StatusBadge>}</span>}>
                {history.length === 0 ? (
                  <EmptyState icon={<Zap />} title={t('nexusagent.sin_ejecuciones_recientes')} description={t('nexusagent.historial_vacio_ayuda')} />
                ) : (
                  <div role="list" className="nexus-historial">
                    {history.map(e => (
                      <FilaDeHistorial key={e.execution_id} ejecucion={e} seleccionada={e.execution_id === result?.execution_id}
                        onAbrir={() => abrirEjecucion(e)} />
                    ))}
                  </div>
                )}
              </Section>
            </Card>
          </div>

          {/* Lateral */}
          <div className="u-stack-16 u-min0">
            <Card>
              <Section title={t('nexusagent.ejemplos')}>
                <div className="nexus-ejemplos">
                  {EXAMPLES.map((ex, i) => (
                    <Pulsable key={i} className="nexus-ejemplo"
                      onClick={() => { setInstruction(t(ex.text)); textareaRef.current?.focus() }}>
                      <span className="nexus-ejemplo__icono" aria-hidden>{ex.icon}</span>
                      <span>{t(ex.text)}</span>
                    </Pulsable>
                  ))}
                </div>
              </Section>
            </Card>

            <Card>
              <Section title={t('nexusagent.herramientas')}
                actions={<Button size="sm" variant="ghost" onClick={() => setShowTools(!showTools)}>
                  {showTools ? t('nexusagent.ocultar') : t('nexusagent.ver_todas')}
                </Button>}>
                <ul className="nexus-herramientas">
                  {(showTools ? TOOLS : TOOLS.slice(0, 5)).map(tool => (
                    <li key={tool.name} className="nexus-herramienta">
                      <span className="nexus-herramienta__icono" aria-hidden>{tool.icon}</span>
                      <span>{t(tool.desc)}</span>
                    </li>
                  ))}
                </ul>
                {!showTools && TOOLS.length > 5 && (
                  <div className="nexus-pista">+{TOOLS.length - 5} {t('nexusagent.mas')}</div>
                )}
              </Section>
            </Card>
          </div>
        </div>
      </div>
    </PageShell>
  )
}
