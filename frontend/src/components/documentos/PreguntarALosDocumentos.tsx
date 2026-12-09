/**
 * «Preguntar a los documentos» (F3 sobre la API de F2, `POST /conocimiento/preguntar`; docs/DOCUMENTOS.md §18).
 *
 * Es un chat con las piezas comunes (`components/chat`: `FilaDeMensaje` propio/esBot, `EditorDeChat`, la
 * pantalla, la lista y la zona de mensajes; lo vigila `comprobarChatUnico`). Cada respuesta lleva sus citas:
 * pulsar una abre el documento en la página (y el párrafo) citados. Si se abstiene, lo dice; si lo que hay
 * pasa del tope de IA externa (D6) y no hay IA local, da los extractos con su cita y el aviso.
 * Ámbito opcional: una carpeta o unos documentos (la ficha pregunta solo a su documento).
 * F4: bajo cada respuesta, «Útil» / «No útil» (con comentario opcional); una valoración negativa se apunta
 * como hueco de conocimiento (`POST /conocimiento/preguntas/{id}/valorar`).
 */
import { Fragment, useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpenText, FileSearch, MessagesSquare, Quote, ThumbsDown, ThumbsUp } from 'lucide-react'
import {
  CabeceraDeConversacion, EditorDeChat, FilaDeConversacion, FilaDeMensaje, ListaDeChats, PanelDeChat,
  PantallaDeChat, ZonaDeMensajes,
} from '../chat'
import { Aviso, Button, Cargando, EmptyState, IconButton, Modal, PieDeModal, Pulsable, StatusBadge, Textarea } from '../ui'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_DOCUMENTOS, conocimientoApi, type Cita, type PreguntaPasada, type RespuestaConCita } from '../../services/api/documentosGestor'
import { momentoDeCita, PastillaDeClasificacion } from './comun'
import type { DestinoDeCita } from './FichaDeDocumento'

type Turno = { id: string; pregunta: string; fecha: string; respuesta?: RespuestaConCita | Pick<RespuestaConCita, 'respuesta' | 'citas' | 'modo' | 'abstencion'>; error?: string }

export default function PreguntarALosDocumentos({ ambito, compacto, onAbrirCita }: {
  ambito?: { documento_ids?: string[]; carpeta_id?: string | null }
  /** En la ficha de un documento: sin historial a la izquierda. */
  compacto?: boolean
  onAbrirCita: (documentoId: string, cita: DestinoDeCita) => void
}) {
  const { t } = useAppLang()
  const qc = useQueryClient()
  const [texto, setTexto] = useState('')
  const [turnos, setTurnos] = useState<Turno[]>([])
  const finRef = useRef<HTMLDivElement | null>(null)
  const historial = useQuery({ queryKey: CLAVES_DOCUMENTOS.preguntas, queryFn: conocimientoApi.misPreguntas, enabled: !compacto, retry: false })

  const preguntar = useMutation({
    mutationFn: (p: string) => conocimientoApi.preguntar(p, ambito),
    onMutate: p => {
      const id = `t-${Date.now()}`
      setTurnos(x => [...x, { id, pregunta: p, fecha: new Date().toISOString() }])
      return { id }
    },
    onSuccess: (r, _p, ctx) => {
      setTurnos(x => x.map(tu => (tu.id === ctx?.id ? { ...tu, respuesta: r } : tu)))
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.preguntas })
    },
    onError: (e, _p, ctx) => setTurnos(x => x.map(tu => (tu.id === ctx?.id ? { ...tu, error: extractErr(e) } : tu))),
  })
  useEffect(() => { finRef.current?.scrollIntoView?.({ block: 'end' }) }, [turnos])

  const enviar = () => {
    const p = texto.trim()
    if (!p || preguntar.isPending) return
    setTexto('')
    preguntar.mutate(p)
  }
  const abrirPasada = (p: PreguntaPasada) => setTurnos([{ id: p.id, pregunta: p.pregunta, fecha: p.created_at ?? new Date().toISOString(), respuesta: p }])

  const textosPropios = { mensajeDe: t('chat.message_from', { author: t('chat.tu') }) }
  const textosDelAsistente = { mensajeDe: t('chat.message_from', { author: t('documentos.autor_documentos') }), bot: t('documentos.etiqueta_bot') }

  const panel = (
    <PanelDeChat etiqueta={t('documentos.preguntar_panel')}>
      <CabeceraDeConversacion titulo={t('documentos.preguntar_titulo')} icono={<BookOpenText size={16} aria-hidden="true" />}
        subtitulo={ambito?.documento_ids?.length ? t('documentos.preguntar_a_este') : ambito?.carpeta_id ? t('documentos.preguntar_en_carpeta') : t('documentos.preguntar_subtitulo')} />
      <ZonaDeMensajes etiqueta={t('documentos.mensajes')}>
        {turnos.length === 0 && !preguntar.isPending && (
          <EmptyState compacto icon={<FileSearch />} title={t('documentos.preguntar_vacio')} description={t('documentos.preguntar_vacio_desc')} />
        )}
        {turnos.map(tu => (
          <Fragment key={tu.id}>
            <FilaDeMensaje propio autor={t('chat.tu')} fecha={tu.fecha} textos={textosPropios}
              cuerpo={<div className="chat-msg__body">{tu.pregunta}</div>} />
            {(tu.respuesta || tu.error) && (
              <FilaDeMensaje esBot autor={t('documentos.autor_documentos')} fecha={tu.fecha} textos={textosDelAsistente}
                cuerpo={tu.error ? <Aviso tono="peligro">{tu.error}</Aviso> : (
                  <div className="u-stack-8">
                    <Respuesta r={tu.respuesta!} onAbrirCita={onAbrirCita} />
                    <ValorarRespuesta key={idDePregunta(tu)} preguntaId={idDePregunta(tu)}
                      inicial={(tu.respuesta as Partial<PreguntaPasada>).valoracion ?? null}
                      comentarioInicial={(tu.respuesta as Partial<PreguntaPasada>).valoracion_comentario ?? ''} />
                  </div>
                )} />
            )}
            {!tu.respuesta && !tu.error && (
              <FilaDeMensaje esBot autor={t('documentos.autor_documentos')} fecha={null} textos={textosDelAsistente}
                cuerpo={<Cargando compacto texto={t('documentos.buscando_en_documentos')} />} />
            )}
          </Fragment>
        ))}
        <div ref={finRef} />
      </ZonaDeMensajes>
      <EditorDeChat
        valor={texto}
        onCambiar={setTexto}
        onEnviar={enviar}
        etiquetaCampo={t('documentos.campo_pregunta')}
        placeholder={t('documentos.campo_pregunta_ph')}
        etiquetaEnviar={t('documentos.preguntar')}
        etiquetaEmoji={t('governedconversations.insertar_emoji')}
        desactivado={preguntar.isPending}
      />
    </PanelDeChat>
  )

  if (compacto) return <div className="doc-preguntar doc-preguntar--compacto"><PantallaDeChat incrustada>{panel}</PantallaDeChat></div>
  return (
    <div className="doc-preguntar">
      <PantallaDeChat incrustada>
        <ListaDeChats estrecha cargando={historial.isLoading}
          vacio={(historial.data ?? []).length ? null : { titulo: t('documentos.sin_preguntas'), descripcion: t('documentos.sin_preguntas_desc'), icono: <MessagesSquare /> }}>
          {(historial.data ?? []).map(p => (
            <FilaDeConversacion key={p.id} titulo={p.pregunta} activa={turnos.length === 1 && turnos[0].id === p.id} onClick={() => abrirPasada(p)}
              icono={<MessagesSquare size={16} aria-hidden="true" />} title={p.created_at ? fmtDateTime(p.created_at) : undefined} />
          ))}
        </ListaDeChats>
        {panel}
      </PantallaDeChat>
    </div>
  )
}

/** La pregunta guardada de un turno: la de la respuesta nueva o la del historial (su id es el del turno). */
function idDePregunta(tu: Turno): string {
  const r = tu.respuesta as Partial<RespuestaConCita> | undefined
  return r?.pregunta_id || tu.id
}

/** «Útil» / «No útil» bajo una respuesta. «No útil» pide un comentario opcional y apunta un hueco de conocimiento. */
function ValorarRespuesta({ preguntaId, inicial, comentarioInicial = '' }: { preguntaId: string; inicial: 1 | -1 | null; comentarioInicial?: string }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [valor, setValor] = useState<1 | -1 | null>(inicial)
  const [pidiendoComentario, setPidiendoComentario] = useState(false)
  const [comentario, setComentario] = useState(comentarioInicial)
  const valorar = useMutation({
    mutationFn: (v: { valor: 1 | -1; comentario?: string }) => conocimientoApi.valorar(preguntaId, v.valor, v.comentario),
    onSuccess: r => {
      setValor(r.valoracion)
      setPidiendoComentario(false)
      void qc.invalidateQueries({ queryKey: CLAVES_DOCUMENTOS.preguntas })
      toast.success(t(r.valoracion === -1 ? 'documentos.valoracion_negativa_guardada' : 'documentos.valoracion_guardada'))
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="doc-valorar" role="group" aria-label={t('documentos.valorar_respuesta')}>
      <span className="doc-ayuda">{t('documentos.te_sirvio')}</span>
      <IconButton variante="caja" tono={valor === 1 ? 'acento' : 'neutro'} aria-pressed={valor === 1} disabled={valorar.isPending}
        ariaLabel={t('documentos.util')} onClick={() => valorar.mutate({ valor: 1 })}><ThumbsUp /></IconButton>
      <IconButton variante="caja" tono={valor === -1 ? 'peligro' : 'neutro'} aria-pressed={valor === -1} disabled={valorar.isPending}
        ariaLabel={t('documentos.no_util')} onClick={() => setPidiendoComentario(true)}><ThumbsDown /></IconButton>
      {valor === 1 && <span className="doc-ayuda">{t('documentos.marcada_util')}</span>}
      {valor === -1 && <span className="doc-ayuda">{t('documentos.marcada_no_util')}</span>}
      {pidiendoComentario && (
        <Modal open onClose={() => setPidiendoComentario(false)} size="sm" avisarSinGuardar={false} title={t('documentos.no_util_titulo')}>
          <div className="u-stack-12">
            <Aviso tono="info">{t('documentos.no_util_hueco')}</Aviso>
            <Textarea label={t('documentos.no_util_comentario')} rows={3} maxLength={2000} value={comentario}
              hint={t('documentos.no_util_comentario_ayuda')} onChange={e => setComentario(e.target.value)} />
            <PieDeModal>
              <Button variant="secondary" onClick={() => setPidiendoComentario(false)}>{t('documentos.cancelar')}</Button>
              <Button icon={<ThumbsDown />} loading={valorar.isPending} onClick={() => valorar.mutate({ valor: -1, comentario })}>
                {t('documentos.marcar_no_util')}
              </Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </div>
  )
}

function Respuesta({ r, onAbrirCita }: { r: NonNullable<Turno['respuesta']>; onAbrirCita: (id: string, c: DestinoDeCita) => void }) {
  const { t } = useAppLang()
  const completa = r as Partial<RespuestaConCita>
  return (
    <div className="u-stack-8">
      <div className="chat-msg__body doc-respuesta">{r.respuesta}</div>
      {r.abstencion && <p className="doc-ayuda">{t('documentos.abstencion_ayuda')}</p>}
      {completa.aviso && <Aviso tono="aviso">{t(`documentos.aviso_${completa.aviso}`, completa.aviso)}</Aviso>}
      {completa.sin_citas && <Aviso tono="aviso">{t('documentos.respuesta_sin_citas')}</Aviso>}
      {r.citas.length > 0 && (
        <div className="u-stack-6" role="list" aria-label={t('documentos.citas')}>
          {r.citas.map(c => <CitaPulsable key={`${c.n}-${c.fragmento_id ?? c.fuente_id}`} cita={c} onAbrir={onAbrirCita} />)}
        </div>
      )}
      {completa.proveedor && <p className="doc-ayuda">{t('documentos.respondido_con', { proveedor: completa.proveedor, ms: completa.ms ?? 0 })}</p>}
    </div>
  )
}

export function textoDeCita(t: (k: string, p?: Record<string, unknown>) => string, c: Cita) {
  // F5 (D11): en un vídeo o un audio, el momento citado (`m:ss` o `h:mm:ss`).
  const momento = momentoDeCita(c)
  const sitio = [
    c.pagina ? t('documentos.cita_pagina', { n: c.pagina }) : null,
    c.parrafo ? t('documentos.cita_parrafo', { n: c.parrafo }) : null,
    c.hoja ? t('documentos.cita_hoja', { hoja: c.hoja }) : null,
    momento ? t('documentos.cita_momento', { t: momento }) : null,
  ].filter(Boolean).join(' · ')
  return `[${c.n}] ${c.titulo || '—'}${c.version ? ` (v${c.version})` : ''}${sitio ? ` · ${sitio}` : ''}`
}

/** El sitio al que abre una cita de documento: página, párrafo y, en medios, el segundo. */
export function destinoDeCita(c: Pick<Cita, 'pagina' | 'parrafo'> & { segundo?: number | null }): DestinoDeCita {
  return { pagina: c.pagina, parrafo: c.parrafo, segundo: c.segundo ?? null }
}

/** Una cita que se pulsa para abrir el documento en su sitio. Solo las de documentos se abren aquí. */
export function CitaPulsable({ cita, onAbrir }: { cita: Cita; onAbrir: (id: string, c: DestinoDeCita) => void }) {
  const { t } = useAppLang()
  const id = cita.documento_id
  const contenido = (
    <>
      <span className="doc-cita__titulo"><Quote size={14} aria-hidden="true" /> {textoDeCita(t, cita)}</span>
      <PastillaDeClasificacion nivel={cita.clasificacion} />
      {cita.origen === 'imagen' && <StatusBadge kind="info" caps={false}>{t('documentos.cita_imagen')}</StatusBadge>}
      {cita.extracto_retenido
        ? <span className="doc-ayuda">{t('documentos.extracto_retenido')}</span>
        : cita.extracto && <span className="doc-cita__extracto">{cita.extracto}</span>}
    </>
  )
  return (
    <div role="listitem">
      {id ? (
        <Pulsable className="doc-cita" title={t('documentos.abrir_cita')} onClick={() => onAbrir(id, destinoDeCita(cita))}>
          {contenido}
        </Pulsable>
      ) : <div className="doc-cita">{contenido}</div>}
    </div>
  )
}
