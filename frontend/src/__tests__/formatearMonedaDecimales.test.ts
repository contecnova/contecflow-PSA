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
  it('fmtCurrency sin moneda no pone símbolo', () => {
    expect(fmtCurrency(1234, null)).not.toMatch(/[€$]/)
  })
})
