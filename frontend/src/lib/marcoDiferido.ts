/**
 * Lo accesorio del marco espera a que la pantalla cargue (PENDIENTE 72, segunda parte, 12-12-2026).
 *
 * Medido en `/tasks` con `scripts/medir_experiencia.py --cascada`: al abrir una pantalla salían 22 peticiones a la vez
 * y las de la pantalla (tareas, proyectos) acababan detrás de contadores, avisos, cronómetro y dos tickets de
 * WebSocket del marco, que compiten por las 6 conexiones del navegador (HTTP/1.1) y por los workers de la API.
 *
 * El marco abre una sola vez por carga de la aplicación: cuando las consultas de react-query han empezado y vuelven a
 * quedar en cero (la pantalla ya tiene sus datos) o, como mucho, a los `MARCO_DIFERIDO_TOPE_MS`. Después todo va como
 * antes (también al navegar dentro de la aplicación). Una consulta de lo accesorio que comparte clave con una pantalla
 * (p. ej. el cronómetro en /imputar) se pide igual por la pantalla: solo se aplaza la copia del marco.
 */
import { useSyncExternalStore } from 'react'
import type { QueryClient } from '@tanstack/react-query'
import { MARCO_DIFERIDO_TOPE_MS } from '../constants/timings'

let abierto = false
const avisar = new Set<() => void>()

export function marcoAbierto(): boolean {
  return abierto
}

export function abrirMarco(): void {
  if (abierto) return
  abierto = true
  for (const f of [...avisar]) f()
}

function suscribir(f: () => void): () => void {
  avisar.add(f)
  return () => { avisar.delete(f) }
}

/** Ejecuta `f` en cuanto el marco esté abierto (ya, si lo está). Devuelve cómo cancelarlo. */
export function cuandoMarcoAbierto(f: () => void): () => void {
  if (abierto) { f(); return () => {} }
  const una = () => { avisar.delete(una); f() }
  avisar.add(una)
  return () => { avisar.delete(una) }
}

/** `true` cuando lo accesorio del marco ya puede pedir sus datos. */
export function useMarcoAbierto(): boolean {
  return useSyncExternalStore(suscribir, marcoAbierto, () => true)
}

/**
 * Abre el marco cuando la primera carga de consultas termina (o al tope). Se llama una vez al arrancar (`main.tsx`).
 * Devuelve cómo dejar de vigilar.
 */
export function vigilarPrimeraCarga(qc: QueryClient, topeMs: number = MARCO_DIFERIDO_TOPE_MS): () => void {
  if (abierto) return () => {}
  let visto = false
  const tope = setTimeout(abrirMarco, topeMs)
  const cache = qc.getQueryCache()
  let dejar: () => void = () => {}
  const mirar = () => {
    const enCurso = qc.isFetching()
    if (enCurso > 0) visto = true
    else if (visto) {
      clearTimeout(tope)
      dejar()
      // Tras el render que pinta los datos, no en mitad de él.
      setTimeout(abrirMarco, 0)
    }
  }
  dejar = cache.subscribe(mirar)
  return () => { clearTimeout(tope); dejar() }
}

/** Solo para pruebas: deja el módulo como recién cargado. */
export function reiniciarMarcoParaPruebas(): void {
  abierto = false
  avisar.clear()
}
