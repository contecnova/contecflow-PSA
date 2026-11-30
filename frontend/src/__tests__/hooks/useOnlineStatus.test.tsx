import { describe, it, expect, vi, afterEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'

vi.mock('../../services/offlineQueue', () => ({ pendingCount: () => Promise.resolve(0) }))

import { useOnlineStatus } from '../../hooks/useOnlineStatus'
import useOfflineSync from '../../hooks/useOfflineSync'

function ponerRed(online: boolean) {
  Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => online })
  window.dispatchEvent(new Event(online ? 'online' : 'offline'))
}

afterEach(() => { ponerRed(true) })

describe('useOnlineStatus (fuente única del estado de red)', () => {
  it('sigue los eventos online/offline', () => {
    const { result } = renderHook(() => useOnlineStatus())
    expect(result.current).toBe(true)
    act(() => ponerRed(false))
    expect(result.current).toBe(false)
    act(() => ponerRed(true))
    expect(result.current).toBe(true)
  })

  it('useOfflineSync reutiliza la misma fuente', () => {
    const { result } = renderHook(() => useOfflineSync(60000))
    expect(result.current.isOnline).toBe(true)
    act(() => ponerRed(false))
    expect(result.current.isOnline).toBe(false)
  })
})
