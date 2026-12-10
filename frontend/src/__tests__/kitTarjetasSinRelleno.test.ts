// @vitest-environment node
// Tarjetas del kit (02-12-2026): `ds-card--plano` quita el relleno y solo vale para una tarjeta que envuelve una
// tabla, lista, gráfico o contenedor con scroll. Páginas que lo usaban con texto/botones dejaban el contenido
// pegado al borde, o volvían a poner el relleno con su propia clase (`*--pad*`), y el tamaño cambiaba entre
// pantallas. Este vigilante prohíbe combinar `ds-card--plano` con una clase de relleno propia: si hace falta
// relleno, se usa la tarjeta estándar (`ds-card`) o `ds-card--compacto`.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const SRC = path.resolve(__dirname, '..')
const RELLENO = /(^|-)pad(-|$)|--pad/

function tsx(dir: string, salida: string[] = []): string[] {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules') tsx(p, salida) }
    else if (p.endsWith('.tsx')) salida.push(p)
  }
  return salida
}

describe('tarjetas planas sin relleno propio', () => {
  it('ningún className mezcla ds-card--plano con una clase *pad*', () => {
    const fallos: string[] = []
    for (const f of tsx(SRC)) {
      fs.readFileSync(f, 'utf8').split('\n').forEach((linea, i) => {
        for (const m of linea.matchAll(/["'`]([^"'`]*ds-card--plano[^"'`]*)["'`]/g)) {
          const clases = m[1].split(/\s+/).filter(c => c && c !== 'ds-card--plano')
          const mala = clases.find(c => RELLENO.test(c))
          if (mala) fallos.push(`${path.relative(SRC, f)}:${i + 1} -> ${mala}`)
        }
      })
    }
    expect(fallos, `ds-card--plano con relleno propio (usa ds-card o ds-card--compacto):\n${fallos.join('\n')}`).toEqual([])
  }, 60_000)  // recorre todo src/ en disco (OneDrive): más de 5 s en una máquina cargada
})
