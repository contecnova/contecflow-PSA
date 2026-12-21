/**
 * Ejecutor de una auditoría en la web (docs/AUDITORIAS.md §11.2). Se rellena con las mismas piezas que la vista
 * previa del constructor (`CampoDePregunta`) y se evalúa al momento con `lib/formularios/evaluar.ts`, la gemela de
 * la evaluación del servidor (no hay una tercera lógica): nota por sección y total, semáforo con los umbrales del
 * tipo, obligatorias, evidencias y hallazgos propuestos. Cada cambio se guarda en lotes con clave de idempotencia
 * (`PUT /auditorias/{id}/respuestas`) y el servidor vuelve a evaluar; si no coincide, se avisa.
 *
 * Evidencias de verdad (fotos con la cámara del móvil, vídeo corto, adjuntos) en Documentos; firma en pantalla.
 * Tras enviar, solo quien la hizo cambia una respuesta y con motivo (queda en la auditoría encadenada).
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ClipboardCheck, Gauge, Save } from 'lucide-react'
import { Aviso, Button, Card, EmptyState, KpiCard, StatusBadge } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, idiomaActivo } from '../../utils/helpers'
import { evaluar } from '../../lib/formularios/evaluar'
import type { Respuesta, Respuestas } from '../../lib/formularios/evaluar'
import { CLAVES_AUD, audApi, urlDeEvidencia, urlDeImagen } from '../../services/api/auditorias'
import type { FichaAud } from '../../services/api/auditorias'
import CampoDePregunta from '../formularios/CampoDePregunta'
import Firma from './Firma'
import RespuestasConIa from '../formularios/RespuestasConIa'
import { useIaDeAuditorias } from './PropuestasIa'
import { iaRespuestasApi } from '../../services/api/formulariosIa'
import type { DecisionIa } from '../../services/api/formulariosIa'
import { comoFichero, prepararEvidencia } from '../../lib/auditorias/fotos'
import { textoEn } from './comun'

interface Props {
  ficha: FichaAud
  /** En curso y la tiene bloqueada esta persona. */
  editable: boolean
  /** Enviada o en revisión y es quien la hizo: cambios con motivo. */
  trasEnvio: boolean
}

type Local = Record<string, Respuesta>
const RETARDO_MS = 800

function iniciales(ficha: FichaAud): Local {
  const salida: Local = {}
  for (const [k, r] of Object.entries(ficha.respuestas ?? {})) {
    salida[k] = { valor: r.valor, na: r.na, comentario: r.comentario ?? undefined }
  }
  return salida
}

export default function Ejecutor({ ficha, editable, trasEnvio }: Props) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { pedirTexto } = useConfirm()
  const idioma = ficha.idioma || idiomaActivo()   // PENDIENTE 64: sin idioma propio, el de la interfaz
  const definicion = useMemo(() => ficha.definicion ?? { secciones: [] }, [ficha.definicion])
  const [respuestas, setRespuestas] = useState<Local>(() => iniciales(ficha))
  const [pendientes, setPendientes] = useState<Set<string>>(new Set())
  const [firmaDe, setFirmaDe] = useState<string | null>(null)
  const temporizador = useRef<number | null>(null)
  // PENDIENTE 49: preguntas tomadas de la propuesta de la IA aún sin guardar (van con su token en el lote).
  const iaTomadas = useRef<DecisionIa | null>(null)
  const iaActivada = useIaDeAuditorias()
  const puedeEscribir = editable || trasEnvio

  // Evidencias por pregunta (las cuenta la evaluación, como en el servidor).
  const evidenciasDe = useMemo(() => {
    const m: Record<string, { id: string; tipo: string }[]> = {}
    for (const e of ficha.evidencias ?? []) {
      if (e.pregunta && e.tipo !== 'firma') (m[e.pregunta] ??= []).push({ id: e.id, tipo: e.tipo })
    }
    return m
  }, [ficha.evidencias])
  const opciones = useMemo(() => ({
    ...(ficha.tipo_def ? { umbral_verde: ficha.tipo_def.umbral_verde, umbral_ambar: ficha.tipo_def.umbral_ambar } : {}),
    ...(ficha.nivel_lpa ? { nivel_lpa: ficha.nivel_lpa } : {}),
  }), [ficha.tipo_def, ficha.nivel_lpa])
  const conEvidencias: Respuestas = useMemo(() => {
    const r: Respuestas = {}
    const claves = new Set([...Object.keys(respuestas), ...Object.keys(evidenciasDe)])
    for (const k of claves) r[k] = { ...(respuestas[k] ?? {}), evidencias: evidenciasDe[k]?.length ?? 0 }
    return r
  }, [respuestas, evidenciasDe])
  const ev = useMemo(() => evaluar(definicion, conEvidencias, opciones), [definicion, conEvidencias, opciones])

  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_AUD.ficha(ficha.id) })
  const guardar = useMutation({
    mutationFn: async ({ claves, motivo }: { claves: string[]; motivo?: string }) => {
      // Lo que el navegador espera con exactamente lo que se manda (para comparar con el servidor).
      const esperada = evaluar(definicion, conEvidencias, opciones)
      const deIa = iaTomadas.current ? claves.filter(k => iaTomadas.current?.preguntas.includes(k)) : []
      const ia = iaTomadas.current && deIa.length ? { token: iaTomadas.current.token, preguntas: deIa } : undefined
      const r = await audApi.responder(ficha.id, claves.map(k => ({
        pregunta: k, valor: respuestas[k]?.valor ?? null, na: respuestas[k]?.na === true,
        comentario: respuestas[k]?.comentario ?? null, respondida_en: new Date().toISOString(),
        clave_idempotencia: `${ficha.id.slice(0, 8)}:${k}:${Date.now().toString(36)}:${Math.random().toString(36).slice(2, 8)}`,
      })), motivo, ia)
      return { ...r, esperada }
    },
    onSuccess: (r, { claves }) => {
      setPendientes(p => { const sig = new Set(p); claves.forEach(k => sig.delete(k)); return sig })
      if (iaTomadas.current) {
        iaTomadas.current = { ...iaTomadas.current, preguntas: iaTomadas.current.preguntas.filter(k => !claves.includes(k)) }
      }
      // El servidor evalúa lo guardado con la gemela de Python: si da otra cosa, se avisa (paridad).
      if (r.evaluacion.nota !== r.esperada.nota || r.evaluacion.semaforo !== r.esperada.semaforo) {
        toast.error(t('aud.evaluacion_no_coincide'))
      }
      if (trasEnvio) refrescar()
    },
    onError: e => toast.error(extractErr(e)),
  })
  useEffect(() => () => { if (temporizador.current) window.clearTimeout(temporizador.current) }, [])
  useEffect(() => {
    if (!editable || pendientes.size === 0 || guardar.isPending) return
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => guardar.mutate({ claves: Array.from(pendientes) }), RETARDO_MS)
  }, [pendientes, editable]) // eslint-disable-line react-hooks/exhaustive-deps -- guardado diferido: solo al cambiar lo pendiente; `guardar` (mutación) cambia en cada render

  const responder = (clave: string, cambio: Partial<Respuesta>) => {
    if (!puedeEscribir) return
    setRespuestas(x => ({ ...x, [clave]: { ...(x[clave] ?? {}), ...cambio } }))
    setPendientes(p => new Set(p).add(clave))
  }
  const guardarTrasEnvio = async () => {
    const motivo = await pedirTexto({ title: t('aud.cambio_tras_envio'), message: t('aud.cambio_tras_envio_ayuda'),
      label: t('aud.motivo'), multiline: true, required: true })
    if (motivo) guardar.mutate({ claves: Array.from(pendientes), motivo })
  }

  const subir = useMutation({
    mutationFn: async ({ pregunta, fichero, tipo, anotada }: { pregunta: string; fichero: File | Blob; tipo: 'foto' | 'video' | 'adjunto'; anotada?: boolean }) => {
      // PENDIENTE 37: la foto sin EXIF y en su tope; el vídeo comprimido en el navegador (topes de la empresa).
      const listo = await prepararEvidencia(fichero, tipo, ficha.politica_evidencias ?? {})
      return audApi.subirEvidencia(ficha.id, comoFichero(listo, fichero, pregunta), { tipo, pregunta, anotada })
    },
    onSuccess: (e, { pregunta }) => {
      // En las preguntas de foto, adjunto o firma el valor es la lista de sus evidencias.
      const p = definicion.secciones.flatMap(s => s.preguntas).find(x => x.clave === pregunta)
      if (p && (p.tipo === 'foto' || p.tipo === 'adjunto' || p.tipo === 'firma')) {
        const previas = Array.isArray(respuestas[pregunta]?.valor) ? (respuestas[pregunta]?.valor as string[]) : []
        responder(pregunta, { valor: [...previas, e.id] })
      }
      setFirmaDe(null)
      refrescar()
    },
    onError: e => toast.error(extractErr(e)),
  })
  const quitar = useMutation({
    mutationFn: (id: string) => audApi.borrarEvidencia(id),
    onSuccess: (_r, id) => {
      for (const [k, r] of Object.entries(respuestas)) {
        if (Array.isArray(r.valor) && (r.valor as string[]).includes(id)) {
          const resto = (r.valor as string[]).filter(x => x !== id)
          responder(k, { valor: resto.length ? resto : null })
        }
      }
      refrescar()
    },
    onError: e => toast.error(extractErr(e)),
  })

  const secciones = definicion.secciones.filter(s => ev.secciones[s.clave]?.visible)
  return (
    <div className="u-stack-16">
      <div className="ds-grid-stats">
        <KpiCard icon={<Gauge />} label={t('frm.nota')} value={ev.nota === null ? '—' : `${ev.nota}`}
          danger={ev.semaforo === 'rojo'} warning={ev.semaforo === 'ambar'} accent={ev.semaforo === 'verde'} />
        <KpiCard icon={<ClipboardCheck />} label={t('frm.progreso')} value={`${ev.progreso.respondidas}/${ev.progreso.total}`} />
        <KpiCard icon={<AlertTriangle />} label={t('frm.errores')} value={ev.errores} warning={ev.errores > 0} />
        <KpiCard icon={<CheckCircle2 />} label={t('frm.semaforo')} value={ev.semaforo ? t(`frm.semaforo_${ev.semaforo}`) : '—'}
          sub={ev.critica_fallada ? t('frm.critica_fallada') : undefined} danger={ev.critica_fallada} />
      </div>
      {editable && <Aviso tono="info">{t('aud.aviso_fotos_rgpd')}</Aviso>}
      {(editable || trasEnvio) && (
        <div className="frm-fila">
          <StatusBadge kind={pendientes.size || guardar.isPending ? 'warning' : 'success'} dot caps={false}>
            {guardar.isPending ? t('aud.guardando') : pendientes.size ? t('aud.sin_guardar', { n: pendientes.size }) : t('aud.guardado')}
          </StatusBadge>
          {trasEnvio && pendientes.size > 0 && (
            <Button icon={<Save />} loading={guardar.isPending} onClick={guardarTrasEnvio}>{t('aud.guardar_con_motivo')}</Button>)}
        </div>)}
      {editable && iaActivada && (
        <RespuestasConIa definicion={definicion} idioma={idioma} pedir={() => iaRespuestasApi.auditoria(ficha.id, idioma)}
          onAceptar={responder} onTomadas={d => { iaTomadas.current = d }} />)}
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
            {s.preguntas.filter(p => ev.preguntas[p.clave]?.visible).map(p => {
              const guardada = ficha.respuestas?.[p.clave]
              return (
                <div key={p.clave} className="frm-previa__pregunta">
                  <CampoDePregunta p={p} idioma={idioma} valor={respuestas[p.clave]} obligatoria={ev.preguntas[p.clave].obligatoria}
                    disabled={!puedeEscribir} urlImagen={urlDeImagen} onChange={c => responder(p.clave, c)}
                    evidencias={{
                      lista: evidenciasDe[p.clave] ?? [], subiendo: subir.isPending && subir.variables?.pregunta === p.clave,
                      onSubir: (fichero, tipo, o) => subir.mutate({ pregunta: p.clave, fichero, tipo, anotada: o?.anotada }),
                      onQuitar: editable ? id => quitar.mutate(id) : undefined, urlDe: urlDeEvidencia,
                      onFirmar: () => setFirmaDe(p.clave), ubicacionPermitida: !!ficha.ubicacion_permitida,
                    }} />
                  {ev.preguntas[p.clave].errores.length > 0 && puedeEscribir && (
                    <span className="frm-previa__fallo">{ev.preguntas[p.clave].errores.map(e => t(`frm.error_${e}`)).join(' · ')}</span>)}
                  {guardada?.cambiada_tras_envio && (
                    <span className="frm-apagado">{t('aud.cambiada_tras_envio', { motivo: guardada.motivo_cambio ?? '' })}</span>)}
                </div>
              )
            })}
          </Card>
        )
      })}
      {ev.hallazgos_propuestos.length > 0 && (
        <Aviso tono="aviso" titulo={t('frm.hallazgos_propuestos', { n: ev.hallazgos_propuestos.length })}>
          <ul className="frm-lista">
            {ev.hallazgos_propuestos.map(h => (
              <li key={h.pregunta}>{h.pregunta} · {t(`frm.clasif_${h.clasificacion}`)}{h.critica ? ` · ${t('frm.critica')}` : ''}</li>))}
          </ul>
        </Aviso>)}
      {firmaDe && (
        <Firma titulo={t('aud.firmar')} enviando={subir.isPending} onClose={() => setFirmaDe(null)}
          onFirmar={png => subir.mutate({ pregunta: firmaDe, fichero: png, tipo: 'adjunto' })} />)}
    </div>
  )
}
