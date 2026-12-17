/** Métodos de reconocimiento (ASC 606 / IFRS 15): nombre, explicación e icono, y el importe en la moneda del contrato. */
import type { ReactNode } from 'react'
import { CheckCircle2, Circle, Clock, Flag, Layers, Percent, TrendingUp } from 'lucide-react'
import type { useAppT } from '../../i18n/AppLangContext'
import { fmtCurrency } from '../../utils/helpers'

type T = ReturnType<typeof useAppT>
export type MethodCfg = { label: string; desc?: string; icon: ReactNode }

// Métodos del motor ASC 606 (icono lucide fijo; textos traducidos).
const ASC_METHOD_ICONS: Record<string, ReactNode> = {
  over_time: <Clock size={14} aria-hidden />,
  milestone: <Flag size={14} aria-hidden />,
  consumption: <Layers size={14} aria-hidden />,
  straight_line: <TrendingUp size={14} aria-hidden />,
  percentage_complete: <Percent size={14} aria-hidden />,
  completed_contract: <CheckCircle2 size={14} aria-hidden />,
}
export const ASC_METHODS = Object.keys(ASC_METHOD_ICONS)

export function metodo(t: T, m: string | null | undefined): MethodCfg {
  if (m && ASC_METHOD_ICONS[m]) {
    return { label: t(`revenue_page.metodo_${m}`), desc: t(`revenue_page.metodo_${m}_desc`), icon: ASC_METHOD_ICONS[m] }
  }
  return { label: m || '—', icon: <Circle size={14} aria-hidden /> }
}

// PENDIENTE 70: la moneda es la del contrato o de la entrada; la de la empresa solo si no traen.
export function fmtEur(n: number | null | undefined, currency: string) {
  if (!n && n !== 0) return '—'
  return fmtCurrency(n, currency)
}

