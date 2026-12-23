/**
 * Piezas comunes de la pestaña Riesgo (22-11-2026): etiquetas de los códigos
 * del servidor (`swr.v_<catálogo>`), listas de valores (`/risk/meta`), tono por
 * nivel de riesgo, barra de porcentaje y fecha de mañana.
 *
 * Diseño: docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md §11.
 */
import { useQuery } from '@tanstack/react-query'
import { StatusBadge, BarraDeProgreso } from '../../../ui'
import type { StatusBadgeKind } from '../../../ui'
import { useAppT } from '../../../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../../../i18n/etiquetaCodigo'
import { STALE_DEFAULT_MS } from '../../../../constants/timings'
import { cmdbRiesgoApi } from '../../../../services/api/cmdbRiesgo'
import type { NivelDeRiesgo } from '../../../../services/api/cmdbRiesgo'
import { fmtFijo } from '../../../../utils/helpers'

export const NIVEL_KIND: Record<string, StatusBadgeKind> = { critical: 'danger', high: 'orange', medium: 'warning', low: 'success' }

/** Texto traducido de un código del servidor: `swr.v_<catalogo>.<codigo>` (si falta, el código). */
export function useEtiquetaSwr() {
  const t = useAppT()
  return (catalogo: string, codigo: string | null | undefined) => (codigo ? etiquetaCodigo(t, `swr.v_${catalogo}`, codigo) : '—')
}

/** Valores permitidos del riesgo (ámbitos, controles, superficies, fuentes…): el servidor manda. */
export function useMetaRiesgo() {
  return useQuery({ queryKey: ['swr', 'meta'], queryFn: cmdbRiesgoApi.meta, staleTime: STALE_DEFAULT_MS })
}

export function NivelBadge({ nivel }: { nivel: NivelDeRiesgo | string | null | undefined }) {
  const e = useEtiquetaSwr()
  if (!nivel) return <span className="u-text3-xs">—</span>
  return <StatusBadge kind={NIVEL_KIND[nivel] ?? 'neutral'} caps={false}>{e('nivel', nivel)}</StatusBadge>
}

/** Barra horizontal 0-100 con el color del nivel (sin nivel, el acento). */
/** Color de la barra por nivel de riesgo (crítico, alto, medio, bajo); sin nivel, el acento. */
const COLOR_DE_NIVEL: Record<string, string> = { critical: 'var(--danger)', high: 'var(--orange)', medium: 'var(--warning)', low: 'var(--success)' }

export function BarraPct({ pct, nivel, etiqueta }: { pct: number; nivel?: string | null; etiqueta?: string }) {
  const w = Math.max(0, Math.min(100, pct))
  return (
    <BarraDeProgreso className="swr-barra" valor={w} etiqueta={etiqueta} color={nivel ? COLOR_DE_NIVEL[nivel] : undefined} />
  )
}

export const redondeo = (n: number | null | undefined, dec = 0) => (n == null ? '—' : fmtFijo(n, dec))
export const pct = (n: number | null | undefined) => (n == null ? '—' : `${fmtFijo(n, 1)} %`)

export const enDias = (n: number) => { const d = new Date(); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10) }
