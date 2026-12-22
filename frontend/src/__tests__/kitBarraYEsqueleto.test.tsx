// 21-12-2026 (PENDIENTE 99): piezas nuevas o ampliadas del kit al migrar las hechas a mano —
// `BarraDeProgreso` (y `LoadBar`, que ahora la pinta), `Esqueleto` y `PieDeModal enLinea`.
// Ver docs/GUIA_DE_DISENO.md §8.12.
import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'
import { BarraDeProgreso, Esqueleto, LoadBar, PieDeModal, tonoDeCarga, tonoDeToken } from '../components/ui'

const rellenos = (c: HTMLElement) => [...c.querySelectorAll<HTMLElement>('.ui-barra__relleno')]

describe('BarraDeProgreso', () => {
  it('es accesible: role, valor, mínimo, máximo y nombre', () => {
    const { container } = render(<BarraDeProgreso valor={3} max={12} etiqueta="Puestos usados" />)
    const barra = container.querySelector('[role="progressbar"]')!
    expect(barra.getAttribute('aria-valuenow')).toBe('3')
    expect(barra.getAttribute('aria-valuemin')).toBe('0')
    expect(barra.getAttribute('aria-valuemax')).toBe('12')
    expect(barra.getAttribute('aria-label')).toBe('Puestos usados')
  })

  it('sin etiqueta anuncia el porcentaje y el ancho va en la variable, acotado a 0–100', () => {
    const { container } = render(<BarraDeProgreso valor={150} />)
    expect(container.querySelector('[role="progressbar"]')!.getAttribute('aria-label')).toBe('100%')
    expect(rellenos(container)[0].style.getPropertyValue('--ui-barra-ancho')).toBe('100%')
  })

  it('tono por token, alto con nombre y color libre de un dato', () => {
    const { container, rerender } = render(<BarraDeProgreso valor={40} tono="peligro" alto="fino" />)
    expect(container.querySelector('.ui-barra')!.className).toContain('ui-barra--fino')
    expect(rellenos(container)[0].className).toContain('ui-barra__relleno--peligro')
    rerender(<BarraDeProgreso valor={40} color="var(--purple)" />)
    expect(rellenos(container)[0].className).not.toContain('ui-barra__relleno--')
    expect(rellenos(container)[0].style.getPropertyValue('--ui-barra-color')).toBe('var(--purple)')
  })

  it('`carga` elige el tono: verde, ámbar desde el 85 % y rojo al pasarse', () => {
    expect(tonoDeCarga(50, 100)).toBe('exito')
    expect(tonoDeCarga(90, 100)).toBe('aviso')
    expect(tonoDeCarga(120, 100)).toBe('peligro')
    const { container } = render(<BarraDeProgreso valor={9} max={10} tono="carga" />)
    expect(rellenos(container)[0].className).toContain('ui-barra__relleno--aviso')
  })

  it('traduce los tokens de estado de las pantallas', () => {
    expect(tonoDeToken('success')).toBe('exito')
    expect(tonoDeToken('warning')).toBe('aviso')
    expect(tonoDeToken('danger')).toBe('peligro')
    expect(tonoDeToken('neutral')).toBe('neutro')
    expect(tonoDeToken(undefined)).toBe('acento')
  })

  it('barra apilada (un relleno por tramo, valor = suma) y marca', () => {
    const { container } = render(
      <BarraDeProgreso max={200} marca={150}
        segmentos={[{ valor: 100, tono: 'acento' }, { valor: 50, tono: 'aviso' }]} />,
    )
    const r = rellenos(container)
    expect(r).toHaveLength(2)
    expect(r[0].style.getPropertyValue('--ui-barra-ancho')).toBe('50%')
    expect(r[1].className).toContain('ui-barra__relleno--aviso')
    expect(container.querySelector('[role="progressbar"]')!.getAttribute('aria-valuenow')).toBe('150')
    expect((container.querySelector('.ui-barra__marca') as HTMLElement).style.getPropertyValue('--ui-barra-marca')).toBe('75%')
  })
})

describe('LoadBar (la pinta BarraDeProgreso)', () => {
  it('respeta `color` y lleva el alto con nombre', () => {
    const { container } = render(<LoadBar value={30} color="var(--orange)" height={8} />)
    expect(container.querySelector('.ui-barra--grueso')).not.toBeNull()
    expect(rellenos(container)[0].style.getPropertyValue('--ui-barra-color')).toBe('var(--orange)')
  })
})

describe('Esqueleto', () => {
  it('forma, alto con nombre, ancho y retardo por variable; oculto al lector', () => {
    const { container } = render(<Esqueleto alto="titulo" ancho="60%" retardo={0.2} />)
    const e = container.firstElementChild as HTMLElement
    expect(e.className).toContain('skeleton-line')
    expect(e.className).toContain('ui-esqueleto--titulo')
    expect(e.className).toContain('ui-esqueleto--ancho')
    expect(e.style.getPropertyValue('--skeletons-width')).toBe('60%')
    expect(e.style.getPropertyValue('--skeletons-animation-delay')).toBe('0.2s')
    expect(e.getAttribute('aria-hidden')).toBe('true')
  })

  it('una caja sin ancho no lleva estilo en línea', () => {
    const { container } = render(<Esqueleto forma="caja" alto="kpi" />)
    const e = container.firstElementChild as HTMLElement
    expect(e.className).toContain('skeleton-rect')
    expect(e.className).toContain('ui-esqueleto--kpi')
    expect(e.getAttribute('style')).toBeNull()
  })
})

describe('PieDeModal enLinea', () => {
  it('añade el modificador de pie dentro de un formulario', () => {
    const { container } = render(<PieDeModal enLinea><button type="button">ok</button></PieDeModal>)
    expect(container.querySelector('.modal-pie.modal-pie--en-linea')).not.toBeNull()
  })
})
