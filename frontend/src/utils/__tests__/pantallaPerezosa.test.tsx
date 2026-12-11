// PENDIENTE 72: la pantalla se precarga una sola vez, React.lazy reutiliza esa carga y un fallo se reintenta.
import { describe, expect, it, vi } from 'vitest'
import { Suspense } from 'react'
import { render, screen } from '@testing-library/react'
import { pantallaPerezosa, precargarPantallasDe } from '../pantallaPerezosa'

const Pantalla = () => <p>pantalla cargada</p>

describe('pantallaPerezosa', () => {
  it('precargar pide el código una vez y la pantalla usa esa misma carga', async () => {
    const cargar = vi.fn(() => Promise.resolve({ default: Pantalla }))
    const P = pantallaPerezosa(cargar)
    P.precargar(); P.precargar()
    render(<Suspense fallback={<p>cargando</p>}><P /></Suspense>)
    expect(await screen.findByText('pantalla cargada')).toBeTruthy()
    expect(cargar).toHaveBeenCalledTimes(1)
  })

  it('si la precarga falla, el siguiente intento vuelve a pedirla', async () => {
    const cargar = vi.fn()
      .mockImplementationOnce(() => Promise.reject(new Error('sin red')))
      .mockImplementation(() => Promise.resolve({ default: Pantalla }))
    const P = pantallaPerezosa(cargar)
    P.precargar()
    await new Promise((r) => setTimeout(r, 0))
    render(<Suspense fallback={<p>cargando</p>}><P /></Suspense>)
    expect(await screen.findByText('pantalla cargada')).toBeTruthy()
    expect(cargar).toHaveBeenCalledTimes(2)
  })

  it('precargarPantallasDe encuentra las pantallas dentro del árbol (Layout › pantalla) sin pintarlo', () => {
    const cargar = vi.fn(() => Promise.resolve({ default: Pantalla }))
    const P = pantallaPerezosa(cargar)
    const Envoltorio = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>
    precargarPantallasDe(<Envoltorio><Envoltorio><P /></Envoltorio></Envoltorio>)
    expect(cargar).toHaveBeenCalledTimes(1)
  })
})
