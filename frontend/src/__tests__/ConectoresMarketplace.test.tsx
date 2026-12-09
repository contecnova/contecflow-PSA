// PENDIENTE 42 (09-12-2026): pestaña «Mercado de conectores» de Enterprise.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const { api } = vi.hoisted(() => {
  const nombres = ['catalogo', 'instalaciones', 'instalar', 'desinstalar', 'config', 'guardarConfig', 'probar',
    'sincronizar', 'registros']
  return { api: Object.fromEntries(nombres.map(n => [n, vi.fn()])) as Record<string, ReturnType<typeof vi.fn>> }
})
vi.mock('../services/api/conectoresMarketplace', () => ({ conectoresMarketplaceApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn(), info: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ openConfirmGlobal: vi.fn() }))
vi.mock('../i18n/AppLangContext', () => ({
  useAppLang: () => ({ t: (k: string, p?: Record<string, unknown>) => (p ? `${k}:${JSON.stringify(p)}` : k) }),
}))

import { MarketplaceTab } from '../pages/EnterpriseMarketplace'

const BAMBOO = {
  id: 'uuid-conector-1', name: 'BambooHR', slug: 'bamboohr', category: 'hris', description: 'Imports employees',
  is_certified: true, is_installed: true, con_codigo: true, entidades: ['persona', 'ausencia'], sentidos: ['inbound'],
  campos: [{ clave: 'subdominio', obligatorio: true, secreto: false, tipo: 'texto', opciones: [], defecto: null },
    { clave: 'api_key', obligatorio: true, secreto: true, tipo: 'texto', opciones: [], defecto: null }],
}
const HUBSPOT = { ...BAMBOO, id: 'uuid-2', name: 'HubSpot CRM', slug: 'hubspot', con_codigo: false, campos: [] }
const INST = { id: 'uuid-inst-9', name: 'RR. HH.', connector_slug: 'bamboohr', connector_name: 'BambooHR',
  sync_direction: 'inbound', sync_frequency: 'daily', is_enabled: true, last_sync_at: null, last_sync_status: 'ok',
  last_sync_records: 3, last_error: null }

const pintar = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MarketplaceTab />
  </QueryClientProvider>,
)

describe('Mercado de conectores', () => {
  beforeEach(() => {
    Object.values(api).forEach(f => f.mockReset())
    api.catalogo.mockResolvedValue([BAMBOO, HUBSPOT])
    api.instalaciones.mockResolvedValue([INST])
    api.config.mockResolvedValue({ nombre: 'RR. HH.', conector: 'bamboohr', conector_nombre: 'BambooHR',
      campos: [{ ...BAMBOO.campos[0], valor: 'acme', puesto: true }, { ...BAMBOO.campos[1], valor: null, puesto: true }],
      entidades: ['persona', 'ausencia'], sentidos: ['inbound'], sync_direction: 'inbound', sync_frequency: 'daily', con_codigo: true })
  })

  it('solo ofrece conectores con código y nunca enseña identificadores', async () => {
    pintar()
    expect(await screen.findByText('RR. HH. · BambooHR')).toBeTruthy()
    expect(screen.queryByText('HubSpot CRM')).toBeNull()
    expect(document.body.textContent).not.toMatch(/uuid-/)
  })

  it('prueba y sincroniza la instalación', async () => {
    api.probar.mockResolvedValue({ ok: true, verificado: 'credencial_y_uso' })
    api.sincronizar.mockResolvedValue({ ok: true, entidades: { persona: { leidos: 1, nuevos: 1, cambiados: 0, borrados: 0 } } })
    pintar()
    fireEvent.click(await screen.findByText('pagina_ent.mk_probar'))
    await waitFor(() => expect(api.probar).toHaveBeenCalledWith('uuid-inst-9'))
    fireEvent.click(screen.getByText('pagina_ent.mk_sincronizar'))
    await waitFor(() => expect(api.sincronizar).toHaveBeenCalledWith('uuid-inst-9'))
  })

  it('configurar no rellena el secreto guardado y lo manda vacío para conservarlo', async () => {
    api.guardarConfig.mockResolvedValue({})
    pintar()
    fireEvent.click(await screen.findByLabelText(/pagina_ent.mk_configurar/))
    expect(await screen.findByText('pagina_ent.mk_secreto_puesto')).toBeTruthy()
    fireEvent.click(screen.getByText('pagina_ent.guardar_integracion'))
    await waitFor(() => expect(api.guardarConfig).toHaveBeenCalledWith('uuid-inst-9', { subdominio: 'acme', api_key: '' }))
  })
})
