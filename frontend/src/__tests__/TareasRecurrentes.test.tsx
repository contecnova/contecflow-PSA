// PENDIENTE 90: pantalla de las tareas recurrentes (pestaña «Recurrentes» de /tasks).
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const { api, confirmar, permisos } = vi.hoisted(() => ({
  api: { opciones: vi.fn(), listar: vi.fn(), crear: vi.fn(), editar: vi.fn(), borrar: vi.fn() },
  confirmar: vi.fn(),
  permisos: { gestiona: true },
}))

vi.mock('../services/api', () => ({ tareasRecurrentesApi: api }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ openConfirmGlobal: confirmar }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))
vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { id: 'u1' }, puede: (c: string) => c !== 'colaboracion.gestionar' || permisos.gestiona }),
}))

import { TareasRecurrentes } from '../pages/tareas/TareasRecurrentes'

const REGLA = {
  id: 'r1', project_id: 'p1', project_code: 'PRJ-001', project_name: 'Migración ERP', title: 'Copia semanal',
  freq: 'weekly', interval_days: 7, start_date: '2026-12-01', end_date: null, next_date: '2026-12-22',
  is_active: true, priority: 'medium', assignee_id: null, assignee_name: 'Ana Pérez', due_offset_days: 0,
}

const pintar = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <TareasRecurrentes projectId="" onProyecto={vi.fn()} proyectos={[{ id: 'p1', code: 'PRJ-001', name: 'Migración ERP' }]}
      personas={[{ id: 'u2', full_name: 'Ana Pérez' }]} />
  </QueryClientProvider>,
)

beforeEach(() => {
  permisos.gestiona = true
  Object.values(api).forEach(f => f.mockReset())
  confirmar.mockReset()
  api.opciones.mockResolvedValue({ freqs: ['daily', 'weekly', 'monthly', 'custom'] })
  api.listar.mockResolvedValue([REGLA])
  api.crear.mockResolvedValue({ id: 'r2', title: 'Nueva' })
})

describe('TareasRecurrentes', () => {
  it('lista con qué se repite, cada cuánto, proyecto por código y nombre, en una sola consulta', async () => {
    pintar()
    expect(await screen.findByText('Copia semanal')).toBeTruthy()
    expect(screen.getByText('tareas_recurrentes.freq_weekly')).toBeTruthy()
    expect(screen.getAllByText('PRJ-001 — Migración ERP').length).toBeGreaterThan(0)
    expect(screen.getByText('tareas_recurrentes.sin_fin')).toBeTruthy()
    expect(api.listar).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).not.toContain('r1')
    expect(document.body.textContent).not.toContain('p1')
  })

  it('vacío con EmptyState y alta con las frecuencias del servidor', async () => {
    api.listar.mockResolvedValue([])
    pintar()
    expect(await screen.findByText('tareas_recurrentes.vacio_titulo')).toBeTruthy()
    fireEvent.click(screen.getAllByText('tareas_recurrentes.nueva')[0])
    const frecuencia = await screen.findByLabelText(/tareas_recurrentes.campo_frecuencia/)
    await waitFor(() => expect(frecuencia.querySelectorAll('option')).toHaveLength(4))
    fireEvent.change(screen.getByLabelText(/tareas_recurrentes.campo_proyecto/), { target: { value: 'p1' } })
    fireEvent.change(screen.getByLabelText(/tareas_recurrentes.campo_titulo/), { target: { value: 'Informe diario' } })
    fireEvent.change(frecuencia, { target: { value: 'daily' } })
    fireEvent.click(screen.getByText('common.save'))
    await waitFor(() => expect(api.crear).toHaveBeenCalledWith(expect.objectContaining({
      project_id: 'p1', title: 'Informe diario', freq: 'daily', assignee_id: null, end_date: null })))
  })

  it('borrar pide confirmación', async () => {
    api.borrar.mockResolvedValue({ ok: true })
    pintar()
    await screen.findByText('Copia semanal')
    fireEvent.click(screen.getByLabelText('common.delete'))
    expect(confirmar).toHaveBeenCalledTimes(1)
    confirmar.mock.calls[0][0].onConfirm()
    await waitFor(() => expect(api.borrar).toHaveBeenCalledWith('r1'))
  })

  it('sin permiso de gestión no hay botones de alta, edición ni borrado', async () => {
    permisos.gestiona = false
    pintar()
    await screen.findByText('Copia semanal')
    expect(screen.queryByText('tareas_recurrentes.nueva')).toBeNull()
    expect(screen.queryByLabelText('common.edit')).toBeNull()
    expect(screen.queryByLabelText('common.delete')).toBeNull()
  })
})
