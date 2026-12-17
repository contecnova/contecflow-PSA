// Contratos de servicio: lo que comparten la lista, la ficha y los formularios.
import type { CSSProperties } from 'react'
import { z } from 'zod'

// Etiquetas en i18n (`contractspage.tipo_<v>`, `estado_<v>`, `ot_<v>`); colores = tokens del tema.
export const CONTRACT_TYPES = ['fixed_price', 'time_material', 'retainer', 'hourly_bag'] as const
export const STATUS_COLOR: Record<string, string> = {
  draft: 'var(--text-2)',
  active: 'var(--accent)',
  expired: 'var(--danger)',
  cancelled: 'var(--text-3)',
}
export const WO_COLOR: Record<string, string> = {
  open: 'var(--accent)',
  in_progress: 'var(--warning)',
  completed: 'var(--success)',
  invoiced: 'var(--purple)',
}

/** Color de datos → custom property que consumen las clases `.ctr-*`. */
export const colorVar = (color: string): CSSProperties => ({ '--ctr-color': color } as CSSProperties)

/** Cambios de estado que admite el servidor (contract_service.update_contract). */
export const ESTADOS_SIGUIENTES: Record<string, string[]> = {
  draft: ['draft', 'active', 'cancelled'], active: ['active', 'expired', 'cancelled'], expired: ['expired'], cancelled: ['cancelled'],
}

export const numeroOpcional = (msg: string) =>
  z.preprocess((v) => (v === '' || v === null ? undefined : v), z.coerce.number().min(0, msg).optional())
