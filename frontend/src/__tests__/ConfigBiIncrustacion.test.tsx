// PENDIENTE 90 (18-12-2026): la incrustación de indicadores (sitios, orígenes y SSO externo) se edita en Configuración.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({ getConfig: vi.fn(), saveConfig: vi.fn() }))
vi.mock('../services/api', () => ({ biEmbedApi: api }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))

import ConfigBiIncrustacion from '../components/bi/ConfigBiIncrustacion'

const pintar = () => render(<QueryClientProvider client={new QueryClient()}><ConfigBiIncrustacion /></QueryClientProvider>)

describe('Configuración › Incrustación de indicadores', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.getConfig.mockResolvedValue({ data: { allowed_origins: [], csp_frame_ancestors: ['self', 'https://intranet.acme.com'],
      sso_enabled: true, sso_trusted_issuers: [{ issuer: 'https://idp.acme.com', algorithm: 'HS256', secret: '********' }] } })
    api.saveConfig.mockResolvedValue({ data: {} })
  })

  it('«self» es una casilla, el secreto no se enseña y vacío se manda para conservarlo', async () => {
    pintar()
    const sitios = await screen.findByLabelText(/dataplatform\.incr_sitios/) as HTMLTextAreaElement
    expect(sitios.value).toBe('https://intranet.acme.com')
    expect(screen.getByLabelText('dataplatform.incr_propia')).toBeChecked()
    const secreto = screen.getByLabelText(/dataplatform\.incr_secreto/) as HTMLInputElement
    expect(secreto.value).toBe('')
    expect(secreto.placeholder).toBe('dataplatform.incr_secreto_puesto')
    expect(document.body.textContent).not.toContain('********')
    fireEvent.change(sitios, { target: { value: 'https://intranet.acme.com\n  https://*.sharepoint.com  ' } })
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.saveConfig).toHaveBeenCalled())
    expect(api.saveConfig).toHaveBeenCalledWith({
      csp_frame_ancestors: ['self', 'https://intranet.acme.com', 'https://*.sharepoint.com'], allowed_origins: [], sso_enabled: true,
      sso_trusted_issuers: [{ issuer: 'https://idp.acme.com', algorithm: 'HS256', secret: '' }] })
  })

  it('un emisor nuevo necesita nombre y secreto antes de guardar', async () => {
    pintar()
    fireEvent.click(await screen.findByText('dataplatform.incr_anadir_emisor'))
    const guardar = screen.getByText('common.save').closest('button')!
    expect(guardar).toBeDisabled()
    fireEvent.change(screen.getAllByLabelText(/dataplatform\.incr_emisor/)[1], { target: { value: 'https://otro.acme.com' } })
    fireEvent.change(screen.getAllByLabelText(/dataplatform\.incr_secreto/)[1], { target: { value: 'clave' } })
    expect(guardar).not.toBeDisabled()
  })
})
