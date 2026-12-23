/**
 * PENDIENTE 111 (22-12-2026): vigilante de contraste de los 6 temas.
 *
 * `.layo-contador` pintaba `--text-4` sobre `--surface-4`: 1:1 en slate, 1,2 en midnight, 1,3 en light. Este test lee
 * los tokens de `index.css` de cada tema (los que un tema no redefine salen de `:root`), calcula el contraste WCAG 2.x
 * de los pares de texto sobre fondo que se usan y exige AA (4,5:1). Además prohíbe `--text-4` como color de texto:
 * es solo decorativo (líneas, separadores de gráficos, puntos de estado).
 */
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const RAIZ = path.resolve(__dirname, '..')
const CSS = fs.readFileSync(path.join(RAIZ, 'index.css'), 'utf8')
const TEMAS = ['freight', 'light', 'high-contrast', 'midnight', 'slate'] as const
const AA = 4.5

function tokensDe(selector: string): Record<string, string> {
  const i = CSS.indexOf(`${selector} {`)
  if (i < 0) throw new Error(`index.css sin el bloque ${selector}`)
  const bloque = CSS.slice(i, CSS.indexOf('\n}', i))
  return Object.fromEntries([...bloque.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{3,8})\b/g)].map(m => [m[1], m[2]]))
}

const raiz = tokensDe(':root')
const temas: Record<string, Record<string, string>> = {
  'oscuro (:root)': raiz,
  ...Object.fromEntries(TEMAS.map(t => [t, { ...raiz, ...tokensDe(`[data-theme="${t}"]`) }])),
}

function luminancia(hex: string): number {
  let h = hex.replace('#', '')
  if (h.length === 3) h = [...h].map(c => c + c).join('')
  const [r, g, b] = [0, 2, 4].map(i => {
    const c = parseInt(h.slice(i, i + 2), 16) / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const contraste = (a: string, b: string) => {
  const [l1, l2] = [luminancia(a), luminancia(b)].sort((x, y) => y - x)
  return (l1 + 0.05) / (l2 + 0.05)
}

// Pares de texto que la aplicación pinta. --surface-4 es fondo de pastillas y contadores (`.layo-contador`): ahí
// solo vale --text-1 o --text-2. --text-3 (secundario) va sobre las superficies 0 a 3.
const PARES: Array<[string, string]> = [
  ...['text-1', 'text-2'].flatMap(t => [0, 1, 2, 3, 4].map(s => [t, `surface-${s}`] as [string, string])),
  ...[0, 1, 2, 3].map(s => ['text-3', `surface-${s}`] as [string, string]),
]

describe('contraste de los temas (111)', () => {
  for (const [tema, tokens] of Object.entries(temas)) {
    it(`${tema}: todos los pares de texto pasan AA`, () => {
      const malos = PARES
        .map(([texto, fondo]) => ({ par: `${texto}/${fondo}`, ratio: contraste(tokens[texto], tokens[fondo]) }))
        .filter(p => p.ratio < AA)
        .map(p => `${p.par} ${p.ratio.toFixed(2)}`)
      expect(malos).toEqual([])
    })
  }

  it('el contador del menú usa un texto que pasa AA sobre --surface-4', () => {
    const layout = fs.readFileSync(path.join(RAIZ, 'components/layout/Layout.css'), 'utf8')
    const regla = layout.slice(layout.indexOf('.layo-contador {'), layout.indexOf('}', layout.indexOf('.layo-contador {')))
    expect(regla).toMatch(/background:\s*var\(--surface-4\)/)
    expect(regla).toMatch(/color:\s*var\(--text-[12]\)/)
  })

  it('--text-4 no se usa como color de texto en ningún CSS ni estilo de componente', () => {
    const encontrados: string[] = []
    const recorrer = (dir: string) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, e.name)
        if (e.isDirectory()) { if (e.name !== '__tests__' && e.name !== 'node_modules') recorrer(p); continue }
        if (!/\.(css|tsx|ts)$/.test(e.name) || /\.test\.tsx?$/.test(e.name)) continue
        const texto = fs.readFileSync(p, 'utf8')
        const patron = e.name.endsWith('.css') ? /(^|[\s;{])color:\s*var\(--text-4\)/m : /\bcolor:\s*['"`]var\(--text-4\)/
        if (patron.test(texto)) encontrados.push(path.relative(RAIZ, p))
      }
    }
    recorrer(RAIZ)
    expect(encontrados).toEqual([])
  })
})
