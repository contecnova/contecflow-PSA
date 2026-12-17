// 15-12-2026: el formulario guardaba la dependencia al revés de su etiqueta («Épica B depende de A») y el botón
// salía también para quien la API rechaza.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

const create = vi.fn((..._a: unknown[]) => Promise.resolve({ data: {} }))
let rol = 'pm'
const EPICAS = [{ id: 'a', title: 'Alfa', status: 'open' }, { id: 'b', title: 'Beta', status: 'open' }]

vi.mock('../services/api', () => ({
  epicsApi: { roadmap: () => Promise.resolve({ data: { epics: EPICAS } }) },
  epicDependenciesApi: {
    get: () => Promise.resolve({ data: [{ id: 'd', epic_id: 'b', epic_title: 'Beta', depends_on_id: 'a', depends_on_title: 'Alfa', dep_type: 'finish_to_start', lag_days: 0 }] }),
    create: (...a: unknown[]) => create(...a), delete: vi.fn(),
  },
}))
vi.mock('../hooks/useListas', () => ({ useListaDeProyectos: () => ({ data: [{ id: 'p', name: 'Proyecto' }] }) }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ error: vi.fn(), success: vi.fn() }) }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ puede: (c: string) => puedeComo(rol)(c) }) }))
vi.mock('../components/layout/PageHeader', () => ({ default: ({ actions }: { actions?: JSX.Element }) => <div>{actions}</div> }))
vi.mock('../components/layout/PageShell', () => ({ default: ({ children }: { children: JSX.Element }) => <div>{children}</div> }))
vi.mock('../components/GanttChart', () => ({ default: () => null }))

import EpicGanttPage from '../pages/EpicGanttPage'
import { puedeComo } from './capacidadesDelBackend'

async function abrir() {
  const { container } = render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><EpicGanttPage /></MemoryRouter></QueryClientProvider>)
  fireEvent.change(screen.getByLabelText('pagina_egantt.proyecto'), { target: { value: 'p' } })
  await screen.findByText('Beta')
  return container
}

describe('Dependencias entre épicas', () => {
  beforeEach(() => { create.mockClear(); rol = 'pm' })

  it('«B depende de A» guarda B como la que espera y A como la predecesora, y la lista va de A a B', async () => {
    const pagina = await abrir()
    expect(pagina.textContent).toMatch(/Alfa.*Beta/)
    fireEvent.click(screen.getByText('pagina_egantt.dependencia'))
    fireEvent.change(screen.getByLabelText('epicgantt.epica_a'), { target: { value: 'a' } })
    fireEvent.change(screen.getByLabelText('epicgantt.epica_b_depende_de_a'), { target: { value: 'b' } })
    fireEvent.click(screen.getByText('pagina_egantt.crear_dependencia'))
    await waitFor(() => expect(create).toHaveBeenCalled())
    expect(create.mock.calls[0][0]).toMatchObject({ depends_on_id: 'a', epic_id: 'b' })
  })

  it('a quien no puede gestionarlas no se le ofrece crear ni borrar', async () => {
    rol = 'employee'
    await abrir()
    expect(screen.queryByText('pagina_egantt.dependencia')).toBeNull()
    expect(screen.queryByLabelText('pagina_egantt.eliminar_dependencia')).toBeNull()
  })
})
