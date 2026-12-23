// PENDIENTE 139 (22-12-2026): los contadores de la barra superior llegan por el WebSocket de avisos. Con el socket
// abierto no se sondean; con `{type: 'contadores', claves}` se vuelven a pedir solo esas consultas.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const h = vi.hoisted(() => ({ oyente: null as null | ((m: Record<string, unknown>) => void), enVivo: true }))
vi.mock('../hooks/useAvisosEnVivo', () => ({
  default: (_activo: boolean, cb?: (m: Record<string, unknown>) => void) => { h.oyente = cb ?? null; return h.enVivo },
}))

import useContadoresEnVivo from '../hooks/useContadoresEnVivo'
import { queryKeys } from '../constants/queryKeys'
import { POLL_CONTADORES_RESPALDO_MS } from '../constants/timings'

let qc: QueryClient
const envoltorio = ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>

beforeEach(() => { qc = new QueryClient(); h.enVivo = true; h.oyente = null })

describe('useContadoresEnVivo', () => {
  it('con el socket abierto no hay sondeo; caído, el lento de respaldo', () => {
    expect(renderHook(() => useContadoresEnVivo(true), { wrapper: envoltorio }).result.current).toBe(false)
    h.enVivo = false
    expect(renderHook(() => useContadoresEnVivo(true), { wrapper: envoltorio }).result.current).toBe(POLL_CONTADORES_RESPALDO_MS)
  })

  it('un mensaje «contadores» invalida solo las consultas de sus claves', () => {
    const invalidar = vi.spyOn(qc, 'invalidateQueries')
    renderHook(() => useContadoresEnVivo(true), { wrapper: envoltorio })
    act(() => h.oyente?.({ type: 'contadores', claves: ['aprobaciones'] }))
    expect(invalidar).toHaveBeenCalledTimes(1)
    expect(invalidar).toHaveBeenCalledWith({ queryKey: queryKeys.approvals.pendingCount() })
    invalidar.mockClear()
    act(() => h.oyente?.({ type: 'notifications', count: 3 }))
    expect(invalidar).not.toHaveBeenCalled()
  })
})
