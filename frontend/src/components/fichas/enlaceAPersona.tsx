import type { ReactNode } from 'react'
import EnlaceAFicha from './EnlaceAFicha'

/** Para `RejillaPersonaDia` (`enlaceDeFila`): el nombre de la fila abre la ficha de la persona. */
export const enlaceAPersona = (fila: { id: string }, contenido: ReactNode, clase: string) => (
  <EnlaceAFicha tipo="persona" id={fila.id} className={clase}>{contenido}</EnlaceAFicha>
)
