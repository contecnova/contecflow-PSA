// PENDIENTE 94: antes era `expect(true).toBe(true)`. Prueba mínima real del selector de proyectos de
// EntitySelect: pide la lista, pinta «nombre [código]» (nunca el id), filtra por estado y devuelve id y entidad.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const { listar } = vi.hoisted(() => ({ listar: vi.fn() }))

vi.mock('../services/api', async importOriginal => ({
  ...(await importOriginal<typeof import('../services/api')>()),
  // PENDIENTE 138: el selector pide `/projects/opciones` (todos, ligeros) en vez de recorrer las páginas de `/projects`.
  projectsApi: { opciones: listar },
}))
vi.mock('../i18n/AppLangContext', () => ({
  useAppLang: () => ({ t: (clave: string) => clave, lang: 'es', translations: {} }),
  useAppT: () => (clave: string) => clave,
}))

import { ProjectSelect } from '../components/ui/EntitySelect'

const PROYECTOS = [
  { id: 'p-1', name: 'Alfa', code: 'PRJ-001', status: 'active' },
  { id: 'p-2', name: 'Beta', code: 'PRJ-002', status: 'closed' },
]

function pintar(props: Partial<Parameters<typeof ProjectSelect>[0]> = {}) {
  const onChange = vi.fn()
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={qc}>
      <ProjectSelect value="" onChange={onChange} {...props} />
    </QueryClientProvider>,
  )
  return onChange
}

describe('ProjectSelect (EntitySelect)', () => {
  beforeEach(() => {
    listar.mockReset()
    listar.mockResolvedValue(PROYECTOS)
  })

  it('pinta nombre y código de cada proyecto, sin el id', async () => {
    pintar()
    expect(await screen.findByRole('option', { name: 'Alfa [PRJ-001]' })).toBeTruthy()
    expect(screen.getByRole('option', { name: 'Beta [PRJ-002]' })).toBeTruthy()
    expect(screen.queryByText(/p-1/)).toBeNull()
    expect(listar).toHaveBeenCalledTimes(1)
  })

  it('filtra por estado y al elegir devuelve el id y el proyecto', async () => {
    const onChange = pintar({ filterStatus: 'active' })
    await screen.findByRole('option', { name: 'Alfa [PRJ-001]' })
    expect(screen.queryByRole('option', { name: 'Beta [PRJ-002]' })).toBeNull()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'p-1' } })
    await waitFor(() => expect(onChange).toHaveBeenCalledWith('p-1', PROYECTOS[0]))
  })
})
