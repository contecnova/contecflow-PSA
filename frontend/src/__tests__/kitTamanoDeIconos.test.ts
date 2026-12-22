// @vitest-environment node
// Tamaño de icono en los controles del kit (02-12-2026): en Documentos las pestañas y el selector Lista/Rejilla
// salían con iconos de 24 px porque la página no les pasaba `size` y el kit no lo fijaba. Ahora lo fija el kit
// (token --icono-control); este vigilante impide que esas reglas desaparezcan.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const SRC = path.resolve(__dirname, '..')
const leer = (f: string) => fs.readFileSync(path.join(SRC, f), 'utf8')

describe('tamaño de icono fijado por el kit', () => {
  it('existe el token --icono-control', () => {
    expect(leer('index.css')).toMatch(/--icono-control:\s*\d+px/)
  })
  it.each([
    ['components/ui/Tabs.css', '.uitabs-icono-pestana svg'],
    ['components/ui/Controles.css', '.ui-segmentado__icono svg'],
    ['components/ui/Controles.css', '.ui-chip__icono svg'],
  ])('%s fija el tamaño en %s', (fichero, selector) => {
    const css = leer(fichero)
    const i = css.indexOf(selector)
    expect(i).toBeGreaterThan(-1)
    const regla = css.slice(i, css.indexOf('}', i))
    expect(regla).toContain('width: var(--icono-control)')
    expect(regla).toContain('height: var(--icono-control)')
  })
})
