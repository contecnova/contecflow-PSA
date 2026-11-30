/**
 * Rutas del motor analítico y redirecciones D7 (F3, 29-11-2026; docs/propuestas/MOTOR_ANALITICO.md §7).
 *
 * - `/ask-company` → `/preguntar`: ya (la pantalla externa se retiró en F0).
 * - `/data-explorer` → `/preguntar`: YA (F5, 29-11-2026). El explorador hacía cuatro cosas (preguntar,
 *   narrativa, constructor visual y panel de consultas, más el estado del almacén OLAP compartido).
 *   `/preguntar` cubre preguntar (con su narrativa), `/metricas` la consulta gobernada (sustituye al
 *   constructor visual y al panel de consultas) y `/metricas/catalogo` la frescura del almacén por
 *   empresa. `DataExplorerPage`, `VisualQueryBuilderWidget`, `BiQueryBuilderPanel` y
 *   `EstadoDelAlmacen` (con sus claves `dataexplorer`, `visual_query_builder` y `biquerybuilder`) se
 *   borraron. La redirección se mantiene UNA versión.
 * - `/report-builder` → `/informes`: YA (30-11-2026, D4). Los cuatro constructores de informes (entidades,
 *   presets v2, presets de inteligencia y catálogo de facturación) son uno: el generador sobre las métricas
 *   del motor (`ReportBuilderPage`, API `/analitica/informes`). La redirección se mantiene UNA versión.
 */
export const RUTAS_DEL_MOTOR = { preguntar: '/preguntar', metricas: '/metricas', catalogo: '/metricas/catalogo', informes: '/informes' } as const

/** `true` desde F5 (29-11-2026): `DataExplorerPage` retirada; `/data-explorer` redirige (D7). */
export const DATA_EXPLORER_RETIRADO = true

/** `true` desde el 30-11-2026 (D4): el constructor de entidades se retiró; `/report-builder` redirige a `/informes`. */
export const REPORT_BUILDER_RETIRADO = true

/** Redirecciones D7: origen → destino. */
export const REDIRECCIONES_D7: Record<string, string> = {
  '/ask-company': RUTAS_DEL_MOTOR.preguntar,
  '/data-explorer': RUTAS_DEL_MOTOR.preguntar,
  '/report-builder': RUTAS_DEL_MOTOR.informes,
}
