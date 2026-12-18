// PENDIENTE 90 (18-12-2026): facturas recurrentes en Facturación (lista, alta, pausar, borrar; sin permiso, sin botones).
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const api = vi.hoisted(() => ({
  recurringInvoicesApi: { list: vi.fn(), opciones: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn() },
  clientsApi: { list: vi.fn() },
  projectsApi: { list: vi.fn() },
  unwrapList: (r: { data?: unknown }) => {
    const d = (r?.data ?? r) as unknown
    return Array.isArray(d) ? d : ((d as { items?: unknown[] })?.items ?? [])
  },
  apiUrl: (r: string) => r,
}))
const permiso = vi.hoisted(() => ({ si: true }))
const confirmar = vi.hoisted(() => vi.fn())
vi.mock('../services/api', () => api)
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ openConfirmGlobal: confirmar }))
vi.mock('../components/fichas/EnlaceAFicha', () => ({
  default: ({ codigo, nombre }: { codigo: string; nombre: string }) => <span><span>{codigo}</span> {nombre}</span>,
}))
vi.mock('../permisos/usePermiso', () => ({ usePermiso: () => permiso.si }))
vi.mock('../hooks/useFormatoMoneda', () => ({
  useFormatoMoneda: () => Object.assign((n: number, op?: { moneda?: string }) => `${n} ${op?.moneda ?? 'EUR'}`, { moneda: 'EUR', simbolo: '€' }),
}))

import FacturasRecurrentes from '../components/invoices/FacturasRecurrentes'

const FILA = {
  id: 'uuid-1', name: 'Mantenimiento', project_id: 'p-uuid', project_code: 'PRJ-0001', project_name: 'Web', contract_id: null,
  frequency: 'monthly', next_date: '2027-01-05', end_date: null, is_active: true, client_name: 'Acme', client_email: null,
  client_vat: null, amount: 1200, tax_rate: 21, total: 1452, currency: 'USD', description: null, payment_terms_days: 30,
  last_generated_at: null, total_generated: 0,
}

const pintar = () => render(
  <MemoryRouter><QueryClientProvider client={new QueryClient()}><FacturasRecurrentes /></QueryClientProvider></MemoryRouter>)

describe('Facturas recurrentes', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    permiso.si = true
    api.recurringInvoicesApi.list.mockResolvedValue({ data: { items: [FILA] } })
    api.recurringInvoicesApi.opciones.mockResolvedValue({ data: {
      frequencies: ['weekly', 'monthly', 'quarterly', 'annually'], currencies: ['EUR', 'USD'], default_currency: 'EUR', default_tax_rate: 21 } })
    api.recurringInvoicesApi.create.mockResolvedValue({ data: FILA })
    api.recurringInvoicesApi.update.mockResolvedValue({ data: FILA })
    api.recurringInvoicesApi.remove.mockResolvedValue({ data: { ok: true } })
    api.clientsApi.list.mockResolvedValue({ data: [{ id: 'c1', name: 'Acme' }] })
    api.projectsApi.list.mockResolvedValue({ data: [] })
  })

  it('lista con cliente, proyecto (código y nombre), importe con moneda y frecuencia traducida, sin identificadores', async () => {
    pintar()
    expect(await screen.findByText('Mantenimiento')).toBeInTheDocument()
    expect(screen.getByText('Acme')).toBeInTheDocument()
    expect(screen.getByText('PRJ-0001')).toBeInTheDocument()
    expect(screen.getByText('1200 USD')).toBeInTheDocument()
    expect(screen.getByText('facturas_recurrentes.freq_monthly')).toBeInTheDocument()
    expect(screen.getByText('facturas_recurrentes.activa')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/uuid/)
    expect(api.recurringInvoicesApi.list).toHaveBeenCalledTimes(1)
  })

  it('alta con las frecuencias y monedas del servidor', async () => {
    api.recurringInvoicesApi.list.mockResolvedValue({ data: { items: [] } })
    pintar()
    fireEvent.click(await screen.findByText('facturas_recurrentes.nueva'))
    const frecuencia = await screen.findByLabelText('facturas_recurrentes.frecuencia') as HTMLSelectElement
    expect(Array.from(frecuencia.options).map(o => o.value)).toEqual(['weekly', 'monthly', 'quarterly', 'annually'])
    expect(frecuencia.value).toBe('monthly')
    fireEvent.change(screen.getByLabelText(/facturas_recurrentes\.nombre/), { target: { value: 'Cuota' } })
    fireEvent.change(screen.getByLabelText(/facturas_recurrentes\.importe/), { target: { value: '99.5' } })
    fireEvent.change(screen.getByLabelText('facturas_recurrentes.moneda'), { target: { value: 'USD' } })
    fireEvent.change(screen.getByRole('textbox', { name: /facturas_recurrentes\.proxima/ }), { target: { value: '02/02/2027' } })
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.recurringInvoicesApi.create).toHaveBeenCalled())
    expect(api.recurringInvoicesApi.create.mock.calls[0][0]).toMatchObject(
      { name: 'Cuota', amount: 99.5, currency: 'USD', frequency: 'monthly', next_date: '2027-02-02', is_active: true })
  })

  it('pausar y borrar con confirmación', async () => {
    pintar()
    fireEvent.click(await screen.findByLabelText('facturas_recurrentes.pausar_x'))
    await waitFor(() => expect(api.recurringInvoicesApi.update).toHaveBeenCalledWith('uuid-1', { is_active: false }))
    fireEvent.click(screen.getByLabelText('facturas_recurrentes.borrar_x'))
    expect(confirmar).toHaveBeenCalled()
    expect(api.recurringInvoicesApi.remove).not.toHaveBeenCalled()
    confirmar.mock.calls[0][0].onConfirm()
    await waitFor(() => expect(api.recurringInvoicesApi.remove).toHaveBeenCalledWith('uuid-1'))
  })

  it('sin permiso no hay botones ni se pide la lista', async () => {
    permiso.si = false
    pintar()
    expect(await screen.findByText('facturas_recurrentes.vacio_titulo')).toBeInTheDocument()
    expect(screen.queryByText('facturas_recurrentes.nueva')).toBeNull()
    expect(api.recurringInvoicesApi.list).not.toHaveBeenCalled()
  })
})
