// PENDIENTE 166 (24-12-2026): en la lista de tareas y en la de proyectos los títulos largos se montaban sobre la fila
// siguiente: el alto fijo de `VirtualList` era menor que el contenido.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'
import { VirtualList } from '../components/ui'

const leer = (f: string) => fs.readFileSync(path.resolve(__dirname, '..', f), 'utf8')

describe('filas de VirtualList', () => {
  it('cada fila va en su hueco, que recorta lo que sobra', () => {
    const { container } = render(<VirtualList items={['a', 'b']} rowHeight={20} height={40} renderRow={f => <p>{f}</p>} />)
    expect(container.querySelectorAll('.ui-fila-virtual > p')).toHaveLength(2)
    expect(leer('components/ui/index.css')).toMatch(/\.ui-fila-virtual \{ overflow: hidden; \}/)
  })

  // Dos líneas de título (2×21) + el código (18) + márgenes (2×8) = 76 px.
  it.each(['pages/tareas/ListaDeTareas.tsx', 'pages/ProjectsPage.tsx'])('%s: caben dos líneas y el código', f => {
    const fuente = leer(f)
    expect(Number(/const ALTO_DE_FILA = (\d+)/.exec(fuente)?.[1])).toBeGreaterThanOrEqual(76)
    expect(fuente).toMatch(/rowHeight=\{ALTO_DE_FILA\}/)
    expect(fuente).toMatch(/ui-dos-lineas" title=/)
  })
})
