/**
 * Ficha de una instancia de proceso desde «Bandeja de entrada → Procesos» (15-12-2026, encargo del usuario).
 *
 * Al pulsar una fila de «Mi bandeja» se ve qué es el proceso (nombre, código, quién lo inició, cuándo y su
 * estado), sus datos en lenguaje legible, la línea de tiempo (lo hecho con quién, cuándo y qué dejó; el paso
 * actual con su asignación y plazo; lo que queda por delante) y, si el paso sigue pendiente, se completa desde aquí.
 *
 * Una sola petición al abrir: `GET /bpmn-instances/{id}` (`bpmn_engine.detalle`), con la misma clave de caché que el
 * detalle de /bpm, así que completar el paso (`invalidarEjecucion`) refresca la ficha sin pedir nada más.
 * Sin ids a la vista: personas por su nombre, proceso por su nombre y su código (clave de negocio).
 */
import { useQuery } from '@tanstack/react-query'
import { Button, DatosDeFicha, FichaLateral, LineaDeTiempo, SeccionDeFicha, StatusBadge } from '../../components/ui'
import type { EstadoDePaso, PasoDeLinea, StatusBadgeKind } from '../../components/ui'
import { bpmnInstancesApi } from '../../services/api'
import type {
  DatoLegibleBpmn, InstanciaBpmn, PasoDeBandejaBpmn, PasoDeInstanciaBpmn, PasoPorDelanteBpmn,
} from '../../services/api/tipos-documentos'
import { useAppLang } from '../../i18n/AppLangContext'
import { fmtDate, fmtDateTime, fmtNumber } from '../../utils/helpers'
import { traducirTexto } from './flujos'
import { textoAsignacion, textoErrorDeInstancia, textoEstado, textoRol, textoTipo } from './textos'

type Traducir = (k: string, p?: Record<string, unknown>) => string

const TONO_DE_INSTANCIA: Record<string, StatusBadgeKind> = {
  running: 'info', suspended: 'warning', completed: 'success', cancelled: 'neutral', failed: 'danger',
}
const PASO_EN_LINEA: Record<string, EstadoDePaso> = { completed: 'hecho', active: 'en_curso' }

/** `importe_total` / `importeTotal` → «Importe total»: una variable sin etiqueta declarada, legible. */
function nombreLegible(nombre: string): string {
  const texto = nombre.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/[_.]+/g, ' ').trim().toLowerCase()
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

function valorLegible(t: Traducir, d: DatoLegibleBpmn): string {
  if (typeof d.value === 'boolean') return d.value ? t('common.yes') : t('common.no')
  if (typeof d.value === 'number') return fmtNumber(d.value, Number.isInteger(d.value) ? 0 : 2)
  if (d.type === 'date') return fmtDate(d.value)
  return String(d.value)
}

function Datos({ datos }: { datos: DatoLegibleBpmn[] }) {
  const { t, lang } = useAppLang()
  return (
    <DatosDeFicha datos={datos.map(d => ({
      clave: d.name, etiqueta: d.label ? traducirTexto(t, lang, d.label) : nombreLegible(d.name), valor: valorLegible(t, d),
    }))} />
  )
}

function estadoEnLinea(s: PasoDeInstanciaBpmn): EstadoDePaso {
  if (s.status === 'completed' && (s.outcome?.approved === false || s.outcome?.error_code)) return 'rechazado'
  return PASO_EN_LINEA[s.status] ?? 'omitido'
}

/** Lo hecho: quién y cuándo, y lo que dejó (aprobado o no, salida elegida, error, mensaje, datos). */
function DetalleHecho({ s }: { s: PasoDeInstanciaBpmn }) {
  const { t, lang } = useAppLang()
  const r = s.outcome
  const fecha = fmtDateTime(s.completed_at)
  return (
    <>
      <div className="ds-muted">
        {r?.automatic ? t('bpm.ficha_automatico', { fecha }) : t('bpm.ficha_hecho_por', { name: s.completed_by_name || '—', fecha })}
      </div>
      {r?.approved != null && <strong>{r.approved ? t('bpm.ficha_aprobado') : t('bpm.ficha_rechazado')}</strong>}
      {!!r?.choices.length && <div>{t('bpm.ficha_eligio', { salidas: r.choices.map(c => traducirTexto(t, lang, c)).join(', ') })}</div>}
      {r?.error_code && <div>{t('bpm.ficha_con_error', { codigo: r.error_code })}</div>}
      {r?.message && <div>{t('bpm.ficha_mensaje', { mensaje: r.message })}</div>}
      {!!r?.data.length && <Datos datos={r.data} />}
    </>
  )
}

/** El paso en curso: a quién le toca, el plazo (vencido o no) y desde cuándo espera. */
function DetalleEnCurso({ s }: { s: PasoDeInstanciaBpmn }) {
  const { t } = useAppLang()
  return (
    <>
      {s.human && <div>{t('bpm.ficha_asignado', { name: textoAsignacion(t, s) })}</div>}
      {s.sla_due_at && (
        <div className={s.overdue ? 'bpm-vencida' : 'ds-muted'}>
          {t('bpm.ficha_plazo', { fecha: fmtDateTime(s.sla_due_at) })}{s.overdue && ` · ${t('bpm.fuera_de_plazo')}`}
        </div>
      )}
      <div className="ds-muted">{t('bpm.ficha_desde', { fecha: fmtDateTime(s.created_at) })}</div>
    </>
  )
}

function DetallePorDelante({ p }: { p: PasoPorDelanteBpmn }) {
  const { t, lang } = useAppLang()
  const quien = p.lane ? traducirTexto(t, lang, p.lane) : p.role ? textoRol(t, p.role) : null
  if (!quien && !p.conditional) return null
  return (
    <div className="ds-muted">
      {quien && t('bpm.ficha_responsable', { quien })}{quien && p.conditional && ' · '}{p.conditional && t('bpm.ficha_si_procede')}
    </div>
  )
}

function lineaDeTiempo(t: Traducir, lang: string, inst: InstanciaBpmn): PasoDeLinea[] {
  const titulo = (nombre: string | null, tipo: string) => (nombre ? traducirTexto(t, lang, nombre) : textoTipo(t, tipo))
  const hechos: PasoDeLinea[] = (inst.steps ?? []).filter(s => s.activity !== false).map(s => ({
    clave: s.id,
    titulo: titulo(s.name, s.element_type),
    estado: estadoEnLinea(s),
    etiquetaEstado: textoEstado(t, s.status),
    detalle: s.status === 'completed' ? <DetalleHecho s={s} /> : s.status === 'active' ? <DetalleEnCurso s={s} /> : undefined,
  }))
  const quedan: PasoDeLinea[] = (inst.upcoming ?? []).map(p => ({
    clave: `por-delante-${p.element_id}`,
    titulo: titulo(p.name, p.element_type),
    estado: 'pendiente',
    etiquetaEstado: t('bpm.ficha_por_hacer'),
    detalle: <DetallePorDelante p={p} />,
  }))
  return [...hechos, ...quedan]
}

/** Los datos del proceso y su recorrido con lo que dejó cada paso; también en la ficha del gestor (`BpmRunPanel`). */
export function DatosYRecorrido({ inst }: { inst: InstanciaBpmn }) {
  const { t, lang } = useAppLang()
  const datos = inst.data ?? []
  return (
    <>
      <SeccionDeFicha titulo={t('bpm.ficha_datos')}>
        {datos.length ? <Datos datos={datos} /> : <p className="ds-muted">{t('bpm.ficha_sin_datos')}</p>}
      </SeccionDeFicha>
      <SeccionDeFicha titulo={t('bpm.ficha_pasos')}>
        <LineaDeTiempo pasos={lineaDeTiempo(t, lang, inst)} ariaLabel={t('bpm.ficha_linea')} />
      </SeccionDeFicha>
    </>
  )
}

function Contenido({ inst, paso, onCompletar }: { inst: InstanciaBpmn; paso: PasoDeBandejaBpmn; onCompletar: () => void }) {
  const { t, lang } = useAppLang()
  const motivo = textoErrorDeInstancia(t, inst)
  const sigue = inst.status === 'running' && (inst.steps ?? []).some(s => s.id === paso.id && s.status === 'active')
  return (
    <>
      <div>
        <StatusBadge kind={TONO_DE_INSTANCIA[inst.status] ?? 'neutral'}>{textoEstado(t, inst.status)}</StatusBadge>
        <h3 className="ds-ficha__resumen">{inst.process_name || t('legible.sin_nombre')}</h3>
        <DatosDeFicha datos={[
          ...(inst.business_key ? [{ clave: 'codigo', etiqueta: t('bpm.ficha_codigo'), valor: inst.business_key }] : []),
          { clave: 'quien', etiqueta: t('bpm.ficha_iniciada_por'), valor: inst.started_by_name || '—' },
          { clave: 'cuando', etiqueta: t('bpm.ficha_iniciada'), valor: fmtDateTime(inst.started_at) },
          ...(inst.ended_at ? [{ clave: 'fin', etiqueta: t('bpm.ficha_terminada'), valor: fmtDateTime(inst.ended_at) }] : []),
        ]} />
        {motivo && <div role="alert" className="bprupa-mensaje-error">{motivo}</div>}
      </div>

      {sigue && (
        <section className="ds-card ds-card--compacto ds-stack-sm" aria-label={paso.name ? traducirTexto(t, lang, paso.name) : t('legible.paso_sin_nombre')}>
          <strong>{paso.name ? traducirTexto(t, lang, paso.name) : t('legible.paso_sin_nombre')}</strong>
          <div><Button onClick={onCompletar}>{paso.wait_kind === 'decision' ? t('bpm.decidir') : t('bpm.completar')}</Button></div>
        </section>
      )}

      <DatosYRecorrido inst={inst} />
    </>
  )
}

export default function FichaDeInstancia({ paso, onCerrar, onCompletar }: {
  paso: PasoDeBandejaBpmn; onCerrar: () => void; onCompletar: (paso: PasoDeBandejaBpmn) => void
}) {
  const { t } = useAppLang()
  const q = useQuery<InstanciaBpmn>({
    queryKey: ['bpmn-instance', paso.instance_id],
    queryFn: () => bpmnInstancesApi.get(paso.instance_id).then(r => r.data),
  })
  return (
    <FichaLateral onClose={onCerrar} titulo={t('bpm.ficha_titulo')} cerrar={t('common.close')}
      tituloDeError={t('bpm.ficha_error_cargar')} consulta={q}>
      {inst => <Contenido inst={inst} paso={paso} onCompletar={() => onCompletar(paso)} />}
    </FichaLateral>
  )
}
