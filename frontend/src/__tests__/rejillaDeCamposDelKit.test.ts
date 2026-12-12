// @vitest-environment node
// 12-12-2026: los formularios en columnas salían desalineados porque cada pantalla montaba su propia
// rejilla (`grid-template-columns: repeat(auto-fit, minmax(...)); align-items: end`): con etiquetas de
// una y dos líneas, ayudas de distinta longitud o interruptores, nada cuadraba. La pieza única es
// `.ui-rejilla-campos` del kit (components/ui/index.css, con subgrid). Este vigilante impide que vuelva
// el patrón: ningún .css de src declara una rejilla `repeat(auto-fit|auto-fill, minmax(` alineada por
// abajo (`align-items: end`), ni en la misma regla ni repartida entre `.bloque` y `.bloque--modificador`.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const RAIZ = path.resolve(__dirname, '..')

/** `fichero::selector` → motivo. Solo filas de filtros en línea (campos + botón al final), no formularios. */
const EXCEPCIONES: Record<string, string> = {
  'components/pir/Pir.css::.pir-fila-editable':
    'fila de lista editable (KPI, beneficios, satisfacción) con la papelera al final: `end` deja la papelera a la altura de las cajas',
}

const REJILLA_FLUIDA = /grid-template-columns\s*:\s*repeat\(\s*auto-(fit|fill)\s*,\s*minmax\(/
const ALINEADA_ABAJO = /align-items\s*:\s*(flex-)?end\b/

function hojas(dir: string, salida: string[] = []): string[] {
  for (const nombre of fs.readdirSync(dir)) {
    const ruta = path.join(dir, nombre)
    if (fs.statSync(ruta).isDirectory()) { if (nombre !== 'node_modules') hojas(ruta, salida) }
    else if (nombre.endsWith('.css')) salida.push(ruta)
  }
  return salida
}

/** Reglas `selector { cuerpo }` de una hoja (las de dentro de @media también). */
function reglas(css: string): { selector: string; cuerpo: string }[] {
  const limpio = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const salida: { selector: string; cuerpo: string }[] = []
  for (const m of limpio.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    salida.push({ selector: m[1].trim().replace(/\s+/g, ' '), cuerpo: m[2] })
  }
  return salida
}

/** Selectores que repiten la rejilla que desalinea. */
function rejillasQueDesalinean(css: string): string[] {
  const todas = reglas(css)
  const abajo = new Set(todas.filter(r => ALINEADA_ABAJO.test(r.cuerpo)).flatMap(r => r.selector.split(',').map(s => s.trim())))
  const malas: string[] = []
  for (const r of todas) {
    if (!REJILLA_FLUIDA.test(r.cuerpo)) continue
    if (ALINEADA_ABAJO.test(r.cuerpo)) { malas.push(r.selector); continue }
    // `.bloque { align-items: end }` + `.bloque--mod { grid-template-columns: repeat(auto-fit, …) }`.
    const base = r.selector.split(',').map(s => s.trim().replace(/--[\w-]+$/, ''))
    if (base.some(b => b !== '' && abajo.has(b))) malas.push(r.selector)
  }
  return malas
}

describe('rejillas de formulario: la del kit', () => {
  it('detecta el patrón (misma regla y bloque + modificador)', () => {
    expect(rejillasQueDesalinean(`
      /* .x { grid-template-columns: repeat(auto-fit, minmax(1px, 1fr)); align-items: end; } */
      .a { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr)); gap: 4px; align-items: end; }
      .b { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
      .c { display: grid; align-items: end; }
      .c--4 { grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }
      .d { display: grid; grid-template-columns: 1fr 1fr auto; align-items: end; }
      @media (width <= 600px) { .e { grid-template-columns: repeat(auto-fit, minmax(90px, 1fr)); align-items: flex-end; } }
    `)).toEqual(['.a', '.c--4', '.e'])
  })

  it('ningún .css declara una rejilla auto-fit/auto-fill alineada por abajo', () => {
    const malas: string[] = []
    for (const hoja of hojas(RAIZ)) {
      const rel = path.relative(RAIZ, hoja).split(path.sep).join('/')
      for (const sel of rejillasQueDesalinean(fs.readFileSync(hoja, 'utf8'))) {
        if (!EXCEPCIONES[`${rel}::${sel}`]) malas.push(`${rel}::${sel}`)
      }
    }
    expect(malas, 'usa `className="ui-rejilla-campos"` del kit (y `ui-rejilla-campos__ancho` para toda la fila) en lugar de una '
      + 'rejilla propia con `align-items: end`; si es una fila de filtros en línea, añádela a EXCEPCIONES con el motivo').toEqual([])
  })

  it('las excepciones siguen existiendo', () => {
    const vivas = new Set<string>()
    for (const hoja of hojas(RAIZ)) {
      const rel = path.relative(RAIZ, hoja).split(path.sep).join('/')
      for (const sel of rejillasQueDesalinean(fs.readFileSync(hoja, 'utf8'))) vivas.add(`${rel}::${sel}`)
    }
    expect(Object.keys(EXCEPCIONES).filter(k => !vivas.has(k)), 'quita de EXCEPCIONES lo que ya no existe').toEqual([])
  })
})
