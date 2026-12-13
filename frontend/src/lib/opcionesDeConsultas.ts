/**
 * Valores por defecto de react-query para toda la aplicación (PENDIENTE 78, 13-12-2026; docs/RENDIMIENTO.md §4).
 *
 * Antes: `staleTime` 30 s, `gcTime` 5 min y un reintento ante CUALQUIER error. Con la demo de 10 años eso suponía:
 * - volver a una pantalla pasados 30 s, o a la pestaña del navegador, repetía todas sus consultas;
 * - una pantalla visitada hace más de 5 min arrancaba en blanco (la caché ya se había tirado);
 * - un 403/404/422 se pedía dos veces (el reintento no arregla un error del cliente) y el aviso tardaba el doble.
 *
 * Lo que tiene que estar al segundo ya lleva su `staleTime` o su sondeo propio (contadores, chat, cronómetro), y
 * toda escritura con éxito refresca lo que toca (`refrescoTrasEscritura.ts`): el valor general puede ser más largo.
 */
import { GC_DEFAULT_MS, STALE_DEFAULT_MS } from '../constants/timings'

/** Reintentos ante un fallo de red o del servidor (5xx); nunca ante un 4xx. */
export const REINTENTOS_DE_CONSULTA = 1

function estadoHttp(error: unknown): number | undefined {
  return (error as { response?: { status?: number } } | null)?.response?.status
}

/** Reintenta lo que puede arreglarse solo (red caída, 5xx, 408 y 429); un 4xx de verdad se muestra a la primera. */
export function reintentarConsulta(fallos: number, error: unknown): boolean {
  const estado = estadoHttp(error)
  if (estado !== undefined && estado >= 400 && estado < 500 && estado !== 408 && estado !== 429) return false
  return fallos < REINTENTOS_DE_CONSULTA
}

export const OPCIONES_DE_CONSULTAS = {
  staleTime: STALE_DEFAULT_MS,            // 60 s: ni al cambiar de pantalla ni de pestaña se repite lo recién pedido
  gcTime: GC_DEFAULT_MS,                  // lo visitado sigue en memoria y se pinta al instante al volver
  refetchOnWindowFocus: true,             // al volver a la pestaña, solo lo caducado (más de staleTime)
  retry: reintentarConsulta,
} as const
