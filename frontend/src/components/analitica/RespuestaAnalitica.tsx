/**
 * RespuestaAnalitica — la anatomía de una respuesta del motor (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §12).
 *
 * Va dentro de la burbuja del motor (`FilaDeMensaje esBot`) en «Preguntar a los datos» y sola en la
 * consulta de una métrica. De arriba abajo: texto; aclaración (si la pregunta era ambigua: se contesta
 * pulsando, se puede mandar a medias y siempre hay «Contesta igual»); gráfico (lista blanca, Recharts) y
 * tabla (`Tabla` del kit); «de dónde sale el dato» (motor PostgreSQL en directo o almacén, motivo y
 * frescura); confianza; avisos; «Cómo se ha calculado» (métrica y versión, uniones, alcance, verificación y
 * el SQL si quien mira puede verlo); recibo verificable; valorar; preguntas de seguimiento.
 */
import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { BookmarkPlus, Code2, FileCheck2, ListChecks, Scale, ThumbsDown, ThumbsUp } from 'lucide-react'
import {
  Aviso, Button, Card, Chip, IconButton, Input, Modal, PieDeModal, StatusBadge, Tabla, Textarea,
} from '../ui'
import type { ColumnaTabla } from '../ui'
import MarkdownText from '../ui/MarkdownText'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { analiticaApi } from '../../services/api/analitica'
import type { Aclaracion as DatosDeAclaracion, RespuestaAnalitica as Respuesta } from '../../services/api/analitica'
import GraficoAnalitico, { seDibuja } from './GraficoAnalitico'
import ReciboAnalitico from './ReciboAnalitico'
import ExplicarCambio from './ExplicarCambio'
import { formatearCelda, useTextoDelMotor } from './comun'

/** Filas que se pintan en la burbuja (el resto, en el recibo y en la exportación). */
const FILAS_VISIBLES = 200

const TONO_COMPROBACION = { ok: 'success', fallo: 'danger', atencion: 'warning', sin_evaluar: 'neutral' } as const

/** Tras una aclaración: las respuestas elegidas (`aclaraciones`, F2) o «Contesta igual». */
export interface OpcionesDePregunta { aclaraciones?: string[]; sinAclarar?: boolean }

export interface RespuestaAnaliticaProps {
  respuesta: Respuesta
  /** Pregunta que la originó (base de la aclaración). */
  pregunta?: string
  /** Vuelve a preguntar (aclaración y seguimiento). Sin él no se ofrecen. */
  onPreguntar?: (pregunta: string, opciones?: OpcionesDePregunta) => void
  /** Quien mira puede ver el SQL (el servidor ya lo omite si no). */
  verSql?: boolean
  /** Ofrecer valorar (solo en la conversación: la consulta de una métrica no se valora). */
  valorable?: boolean
}

export default function RespuestaAnalitica({ respuesta: r, pregunta, onPreguntar, verSql = false, valorable = false }: RespuestaAnaliticaProps) {
  const t = useAppT()
  const textoDelMotor = useTextoDelMotor()
  const [como, setComo] = useState(false)
  const [recibo, setRecibo] = useState<string | null>(null)
  const [explicando, setExplicando] = useState(false)
  const { puede } = useAuth()

  if (r.estado === 'aclarar' && r.aclaracion) {
    return <Aclaracion aclaracion={r.aclaracion} pregunta={pregunta ?? r.pregunta ?? ''} onPreguntar={onPreguntar} />
  }
  if (r.estado === 'rechazada' || r.estado === 'error') {
    const motivo = r.motivo_rechazo ?? (r.codigo ? t(`err_srv.${r.codigo}`, r.parametros ?? {}) : null) ?? r.texto ?? t('analitica.error_generico')
    return (
      <Aviso tono="peligro" titulo={t(r.estado === 'rechazada' ? 'analitica.respuesta_rechazada' : 'analitica.respuesta_error')}>
        {motivo}
      </Aviso>
    )
  }
  const { motor, motivo } = textoDelMotor(r.motor)
  const grafico = seDibuja(r.grafico) ? r.grafico : null
  // «¿Por qué ha cambiado?»: solo si la respuesta es de una métrica (no SQL libre) y quien mira puede consultarla.
  const explicable = !!r.metrica?.clave && r.modo !== 'sql' && puede('analitica.metricas')
  const hayTabla = r.columnas.length > 0 && r.filas.length > 0 && grafico?.type !== 'kpi_card'
  return (
    <div className="u-stack-10">
      {r.texto && <div className="chat-msg__body"><MarkdownText text={r.texto} /></div>}
      {r.estado === 'vacio' && !r.texto && <Aviso tono="info">{t('analitica.respuesta_vacia')}</Aviso>}
      {grafico && <GraficoAnalitico grafico={grafico} />}
      {hayTabla && <TablaDeResultado columnas={r.columnas} filas={r.filas} etiquetas={r.etiquetas} />}
      {(r.truncado || r.filas.length > FILAS_VISIBLES) && (
        <Aviso tono="info">{t('analitica.filas_recortadas', { n: Math.min(r.filas.length, FILAS_VISIBLES) })}</Aviso>
      )}
      {r.avisos.map((a, i) => <Aviso key={i} tono="aviso">{a}</Aviso>)}
      {r.motor && (
        <div className="u-wrap-8 u-text3-xs" aria-label={t('analitica.origen_del_dato')}>
          <StatusBadge kind={r.motor.en_directo ? 'success' : 'info'} caps={false}>{motor}</StatusBadge>
          {motivo && <span>{motivo}</span>}
          <span>{r.motor.frescura ? t('analitica.frescura', { fecha: fmtDateTime(r.motor.frescura) }) : t('analitica.frescura_desconocida')}</span>
        </div>
      )}
      <div className="u-wrap-8">
        {r.confianza?.nivel && (
          <StatusBadge kind={r.confianza.nivel === 'alta' ? 'success' : r.confianza.nivel === 'media' ? 'warning' : 'danger'} caps={false}
            title={r.confianza.factores.join(' · ') || undefined}>
            {t('analitica.confianza', { nivel: t(`analitica.confianza_${r.confianza.nivel}`),
              pct: r.confianza.puntuacion == null ? '—' : Math.round(r.confianza.puntuacion * 100) })}
          </StatusBadge>
        )}
        {r.confianza?.fragil && <StatusBadge kind="warning" caps={false}>{t('analitica.numero_fragil')}</StatusBadge>}
        {r.metrica?.estado === 'certificada' && <StatusBadge kind="success" caps={false}>{t('analitica.metrica_certificada')}</StatusBadge>}
        <Button variant="ghost" icon={<ListChecks />} aria-expanded={como} onClick={() => setComo(x => !x)}>
          {t('analitica.como_se_calculo')}
        </Button>
        {r.recibo && (
          <Button variant="ghost" icon={<FileCheck2 />} onClick={() => setRecibo(r.recibo?.id ?? null)}>
            {r.recibo.firmado ? t('analitica.ver_recibo_firmado') : t('analitica.ver_recibo')}
          </Button>
        )}
        {valorable && r.pregunta_id && <Valorar preguntaId={r.pregunta_id} />}
        {explicable && (
          <Button variant="ghost" icon={<Scale />} onClick={() => setExplicando(true)}>{t('analitica.explicar_boton')}</Button>
        )}
        {valorable && r.pregunta_id && puede('analitica.catalogo') && <GuardarComoEjemplo preguntaId={r.pregunta_id} />}
      </div>
      {como && <ComoSeCalculo r={r} verSql={verSql} />}
      {onPreguntar && r.seguimiento.length > 0 && (
        <div className="u-wrap-6" role="group" aria-label={t('analitica.seguimiento')}>
          {r.seguimiento.map(s => <Chip key={s} onClick={() => onPreguntar(s)}>{s}</Chip>)}
        </div>
      )}
      {recibo && <ReciboAnalitico id={recibo} onClose={() => setRecibo(null)} />}
      {explicando && r.metrica?.clave && <ExplicarCambio clave={r.metrica.clave} onClose={() => setExplicando(false)} />}
    </div>
  )
}

/**
 * La tabla del resultado con la `Tabla` del kit. Cabeceras = etiqueta de negocio de cada columna (`etiquetas`,
 * del servidor; 30-11-2026) o, si no la hay, el nombre de la columna.
 */
export function TablaDeResultado({ columnas, filas, etiquetas }: {
  columnas: string[]; filas: unknown[][]; etiquetas?: Record<string, string>
}) {
  const t = useAppT()
  const booleanos = { verdadero: t('analitica.verdadero'), falso: t('analitica.falso') }
  const datos = useMemo(() => filas.slice(0, FILAS_VISIBLES).map((f, i): Record<string, unknown> => ({
    id: i, ...Object.fromEntries(columnas.map((_c, j) => [`c${j}`, Array.isArray(f) ? f[j] : undefined])),
  })), [columnas, filas])
  const cols = columnas.map((c, j): ColumnaTabla<Record<string, unknown>> => ({
    key: `c${j}`, label: etiquetas?.[c] ?? c, sortable: true,
    alinear: datos.every(d => d[`c${j}`] == null || typeof d[`c${j}`] === 'number') ? 'derecha' : undefined,
    render: (_v, fila) => formatearCelda(fila[`c${j}`], booleanos),
  }))
  return <Tabla<Record<string, unknown>> etiqueta={t('analitica.tabla_resultado')} filas={datos} columnas={cols}
    densidad="compacta" ordenable />
}

function ComoSeCalculo({ r, verSql }: { r: Respuesta; verSql: boolean }) {
  const t = useAppT()
  const textoDelMotor = useTextoDelMotor()
  const { motor, motivo } = textoDelMotor(r.motor)
  const filas: Array<[string, string]> = []
  if (r.modo) filas.push([t('analitica.como_modo'), t(`analitica.modo_${r.modo}`, r.modo)])
  if (r.metrica) filas.push([t('analitica.como_metrica'), `${r.metrica.clave}${r.metrica.version ? ` · ${r.metrica.version}` : ''}`])
  if (r.metrica?.uniones?.length) filas.push([t('analitica.como_uniones'), r.metrica.uniones.map(u => (typeof u === 'string' ? u : JSON.stringify(u))).join(' · ')])
  if (r.motor) filas.push([t('analitica.como_motor'), [motor, motivo].filter(Boolean).join(' · ')])
  if (r.alcance) filas.push([t('analitica.como_alcance'), JSON.stringify(r.alcance)])
  if (r.ms != null) filas.push([t('analitica.como_tiempo'), t('analitica.ms', { n: r.ms })])
  return (
    <Card inset tamano="compacto">
      <div className="u-stack-8">
        {filas.map(([k, v]) => (
          <div key={k} className="u-stack-6">
            <span className="u-text3-xs">{k}</span>
            <span className="u-text2-xs u-scroll-x">{v}</span>
          </div>
        ))}
        {r.verificacion.length > 0 && (
          <div className="u-stack-6">
            <span className="u-text3-xs">{t('analitica.como_verificacion')}</span>
            <div className="u-wrap-6">
              {r.verificacion.map(c => (
                <StatusBadge key={c.clave} kind={TONO_COMPROBACION[c.estado]} caps={false}
                  title={[t(`analitica.comprobacion_${c.estado}`), c.detalle].filter(Boolean).join(' · ')}>
                  {t(`analitica.verificacion_${c.clave}`, c.clave)}
                </StatusBadge>
              ))}
            </div>
          </div>
        )}
        {verSql && r.sql && (
          <div className="u-stack-6">
            <span className="u-text3-xs u-row-center-6"><Code2 size={12} aria-hidden="true" />{t('analitica.como_sql')}</span>
            <pre className="u-text2-mono-xs u-scroll-x">{r.sql}</pre>
          </div>
        )}
      </div>
    </Card>
  )
}

/** Valorar la respuesta (+1 / −1 con comentario opcional). Alimenta la mejora continua (F2). */
function Valorar({ preguntaId }: { preguntaId: string }) {
  const t = useAppT()
  const toast = useToast()
  const [dada, setDada] = useState<1 | -1 | null>(null)
  const [negativa, setNegativa] = useState(false)
  const [comentario, setComentario] = useState('')
  const enviar = useMutation({
    mutationFn: ({ valor, texto }: { valor: 1 | -1; texto?: string }) => analiticaApi.valorar(preguntaId, valor, texto),
    onSuccess: (_d, v) => { setDada(v.valor); setNegativa(false); toast.success(t('analitica.valoracion_gracias')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <>
      <IconButton variante="caja" ariaLabel={t('analitica.valorar_bien')} aria-pressed={dada === 1} disabled={enviar.isPending || dada !== null}
        onClick={() => enviar.mutate({ valor: 1 })}><ThumbsUp /></IconButton>
      <IconButton variante="caja" ariaLabel={t('analitica.valorar_mal')} aria-pressed={dada === -1} disabled={enviar.isPending || dada !== null}
        onClick={() => setNegativa(true)}><ThumbsDown /></IconButton>
      {negativa && (
        <Modal open size="sm" title={t('analitica.valorar_mal')} onClose={() => setNegativa(false)} cambiosSinGuardar={!!comentario}>
          <div className="u-stack-12">
            <Textarea label={t('analitica.valorar_comentario')} value={comentario} onChange={e => setComentario(e.target.value)} rows={4}
              hint={t('analitica.valorar_comentario_ayuda')} />
            <PieDeModal>
              <Button loading={enviar.isPending} onClick={() => enviar.mutate({ valor: -1, texto: comentario.trim() })}>
                {t('analitica.valorar_enviar')}
              </Button>
              <Button variant="secondary" onClick={() => setNegativa(false)}>{t('analitica.cancelar')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </>
  )
}

/** Guardar la pregunta como ejemplo validado (`analitica.catalogo`): pide confirmación y avisa del éxito. */
function GuardarComoEjemplo({ preguntaId }: { preguntaId: string }) {
  const t = useAppT()
  const toast = useToast()
  const [guardado, setGuardado] = useState(false)
  const guardar = useMutation({
    mutationFn: () => analiticaApi.guardarEjemplo(preguntaId, 'validada'),
    onSuccess: () => { setGuardado(true); toast.success(t('analitica.ejemplo_guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Button variant="ghost" icon={<BookmarkPlus />} disabled={guardado} loading={guardar.isPending}
      onClick={async () => {
        if (await confirmar({ title: t('analitica.ejemplo_titulo'), message: t('analitica.ejemplo_confirmar'), confirmLabel: t('analitica.ejemplo_guardar') })) guardar.mutate()
      }}>
      {t('analitica.ejemplo_boton')}
    </Button>
  )
}

/**
 * Aclarar antes de contestar: una pregunta de negocio mal entendida no da un error, da un número. Se
 * contesta pulsando (las opciones salen del catálogo real), se puede mandar a medias y siempre hay salida.
 * La pregunta original no se reescribe: las respuestas van en `aclaraciones` y el servidor las pega
 * (F2, docs/MOTOR_ANALITICO.md §11.4). «Contesta igual» pide contestar con la interpretación más probable.
 */
function Aclaracion({ aclaracion, pregunta, onPreguntar }: {
  aclaracion: DatosDeAclaracion; pregunta: string; onPreguntar?: (p: string, opciones?: OpcionesDePregunta) => void
}) {
  const t = useAppT()
  const [elegido, setElegido] = useState<Record<number, string>>({})
  const respuestas = () => aclaracion.preguntas.map((_p, i) => elegido[i]?.trim()).filter((v): v is string => !!v)
  // Volver a pulsar una opción la quita; un texto vacío también.
  const poner = (i: number, v: string, alternar = true) => setElegido(e => {
    const resto = Object.fromEntries(Object.entries(e).filter(([k]) => k !== String(i)))
    return !v.trim() || (alternar && e[i] === v) ? resto : { ...resto, [i]: v }
  })
  return (
    <Aviso tono="info" titulo={t('analitica.aclarar_titulo')}>
      <div className="u-stack-10">
        <span>{aclaracion.motivo || t('analitica.aclarar_motivo')}</span>
        {aclaracion.preguntas.map((p, i) => (
          <div key={i} className="u-stack-6">
            {p.opciones?.length ? (
              <>
                <span className="u-text2-sm">{p.texto}</span>
                <div className="u-wrap-6" role="group" aria-label={p.texto}>
                  {p.opciones.map(o => <Chip key={o} activo={elegido[i] === o} onClick={() => poner(i, o)}>{o}</Chip>)}
                </div>
              </>
            ) : (
              <Input label={p.texto} value={elegido[i] ?? ''} placeholder={t('analitica.aclarar_escribe')}
                onChange={e => poner(i, e.target.value, false)} />
            )}
          </div>
        ))}
        {onPreguntar && (
          <div className="u-wrap-8">
            <Button disabled={!Object.keys(elegido).length} onClick={() => onPreguntar(pregunta, { aclaraciones: respuestas() })}>{t('analitica.aclarar_preguntar')}</Button>
            <Button variant="secondary" onClick={() => onPreguntar(pregunta, { sinAclarar: true })}>{t('analitica.aclarar_contesta_igual')}</Button>
          </div>
        )}
      </div>
    </Aviso>
  )
}
