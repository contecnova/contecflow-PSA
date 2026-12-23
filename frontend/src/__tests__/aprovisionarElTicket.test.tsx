// PENDIENTE 90 (18-12-2026): «Aprovisionar» en la ficha del ticket.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({
  provisioning: vi.fn(() => Promise.resolve({ data: { service_item_id: '9f3c-uuid', step_types: [],
    config: { enabled: true, notify_on_provision: true, steps: [{ type: 'comment', content: 'x' }, { type: 'terraform_apply' }] } } })),
  provision: vi.fn(() => Promise.resolve({ data: { status: 'completed', steps_executed: [{ type: 'comment', status: 'ok' }, { type: 'terraform_apply', status: 'error' }] } })),
}))
const avisos = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
const permisos = vi.hoisted(() => ({ admin: true }))
const confirmar = vi.hoisted(() => vi.fn((o: { message: string; onConfirm?: () => void }) => o.onConfirm?.()))
vi.mock('../services/api', () => ({ sdCatalogApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => avisos }))
vi.mock('../context/ConfirmContext', () => ({ openConfirmGlobal: confirmar }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ puede: (c: string) => c === 'sd.administrar' && permisos.admin }) }))
vi.mock('../i18n/AppLangContext', () => ({
  useAppT: () => (k: string, p?: Record<string, unknown>) => (p ? `${k}${JSON.stringify(p)}` : k),
  useAppLang: () => ({ lang: 'es' }),
}))

import AprovisionarElTicket from '../components/servicedesk/AprovisionarElTicket'

const TICKET = { id: 't-uuid-1', number: 'REQ-0042', service_item_id: '9f3c-uuid', service_item_name: 'Alta de cuenta' }
const pintar = (ticket: Omit<typeof TICKET, 'service_item_id'> & { service_item_id: string | null } = TICKET) => render(<QueryClientProvider client={new QueryClient()}><AprovisionarElTicket ticket={ticket} /></QueryClientProvider>)

describe('Ficha del ticket › Aprovisionar', () => {
  beforeEach(() => { vi.clearAllMocks(); permisos.admin = true })

  it('confirma con los pasos, ejecuta y cuenta los que salieron bien y mal, sin enseñar identificadores', async () => {
    pintar()
    fireEvent.click(await screen.findByText('sd_cfg.aprov_ejecutar'))
    const mensaje = String(confirmar.mock.calls[0][0].message)
    expect(mensaje).toContain('Alta de cuenta')
    expect(mensaje).toContain('REQ-0042')
    expect(mensaje).toContain('sd_cfg.aprov_paso.comment')
    await waitFor(() => expect(api.provision).toHaveBeenCalledWith('9f3c-uuid', 't-uuid-1'))
    await waitFor(() => expect(avisos.error).toHaveBeenCalledWith('sd_cfg.aprov_resultado{"ok":1,"mal":1}'))
    expect(mensaje).not.toContain('9f3c-uuid')
    expect(document.body.textContent).not.toContain('t-uuid-1')
  })

  it('no sale sin la capacidad, sin servicio o con el aprovisionamiento apagado', async () => {
    permisos.admin = false
    const { unmount } = pintar()
    expect(screen.queryByText('sd_cfg.aprov_ejecutar')).toBeNull()
    expect(api.provisioning).not.toHaveBeenCalled()
    unmount()

    permisos.admin = true
    pintar({ ...TICKET, service_item_id: null })
    expect(screen.queryByText('sd_cfg.aprov_ejecutar')).toBeNull()
    expect(api.provisioning).not.toHaveBeenCalled()
  })

  it('con el aprovisionamiento apagado no pinta el botón', async () => {
    api.provisioning.mockImplementationOnce(() => Promise.resolve({ data: { service_item_id: '9f3c-uuid', step_types: [],
      config: { enabled: false, notify_on_provision: true, steps: [{ type: 'comment', content: 'x' }] } } }))
    pintar()
    await waitFor(() => expect(api.provisioning).toHaveBeenCalled())
    expect(screen.queryByText('sd_cfg.aprov_ejecutar')).toBeNull()
  })
})
