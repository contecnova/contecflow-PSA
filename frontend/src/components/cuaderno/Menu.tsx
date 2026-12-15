/**
 * Menú desplegable pequeño del cuaderno (barra del editor y árbol): un botón de
 * icono que abre una lista de acciones. Esc y clic fuera lo cierran.
 * 15-12-2026: la lista sale en un portal con posición fija, por encima de todo: dentro del árbol (con su
 * propio scroll) quedaba cortada. Si abajo no cabe, se abre hacia arriba.
 */
import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { IconButton, Pulsable } from '../ui'

export interface OpcionDeMenu {
  id: string
  label: string
  icon?: ReactNode
  onSelect: () => void
  disabled?: boolean
  peligro?: boolean
}

export default function Menu({ etiqueta, icono, opciones, alinear = 'izquierda' }: {
  etiqueta: string; icono: ReactNode; opciones: OpcionDeMenu[]; alinear?: 'izquierda' | 'derecha'
}) {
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
    <div className="cdn-menu" ref={caja}>
      <IconButton ariaLabel={etiqueta} title={etiqueta} aria-haspopup="menu" aria-expanded={abierto} aria-controls={id}
        onClick={() => { setPos({ visibility: 'hidden' }); setAbierto(a => !a) }} className="cdn-boton">
        {icono}
      </IconButton>
      {abierto && createPortal(
        <div id={id} role="menu" ref={lista} style={pos} className="cdn-menu__lista">
          {opciones.map(o => (
            <Pulsable key={o.id} role="menuitem" disabled={o.disabled}
              className={`cdn-menu__item${o.peligro ? ' cdn-menu__item--peligro' : ''}`}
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
