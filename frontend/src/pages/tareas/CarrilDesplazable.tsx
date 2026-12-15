/**
 * Carril del Kanban con flechas (15-12-2026): si las columnas no caben, ◀ ▶ a los lados mueven el tablero de lado
 * sin tener que buscar la barra horizontal. El carril tiene el alto de la ventana (TasksPage.css), así que las
 * flechas y la barra quedan siempre a la vista.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { IconButton } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'

export function CarrilDesplazable({ compacto, children }: { compacto: boolean; children: ReactNode }) {
  const t = useAppT()
  const ref = useRef<HTMLDivElement>(null)
  const [lados, setLados] = useState({ izq: false, der: false })
  const medir = useCallback(() => {
    const el = ref.current
    if (!el || compacto) { setLados({ izq: false, der: false }); return }
    setLados({ izq: el.scrollLeft > 4, der: el.scrollLeft + el.clientWidth < el.scrollWidth - 4 })
  }, [compacto])
  useEffect(() => {
    medir()
    const el = ref.current
    if (!el) return
    const obs = new ResizeObserver(medir)
    obs.observe(el)
    return () => obs.disconnect()
  }, [medir, children])
  const mover = (dir: 1 | -1) => ref.current?.scrollBy({ left: dir * ref.current.clientWidth * 0.8, behavior: 'smooth' })
  return (
    <div className="tsk-carril">
      {lados.izq && (
        <IconButton className="tsk-carril__flecha tsk-carril__flecha--izq" ariaLabel={t('tasks.columnas_anteriores')} onClick={() => mover(-1)}>
          <ChevronLeft />
        </IconButton>
      )}
      <div ref={ref} onScroll={medir} className={`tsk-lane${compacto ? ' tsk-lane--compact' : ''}`}>{children}</div>
      {lados.der && (
        <IconButton className="tsk-carril__flecha tsk-carril__flecha--der" ariaLabel={t('tasks.columnas_siguientes')} onClick={() => mover(1)}>
          <ChevronRight />
        </IconButton>
      )}
    </div>
  )
}
