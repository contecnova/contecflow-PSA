import { describe, expect, it, vi } from 'vitest'
import { agrupar } from './agrupar'

describe('agrupar', () => {
  it('una ráfaga es una llamada al momento y otra al acabar el plazo', () => {
    vi.useFakeTimers()
    const fn = vi.fn()
    const llamar = agrupar(fn, 1000)
    for (let i = 0; i < 100; i++) llamar()
    expect(fn).toHaveBeenCalledTimes(1)
    vi.advanceTimersByTime(1000)
    expect(fn).toHaveBeenCalledTimes(2)
    vi.advanceTimersByTime(5000)
    expect(fn).toHaveBeenCalledTimes(2)
    llamar(); llamar()
    llamar.cancelar()
    vi.advanceTimersByTime(5000)
    expect(fn).toHaveBeenCalledTimes(3)
    vi.useRealTimers()
  })
})
