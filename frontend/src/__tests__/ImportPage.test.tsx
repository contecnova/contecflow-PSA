// Ajustes › Importar datos (PENDIENTE 99): lanzador del asistente de importación desde Excel para los seis tipos,
// cada uno solo para quien puede darlo de alta a mano, y el historial de importaciones (integraciones.importar).
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const { estado, api } = vi.hoisted(() => ({
  estado: { capacidades: new Set<string>() },
  api: { historial: vi.fn() },
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { id: 'u' }, puede: (c: string) => estado.capacidades.has(c) }),
}))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppT: () => t, useAppLang: () => ({ lang: 'es', t }) }
})
vi.mock('../services/api/importar', async orig => ({
  ...(await orig<typeof import('../services/api/importar')>()),
  importarApi: api,
}))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../components/layout/PageHeader', () => ({ default: ({ title }: { title: string }) => <h1>{title}</h1> }))
vi.mock('../components/layout/PageShell', () => ({ default: ({ children }: { children: JSX.Element }) => <div>{children}</div> }))
vi.mock('../components/importar/AsistenteDeImportacion', () => ({
  default: ({ tipo }: { tipo: string }) => <div>asistente:{tipo}</div>,
}))

import ImportPage from '../pages/ImportPage'
import type { TrabajoDeImportacion } from '../services/api/importar'

function envolver(nodo: ReactNode) {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{nodo}</QueryClientProvider>,
  )
}

const TODAS = ['clientes.dirigir', 'personas.administrar', 'proyectos.dirigir', 'cmdb.gestionar', 'gastos.trabajar']

const trabajo = (cambios: Partial<TrabajoDeImportacion> = {}): TrabajoDeImportacion => ({
  id: 'j1', entity_type: 'gastos', filename: null, status: 'completed', total_rows: 3, succeeded: 2, failed_rows: 0,
  started_at: '2026-12-21 10:00', completed_at: '2026-12-21 10:00', created_by_name: 'Ana García',
  creados: { gastos: 2 }, repetidas: 1, errors: [], ...cambios,
})

describe('ImportPage (lanzador)', () => {
  beforeEach(() => {
    api.historial.mockReset()
    api.historial.mockResolvedValue({ items: [], total: 0 })
  })

  it('con todos los permisos ofrece los seis tipos y abre el asistente del elegido', async () => {
    estado.capacidades = new Set(TODAS)
    envolver(<ImportPage />)
    for (const tipo of ['clientes', 'personas', 'proyectos', 'cmdb', 'imputaciones', 'gastos']) {
      expect(screen.getByText(`importar.titulo_${tipo}`)).toBeTruthy()
    }
    fireEvent.click(screen.getByRole('button', { name: 'importar.titulo_gastos' }))
    await waitFor(() => expect(screen.getByText('asistente:gastos')).toBeTruthy())
  })

  it('solo enseña lo que se puede dar de alta a mano: un empleado ve imputaciones y gastos', () => {
    estado.capacidades = new Set(['gastos.trabajar', 'clientes.gestionar'])
    envolver(<ImportPage />)
    expect(screen.getByText('importar.titulo_imputaciones')).toBeTruthy()
    expect(screen.getByText('importar.titulo_gastos')).toBeTruthy()
    // `clientes.gestionar` no basta: el alta de clientes es de admin y PM (`clientes.dirigir`).
    expect(screen.queryByText('importar.titulo_clientes')).toBeNull()
    expect(screen.queryByText('importar.titulo_personas')).toBeNull()
    expect(screen.queryByText('importar.historial')).toBeNull()
    expect(api.historial).not.toHaveBeenCalled()
  })

  it('el historial dice qué, quién y qué se dio de alta, también de los trabajos antiguos', async () => {
    estado.capacidades = new Set([...TODAS, 'integraciones.importar'])
    api.historial.mockResolvedValue({
      items: [trabajo(), trabajo({ id: 'j0', entity_type: 'projects', creados: {}, succeeded: 4, total_rows: 5, created_by_name: null })],
      total: 2,
    })
    envolver(<ImportPage />)
    await waitFor(() => expect(screen.getByText('Ana García')).toBeTruthy())
    expect(screen.getByText('importar.creados_gastos {"n":2}')).toBeTruthy()
    expect(screen.getByText('importar.tipo_proyectos')).toBeTruthy()
    expect(screen.getByText('importar.historial_n_de_total {"n":4,"total":5}')).toBeTruthy()
    expect(api.historial).toHaveBeenCalledWith({ page: 1, page_size: expect.any(Number) })
  })

  it('la ficha de una importación que no entró traduce el motivo por su código', async () => {
    estado.capacidades = new Set([...TODAS, 'integraciones.importar'])
    api.historial.mockResolvedValue({
      items: [trabajo({
        status: 'failed', failed_rows: 1, creados: {},
        errors: [{ row: 4, field: 'Horas', code: 'imputar_mas_de_24h', params: { horas: 30 }, error: 'texto' }],
      })],
      total: 1,
    })
    envolver(<ImportPage />)
    await waitFor(() => expect(screen.getByText('Ana García')).toBeTruthy())
    fireEvent.click(screen.getByText('Ana García'))
    const ficha = await screen.findByRole('dialog')
    expect(within(ficha).getByText('err_srv.imputar_mas_de_24h {"horas":30}')).toBeTruthy()
    expect(within(ficha).getByText('Horas')).toBeTruthy()
  })
})
