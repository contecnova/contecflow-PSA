/** Abrir la ficha de una tarea o de una persona desde cualquier sitio; la pinta `FichasGlobales` (en el marco). */
import type { FichaEncima } from './rutas'

export interface FichaPedida { tipo: FichaEncima; id: string }

let anfitrion: ((f: FichaPedida) => void) | null = null

export function registrarAnfitrion(fn: (f: FichaPedida) => void): () => void {
  anfitrion = fn
  return () => { if (anfitrion === fn) anfitrion = null }
}

/** `false` si no hay quien la pinte (fuera del marco): quien llama navega a su ruta. */
export function abrirFicha(tipo: FichaEncima, id: string): boolean {
  if (!anfitrion) return false
  anfitrion({ tipo, id })
  return true
}
