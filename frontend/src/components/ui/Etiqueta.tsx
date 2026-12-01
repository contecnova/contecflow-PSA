/**
 * Etiqueta (01-12-2026, DUPLICADOS.md D-26): la única pieza para pintar una etiqueta en toda la
 * herramienta (privadas del cuaderno, catálogo de un espacio de la wiki, texto libre de los
 * documentos). Es el `Chip` del kit con el color de la etiqueta: admite los nombres de la paleta
 * común (`blue`, `green`, `amber`, `red`, `purple`, `teal`, `pink`, `gray`, `orange`) y cualquier
 * color CSS (`#7a8aaa`, `var(--accent)`). Con `onQuitar` pinta la X; con `onClick`, es pulsable.
 */
import type { ReactNode } from 'react'
import { Chip } from './Controles'

/** Paleta con nombre (la del cuaderno) → variable de tema. */
const PALETA: Record<string, string> = {
  blue: 'var(--info)', green: 'var(--success)', amber: 'var(--warning)', red: 'var(--danger)',
  purple: 'var(--purple)', teal: 'var(--chart-teal)', pink: 'var(--chart-pink)', gray: 'var(--text-3)',
  orange: 'var(--orange)',
}

/** El color CSS de una etiqueta (nombre de la paleta o color tal cual); sin color, ninguno. */
export function colorDeEtiqueta(color?: string | null): string | undefined {
  if (!color) return undefined
  return PALETA[color] ?? color
}

export interface EtiquetaProps {
  /** Nombre visible (ya traducido si es de fábrica). */
  children: ReactNode
  /** Nombre de la paleta o color CSS. */
  color?: string | null
  /** Icono a la izquierda (p. ej., el de las etiquetas del cuaderno). */
  icono?: ReactNode
  /** Cuántos objetos la llevan. */
  cuenta?: number
  onClick?: () => void
  onQuitar?: () => void
  /** Nombre accesible de la X. */
  etiquetaQuitar?: string
  title?: string
  /** Dentro de una línea de texto (sin el alto mínimo de un control). */
  compacta?: boolean
  className?: string
}

export function Etiqueta({ children, color, icono, cuenta, onClick, onQuitar, etiquetaQuitar, title, compacta, className }: EtiquetaProps) {
  const clases = [compacta ? 'ui-chip--compacta' : '', className ?? ''].filter(Boolean).join(' ') || undefined
  return (
    <Chip color={colorDeEtiqueta(color)} icon={icono} cuenta={cuenta} onClick={onClick} onQuitar={onQuitar}
      etiquetaQuitar={etiquetaQuitar} title={title} className={clases}>
      {children}
    </Chip>
  )
}
