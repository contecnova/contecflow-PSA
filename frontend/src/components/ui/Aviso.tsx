import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import './Aviso.css'

/**
 * Aviso — el aviso o mensaje de error EN LÍNEA del kit (29-11-2026, paso 6 de estabilidad de diseño).
 * Antes cada pantalla pintaba su caja (`*-aviso`, `*-error`, `*-notice`, `*-warning`…) con su relleno,
 * su radio y su tono. Ahora una sola caja, la misma que `AvisoDeConfiguracion`:
 *
 *   <Aviso tono="aviso">{t('x.sin_tarifa')}</Aviso>
 *   <Aviso tono="peligro" titulo={mensaje}>{lista de errores}</Aviso>
 *   <Aviso tono="info" accion={<Button size="sm">…</Button>}>…</Aviso>
 *
 * - Tonos: `info` (por defecto), `aviso`, `peligro` (errores; `role="alert"`) y `exito`.
 * - Icono de 14 px por tono (se puede cambiar con `icono`).
 * - No es para avisos que se van solos (eso es `useToast`) ni para el error de un campo (eso es la prop
 *   `error` del campo del kit, `.u-field-error`), ni para una carga que falla (eso es `EstadoDeError`).
 */
export type TonoDeAviso = 'info' | 'aviso' | 'peligro' | 'exito'

export interface AvisoProps {
  tono?: TonoDeAviso
  /** Primera línea en negrita (p. ej. el mensaje del servidor encima de la lista de errores). */
  titulo?: ReactNode
  children?: ReactNode
  /** Icono propio (lucide, 14 px); por defecto el del tono. */
  icono?: ReactNode
  /** Botón o enlace a la derecha. */
  accion?: ReactNode
  className?: string
}

const ICONO: Record<TonoDeAviso, ReactNode> = {
  info: <Info size={14} aria-hidden="true" />,
  aviso: <AlertTriangle size={14} aria-hidden="true" />,
  peligro: <AlertTriangle size={14} aria-hidden="true" />,
  exito: <CheckCircle2 size={14} aria-hidden="true" />,
}

export default function Aviso({ tono = 'info', titulo, children, icono, accion, className }: AvisoProps) {
  return (
    <div className={`ui-aviso ui-aviso--${tono}${className ? ` ${className}` : ''}`} role={tono === 'peligro' ? 'alert' : 'status'}>
      {icono ?? ICONO[tono]}
      <div className="ui-aviso__texto">
        {titulo && <span className="ui-aviso__titulo">{titulo}</span>}
        {children}
      </div>
      {accion && <div className="ui-aviso__accion">{accion}</div>}
    </div>
  )
}
