import { describe, it, expect } from 'vitest'
import { formatearMoneda, fmtCurrency } from '../utils/helpers'

describe('formatearMoneda: opción decimales', () => {
  it('USD de IA con 4 decimales fijos', () => {
    expect(formatearMoneda(0.0123, 'USD', { decimales: 4 })).toMatch(/0[.,]0123/)
    expect(formatearMoneda(1, 'USD', { decimales: 4 })).toMatch(/1[.,]0000/)
  })
  it('sin decimales: 0', () => {
    expect(formatearMoneda(1234.56, 'EUR', { decimales: 0 })).not.toMatch(/[.,]56/)
  })
  // PENDIENTE 70 (10-12-2026): antes este test fijaba que sin moneda no se pintaba símbolo
  // (69 llamadas así). Ahora la moneda es obligatoria: el importe sale con la que se da,
  // redondeado a unidades. El vigilante de las llamadas es importesConMoneda.test.ts.
  it('fmtCurrency pinta la moneda que se le da, sin decimales', () => {
    expect(fmtCurrency(1234.56, 'USD')).toMatch(/\$/)
    expect(fmtCurrency(1234.56, 'EUR')).not.toMatch(/[.,]56/)
  })
})
