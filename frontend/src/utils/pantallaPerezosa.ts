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

// Como `React.lazy`: admite pantallas con cualquier forma de props, y con `unknown` no casaría ninguna.
/* eslint-disable @typescript-eslint/no-explicit-any */
type Cargador<T extends ComponentType<any>> = () => Promise<{ default: T }>

export type PantallaPerezosa<T extends ComponentType<any>> = LazyExoticComponent<T> & { precargar: () => void }

export function pantallaPerezosa<T extends ComponentType<any>>(cargar: Cargador<T>): PantallaPerezosa<T> {
  /* eslint-enable @typescript-eslint/no-explicit-any */
  let promesa: Promise<{ default: T }> | null = null
  const una = () => {
    // Si falla (red), se olvida para que el siguiente intento (el de React.lazy) lo reintente.
    promesa ??= cargar().catch((e) => { promesa = null; throw e })
    return promesa
  }
  const componente = lazy(una) as PantallaPerezosa<T>
  componente.precargar = () => { una().catch(() => undefined) }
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
