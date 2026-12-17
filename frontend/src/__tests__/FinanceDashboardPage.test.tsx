// Auditoría 2026-11: el panel de finanzas leía los totales en la raíz (vienen en
// `portfolio`) y la tabla de proyectos `revenue_actual`/`cost_actual`, que no
// existen: ingresos 0 arriba y el presupuesto como ingreso abajo. El pipeline
// leia `value`/`status`, que tampoco vienen.
import { vi, describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const respuestas: Record<string, unknown> = {
  '/profitability/summary': { projects: [], portfolio: { total_revenue: 123456, total_cost: 23456 } },
  '/pipeline': [
    { id: 'o1', stage: 'proposal', expected_revenue: 70000 },
    { id: 'o2', stage: 'won', expected_revenue: 400000 },
    { id: 'o3', stage: 'lost', expected_revenue: 800000 },
  ],
  '/profitability/projects': [
    { project_id: 'p1', project_name: 'ERP Acme', client_name: 'Acme', billing_revenue: 50000,
      internal_cost: 30000, budget_amount: 999999 },
  ],
}

vi.mock('../services/api', () => ({
  default: { get: (url: string) => Promise.resolve({ data: respuestas[url] ?? [] }) },
  unwrapList: (r: { data: unknown }) => r.data,
  currencyApi: { rates: () => Promise.resolve({ data: [] }), upsert: vi.fn() },
  profitabilityApi: {
    summary: () => Promise.resolve({ data: respuestas['/profitability/summary'] }),
    projects: () => Promise.resolve({ data: respuestas['/profitability/projects'] }),
  },
  invoicesApi: { summary: () => Promise.resolve({ data: { by_status: { sent: { count: 2, total: 200 } }, total_paid: 300, total_pending: 100, overdue_amount: 0 } }) },
  // Auditoría 22-11-2026: la página pide el pipeline con `pipelineApi.list` (antes
  // `api.get('/pipeline')`); el mock lo sirve con la misma respuesta.
  pipelineApi: { list: () => Promise.resolve({ data: respuestas['/pipeline'] }) },
  userCostsApi: { summary: () => Promise.resolve({ data: null }) },
}))
// Periodo libre (16-11-2026): el selector pide los límites de la API; sin ellos, los de por defecto.
vi.mock('../services/api/periodo', () => ({ periodoApi: { limites: () => Promise.resolve(null) } }))
vi.mock('../services/api/todasLasPaginas', () => ({ todasLasPaginas: () => Promise.resolve({ data: [] }) }))
// 01-12-2026: las teselas leen `AuthContext` (cifra del catálogo): el mock conserva el resto del módulo.
vi.mock('../context/AuthContext', async (original) => ({
  ...(await original<typeof import('../context/AuthContext')>()),
  useAuth: () => ({ puede: () => true }),
}))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppLang: () => ({ t: (k: string) => k, lang: 'en' }), useAppT: () => (k: string) => k }))

import FinanceDashboardPage from '../pages/FinanceDashboardPage'

// 01-12-2026: las cifras salen con el formato regional activo (no con el idioma de la interfaz):
// «123,456» o «123.456» según la configuración; se compara el número, no el separador.
// PENDIENTE 55 [A4]: los importes llevan la moneda de la empresa (EUR por defecto): «123.456 €» o «€123,456».
const cifra = (n: string) => { const c = n.replace(',', '[.,\u00a0\u202f]'); return new RegExp(`^(€${c}|${c}[\u00a0\u202f ]?€)$`) }

describe('FinanceDashboardPage', () => {
  it('enseña los totales de portfolio y los ingresos facturados de cada proyecto', async () => {
    render(
      <MemoryRouter>
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <FinanceDashboardPage />
        </QueryClientProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText(cifra('123,456'))).toBeTruthy()
    expect(await screen.findByText('ERP Acme')).toBeTruthy()
    expect(screen.getAllByText(cifra('50,000')).length).toBeGreaterThan(0)
    expect(screen.getAllByText(cifra('30,000')).length).toBeGreaterThan(0)
    expect(screen.queryByText(cifra('999,999'))).toBeNull()
    // Pipeline: solo las abiertas (ni ganadas ni perdidas), con `expected_revenue`.
    expect(screen.getAllByText(cifra('70,000')).length).toBeGreaterThan(0)
    expect(screen.getByText('pagina_findash.oportunidades_abiertas_hoy')).toBeTruthy()
  })

  it('pide la rentabilidad con el periodo del selector (90 días por defecto, en la URL)', async () => {
    const api = await import('../services/api')
    const summary = vi.spyOn(api.profitabilityApi, 'summary')
    const projects = vi.spyOn(api.profitabilityApi, 'projects')
    render(
      <MemoryRouter initialEntries={['/finance?periodo=30d']}>
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <FinanceDashboardPage />
        </QueryClientProvider>
      </MemoryRouter>,
    )
    await screen.findByText(cifra('123,456'))
    expect(summary).toHaveBeenCalledWith(expect.objectContaining({ days: 30 }))
    expect(projects).toHaveBeenCalledWith(expect.objectContaining({ days: 30 }))
  })
})
