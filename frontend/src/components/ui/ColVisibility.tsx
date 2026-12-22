import { useState, useRef, useEffect } from 'react'
import './ColVisibility.css'
import { useTextoUi } from './useTextoUi'
import { Button } from './index'

/**
 * ColVisibility — gear button + dropdown to show/hide table columns.
 *
 * Usage:
 *   const { visibleCols, ColToggle } = useColVisibility(COLS, storageKey)
 *   ...
 *   <ColToggle />  ← renders the ⚙ button + panel
 *   const colTemplate = visibleCols.map(c => c.width).join(' ')
 */

export interface ColumnDef {
  id: string
  label: string
  width: string
}

export interface UseColVisibilityResult {
  visibleCols: ColumnDef[]
  colTemplate: string
  ColToggle: () => JSX.Element
  visible: string[]
}

export function useColVisibility(allCols: ColumnDef[], storageKey: string): UseColVisibilityResult {
  const [visible, setVisible] = useState<string[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(`cols-${storageKey}`) || 'null')
      if (Array.isArray(saved)) return saved
    } catch { /* noop */ }
    return allCols.map((c) => c.id)
  })

  const save = (ids: string[]): void => {
    setVisible(ids)
    localStorage.setItem(`cols-${storageKey}`, JSON.stringify(ids))
  }

  const toggle = (id: string): void => {
    // Never hide the first column (identity/name column)
    if (id === allCols[0].id) return
    save(
      visible.includes(id)
        ? visible.filter((x) => x !== id)
        : [...visible, id]
    )
  }

  const reset = (): void => save(allCols.map((c) => c.id))

  const visibleCols = allCols.filter((c) => visible.includes(c.id))
  const colTemplate = visibleCols.map((c) => c.width).join(' ')

  function ColToggle() {
    const t = useTextoUi()
    const [open, setOpen] = useState(false)
    const ref = useRef<HTMLDivElement | null>(null)

    useEffect(() => {
      if (!open) return
      const close = (e: MouseEvent): void => {
        if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
      }
      document.addEventListener('mousedown', close)
      return () => document.removeEventListener('mousedown', close)
    }, [open])

    return (
      <div ref={ref} className="uicolvisi-envoltorio">
        <button className={`uicolvisi-fila-columna col-visibility-boton-columnas col-visibility-boton${open ? ' col-visibility-boton--abierto' : ''}`}
          onClick={() => setOpen((o) => !o)}
          type="button"
          title={t('uikit.mostrar_ocultar_columnas')}
          aria-expanded={open}
        >
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 20h9M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
          </svg>
          {t('uikit.columnas')}
        </button>

        {open && (
          <div className="col-toggle-panel uicolvisi-panel"
            >
            <div className="uicolvisi-cabecera-panel">
              <span className="uicolvisi-titulo-panel">{t('uikit.columnas')}</span>
              <Button variant="link" onClick={reset}>
                {t('uikit.restablecer')}
              </Button>
            </div>
            {allCols.map((col) => {
              const isChecked = visible.includes(col.id)
              const isFirst = col.id === allCols[0].id
              return (
                <label key={col.id} className={`col-toggle-item ${isFirst ? 'col-visibility-opcion-bloqueada' : 'col-visibility-opcion-libre'}`}>
                  <input className={`uicolvisi-casilla ${isFirst ? 'col-visibility-casilla-bloqueada' : 'col-visibility-casilla-libre'}`}
                    type="checkbox"
                    checked={isChecked}
                    aria-label={col.label}
                    disabled={isFirst}
                    onChange={() => toggle(col.id)}
                  />
                  <span className="u-text2-sm">{col.label}</span>
                  {isFirst && <span className="uicolvisi-contador">{t('colvisibility.fijo')}</span>}
                </label>
              )
            })}
          </div>
        )}
      </div>
    )
  }

  return { visibleCols, colTemplate, ColToggle, visible }
}
