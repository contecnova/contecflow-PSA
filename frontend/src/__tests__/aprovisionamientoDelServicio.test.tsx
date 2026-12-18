// PENDIENTE 90 (18-12-2026): Configuración › Service desk › Catálogo › aprovisionamiento de un servicio.
import { vi, describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({
  provisioning: vi.fn(() => Promise.resolve({ data: { service_item_id: '9f3c-uuid', step_types: ['comment', 'status_change', 'terraform'],
    config: { enabled: false, notify_on_provision: true, notes: 'n', steps: [{ type: 'terraform', workspace: 'w' }] } } })),
  saveProvisioning: vi.fn(() => Promise.resolve({ data: { status: 'saved' } })),
}))
vi.mock('../services/api', () => ({ sdCatalogApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))

import AprovisionamientoDelServicio from '../pages/service-desk/AprovisionamientoDelServicio'

describe('Catálogo › aprovisionamiento', () => {
  it('conserva el paso externo, añade un comentario y guarda sin enseñar identificadores', async () => {
    render(<QueryClientProvider client={new QueryClient()}>
      <AprovisionamientoDelServicio servicio={{ id: '9f3c-uuid', name: 'Alta de cuenta' }} onClose={vi.fn()} />
    </QueryClientProvider>)
    await screen.findByText('sd_cfg.aprov_paso_externo')
    expect(document.body.textContent).not.toContain('9f3c-uuid')
    // Solo se ofrecen los tipos del servidor que tienen campos aquí.
    const nuevo = screen.getByLabelText('sd_cfg.aprov_nuevo_paso') as HTMLSelectElement
    expect([...nuevo.options].map(o => o.value).filter(Boolean)).toEqual(['comment', 'status_change'])
    fireEvent.change(nuevo, { target: { value: 'comment' } })
    fireEvent.click(screen.getByText('sd_cfg.aprov_anadir'))
    fireEvent.change(screen.getByLabelText('sd_cfg.aprov_comentario'), { target: { value: 'Cuenta creada' } })
    fireEvent.click(screen.getByLabelText(/sd_cfg\.aprov_activo/))
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.saveProvisioning).toHaveBeenCalledWith('9f3c-uuid', {
      enabled: true, notify_on_provision: true, notes: 'n',
      steps: [{ type: 'terraform', workspace: 'w' }, { type: 'comment', content: 'Cuenta creada' }],
    }))
  })
})
