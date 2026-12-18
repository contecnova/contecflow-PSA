// PENDIENTE 90 (18-12-2026): el flujo de automatización (nombre, estado y reintentos de cada paso) se edita desde Enterprise → Webhooks.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({ update: vi.fn(), updateRetries: vi.fn() }))
vi.mock('../services/api', () => ({ autoWorkflowsApi: api }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))

import EditarFlujo from '../components/enterprise/EditarFlujo'
import type { FlujoDeAutomatizacion } from '../services/api/tipos'

const FLUJO = {
  id: 'wf-1', name: 'Alta de empleado', description: '', status: 'draft', is_global: true, trigger_type: 'manual',
  run_count: 0, success_count: 0, error_count: 0,
  steps: [
    { id: 'p2', order: 1, step_type: 'action', name: null, config: {} },
    { id: 'p1', order: 0, step_type: 'action', name: 'Crear cuenta', config: { retry: { max_retries: 1, delay_seconds: 5, backoff: 'linear' } } },
  ],
} as FlujoDeAutomatizacion

const pintar = (onClose = vi.fn()) => render(
  <QueryClientProvider client={new QueryClient()}><EditarFlujo flujo={FLUJO} onClose={onClose} /></QueryClientProvider>)

describe('Editar un flujo de automatización', () => {
  beforeEach(() => { api.update.mockResolvedValue({ data: {} }); api.updateRetries.mockResolvedValue({ data: {} }) })

  it('guarda nombre y estado, y solo los reintentos del paso que cambia', async () => {
    const onClose = vi.fn()
    pintar(onClose)
    // Pasos en su orden; el que no tiene nombre se nombra por su posición (nunca por su identificador).
    expect(screen.getByText('Crear cuenta')).toBeInTheDocument()
    expect(screen.getByText('pagina_ent.flujo_paso_n')).toBeInTheDocument()
    expect(screen.queryByText('p2')).toBeNull()
    fireEvent.change(screen.getByLabelText(/pagina_ent\.nombre/), { target: { value: 'Alta de persona' } })
    fireEvent.change(screen.getByLabelText('pagina_ent.flujo_estado'), { target: { value: 'active' } })
    fireEvent.change(screen.getAllByLabelText('pagina_ent.flujo_reintentos')[1], { target: { value: '3' } })
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(api.update).toHaveBeenCalledWith('wf-1', { name: 'Alta de persona', description: null, status: 'active' })
    expect(api.updateRetries).toHaveBeenCalledTimes(1)
    expect(api.updateRetries).toHaveBeenCalledWith('wf-1', 'p2', { max_retries: 3, delay_seconds: 0, backoff: 'none' })
  })

  it('fuera de los topes del servidor no deja guardar', () => {
    pintar()
    fireEvent.change(screen.getAllByLabelText('pagina_ent.flujo_espera')[0], { target: { value: '500' } })
    expect(screen.getByText('common.save').closest('button')).toBeDisabled()
  })
})
