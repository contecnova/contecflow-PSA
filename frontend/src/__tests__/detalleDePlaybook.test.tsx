// 21-12-2026 (usuario: «no puedo acceder a los playbooks, no puedo acceder al detalle»): cada playbook se abre en su
// detalle (condiciones y pasos), también los de serie y para quien no puede editarlos.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const api = vi.hoisted(() => ({
  config: vi.fn(), estadisticas: vi.fn(), ejecuciones: vi.fn(), playbooks: vi.fn(),
  borrarPlaybook: vi.fn(), crearPlaybook: vi.fn(), editarPlaybook: vi.fn(), decidir: vi.fn(),
}))
const auth = vi.hoisted(() => ({ admin: false }))
vi.mock('../services/api/serviceDeskMercado', () => ({ agenteAutonomoApi: new Proxy(api, { get: (o, k) => (o as Record<string | symbol, unknown>)[k] ?? vi.fn().mockResolvedValue({}) }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ puede: () => auth.admin }) }))

import AgenteAutonomoPanel from '../components/servicedesk/AgenteAutonomoPanel'

const DE_SERIE = {
  id: 'pw_reset', name: 'Password reset', playbook_type: 'pw_reset', description: null, source: 'builtin', enabled: true,
  steps: [{ type: 'comment', content: 'Enlace de autoservicio' }, { type: 'resolve', content: '' }],
  conditions: { trigger_keywords: ['contraseña', 'password'], trigger_categories: ['acceso'], max_priority: 'p3_medium', auto_resolve: true },
}
const PROPIO = { ...DE_SERIE, id: 'pb-9', name: 'VPN caída', playbook_type: 'custom', source: 'custom', description: 'Para la VPN' }

const pintar = () => render(<QueryClientProvider client={new QueryClient()}><AgenteAutonomoPanel /></QueryClientProvider>)

describe('Detalle de un playbook', () => {
  beforeEach(() => {
    api.playbooks.mockResolvedValue([DE_SERIE, PROPIO])
    api.ejecuciones.mockResolvedValue({ items: [], total: 0 })
    api.estadisticas.mockResolvedValue({})
    api.config.mockResolvedValue({ enabled: true })
  })

  it('un playbook de serie se abre en solo lectura con sus condiciones y pasos', async () => {
    auth.admin = true
    pintar()
    fireEvent.click(screen.getByText('sd_mercado.agente_playbooks'))
    fireEvent.click(await screen.findByRole('button', { name: 'sd_mercado.pb.pw_reset' }))
    expect(await screen.findByText('contraseña, password')).toBeInTheDocument()
    expect(screen.getByText('acceso')).toBeInTheDocument()
    expect(screen.getByText('Enlace de autoservicio')).toBeInTheDocument()
    expect(screen.getByText('sd_mercado.paso.resolve')).toBeInTheDocument()
    // De serie: no se edita aunque seas admin (la lista de detrás sí tiene «Editar» para el propio).
    expect(within(screen.getByRole('dialog')).queryByRole('button', { name: 'sd_mercado.editar' })).toBeNull()
    expect(screen.queryByText('pw_reset')).toBeNull()
  })

  it('sin permiso de administrar también se ve el detalle, sin editar', async () => {
    auth.admin = false
    pintar()
    fireEvent.click(screen.getByText('sd_mercado.agente_playbooks'))
    fireEvent.click(await screen.findByRole('button', { name: 'VPN caída' }))
    expect(await screen.findByText('Para la VPN')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'sd_mercado.editar' })).toBeNull()
  })

  it('el propio, para un admin, pasa del detalle a editarlo', async () => {
    auth.admin = true
    pintar()
    fireEvent.click(screen.getByText('sd_mercado.agente_playbooks'))
    fireEvent.click(await screen.findByRole('button', { name: 'VPN caída' }))
    await screen.findByText('Para la VPN')
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'sd_mercado.editar' }))
    expect(await screen.findByText('sd_mercado.playbook_editar')).toBeInTheDocument()
  })
})
