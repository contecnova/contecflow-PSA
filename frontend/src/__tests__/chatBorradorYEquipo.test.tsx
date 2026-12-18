// PENDIENTE 90 (18-12-2026): en el chat se guarda el borrador (con espera, sin una llamada por tecla) y se edita el equipo.
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest'
import { render, renderHook, screen, fireEvent, waitFor, act } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({ getDraft: vi.fn(), saveDraft: vi.fn(), updateTeam: vi.fn() }))
vi.mock('../services/collaborationApi', () => ({ collabApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))

import { useBorradorDelChat } from '../hooks/useBorradorDelChat'
import { EditarEquipoModal } from '../pages/chat/FichasDeConversacion'
import { CHAT_DRAFT_SAVE_MS } from '../constants/timings'

describe('Chat › borrador', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.clearAllMocks()
    api.getDraft.mockImplementation((cid: string) => Promise.resolve({ body: cid === 'c1' ? 'a medias' : '' }))
    api.saveDraft.mockResolvedValue({ ok: true })
  })
  afterEach(() => vi.useRealTimers())

  it('recupera lo escrito, guarda una vez por pausa, guarda lo pendiente al cambiar y no guarda tras enviar', async () => {
    const setTexto = vi.fn()
    const { rerender, result } = renderHook(({ conv, texto }) => useBorradorDelChat(conv, texto, setTexto), { initialProps: { conv: 'c1', texto: '' } })
    await act(async () => { await Promise.resolve() })
    expect(setTexto).toHaveBeenCalledWith('a medias')

    // Varias teclas seguidas: ninguna llamada hasta la pausa, y entonces una sola con lo último.
    rerender({ conv: 'c1', texto: 'a medias, h' })
    rerender({ conv: 'c1', texto: 'a medias, ho' })
    rerender({ conv: 'c1', texto: 'a medias, hola' })
    expect(api.saveDraft).not.toHaveBeenCalled()
    act(() => { vi.advanceTimersByTime(CHAT_DRAFT_SAVE_MS) })
    expect(api.saveDraft).toHaveBeenCalledTimes(1)
    expect(api.saveDraft).toHaveBeenCalledWith('c1', 'a medias, hola')

    // Cambiar de conversación con algo pendiente lo guarda al momento.
    rerender({ conv: 'c1', texto: 'otra cosa' })
    rerender({ conv: 'c2', texto: 'otra cosa' })
    expect(api.saveDraft).toHaveBeenLastCalledWith('c1', 'otra cosa')
    await act(async () => { await Promise.resolve() })

    // Enviado: el servidor ya lo borró; vaciar el cuadro no hace otra llamada.
    const antes = api.saveDraft.mock.calls.length
    rerender({ conv: 'c2', texto: 'hola' })
    act(() => { result.current.descartar() })
    rerender({ conv: 'c2', texto: '' })
    act(() => { vi.advanceTimersByTime(CHAT_DRAFT_SAVE_MS * 2) })
    expect(api.saveDraft.mock.calls.length).toBe(antes)
  })

  it('mientras se edita un mensaje enviado no se guarda nada', async () => {
    const { rerender } = renderHook(({ texto, activo }) => useBorradorDelChat('c2', texto, vi.fn(), activo), { initialProps: { texto: '', activo: true } })
    await act(async () => { await Promise.resolve() })
    rerender({ texto: 'mensaje viejo', activo: false })
    rerender({ texto: '', activo: true })
    act(() => { vi.advanceTimersByTime(CHAT_DRAFT_SAVE_MS * 2) })
    expect(api.saveDraft).not.toHaveBeenCalled()
  })
})

describe('Chat › editar equipo', () => {
  it('manda nombre, descripción y privacidad', async () => {
    api.updateTeam.mockResolvedValue({})
    render(<QueryClientProvider client={new QueryClient()}>
      <EditarEquipoModal equipo={{ id: 't1', name: 'General', description: null, is_private: false }} onClose={vi.fn()} />
    </QueryClientProvider>)
    fireEvent.change(screen.getByLabelText('chat.equipo_nombre'), { target: { value: ' Soporte ' } })
    fireEvent.click(screen.getByLabelText(/chat\.equipo_privado/))
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.updateTeam).toHaveBeenCalledWith('t1', { name: 'Soporte', description: null, is_private: true }))
  })
})
