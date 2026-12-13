// PENDIENTE 55 (rendimiento): la lista de proyectos hacía una petición de riesgo por tarjeta (40 en una página de
// 40). Las pedidas en el mismo instante viajan juntas; lo que no cabe en el tope del servidor va en más lotes.
import { beforeEach, describe, expect, it, vi } from 'vitest'

const lote = vi.fn()
const suelto = vi.fn()
vi.mock('../services/api', () => ({
  predictionsApi: { overrunRiskLote: (ids: string[]) => lote(ids), overrunRisk: (id: string) => suelto(id) },
}))

import { olvidarTopeDeLote, riesgoDeProyecto } from '../services/riesgoDeProyectoEnLote'

const pred = (id: string) => ({ project_id: id, risk_level: 'low' })

describe('riesgo de proyecto en lote', () => {
  beforeEach(() => { lote.mockReset(); suelto.mockReset(); olvidarTopeDeLote() })

  it('las pedidas a la vez salen en una sola petición, sin repetir ids', async () => {
    lote.mockResolvedValue({ data: { items: { a: pred('a'), b: pred('b') } } })
    const r = await Promise.all([riesgoDeProyecto('a'), riesgoDeProyecto('b'), riesgoDeProyecto('a')])
    expect(lote).toHaveBeenCalledTimes(1)
    expect(lote).toHaveBeenCalledWith(['a', 'b'])
    expect(r.map(x => (x as unknown as { project_id: string }).project_id)).toEqual(['a', 'b', 'a'])
    expect(suelto).not.toHaveBeenCalled()
  })

  it('lo que no cabe en el tope va en más lotes de `lote_max` (PENDIENTE 78), no suelto', async () => {
    // El servidor atiende 2 por petición: 5 ids → 1 lote de 5 (corta en 2) + 2 lotes (2 y 1) en paralelo.
    lote.mockImplementation((ids: string[]) => Promise.resolve({
      data: { items: Object.fromEntries(ids.slice(0, 2).map(i => [i, pred(i)])), lote_max: 2 } }))
    const ids = ['a', 'b', 'c', 'd', 'e']
    const r = await Promise.all(ids.map(i => riesgoDeProyecto(i)))
    expect(r.map(x => (x as unknown as { project_id: string }).project_id)).toEqual(ids)
    expect(lote.mock.calls.map(c => c[0])).toEqual([ids, ['c', 'd'], ['e']])
    expect(suelto).not.toHaveBeenCalled()
    // Conocido el tope, el lote siguiente ya sale partido.
    lote.mockClear()
    await Promise.all(['f', 'g', 'h'].map(i => riesgoDeProyecto(i)))
    expect(lote.mock.calls.map(c => c[0])).toEqual([['f', 'g'], ['h']])
  })

  it('lo que el servidor no devuelve sin decir tope se pide suelto', async () => {
    lote.mockResolvedValue({ data: { items: { a: pred('a') } } })
    suelto.mockResolvedValue({ data: pred('c') })
    const r = await Promise.all([riesgoDeProyecto('a'), riesgoDeProyecto('c')])
    expect(lote).toHaveBeenCalledTimes(2)  // reintenta en lote el que falta; sin avance, suelto
    expect(suelto).toHaveBeenCalledWith('c')
    expect((r[1] as unknown as { project_id: string }).project_id).toBe('c')
  })

  it('si falla el lote, fallan todas sus esperas', async () => {
    lote.mockRejectedValue(new Error('red'))
    await expect(riesgoDeProyecto('x')).rejects.toThrow('red')
  })
})
