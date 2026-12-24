import type { CSSProperties, ReactNode } from 'react'
import { FixedSizeList, type ListOnItemsRenderedProps } from 'react-window'

/**
 * VirtualList — pinta solo las filas visibles de una lista larga.
 *
 * PENDIENTE 154 (22-12-2026): con `onFinal`, avisa cuando la persona llega a las últimas `umbralFinal` filas, para
 * pedir la página siguiente al servidor (`useListaPaginada`): la lista no carga ni pinta lo que no se ve.
 *
 * PENDIENTE 166 (24-12-2026): todas las filas miden `rowHeight`. La fila ocupa ese alto y no se sale: los textos largos
 * los acorta quien pinta la fila (`ui-dos-lineas`), con el texto completo en `title`.
 */
export interface VirtualListProps<T> {
  items?: T[]
  renderRow: (item: T, index: number) => ReactNode
  rowHeight?: number
  height?: number
  className?: string
  /** Se llama al pintar alguna de las últimas `umbralFinal` filas (pedir la página siguiente). */
  onFinal?: () => void
  /** Filas antes del final a partir de las que se llama `onFinal` (por defecto, las de una pantalla). */
  umbralFinal?: number
}

interface RowProps {
  index: number
  style: CSSProperties
}

export default function VirtualList<T>({
  items = [],
  renderRow,
  rowHeight = 56,
  height = 600,
  className = '',
  onFinal,
  umbralFinal,
}: VirtualListProps<T>) {
  const Row = ({ index, style }: RowProps) => (
    <div style={style} className="ui-fila-virtual">
      {renderRow(items[index], index)}
    </div>
  )
  const umbral = umbralFinal ?? Math.max(1, Math.ceil(height / rowHeight))
  const alPintar = onFinal
    ? ({ visibleStopIndex }: ListOnItemsRenderedProps) => { if (visibleStopIndex >= items.length - umbral) onFinal() }
    : undefined

  return (
    <div className={className}>
      <FixedSizeList
        height={height}
        itemCount={items.length}
        itemSize={rowHeight}
        width="100%"
        onItemsRendered={alPintar}
      >
        {Row}
      </FixedSizeList>
    </div>
  )
}
