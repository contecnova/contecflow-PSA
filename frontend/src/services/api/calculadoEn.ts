/**
 * PENDIENTE 159 (23-12-2026): la hora en que el servidor calculó un resumen precalculado
 * (`app/services/resumenes_precalculados.py`, cabecera `X-Calculado-En`, expuesta por CORS en `app/main.py`).
 * Sin cabecera (calculado ahora mismo o sin resumen guardado), null: la pantalla no enseña nada.
 */
export const CABECERA_CALCULADO_EN = 'x-calculado-en'

/** Lo que devuelve una llamada con la fecha de cálculo al lado. */
export interface ConCalculo<T> { datos: T; calculadoEn: string | null }

type ConCabeceras = { headers?: unknown }

/** La fecha ISO de la cabecera `X-Calculado-En` de una respuesta de axios, o null. */
export function calculadoEn(r: ConCabeceras | null | undefined): string | null {
  const h = r?.headers as ({ get?: (k: string) => unknown } & Record<string, unknown>) | undefined
  if (!h) return null
  const v = typeof h.get === 'function' ? h.get(CABECERA_CALCULADO_EN) : h[CABECERA_CALCULADO_EN]
  return typeof v === 'string' && v ? v : null
}

/** Los datos (ya desenvueltos por `_core`) y la fecha de cálculo de la cabecera. */
export const conCalculo = <T,>(p: Promise<{ data: unknown } & ConCabeceras>): Promise<ConCalculo<T>> =>
  p.then(r => ({ datos: r.data as T, calculadoEn: calculadoEn(r) }))
