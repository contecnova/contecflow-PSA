/**
 * «Preguntar a los datos» (`/preguntar`, D7; F3 del motor analítico, 29-11-2026; docs/MOTOR_ANALITICO.md §12).
 *
 * Una conversación para preguntar a los datos de la empresa con las MISMAS piezas que el resto de chats
 * (`components/chat`: pantalla, lista, cabecera, `FilaDeMensaje` con burbujas —lo propio a la derecha— y
 * `EditorDeChat`). La respuesta del motor va en su burbuja con `RespuestaAnalitica`: texto, gráfico, tabla,
 * de dónde sale el dato, recibo verificable, valorar, «Cómo se ha calculado» (con el SQL solo para quien
 * gestiona el catálogo o audita) y aclaraciones. Historial de conversaciones a la izquierda (`?c=` abre una).
 * La respuesta llega por SSE con sus fases (entendiendo, consultando, verificando, dibujando).
 *
 * Sustituye a «Preguntar a la empresa» (`/ask-company`, redirige aquí) y, cuando F4 retire el explorador,
 * a `/data-explorer` (ver `rutas.ts`). Capacidad: `analitica.preguntar`.
 */
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Gauge, Loader2, MessagesSquare, Plus, Sparkles, Trash2 } from 'lucide-react'
import PageShell from '../../components/layout/PageShell'
import PageHeader from '../../components/layout/PageHeader'
import { Button, Chip, EmptyState, IconButton, Select, SelectorDeContexto, Cargando } from '../../components/ui'
import {
  AvisoDelEditor, CabeceraDeConversacion, EditorDeChat, FilaDeConversacion, FilaDeMensaje, ListaDeChats, PanelDeChat,
  PantallaDeChat, SeparadorDeDia, ZonaDeMensajes, cambiaDeDia,
} from '../../components/chat'
import RespuestaAnalitica from '../../components/analitica/RespuestaAnalitica'
import type { OpcionesDePregunta } from '../../components/analitica/RespuestaAnalitica'
import { useAppLang } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_ANALITICA, ErrorDePregunta, analiticaApi, normalizarRespuesta } from '../../services/api/analitica'
import type { Preferencia, Turno } from '../../services/api/analitica'

/** Ejemplos del vacío (se pulsan y se preguntan). */
const EJEMPLOS = ['analitica.ejemplo_1', 'analitica.ejemplo_2', 'analitica.ejemplo_3', 'analitica.ejemplo_4']
/** Errores propios de la pantalla (no del servidor): se traducen en el grupo `analitica`. */
const ERRORES_DE_PANTALLA = new Set(['analitica_pregunta_no_disponible', 'analitica_sin_flujo'])

interface EnCurso { pregunta: string; fecha: string; fase: string; texto: string }

export default function PreguntarPage(): JSX.Element {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { puede } = useAuth()
  const [params, setParams] = useSearchParams()
  const conversacionId = params.get('c')
  const [buscar, setBuscar] = useState('')
  const [texto, setTexto] = useState('')
  const [preferencia, setPreferencia] = useState<Preferencia>('auto')
  const [turnos, setTurnos] = useState<Turno[]>([])
  const [enCurso, setEnCurso] = useState<EnCurso | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const finRef = useRef<HTMLDivElement | null>(null)
  // «Ver SQL» (según permiso): quien gestiona la capa semántica o audita. El servidor, además, lo omite si no toca.
  const verSql = puede('analitica.catalogo') || puede('analitica.auditar')

  const conversaciones = useQuery({ queryKey: CLAVES_ANALITICA.conversaciones, queryFn: analiticaApi.conversaciones, retry: false })
  const detalle = useQuery({
    queryKey: CLAVES_ANALITICA.conversacion(conversacionId ?? ''), queryFn: () => analiticaApi.conversacion(conversacionId as string),
    enabled: !!conversacionId, retry: false,
  })
  // 30-11-2026: al recargar la conversación justo después de contestar, el turno guardado sustituía al
  // recién recibido. Lo que llegó en vivo manda para ese turno (si el guardado viene sin tabla, la conserva).
  const enVivoRef = useRef<Map<string, Turno['respuesta']>>(new Map())
  useEffect(() => {
    if (!detalle.data) return
    setTurnos(detalle.data.turnos.map(tu => {
      const vivo = enVivoRef.current.get(tu.id) ?? (tu.respuesta.pregunta_id ? enVivoRef.current.get(tu.respuesta.pregunta_id) : undefined)
      return vivo && !(tu.respuesta.columnas.length && tu.respuesta.filas.length) ? { ...tu, respuesta: vivo } : tu
    }))
  }, [detalle.data])
  useEffect(() => { finRef.current?.scrollIntoView?.({ block: 'end' }) }, [turnos, enCurso])
  // Al salir de la pantalla se corta la pregunta en curso.
  useEffect(() => {
    const flujo = abortRef
    return () => flujo.current?.abort()
  }, [])

  const lista = useMemo(() => {
    const q = buscar.trim().toLocaleLowerCase()
    return (conversaciones.data ?? []).filter(c => !q || (c.titulo ?? '').toLocaleLowerCase().includes(q))
  }, [conversaciones.data, buscar])
  const actual = (conversaciones.data ?? []).find(c => c.id === conversacionId)

  const abrir = (id: string | null) => {
    abortRef.current?.abort()
    const sig = new URLSearchParams(params)
    if (id) sig.set('c', id)
    else { sig.delete('c'); setTurnos([]) }
    setParams(sig, { replace: true })
  }

  const borrar = useMutation({
    mutationFn: (id: string) => analiticaApi.borrarConversacion(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.conversaciones }); abrir(null); toast.success(t('analitica.conversacion_borrada')) },
    onError: e => toast.error(extractErr(e)),
  })

  const mensajeDeError = (e: unknown) => {
    if (e instanceof ErrorDePregunta && e.codigo) {
      if (ERRORES_DE_PANTALLA.has(e.codigo)) return t(`analitica.${e.codigo}`)
      // Código del servidor: su texto en `err_srv`; si aún no está en el diccionario, el mensaje que manda el servidor.
      const clave = `err_srv.${e.codigo}`
      const traducido = t(clave, e.parametros ?? {})
      return traducido && traducido !== clave && traducido !== e.codigo ? traducido : e.message
    }
    if (e instanceof ErrorDePregunta && e.message) return e.message
    return extractErr(e, t('analitica.error_generico'))
  }

  const preguntar = async (pregunta: string, opciones: OpcionesDePregunta = {}) => {
    const limpia = pregunta.trim()
    if (!limpia || enCurso) return
    setTexto('')
    const fecha = new Date().toISOString()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setEnCurso({ pregunta: limpia, fecha, fase: 'entendiendo', texto: '' })
    // La conversación nueva llega en la primera fase (o en la respuesta): se abre aunque luego falle.
    const nueva: { id: string | null } = { id: null }
    const abrirNueva = (id: string | null | undefined) => {
      if (!id || id === conversacionId) return
      const sig = new URLSearchParams(params)
      sig.set('c', id)
      setParams(sig, { replace: true })
    }
    try {
      const r = await analiticaApi.preguntarEnFlujo({
        pregunta: limpia, conversacion_id: conversacionId, preferencia, canal: 'pantalla',
        // «Contesta igual»: el servidor aún no lee `sin_aclarar` (F2); la aclaración de texto le pide no repreguntar.
        ...(opciones.sinAclarar ? { sin_aclarar: true, aclaraciones: [t('analitica.aclarar_sin_precisar')] }
          : opciones.aclaraciones?.length ? { aclaraciones: opciones.aclaraciones } : {}),
      }, e => {
        if (e.tipo === 'fase') {
          if (e.conversacion_id) nueva.id = e.conversacion_id
          setEnCurso(x => (x ? { ...x, fase: e.fase } : x))
        } else if (e.tipo === 'texto') setEnCurso(x => (x ? { ...x, texto: x.texto + e.texto } : x))
        else if (e.tipo === 'conversacion') nueva.id = e.conversacion_id
        else if (e.tipo === 'error') throw new ErrorDePregunta(e.codigo, e.mensaje, e.parametros)
      }, ctrl.signal)
      if (r) {
        if (r.pregunta_id) enVivoRef.current.set(r.pregunta_id, r)
        setTurnos(x => [...x, { id: r.pregunta_id ?? `${Date.now()}`, pregunta: limpia, fecha, respuesta: r }])
        qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.conversaciones })
        if (conversacionId) qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.conversacion(conversacionId) })
        abrirNueva(r.conversacion_id ?? nueva.id)
      }
    } catch (e) {
      if ((e as { name?: string })?.name === 'AbortError') return
      // El fallo queda en el hilo, en la burbuja del motor, para que se entienda qué pregunta no se contestó.
      setTurnos(x => [...x, { id: `error-${Date.now()}`, pregunta: limpia, fecha,
        respuesta: normalizarRespuesta({ estado: 'error', motivo_rechazo: mensajeDeError(e) }) }])
      // Si el servidor llegó a abrir la conversación, aparece en la lista (no se abre: se perdería el aviso del fallo).
      if (nueva.id) qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.conversaciones })
    } finally {
      setEnCurso(null)
      abortRef.current = null
    }
  }

  const textosPropios = { mensajeDe: t('chat.message_from', { author: t('chat.tu') }) }
  const textosDelMotor = { mensajeDe: t('chat.message_from', { author: t('analitica.autor_motor') }), bot: t('analitica.etiqueta_bot') }

  return (
    <PageShell>
      <PageHeader
        icon={<MessagesSquare />}
        title={t('nav.preguntar')}
        subtitle={t('analitica.preguntar_subtitulo')}
        showListExport={false}
        actions={(
          <>
            {puede('analitica.metricas') && (
              <Button variant="secondary" icon={<Gauge />} onClick={() => navigate('/metricas')}>{t('nav.metricas')}</Button>
            )}
            <Button icon={<Plus />} onClick={() => abrir(null)}>{t('analitica.conversacion_nueva')}</Button>
          </>
        )}
      />
      <div className="u-stack-12">
        <SelectorDeContexto>
          <Select label={t('analitica.preferencia_motor')} value={preferencia} onChange={e => setPreferencia(e.target.value as Preferencia)}
            hint={t('analitica.preferencia_motor_ayuda')}
            options={(['auto', 'postgres', 'duckdb'] as const).map(p => ({ value: p, label: t(`analitica.preferencia_${p}`) }))} />
        </SelectorDeContexto>
        <PantallaDeChat incrustada>
          <ListaDeChats
            buscar={{ valor: buscar, onCambiar: setBuscar, etiqueta: t('analitica.buscar_conversacion') }}
            cargando={conversaciones.isLoading}
            vacio={lista.length ? null : {
              titulo: t('analitica.sin_conversaciones'),
              descripcion: conversaciones.isError ? t('analitica.historial_no_disponible') : t('analitica.sin_conversaciones_desc'),
              icono: <MessagesSquare />,
            }}
          >
            {lista.map(c => (
              <FilaDeConversacion key={c.id} titulo={c.titulo || t('analitica.sin_titulo')} activa={c.id === conversacionId}
                onClick={() => abrir(c.id)} icono={<MessagesSquare size={16} aria-hidden="true" />}
                title={c.actualizada_en || c.creada_en ? fmtDateTime(c.actualizada_en ?? c.creada_en) : undefined} />
            ))}
          </ListaDeChats>
          <PanelDeChat etiqueta={t('analitica.panel_conversacion')}>
            <CabeceraDeConversacion
              titulo={actual?.titulo || (conversacionId ? t('analitica.sin_titulo') : t('analitica.conversacion_nueva'))}
              icono={<Sparkles size={16} aria-hidden="true" />}
              subtitulo={t('analitica.panel_subtitulo')}
              acciones={conversacionId ? (
                <IconButton ariaLabel={t('analitica.borrar_conversacion')} disabled={borrar.isPending}
                  onClick={async () => {
                    if (await confirmar({ title: t('analitica.borrar_conversacion'), message: t('analitica.borrar_conversacion_confirmar'), danger: true })) {
                      borrar.mutate(conversacionId)
                    }
                  }}>
                  <Trash2 size={16} aria-hidden="true" />
                </IconButton>
              ) : undefined}
            />
            <ZonaDeMensajes etiqueta={t('analitica.mensajes')}>
              {detalle.isLoading && <Cargando compacto texto={t('analitica.cargando_conversacion')} />}
              {!detalle.isLoading && turnos.length === 0 && !enCurso && (
                <EmptyState compacto icon={<Sparkles />} title={t('analitica.vacio_titulo')} description={t('analitica.vacio_desc')}
                  action={(
                    <div className="u-wrap-6" role="group" aria-label={t('analitica.ejemplos')}>
                      {EJEMPLOS.map(k => <Chip key={k} onClick={() => void preguntar(t(k))}>{t(k)}</Chip>)}
                    </div>
                  )} />
              )}
              {turnos.map((tu, i) => (
                <Fragment key={tu.id}>
                  {cambiaDeDia(turnos[i - 1]?.fecha, tu.fecha) && <SeparadorDeDia fecha={tu.fecha} />}
                  <FilaDeMensaje propio autor={t('chat.tu')} fecha={tu.fecha} textos={textosPropios}
                    cuerpo={<div className="chat-msg__body">{tu.pregunta}</div>} />
                  {tu.respuesta && (
                    <FilaDeMensaje esBot autor={t('analitica.autor_motor')} fecha={tu.fecha} textos={textosDelMotor}
                      cuerpo={<RespuestaAnalitica respuesta={tu.respuesta} pregunta={tu.pregunta} onPreguntar={preguntar}
                        verSql={verSql} valorable />} />
                  )}
                </Fragment>
              ))}
              {enCurso && (
                <>
                  <FilaDeMensaje propio autor={t('chat.tu')} fecha={enCurso.fecha} textos={textosPropios}
                    cuerpo={<div className="chat-msg__body">{enCurso.pregunta}</div>} />
                  <FilaDeMensaje esBot autor={t('analitica.autor_motor')} fecha={null} textos={textosDelMotor}
                    cuerpo={(
                      <div className="u-stack-6">
                        <Cargando compacto texto={t(`analitica.fase_${enCurso.fase}`, t('analitica.fase_entendiendo'))} />
                        {enCurso.texto && <div className="chat-msg__body">{enCurso.texto}</div>}
                      </div>
                    )} />
                </>
              )}
              <div ref={finRef} />
            </ZonaDeMensajes>
            <EditorDeChat
              valor={texto}
              onCambiar={setTexto}
              onEnviar={() => void preguntar(texto)}
              etiquetaCampo={t('analitica.campo_pregunta')}
              placeholder={t('analitica.campo_pregunta_ph')}
              etiquetaEnviar={t('analitica.enviar')}
              etiquetaEmoji={t('governedconversations.insertar_emoji')}
              desactivado={!!enCurso}
              encima={enCurso ? (
                <AvisoDelEditor icono={<Loader2 size={14} aria-hidden="true" />} texto={t('analitica.respondiendo')}
                  etiquetaCancelar={t('analitica.detener')} onCancelar={() => abortRef.current?.abort()} />
              ) : null}
            />
          </PanelDeChat>
        </PantallaDeChat>
      </div>
    </PageShell>
  )
}
