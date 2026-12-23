// PENDIENTE 159 (23-12-2026): la hora del cálculo de los resúmenes precalculados (cabecera `X-Calculado-En`).
import { describe, it, expect, vi } from 'vitest'
import { render } from '@testing-library/react'

vi.mock('../components/ui/useTextoUi', () => ({
  useTextoUi: () => (k: string, p?: Record<string, string | number>) => (p ? `${k}|${p.fecha}|${p.hace}` : k),
}))

import CalculadoEn from '../components/ui/CalculadoEn'
import { calculadoEn, conCalculo } from '../services/api/calculadoEn'
import { fmtDateTime } from '../utils/helpers'

describe('CalculadoEn', () => {
  it('sin fecha, o con una que no se lee, no pinta nada', () => {
    expect(render(<CalculadoEn fecha={null} />).container.innerHTML).toBe('')
    expect(render(<CalculadoEn />).container.innerHTML).toBe('')
    expect(render(<CalculadoEn fecha="no es fecha" />).container.innerHTML).toBe('')
  })

  it('pinta la fecha y el tiempo relativo con la clave del kit', () => {
    const fecha = new Date(Date.now() - 5 * 60 * 1000).toISOString()
    const { container } = render(<CalculadoEn fecha={fecha} />)
    const nodo = container.querySelector('.ui-calculado-en')
    expect(nodo).not.toBeNull()
    expect(nodo!.textContent).toContain('uikit.calculado_en|')
    expect(nodo!.textContent).toContain(fmtDateTime(fecha))
    expect(nodo!.getAttribute('title')).toBe('uikit.calculado_en_ayuda')
  })
})

describe('calculadoEn (cabecera)', () => {
  it('lee la cabecera con get() de axios o como objeto plano, y null si no viene', () => {
    expect(calculadoEn({ headers: { get: (k: string) => (k === 'x-calculado-en' ? '2026-12-23T10:42:00+00:00' : undefined) } }))
      .toBe('2026-12-23T10:42:00+00:00')
    expect(calculadoEn({ headers: { 'x-calculado-en': '2026-12-23T10:42:00+00:00' } })).toBe('2026-12-23T10:42:00+00:00')
    expect(calculadoEn({ headers: {} })).toBeNull()
    expect(calculadoEn(undefined)).toBeNull()
  })

  it('conCalculo devuelve los datos y la fecha', async () => {
    const r = await conCalculo<number[]>(Promise.resolve({ data: [1, 2], headers: { 'x-calculado-en': '2026-12-23T10:42:00Z' } }))
    expect(r).toEqual({ datos: [1, 2], calculadoEn: '2026-12-23T10:42:00Z' })
  })
})
