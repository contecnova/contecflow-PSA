// PENDIENTE 62 (10-12-2026, visto con los E2E): la marca «elegido a mano sin llegar al servidor» se borraba solo al
// volver a cargar las preferencias; con la pestaña cerrada antes, la siguiente pestaña pisaba el idioma del servidor
// con un valor viejo. Ahora se borra en cuanto el servidor confirma el guardado.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const h = vi.hoisted(() => ({
  get: vi.fn(),
  patch: vi.fn(),
}))
vi.mock('../../services/api', () => ({ default: { get: h.get, patch: h.patch } }))
vi.mock('../../context/AuthContext', () => ({ useAuth: () => ({ user: { id: 'u1' } }) }))

import { useUserPreferences } from '../useUserPreferences'
import { ELEGIDO_KEY } from '../../i18n/AppLangContext'

function envoltorio() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return ({ children }: { children: ReactNode }) => <QueryClientProvider client={qc}>{children}</QueryClientProvider>
}

beforeEach(() => {
  localStorage.clear()
  h.get.mockReset().mockResolvedValue({ data: { language: 'zh', theme_mode: 'freight' } })
  h.patch.mockReset().mockResolvedValue({ data: {} })
})

describe('idioma elegido a mano', () => {
  it('la marca se borra en cuanto el servidor confirma el idioma guardado', async () => {
    const { result } = renderHook(() => useUserPreferences(), { wrapper: envoltorio() })
    await waitFor(() => expect(result.current.prefs.language).toBe('zh'))
    vi.useFakeTimers()
    try {
      localStorage.setItem(ELEGIDO_KEY, 'es')          // lo que hace setLang al elegir
      act(() => result.current.save({ language: 'es' }))
      await act(async () => { await vi.runAllTimersAsync() })
    } finally {
      vi.useRealTimers()
    }
    await waitFor(() => expect(h.patch).toHaveBeenCalledWith('/users/me/preferences', { language: 'es' }))
    await waitFor(() => expect(localStorage.getItem(ELEGIDO_KEY)).toBeNull())
  })

  it('una elección más nueva que la guardada no se pierde: llega también al servidor', async () => {
    const { result } = renderHook(() => useUserPreferences(), { wrapper: envoltorio() })
    await waitFor(() => expect(result.current.prefs.language).toBe('zh'))
    vi.useFakeTimers()
    try {
      act(() => result.current.save({ language: 'es' }))
      localStorage.setItem(ELEGIDO_KEY, 'en')          // elegida después, aún sin guardar
      await act(async () => { await vi.runAllTimersAsync() })
    } finally {
      vi.useRealTimers()
    }
    await waitFor(() => expect(h.patch).toHaveBeenCalledWith('/users/me/preferences', { language: 'es' }))
    // La marca 'en' no se borra por el guardado de 'es'; al recargar las preferencias manda y se guarda.
    await waitFor(() => expect(h.patch).toHaveBeenCalledWith('/users/me/preferences', { language: 'en' }))
  })
})
