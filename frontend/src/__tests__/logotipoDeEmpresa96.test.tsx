// PENDIENTE 96: Ajustes › Marca — logotipo de la empresa (subir, ver y quitar) y su sitio en la cabecera.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const { api } = vi.hoisted(() => ({
  api: { branding: vi.fn(), saveBranding: vi.fn(), resetBranding: vi.fn(), subirLogotipo: vi.fn(), quitarLogotipo: vi.fn() },
}))

vi.mock('../services/api', async (original) => ({ ...(await original<Record<string, unknown>>()), settingsApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ confirmar: vi.fn(async () => true), pedirTexto: vi.fn() }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { role: 'admin', organization_id: 'org-1' } }) }))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import MarcaSection from '../pages/settings-sections/MarcaSection'
import { srcDeLaApi } from '../services/api/urls'

const BASE = { app_name: 'Acme', primary_color: '#112233', accent_color: '#445566', text_color: '#ffffff', is_default: false,
  logotipo_max_mb: 2, logotipo_tipos: 'image/jpeg,image/png,image/webp' }

const envolver = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><MarcaSection /></MemoryRouter>
  </QueryClientProvider>,
)

describe('Logotipo de la empresa (PENDIENTE 96)', () => {
  beforeEach(() => Object.values(api).forEach(f => f.mockReset()))

  it('sin logotipo: lo dice, enseña el máximo del ajuste y sube el fichero elegido', async () => {
    api.branding.mockResolvedValue({ data: { ...BASE, tiene_logotipo: false, logotipo_url: null } })
    api.subirLogotipo.mockResolvedValue({ data: {} })
    const { container } = envolver()
    expect(await screen.findByText('marca.logotipo_sin')).toBeTruthy()
    expect(screen.getByText(/marca\.logotipo_ayuda .*"mb":2/)).toBeTruthy()
    expect(screen.queryByText('marca.logotipo_quitar')).toBeNull()
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    expect(input.accept).toBe(BASE.logotipo_tipos)
    const fichero = new File([new Uint8Array([137, 80, 78, 71])], 'logo.png', { type: 'image/png' })
    fireEvent.change(input, { target: { files: [fichero] } })
    await waitFor(() => expect(api.subirLogotipo).toHaveBeenCalledWith('org-1', fichero))
  })

  it('con logotipo: lo enseña por la API (nunca la clave del almacén) y lo quita tras confirmar', async () => {
    const url = '/api/v1/orgs/org-1/branding/logotipo?v=abc123'
    api.branding.mockResolvedValue({ data: { ...BASE, tiene_logotipo: true, logotipo_url: url } })
    api.quitarLogotipo.mockResolvedValue({ data: null })
    envolver()
    const img = await screen.findByAltText('marca.logotipo') as HTMLImageElement
    expect(img.getAttribute('src')).toBe(srcDeLaApi(url))
    expect(screen.getByText('marca.logotipo_cambiar')).toBeTruthy()
    fireEvent.click(screen.getByText('marca.logotipo_quitar'))
    await waitFor(() => expect(api.quitarLogotipo).toHaveBeenCalledWith('org-1'))
  })

  it('srcDeLaApi: la ruta de la API pasa por la base del cliente; un enlace externo, tal cual', () => {
    expect(srcDeLaApi('/api/v1/portal/servicio/marca/logotipo?v=1')).toMatch(/\/portal\/servicio\/marca\/logotipo\?v=1$/)
    expect(srcDeLaApi('https://cdn.example/logo.png')).toBe('https://cdn.example/logo.png')
    expect(srcDeLaApi(null)).toBeUndefined()
  })
})
