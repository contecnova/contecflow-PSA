// PENDIENTE 90 (18-12-2026): el asistente de campos dinámicos del alta de ticket edita los campos (PUT /sd/dynamic-forms).
import { vi, describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({ save: vi.fn(() => Promise.resolve({ data: { ok: true } })) }))
vi.mock('../services/api', () => ({ sdDynamicFormsApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))

import EditorDeCamposDinamicos from '../pages/service-desk/EditorDeCamposDinamicos'

const reglas = {
  version: 2, updated_at: '', updated_by: null, cmdb_context_enabled: true, customer_context_enabled: true,
  fields: [
    { id: 'entorno', label: 'Entorno', type: 'select', options: ['pro', 'pre'], visible_when: { field: 'ticket_type', in: ['incident'] } },
    { id: 'notas', label: 'Notas', type: 'textarea' },
  ],
  routing_hints: [{ when: { field: 'impact', equals: 'enterprise' }, set: { priority: 'p2_high' } }],
}

describe('Alta de ticket › campos dinámicos', () => {
  it('cambia etiqueta, opciones y obligatorio, quita un campo y conserva visibilidad y pistas', async () => {
    render(<QueryClientProvider client={new QueryClient()}><EditorDeCamposDinamicos reglas={reglas} /></QueryClientProvider>)
    expect(document.body.textContent).not.toContain('entorno')
    fireEvent.change(screen.getAllByLabelText('createticket.etiqueta_campo_n')[0], { target: { value: 'Entorno afectado' } })
    fireEvent.change(screen.getByLabelText(/createticket\.opciones_campo/), { target: { value: 'pro, pre, des' } })
    fireEvent.click(screen.getAllByLabelText('createticket.campo_obligatorio')[0])
    fireEvent.click(screen.getAllByLabelText('createticket.quitar_campo')[1])
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.save).toHaveBeenCalledWith({
      fields: [{ ...reglas.fields[0], label: 'Entorno afectado', options: ['pro', 'pre', 'des'], required: true }],
      routing_hints: reglas.routing_hints, cmdb_context_enabled: true, customer_context_enabled: true, reason: null,
    }))
  })
})
