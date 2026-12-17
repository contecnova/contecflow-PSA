import { describe, it, expect, vi } from 'vitest'
import {
  debeRefrescar,
  trasEscritura,
  registrarClienteDeConsultas,
  AGRUPAR_ESCRITURAS_MS,
  VENTANA_TRAS_REFRESCO_MS,
} from '../../services/api/refrescoTrasEscritura'

describe('refrescoTrasEscritura', () => {
  it('refresca tras escrituras y no tras lecturas ni rutas excluidas', () => {
    expect(debeRefrescar('post', '/clients')).toBe(true)
    expect(debeRefrescar('PATCH', '/clients/1/contacts/2')).toBe(true)
    expect(debeRefrescar('get', '/clients')).toBe(false)
    expect(debeRefrescar('post', '/auth/login')).toBe(false)
    expect(debeRefrescar('post', '/translation/messages')).toBe(false)
    expect(debeRefrescar(undefined, '/clients')).toBe(false)
  })

  it('agrupa varias escrituras seguidas en un solo refresco', () => {
    vi.useFakeTimers()
    const invalidateQueries = vi.fn()
    registrarClienteDeConsultas({ invalidateQueries } as never)
    trasEscritura('post', '/clients')
    trasEscritura('put', '/clients/1')
    trasEscritura('get', '/clients')
    vi.advanceTimersByTime(AGRUPAR_ESCRITURAS_MS)
    expect(invalidateQueries).toHaveBeenCalledTimes(1)
    expect(invalidateQueries).toHaveBeenCalledWith({ refetchType: 'active' })
    vi.useRealTimers()
  })

  it('un panel con indicadores lentos no entra en bucle (PENDIENTE 89)', () => {
    expect(debeRefrescar('post', '/analitica/metricas/ingresos_cartera/consultar')).toBe(false)
    vi.useFakeTimers()
    const invalidateQueries = vi.fn()
    registrarClienteDeConsultas({ invalidateQueries } as never)
    vi.advanceTimersByTime(VENTANA_TRAS_REFRESCO_MS * 2)
    trasEscritura('post', '/clients')
    vi.advanceTimersByTime(AGRUPAR_ESCRITURAS_MS)
    expect(invalidateQueries).toHaveBeenCalledTimes(1)
    // Sale con el refresco y contesta mucho después: no encadena otro.
    const enElRefresco = Date.now()
    const deLaPersona = enElRefresco - 20
    vi.advanceTimersByTime(VENTANA_TRAS_REFRESCO_MS * 3)
    trasEscritura('post', '/una/lectura/con/post', enElRefresco)
    vi.advanceTimersByTime(AGRUPAR_ESCRITURAS_MS)
    expect(invalidateQueries).toHaveBeenCalledTimes(1)
    // Una escritura que salió antes del refresco sí cuenta, aunque acabe después.
    trasEscritura('put', '/clients/1', deLaPersona - AGRUPAR_ESCRITURAS_MS)
    vi.advanceTimersByTime(AGRUPAR_ESCRITURAS_MS)
    expect(invalidateQueries).toHaveBeenCalledTimes(2)
    vi.useRealTimers()
  })
})
