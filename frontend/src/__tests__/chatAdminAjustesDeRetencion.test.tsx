// PENDIENTE 90 (18-12-2026): Administración del chat › Retención edita los meses por defecto y el tope de la empresa.
import { vi, describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({
  getRetentionSettings: vi.fn(() => Promise.resolve({ default_months: 12, max_months: 60 })),
  saveRetentionSettings: vi.fn(() => Promise.resolve({ default_months: 24, max_months: 60 })),
}))
vi.mock('../services/collaborationApi', () => ({ collabApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))

import AjustesDeRetencion from '../components/chat-admin/AjustesDeRetencion'

describe('Chat › ajustes de retención', () => {
  it('carga los valores, solo deja guardar si cambian y manda números', async () => {
    render(<QueryClientProvider client={new QueryClient()}><AjustesDeRetencion /></QueryClientProvider>)
    const porDefecto = await screen.findByLabelText(/chat_admin\.meses_por_defecto/) as HTMLInputElement
    expect(porDefecto.value).toBe('12')
    const guardar = screen.getByText('common.save').closest('button')!
    expect(guardar).toBeDisabled()
    fireEvent.change(porDefecto, { target: { value: '24' } })
    fireEvent.click(guardar)
    await waitFor(() => expect(api.saveRetentionSettings).toHaveBeenCalledWith({ default_months: 24, max_months: 60 }))
  })
})
