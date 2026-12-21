/**
 * Ejecutor de una auditoría para quien está FUERA de la empresa (docs/AUDITORIAS.md §14): el auditor externo por
 * enlace, el contacto del proveedor en su portal y el usuario del portal de clientes. Es la misma pantalla que dentro
 * (`CampoDePregunta`, `Firma`) con la misma evaluación (`lib/formularios/evaluar.ts`, gemela de la del servidor): no
 * hay una tercera lógica. Lo único que cambia es el CANAL (`CanalExterno`: rutas del enlace, del portal del proveedor
 * o del de clientes) y el traductor (operador es/en/zh o los 8 idiomas del portal).
 *
 * No enseña nada interno (ni hallazgos, ni personas de la empresa): solo el formulario, lo respondido, las evidencias
 * propias, la evaluación y lo que se puede hacer. Solo kit.
 *
 * F6 (docs/AUDITORIAS.md §15.5): también las imágenes del estándar, por la ruta de su canal (solo las que usa ESTA
 * auditoría) y como fichero (`URL.createObjectURL`): el enlace lleva su sesión en cabecera y el portal su sesión.
 *
 * En campo (PENDIENTE 37; docs/AUDITORIAS.md §17): SIN CONEXIÓN también fuera. Si no hay red (o ya hay algo esperando
 * en este dispositivo, para no desordenar), cada paso (empezar, respuestas, evidencias, firma, enviar) se guarda
 * CIFRADO en la copia local de esta persona de fuera (`almacenDeFuera`) y sube solo al volver la red por las rutas de
 * su canal (`clienteDeCanal` + la sincronización común); lo que ya no se pueda aplicar queda como copia en el servidor.
 * Cada foto se revisa antes (difuminar caras, marcar), el vídeo se comprime en el dispositivo y, si el ámbito tiene
 * QR, se puede leer con la cámara para comprobar el sitio.
 */
import { useMemo, useRef, useState, useEffect } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ClipboardCheck, CloudOff, Gauge, PenLine, Play, QrCode, RefreshCw, Send } from 'lucide-react'
import { Aviso, Button, Card, Cargando, EmptyState, KpiCard, StatusBadge } from '../ui'
import { useToast } from '../../context/ToastContext'
import { evaluar } from '../../lib/formularios/evaluar'
import type { Respuesta, Respuestas } from '../../lib/formularios/evaluar'
import type { CanalExterno, FichaExterna } from '../../services/api/auditoriasExternos'
import CampoDePregunta from '../formularios/CampoDePregunta'
import Firma from './Firma'
import LectorQr, { comprobarQr } from './LectorQr'
import type { LecturaQr } from './LectorQr'
import { textoEn } from './comun'
import { useOnlineStatus } from '../../hooks/useOnlineStatus'
import { almacenDeFuera } from '../../lib/auditorias/almacenSinConexion'
import type { AlmacenDeAuditorias, TrabajoLocal } from '../../lib/auditorias/almacenSinConexion'
import { esSinRed, sincronizarAuditorias } from '../../lib/auditorias/sincronizar'
import { clienteDeCanal, paqueteDeFuera } from '../../lib/auditorias/externoSinConexion'
import { comoFichero, idLocal, prepararEvidencia } from '../../lib/auditorias/fotos'

export type Traductor = (clave: string, params?: Record<string, string | number>) => string

interface Props {
  canal: CanalExterno
  auditoriaId: string
  /** Prefijo de la caché (por canal: enlace, proveedor o cliente). */
  clave: readonly unknown[]
  t: Traductor
  /** El texto de un error del servidor en el idioma de la pantalla. */
  mensajeDeError: (e: unknown) => string
  /** Idioma en el que se muestran los textos del formulario (si la versión lo trae). */
  idioma?: string
}

type Local = Record<string, Respuesta>
const RETARDO_MS = 800

function iniciales(ficha: FichaExterna): Local {
  const salida: Local = {}
  for (const [k, r] of Object.entries(ficha.respuestas ?? {})) {
    const x = (r ?? {}) as Respuesta
    salida[k] = { valor: x.valor, na: x.na, comentario: x.comentario ?? undefined }
  }
  return salida
}

export default function EjecutorExterno({ canal, auditoriaId, clave, t, mensajeDeError, idioma }: Props) {
  const qc = useQueryClient()
  const claveFicha = [...clave, 'ficha', auditoriaId]
  const { data: ficha, isLoading, isError } = useQuery({ queryKey: claveFicha, queryFn: () => canal.ficha(auditoriaId),
    retry: false })
  if (isLoading) return <Cargando />
  if (isError || !ficha) return <EmptyState icon={<ClipboardCheck />} title={t('aud.ext_no_disponible')} />
  return <Formulario key={`${ficha.id}:${ficha.estado}`} ficha={ficha} canal={canal} t={t} mensajeDeError={mensajeDeError}
    idioma={idioma && ficha.idiomas.includes(idioma) ? idioma : ficha.idioma} refrescar={() => qc.invalidateQueries({ queryKey: claveFicha })} />
}

interface PropsFormulario {
  ficha: FichaExterna; canal: CanalExterno; t: Traductor; mensajeDeError: (e: unknown) => string; idioma: string
  refrescar: () => void
}

/** Las imágenes del estándar de la definición, pedidas una vez por su canal y servidas como URL local del fichero. */
function useImagenesDelEstandar(canal: CanalExterno, auditoriaId: string, definicion: FichaExterna['definicion']) {
  const [urls, setUrls] = useState<Record<string, string>>({})
  // El canal puede ser un objeto nuevo en cada render (el del enlace): se lee de una ref para no repetir peticiones.
  const canalActual = useRef(canal)
  canalActual.current = canal
  const ids = useMemo(() => [...new Set((definicion?.secciones ?? []).flatMap(s => s.preguntas)
    .map(p => p.imagen_document_id).filter((x): x is string => typeof x === 'string' && !!x))].sort().join('|'), [definicion])
  useEffect(() => {
    let vivo = true
    const creadas: string[] = []
    Promise.all(ids.split('|').filter(Boolean).map(async doc => {
      try {
        const url = URL.createObjectURL(await canalActual.current.verImagen(auditoriaId, doc))
        creadas.push(url)
        return [doc, url] as const
      } catch {
        return null      // sin imagen (borrada o sin permiso): la pregunta se ve igual, sin ella
      }
    })).then(pares => { if (vivo) setUrls(Object.fromEntries(pares.filter((x): x is readonly [string, string] => !!x))) })
    return () => { vivo = false; creadas.forEach(u => URL.revokeObjectURL(u)) }
  }, [auditoriaId, ids])
  return urls
}

function Formulario({ ficha, canal, t, mensajeDeError, idioma, refrescar }: PropsFormulario) {
  const toast = useToast()
  const enLinea = useOnlineStatus()
  const definicion = useMemo(() => ficha.definicion ?? { secciones: [] }, [ficha.definicion])
  // PENDIENTE 37: copia local cifrada de esta persona de fuera (null si el navegador no puede: modo privado, sin TLS).
  const almacen: AlmacenDeAuditorias | null = useMemo(() => {
    if (!ficha.almacen) return null
    const a = almacenDeFuera(ficha.almacen)
    return a.disponible() ? a : null
  }, [ficha.almacen])
  const [estadoLocal, setEstadoLocal] = useState<string | null>(null)
  const [locales, setLocales] = useState<{ id: string; tipo: string; pregunta: string | null }[]>([])
  const [urlsLocales, setUrlsLocales] = useState<Record<string, string>>({})
  const [firmaLocal, setFirmaLocal] = useState(false)
  const [porSubir, setPorSubir] = useState(0)
  const [subiendoCola, setSubiendoCola] = useState(false)
  const [qr, setQr] = useState<LecturaQr | null>(null)
  const [leyendoQr, setLeyendoQr] = useState(false)
  const estado = estadoLocal ?? ficha.estado
  const editable = estado === 'enviada' ? false : (ficha.permisos.responder || estadoLocal === 'en_curso')
  const puedeEmpezar = ficha.permisos.empezar && !estadoLocal
  const [respuestas, setRespuestas] = useState<Local>(() => iniciales(ficha))
  const [pendientes, setPendientes] = useState<Set<string>>(new Set())
  const [firmaDe, setFirmaDe] = useState<string | null>(null)
  const temporizador = useRef<number | null>(null)
  const fallo = (e: unknown) => toast.error(mensajeDeError(e))
  const ahora = () => new Date().toISOString()

  const contar = async () => { if (almacen) setPorSubir((await almacen.operaciones(ficha.id)).length) }
  const subirCola = async () => {
    if (!almacen || (typeof navigator !== 'undefined' && navigator.onLine === false)) return
    setSubiendoCola(true)
    try {
      const r = await sincronizarAuditorias(clienteDeCanal(canal), almacen)
      if (r.enviadas) toast.success(t('aud.ext_subido', { n: r.enviadas }))
      if (r.depositadas) toast.warning(t('aud.ext_copia_guardada'), 10000)
      if (r.errores || r.conflictos) toast.error(t('aud.ext_error_al_subir'))
      if (!r.sin_red && (await almacen.operaciones(ficha.id)).length === 0) {
        setLocales([]); setEstadoLocal(null); setFirmaLocal(false)
        if (r.enviadas || r.depositadas) refrescar()
      }
    } catch { /* se reintenta al volver la red */ } finally {
      setSubiendoCola(false)
      await contar()
    }
  }
  // Al abrir (con red: sin red la página no se abre) lo que quedó en este dispositivo se recupera y se sube.
  useEffect(() => {
    if (!almacen) return undefined
    let vivo = true
    void (async () => {
      const tr = await almacen.leerTrabajo(ficha.id)
      const ops = await almacen.operaciones(ficha.id)
      if (!vivo) return
      if (tr && ops.length) {
        setEstadoLocal(tr.estado !== ficha.estado ? tr.estado : null)
        setLocales(tr.evidencias.filter(e => e.local))
        setFirmaLocal(tr.firma_auditor && !ficha.firma_auditor)
        setRespuestas(r => ({ ...r, ...tr.respuestas }))
      }
      setPorSubir(ops.length)
      if (ops.length) void subirCola()
    })()
    const alVolver = () => { void subirCola() }
    window.addEventListener('online', alVolver)
    return () => { vivo = false; window.removeEventListener('online', alVolver) }
  }, [almacen, ficha.id]) // eslint-disable-line react-hooks/exhaustive-deps -- la cola se sube al abrir la ficha o al volver la conexión; `subirCola` se rehace en cada render
  // URLs locales de las evidencias guardadas en el dispositivo (descifradas en memoria).
  useEffect(() => {
    if (!almacen) return undefined
    let vivo = true
    const creadas: string[] = []
    void (async () => {
      const salida: Record<string, string> = {}
      for (const e of locales) {
        const f = await almacen.leerFichero(e.id)
        if (f) { const u = URL.createObjectURL(f.blob); creadas.push(u); salida[e.id] = u }
      }
      if (vivo) setUrlsLocales(salida)
    })()
    return () => { vivo = false; creadas.forEach(u => URL.revokeObjectURL(u)) }
  }, [almacen, locales])

  /** Con red y sin nada esperando: por la red. Si no (o si se corta), a la copia local cifrada. */
  const conRespaldo = async (porRed: () => Promise<unknown>, enLocal: (tr: TrabajoLocal) => Promise<TrabajoLocal>): Promise<'red' | 'local'> => {
    const aLocal = async () => {
      if (!almacen) throw new Error('sin_almacen')
      if (!(await almacen.leerPaquete(ficha.id))) await almacen.guardarPaquete(paqueteDeFuera(ficha))
      const tr = await almacen.leerTrabajo(ficha.id)
      if (tr) await almacen.guardarTrabajo(ficha.id, await enLocal(tr))
      await contar()
      return 'local' as const
    }
    if (almacen && (porSubir > 0 || (typeof navigator !== 'undefined' && navigator.onLine === false))) return aLocal()
    try {
      await porRed()
      return 'red'
    } catch (e) {
      if (almacen && esSinRed(e)) return aLocal()
      throw e
    }
  }
  const conQr = (d: Record<string, unknown>) => (qr ? { ...d, ambito_qr: { codigo: qr.codigo, leido_en: qr.leido_en } } : d)

  const evidenciasDe = useMemo(() => {
    const m: Record<string, { id: string; tipo: string }[]> = {}
    for (const e of [...(ficha.evidencias ?? []), ...locales]) if (e.pregunta) (m[e.pregunta] ??= []).push({ id: e.id, tipo: e.tipo })
    return m
  }, [ficha.evidencias, locales])
  const conEvidencias: Respuestas = useMemo(() => {
    const r: Respuestas = {}
    for (const k of new Set([...Object.keys(respuestas), ...Object.keys(evidenciasDe)])) {
      r[k] = { ...(respuestas[k] ?? {}), evidencias: evidenciasDe[k]?.length ?? 0 }
    }
    return r
  }, [respuestas, evidenciasDe])
  const ev = useMemo(() => evaluar(definicion, conEvidencias, ficha.opciones ?? {}), [definicion, conEvidencias, ficha.opciones])
  const imagenes = useImagenesDelEstandar(canal, ficha.id, definicion)
  const firmado = ficha.firma_auditor || firmaLocal

  const empezar = useMutation({
    mutationFn: () => conRespaldo(() => canal.empezar(ficha.id, conQr({ idioma })), async tr => {
      await almacen?.encolar(ficha.id, 'empezar', conQr({ idioma, capturado_en: ahora() }))
      setEstadoLocal('en_curso')
      return { ...tr, estado: 'en_curso' }
    }),
    onSuccess: r => { if (r === 'red') refrescar() }, onError: fallo,
  })
  const guardar = useMutation({
    mutationFn: (claves: string[]) => {
      const items = claves.map(k => ({
        pregunta: k, valor: respuestas[k]?.valor ?? null, na: respuestas[k]?.na === true,
        comentario: respuestas[k]?.comentario ?? null, respondida_en: ahora(),
        clave_idempotencia: `${ficha.id.slice(0, 8)}:${k}:${Date.now().toString(36)}:${Math.random().toString(36).slice(2, 8)}`,
      }))
      return conRespaldo(() => canal.responder(ficha.id, items), async tr => {
        await almacen?.encolar(ficha.id, 'respuestas', { capturado_en: ahora(), items })
        const sig = { ...tr.respuestas }
        for (const k of claves) sig[k] = { ...(respuestas[k] ?? {}) }
        return { ...tr, respuestas: sig }
      })
    },
    onSuccess: (_r, claves) => setPendientes(p => { const sig = new Set(p); claves.forEach(k => sig.delete(k)); return sig }),
    onError: fallo,
  })
  useEffect(() => () => { if (temporizador.current) window.clearTimeout(temporizador.current) }, [])
  useEffect(() => {
    if (!editable || pendientes.size === 0 || guardar.isPending) return
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => guardar.mutate(Array.from(pendientes)), RETARDO_MS)
  }, [pendientes, editable]) // eslint-disable-line react-hooks/exhaustive-deps -- guardado diferido: solo al cambiar lo pendiente; `guardar` (mutación) cambia en cada render

  const responder = (k: string, cambio: Partial<Respuesta>) => {
    if (!editable) return
    setRespuestas(x => ({ ...x, [k]: { ...(x[k] ?? {}), ...cambio } }))
    setPendientes(p => new Set(p).add(k))
  }
  const anotarValor = (pregunta: string, id: string) => {
    const p = definicion.secciones.flatMap(s => s.preguntas).find(x => x.clave === pregunta)
    if (p && (p.tipo === 'foto' || p.tipo === 'adjunto' || p.tipo === 'firma')) {
      const previas = Array.isArray(respuestas[pregunta]?.valor) ? (respuestas[pregunta]?.valor as string[]) : []
      responder(pregunta, { valor: [...previas, id] })
    }
  }
  const subir = useMutation({
    mutationFn: async ({ pregunta, fichero, tipo, anotada }: { pregunta: string; fichero: File | Blob; tipo: 'foto' | 'video' | 'adjunto'; anotada?: boolean }) => {
      const listo = comoFichero(await prepararEvidencia(fichero, tipo, ficha.politica), fichero, pregunta)
      if (tipo === 'video' && ficha.politica.video_max_kb && listo.size > ficha.politica.video_max_kb * 1024) {
        throw new Error(t('aud.video_grande', { kb: ficha.politica.video_max_kb }))
      }
      let delServidor = ''
      const donde = await conRespaldo(async () => {
        const e = await canal.subirEvidencia(ficha.id, listo, { tipo, pregunta, anotada })
        delServidor = String((e as { id?: string }).id ?? '')
      }, async tr => {
        const local = idLocal()
        await almacen?.encolar(ficha.id, 'evidencia', { local_id: local, tipo, pregunta, tomada_en: ahora(), capturado_en: ahora(), anotada: !!anotada },
          { local_id: local, blob: listo, nombre: listo.name })
        delServidor = local
        setLocales(x => [...x, { id: local, tipo, pregunta }])
        return { ...tr, evidencias: [...tr.evidencias, { id: local, tipo, pregunta, local: true }] }
      })
      return { donde, id: delServidor }
    },
    onSuccess: ({ donde, id }, { pregunta }) => {
      if (id) anotarValor(pregunta, id)
      setFirmaDe(null)
      if (donde === 'red') refrescar()
    },
    onError: e => toast.error(e instanceof Error && !('response' in e) ? e.message : mensajeDeError(e)),
  })
  const quitar = useMutation({
    mutationFn: async (id: string) => {
      if (id.startsWith('local:') && almacen) {
        const op = (await almacen.operaciones(ficha.id)).find(o => o.local_id === id)
        if (op) await almacen.quitarOperacion(op.id)
        await almacen.quitarFichero(id)
        setLocales(x => x.filter(e => e.id !== id))
        await contar()
        return 'local'
      }
      await canal.borrarEvidencia(ficha.id, id)
      return 'red'
    },
    onSuccess: r => { if (r === 'red') refrescar() }, onError: fallo,
  })
  const abrir = (id: string) => {
    if (urlsLocales[id]) { window.open(urlsLocales[id], '_blank', 'noopener'); return }
    canal.verEvidencia(ficha.id, id)
      .then(b => { const url = URL.createObjectURL(b); window.open(url, '_blank', 'noopener'); window.setTimeout(() => URL.revokeObjectURL(url), 60_000) })
      .catch(fallo)
  }
  const firmar = useMutation({
    mutationFn: (png: Blob) => conRespaldo(() => canal.firmar(ficha.id, png), async tr => {
      const local = idLocal()
      await almacen?.encolar(ficha.id, 'firma', { local_id: local, tomada_en: ahora(), capturado_en: ahora() },
        { local_id: local, blob: png, nombre: 'firma.png' })
      setFirmaLocal(true)
      return { ...tr, firma_auditor: true }
    }),
    onSuccess: r => { setFirmaDe(null); if (r === 'red') refrescar() }, onError: fallo,
  })
  const enviar = useMutation({
    mutationFn: async () => {
      if (pendientes.size) await guardar.mutateAsync(Array.from(pendientes))
      return conRespaldo(() => canal.enviar(ficha.id, conQr({})), async tr => {
        await almacen?.encolar(ficha.id, 'enviar', conQr({ capturado_en: ahora() }))
        setEstadoLocal('enviada')
        return { ...tr, estado: 'enviada' }
      })
    },
    onSuccess: r => { toast.success(t(r === 'red' ? 'aud.ext_enviada' : 'aud.ext_enviada_sin_red')); if (r === 'red') refrescar() },
    onError: fallo,
  })
  const tomarQr = async (texto: string) => {
    setLeyendoQr(false)
    const r = await comprobarQr(texto, ficha.ambito?.qr_huella)
    setQr(r)
    if (r.coincide) toast.success(t('aud.qr_coincide')); else toast.warning(t('aud.qr_no_coincide'), 8000)
  }

  const secciones = definicion.secciones.filter(s => ev.secciones[s.clave]?.visible)
  return (
    <div className="u-stack-16">
      <div className="u-row-between">
        <div>
          <strong>{ficha.codigo}{ficha.titulo ? ` · ${ficha.titulo}` : ''}</strong>
          <p className="frm-apagado">{textoEn(ficha.tipo_nombres, idioma)}</p>
        </div>
        <span className="frm-fila">
          {porSubir > 0 && <StatusBadge kind="info" caps={false}>{t('aud.ext_por_subir', { n: porSubir })}</StatusBadge>}
          <StatusBadge kind="neutral" caps={false}>{t(`aud.estado_${estado}`)}</StatusBadge>
        </span>
      </div>
      {!enLinea && (
        <Aviso tono={almacen ? 'info' : 'aviso'} titulo={t('aud.ext_sin_red_titulo')}>
          <CloudOff size={14} aria-hidden="true" /> {t(almacen ? 'aud.ext_sin_red' : 'aud.ext_sin_almacen')}</Aviso>)}
      {enLinea && porSubir > 0 && (
        <div className="frm-fila">
          <Button variant="secondary" icon={<RefreshCw />} loading={subiendoCola} onClick={() => { void subirCola() }}>{t('aud.ext_subir_ahora')}</Button>
        </div>)}
      <div className="ds-grid-stats">
        <KpiCard icon={<Gauge />} label={t('frm.nota')} value={ev.nota === null ? '—' : `${ev.nota}`}
          danger={ev.semaforo === 'rojo'} warning={ev.semaforo === 'ambar'} accent={ev.semaforo === 'verde'} />
        <KpiCard icon={<ClipboardCheck />} label={t('frm.progreso')} value={`${ev.progreso.respondidas}/${ev.progreso.total}`} />
        <KpiCard icon={<AlertTriangle />} label={t('frm.errores')} value={ev.errores} warning={ev.errores > 0} />
        <KpiCard icon={<CheckCircle2 />} label={t('frm.semaforo')} value={ev.semaforo ? t(`frm.semaforo_${ev.semaforo}`) : '—'}
          sub={ev.critica_fallada ? t('frm.critica_fallada') : undefined} danger={ev.critica_fallada} />
      </div>
      {ficha.ambito?.qr_huella && (puedeEmpezar || editable) && (
        <div className="frm-fila">
          <Button variant="secondary" icon={<QrCode />} onClick={() => setLeyendoQr(true)}>
            {qr ? t(qr.coincide ? 'aud.qr_comprobado' : 'aud.qr_otra_vez') : t('aud.qr_leer')}</Button>
        </div>)}
      {puedeEmpezar && (
        <Aviso tono="info" titulo={t('aud.ext_empezar_titulo')}>
          <p>{t('aud.ext_empezar_ayuda')}</p>
          <Button icon={<Play />} loading={empezar.isPending} onClick={() => empezar.mutate()}>{t('aud.ext_empezar')}</Button>
        </Aviso>)}
      {!puedeEmpezar && !editable && estado !== 'en_curso' && (
        <Aviso tono="info">{t(estado === 'planificada' || estado === 'asignada' ? 'aud.ext_solo_lectura' : 'aud.ext_ya_enviada')}</Aviso>)}
      {editable && <Aviso tono="info">{t('aud.aviso_fotos_rgpd')}</Aviso>}
      {editable && (
        <div className="frm-fila">
          <StatusBadge kind={pendientes.size || guardar.isPending ? 'warning' : 'success'} dot caps={false}>
            {guardar.isPending ? t('aud.guardando') : pendientes.size ? t('aud.sin_guardar', { n: pendientes.size }) : t('aud.guardado')}
          </StatusBadge>
        </div>)}
      {secciones.length === 0 && <EmptyState compacto icon={<ClipboardCheck />} title={t('frm.previa_vacia')} />}
      {secciones.map(s => {
        const estadoSeccion = ev.secciones[s.clave]
        return (
          <Card key={s.clave}>
            <div className="u-row-between">
              <strong>{textoEn(s.titulos, idioma) || s.clave}</strong>
              {estadoSeccion?.nota !== null && estadoSeccion?.nota !== undefined && (
                <StatusBadge kind="neutral" caps={false}>{t('frm.nota_seccion', { nota: estadoSeccion.nota })}</StatusBadge>)}
            </div>
            {s.descripciones && <p className="frm-apagado">{textoEn(s.descripciones, idioma)}</p>}
            {s.preguntas.filter(p => ev.preguntas[p.clave]?.visible).map(p => (
              <div key={p.clave} className="frm-previa__pregunta">
                <CampoDePregunta p={p} idioma={idioma} valor={respuestas[p.clave]} obligatoria={ev.preguntas[p.clave].obligatoria}
                  disabled={!editable} traducir={t} onChange={c => responder(p.clave, c)}
                  urlImagen={typeof p.imagen_document_id === 'string' && imagenes[p.imagen_document_id]
                    ? doc => imagenes[doc] : undefined}
                  evidencias={{
                    lista: evidenciasDe[p.clave] ?? [], subiendo: subir.isPending && subir.variables?.pregunta === p.clave,
                    onSubir: (fichero, tipo, o) => subir.mutate({ pregunta: p.clave, fichero, tipo, anotada: o?.anotada }),
                    onQuitar: editable ? id => quitar.mutate(id) : undefined, urlDe: () => '#', onAbrir: abrir,
                    onFirmar: () => setFirmaDe(p.clave), ubicacionPermitida: ficha.ubicacion_permitida,
                  }} />
                {ev.preguntas[p.clave].errores.length > 0 && editable && (
                  <span className="frm-previa__fallo">{ev.preguntas[p.clave].errores.map(e => t(`frm.error_${e}`)).join(' · ')}</span>)}
              </div>))}
          </Card>
        )
      })}
      {editable && (
        <Card>
          <div className="frm-fila">
            <Button variant="secondary" icon={<PenLine />} onClick={() => setFirmaDe('__auditor__')}>
              {firmado ? t('aud.ext_firmada') : t('aud.ext_firma_auditor')}</Button>
            <Button icon={<Send />} loading={enviar.isPending}
              disabled={ev.errores > 0 || (ficha.politica.firma_exigida && !firmado)}
              onClick={() => enviar.mutate()}>{t('aud.ext_enviar')}</Button>
          </div>
          {ev.errores > 0 && <p className="frm-apagado">{t('aud.ext_completa_antes')}</p>}
        </Card>)}
      {leyendoQr && <LectorQr traducir={t} onClose={() => setLeyendoQr(false)} onLeido={texto => { void tomarQr(texto) }} />}
      {firmaDe && (
        <Firma titulo={t('aud.firmar')} traducir={t} enviando={subir.isPending || firmar.isPending} onClose={() => setFirmaDe(null)}
          onFirmar={png => (firmaDe === '__auditor__' ? firmar.mutate(png)
            : subir.mutate({ pregunta: firmaDe, fichero: png, tipo: 'adjunto' }))} />)}
    </div>
  )
}
