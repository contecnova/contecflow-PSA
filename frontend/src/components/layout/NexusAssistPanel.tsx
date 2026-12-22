import { useState, useRef, useEffect, useContext, lazy, Suspense } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { nexusAgentApi, sdKbApi } from '../../services/api'
import type { CitaDelAsistente, Conversacion, FuenteDeRespuesta } from '../../services/api/tipos-analitica'
import { analiticaApi, emparejarTurnosDelMotor, respuestaDelChat } from '../../services/api/analitica'
import type { RespuestaAnalitica as RespuestaDelMotor } from '../../services/api/analitica'
import type { OpcionesDePregunta } from '../analitica/RespuestaAnalitica'
import { AuthContext } from '../../context/AuthContext'
import { useConfirm } from '../../context/ConfirmContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { BookOpen, Plus, Trash2, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { Cargando, Checkbox, Chip, Pulsable, Switch, Textarea, IconButton, Button, PieDeModal } from '../ui'
import MarkdownText from '../ui/MarkdownText'
import { EditorDeChat, FilaDeMensaje } from '../chat'
import { CitaConEnlace } from '../documentos/comun'
import './NexusAssistPanel.css'

// «Preguntar a los datos» (D4, docs/MOTOR_ANALITICO.md §13.1 y §14.6): la respuesta del motor se pinta con la
// pieza de la pantalla /preguntar; se carga al usarla (lleva los gráficos).
const RespuestaAnalitica = lazy(() => import('../analitica/RespuestaAnalitica'))

const LAST_CONV_KEY = 'nexusassist_last_conversation_id'

const SUGGESTIONS = [
  '¿Cuáles son los proyectos con más riesgo esta semana?',
  '¿Qué tickets llevan más de 24h sin respuesta?',
  'Resume el estado del equipo esta semana',
  '¿Cuántas horas se han imputado en los últimos 7 días?',
]

interface AssistContext {
  page?: string
  search?: string
}

interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  // Revisión 2026-11: artículos citados y si se aplicó la corrección de un experto.
  sources?: FuenteDeRespuesta[]
  /** F5 (gestor documental): citas del índice común (documentos, wiki, lecciones, cuaderno) con `n` y `enlace`. */
  citas?: CitaDelAsistente[]
  correction?: boolean
  created_at?: string | null
  /** Respuesta del motor analítico (modo «Preguntar a los datos»). */
  analitica?: RespuestaDelMotor
  /** Pregunta que la originó (base de la aclaración). */
  pregunta?: string
}

/** Los mensajes guardados de una conversación, sin los de herramientas (no se pintan). 30-11-2026: con sus
 *  citas guardadas (sin extracto; el enlace abre lo citado con el permiso de ahora). */
const mensajesDe = (c: Conversacion): ChatMessage[] =>
  c.messages.flatMap(m => (m.role === 'tool' ? [] : [{ id: m.id, role: m.role, content: m.content, created_at: m.created_at, citas: m.citas ?? [] }]))

interface Props {
  open: boolean
  onClose: () => void
  context?: AssistContext
}


export default function ContecflowAssistPanel({ open, onClose, context }: Props) {
  const { t } = useAppLang()
  // Auditoría 22-11-2026 (M3 del 04): el nombre de la pantalla sale del menú traducido
  // (`nav.<clave>`), no de una lista fija en castellano.
  const primerTramo = context?.page ? context.page.split('/')[1] || '' : ''
  const pageLabel = context?.page
    ? t(`nav.${primerTramo ? primerTramo.replace(/-/g, '_') : 'work_dashboard'}`)
    : null
  const qc = useQueryClient()
  const { openConfirm } = useConfirm()
  const [convId, setConvId]   = useState<string | null>(null)
  const [input, setInput]     = useState<string>('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loading, setLoading] = useState<boolean>(false)
  const [restoredOnce, setRestoredOnce] = useState<boolean>(false)
  // «Preguntar a los datos»: responde el motor (`context_type: "analitica"`); su conversación viaja en
  // `context_id` y se guarda de `data.analitica.conversacion_id` para los turnos siguientes.
  const auth = useContext(AuthContext)
  const puedePreguntarDatos = !!auth?.puede?.('analitica.preguntar')
  const verSql = !!(auth?.puede?.('analitica.catalogo') || auth?.puede?.('analitica.auditar'))
  const [preguntarDatos, setPreguntarDatos] = useState<boolean>(false)
  const [convMotor, setConvMotor] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const { data: conversations = [] } = useQuery({
    queryKey: ['ai-conversations'],
    queryFn: () => nexusAgentApi.listConversations().then(r => r.data),
    enabled: open,
  })

  const { mutate: clearHistory, isPending: isClearingHistory } = useMutation({
    mutationFn: () => nexusAgentApi.deleteConversations().then(r => r.data),
    onSuccess: () => {
      localStorage.removeItem(LAST_CONV_KEY)
      setConvId(null)
      setMessages([])
      qc.invalidateQueries({ queryKey: ['ai-conversations'] })
    },
  })

  useEffect(() => {
    if (convId) {
      localStorage.setItem(LAST_CONV_KEY, convId)
    }
  }, [convId])

  // 30-11-2026 (F5b): una conversación guardada de «Preguntar a los datos» recupera también la del motor: los
  // turnos siguientes siguen en ella y cada respuesta vuelve con su tabla, gráfico y recibo.
  const conLaDelMotor = async (data: Conversacion): Promise<ChatMessage[]> => {
    const mensajes = mensajesDe(data)
    const motor = data.context_type === 'analitica' ? data.context_id ?? null : null
    setConvMotor(motor && puedePreguntarDatos ? motor : null)
    if (!motor || !puedePreguntarDatos) return mensajes
    setPreguntarDatos(true)
    try {
      return emparejarTurnosDelMotor(mensajes, (await analiticaApi.conversacion(motor)).turnos)
    } catch {
      return mensajes   // la del motor pudo borrarse (retención o RGPD): quedan los textos guardados
    }
  }

  useEffect(() => {
    if (!open) {
      setRestoredOnce(false)
      return
    }
    if (restoredOnce || convId || messages.length > 0) return

    const storedId = localStorage.getItem(LAST_CONV_KEY)
    if (!storedId) {
      setRestoredOnce(true)
      return
    }

    const exists = conversations.some(c => c.id === storedId)
    if (!exists && conversations.length > 0) {
      localStorage.removeItem(LAST_CONV_KEY)
      setRestoredOnce(true)
      return
    }

    if (!exists && conversations.length === 0) return

    const restore = async () => {
      try {
        const { data } = await nexusAgentApi.getConversation(storedId)
        setConvId(storedId)
        setMessages(await conLaDelMotor(data))
      } catch {
        localStorage.removeItem(LAST_CONV_KEY)
      } finally {
        setRestoredOnce(true)
      }
    }

    restore()
  }, [open, restoredOnce, convId, messages.length, conversations]) // eslint-disable-line react-hooks/exhaustive-deps -- la restauración se hace una sola vez (`restoredOnce`); `restore` y sus funciones son internas del efecto

  // Detección de contexto entity-level desde la URL (project_id, ticket_id, etc.)
  // Cableando A2 que estaba muerto: el backend soporta context_type/context_id
  // pero antes solo se pasaba {page: path}. Ahora si la URL es /projects/{id}
  // o /service-desk/{ticketId}, propagamos esa entity al chat.
  const _entityCtx = (() => {
    if (!context?.page) return {}
    const path = context.page
    const m1 = path.match(/^\/projects\/([\w-]+)/)
    if (m1) return { context_type: 'project', context_id: m1[1] }
    // El ticket se abre como `/service-desk?ticket=<id>` (no hay ruta propia).
    const ticket = path.startsWith('/service-desk') && new URLSearchParams(context.search || '').get('ticket')
    if (ticket) return { context_type: 'ticket', context_id: ticket }
    return {}
  })()

  const nuevaConversacion = () => {
    localStorage.removeItem(LAST_CONV_KEY); setConvId(null); setMessages([]); setConvMotor(null)
  }

  const sendMessage = async (text: string) => {
    if (!text.trim() || loading) return
    const userText = text.trim(); setInput(''); setLoading(true)
    const conMotor = preguntarDatos && puedePreguntarDatos
    setMessages(prev => [...prev, { role: 'user', content: userText, created_at: new Date().toISOString() }])
    try {
      const { data } = await nexusAgentApi.chat({
        message: userText,
        conversation_id: convId,
        ...(conMotor ? { context_type: 'analitica', context_id: convMotor } : _entityCtx),
      })
      setConvId(data.conversation_id)
      if (conMotor && data.analitica?.conversacion_id) setConvMotor(data.analitica.conversacion_id)
      const analitica = conMotor && data.analitica ? respuestaDelChat(data.analitica, data.message, userText) : undefined
      setMessages(prev => [...prev, { id: data.message_id || undefined, role: 'assistant', content: data.message, sources: data.sources || [], citas: data.citas || [], correction: !!data.correction_applied, created_at: new Date().toISOString(), analitica, pregunta: userText }])
      qc.invalidateQueries({ queryKey: ['ai-conversations'] })
    } catch (e) {
      // Con el motor, el fallo trae su código (`err_srv.*`: sin permiso, métrica no certificada…).
      setMessages(prev => [...prev, { role: 'assistant', content: conMotor ? extractErr(e, t('nexusassist.error_conexion')) : t('nexusassist.error_conexion') }])
    }
    setLoading(false)
  }

  // Aclaración del motor: la pregunta con las respuestas elegidas (o «Contesta igual»), en la misma conversación.
  const repreguntar = (pregunta: string, opciones?: OpcionesDePregunta) => {
    const extra = [...(opciones?.aclaraciones ?? []), ...(opciones?.sinAclarar ? [t('analitica.aclarar_sin_precisar')] : [])]
    void sendMessage([pregunta, ...extra].join('\n'))
  }

  const loadConv = async (id: string) => {
    const { data } = await nexusAgentApi.getConversation(id)
    setConvId(id); setMessages(await conLaDelMotor(data))
  }

  if (!open) return null
  return (
    <div className="nexus-assist-panel-ventana">
      {/* Revisión 2026-11: título, ruta y tres acciones no cabían en 420 px y la
          ✕ quedaba fuera del panel. La ruta va bajo el nombre y las acciones son
          iconos con su descripción. */}
      <div className="neaspa-envoltorio">
        <span aria-hidden className="neaspa-icono-asistente">🤖</span>
        <div className="u-flex1-min0">
          <div className="u-md-600">NexusAssist</div>
          <div title={pageLabel || undefined} className="neaspa-texto-contexto">
            {t('nexusassist.asistente_ia')}{pageLabel ? <span className="u-accent"> · {pageLabel}</span> : null}
          </div>
        </div>
        <div className="neaspa-acciones-fijas">
          <IconButton variante="caja" title={t('nexusassist.nueva')} ariaLabel={t('nexusassist.nueva')} onClick={nuevaConversacion}>
            <Plus />
          </IconButton>
          <IconButton variante="caja" tono="peligro" title={t(isClearingHistory ? 'nexusassist.borrando' : 'nexusassist.borrar_historial')} ariaLabel={t('nexusassist.borrar_historial')} disabled={conversations.length === 0 || isClearingHistory} onClick={() => openConfirm({
              title: t('nexusassist.borrar_historial'),
              message: t('nexusassist.borrar_historial_ayuda'),
              danger: true,
              onConfirm: () => clearHistory(),
            })}>
            <Trash2 />
          </IconButton>
          <IconButton variante="caja" title={t('nexusassist.cerrar')} ariaLabel={t('nexusassist.cerrar')} onClick={onClose}>
            <X />
          </IconButton>
        </div>
      </div>
      {puedePreguntarDatos && (
        <div className="neaspa-cabecera-bloque">
          {/* Cambiar de modo abre una conversación nueva: no se mezclan respuestas del motor y del asistente. */}
          <Switch checked={preguntarDatos} label={t('nexusassist.preguntar_datos')} ayuda={t('nexusassist.preguntar_datos_ayuda')}
            data-testid="nexus-preguntar-datos"
            onChange={marcado => { setPreguntarDatos(marcado); nuevaConversacion() }} />
        </div>
      )}
      {!convId && messages.length === 0 && conversations.length > 0 && (
        <div className="neaspa-cabecera-bloque">
          <div className="neaspa-titulo-recientes">{t('layoutshell.recientes')}</div>
          {conversations.slice(0,5).map(c => (
            <Pulsable key={c.id} onClick={() => loadConv(c.id)} className="neaspa-conversacion-reciente">
              {c.title}
            </Pulsable>
          ))}
        </div>
      )}
      <div className="neaspa-zona-mensajes">
        {messages.length === 0 && (
          <div>
            <div className="neaspa-saludo">{t('nexusassist.en_que_puedo_ayudarte_hoy')}</div>
            {SUGGESTIONS.map((s, i) => (
              <Pulsable key={i} onClick={() => sendMessage(s)} className="ds-card ds-card--compacto neaspa-sugerencia">
                {s}
              </Pulsable>
            ))}
          </div>
        )}
        {/* 24-11-2026 (burbujas «como WhatsApp»): la fila de todos los chats; lo tuyo a la
            derecha y el asistente a la izquierda. */}
        {messages.map((m, i) => {
          const propio = m.role === 'user'
          const autor = propio ? t('chat.tu') : 'NexusAssist'
          return (
            <FilaDeMensaje key={m.id || i} propio={propio} esBot={!propio} autor={autor} fecha={m.created_at}
              compacto={i > 0 && messages[i - 1].role === m.role}
              textos={{ mensajeDe: t('chat.message_from', { author: autor }) }}
              cuerpo={m.analitica
                ? (
                  <Suspense fallback={<Cargando compacto />}>
                    <RespuestaAnalitica respuesta={m.analitica} pregunta={m.pregunta} onPreguntar={repreguntar}
                      verSql={verSql} valorable />
                  </Suspense>
                )
                : !propio && (m.citas?.length || m.sources?.length)
                  ? <TextoConCitas mensaje={m} prefijo={`nexusassist-${i}`} />
                  : <div className="chat-msg__body">{m.content}</div>}
              extras={m.role === 'assistant' && !m.analitica && i > 0 && messages[i - 1]?.role === 'user'
                ? <PieDeRespuesta mensaje={m} pregunta={messages[i - 1].content} prefijo={`nexusassist-${i}`} />
                : null} />
          )
        })}
        {loading && (
          <FilaDeMensaje autor="NexusAssist" fecha={null} esBot
            textos={{ mensajeDe: t('chat.message_from', { author: 'NexusAssist' }) }}
            cuerpo={<div className="chat-msg__pensando" role="status">{t('chat.pensando')}</div>} />
        )}
        <div ref={bottomRef} />
      </div>
      <EditorDeChat
        valor={input}
        onCambiar={setInput}
        onEnviar={() => { void sendMessage(input) }}
        etiquetaCampo={t(preguntarDatos ? 'nexusassist.preguntar_datos' : 'nexusassist.escribe_aqui')}
        placeholder={t(preguntarDatos ? 'nexusassist.preguntar_datos_placeholder' : 'nexusassist.escribe_aqui')}
        etiquetaEnviar={t('chat.send')}
        etiquetaEmoji={t('governedconversations.insertar_emoji')}
        desactivado={loading}
      />
    </div>
  )
}


/** Lleva el foco a la cita del pie (por su id) y la deja a la vista. */
function irAlElemento(id: string) {
  const el = document.getElementById(id)
  el?.scrollIntoView?.({ block: 'nearest' })
  el?.querySelector<HTMLElement>('button')?.focus()
}

/** Ruta interna del artículo de la KB citado (`enlace` del servidor; si no lo trae, la de la KB con el artículo). */
function enlaceDeFuenteKb(s: FuenteDeRespuesta): string {
  return s.enlace && s.enlace.startsWith('/') ? s.enlace : `/service-desk?kb=${encodeURIComponent(s.id)}`
}

// F5 (gestor documental): el texto de la respuesta con `[n]` (cita del índice) y `[KB-n]` (artículo) pulsables:
// llevan a su cita en el pie.
function TextoConCitas({ mensaje, prefijo }: { mensaje: ChatMessage; prefijo: string }) {
  const { t } = useAppLang()
  const citas = mensaje.citas ?? []
  const kb = mensaje.sources ?? []
  return (
    <MarkdownText className="chat-msg__body" text={mensaje.content} citas={{
      citas: new Set(citas.map(c => c.n)),
      onCita: n => irAlElemento(`${prefijo}-cita-${n}`),
      etiqueta: n => t('documentos.ir_a_cita', { n }),
      kb: {
        numeros: new Set(kb.map(s => s.number)),
        onKb: numero => irAlElemento(`${prefijo}-kb-${numero}`),
        etiqueta: numero => t('nexusassist.ir_a_articulo', { numero }),
      },
    }} />
  )
}

// Revisión 2026-11: fuentes citadas, aviso de respuesta validada y «Corregir»:
// quien puede publicar en la base deja la respuesta buena y se aplica al momento
// a las preguntas parecidas (también a los clientes si lo marca).
// F5 (gestor documental): los artículos de la KB abren su artículo (`enlace`) y debajo van las citas del índice
// común (documentos, wiki, lecciones, cuaderno), pulsables, con la pieza común de cita.
function PieDeRespuesta({ mensaje, pregunta, prefijo }: { mensaje: ChatMessage; pregunta: string; prefijo: string }) {
  const { t } = useAppLang()
  const navegar = useNavigate()
  const [abierto, setAbierto] = useState(false)
  const [respuesta, setRespuesta] = useState(mensaje.content)
  const [publica, setPublica] = useState(false)
  const [estado, setEstado] = useState<'' | 'ok' | 'error' | 'denegado'>('')
  // Revisión 2026-11: 👍/👎. Un 👎 lleva la pregunta a «Preguntas sin respuesta».
  const [voto, setVoto] = useState<boolean | null>(null)
  const { mutate: votar } = useMutation({
    mutationFn: (util: boolean) => nexusAgentApi.feedback(mensaje.id as string, { helpful: util }),
    onSuccess: (_r: unknown, util: boolean) => setVoto(util),
  })
  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => sdKbApi.createCorrection({ question: pregunta, answer: respuesta.trim(), is_public: publica }),
    onSuccess: () => { setEstado('ok'); setAbierto(false) },
    onError: (e: unknown) => setEstado((e as { response?: { status?: number } })?.response?.status === 403 ? 'denegado' : 'error'),
  })
    return (
    <div className="neaspa-burbuja-mensaje">
      <div className="neaspa-fila-sugerencias">
        {mensaje.correction && <span className="neaspa-chip2">✓ {t('nexusassist.respuesta_validada')}</span>}
        {(mensaje.sources || []).map(s => (
          <span key={s.id} id={`${prefijo}-kb-${s.number}`}>
            <Chip icon={<BookOpen />} title={s.title} onClick={() => navegar(enlaceDeFuenteKb(s))}>{`${s.number} · ${s.title.slice(0, 40)}`}</Chip>
          </span>
        ))}
        {mensaje.id && (['up', 'down'] as const).map(d => (
          <Pulsable key={d} aria-pressed={voto === (d === 'up')} aria-label={t('nexusassist.voto_' + d)} title={t('nexusassist.voto_' + d)} onClick={() => votar(d === 'up')} className={`nexus-assist-panel-boton-voto ${voto === (d === 'up') ? 'nexus-assist-panel-boton-voto-activo' : ''}`}>
            {d === 'up' ? '👍' : '👎'}
          </Pulsable>
        ))}
        {voto === false && <span className="neaspa-chip3">{t('nexusassist.voto_gracias')}</span>}
        {!abierto && estado !== 'ok' && (
          <Pulsable onClick={() => setAbierto(true)} className="neaspa-chip4">✎ {t('nexusassist.corregir')}</Pulsable>
        )}
        {estado === 'ok' && <span className="neaspa-chip5">✓ {t('nexusassist.correccion_guardada')}</span>}
      </div>
      {(mensaje.citas?.length ?? 0) > 0 && (
        <div className="u-stack-6" role="list" aria-label={t('documentos.citas')}>
          {(mensaje.citas ?? []).map(c => (
            <CitaConEnlace key={`${c.n}-${c.fragmento_id ?? c.fuente_id}`} id={`${prefijo}-cita-${c.n}`} cita={c} onIr={enlace => navegar(enlace)} />
          ))}
        </div>
      )}
      {abierto && (
        <div className="ds-card ds-card--compacto">
          <div className="u-text3-xs">{t('nexusassist.corregir_ayuda')}</div>
          <Textarea aria-label={t('nexusassist.corregir')} value={respuesta} onChange={e => setRespuesta(e.target.value)} rows={4} inputClassName="neaspa-campo-mensaje" />
          <Checkbox className="neaspa-casilla-opcion" label={t('nexusassist.tambien_clientes')} checked={publica} onChange={m => setPublica(m)} />
          {estado === 'denegado' && <div role="alert" className="neaspa-aviso-error">{t('nexusassist.correccion_sin_permiso')}</div>}
          {estado === 'error' && <div role="alert" className="neaspa-aviso-error">{t('nexusassist.correccion_error')}</div>}
          <PieDeModal enLinea>
            <Button variant="secondary" onClick={() => setAbierto(false)}>{t('nexusassist.cancelar')}</Button>
            <Button disabled={!respuesta.trim()} loading={isPending} onClick={() => guardar()}>
              {t('nexusassist.guardar_correccion')}
            </Button>
          </PieDeModal>
        </div>
      )}
    </div>
  )
}
