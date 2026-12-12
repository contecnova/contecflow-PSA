import { afterEach, describe, expect, it, vi } from 'vitest'
import { QueryClient } from '@tanstack/react-query'
import { abrirMarco, cuandoMarcoAbierto, marcoAbierto, reiniciarMarcoParaPruebas, vigilarPrimeraCarga } from '../marcoDiferido'

// PENDIENTE 72: lo accesorio del marco espera a que la pantalla termine su primera carga, o al tope.
describe('marcoDiferido', () => {
  afterEach(() => { vi.useRealTimers(); abrirMarco() })

  it('abre cuando las consultas empiezan y vuelven a cero, no antes', async () => {
    reiniciarMarcoParaPruebas()
    const qc = new QueryClient()
    const f = vi.fn()
    cuandoMarcoAbierto(f)
    vigilarPrimeraCarga(qc, 60_000)
    await new Promise(r => setTimeout(r, 5))
    expect(marcoAbierto()).toBe(false)  // sin consultas aún: espera
    let soltar: (v: number) => void = () => {}
    const p = qc.fetchQuery({ queryKey: ['pantalla'], queryFn: () => new Promise<number>(r => { soltar = r }) })
    await new Promise(r => setTimeout(r, 5))
    expect(marcoAbierto()).toBe(false)  // la pantalla carga
    soltar(1)
    await p
    await new Promise(r => setTimeout(r, 5))
    expect(marcoAbierto()).toBe(true)
    expect(f).toHaveBeenCalledTimes(1)
  })

  it('abre al tope aunque la pantalla no pida nada', () => {
    vi.useFakeTimers()
    reiniciarMarcoParaPruebas()
    vigilarPrimeraCarga(new QueryClient(), 1000)
    vi.advanceTimersByTime(999)
    expect(marcoAbierto()).toBe(false)
    vi.advanceTimersByTime(1)
    expect(marcoAbierto()).toBe(true)
  })

  it('lo cancelado no se ejecuta y lo pedido con el marco abierto se ejecuta ya', () => {
    reiniciarMarcoParaPruebas()
    const f = vi.fn()
    const cancelar = cuandoMarcoAbierto(f)
    cancelar()
    abrirMarco()
    expect(f).not.toHaveBeenCalled()
    const g = vi.fn()
    cuandoMarcoAbierto(g)
    expect(g).toHaveBeenCalledTimes(1)
  })
})
