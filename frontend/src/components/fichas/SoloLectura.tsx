/**
 * El mismo formulario, para quien puede ver pero no editar (PENDIENTE 88): `<SoloLectura si={!gestiona}>…campos…</SoloLectura>`.
 * Un `fieldset` desactivado apaga todos sus controles de una vez; los botones de guardar los quita la pantalla.
 */
import type { ReactNode } from 'react'
import './SoloLectura.css'

export default function SoloLectura({ si, className, children }: { si: boolean; className?: string; children: ReactNode }) {
  return <fieldset disabled={si} className={`ds-grupo-opciones ficha-campos${className ? ` ${className}` : ''}`}>{children}</fieldset>
}
