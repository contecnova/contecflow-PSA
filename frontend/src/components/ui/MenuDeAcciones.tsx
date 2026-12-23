/**
 * Menú de acciones del kit (PENDIENTE 152, 22-12-2026): un botón de icono que abre una lista de acciones. Es el sitio
 * de las acciones secundarias o peligrosas de una fila («Eliminar» de una persona ya no va en rojo al lado de
 * «Desactivar», sino aquí) y de las barras compactas.
 *
 * Nació en el cuaderno (`components/cuaderno/Menu.tsx`, 15-12-2026) y se sube al kit para que todas las pantallas
 * usen el mismo: la lista sale en un portal con posición fija, por encima de paneles y modales; si abajo no cabe, se
 * abre hacia arriba. Esc y clic fuera lo cierran. Ver docs/GUIA_DE_DISENO.md §8.1.1.
 */
import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { createPortal } from 'react-dom'
import IconButton from './IconButton'
import type { VarianteIconButton } from './IconButton'
import { Pulsable } from './Controles'
import './MenuDeAcciones.css'

export interface OpcionDeMenu {
  id: string
  label: string
  icon?: ReactNode
  onSelect: () => void
  disabled?: boolean
  /** Acción destructiva: en rojo. */
  peligro?: boolean
}

export interface MenuDeAccionesProps {
  /** Nombre del botón (lector de pantalla y tooltip). */
  etiqueta: string
  icono: ReactNode
  opciones: OpcionDeMenu[]
  alinear?: 'izquierda' | 'derecha'
  /** `caja` en filas y tarjetas (mismo alto que sus botones); `simple` en barras. */
  variante?: VarianteIconButton
  /** Clase extra del botón (p. ej. el color del botón de la barra del cuaderno). */
  claseDelBoton?: string
}

export default function MenuDeAcciones({ etiqueta, icono, opciones, alinear = 'izquierda', variante = 'simple', claseDelBoton }: MenuDeAccionesProps) {
  const [abierto, setAbierto] = useState(false)
  const caja = useRef<HTMLDivElement>(null)
  const lista = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState<CSSProperties>({ visibility: 'hidden' })
  const id = useId()
  useLayoutEffect(() => {
    if (!abierto) return undefined
    const colocar = () => {
      const b = caja.current?.getBoundingClientRect()
      const l = lista.current
      if (!b || !l) return
      const alto = l.offsetHeight
      const arriba = b.bottom + 4 + alto > window.innerHeight && b.top - 4 - alto > 0
      const left = alinear === 'derecha' ? Math.max(4, b.right - l.offsetWidth) : Math.min(b.left, window.innerWidth - l.offsetWidth - 4)
      setPos({ position: 'fixed', left, top: arriba ? b.top - 4 - alto : b.bottom + 4 })
    }
    colocar()
    window.addEventListener('scroll', colocar, true)
    window.addEventListener('resize', colocar)
    return () => { window.removeEventListener('scroll', colocar, true); window.removeEventListener('resize', colocar) }
  }, [abierto, alinear])
  useEffect(() => {
    if (!abierto) return undefined
    const fuera = (e: MouseEvent) => {
      const n = e.target as Node
      if (!caja.current?.contains(n) && !lista.current?.contains(n)) setAbierto(false)
    }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setAbierto(false) }
    document.addEventListener('mousedown', fuera)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', fuera); document.removeEventListener('keydown', esc) }
  }, [abierto])
  return (
    <div className="ui-menu" ref={caja}>
      <IconButton ariaLabel={etiqueta} title={etiqueta} aria-haspopup="menu" aria-expanded={abierto} aria-controls={id}
        variante={variante} className={claseDelBoton}
        onClick={() => { setPos({ visibility: 'hidden' }); setAbierto(a => !a) }}>
        {icono}
      </IconButton>
      {abierto && createPortal(
        <div id={id} role="menu" ref={lista} style={pos} className="ui-menu__lista">
          {opciones.map(o => (
            <Pulsable key={o.id} role="menuitem" disabled={o.disabled}
              className={`ui-menu__item${o.peligro ? ' ui-menu__item--peligro' : ''}`}
              onClick={() => { setAbierto(false); o.onSelect() }}>
              {o.icon}<span>{o.label}</span>
            </Pulsable>
          ))}
        </div>,
        document.body,
      )}
    </div>
  )
}
