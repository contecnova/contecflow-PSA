// PENDIENTE 75 (docs/FDE.md): «Mis cuentas» (`/fde`). Pestañas por `?pestana=`, capacidades (`fde.trabajo` y
// `fde.gestionar`), ficha de despliegue abierta por la URL y nunca un id a la vista.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const { fde, permisos } = vi.hoisted(() => ({
  fde: {
    cuentas: vi.fn(), salud: vi.fn(), despliegues: vi.fn(), despliegue: vi.fn(), asignaciones: vi.fn(), carrera: vi.fn(),
  },
  permisos: { caps: new Set<string>(['fde.trabajo']) },
}))

vi.mock('../services/api/fde', async (original) => ({ ...(await original<typeof import('../services/api/fde')>()), fdeApi: fde }))
vi.mock('../services/api/conectoresMarketplace', () => ({ conectoresMarketplaceApi: { instalaciones: vi.fn().mockResolvedValue([]) } }))
vi.mock('../services/api', async (original) => ({
  ...(await original<typeof import('../services/api')>()),
  usersApi: { directory: vi.fn().mockResolvedValue({ data: [] }) },
  clientsApi: { list: vi.fn().mockResolvedValue({ data: [] }), contacts: vi.fn().mockResolvedValue({ data: [] }) },
}))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn(), info: vi.fn() }) }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { role: 'employee' }, puede: (c: string) => permisos.caps.has(c) }) }))
vi.mock('../hooks/useFormatoMoneda', () => ({ useFormatoMoneda: () => Object.assign((n: number) => String(n), { moneda: 'EUR', simbolo: '€' }) }))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown> | string) => (p && typeof p === 'object' ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})
vi.mock('../components/layout/PageHeader', () => ({ default: ({ title }: { title: string }) => <h1>{title}</h1> }))
vi.mock('../components/layout/PageShell', () => ({ default: ({ children }: { children: JSX.Element }) => <div>{children}</div> }))

import FdePage from '../pages/FdePage'

const ID_CLIENTE = '7f3c2a10-0000-4000-8000-00000000c001'
const ID_DESPLIEGUE = '7f3c2a10-0000-4000-8000-00000000d001'

const SALUD = {
  puntuacion: 38.4, color: 'rojo', con_datos: true, cobertura: 0.8,
  componentes: { incidencias: { value: 20, peso: 0.15, peso_efectivo: 0.2, con_datos: true, abiertas: 4 } },
}
const CUENTA = {
  client_id: ID_CLIENTE, cliente: 'Acme Logística', papel: 'lider', equipo: [{ usuario: 'Ana Pérez', papel: 'lider' }],
  salud: SALUD,
  valor: { resultados: 2, vivos: 1, conseguidos: 1, pct_objetivos_cumplidos: 50, dias_hasta_primer_valor: 40, ahorro_anual: 1000,
    coste_proyectos: 500, roi_estimado_pct: 100, progreso_medio: 60 },
  despliegues: [{ codigo: 'DSP-0001', nombre: 'Producción UE', entorno: 'pro', estado: 'degradado', version: '2.3.1' }],
  uat_pendiente: 3, incidencias: { abiertas: 4, sla_en_riesgo: 1 },
  siguiente_hito: { nombre: 'Go-live', fecha: '2026-12-20', proyecto: 'PRJ-0007', proyecto_nombre: 'Implantación', vencido: false, ruta: '/projects/x' },
  horas_mes: 120, mis_horas_mes: 40, peticiones: { abiertas: 2, de_campo: 1 }, incorporacion: { fuentes: 2, avance: 50, validadas: 1 },
  proyectos: [{ codigo: 'PRJ-0007', nombre: 'Implantación', ruta: '/projects/x' }],
  rutas: { cliente: '/clients?id=x', uat: '/uat', incidencias: '/service-desk', horas: '/timesheets', peticiones: '/client-portal' },
}
const DESPLIEGUE = {
  id: ID_DESPLIEGUE, codigo: 'DSP-0001', nombre: 'Producción UE', client_id: ID_CLIENTE, cliente: 'Acme Logística', entorno: 'pro',
  alojamiento: 'nube_cliente', region: 'eu-west-1', version: '2.3.1', url: null, estado: 'degradado', responsable_user_id: null,
  responsable: 'Ana Pérez', repositorio: 'acme/plataforma', tiene_credenciales: true, actualizado: '2026-12-10T10:00:00Z',
}

const pintar = (ruta = '/fde') => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[ruta]}><FdePage /></MemoryRouter>
  </QueryClientProvider>,
)

const sinIds = () => {
  const texto = document.body.textContent ?? ''
  expect(texto).not.toContain(ID_CLIENTE)
  expect(texto).not.toContain(ID_DESPLIEGUE)
}

beforeEach(() => {
  vi.clearAllMocks()
  permisos.caps = new Set(['fde.trabajo'])
  fde.cuentas.mockResolvedValue({ puede_gestionar: false, todas: false, cuentas: [CUENTA] })
  fde.despliegues.mockResolvedValue([DESPLIEGUE])
  fde.despliegue.mockResolvedValue({ ...DESPLIEGUE, configuracion: { zona: 'eu' }, credenciales_ref: 'pam://acme/prod', entorno_git: null,
    integraciones: [], runbook: null, runbook_kb: null, historial: [{ origen: 'auditoria', fecha: '2026-12-01T09:00:00Z', version: '2.3.1', anterior: '2.3.0', por: 'Ana Pérez' }] })
  fde.asignaciones.mockResolvedValue([])
})

describe('FdePage («Mis cuentas»)', () => {
  it('con fde.trabajo: pestañas del FDE sin «Asignaciones», tarjeta de la cuenta con su semáforo y sin ids', async () => {
    pintar()
    expect(await screen.findByText('Acme Logística')).toBeTruthy()
    const pestanas = screen.getAllByRole('tab').map(b => b.textContent)
    expect(pestanas).toEqual(['fde.pestana_cuentas', 'fde.pestana_despliegues', 'fde.pestana_valor', 'fde.pestana_portal', 'fde.pestana_campo',
      'fde.pestana_activos', 'fde.pestana_datos', 'fde.pestana_agenda', 'fde.pestana_carrera'])
    expect(screen.getByRole('tab', { selected: true }).textContent).toBe('fde.pestana_cuentas')
    // Semáforo con el texto del color (catálogo traducido), nunca la clave «rojo» suelta.
    expect(screen.getByText('38 · fde.color_rojo')).toBeTruthy()
    // Valores de catálogo traducidos: entorno y estado del despliegue.
    expect(screen.getByText(/fde\.entorno_pro/)).toBeTruthy()
    expect(screen.getByText('fde.estado_despliegue_degradado')).toBeTruthy()
    expect(screen.queryByText('fde.ver_todas')).toBeNull()
    expect(fde.cuentas).toHaveBeenCalledWith(false)
    sinIds()
  })

  it('con fde.gestionar: aparece «Asignaciones» y el conmutador de todas las cuentas', async () => {
    permisos.caps = new Set(['fde.trabajo', 'fde.gestionar'])
    pintar()
    expect(await screen.findByText('fde.ver_todas')).toBeTruthy()
    expect(screen.getAllByRole('tab').map(b => b.textContent)).toContain('fde.pestana_asignaciones')
  })

  it('sin fde.gestionar, ?pestana=asignaciones cae en Cuentas y no consulta asignaciones', async () => {
    pintar('/fde?pestana=asignaciones')
    expect(await screen.findByText('Acme Logística')).toBeTruthy()
    expect(screen.getByRole('tab', { selected: true }).textContent).toBe('fde.pestana_cuentas')
    expect(fde.asignaciones).not.toHaveBeenCalled()
  })

  it('la ficha de despliegue se abre por la URL con su id y se pide por su código; el id no se pinta', async () => {
    pintar(`/fde?pestana=despliegues&despliegue=${ID_DESPLIEGUE}`)
    await waitFor(() => expect(fde.despliegue).toHaveBeenCalledWith('DSP-0001'))
    // En la lista y en el título de la ficha: siempre «código · nombre».
    await waitFor(() => expect(screen.getAllByText('DSP-0001 · Producción UE').length).toBeGreaterThanOrEqual(2))
    expect(await screen.findByDisplayValue('pam://acme/prod')).toBeTruthy()
    expect(screen.getByText('fde.credenciales_ayuda')).toBeTruthy()
    expect(screen.getByText('fde.origen_historial_auditoria')).toBeTruthy()
    sinIds()
  })
})
