/**
 * <LineaDeTiempo> — los pasos de un circuito (aprobaciones, procesos…) en vertical, con su estado (15-12-2026).
 *
 *   <LineaDeTiempo ariaLabel={t('approvals.circuito')} pasos={[
 *     { clave: 'p1', titulo: 'Paso 1 · Control financiero', estado: 'hecho', detalle: <>Ana · 12/12/2026</> },
 *     { clave: 'p2', titulo: 'Paso 2 · Dirección', estado: 'en_curso', detalle: <>Pueden decidir: …</> },
 *     { clave: 'p3', titulo: 'Paso 3 · CFO', estado: 'pendiente' },
 *   ]} />
 *
 * El estado se ve por el color y el icono del punto y, para lectores de pantalla, por `etiquetaEstado`.
 * Una sola pieza del kit para que todas las fichas pinten igual su historial.
 */
import type { ReactNode } from 'react'
import { Check, X, Circle, Loader, Minus } from 'lucide-react'
import './LineaDeTiempo.css'

export type EstadoDePaso = 'hecho' | 'rechazado' | 'en_curso' | 'pendiente' | 'omitido'

export interface PasoDeLinea {
  clave: string
  titulo: ReactNode
  estado: EstadoDePaso
  /** Texto del estado para lectores de pantalla (y `title` del punto). */
  etiquetaEstado?: string
  detalle?: ReactNode
}

const ICONO: Record<EstadoDePaso, ReactNode> = {
  hecho: <Check size={12} aria-hidden />,
  rechazado: <X size={12} aria-hidden />,
  en_curso: <Loader size={12} aria-hidden />,
  pendiente: <Circle size={10} aria-hidden />,
  omitido: <Minus size={12} aria-hidden />,
}

export default function LineaDeTiempo({ pasos, ariaLabel }: { pasos: PasoDeLinea[]; ariaLabel: string }) {
  return (
    <ol className="uilinea" aria-label={ariaLabel}>
      {pasos.map(p => (
        <li key={p.clave} className={`uilinea__paso uilinea__paso--${p.estado}`} aria-current={p.estado === 'en_curso' ? 'step' : undefined}>
          <span className="uilinea__punto" title={p.etiquetaEstado}>{ICONO[p.estado]}</span>
          <div className="uilinea__cuerpo">
            <div className="uilinea__titulo">
              {p.titulo}
              {p.etiquetaEstado && <span className="u-sr-only"> · {p.etiquetaEstado}</span>}
            </div>
            {p.detalle && <div className="uilinea__detalle">{p.detalle}</div>}
          </div>
        </li>
      ))}
    </ol>
  )
}
