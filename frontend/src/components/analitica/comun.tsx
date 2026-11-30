/**
 * Piezas comunes del motor analítico (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §12): formato de celdas,
 * pastillas de estado y sensibilidad, y el texto del motor que ha dado el dato. Solo kit; sin CSS propio.
 */
import { StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDate, fmtDateTime, localeActivo } from '../../utils/helpers'
import type { EstadoMetrica, OrigenDelMotor, Sensibilidad } from '../../services/api/analitica'

export const TONO_ESTADO_METRICA: Record<EstadoMetrica, StatusBadgeKind> = {
  borrador: 'neutral', certificada: 'success', retirada: 'danger',
}
export const TONO_SENSIBILIDAD: Record<Sensibilidad, StatusBadgeKind> = {
  publica: 'neutral', interna: 'info', personal: 'warning', salarial: 'danger',
}
export const TONO_ESTADO_PREGUNTA: Record<string, StatusBadgeKind> = {
  ok: 'success', vacio: 'neutral', aclarar: 'info', error: 'danger', rechazada: 'danger',
}
export const TONO_CARGA: Record<string, StatusBadgeKind> = {
  ok: 'success', cargada: 'success', cargando: 'info', en_curso: 'info', error: 'danger', pendiente: 'neutral',
}

export function EstadoDeMetrica({ estado }: { estado: EstadoMetrica }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_ESTADO_METRICA[estado] ?? 'neutral'} caps={false}>{t(`analitica.estado_${estado}`)}</StatusBadge>
}

export function SensibilidadDeColumna({ valor }: { valor: Sensibilidad }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_SENSIBILIDAD[valor] ?? 'neutral'} caps={false}>{t(`analitica.sensibilidad_${valor}`)}</StatusBadge>
}

const ES_FECHA = /^\d{4}-\d{2}-\d{2}$/
const ES_FECHA_HORA = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/

/** Celda legible: números con el formato del idioma, fechas con el del usuario, nulos como guion y
 *  booleanos con los textos que se pasen (traducidos por quien llama). */
export function formatearCelda(v: unknown, booleanos?: { verdadero: string; falso: string }): string {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'number') return new Intl.NumberFormat(localeActivo(), { maximumFractionDigits: 2 }).format(v)
  if (typeof v === 'boolean') return booleanos ? (v ? booleanos.verdadero : booleanos.falso) : String(v)
  if (typeof v === 'string') {
    if (ES_FECHA_HORA.test(v)) return fmtDateTime(v)
    if (ES_FECHA.test(v)) return fmtDate(v)
    return v
  }
  return JSON.stringify(v)
}

/** Tamaño de fichero legible (almacén). */
export function formatearBytes(n: number | null | undefined): string {
  if (!n) return '0 B'
  const u = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.min(u.length - 1, Math.floor(Math.log(n) / Math.log(1024)))
  return `${new Intl.NumberFormat(localeActivo(), { maximumFractionDigits: 1 }).format(n / 1024 ** i)} ${u[i]}`
}

/** «PostgreSQL en directo» o «Almacén analítico», con el motivo del enrutado traducido. */
export function useTextoDelMotor() {
  const t = useAppT()
  return (m: OrigenDelMotor | null | undefined) => {
    if (!m) return { motor: '', motivo: '' }
    const motor = m.motor === 'duckdb' ? t('analitica.motor_almacen') : m.motor === 'sqlite'
      ? t('analitica.motor_desarrollo') : t('analitica.motor_postgres')
    const motivo = m.motivo ? t(`analitica.motivo_${m.motivo}`, m.motivo) : ''
    return { motor, motivo }
  }
}
