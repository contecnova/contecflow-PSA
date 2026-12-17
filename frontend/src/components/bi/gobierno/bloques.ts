/** Bloques del panel ejecutivo a los que se atan comentarios y vistas, con su nombre (PENDIENTE 88: antes salía la clave interna). */
export const BLOQUES_DEL_PANEL: Record<string, string> = {
  kpi_grid: 'datagovernance.widget_kpi_grid',
  health_chart: 'datagovernance.estado_de_salud',
  profit_table: 'datagovernance.rentabilidad_por_proyecto',
  ai_narrative: 'datagovernance.widget_narrativa_ia',
}

/** El bloque guardado en los filtros de una vista o un marcador, si es de los que existen. */
export function bloqueDe(filtros: Record<string, unknown> | null | undefined): string | null {
  const b = filtros?.widget_id
  return typeof b === 'string' && b in BLOQUES_DEL_PANEL ? b : null
}

/** El panel, llevado al bloque de la vista. */
export const rutaDelPanel = (bloque: string | null) => (bloque ? `/executive?bloque=${bloque}` : '/executive')
