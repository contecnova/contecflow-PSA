import { Clock } from 'lucide-react'
import { fmtDateTime, textoRelativo } from '../../utils/helpers'
import { useTextoUi } from './useTextoUi'
import './CalculadoEn.css'

/**
 * CalculadoEn (PENDIENTE 159, 23-12-2026): cuándo se calculó lo que se ve. Los resúmenes precalculados
 * (`app/services/resumenes_precalculados.py`) mandan la hora en la cabecera `X-Calculado-En` (o en
 * `calculado_en` del cuerpo); sin esto la persona no sabe si mira datos de hace un minuto o de hace horas.
 *
 *   <CalculadoEn fecha={resumen.data?.calculadoEn} />   →   «Calculado el 23/12/2026 10:42 (hace 5 minutos)»
 *
 * Sin fecha (null: calculado ahora mismo, o el servidor no la manda) o con una fecha que no se lee, no pinta nada.
 */
export interface CalculadoEnProps {
  /** Fecha ISO del cálculo; null o vacía, nada. */
  fecha?: string | null
  className?: string
}

export default function CalculadoEn({ fecha, className }: CalculadoEnProps) {
  const t = useTextoUi()
  if (!fecha) return null
  const d = new Date(fecha)
  if (Number.isNaN(d.getTime())) return null
  return (
    <span className={['ui-calculado-en', className].filter(Boolean).join(' ')} title={t('uikit.calculado_en_ayuda')}>
      <Clock size={12} aria-hidden />
      {t('uikit.calculado_en', { fecha: fmtDateTime(d), hace: textoRelativo(d) })}
    </span>
  )
}
