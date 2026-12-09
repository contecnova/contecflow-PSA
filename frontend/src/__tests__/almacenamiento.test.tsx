// PENDIENTE 52: Configuración → Empresa → Almacenamiento (destino S3 propio, cifrado y migraciones; docs/ALMACENAMIENTO.md).
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const { api } = vi.hoisted(() => ({
  api: { estado: vi.fn(), guardar: vi.fn(), probar: vi.fn(), migrar: vi.fn(), reanudar: vi.fn() },
}))

vi.mock('../services/api/almacen', () => ({ almacenApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ confirmar: vi.fn(async () => true), pedirTexto: vi.fn() }))
vi.mock('../pages/settings-sections/SettingsAdvancedSections', () => ({
  IntegrationProviderEditor: ({ provider }: { provider: string }) => <div data-testid="editor">{provider}</div>,
}))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import AlmacenamientoSection from '../pages/settings-sections/AlmacenamientoSection'

const MIGRACION = {
  codigo: 'MIG-0001', origen: 'plataforma', destino: 'propio', estado: 'interrumpida', total: 10, copiados: 4,
  omitidos: 0, retenidos: 1, fallidos: 0, hechos: 5, porcentaje: 50, error: 'se cayó el worker',
  created_at: '2026-12-09T10:00:00Z', updated_at: null, terminada_en: null,
}
const ESTADO = {
  modo: 'plataforma', cifrado: 'AES256', modos: ['plataforma', 'propio'], cifrados: ['', 'AES256', 'aws:kms'],
  destino: [], completo: true, verificado_en: '2026-12-09T09:00:00Z', verificacion_ok: true, verificacion_detalle: null,
  migraciones: [MIGRACION],
}

const envolver = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><AlmacenamientoSection /></MemoryRouter>
  </QueryClientProvider>,
)

describe('Almacenamiento (PENDIENTE 52)', () => {
  beforeEach(() => Object.values(api).forEach(f => f.mockReset()))

  it('muestra el destino, la prueba, el modo y la migración por su código (nunca un id) y deja reanudarla', async () => {
    api.estado.mockResolvedValue(ESTADO)
    api.reanudar.mockResolvedValue({ ...MIGRACION, estado: 'pendiente' })
    envolver()
    expect(await screen.findByText('MIG-0001')).toBeTruthy()
    expect(screen.getByTestId('editor').textContent).toBe('almacen_empresa')
    expect(screen.getByText(/almacen.prueba_ok/)).toBeTruthy()
    expect(screen.getByText('almacen.estado_interrumpida')).toBeTruthy()
    expect(screen.getByText(/5\/10/)).toBeTruthy()
    fireEvent.click(screen.getByText('almacen.reanudar'))
    await waitFor(() => expect(api.reanudar).toHaveBeenCalledWith('MIG-0001'))
  })

  it('cambiar a propio y migrar llaman a la API; con una migración abierta no se puede lanzar otra', async () => {
    api.estado.mockResolvedValue({ ...ESTADO, migraciones: [] })
    api.guardar.mockResolvedValue({ ...ESTADO, modo: 'propio', migraciones: [] })
    api.migrar.mockResolvedValue({ ...MIGRACION, estado: 'pendiente' })
    envolver()
    fireEvent.click(await screen.findByText('almacen.modo_propio'))
    await waitFor(() => expect(api.guardar).toHaveBeenCalledWith({ modo: 'propio' }))
    fireEvent.click(screen.getByText('almacen.migrar_a_propio'))
    await waitFor(() => expect(api.migrar).toHaveBeenCalledWith('propio'))
  })

  it('con una migración en curso los botones de migrar quedan desactivados', async () => {
    api.estado.mockResolvedValue({ ...ESTADO, migraciones: [{ ...MIGRACION, estado: 'en_curso', error: null }] })
    envolver()
    const boton = (await screen.findByText('almacen.migrar_a_propio')).closest('button') as HTMLButtonElement
    expect(boton.disabled).toBe(true)
  })
})
