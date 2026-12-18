// PENDIENTE 90 (18-12-2026): el orden de las tareas del sprint se cambia desde su ficha con subir/bajar.
import { vi, describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k, useAppLang: () => ({ t: (k: string) => k, lang: 'es' }) }))
vi.mock('../components/fichas/EnlaceAFicha', () => ({ default: ({ nombre }: { nombre: string }) => <span>{nombre}</span> }))

import FichaDeSprint from '../components/sprints/FichaDeSprint'
import type { SprintDelProyecto } from '../services/api/tipos-proyectos'

const SPRINT = {
  id: 's1', number: 1, name: 'Uno', status: 'active',
  tasks: [{ id: 'a', code: 'T-1', title: 'Alfa', status: 'todo' }, { id: 'b', code: 'T-2', title: 'Beta', status: 'todo' },
          { id: 'c', code: 'T-3', title: 'Gamma', status: 'done' }],
} as unknown as SprintDelProyecto

describe('Ficha del sprint: orden de las tareas', () => {
  it('bajar la primera manda el orden nuevo completo y los extremos no se mueven', () => {
    const onReordenar = vi.fn()
    render(<FichaDeSprint sprint={SPRINT} onClose={() => {}} onRetro={() => {}} onReordenar={onReordenar} />)
    const subir = screen.getAllByLabelText('sprints.subir_tarea')
    const bajar = screen.getAllByLabelText('sprints.bajar_tarea')
    expect(subir[0]).toBeDisabled()
    expect(bajar[2]).toBeDisabled()
    fireEvent.click(bajar[0])
    expect(onReordenar).toHaveBeenCalledWith(['b', 'a', 'c'])
    fireEvent.click(subir[2])
    expect(onReordenar).toHaveBeenLastCalledWith(['a', 'c', 'b'])
    expect(screen.getByRole('status').textContent).toBe('sprints.tarea_movida')
  })

  it('sin permiso (o con el sprint cerrado) la lista es de solo lectura', () => {
    render(<FichaDeSprint sprint={SPRINT} onClose={() => {}} onRetro={() => {}} />)
    expect(screen.getByText('Alfa')).toBeInTheDocument()
    expect(screen.queryByLabelText('sprints.subir_tarea')).toBeNull()
  })
})
