/**
 * Asistente único del portal (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8).
 *
 * Antes había tres: «Pregunta a tu cuenta» (menú), la pestaña «Asistente» de Soporte y la burbuja flotante. Ahora
 * uno, como NexusAssist en el backoffice: un icono en la barra superior del portal (`PortalShell`) abre este panel
 * lateral (`Drawer` del kit: foco atrapado, Esc y foco devuelto) con la conversación (`FilaDeMensaje` y
 * `EditorDeChat`, las piezas de todos los chats).
 *
 * - Responde con texto cuando hay IA y, siempre, con tarjetas de datos (su cuenta, sus proyectos, sus tickets,
 *   artículos y documentación citada). Sin IA, solo las tarjetas.
 * - Propone tickets del catálogo, restablecer la contraseña o una petición: Confirmar / Descartar; nada se crea sin
 *   confirmar. Lo que su usuario no puede hacer el servidor ni lo propone.
 * - 👍/👎 por respuesta; la conversación se mantiene entre páginas (el panel vive en el marco del portal y se guarda
 *   en la sesión del navegador; al volver a entrar se recupera del servidor).
 * - «Hablar con una persona» abre el chat en vivo de Soporte con el resumen de lo preguntado.
 *
 * Nunca pinta ids: códigos (INC-…, KB-…, FR-…) y títulos.
 */
import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Bot, Check, Plus, ThumbsDown, ThumbsUp, UserRound, X } from 'lucide-react'
import { Drawer, IconButton, StatusBadge } from '../../components/ui'
import { CabeceraDeConversacion, EditorDeChat, FilaDeMensaje, PanelDeChat, ZonaDeMensajes } from '../../components/chat'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtNumber, fmtPct } from '../../utils/helpers'
import { useErrorDelPortal, useIdiomaDelPortal, useLang } from './portalClientContext'
import { PortalButton, formatMoney } from './PortalUI'
import { CLAVE_RESUMEN_PARA_PERSONA, EVENTO_ABRIR_CHAT_EN_VIVO, portalAsistenteApi } from './portalAsistenteApi'
import type { PropuestaDelAsistente, RespuestaDelAsistente } from './portalAsistenteApi'

/** Sesión del navegador: la conversación en curso (con sus tarjetas) y su id en el servidor. */
export const CLAVE_TURNOS = 'portal_asistente_turnos'
export const CLAVE_SESION = 'portal_asistente_sesion'
/** Turnos que se guardan en el navegador y que van al resumen para la persona. */
const TURNOS_GUARDADOS = 30
const TURNOS_DEL_RESUMEN = 6
/** Preguntas de ejemplo (claves de `i18n/portal/*`). */
const EJEMPLOS = ['pv.pregunta_ejemplo', 'pai_sug_1', 'pai_sug_3']

type EstadoDePropuesta = 'abierta' | 'confirmada' | 'descartada'
export interface Turno {
  id: number
  pregunta: string
  fecha: string | null
  /** Respuesta de esta visita (con tarjetas); las recuperadas del servidor solo traen `texto`. */
  r?: RespuestaDelAsistente
  texto?: string
  mensaje?: string
  propuesta?: EstadoDePropuesta
  hecho?: string
  voto?: boolean
}

type Datos = Record<string, unknown>
type Fila = Record<string, unknown>
const lista = (v: unknown): Fila[] => (Array.isArray(v) ? (v as Fila[]) : [])
const txt = (v: unknown) => (v == null ? '—' : String(v))
const num = (v: unknown) => (typeof v === 'number' ? v : null)
const sustituir = (texto: string, valores: Record<string, string | number>) =>
  Object.entries(valores).reduce((acc, [k, v]) => acc.split(`{${k}}`).join(String(v)), texto)

function leer<T>(clave: string, respaldo: T): T {
  try { const v = sessionStorage.getItem(clave); return v ? JSON.parse(v) as T : respaldo } catch { /* accesorio: sin almacenamiento */ return respaldo }
}
function guardar(clave: string, valor: unknown) {
  try { sessionStorage.setItem(clave, JSON.stringify(valor)) } catch { /* accesorio: sin almacenamiento, solo vive en memoria */ }
}
function borrar(...claves: string[]) {
  try { for (const c of claves) sessionStorage.removeItem(c) } catch { /* accesorio */ }
}

/** Texto de una respuesta para el resumen que se pasa a la persona del equipo. */
export function textoDeLaRespuesta(t: Turno): string {
  if (t.texto) return t.texto
  const r = t.r
  if (!r) return ''
  if (r.respuesta) return r.respuesta
  return [...r.tickets.map(x => `${x.numero} ${x.titulo}`), ...r.articulos.map(a => `${a.numero ?? ''} ${a.titulo ?? ''}`.trim()),
    ...(r.propuesta ? [r.propuesta.titulo] : [])].filter(Boolean).join(' · ')
}

/** Resumen de los últimos turnos (pregunta y respuesta), para el chat en vivo. */
export function resumenParaPersona(turnos: Turno[], cabecera: string): string {
  const lineas = turnos.slice(-TURNOS_DEL_RESUMEN).map(t => {
    const r = textoDeLaRespuesta(t)
    return `• ${t.pregunta}${r ? ` → ${r.slice(0, 300)}` : ''}`
  })
  return [cabecera, ...lineas].join('\n').slice(0, 1900)
}

/** Resumen legible de cada herramienta de la cuenta (nunca el JSON en crudo ni ids). */
function useResumenes(): Record<string, (d: Datos) => ReactNode> {
  const t = useLang()
  return {
    cuenta_incidencias: d => (
      <div className="u-stack-6">
        <span>{t('pv.asis_incidencias', { total: txt(d.total), dias: txt(d.dias), abiertas: txt(d.abiertas) })}</span>
        <span className="u-wrap-6">{Object.entries((d.por_prioridad as Record<string, number>) ?? {}).map(([p, n]) => (
          <StatusBadge key={p} kind="neutral" caps={false}>{t(`pv.prioridad_${p}`)}: {n}</StatusBadge>))}</span>
      </div>),
    cuenta_gasto: d => (
      <ul className="u-stack-6 u-lista">{lista(d.proyectos).map((p, i) => (
        <li key={i}>{txt(p.proyecto)}: {t('pv.asis_horas', { consumidas: fmtNumber(num(p.horas_consumidas), 0), previstas: fmtNumber(num(p.horas_previstas), 0) })}</li>))}</ul>),
    cuenta_decisiones: d => (
      <ul className="u-stack-6 u-lista">{lista(d.reuniones).map((r, i) => (
        <li key={i}><strong>{txt(r.reunion)}</strong> · {fmtDate(r.fecha as string)}{lista(r.decisiones).length > 0 && (
          <ul className="u-lista">{(r.decisiones as string[]).map((x, j) => <li key={j}>{x}</li>)}</ul>)}</li>))}</ul>),
    cuenta_aprobaciones: d => (
      <ul className="u-stack-6 u-lista">{lista(d.aprobaciones).map((a, i) => (
        <li key={i}>{txt(a.codigo)} · {txt(a.titulo)} · {t(`pv.aprobacion_${txt(a.estado)}`)}</li>))}</ul>),
    cuenta_facturas: d => (
      <ul className="u-stack-6 u-lista">{lista(d.resumen).map((r, i) => (
        <li key={i}>{t('pv.asis_facturas', { pendiente: formatMoney(num(r.pendiente), r.moneda as string), vencido: formatMoney(num(r.vencido), r.moneda as string) })}</li>))}</ul>),
    cuenta_valor: d => {
      const ind = (d.indicadores ?? {}) as Datos
      return <span>{t('pv.asis_valor', { conseguidos: txt(ind.conseguidos), total: txt(ind.resultados), pct: ind.pct_objetivos_cumplidos == null ? '—' : fmtPct(num(ind.pct_objetivos_cumplidos)) })}</span>
    },
    cuenta_proyectos: d => (
      <ul className="u-stack-6 u-lista">{lista(d.projects).map((p, i) => (
        <li key={i}>{t('asis.proyecto', { nombre: txt(p.name), pct: txt(p.progress_pct), abiertas: txt(p.open_tasks) })}</li>))}</ul>),
  }
}

/** Tickets, artículos, tarjetas de la cuenta y documentación citada de una respuesta. */
function Tarjetas({ r }: { r: RespuestaDelAsistente }) {
  const t = useLang()
  const resumenes = useResumenes()
  const fuentes = [...r.fuentes.map(f => `${f.titulo} (${f.numero})`), ...r.citas.map(c => c.titulo).filter(Boolean)]
  return (
    <div className="u-stack-8">
      {r.intencion === 'ticket_status' && r.tickets.length === 0 && !r.respuesta && (
        <span className="u-text2-xs">{r.ticket_pedido ? sustituir(t('sdm_ticket_no_encontrado'), { n: r.ticket_pedido }) : t('sdm_sin_abiertos')}</span>)}
      {r.tickets.length > 0 && (
        <ul className="u-stack-6 u-lista">{r.tickets.map(x => (
          <li key={x.numero}><span className="u-mono">{x.numero}</span> {x.titulo} · {t(`sdm_estado_${x.estado}`)}</li>))}</ul>)}
      {r.articulos.length > 0 && (
        <div className="u-stack-6">
          <span className="ds-eyebrow">{t('sdm_articulos_sugeridos')}</span>
          <ul className="u-stack-6 u-lista">{r.articulos.map((a, i) => (
            <li key={a.numero ?? i}><span className="u-mono">{a.numero}</span> {a.titulo}{a.resumen ? ` — ${a.resumen}` : ''}</li>))}</ul>
        </div>)}
      {r.herramientas.map(h => (
        <div key={h} className="u-stack-6">
          <span className="ds-eyebrow">{t(`pv.herramienta_${h}`)}</span>
          {resumenes[h]?.(r.datos[h] ?? {})}
        </div>))}
      {fuentes.length > 0 && <span className="u-text3-xs">{t('portalaichatwidget.fuentes')}: {fuentes.join(' · ')}</span>}
    </div>
  )
}

/** Texto cuando el servidor contestó solo con un código de intención (sin texto ni tarjetas). */
function SinRespuesta({ r }: { r: RespuestaDelAsistente }) {
  const t = useLang()
  if (r.respuesta || r.propuesta || r.tickets.length || r.articulos.length || r.citas.length) return null
  const claves: Record<string, string> = {
    password_reset_unavailable: 'sdm_contrasena_no_disponible', catalog_no_match: 'sdm_catalogo_sin_coincidencia',
  }
  if (claves[r.intencion]) return <span className="u-text2-xs">{t(claves[r.intencion])}</span>
  if (r.herramientas.length) return <span className="u-text3-xs">{t('pv.asistente_sin_ia')}</span>
  return r.intencion === 'ticket_status' ? null : <span className="u-text2-xs">{t('asis.no_entiendo')}</span>
}

function Propuesta({ p, estado, hecho, ocupado, onDecidir }: {
  p: PropuestaDelAsistente; estado?: EstadoDePropuesta; hecho?: string; ocupado: boolean; onDecidir: (ok: boolean) => void
}) {
  const t = useLang()
  if (estado && estado !== 'abierta') return <span role="status" className="u-text2-xs">{hecho}</span>
  const pregunta = p.tipo === 'peticion' ? `${t('pv.propuesta_titulo')} «${p.titulo}»`
    : sustituir(t(p.tipo === 'contrasena' ? 'sdm_propuesta_contrasena' : 'sdm_propuesta_catalogo'), { s: p.titulo })
  return (
    <div className="u-stack-8">
      <span className="u-text1-sm-600">{pregunta}</span>
      <span className="u-text3-xs">{t('sdm_confirmar_ayuda')}</span>
      <div className="u-actions-8">
        <PortalButton variant="secondary" size="sm" icon={<X />} disabled={ocupado} onClick={() => onDecidir(false)}>{t('sdm_no')}</PortalButton>
        <PortalButton size="sm" icon={<Check />} disabled={ocupado} onClick={() => onDecidir(true)}>
          {t(p.tipo === 'peticion' ? 'pv.crear_peticion' : 'sdm_si_pedir')}</PortalButton>
      </div>
    </div>
  )
}

function Voto({ turno, onVotar }: { turno: Turno; onVotar: (util: boolean) => void }) {
  const t = useLang()
  if (!turno.mensaje) return null
  return (
    <div className="u-row-center-6">
      {([true, false] as const).map(util => (
        <IconButton key={String(util)} variante="caja" tono={turno.voto === util ? 'acento' : 'neutro'}
          aria-pressed={turno.voto === util} ariaLabel={t(util ? 'portalaichatwidget.voto_up' : 'portalaichatwidget.voto_down')}
          onClick={() => onVotar(util)}>
          {util ? <ThumbsUp /> : <ThumbsDown />}
        </IconButton>))}
      {turno.voto === false && <span className="u-text3-xs">{t('portalaichatwidget.voto_gracias')}</span>}
    </div>
  )
}

function Respuesta({ turno, ocupado, onDecidir }: { turno: Turno; ocupado: boolean; onDecidir: (ok: boolean) => void }) {
  const t = useLang()
  const r = turno.r
  if (!r) return <div className="chat-msg__body">{turno.texto}</div>
  return (
    <div className="chat-msg__body u-stack-8">
      {r.aviso === 'ia_no_disponible' && <span className="u-text3-xs" role="note">{t('sdm_ia_no_disponible')}</span>}
      {r.respuesta && <div>{r.respuesta}</div>}
      <Tarjetas r={r} />
      <SinRespuesta r={r} />
      {r.propuesta && <Propuesta p={r.propuesta} estado={turno.propuesta} hecho={turno.hecho} ocupado={ocupado} onDecidir={onDecidir} />}
    </div>
  )
}

/** La conversación: en memoria mientras dura la visita, en la sesión del navegador y, si no, del servidor. */
function useConversacion() {
  const [turnos, setTurnos] = useState<Turno[]>(() => leer<Turno[]>(CLAVE_TURNOS, []))
  const [sesion, setSesion] = useState<string | null>(() => leer<string | null>(CLAVE_SESION, null))
  const siguiente = useRef(turnos.reduce((m, x) => Math.max(m, x.id), 0) + 1)
  useEffect(() => { guardar(CLAVE_TURNOS, turnos.slice(-TURNOS_GUARDADOS)) }, [turnos])
  useEffect(() => { if (sesion) guardar(CLAVE_SESION, sesion) }, [sesion])
  const nuevoId = () => siguiente.current++
  const cambiar = (id: number, cambio: Partial<Turno>) => setTurnos(prev => prev.map(x => (x.id === id ? { ...x, ...cambio } : x)))
  const vaciar = () => { setTurnos([]); setSesion(null); borrar(CLAVE_TURNOS, CLAVE_SESION) }
  return { turnos, setTurnos, sesion, setSesion, nuevoId, cambiar, vaciar }
}

export interface PortalAsistenteProps {
  open: boolean
  onClose: () => void
  /** Lleva a otra sección del portal («Hablar con una persona» → Soporte). */
  onSection: (seccion: string) => void
}

export function PortalAsistente({ open, onClose, onSection }: PortalAsistenteProps) {
  const t = useLang()
  const idioma = useIdiomaDelPortal()
  const errorDe = useErrorDelPortal()
  const toast = useToast()
  const { turnos, setTurnos, sesion, setSesion, nuevoId, cambiar, vaciar } = useConversacion()
  const [texto, setTexto] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const fin = useRef<HTMLDivElement | null>(null)

  // Al volver a entrar sin la conversación en el navegador: la del servidor (solo texto).
  useEffect(() => {
    if (!open || !sesion || turnos.length) return
    let vivo = true
    portalAsistenteApi.historial(sesion).then(items => {
      if (!vivo || !Array.isArray(items)) return
      const recuperados: Turno[] = []
      for (const m of items) {
        if (m.role === 'user') recuperados.push({ id: nuevoId(), pregunta: m.content, fecha: m.created_at })
        else if (recuperados.length) recuperados[recuperados.length - 1] = { ...recuperados[recuperados.length - 1], texto: m.content, mensaje: m.id }
      }
      setTurnos(recuperados)
    }).catch(() => { /* la conversación guardada ya no existe: se empieza otra */ setSesion(null) })
    return () => { vivo = false }
  }, [open, sesion]) // eslint-disable-line react-hooks/exhaustive-deps -- se recupera la conversación al abrir o cambiar de sesión; las funciones de apoyo se rehacen en cada render
  useEffect(() => { fin.current?.scrollIntoView?.({ block: 'end' }) }, [turnos, ocupado, open])

  const preguntar = async (pregunta: string) => {
    const limpia = pregunta.trim()
    if (!limpia || ocupado) return
    const id = nuevoId()
    setTurnos(prev => [...prev, { id, pregunta: limpia, fecha: new Date().toISOString() }])
    setTexto(''); setOcupado(true)
    try {
      const r = await portalAsistenteApi.preguntar(limpia, sesion, idioma)
      setSesion(r.sesion)
      cambiar(id, { r, mensaje: r.mensaje, propuesta: r.propuesta ? 'abierta' : undefined })
    } catch (e) {
      setTurnos(prev => prev.filter(x => x.id !== id))
      setTexto(limpia)
      toast.error(errorDe(e, t('sdm_error')))
    } finally { setOcupado(false) }
  }

  const decidir = async (turno: Turno, ok: boolean) => {
    const p = turno.r?.propuesta
    if (!p) return
    setOcupado(true)
    try {
      if (ok) {
        const r = await portalAsistenteApi.confirmar(p.accion)
        const hecho = r.tipo === 'peticion' ? t('pv.peticion_creada', { codigo: r.codigo ?? '' })
          : sustituir(t(r.pendiente_de_aprobacion ? 'sdm_pedido_pendiente' : 'sdm_pedido_creado'), { n: r.codigo ?? '' })
        cambiar(turno.id, { propuesta: 'confirmada', hecho })
      } else {
        await portalAsistenteApi.cancelar(p.accion)
        cambiar(turno.id, { propuesta: 'descartada', hecho: t('sdm_cancelado') })
      }
    } catch (e) { toast.error(errorDe(e, t('sdm_error'))) } finally { setOcupado(false) }
  }

  const votar = (turno: Turno, util: boolean) => {
    if (!turno.mensaje) return
    portalAsistenteApi.valorar(turno.mensaje, util).then(() => cambiar(turno.id, { voto: util }))
      .catch((e: unknown) => toast.error(errorDe(e, t('portalaichatwidget.voto_error'))))
  }

  const hablarConPersona = () => {
    guardar(CLAVE_RESUMEN_PARA_PERSONA, resumenParaPersona(turnos, t('asis.resumen_para_persona')))
    onSection('support')
    window.dispatchEvent(new CustomEvent(EVENTO_ABRIR_CHAT_EN_VIVO))
    onClose()
  }

  const tu = t('pas_you')
  const asistente = t('asis.titulo')
  return (
    <Drawer open={open} onClose={onClose} variant="borde" ariaLabel={asistente} avisarSinGuardar={false}>
      <PanelDeChat etiqueta={asistente}>
        <CabeceraDeConversacion titulo={asistente} subtitulo={t('asis.subtitulo')} icono={<Bot size={18} aria-hidden="true" />}
          acciones={<>
            <PortalButton variant="secondary" size="sm" icon={<UserRound />} onClick={hablarConPersona}>{t('sdm_hablar_persona')}</PortalButton>
            <IconButton variante="caja" ariaLabel={t('portalaichatwidget.nueva_conversacion')} disabled={!turnos.length || ocupado} onClick={vaciar}><Plus /></IconButton>
            <IconButton variante="caja" ariaLabel={t('portalaichatwidget.cerrar_asistente')} data-cierra-dialogo onClick={onClose}><X /></IconButton>
          </>} />
        <ZonaDeMensajes etiqueta={asistente}>
          {turnos.length === 0 && (
            <div className="u-stack-8">
              <span className="u-text2-xs">{t('asis.bienvenida')}</span>
              {EJEMPLOS.map(clave => (
                <PortalButton key={clave} variant="secondary" size="sm" disabled={ocupado} onClick={() => { void preguntar(t(clave)) }}>{t(clave)}</PortalButton>))}
            </div>)}
          {turnos.map((x, i) => (
            <Fragment key={x.id}>
              <FilaDeMensaje propio autor={tu} fecha={x.fecha} compacto={i > 0}
                textos={{ mensajeDe: t('governedconversations.mensaje_de', { name: tu }) }}
                cuerpo={<div className="chat-msg__body">{x.pregunta}</div>} />
              {(x.r || x.texto) && (
                <FilaDeMensaje esBot autor={asistente} fecha={x.fecha}
                  textos={{ mensajeDe: t('governedconversations.mensaje_de', { name: asistente }) }}
                  cuerpo={<Respuesta turno={x} ocupado={ocupado} onDecidir={ok => { void decidir(x, ok) }} />}
                  extras={<Voto turno={x} onVotar={util => votar(x, util)} />} />)}
            </Fragment>
          ))}
          {ocupado && (
            <FilaDeMensaje esBot autor={asistente} fecha={null}
              textos={{ mensajeDe: t('governedconversations.mensaje_de', { name: asistente }) }}
              cuerpo={<div className="chat-msg__pensando" role="status">{t('portalaichatwidget.pensando')}</div>} />)}
          <div ref={fin} />
        </ZonaDeMensajes>
        <EditorDeChat valor={texto} onCambiar={setTexto} onEnviar={() => { void preguntar(texto) }}
          etiquetaCampo={t('portalaichatwidget.escribe_tu_pregunta')} placeholder={t('portalaichatwidget.escribe_tu_pregunta')}
          etiquetaEnviar={t('sdm_enviar')} etiquetaEmoji={t('governedconversations.insertar_emoji')} desactivado={ocupado} />
      </PanelDeChat>
    </Drawer>
  )
}

export default PortalAsistente
