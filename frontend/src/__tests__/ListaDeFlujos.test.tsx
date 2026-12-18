// PENDIENTE 90 (18-12-2026): lista de todos los flujos de automatización de la empresa en Enterprise → Webhooks.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({ list: vi.fn(), run: vi.fn(), delete: vi.fn(), executions: vi.fn(), update: vi.fn(), updateRetries: vi.fn() }))
const permiso = vi.hoisted(() => ({ si: true }))
const confirmar = vi.hoisted(() => vi.fn((o: { onConfirm: () => void }) => o.onConfirm()))
vi.mock('../services/api', () => ({ autoWorkflowsApi: api }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ openConfirmGlobal: confirmar }))
vi.mock('../permisos/usePermiso', () => ({ usePermiso: () => permiso.si }))

import ListaDeFlujos from '../components/enterprise/ListaDeFlujos'

const FLUJOS = [
  { id: 'wf-1', name: 'Alta de pedidos', status: 'active', is_global: true, trigger_type: 'manual', run_count: 2, success_count: 2,
    error_count: 0, last_run_at: '2026-12-18 10:30', webhooks: ['Tienda web'],
    steps: [{ id: 'p1', order: 0, step_type: 'action', name: 'Crear', config: {} }] },
  { id: 'wf-2', name: 'Flujo suelto', status: 'draft', is_global: true, trigger_type: 'manual', run_count: 0, success_count: 0,
    error_count: 0, last_run_at: null, webhooks: [], steps: [] },
]

const pintar = () => render(<QueryClientProvider client={new QueryClient()}><ListaDeFlujos /></QueryClientProvider>)

describe('Lista de flujos de automatización', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    permiso.si = true
    api.list.mockResolvedValue({ data: FLUJOS })
    api.run.mockResolvedValue({ data: { ok: true, processed: 1, errors: 0 } })
    api.delete.mockResolvedValue({ data: { ok: true } })
    api.executions.mockResolvedValue({ data: [] })
  })

  it('enseña todos los flujos, también el que no dispara ningún webhook, sin identificadores', async () => {
    pintar()
    expect(await screen.findByText('Alta de pedidos')).toBeInTheDocument()
    expect(screen.getByText('Flujo suelto')).toBeInTheDocument()
    expect(screen.getByText('Tienda web')).toBeInTheDocument()
    expect(screen.getByText('pagina_ent.flujos_sin_webhook')).toBeInTheDocument()
    expect(screen.getByText('pagina_ent.flujos_nunca')).toBeInTheDocument()
    expect(screen.queryByText('wf-1')).toBeNull()
  })

  it('ejecutar, historial y borrar llaman al servidor con el flujo de la fila', async () => {
    pintar()
    await screen.findByText('Alta de pedidos')
    fireEvent.click(screen.getAllByLabelText('pagina_ent.flujos_ejecutar_aria')[0])
    await waitFor(() => expect(api.run).toHaveBeenCalledWith('wf-1'))
    fireEvent.click(screen.getAllByLabelText('pagina_ent.flujos_borrar_aria')[1])
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith('wf-2'))
    expect(confirmar).toHaveBeenCalledTimes(2)
    fireEvent.click(screen.getAllByLabelText('pagina_ent.flujos_historial_aria')[0])
    await waitFor(() => expect(api.executions).toHaveBeenCalledWith('wf-1'))
    expect(await screen.findByText('pagina_ent.flujos_historial_vacio')).toBeInTheDocument()
  })

  it('sin la capacidad no pide nada ni pinta nada', () => {
    permiso.si = false
    const { container } = pintar()
    expect(container).toBeEmptyDOMElement()
    expect(api.list).not.toHaveBeenCalled()
  })
})
