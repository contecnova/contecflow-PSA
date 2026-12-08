/**
 * Rutas del motor analítico y redirecciones D7 (F3, 29-11-2026; docs/propuestas/MOTOR_ANALITICO.md §7).
 *
 * - `/ask-company` → `/preguntar`: ya (la pantalla externa se retiró en F0).
 * - `/data-explorer` → `/preguntar` y `/report-builder` → `/informes`: se mantuvieron una versión (F5 y D4,
 *   29/30-11-2026) y se retiraron el 08-12-2026 (PENDIENTE 33; docs/integraciones/RUTAS_OBSOLETAS.md).
 */
export const RUTAS_DEL_MOTOR = { preguntar: '/preguntar', metricas: '/metricas', catalogo: '/metricas/catalogo', informes: '/informes' } as const

/** Redirecciones D7: origen → destino. */
export const REDIRECCIONES_D7: Record<string, string> = {
  '/ask-company': RUTAS_DEL_MOTOR.preguntar,
}
