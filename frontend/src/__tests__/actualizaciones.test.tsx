// PENDIENTE 53: Configuración → Sistema → Actualizaciones y aviso de versión nueva (solo superadmin de plataforma).
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const { api, estado, dialogo } = vi.hoisted(() => ({
  api: { estado: vi.fn(), aviso: vi.fn(), proponer: vi.fn(), aprobar: vi.fn(), rechazar: vi.fn() },
  estado: { superadmin: true },
  dialogo: { texto: 'versión mayor del semestre' as string | null },
}))

vi.mock('../services/api/actualizaciones', () => ({ actualizacionesApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({
  pedirTexto: vi.fn(async () => dialogo.texto), confirmar: vi.fn(async () => true),
}))
vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { role: 'admin' }, puede: (c: string) => c === 'plataforma.actualizaciones' && estado.superadmin }),
}))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import ActualizacionesSection from '../pages/settings-sections/ActualizacionesSection'
import AvisoDeActualizacion from '../components/layout/AvisoDeActualizacion'

const SOLICITUD = {
  codigo: 'ACT-0001', desde: 'v1.0.0', hasta: 'v2.0.0', motivo: 'versión mayor', referencia_cab: null, estado: 'propuesta',
  propuesta_por_nombre: 'Ana Pérez', propuesta_el: '2026-12-09T10:00:00Z', aprobada_por_nombre: null, aprobada_el: null,
  comentario: null, pasos: [], resultado: null,
}
const ESTADO = {
  instalada: 'v1.0.0', historial: [], consultado_el: '2026-12-09T10:00:00Z', error_origen: null,
  plan: { instalada: 'v1.0.0', ultima: 'v3.0.0', permitidas: ['v1.1.0', 'v2.0.0'], recomendada: 'v2.0.0', hay_nueva: true,
    fuera_de_n1: true, mayores_intermedias: [2], pasos_hasta_la_ultima: 2 },
  publicadas: [
    { version: 'v3.0.0', fecha: '2026-12-01', notas: '## Novedades', permitida: false, instalada: false },
    { version: 'v2.0.0', fecha: '2026-06-01', notas: 'Mejoras', permitida: true, instalada: false },
    { version: 'v1.0.0', fecha: '2026-01-01', notas: '', permitida: false, instalada: true },
  ],
  solicitudes: [], ejecutor: 'anfitrion', modo: 'docker', origen: 'github', exigir_cab: false,
}

const envolver = (nodo: React.ReactNode) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter>{nodo}</MemoryRouter>
  </QueryClientProvider>,
)

describe('Actualizaciones (PENDIENTE 53)', () => {
  beforeEach(() => {
    Object.values(api).forEach(f => f.mockReset())
    estado.superadmin = true
    dialogo.texto = 'versión mayor del semestre'
  })

  it('muestra la instalada, el aviso de obligatoriedad y solo deja proponer las permitidas (N-1)', async () => {
    api.estado.mockResolvedValue(ESTADO)
    api.proponer.mockResolvedValue(SOLICITUD)
    envolver(<ActualizacionesSection />)
    expect(await screen.findByText(/actualizaciones.instalada/)).toBeTruthy()
    expect(screen.getByText(/actualizaciones.aviso_obligatoria/)).toBeTruthy()
    const proponer = screen.getAllByRole('button', { name: 'actualizaciones.proponer' })
    expect(proponer).toHaveLength(1) // solo la v2.0.0: la 3 exige pasar antes por la 2
    fireEvent.click(proponer[0])
    await waitFor(() => expect(api.proponer).toHaveBeenCalledWith('v2.0.0', 'versión mayor del semestre', null))
  })

  it('aprobar y rechazar por código, sin identificadores en pantalla', async () => {
    api.estado.mockResolvedValue({ ...ESTADO, solicitudes: [SOLICITUD] })
    api.aprobar.mockResolvedValue({ ...SOLICITUD, estado: 'aprobada' })
    const { container } = envolver(<ActualizacionesSection />)
    expect(await screen.findByText('ACT-0001')).toBeTruthy()
    expect(screen.getByText('Ana Pérez')).toBeTruthy()
    expect(container.textContent).not.toMatch(/[0-9a-f]{8}-[0-9a-f]{4}-/)
    // Con una solicitud abierta no se puede proponer otra.
    expect((screen.getByRole('button', { name: 'actualizaciones.proponer' }) as HTMLButtonElement).disabled).toBe(true)
    dialogo.texto = 'visto en el comité'
    fireEvent.click(screen.getByRole('button', { name: 'actualizaciones.aprobar' }))
    await waitFor(() => expect(api.aprobar).toHaveBeenCalledWith('ACT-0001', 'visto en el comité'))
  })

  it('el aviso solo aparece a quien puede actualizar y si hay versión nueva', async () => {
    api.aviso.mockResolvedValue({ instalada: 'v1.0.0', hay_nueva: true, obligatoria: true, ultima: 'v3.0.0', recomendada: 'v2.0.0' })
    envolver(<AvisoDeActualizacion />)
    expect(await screen.findByText(/actualizaciones.banner_obligatoria/)).toBeTruthy()
    estado.superadmin = false
    api.aviso.mockClear()
    const { container } = envolver(<AvisoDeActualizacion />)
    expect(container.textContent).toBe('')
    expect(api.aviso).not.toHaveBeenCalled()
  })
})
