/**
 * Tamaño de botón por contexto (24-11-2026, paso 4 del programa de estabilidad de diseño).
 *
 * Un `Button` sin `size` toma el tamaño de la zona en la que está; así la regla
 * (docs/GUIA_DE_DISENO.md §8.1) la pone el kit y no cada pantalla:
 *   - `sm` (32 px, icono 14): acciones de cabecera de sección (`Section actions`) y
 *     filas de tabla (`Tabla`, `TablaSimple`), igual de altas que `IconButton variante="caja"`;
 *   - `md` (38 px, icono 16, el defecto): cabecera de página, formularios, filtros junto a
 *     campos, pies de diálogo (`PieDeModal`) y estados vacíos. Los diálogos y el estado vacío
 *     vuelven a `md` aunque se abran desde una fila o una sección.
 * Un `size` explícito gana siempre (excepciones contadas por el vigilante `iconosYBotones`).
 */
import { createContext, useContext, type ReactNode } from 'react'

export type TamanoDeBoton = 'sm' | 'md' | 'lg'

const ContextoDeTamanoDeBoton = createContext<TamanoDeBoton | null>(null)

/** Fija el tamaño de los `Button` sin `size` de dentro. `null` vuelve al defecto (`md`). */
export function ZonaDeBotones({ tamano, children }: { tamano: TamanoDeBoton | null; children?: ReactNode }) {
  return <ContextoDeTamanoDeBoton.Provider value={tamano}>{children}</ContextoDeTamanoDeBoton.Provider>
}

/** Tamaño de la zona en la que está el botón (o `null` si ninguna lo fija). */
export function useTamanoDeBoton(): TamanoDeBoton | null {
  return useContext(ContextoDeTamanoDeBoton)
}
