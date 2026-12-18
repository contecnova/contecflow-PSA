// PENDIENTE 90 (18-12-2026): canales, formato y webhooks de una entrega de BI se editan en Informes → Programados.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({
  scheduledReportsApi: { list: vi.fn(), create: vi.fn(), delete: vi.fn(), run: vi.fn(), toggle: vi.fn() },
  biDeliveryApi: { get: vi.fn(), update: vi.fn() },
  apiUrl: (r: string) => r,
}))
vi.mock('../services/api', () => api)
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))

import { ScheduledReportsTab } from '../pages/reportes/ReportesProgramados'

const BASE = { metric: null, frequency: 'weekly', recipients: ['ana@acme.com'], include_pdf: false, include_narrative: false,
  day_of_week: 0, day_of_month: null, send_hour: 8, is_active: true, last_run_at: null, last_status: null, last_error: null,
  next_run_at: null, created_at: null }

const pintar = () => render(<QueryClientProvider client={new QueryClient()}><ScheduledReportsTab /></QueryClientProvider>)

describe('Entrega programada de BI en la lista de programados', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.scheduledReportsApi.list.mockResolvedValue({ data: [
      { ...BASE, id: 'r-bi', name: 'Ingresos', report_type: 'informe', informe_clave: 'finance_revenue_by_client' },
      { ...BASE, id: 'r-mail', name: 'Horas', report_type: 'custom', informe_clave: null, metric: 'hours_by_month' },
    ] })
    api.biDeliveryApi.get.mockResolvedValue({ data: { id: 'r-bi', name: 'Ingresos', channels: ['email', 'slack'], export_format: 'xlsx',
      send_only_on_change: false, slack_webhook_puesto: true, teams_webhook_puesto: false } })
    api.scheduledReportsApi.toggle.mockResolvedValue({ data: {} })
    api.biDeliveryApi.update.mockResolvedValue({ data: {} })
  })

  it('edita canales y formato; la URL guardada no se enseña y vacía se conserva', async () => {
    pintar()
    const editar = await screen.findAllByLabelText('settings_sections.editar_x')
    fireEvent.click(editar[0])
    await screen.findByText('reportes_ui.entrega_titulo')
    const slack = screen.getByLabelText(/reportes_ui\.entrega_webhook_slack/) as HTMLInputElement
    expect(slack.value).toBe('')
    expect(slack.placeholder).toBe('reportes_ui.entrega_webhook_puesto')
    fireEvent.click(screen.getByLabelText('reportes_ui.canal_teams'))
    expect(screen.getByLabelText(/reportes_ui\.entrega_webhook_teams/)).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('reportes_ui.entrega_formato'), { target: { value: 'pdf' } })
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.biDeliveryApi.update).toHaveBeenCalled())
    expect(api.scheduledReportsApi.toggle).toHaveBeenCalledWith('r-bi', expect.objectContaining({ name: 'Ingresos' }))
    expect(api.biDeliveryApi.update).toHaveBeenCalledWith('r-bi', { channels: ['email', 'slack', 'teams'], export_format: 'pdf', send_only_on_change: false })
  })

  it('un informe que no es de BI no pide ni manda la entrega', async () => {
    pintar()
    const editar = await screen.findAllByLabelText('settings_sections.editar_x')
    fireEvent.click(editar[1])
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.scheduledReportsApi.toggle).toHaveBeenCalled())
    expect(api.biDeliveryApi.get).not.toHaveBeenCalled()
    expect(api.biDeliveryApi.update).not.toHaveBeenCalled()
    expect(screen.queryByText('reportes_ui.entrega_titulo')).toBeNull()
  })
})
