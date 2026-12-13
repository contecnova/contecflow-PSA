/**
 * Visor de «Mi formación» (PENDIENTE 76, bloque 7; docs/portal/FORMACION_DEL_PORTAL.md §4): abre un curso asignado
 * y muestra su contenido según el tipo — vídeo (URL firmada, vuelve al segundo guardado), documento o presentación
 * (PDF en el visor, en la página guardada, o descarga), enlace externo, cuestionario (lo puntúa el servidor) y ruta
 * (sus pasos con su estado). Guarda el avance y la posición (`segundo`, `pagina` o `diapositiva`).
 */
import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, CheckCircle2, Download, ExternalLink, Save, Send } from 'lucide-react'
import { AccionesDeFila, Aviso, Button, EnlaceBoton, GrupoDeOpciones, Input, Spinner, StatusBadge } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalCard, PortalProgress, PortalSection } from './PortalUI'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { Curso, CursoAbierto, Posicion, ResultadoDeCuestionario } from './portalServicioAlertasApi'
import './PortalServicioAlertas.css'

const ES_PDF = (mime: string | null, fichero: string | null) => mime === 'application/pdf' || !!fichero?.toLowerCase().endsWith('.pdf')

export function EstadoDeCurso({ c }: { c: Pick<Curso, 'estado' | 'vencida' | 'completado'> }) {
  const t = useLang()
  if (c.completado) return <StatusBadge kind="success" caps={false}>{t('ps.fo.estado_completed')}</StatusBadge>
  if (c.vencida) return <StatusBadge kind="danger" caps={false} dot>{t('ps.fo.vencida')}</StatusBadge>
  return <StatusBadge kind={c.estado === 'in_progress' ? 'accent' : 'neutral'} caps={false}>{t(`ps.fo.estado_${c.estado}`)}</StatusBadge>
}

/** Guardar avance: refresca la lista y el curso abierto. */
function useGuardarAvance(codigo: string) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  return useMutation({
    mutationFn: ({ pct, posicion, aviso }: { pct: number; posicion?: Posicion | null; aviso?: boolean }) =>
      portalServicioAlertasApi.avance(codigo, pct, posicion).then(r => ({ r, aviso })),
    onSuccess: ({ r, aviso }) => {
      if (aviso) toast.success(t(r.completado ? 'ps.fo.completado_ok' : 'ps.fo.avance_ok'))
      qc.invalidateQueries({ queryKey: CLAVES_PSA.formacion })
    },
    onError: e => toast.error(error(e, t('ps.fo.error'))),
  })
}

function Video({ c }: { c: CursoAbierto }) {
  const t = useLang()
  const guardar = useGuardarAvance(c.codigo)
  const situado = useRef(false)
  const avance = (v: HTMLVideoElement) => (v.duration ? Math.round((100 * v.currentTime) / v.duration) : c.avance_pct)
  const anotar = (v: HTMLVideoElement, fin = false) => {
    if (c.completado) return
    guardar.mutate({ pct: fin ? 100 : avance(v), posicion: { segundo: Math.floor(v.currentTime) } })
  }
  return (
    <video controls preload="metadata" src={c.url ?? undefined} className="psa-visor psa-visor--video" aria-label={c.titulo}
      onLoadedMetadata={e => {
        const segundo = c.posicion.segundo
        if (!situado.current && segundo && segundo < e.currentTarget.duration) e.currentTarget.currentTime = segundo
        situado.current = true
      }}
      onPause={e => anotar(e.currentTarget)} onEnded={e => anotar(e.currentTarget, true)}>
      {t('ps.fo.video_no_soportado')}
    </video>
  )
}

function Documento({ c }: { c: CursoAbierto }) {
  const t = useLang()
  const guardar = useGuardarAvance(c.codigo)
  const campo: keyof Posicion = c.tipo === 'presentacion' ? 'diapositiva' : 'pagina'
  const [pagina, setPagina] = useState(String(c.posicion[campo] ?? ''))
  const n = Number(pagina)
  const url = c.url ?? ''
  return (
    <div className="u-stack-12">
      {ES_PDF(c.mime, c.fichero)
        ? <iframe src={`${url}#page=${c.posicion[campo] ?? 1}`} title={t('ps.fo.visor_de', { curso: c.titulo })} className="psa-visor" />
        : <Aviso tono="info">{t('ps.fo.sin_vista_previa')}</Aviso>}
      <AccionesDeFila>
        <EnlaceBoton href={url} externo size="sm" icon={<Download />}>{t('ps.fo.descargar', { fichero: c.fichero ?? c.titulo })}</EnlaceBoton>
      </AccionesDeFila>
      {!c.completado && (
        <div className="ui-rejilla-campos">
          <Input label={t(campo === 'pagina' ? 'ps.fo.voy_por_pagina' : 'ps.fo.voy_por_diapositiva')} type="number" min={1}
            inputMode="numeric" value={pagina} onChange={e => setPagina(e.target.value)} />
          <div className="ui-rejilla-campos__accion">
            <Button variant="secondary" icon={<Save />} disabled={!(n >= 1)} loading={guardar.isPending}
              onClick={() => guardar.mutate({ pct: c.avance_pct, posicion: { [campo]: Math.floor(n) }, aviso: true })}>{t('ps.fo.guardar_posicion')}</Button>
          </div>
        </div>
      )}
    </div>
  )
}

function Cuestionario({ c }: { c: CursoAbierto }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const [respuestas, setRespuestas] = useState<(number | null)[]>(() => c.preguntas.map(() => null))
  const [resultado, setResultado] = useState<ResultadoDeCuestionario | null>(null)
  const enviar = useMutation({
    mutationFn: () => portalServicioAlertasApi.responder(c.codigo, respuestas.map(r => r ?? -1)),
    onSuccess: r => { setResultado(r); qc.invalidateQueries({ queryKey: CLAVES_PSA.formacion }) },
    onError: e => toast.error(error(e, t('ps.fo.error'))),
  })
  const completo = respuestas.every(r => r != null)
  return (
    <PortalSection title={t('ps.fo.cuestionario')} hint={t('ps.fo.cuestionario_ayuda', { n: c.preguntas.length })}>
      <div className="u-stack-16">
        {c.preguntas.map((p, i) => (
          <GrupoDeOpciones key={`${i}-${p.texto}`} forma="lista" leyenda={`${i + 1}. ${p.texto}`}
            valor={respuestas[i] == null ? '' : String(respuestas[i])}
            onChange={v => setRespuestas(prev => prev.map((r, j) => (j === i ? Number(v) : r)))}
            opciones={p.opciones.map((o, j) => ({ valor: String(j), titulo: o }))} />
        ))}
        {resultado && (
          <Aviso tono={resultado.aprobado ? 'exito' : 'peligro'}
            titulo={t(resultado.aprobado ? 'ps.fo.aprobado' : 'ps.fo.suspendido', { nota: resultado.nota, minimo: resultado.minimo })}>
            {t('ps.fo.aciertos', { aciertos: resultado.aciertos, preguntas: resultado.preguntas, intentos: resultado.intentos })}
          </Aviso>
        )}
        <div>
          <Button icon={<Send />} disabled={!completo} loading={enviar.isPending} onClick={() => enviar.mutate()}>
            {t(resultado ? 'ps.fo.reintentar' : 'ps.fo.enviar_respuestas')}
          </Button>
        </div>
      </div>
    </PortalSection>
  )
}

function Ruta({ c, onAbrir }: { c: CursoAbierto; onAbrir: (codigo: string) => void }) {
  const t = useLang()
  const pasos = c.pasos ?? []
  return (
    <PortalSection title={t('ps.fo.pasos_de_la_ruta')}>
      {pasos.length === 0 ? <Aviso tono="info">{t('ps.fo.ruta_sin_pasos')}</Aviso> : (
        <ol className="u-stack-10">
          {pasos.map((p, i) => (
            <li key={p.codigo}>
              <PortalCard tamano="compacto">
                <div className="u-row-between">
                  <span className="u-stack-6"><strong>{i + 1}. {p.codigo} · {p.titulo}</strong>
                    <span className="u-text3-xs">{t(`ps.fo.tipo_${p.tipo}`)}</span></span>
                  <span className="u-wrap-8"><EstadoDeCurso c={p} />
                    <Button variant="secondary" size="sm" onClick={() => onAbrir(p.codigo)}>{t(p.completado ? 'ps.fo.repasar' : 'ps.fo.abrir')}</Button></span>
                </div>
                <PortalProgress value={p.avance_pct} color="var(--accent)" showLabel />
              </PortalCard>
            </li>
          ))}
        </ol>
      )}
    </PortalSection>
  )
}

function Contenido({ c, onAbrir }: { c: CursoAbierto; onAbrir: (codigo: string) => void }) {
  const t = useLang()
  const guardar = useGuardarAvance(c.codigo)
  const esVideo = !!c.url && (c.tipo === 'video' || !!c.mime?.startsWith('video/'))
  const puedeTerminar = !c.completado && !c.con_cuestionario && c.tipo !== 'ruta' && c.tipo !== 'cuestionario'
  return (
    <div className="u-stack-16">
      {esVideo && <Video c={c} />}
      {!esVideo && c.url && <Documento c={c} />}
      {c.enlace && (
        <Aviso tono="info" accion={<EnlaceBoton href={c.enlace} externo size="sm" icon={<ExternalLink />}>{t('ps.fo.abrir_enlace')}</EnlaceBoton>}>
          {t('ps.fo.enlace_ayuda')}
        </Aviso>
      )}
      {c.tipo === 'ruta' && <Ruta c={c} onAbrir={onAbrir} />}
      {c.preguntas.length > 0 && <Cuestionario c={c} />}
      {!c.url && !c.enlace && c.tipo !== 'ruta' && c.preguntas.length === 0 && <Aviso tono="aviso">{t('ps.fo.sin_contenido')}</Aviso>}
      {puedeTerminar && (
        <div>
          <Button icon={<CheckCircle2 />} loading={guardar.isPending}
            onClick={() => guardar.mutate({ pct: 100, posicion: c.posicion, aviso: true })}>{t('ps.fo.he_terminado')}</Button>
        </div>
      )}
    </div>
  )
}

export function VisorDeFormacion({ codigo, onCerrar }: { codigo: string; onCerrar: () => void }) {
  const t = useLang()
  const [abierto, setAbierto] = useState(codigo)
  const { data: c, isLoading, isError } = useQuery({ queryKey: CLAVES_PSA.curso(abierto), queryFn: () => portalServicioAlertasApi.abrir(abierto) })
  return (
    <div className="u-stack-16">
      <div>
        <Button variant="ghost" icon={<ArrowLeft />} onClick={abierto === codigo ? onCerrar : () => setAbierto(codigo)}>
          {t(abierto === codigo ? 'ps.fo.volver' : 'ps.fo.volver_a_la_ruta')}
        </Button>
      </div>
      {isLoading ? <Spinner /> : isError || !c ? <Aviso tono="peligro">{t('ps.fo.error')}</Aviso> : (
        <PortalCard>
          <div className="u-stack-12">
            <div className="u-row-between">
              <strong>{c.codigo} · {c.titulo}</strong>
              <span className="u-wrap-8">
                <StatusBadge kind="neutral" caps={false}>{t(`ps.fo.tipo_${c.tipo}`)}</StatusBadge>
                {c.obligatoria && <StatusBadge kind="warning" caps={false}>{t('ps.fo.obligatoria')}</StatusBadge>}
                <EstadoDeCurso c={c} />
              </span>
            </div>
            {c.descripcion && <p className="u-text2-sm">{c.descripcion}</p>}
            <div className="u-wrap-10 u-text3-xs">
              {c.plazo && <span>{t('ps.fo.plazo_el', { fecha: fmtDate(c.plazo) })}</span>}
              {c.duracion_h != null && <span>{t('ps.fo.duracion', { horas: c.duracion_h })}</span>}
              {c.completado && <span>{t('ps.fo.completado_el', { fecha: fmtDateTime(c.completado) })}</span>}
              {c.nota != null && <span>{t('ps.fo.nota', { nota: c.nota })}</span>}
            </div>
            <PortalProgress value={c.avance_pct} color="var(--accent)" showLabel />
            <Contenido key={c.codigo} c={c} onAbrir={setAbierto} />
          </div>
        </PortalCard>
      )}
    </div>
  )
}
