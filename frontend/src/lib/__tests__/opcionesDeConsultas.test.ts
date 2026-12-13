// Valores por defecto de react-query (PENDIENTE 78, 13-12-2026).
import { describe, it, expect } from 'vitest'
import { OPCIONES_DE_CONSULTAS, reintentarConsulta } from '../opcionesDeConsultas'
import { GC_DEFAULT_MS, STALE_DEFAULT_MS } from '../../constants/timings'

const http = (status: number) => ({ response: { status } })

describe('opcionesDeConsultas', () => {
  it('un 4xx no se reintenta; red caída, 5xx, 408 y 429 sí, una vez', () => {
    for (const s of [400, 401, 403, 404, 409, 422]) expect(reintentarConsulta(0, http(s))).toBe(false)
    for (const e of [http(500), http(502), http(503), http(408), http(429), new Error('Network Error'), null]) {
      expect(reintentarConsulta(0, e)).toBe(true)
      expect(reintentarConsulta(1, e)).toBe(false)
    }
  })

  it('lo recién pedido no se repite al cambiar de pantalla o de pestaña y lo visitado se queda en caché', () => {
    expect(OPCIONES_DE_CONSULTAS.staleTime).toBe(STALE_DEFAULT_MS)
    expect(STALE_DEFAULT_MS).toBeGreaterThanOrEqual(60_000)
    expect(OPCIONES_DE_CONSULTAS.gcTime).toBe(GC_DEFAULT_MS)
    expect(GC_DEFAULT_MS).toBeGreaterThan(STALE_DEFAULT_MS)
    expect(OPCIONES_DE_CONSULTAS.retry).toBe(reintentarConsulta)
  })
})
