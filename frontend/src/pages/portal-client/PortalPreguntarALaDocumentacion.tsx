/**
 * Portal de clientes — «Preguntar a la documentación» (gestor documental F5, canal `portal`; docs/DOCUMENTOS.md).
 *
 * Pestaña de «Wiki y conocimiento» (`PortalWiki`): un chat con las piezas comunes (`components/chat`, como el
 * resto de chats; lo vigila `comprobarChatUnico`) que pregunta SOLO sobre lo publicado para el cliente (KB del
 * portal, wiki publicada al portal y documentos del portal) y responde con cita. Cada cita se pulsa y abre lo suyo
 * DENTRO del portal: el artículo de la KB (`PortalKbArticulo`), la página de la wiki o el documento (sección
 * Documentos, resaltado).
 *
 * API (`CLIENT_API`, sesión del portal): `GET /portal/conocimiento/estado` (si `activo` es false no se enseña),
 * `POST /portal/conocimiento/preguntar`, `GET /portal/conocimiento/preguntas?page=` (historial) y
 * `POST /portal/conocimiento/preguntas/{id}/valorar`. Los errores con código (`err_srv.conocimiento_*`) salen en los
 * 8 idiomas del portal. Todos los textos, del diccionario del portal (`i18n/portal/*`, prefijo `pconoc.`).
 */
import { Fragment, useEffect, useRef, useState, type Dispatch, type SetStateAction } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpenText, FileSearch, MessagesSquare, Quote, ThumbsDown, ThumbsUp } from 'lucide-react'
import {
  CabeceraDeConversacion, EditorDeChat, FilaDeConversacion, FilaDeMensaje, ListaDeChats, PanelDeChat, PantallaDeChat,
  ZonaDeMensajes,
} from '../../components/chat'
import { Aviso, Cargando, EmptyState, IconButton, Pulsable } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDateTime } from '../../utils/helpers'
import { CLIENT_API, useErrorDelPortal, useIdiomaDelPortal, useLang, type TraductorDelPortal } from './portalClientContext'
import { PortalButton, PortalField, PortalModal, PortalTextarea } from './PortalUI'
import '../../components/documentos/Documentos.css'

// ── Tipos y llamadas ─────────────────────────────────────────────────────────

/** Fuentes que el portal puede citar (solo lo publicado para el cliente). */
export type FuenteDelPortal = 'kb' | 'wiki' | 'portal_documento'

/** Cita de una respuesta del portal (sin enlaces internos: el portal abre cada fuente en su sección). */
export type CitaDelPortal = {
  n: number
  fuente: FuenteDelPortal | string
  fuente_id: string
  titulo: string | null
  pagina: number | null
  parrafo: number | null
  hoja: string | null
  segundo: number | null
  segundo_fin: number | null
  extracto: string | null
  extracto_retenido: boolean
  clasificacion: string | null
}

export type ModoDeRespuestaDelPortal = 'generada' | 'local' | 'extractos' | 'abstencion'

export type RespuestaDelPortal = {
  pregunta_id: string
  respuesta: string
  modo: ModoDeRespuestaDelPortal
  abstencion: boolean
  sin_citas: boolean
  aviso: null | 'conocimiento_sin_ia_local' | 'conocimiento_ia_no_disponible'
  idioma: string
  citas: CitaDelPortal[]
}

export type PreguntaDelPortal = {
  id: string
  pregunta: string
  respuesta: string
  citas: CitaDelPortal[]
  modo: ModoDeRespuestaDelPortal
  abstencion: boolean
  valoracion: 1 | -1 | null
  created_at: string | null
}

/** Códigos de error de estas rutas (traducidos como `err_srv.<código>` en los 8 idiomas del portal).
 *  PENDIENTE 70: paridad con el backend; la pantalla los pinta por su código y `gestorDocumentalF5.test`
 *  exige su texto en los 8 idiomas (no es código muerto: es la lista que se vigila). */
export const ERRORES_DEL_CONOCIMIENTO_DEL_PORTAL = [
  'conocimiento_limite_por_minuto', 'conocimiento_portal_desactivado', 'conocimiento_pregunta_vacia', 'conocimiento_tope_de_gasto',
] as const

const P = '/portal/conocimiento'

export const conocimientoDelPortalApi = {
  estado: () => CLIENT_API.get(`${P}/estado`).then(r => !!(r.data as { activo?: boolean } | null)?.activo),
  preguntar: (pregunta: string, lang?: string) =>
    CLIENT_API.post(`${P}/preguntar`, { pregunta, lang }).then(r => r.data as RespuestaDelPortal),
  preguntas: (page = 1) => CLIENT_API.get(`${P}/preguntas`, { params: { page } }).then(r => {
    const d = r.data as { items?: PreguntaDelPortal[] } | PreguntaDelPortal[] | null
    return Array.isArray(d) ? d : d?.items ?? []
  }),
  valorar: (id: string, valor: 1 | -1, comentario?: string) =>
    CLIENT_API.post(`${P}/preguntas/${id}/valorar`, { valor, comentario: comentario?.trim() || undefined }).then(r => r.data),
}

export const CLAVES_CONOCIMIENTO_DEL_PORTAL = {
  estado: ['portal-conocimiento', 'estado'] as const,
  preguntas: ['portal-conocimiento', 'preguntas'] as const,
}

/** ¿Está activo «Preguntar a la documentación» para este portal? (sin respuesta: no). */
export function useConocimientoDelPortalActivo(): boolean {
  const q = useQuery({ queryKey: CLAVES_CONOCIMIENTO_DEL_PORTAL.estado, queryFn: conocimientoDelPortalApi.estado, retry: false, staleTime: 5 * 60_000 })
  return q.data === true
}

/** `m:ss` o `h:mm:ss` (el momento citado de un vídeo o un audio). */
export function momentoDelPortal(s: number | null | undefined): string {
  if (s == null || !Number.isFinite(s) || s < 0) return ''
  const total = Math.floor(s)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const seg = String(total % 60).padStart(2, '0')
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${seg}` : `${String(m).padStart(2, '0')}:${seg}`
}

/** «Página de la wiki · pág. 3 · párr. 2 · en 01:20» de una cita del portal. */
export function sitioDeCitaDelPortal(t: TraductorDelPortal, c: CitaDelPortal): string {
  const momento = c.segundo != null
    ? `${momentoDelPortal(c.segundo)}${c.segundo_fin != null && c.segundo_fin > c.segundo ? `–${momentoDelPortal(c.segundo_fin)}` : ''}`
    : ''
  return [
    t(`pconoc.fuente_${c.fuente}`),
    c.pagina ? t('pconoc.cita_pagina', { n: c.pagina }) : null,
    c.parrafo ? t('pconoc.cita_parrafo', { n: c.parrafo }) : null,
    c.hoja ? t('pconoc.cita_hoja', { hoja: c.hoja }) : null,
    momento ? t('pconoc.cita_momento', { t: momento }) : null,
  ].filter(Boolean).join(' · ')
}

// ── Pantalla ─────────────────────────────────────────────────────────────────

export type AbrirFuenteDelPortal = (c: CitaDelPortal) => void

/** Un turno de la conversación (pregunta y su respuesta o error). */
export type TurnoDelPortal = { id: string; pregunta: string; fecha: string; respuesta?: RespuestaDelPortal | PreguntaDelPortal; error?: string }
type Turno = TurnoDelPortal

export default function PortalPreguntarALaDocumentacion({ onAbrirFuente, turnos: turnosDeFuera, onTurnos }: {
  onAbrirFuente: AbrirFuenteDelPortal
  /** La conversación la puede guardar quien la monta: al abrir una fuente citada y volver, sigue ahí. */
  turnos?: TurnoDelPortal[]
  onTurnos?: Dispatch<SetStateAction<TurnoDelPortal[]>>
}) {
  const t = useLang()
  const errorDe = useErrorDelPortal()
  const idioma = useIdiomaDelPortal()
  const qc = useQueryClient()
  const [texto, setTexto] = useState('')
  const [turnosPropios, setTurnosPropios] = useState<Turno[]>([])
  const turnos = turnosDeFuera ?? turnosPropios
  const setTurnos = onTurnos ?? setTurnosPropios
  const finRef = useRef<HTMLDivElement | null>(null)
  const historial = useQuery({ queryKey: CLAVES_CONOCIMIENTO_DEL_PORTAL.preguntas, queryFn: () => conocimientoDelPortalApi.preguntas(1), retry: false })

  const preguntar = useMutation({
    mutationFn: (p: string) => conocimientoDelPortalApi.preguntar(p, idioma),
    onMutate: p => {
      const id = `t-${Date.now()}`
      setTurnos(x => [...x, { id, pregunta: p, fecha: new Date().toISOString() }])
      return { id }
    },
    onSuccess: (r, _p, ctx) => {
      setTurnos(x => x.map(tu => (tu.id === ctx?.id ? { ...tu, respuesta: r } : tu)))
      void qc.invalidateQueries({ queryKey: CLAVES_CONOCIMIENTO_DEL_PORTAL.preguntas })
    },
    onError: (e, _p, ctx) => setTurnos(x => x.map(tu => (tu.id === ctx?.id ? { ...tu, error: errorDe(e, t('pconoc.error')) } : tu))),
  })
  useEffect(() => { finRef.current?.scrollIntoView?.({ block: 'end' }) }, [turnos])

  const enviar = () => {
    const p = texto.trim()
    if (!p || preguntar.isPending) return
    setTexto('')
    preguntar.mutate(p)
  }
  const abrirPasada = (p: PreguntaDelPortal) => setTurnos([{ id: p.id, pregunta: p.pregunta, fecha: p.created_at ?? new Date().toISOString(), respuesta: p }])
  const autor = t('pconoc.autor')
  const textosPropios = { mensajeDe: t('governedconversations.mensaje_de', { name: t('pas_you') }) }
  const textosDelAsistente = { mensajeDe: t('governedconversations.mensaje_de', { name: autor }), bot: autor }
  const pasadas = historial.data ?? []

  return (
    <div className="doc-preguntar">
      <PantallaDeChat incrustada>
        <ListaDeChats estrecha cargando={historial.isLoading}
          vacio={pasadas.length ? null : { titulo: t('pconoc.sin_preguntas'), descripcion: t('pconoc.sin_preguntas_desc'), icono: <MessagesSquare /> }}>
          {pasadas.map(p => (
            <FilaDeConversacion key={p.id} titulo={p.pregunta} activa={turnos.length === 1 && turnos[0].id === p.id} onClick={() => abrirPasada(p)}
              icono={<MessagesSquare size={16} aria-hidden="true" />} title={p.created_at ? fmtDateTime(p.created_at) : undefined} />
          ))}
        </ListaDeChats>
        <PanelDeChat etiqueta={t('pconoc.titulo')}>
          <CabeceraDeConversacion titulo={t('pconoc.titulo')} icono={<BookOpenText size={16} aria-hidden="true" />} subtitulo={t('pconoc.subtitulo')} />
          <ZonaDeMensajes etiqueta={t('pconoc.mensajes')}>
            {turnos.length === 0 && !preguntar.isPending && (
              <EmptyState compacto icon={<FileSearch />} title={t('pconoc.vacio')} description={t('pconoc.vacio_desc')} />
            )}
            {turnos.map(tu => (
              <Fragment key={tu.id}>
                <FilaDeMensaje propio autor={t('pas_you')} fecha={tu.fecha} textos={textosPropios}
                  cuerpo={<div className="chat-msg__body">{tu.pregunta}</div>} />
                {(tu.respuesta || tu.error) && (
                  <FilaDeMensaje esBot autor={autor} fecha={tu.fecha} textos={textosDelAsistente}
                    cuerpo={tu.error ? <Aviso tono="peligro">{tu.error}</Aviso> : (
                      <div className="u-stack-8">
                        <RespuestaConCitas r={tu.respuesta!} onAbrirFuente={onAbrirFuente} />
                        <ValorarRespuesta key={idDePregunta(tu)} preguntaId={idDePregunta(tu)}
                          inicial={(tu.respuesta as Partial<PreguntaDelPortal>).valoracion ?? null} />
                      </div>
                    )} />
                )}
                {!tu.respuesta && !tu.error && (
                  <FilaDeMensaje esBot autor={autor} fecha={null} textos={textosDelAsistente}
                    cuerpo={<Cargando compacto texto={t('pconoc.buscando')} />} />
                )}
              </Fragment>
            ))}
            <div ref={finRef} />
          </ZonaDeMensajes>
          <EditorDeChat
            valor={texto}
            onCambiar={setTexto}
            onEnviar={enviar}
            etiquetaCampo={t('pconoc.campo')}
            placeholder={t('pconoc.campo_ph')}
            etiquetaEnviar={t('pconoc.preguntar')}
            etiquetaEmoji={t('governedconversations.insertar_emoji')}
            desactivado={preguntar.isPending}
          />
        </PanelDeChat>
      </PantallaDeChat>
    </div>
  )
}

/** La pregunta guardada de un turno: la de la respuesta nueva o la del historial (su id es el del turno). */
function idDePregunta(tu: Turno): string {
  const r = tu.respuesta as Partial<RespuestaDelPortal> | undefined
  return r?.pregunta_id || tu.id
}

function RespuestaConCitas({ r, onAbrirFuente }: { r: RespuestaDelPortal | PreguntaDelPortal; onAbrirFuente: AbrirFuenteDelPortal }) {
  const t = useLang()
  const completa = r as Partial<RespuestaDelPortal>
  return (
    <div className="u-stack-8">
      <div className="chat-msg__body doc-respuesta">{r.respuesta}</div>
      {r.abstencion && <p className="doc-ayuda">{t('pconoc.abstencion')}</p>}
      {completa.aviso && <Aviso tono="aviso">{t(`pconoc.aviso_${completa.aviso}`)}</Aviso>}
      {completa.sin_citas && <Aviso tono="aviso">{t('pconoc.sin_citas')}</Aviso>}
      {r.citas.length > 0 && (
        <div className="u-stack-6" role="list" aria-label={t('pconoc.citas')}>
          {r.citas.map(c => <CitaDelPortalPulsable key={`${c.n}-${c.fuente}-${c.fuente_id}`} cita={c} onAbrir={onAbrirFuente} />)}
        </div>
      )}
    </div>
  )
}

/** Una cita: `[n] título`, de dónde sale y su extracto; se pulsa y abre la fuente en el portal. */
export function CitaDelPortalPulsable({ cita, onAbrir }: { cita: CitaDelPortal; onAbrir: AbrirFuenteDelPortal }) {
  const t = useLang()
  const sabeAbrir = cita.fuente === 'kb' || cita.fuente === 'wiki' || cita.fuente === 'portal_documento'
  const contenido = (
    <>
      <span className="doc-cita__titulo"><Quote size={14} aria-hidden="true" /> [{cita.n}] {cita.titulo || '—'}</span>
      <span className="doc-ayuda">{sitioDeCitaDelPortal(t, cita)}</span>
      {cita.extracto_retenido
        ? <span className="doc-ayuda">{t('pconoc.extracto_retenido')}</span>
        : cita.extracto && <span className="doc-cita__extracto">{cita.extracto}</span>}
    </>
  )
  return (
    <div role="listitem">
      {sabeAbrir
        ? <Pulsable className="doc-cita" title={t('pconoc.abrir_cita')} onClick={() => onAbrir(cita)}>{contenido}</Pulsable>
        : <div className="doc-cita">{contenido}</div>}
    </div>
  )
}

/** «Útil» / «No útil» (con comentario opcional) bajo cada respuesta. */
function ValorarRespuesta({ preguntaId, inicial }: { preguntaId: string; inicial: 1 | -1 | null }) {
  const t = useLang()
  const errorDe = useErrorDelPortal()
  const toast = useToast()
  const qc = useQueryClient()
  const [valor, setValor] = useState<1 | -1 | null>(inicial)
  const [pidiendo, setPidiendo] = useState(false)
  const [comentario, setComentario] = useState('')
  const valorar = useMutation({
    mutationFn: (v: { valor: 1 | -1; comentario?: string }) => conocimientoDelPortalApi.valorar(preguntaId, v.valor, v.comentario),
    onSuccess: (_r, v) => {
      setValor(v.valor)
      setPidiendo(false)
      void qc.invalidateQueries({ queryKey: CLAVES_CONOCIMIENTO_DEL_PORTAL.preguntas })
      toast.success(t(v.valor === -1 ? 'pconoc.valoracion_negativa_guardada' : 'pconoc.valoracion_guardada'))
    },
    onError: e => toast.error(errorDe(e, t('pconoc.valorar_error'))),
  })
  return (
    <div className="doc-valorar" role="group" aria-label={t('pconoc.valorar')}>
      <span className="doc-ayuda">{t('pconoc.te_sirvio')}</span>
      <IconButton variante="caja" tono={valor === 1 ? 'acento' : 'neutro'} aria-pressed={valor === 1} disabled={valorar.isPending}
        ariaLabel={t('pconoc.util')} onClick={() => valorar.mutate({ valor: 1 })}><ThumbsUp /></IconButton>
      <IconButton variante="caja" tono={valor === -1 ? 'peligro' : 'neutro'} aria-pressed={valor === -1} disabled={valorar.isPending}
        ariaLabel={t('pconoc.no_util')} onClick={() => setPidiendo(true)}><ThumbsDown /></IconButton>
      {valor === 1 && <span className="doc-ayuda">{t('pconoc.marcada_util')}</span>}
      {valor === -1 && <span className="doc-ayuda">{t('pconoc.marcada_no_util')}</span>}
      <PortalModal open={pidiendo} onClose={() => setPidiendo(false)} size="sm" avisarSinGuardar={false} title={t('pconoc.no_util_titulo')}
        footer={(
          <>
            <PortalButton variant="secondary" onClick={() => setPidiendo(false)}>{t('common.cancel')}</PortalButton>
            <PortalButton icon={<ThumbsDown />} loading={valorar.isPending} onClick={() => valorar.mutate({ valor: -1, comentario })}>
              {t('pconoc.marcar_no_util')}
            </PortalButton>
          </>
        )}>
        <div className="u-stack-12">
          <Aviso tono="info">{t('pconoc.no_util_ayuda')}</Aviso>
          <PortalField label={t('pconoc.no_util_comentario')} hint={t('pconoc.no_util_comentario_ayuda')}>
            <PortalTextarea rows={3} maxLength={2000} value={comentario} aria-label={t('pconoc.no_util_comentario')}
              onChange={e => setComentario(e.target.value)} />
          </PortalField>
        </div>
      </PortalModal>
    </div>
  )
}
