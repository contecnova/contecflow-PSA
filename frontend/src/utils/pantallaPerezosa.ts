/**
 * Pantallas perezosas que se pueden precargar (PENDIENTE 72, 11-12-2026).
 *
 * Medido en Docker: al abrir una URL, el código de la pantalla empezaba a bajar DESPUÉS de comprobar la sesión
 * (`auth/me`), porque `ProtectedRoute` no la pinta hasta entonces; cascada JS → sesión → pantalla → datos. Con
 * `precargar()`, `ProtectedRoute` pide el código de la pantalla que va a pintar MIENTRAS espera la sesión.
 * `React.lazy` comparte la misma promesa: si ya se precargó, no se vuelve a pedir.
 */
import { Children, isValidElement, lazy } from 'react'
import type { ComponentType, LazyExoticComponent, ReactNode } from 'react'
import { registrarFallo } from './registrarFallo'

// Como `React.lazy`: admite pantallas con cualquier forma de props, y con `unknown` no casaría ninguna.
// PENDIENTE 94: el `any` queda en este solo alias (antes, un bloque desactivado para tres declaraciones).
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- mismo tipo que acepta `React.lazy`
type CualquierPantalla = ComponentType<any>
type Cargador<T extends CualquierPantalla> = () => Promise<{ default: T }>

export type PantallaPerezosa<T extends CualquierPantalla> = LazyExoticComponent<T> & { precargar: () => void }

export function pantallaPerezosa<T extends CualquierPantalla>(cargar: Cargador<T>): PantallaPerezosa<T> {
  let promesa: Promise<{ default: T }> | null = null
  const una = () => {
    // Si falla (red), se olvida para que el siguiente intento (el de React.lazy) lo reintente.
    promesa ??= cargar().catch((e) => { promesa = null; throw e })
    return promesa
  }
  const componente = lazy(una) as PantallaPerezosa<T>
  // La precarga es accesoria: si falla, React.lazy lo reintenta al abrir la pantalla (y ahí sí se ve el error).
  componente.precargar = () => { una().catch(registrarFallo('precarga de pantalla')) }
  return componente
}

/** Precarga las pantallas perezosas que aparecen en un árbol de elementos (sin pintarlo). */
export function precargarPantallasDe(nodo: ReactNode, profundidad = 4): void {
  if (profundidad < 0) return
  Children.forEach(nodo, (hijo) => {
    if (!isValidElement(hijo)) return
    const tipo = hijo.type as { precargar?: () => void }
    if (typeof tipo?.precargar === 'function') tipo.precargar()
    precargarPantallasDe((hijo.props as { children?: ReactNode }).children, profundidad - 1)
  })
}
