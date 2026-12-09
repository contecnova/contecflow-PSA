// PENDIENTE 55 (rendimiento): la lista de proyectos hacía una petición de riesgo por tarjeta (40 en una página de
// 40). Las pedidas en el mismo instante viajan juntas; lo que el servidor no devuelva (tope) se pide suelto.
import { beforeEach, describe, expect, it, vi } from 'vitest'

const lote = vi.fn()
const suelto = vi.fn()
vi.mock('../services/api', () => ({
  predictionsApi: { overrunRiskLote: (ids: string[]) => lote(ids), overrunRisk: (id: string) => suelto(id) },
}))

import { riesgoDeProyecto } from '../services/riesgoDeProyectoEnLote'

const pred = (id: string) => ({ project_id: id, risk_level: 'low' })

describe('riesgo de proyecto en lote', () => {
  beforeEach(() => { lote.mockReset(); suelto.mockReset() })

  it('las pedidas a la vez salen en una sola petición, sin repetir ids', async () => {
    lote.mockResolvedValue({ data: { items: { a: pred('a'), b: pred('b') } } })
    const r = await Promise.all([riesgoDeProyecto('a'), riesgoDeProyecto('b'), riesgoDeProyecto('a')])
    expect(lote).toHaveBeenCalledTimes(1)
    expect(lote).toHaveBeenCalledWith(['a', 'b'])
    expect(r.map(x => (x as unknown as { project_id: string }).project_id)).toEqual(['a', 'b', 'a'])
    expect(suelto).not.toHaveBeenCalled()
  })

  it('lo que el servidor no devuelve (tope) se pide suelto', async () => {
    lote.mockResolvedValue({ data: { items: { a: pred('a') } } })
    suelto.mockResolvedValue({ data: pred('c') })
    const r = await Promise.all([riesgoDeProyecto('a'), riesgoDeProyecto('c')])
    expect(suelto).toHaveBeenCalledWith('c')
    expect((r[1] as unknown as { project_id: string }).project_id).toBe('c')
  })

  it('si falla el lote, fallan todas sus esperas', async () => {
    lote.mockRejectedValue(new Error('red'))
    await expect(riesgoDeProyecto('x')).rejects.toThrow('red')
  })
})
