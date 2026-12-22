/**
 * Enlace con aspecto de botón (24-11-2026, paso 4 del programa de estabilidad de diseño).
 *
 * Navegar a otra pantalla («Tareas», «Gantt», «PDF del acta»…) es un enlace, pero se ve
 * igual que `Button`: mismas variantes, tamaños, icono y tamaño por zona (`ZonaDeBotones`).
 * Sustituye a las clases propias que imitaban botones sobre `<Link>`/`<a>`
 * (`pd-enlace-cabecera`…). Regla: docs/GUIA_DE_DISENO.md §8.1.
 *
 *   <EnlaceBoton to={`/gantt?project=${id}`} variant="secondary" icon={<BarChart2 />}>Gantt</EnlaceBoton>
 *   <EnlaceBoton href={url} externo variant="secondary" icon={<Download />}>PDF</EnlaceBoton>
 */
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useTamanoDeBoton } from './tamanoDeBoton'

export interface EnlaceBotonProps {
  children?: ReactNode
  /** Ruta interna (react-router). */
  to?: string
  /** Dirección externa o de descarga (ya saneada por quien llama). */
  href?: string
  /** Abre en otra pestaña con `rel="noopener noreferrer"`. */
  externo?: boolean
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
  icon?: ReactNode
  title?: string
  className?: string
  'aria-label'?: string
  /** Además de navegar (p. ej. cerrar el panel que lo contiene). */
  onClick?: () => void
}

export default function EnlaceBoton({ children, to, href, externo = false, variant = 'secondary', size, icon, title, className, 'aria-label': ariaLabel, onClick }: EnlaceBotonProps) {
  const zona = useTamanoDeBoton()
  const sz = size ?? zona ?? 'md'
  const clases = `ui-btn ui-btn--${variant} ui-btn--${sz} ui-enlace-boton${className ? ` ${className}` : ''}`
  const contenido = <>{icon && <span className="uiinde-icono-boton" aria-hidden>{icon}</span>}{children}</>
  if (to) return <Link to={to} className={clases} title={title} aria-label={ariaLabel} onClick={onClick}>{contenido}</Link>
  return (
    <a href={href} className={clases} title={title} aria-label={ariaLabel} onClick={onClick}
      {...(externo ? { target: '_blank', rel: 'noopener noreferrer' } : {})}>{contenido}</a>
  )
}
