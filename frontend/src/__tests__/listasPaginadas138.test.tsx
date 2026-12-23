// PENDIENTE 138 (22-12-2026): tareas y proyectos por páginas en el servidor. Ni `tasksApi.list` ni `projectsApi.list`
// recorren ya todas las páginas (`todasLasPaginas`); la lista pide página a página (`useListaPaginada`) y el pie
// «Cargar más» (`CargarMas`, kit) dice cuántas hay de cuántas.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect, vi } from 'vitest'
import { act, render, renderHook, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, v?: Record<string, unknown>) => (v ? `${k}|${Object.values(v).join('/')}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import useListaPaginada, { aPagina } from '../hooks/useListaPaginada'
import { CargarMas } from '../components/ui'

const SRC = path.resolve(__dirname, '..')
const fuente = (ruta: string) => fs.readFileSync(path.join(SRC, ruta), 'utf8')

const envoltorio = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider>
)

describe('useListaPaginada', () => {
  it('pide la página siguiente solo cuando se le pide y se para en el total', async () => {
    const pedir = vi.fn((pagina: number) => Promise.resolve({ items: pagina < 3 ? [pagina * 10, pagina * 10 + 1] : [30], total: 5 }))
    const { result } = renderHook(() => useListaPaginada<number>(['prueba-138'], pedir), { wrapper: envoltorio })
    await waitFor(() => expect(result.current.items).toEqual([10, 11]))
    expect(pedir).toHaveBeenCalledTimes(1)
    expect(result.current.total).toBe(5)
    act(() => result.current.cargarMas())
    await waitFor(() => expect(result.current.items).toEqual([10, 11, 20, 21]))
    act(() => result.current.cargarMas())
    await waitFor(() => expect(result.current.items).toHaveLength(5))
    expect(result.current.hayMas).toBe(false)
    act(() => result.current.cargarMas())
    expect(pedir).toHaveBeenCalledTimes(3)
  })

  it('aPagina lee el total de meta o de la cabecera', () => {
    expect(aPagina({ data: [1, 2], meta: { total: 9 } })).toEqual({ items: [1, 2], total: 9 })
    expect(aPagina({ data: [1], headers: { 'x-total-count': '4' } })).toEqual({ items: [1], total: 4 })
  })
})

describe('CargarMas (kit)', () => {
  it('dice cuántas de cuántas y carga con el botón; con todo cargado no pinta nada', () => {
    const onCargar = vi.fn()
    const { rerender, container } = render(<CargarMas cargadas={50} total={366} hayMas onCargar={onCargar} soloBoton />)
    expect(screen.getByRole('status').textContent).toBe('uikit.mostrando_de|50/366')
    fireEvent.click(screen.getByRole('button', { name: 'uikit.cargar_mas' }))
    expect(onCargar).toHaveBeenCalledTimes(1)
    rerender(<CargarMas cargadas={366} total={366} hayMas={false} onCargar={onCargar} />)
    expect(container.textContent).toBe('')
  })
})

describe('sin recorrer todas las páginas', () => {
  it('tareas y proyectos ya no usan todasLasPaginas', () => {
    for (const ruta of ['services/api/tasks.ts', 'services/api/projects.ts']) {
      expect(fuente(ruta)).not.toMatch(/import \{ todasLasPaginas \}/)
    }
  })

  it('las cifras de la cabecera salen del resumen del servidor', () => {
    expect(fuente('pages/ProjectsPage.tsx')).toMatch(/projectsApi\.resumen\(filtros\)/)
    expect(fuente('pages/TasksPage.tsx')).toMatch(/tasksApi\.resumen\(filtrosDeLista\)/)
    expect(fuente('pages/ProjectsDashboardPage.tsx')).toMatch(/projectsApi\.resumen\(\)/)
  })

  it('los selectores de proyecto piden la lista ligera', () => {
    expect(fuente('hooks/useListas.ts')).toMatch(/projectsApi\.opciones\(params\)/)
    expect(fuente('hooks/useProjects.ts')).toMatch(/projectsApi\.opciones\(\)/)
    expect(fuente('components/ui/EntitySelect.tsx')).toMatch(/projectsApi\.opciones\(\)/)
  })
})
