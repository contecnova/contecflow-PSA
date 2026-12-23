// PENDIENTE 154 (22-12-2026): la lista virtualizada del kit pinta solo lo visible y avisa al acercarse al final
// (`onFinal`) para pedir la página siguiente; los saldos por persona van por páginas en el servidor.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect, vi } from 'vitest'
import { render } from '@testing-library/react'
import { VirtualList } from '../components/ui'

const SRC = path.resolve(__dirname, '..')

describe('VirtualList (kit)', () => {
  it('con 1.000 filas pinta solo las visibles', () => {
    const items = Array.from({ length: 1000 }, (_, i) => `Fila ${i}`)
    const { container } = render(<VirtualList items={items} rowHeight={20} height={100} renderRow={f => <span>{f}</span>} />)
    expect(container.querySelectorAll('span').length).toBeLessThan(20)
  })

  it('avisa al llegar al final, no antes', () => {
    const alFinal = vi.fn()
    const largas = Array.from({ length: 100 }, (_, i) => i)
    render(<VirtualList items={largas} rowHeight={20} height={100} onFinal={alFinal} renderRow={n => <span>{n}</span>} />)
    expect(alFinal).not.toHaveBeenCalled()
    const cortas = [1, 2, 3]
    render(<VirtualList items={cortas} rowHeight={20} height={100} onFinal={alFinal} renderRow={n => <span>{n}</span>} />)
    expect(alFinal).toHaveBeenCalled()
  })
})

describe('saldos por persona', () => {
  it('la pantalla pide una página de personas, no todas', () => {
    const pantalla = fs.readFileSync(path.join(SRC, 'components/ausencias/admin/PersonasYSaldos.tsx'), 'utf8')
    expect(pantalla).toMatch(/saldosDePersonasPorPaginas\(\{ \.\.\.filtros, page: pagina, page_size: DEFAULT_PAGE_SIZE \}\)/)
    expect(pantalla).toMatch(/<Pagination /)
  })
})
