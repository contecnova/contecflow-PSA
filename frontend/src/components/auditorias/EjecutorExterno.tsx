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
 */
import { useMemo, useRef, useState, useEffect } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ClipboardCheck, Gauge, PenLine, Play, Send } from 'lucide-react'
import { Aviso, Button, Card, Cargando, EmptyState, KpiCard, StatusBadge } from '../ui'
import { useToast } from '../../context/ToastContext'
import { evaluar } from '../../lib/formularios/evaluar'
import type { Respuesta, Respuestas } from '../../lib/formularios/evaluar'
import type { CanalExterno, FichaExterna } from '../../services/api/auditoriasExternos'
import CampoDePregunta from '../formularios/CampoDePregunta'
import Firma from './Firma'
import { textoEn } from './comun'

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
  const definicion = useMemo(() => ficha.definicion ?? { secciones: [] }, [ficha.definicion])
  const editable = ficha.permisos.responder
  const [respuestas, setRespuestas] = useState<Local>(() => iniciales(ficha))
  const [pendientes, setPendientes] = useState<Set<string>>(new Set())
  const [firmaDe, setFirmaDe] = useState<string | null>(null)
  const temporizador = useRef<number | null>(null)
  const fallo = (e: unknown) => toast.error(mensajeDeError(e))

  const evidenciasDe = useMemo(() => {
    const m: Record<string, { id: string; tipo: string }[]> = {}
    for (const e of ficha.evidencias ?? []) if (e.pregunta) (m[e.pregunta] ??= []).push({ id: e.id, tipo: e.tipo })
    return m
  }, [ficha.evidencias])
  const conEvidencias: Respuestas = useMemo(() => {
    const r: Respuestas = {}
    for (const k of new Set([...Object.keys(respuestas), ...Object.keys(evidenciasDe)])) {
      r[k] = { ...(respuestas[k] ?? {}), evidencias: evidenciasDe[k]?.length ?? 0 }
    }
    return r
  }, [respuestas, evidenciasDe])
  const ev = useMemo(() => evaluar(definicion, conEvidencias, ficha.opciones ?? {}), [definicion, conEvidencias, ficha.opciones])
  const imagenes = useImagenesDelEstandar(canal, ficha.id, definicion)

  const empezar = useMutation({ mutationFn: () => canal.empezar(ficha.id, { idioma }), onSuccess: refrescar, onError: fallo })
  const guardar = useMutation({
    mutationFn: (claves: string[]) => canal.responder(ficha.id, claves.map(k => ({
      pregunta: k, valor: respuestas[k]?.valor ?? null, na: respuestas[k]?.na === true,
      comentario: respuestas[k]?.comentario ?? null, respondida_en: new Date().toISOString(),
      clave_idempotencia: `${ficha.id.slice(0, 8)}:${k}:${Date.now().toString(36)}:${Math.random().toString(36).slice(2, 8)}`,
    }))),
    onSuccess: (_r, claves) => setPendientes(p => { const sig = new Set(p); claves.forEach(k => sig.delete(k)); return sig }),
    onError: fallo,
  })
  useEffect(() => () => { if (temporizador.current) window.clearTimeout(temporizador.current) }, [])
  useEffect(() => {
    if (!editable || pendientes.size === 0 || guardar.isPending) return
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => guardar.mutate(Array.from(pendientes)), RETARDO_MS)
  }, [pendientes, editable]) // eslint-disable-line react-hooks/exhaustive-deps

  const responder = (k: string, cambio: Partial<Respuesta>) => {
    if (!editable) return
    setRespuestas(x => ({ ...x, [k]: { ...(x[k] ?? {}), ...cambio } }))
    setPendientes(p => new Set(p).add(k))
  }
  const subir = useMutation({
    mutationFn: ({ pregunta, fichero, tipo }: { pregunta: string; fichero: File | Blob; tipo: 'foto' | 'video' | 'adjunto' }) =>
      canal.subirEvidencia(ficha.id, fichero instanceof File ? fichero : new File([fichero], `${pregunta}.png`, { type: 'image/png' }),
        { tipo, pregunta }),
    onSuccess: (e, { pregunta }) => {
      const p = definicion.secciones.flatMap(s => s.preguntas).find(x => x.clave === pregunta)
      if (p && (p.tipo === 'foto' || p.tipo === 'adjunto' || p.tipo === 'firma')) {
        const previas = Array.isArray(respuestas[pregunta]?.valor) ? (respuestas[pregunta]?.valor as string[]) : []
        responder(pregunta, { valor: [...previas, String((e as { id?: string }).id ?? '')] })
      }
      setFirmaDe(null)
      refrescar()
    },
    onError: fallo,
  })
  const quitar = useMutation({ mutationFn: (id: string) => canal.borrarEvidencia(ficha.id, id), onSuccess: refrescar, onError: fallo })
  const abrir = (id: string) => canal.verEvidencia(ficha.id, id)
    .then(b => { const url = URL.createObjectURL(b); window.open(url, '_blank', 'noopener'); window.setTimeout(() => URL.revokeObjectURL(url), 60_000) })
    .catch(fallo)
  const firmar = useMutation({ mutationFn: (png: Blob) => canal.firmar(ficha.id, png),
    onSuccess: () => { setFirmaDe(null); refrescar() }, onError: fallo })
  const enviar = useMutation({
    mutationFn: async () => {
      if (pendientes.size) await guardar.mutateAsync(Array.from(pendientes))
      return canal.enviar(ficha.id)
    },
    onSuccess: () => { toast.success(t('aud.ext_enviada')); refrescar() }, onError: fallo,
  })

  const secciones = definicion.secciones.filter(s => ev.secciones[s.clave]?.visible)
  return (
    <div className="u-stack-16">
      <div className="u-row-between">
        <div>
          <strong>{ficha.codigo}{ficha.titulo ? ` · ${ficha.titulo}` : ''}</strong>
          <p className="frm-apagado">{textoEn(ficha.tipo_nombres, idioma)}</p>
        </div>
        <StatusBadge kind="neutral" caps={false}>{t(`aud.estado_${ficha.estado}`)}</StatusBadge>
      </div>
      <div className="ds-grid-stats">
        <KpiCard icon={<Gauge />} label={t('frm.nota')} value={ev.nota === null ? '—' : `${ev.nota}`}
          danger={ev.semaforo === 'rojo'} warning={ev.semaforo === 'ambar'} accent={ev.semaforo === 'verde'} />
        <KpiCard icon={<ClipboardCheck />} label={t('frm.progreso')} value={`${ev.progreso.respondidas}/${ev.progreso.total}`} />
        <KpiCard icon={<AlertTriangle />} label={t('frm.errores')} value={ev.errores} warning={ev.errores > 0} />
        <KpiCard icon={<CheckCircle2 />} label={t('frm.semaforo')} value={ev.semaforo ? t(`frm.semaforo_${ev.semaforo}`) : '—'}
          sub={ev.critica_fallada ? t('frm.critica_fallada') : undefined} danger={ev.critica_fallada} />
      </div>
      {ficha.permisos.empezar && (
        <Aviso tono="info" titulo={t('aud.ext_empezar_titulo')}>
          <p>{t('aud.ext_empezar_ayuda')}</p>
          <Button icon={<Play />} loading={empezar.isPending} onClick={() => empezar.mutate()}>{t('aud.ext_empezar')}</Button>
        </Aviso>)}
      {!ficha.permisos.empezar && !editable && ficha.estado !== 'en_curso' && (
        <Aviso tono="info">{t(ficha.estado === 'planificada' || ficha.estado === 'asignada' ? 'aud.ext_solo_lectura' : 'aud.ext_ya_enviada')}</Aviso>)}
      {editable && <Aviso tono="info">{t('aud.aviso_fotos_rgpd')}</Aviso>}
      {editable && (
        <div className="frm-fila">
          <StatusBadge kind={pendientes.size || guardar.isPending ? 'warning' : 'success'} dot caps={false}>
            {guardar.isPending ? t('aud.guardando') : pendientes.size ? t('aud.sin_guardar', { n: pendientes.size }) : t('aud.guardado')}
          </StatusBadge>
        </div>)}
      {secciones.length === 0 && <EmptyState compacto icon={<ClipboardCheck />} title={t('frm.previa_vacia')} />}
      {secciones.map(s => {
        const estado = ev.secciones[s.clave]
        return (
          <Card key={s.clave}>
            <div className="u-row-between">
              <strong>{textoEn(s.titulos, idioma) || s.clave}</strong>
              {estado?.nota !== null && estado?.nota !== undefined && (
                <StatusBadge kind="neutral" caps={false}>{t('frm.nota_seccion', { nota: estado.nota })}</StatusBadge>)}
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
                    onSubir: (fichero, tipo) => subir.mutate({ pregunta: p.clave, fichero, tipo }),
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
              {ficha.firma_auditor ? t('aud.ext_firmada') : t('aud.ext_firma_auditor')}</Button>
            <Button icon={<Send />} loading={enviar.isPending}
              disabled={ev.errores > 0 || (ficha.politica.firma_exigida && !ficha.firma_auditor)}
              onClick={() => enviar.mutate()}>{t('aud.ext_enviar')}</Button>
          </div>
          {ev.errores > 0 && <p className="frm-apagado">{t('aud.ext_completa_antes')}</p>}
        </Card>)}
      {firmaDe && (
        <Firma titulo={t('aud.firmar')} traducir={t} enviando={subir.isPending || firmar.isPending} onClose={() => setFirmaDe(null)}
          onFirmar={png => (firmaDe === '__auditor__' ? firmar.mutate(png)
            : subir.mutate({ pregunta: firmaDe, fichero: png, tipo: 'adjunto' }))} />)}
    </div>
  )
}
