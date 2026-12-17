/** Impacto y estado de una solicitud de cambio, para la lista, el comité y la ficha. */
import type { CSSProperties } from 'react'
import { useAppT } from '../../i18n/AppLangContext'
import DsBadge from '../ui/StatusBadge'

export const IMPACT_CFG: Record<string, { labelKey: string; color: string }> = {
  low:      { labelKey: 'changes.impact_low',      color: 'var(--success)' },
  medium:   { labelKey: 'changes.impact_medium',   color: 'var(--accent)' },
  high:     { labelKey: 'changes.impact_high',     color: 'var(--warning)' },
  critical: { labelKey: 'changes.impact_critical', color: 'var(--danger)' },
}
export const STATUS_CFG: Record<string, { labelKey: string; color: string }> = {
  draft:        { labelKey: 'changes.status_draft',        color: 'var(--text-2)' },
  submitted:    { labelKey: 'changes.status_submitted',    color: 'var(--accent)' },
  under_review: { labelKey: 'changes.status_under_review', color: 'var(--warning)' },
  approved:     { labelKey: 'changes.status_approved',     color: 'var(--success)' },
  rejected:     { labelKey: 'changes.status_rejected',     color: 'var(--danger)' },
  implemented:  { labelKey: 'changes.status_implemented',  color: 'var(--purple)' },
}

/** Color dinámico (impacto/estado) como propiedad CSS que consume `.chg-tone`. */
export const tone = (color: string): CSSProperties => ({ '--chg-tone': color } as CSSProperties)

export const impactoDe = (impacto?: string | null) => (impacto && IMPACT_CFG[impacto]) || IMPACT_CFG.medium

export function StatusBadge({ status }: { status?: string | null }) {
  const t = useAppT()
  const cfg = (status && STATUS_CFG[status]) || STATUS_CFG.draft
  return <DsBadge color={cfg.color}>{t(cfg.labelKey)}</DsBadge>
}
