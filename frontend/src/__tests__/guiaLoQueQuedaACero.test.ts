// @vitest-environment node
// PENDIENTE 56 (09-12-2026): «Lo que queda» de docs/GUIA_DE_DISENO.md §15 a cero.
// Vigila que no vuelvan los defectos 14 (objetos IS/LS por pantalla), 15 (capas de
// alias de color) y 17 (más de una familia de texto). El 13 (estilo en línea) lo
// vigila `estiloEnLineaNoVariable` de scripts/kit/comprobarValores.mjs (cupo 0).
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const RAIZ = path.resolve(__dirname, '../..')
const SRC = path.join(RAIZ, 'src')

function ficheros(dir: string, ext: RegExp, salida: string[] = []): string[] {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== '__tests__' && e.name !== 'node_modules') ficheros(p, ext, salida) } else if (ext.test(e.name) && !/\.test\./.test(e.name)) salida.push(p)
  }
  return salida
}
const rel = (p: string) => path.relative(RAIZ, p).split(path.sep).join('/')

const ALIAS = /--(bg|surface|surface-alt|border|text|text-muted|text-dim|color-(?:background|text|border)-[a-z]+)(?![\w-])/

describe('§15 de la guía: lo que quedaba, a cero', () => {
  it('15: ningún alias de color (ni definido ni usado): un solo nombre por token', () => {
    const malos: string[] = []
    for (const f of ficheros(SRC, /\.(css|tsx?)$/)) {
      fs.readFileSync(f, 'utf8').split('\n').forEach((l, i) => {
        const m = /(?:^\s*|var\()(--[\w-]+)/g
        for (const x of l.matchAll(m)) if (ALIAS.test(x[1]) && x[1].match(ALIAS)![0] === x[1]) malos.push(`${rel(f)}:${i + 1} ${x[1]}`)
      })
    }
    expect(malos).toEqual([])
  }, 60_000)  // recorre todo src/ en disco (OneDrive): más de 5 s en una máquina cargada

  it('14: ninguna pantalla redefine sus IS / LS (el campo con etiqueta es el del kit)', () => {
    const malos = ficheros(SRC, /\.tsx?$/).filter(f => /\b(const|let|var)\s+(IS|LS|IS_BASE|LS_BASE)\s*=/.test(fs.readFileSync(f, 'utf8')))
    expect(malos.map(rel)).toEqual([])
  }, 60_000)  // recorre todo src/ en disco (OneDrive): más de 5 s en una máquina cargada

  it('17: una familia de texto (Geist) y una monoespaciada (Geist Mono)', () => {
    const fuentes = fs.readFileSync(path.join(SRC, 'fuentes.ts'), 'utf8')
    const paquetes = [...new Set([...fuentes.matchAll(/^import '@fontsource\/([\w-]+)\//gm)].map(m => m[1]))].sort()
    expect(paquetes).toEqual(['geist', 'geist-mono'])
    const css = fs.readFileSync(path.join(SRC, 'index.css'), 'utf8')
    const sans = [...css.matchAll(/--font-sans:\s*([^;]+);/g)].map(m => m[1].trim())
    expect(sans).toEqual(["'Geist', system-ui, sans-serif"])
  })
})
