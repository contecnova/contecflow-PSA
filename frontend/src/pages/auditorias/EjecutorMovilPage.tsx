/**
 * Ejecutor móvil SIN CONEXIÓN (`/auditorias/:id/movil`; F4, D7; docs/AUDITORIAS.md §13).
 *
 * Trabaja SOLO con la copia local cifrada (`lib/auditorias/almacenSinConexion.ts`): la auditoría descargada
 * (definición congelada de la versión, preguntas LPA copiadas, ámbito mínimo) y lo hecho aquí. Con red o sin ella,
 * todo se guarda primero en el dispositivo y se sube por la cola (`lib/auditorias/sincronizar.ts`), que el servidor
 * vuelve a evaluar. La evaluación al momento es la común (`lib/formularios/evaluar.ts`, gemela de la del servidor):
 * no hay una tercera lógica. La pregunta se pinta con la misma pieza que el ejecutor web y la vista previa
 * (`CampoDePregunta`).
 *
 * Móvil: una pregunta por pantalla (o todas), botones grandes (`ZonaDeBotones tamano="lg"`), cámara directa
 * (foto sin metadatos EXIF, comprimida), firma en pantalla y ubicación SOLO si el tipo la exige y la empresa la
 * permite (D8). Fotos, firmas y ubicación son dato personal: aviso en pantalla.
 * En campo (PENDIENTE 37; docs/AUDITORIAS.md §17): cada foto se revisa antes de guardarla (difuminar caras, marcar),
 * el vídeo se comprime en el dispositivo y el QR del ámbito se lee con la cámara (o llega en `?qr=` desde la
 * pantalla del QR); lo leído va con empezar o enviar y lo vuelve a comprobar el servidor.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, ClipboardCheck, CloudOff, Download, Gauge, PenLine, Play, QrCode, RefreshCw,
  Send,
} from 'lucide-react'
import {
  Aviso, Button, Card, Cargando, EmptyState, EnlaceBoton, KpiCard, Page, Segmentado, StatusBadge, ZonaDeBotones, hasta,
} from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate, idiomaActivo } from '../../utils/helpers'
import { evaluar } from '../../lib/formularios/evaluar'
import type { PreguntaDef, Respuesta, Respuestas } from '../../lib/formularios/evaluar'
import { urlDeEvidencia, urlDeImagen } from '../../services/api/auditorias'
import type { PaqueteAud } from '../../services/api/auditoriasSinConexion'
import CampoDePregunta from '../../components/formularios/CampoDePregunta'
import Firma from '../../components/auditorias/Firma'
import { EstadoAud, textoEn } from '../../components/auditorias/comun'
import { useAuditoriasSinConexion } from '../../hooks/useAuditoriasSinConexion'
import {
  EVENTO_CAMBIO_SIN_CONEXION, avisarCambio, encolar, leerFichero, leerPaquete, leerTrabajo, guardarTrabajo, operaciones,
  quitarFichero, quitarOperacion,
} from '../../lib/auditorias/almacenSinConexion'
import type { Operacion, TrabajoLocal } from '../../lib/auditorias/almacenSinConexion'
import { descargarParaLlevar, idDeImagen } from '../../lib/auditorias/descargar'
import { idLocal, prepararEvidencia, ubicacionActual } from '../../lib/auditorias/fotos'
import LectorQr, { comprobarQr } from '../../components/auditorias/LectorQr'

const RETARDO_MS = 800
const ahora = () => new Date().toISOString()

export default function EjecutorMovilPage(): JSX.Element {
  const t = useAppT()
  const toast = useToast()
  const { id = '' } = useParams()
  const sc = useAuditoriasSinConexion()
  const [paquete, setPaquete] = useState<PaqueteAud | null | undefined>(undefined)
  const [trabajo, setTrabajo] = useState<TrabajoLocal | null>(null)
  const [ops, setOps] = useState<Operacion[]>([])
  const [descargando, setDescargando] = useState(false)

  const cargar = useCallback(async () => {
    const p = await leerPaquete(id)
    setPaquete(p)
    setTrabajo(p ? await leerTrabajo(id) : null)
    setOps(await operaciones(id))
  }, [id])
  useEffect(() => {
    void cargar()
    const alCambiar = () => { void operaciones(id).then(setOps) }
    window.addEventListener(EVENTO_CAMBIO_SIN_CONEXION, alCambiar)
    return () => window.removeEventListener(EVENTO_CAMBIO_SIN_CONEXION, alCambiar)
  }, [cargar, id, sc.disponible])

  const descargar = async () => {
    setDescargando(true)
    try { await descargarParaLlevar(id); await cargar(); toast.success(t('aud.sc_descargada')) } catch (e) { toast.error(extractErr(e)) } finally { setDescargando(false) }
  }

  const titulo = paquete ? `${paquete.auditoria.codigo}${paquete.auditoria.titulo ? ` · ${paquete.auditoria.titulo}` : ''}` : t('aud.sc_movil')
  const subtitulo = (
    <span className="frm-fila">
      <StatusBadge kind={sc.enLinea ? 'success' : 'warning'} dot caps={false}>{t(sc.enLinea ? 'aud.sc_con_red' : 'aud.sc_sin_red')}</StatusBadge>
      {trabajo && <EstadoAud valor={trabajo.estado} />}
      {ops.length > 0 && <StatusBadge kind="info" caps={false}>{t('aud.sc_por_subir', { n: ops.length })}</StatusBadge>}
    </span>)
  return (
    <Page icon={<ClipboardCheck size={18} />} title={titulo} subtitle={subtitulo}
      actions={<EnlaceBoton to="/auditorias?tab=sin_conexion" variant="secondary" icon={<CloudOff />}>{t('aud.sc_titulo')}</EnlaceBoton>}>
      {!sc.disponible && <EmptyState icon={<CloudOff />} title={t('aud.sc_no_disponible')} description={t('aud.sc_no_disponible_ayuda')} />}
      {sc.disponible && paquete === undefined && <Cargando />}
      {sc.disponible && paquete === null && (
        <EmptyState icon={<Download />} title={t('aud.sc_no_descargada')}
          description={sc.enLinea ? t('aud.sc_no_descargada_ayuda') : t('aud.sc_no_descargada_sin_red')}
          action={sc.enLinea ? <Button icon={<Download />} loading={descargando} onClick={descargar}>{t('aud.sc_descargar')}</Button> : null} />)}
      {sc.disponible && paquete && trabajo && (
        <Ejecucion paquete={paquete} inicial={trabajo} ops={ops} enLinea={sc.enLinea} sincronizando={sc.sincronizando}
          sincronizar={() => { void sc.sincronizar() }} />)}
    </Page>
  )
}

interface PropsEjecucion {
  paquete: PaqueteAud
  inicial: TrabajoLocal
  ops: Operacion[]
  enLinea: boolean
  sincronizando: boolean
  sincronizar: () => void
}

function Ejecucion({ paquete, inicial, ops, enLinea, sincronizando, sincronizar }: PropsEjecucion) {
  const t = useAppT()
  const toast = useToast()
  const id = paquete.auditoria.id
  const idioma = paquete.auditoria.idioma || idiomaActivo()   // PENDIENTE 64: sin idioma propio, el de la interfaz
  const definicion = paquete.definicion
  const politica = paquete.politica
  const [trabajo, setTrabajo] = useState<TrabajoLocal>(inicial)
  const [pendientes, setPendientes] = useState<Set<string>>(new Set())
  const [modo, setModo] = useState<string>(() => (typeof window !== 'undefined' && window.matchMedia?.(hasta('movilGrande')).matches ? 'una' : 'todas'))
  const [indice, setIndice] = useState(0)
  const [firmaDe, setFirmaDe] = useState<string | null>(null)
  const [leyendoQr, setLeyendoQr] = useState(false)
  const [params, setParams] = useSearchParams()
  const [ocupado, setOcupado] = useState(false)
  const [urls, setUrls] = useState<Record<string, string>>({})
  const temporizador = useRef<number | null>(null)
  const trabajoRef = useRef(trabajo)
  trabajoRef.current = trabajo
  // La función de sincronizar cambia en cada pintado del padre: se lee de una referencia para que el guardado
  // continuo no se reprograme (ni se vuelque antes de tiempo) por eso.
  const sincronizarRef = useRef(sincronizar)
  sincronizarRef.current = sincronizar
  const subir = useCallback(() => { if (navigator.onLine) sincronizarRef.current() }, [])

  const editable = trabajo.estado === 'en_curso'
  const puedeEmpezar = trabajo.estado === 'planificada' || trabajo.estado === 'asignada'
  const conflicto = ops.some(o => o.situacion === 'conflicto')
  const conError = ops.find(o => o.situacion === 'error')

  // URLs locales de las evidencias capturadas aquí y de las imágenes del estándar (descifradas en memoria).
  useEffect(() => {
    let vivo = true
    const creadas: string[] = []
    void (async () => {
      const salida: Record<string, string> = {}
      const ids = [...trabajo.evidencias.filter(e => e.local).map(e => e.id), ...(paquete.imagenes ?? []).map(d => idDeImagen(id, d))]
      for (const x of ids) {
        const f = await leerFichero(x)
        if (f) { const u = URL.createObjectURL(f.blob); creadas.push(u); salida[x] = u }
      }
      if (vivo) setUrls(salida)
    })()
    return () => { vivo = false; creadas.forEach(u => URL.revokeObjectURL(u)) }
  }, [trabajo.evidencias, paquete.imagenes, id])

  const evidenciasDe = useMemo(() => {
    const m: Record<string, { id: string; tipo: string }[]> = {}
    for (const e of trabajo.evidencias) if (e.pregunta) (m[e.pregunta] ??= []).push({ id: e.id, tipo: e.tipo })
    return m
  }, [trabajo.evidencias])
  const conEvidencias: Respuestas = useMemo(() => {
    const r: Respuestas = {}
    for (const k of new Set([...Object.keys(trabajo.respuestas), ...Object.keys(evidenciasDe)])) {
      r[k] = { ...(trabajo.respuestas[k] ?? {}), evidencias: evidenciasDe[k]?.length ?? 0 }
    }
    return r
  }, [trabajo.respuestas, evidenciasDe])
  const ev = useMemo(() => evaluar(definicion, conEvidencias, paquete.opciones ?? {}), [definicion, conEvidencias, paquete.opciones])

  // Preguntas visibles en orden (para «una por pantalla»), con su sección.
  const visibles = useMemo(() => definicion.secciones.filter(s => ev.secciones[s.clave]?.visible)
    .flatMap(s => s.preguntas.filter(p => ev.preguntas[p.clave]?.visible).map(p => ({ s, p }))), [definicion, ev])
  const actual = visibles[Math.min(indice, Math.max(visibles.length - 1, 0))]

  const persistir = useCallback(async (sig: TrabajoLocal) => {
    setTrabajo(sig)
    await guardarTrabajo(id, sig)
  }, [id])

  // Guardado continuo local: cada lote de cambios va a la cola con su clave de idempotencia.
  const volcar = useCallback(async (claves: string[]) => {
    if (claves.length === 0) return
    const tr = trabajoRef.current
    await guardarTrabajo(id, tr)
    await encolar(id, 'respuestas', {
      capturado_en: ahora(),
      items: claves.map(k => ({
        pregunta: k, valor: tr.respuestas[k]?.valor ?? null, na: tr.respuestas[k]?.na === true,
        comentario: tr.respuestas[k]?.comentario ?? null, respondida_en: ahora(),
        clave_idempotencia: `${id.slice(0, 8)}:${k}:${Date.now().toString(36)}:${Math.random().toString(36).slice(2, 8)}`,
      })),
    })
    setPendientes(p => { const s = new Set(p); claves.forEach(k => s.delete(k)); return s })
    avisarCambio()
    subir()
  }, [id, subir])
  useEffect(() => {
    if (pendientes.size === 0) return
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => { void volcar(Array.from(pendientes)) }, RETARDO_MS)
  }, [pendientes, volcar])
  // Al salir de la pantalla no se pierde lo último tecleado.
  const pendientesRef = useRef(pendientes)
  pendientesRef.current = pendientes
  useEffect(() => () => {
    if (temporizador.current) window.clearTimeout(temporizador.current)
    if (pendientesRef.current.size) void volcar(Array.from(pendientesRef.current))
  }, [volcar])

  const responder = (clave: string, cambio: Partial<Respuesta>) => {
    if (!editable) return
    setTrabajo(x => ({ ...x, respuestas: { ...x.respuestas, [clave]: { ...(x.respuestas[clave] ?? {}), ...cambio } } }))
    setPendientes(p => new Set(p).add(clave))
  }

  const preguntaDe = (clave: string): PreguntaDef | undefined => definicion.secciones.flatMap(s => s.preguntas).find(p => p.clave === clave)

  const capturar = async (pregunta: string, fichero: Blob, tipo: 'foto' | 'video' | 'adjunto', nombre: string, anotada = false) => {
    if (!editable) return
    const yaFotos = (evidenciasDe[pregunta] ?? []).filter(e => e.tipo === 'foto').length
    if (tipo === 'foto' && politica.fotos_max && yaFotos >= politica.fotos_max) {
      toast.error(t('aud.sc_demasiadas_fotos', { n: politica.fotos_max }))
      return
    }
    setOcupado(true)
    try {
      const blob = await prepararEvidencia(fichero, tipo, politica)
      if (tipo === 'foto' && politica.foto_max_kb && blob.size > politica.foto_max_kb * 1024) {
        toast.error(t('aud.sc_foto_grande', { kb: politica.foto_max_kb }))
        return
      }
      if (tipo === 'video' && politica.video_max_kb && blob.size > politica.video_max_kb * 1024) {
        toast.error(t('aud.video_grande', { kb: politica.video_max_kb }))
        return
      }
      const local = idLocal()
      const ubicacion = tipo === 'foto' && paquete.ubicacion_permitida ? await ubicacionActual() : null
      await encolar(id, 'evidencia', { local_id: local, tipo, pregunta, tomada_en: ahora(), capturado_en: ahora(), anotada, ubicacion },
        { local_id: local, blob, nombre: tipo === 'foto' ? `${pregunta}.jpg` : blob === fichero ? nombre : `${pregunta}.webm` })
      const p = preguntaDe(pregunta)
      const sig: TrabajoLocal = { ...trabajoRef.current, evidencias: [...trabajoRef.current.evidencias, { id: local, tipo, pregunta, local: true }] }
      await persistir(sig)
      if (p && (p.tipo === 'foto' || p.tipo === 'adjunto' || p.tipo === 'firma')) {
        const previas = Array.isArray(sig.respuestas[pregunta]?.valor) ? (sig.respuestas[pregunta]?.valor as string[]) : []
        responder(pregunta, { valor: [...previas, local] })
      }
      avisarCambio()
      subir()
    } catch (e) {
      toast.error(extractErr(e))
    } finally {
      setOcupado(false)
      setFirmaDe(null)
    }
  }

  const quitar = async (evId: string) => {
    // Solo lo capturado aquí y aún sin subir; lo ya subido se quita desde la web con red (F2).
    const op = ops.find(o => o.local_id === evId && o.situacion === 'pendiente')
    if (!op) { toast.info(t('aud.sc_ya_subida')); return }
    await quitarOperacion(op.id)
    await quitarFichero(evId)
    const tr = trabajoRef.current
    const respuestas = { ...tr.respuestas }
    for (const [k, r] of Object.entries(respuestas)) {
      if (Array.isArray(r?.valor) && (r.valor as string[]).includes(evId)) {
        const resto = (r.valor as string[]).filter(x => x !== evId)
        respuestas[k] = { ...r, valor: resto.length ? resto : null }
        setPendientes(p => new Set(p).add(k))
      }
    }
    await persistir({ ...tr, respuestas, evidencias: tr.evidencias.filter(e => e.id !== evId) })
    avisarCambio()
  }

  const empezar = async () => {
    setOcupado(true)
    try {
      const ubicacion = paquete.ubicacion_permitida ? await ubicacionActual() : null
      const qr = trabajoRef.current.ambito_qr
      await encolar(id, 'empezar', { idioma, ubicacion, capturado_en: ahora(), ...(qr ? { ambito_qr: { codigo: qr.codigo, leido_en: qr.leido_en } } : {}) })
      await persistir({ ...trabajoRef.current, estado: 'en_curso' })
      avisarCambio()
      subir()
    } finally { setOcupado(false) }
  }

  // PENDIENTE 37: lo leído del QR del ámbito (con la cámara o desde la pantalla del QR, `?qr=`), guardado en el trabajo.
  const tomarQr = async (texto: string) => {
    setLeyendoQr(false)
    const r = await comprobarQr(texto, paquete.ambito?.qr_huella)
    await persistir({ ...trabajoRef.current, ambito_qr: r })
    if (r.coincide) toast.success(t('aud.qr_coincide')); else toast.warning(t('aud.qr_no_coincide'), 8000)
  }
  const leidoEnUrl = params.get('qr')
  useEffect(() => {
    if (!leidoEnUrl) return
    void tomarQr(leidoEnUrl)
    params.delete('qr')
    setParams(params, { replace: true })
  }, [leidoEnUrl]) // eslint-disable-line react-hooks/exhaustive-deps -- se toma el QR una vez por lectura; `tomarQr` y `params` cambian en cada render

  const firmarAuditor = async (png: Blob) => {
    const local = idLocal()
    await encolar(id, 'firma', { local_id: local, tomada_en: ahora(), capturado_en: ahora() }, { local_id: local, blob: png, nombre: 'firma-auditor.png' })
    await persistir({ ...trabajoRef.current, firma_auditor: true })
    setFirmaDe(null)
    avisarCambio()
    subir()
  }

  const enviar = async () => {
    if (!ev.completa) { toast.error(t('aud.sc_incompleta', { n: ev.errores })); return }
    if (politica.firma_exigida && !trabajo.firma_auditor) { toast.error(t('aud.sc_falta_firma')); return }
    setOcupado(true)
    try {
      if (pendientes.size) await volcar(Array.from(pendientes))
      const ubicacion = paquete.ubicacion_permitida ? await ubicacionActual() : null
      const qr = trabajoRef.current.ambito_qr
      await encolar(id, 'enviar', { ubicacion, capturado_en: ahora(), ...(qr ? { ambito_qr: { codigo: qr.codigo, leido_en: qr.leido_en } } : {}) })
      await persistir({ ...trabajoRef.current, estado: 'enviada' })
      toast.success(t(navigator.onLine ? 'aud.sc_enviada' : 'aud.sc_enviada_sin_red'))
      avisarCambio()
      subir()
    } finally { setOcupado(false) }
  }

  const campo = (p: PreguntaDef) => (
    <div key={p.clave} className="frm-previa__pregunta">
      <CampoDePregunta p={p} idioma={idioma} valor={trabajo.respuestas[p.clave]} obligatoria={ev.preguntas[p.clave]?.obligatoria ?? false}
        disabled={!editable} urlImagen={doc => urls[idDeImagen(id, doc)] ?? urlDeImagen(doc)} onChange={c => responder(p.clave, c)}
        evidencias={{
          lista: evidenciasDe[p.clave] ?? [], subiendo: ocupado,
          onSubir: (fichero, tipo, o) => { void capturar(p.clave, fichero, tipo, fichero.name, !!o?.anotada) },
          onQuitar: editable ? evId => { void quitar(evId) } : undefined,
          urlDe: evId => urls[evId] ?? (evId.startsWith('local:') ? '' : urlDeEvidencia(evId)),
          onFirmar: () => setFirmaDe(p.clave), ubicacionPermitida: !!paquete.ubicacion_permitida,
        }} />
      {(ev.preguntas[p.clave]?.errores.length ?? 0) > 0 && editable && (
        <span className="frm-previa__fallo">{ev.preguntas[p.clave].errores.map(e => t(`frm.error_${e}`)).join(' · ')}</span>)}
    </div>)

  return (
    <ZonaDeBotones tamano="lg">
      <div className="u-stack-16">
        <Card tamano="compacto">
          <dl className="aud-datos">
            <dt>{t('aud.ambito')}</dt><dd>{paquete.ambito ? paquete.ambito.ruta.join(' › ') : '—'}</dd>
            <dt>{t('aud.fecha_prevista')}</dt><dd>{fmtDate(paquete.auditoria.fecha_prevista)}</dd>
            <dt>{t('aud.formulario')}</dt><dd>{paquete.plantilla ? `${textoEn(paquete.plantilla.nombres, idioma) || paquete.plantilla.clave} · v${paquete.version?.numero ?? '—'}` : '—'}</dd>
            <dt>{t('aud.sc_caduca')}</dt><dd>{fmtDate(paquete.caduca_en)}</dd>
            {trabajo.ambito_qr && (
              <><dt>{t('aud.qr_del_ambito')}</dt>
                <dd>{t(trabajo.ambito_qr.coincide ? 'aud.qr_leido_coincide' : 'aud.qr_leido_no_coincide', { fecha: fmtDate(trabajo.ambito_qr.leido_en) })}</dd></>)}
          </dl>
        </Card>
        {conflicto && (
          <Aviso tono="aviso" titulo={t('aud.sc_conflicto')}
            accion={<EnlaceBoton to="/auditorias?tab=sin_conexion" variant="secondary">{t('aud.sc_ver_pendientes')}</EnlaceBoton>}>
            {t('aud.sc_conflicto_ayuda')}</Aviso>)}
        {conError && (
          <Aviso tono="peligro" titulo={t('aud.sc_error_al_subir')}
            accion={<EnlaceBoton to="/auditorias?tab=sin_conexion" variant="secondary">{t('aud.sc_ver_pendientes')}</EnlaceBoton>}>
            {extractErr({ response: { data: { code: conError.error } } }, conError.error ?? '')}</Aviso>)}
        {!enLinea && <Aviso tono="info">{t('aud.sc_trabajando_sin_red')}</Aviso>}
        {editable && <Aviso tono="info">{t('aud.aviso_fotos_rgpd')}</Aviso>}
        {editable && paquete.ubicacion_permitida && <Aviso tono="info">{t('aud.sc_aviso_ubicacion')}</Aviso>}
        <div className="ds-grid-stats">
          <KpiCard icon={<Gauge />} label={t('frm.nota')} value={ev.nota === null ? '—' : `${ev.nota}`}
            danger={ev.semaforo === 'rojo'} warning={ev.semaforo === 'ambar'} accent={ev.semaforo === 'verde'} />
          <KpiCard icon={<ClipboardCheck />} label={t('frm.progreso')} value={`${ev.progreso.respondidas}/${ev.progreso.total}`} />
          <KpiCard icon={<AlertTriangle />} label={t('frm.errores')} value={ev.errores} warning={ev.errores > 0} />
          <KpiCard icon={<CheckCircle2 />} label={t('frm.semaforo')} value={ev.semaforo ? t(`frm.semaforo_${ev.semaforo}`) : '—'}
            sub={ev.critica_fallada ? t('frm.critica_fallada') : undefined} danger={ev.critica_fallada} />
        </div>
        <div className="frm-fila">
          {paquete.ambito?.qr_huella && (puedeEmpezar || editable) && (
            <Button variant="secondary" icon={<QrCode />} onClick={() => setLeyendoQr(true)}>
              {trabajo.ambito_qr ? t(trabajo.ambito_qr.coincide ? 'aud.qr_comprobado' : 'aud.qr_otra_vez') : t('aud.qr_leer')}</Button>)}
          {puedeEmpezar && <Button icon={<Play />} loading={ocupado} onClick={empezar}>{t('aud.empezar')}</Button>}
          {editable && !trabajo.firma_auditor && <Button variant="secondary" icon={<PenLine />} onClick={() => setFirmaDe('__auditor__')}>{t('aud.firma_auditor')}</Button>}
          {editable && <Button icon={<Send />} loading={ocupado} onClick={enviar}>{t('aud.enviar')}</Button>}
          {enLinea && ops.length > 0 && <Button variant="secondary" icon={<RefreshCw />} loading={sincronizando} onClick={sincronizar}>{t('aud.sc_sincronizar')}</Button>}
        </div>
        {trabajo.estado === 'enviada' && <Aviso tono="exito">{t(ops.length ? 'aud.sc_enviada_sin_red' : 'aud.sc_enviada')}</Aviso>}
        {puedeEmpezar && <Aviso tono="info">{t('aud.aun_no_empezada')}</Aviso>}
        {!puedeEmpezar && (
          <>
            <Segmentado aria-label={t('aud.sc_modo')} valor={modo} onChange={setModo} opciones={[
              { valor: 'una', etiqueta: t('aud.sc_una_por_pantalla') }, { valor: 'todas', etiqueta: t('aud.sc_todas') }]} />
            {visibles.length === 0 && <EmptyState compacto icon={<ClipboardCheck />} title={t('frm.previa_vacia')} />}
            {modo === 'una' && actual && (
              <Card>
                <div className="u-stack-12">
                  <div className="u-row-between">
                    <strong>{textoEn(actual.s.titulos, idioma) || actual.s.clave}</strong>
                    <StatusBadge kind="neutral" caps={false}>{t('aud.sc_pregunta_n', { n: Math.min(indice, visibles.length - 1) + 1, total: visibles.length })}</StatusBadge>
                  </div>
                  {campo(actual.p)}
                  <div className="u-row-between">
                    <Button variant="secondary" icon={<ArrowLeft />} disabled={indice <= 0} onClick={() => setIndice(i => Math.max(0, i - 1))}>{t('aud.sc_anterior')}</Button>
                    <Button variant="secondary" icon={<ArrowRight />} disabled={indice >= visibles.length - 1}
                      onClick={() => setIndice(i => Math.min(visibles.length - 1, i + 1))}>{t('aud.sc_siguiente')}</Button>
                  </div>
                </div>
              </Card>)}
            {modo === 'todas' && definicion.secciones.filter(s => ev.secciones[s.clave]?.visible).map(s => (
              <Card key={s.clave}>
                <div className="u-stack-12">
                  <strong>{textoEn(s.titulos, idioma) || s.clave}</strong>
                  {s.preguntas.filter(p => ev.preguntas[p.clave]?.visible).map(campo)}
                </div>
              </Card>))}
          </>)}
        {leyendoQr && <LectorQr onClose={() => setLeyendoQr(false)} onLeido={texto => { void tomarQr(texto) }} />}
        {firmaDe && (
          <Firma titulo={firmaDe === '__auditor__' ? t('aud.firma_auditor') : t('aud.firmar')} enviando={ocupado} onClose={() => setFirmaDe(null)}
            onFirmar={png => { if (firmaDe === '__auditor__') void firmarAuditor(png); else void capturar(firmaDe, png, 'adjunto', `${firmaDe}.png`) }} />)}
      </div>
    </ZonaDeBotones>
  )
}
