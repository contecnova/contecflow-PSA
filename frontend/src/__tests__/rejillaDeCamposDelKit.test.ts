// @vitest-environment node
// 12-12-2026: los formularios en columnas salían desalineados porque cada pantalla montaba su propia
// rejilla (`grid-template-columns: repeat(auto-fit, minmax(...)); align-items: end`): con etiquetas de
// una y dos líneas, ayudas de distinta longitud o interruptores, nada cuadraba. La pieza única es
// `.ui-rejilla-campos` del kit (components/ui/index.css, con subgrid). Este vigilante impide que vuelva
// el patrón: ningún .css de src declara una rejilla `repeat(auto-fit|auto-fill, minmax(` alineada por
// abajo (`align-items: end`), ni en la misma regla ni repartida entre `.bloque` y `.bloque--modificador`.
// Segunda regla (12-12-2026): tampoco hay rejillas de formulario de columnas FIJAS (`1fr 1fr`, `repeat(2, …)`,
// `2fr 1fr 1fr`…) con nombre de formulario (`form`, `campo`, `field`, `rejilla`): se quedaban a una columna
// en móvil con CSS por pantalla y cada una alineaba a su manera; el kit lo resuelve con `--ancho-min-campo`.
// Tercera regla (13-12-2026): tampoco hay campos «a mano» que sustituyan a la rejilla: ni un `<label className="xxx-field">`
// propio en un .tsx (ChatAdminPage tenía `Field`/`.cadm-field`) ni una fila flex con hijos `.ui-field` dimensionados con
// `flex:` (`.prv-tramo`). Un botón de fila junto a campos con etiqueta va en `.ui-rejilla-campos__accion` (kit).
// Cuarta regla (13-12-2026): tampoco hay campos de formulario dentro de las utilidades de columnas fijas `u-grid2-*` /
// `u-grid3-*` (`<div className="u-grid2-14">` con `Input`/`Select`/… dentro): son 2 columnas sin móvil ni alineación de
// etiquetas, ayudas y errores. Los campos van en `ui-rejilla-campos`; `u-grid2-*` queda para tarjetas, KPI y datos.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const RAIZ = path.resolve(__dirname, '..')

/** `fichero::selector` → motivo. Solo filas de filtros en línea (campos + botón al final), no formularios. */
const EXCEPCIONES: Record<string, string> = {
  'components/pir/Pir.css::.pir-fila-editable':
    'fila de lista editable (KPI, beneficios, satisfacción) con la papelera al final: `end` deja la papelera a la altura de las cajas',
}

/** `fichero::selector` → motivo. Diseños de dos zonas (formulario + panel lateral), no rejillas de campos. */
const FIJAS_PERMITIDAS: Record<string, string> = {
  'components/ausencias/ausencias.css::.aus-formulario': 'dos zonas (campos + resumen lateral), no una rejilla de campos',
  'components/horas-extra/horas-extra.css::.hext-formulario': 'dos zonas (campos + resumen lateral), no una rejilla de campos',
  'components/lecciones/FormularioDeLeccion.css::.formulario-de-leccion-m1': 'dos zonas (campos + lateral de 320px), no una rejilla de campos',
}

/** Columnas fijas: `repeat(N, …)` con N literal ≥ 2, o varias pistas `1fr`/`2fr`/`minmax(..)`/`NNpx` seguidas. */
const COLUMNAS_FIJAS = /grid-template-columns\s*:\s*(repeat\(\s*[2-9]\s*,|(?:\d*\.?\d*fr|minmax\([^)]*\)|\d+px)(?:\s+(?:\d*\.?\d*fr|minmax\([^)]*\)|\d+px))+)/
/** Clase con pinta de rejilla de formulario (la del kit y la de filtros de lista quedan fuera). */
const NOMBRE_DE_FORMULARIO = /\.(?!ui-)[\w-]*(form|campo|field|rejilla)/i

const REJILLA_FLUIDA = /grid-template-columns\s*:\s*repeat\(\s*auto-(fit|fill)\s*,\s*minmax\(/
const ALINEADA_ABAJO = /align-items\s*:\s*(flex-)?end\b/

function hojas(dir: string, salida: string[] = [], extension = '.css'): string[] {
  for (const nombre of fs.readdirSync(dir)) {
    const ruta = path.join(dir, nombre)
    if (fs.statSync(ruta).isDirectory()) { if (nombre !== 'node_modules') hojas(ruta, salida, extension) }
    else if (nombre.endsWith(extension)) salida.push(ruta)
  }
  return salida
}

/** Etiqueta de campo propia: `<label className="algo-field">` (el kit pone la etiqueta del campo). */
const ETIQUETA_PROPIA = /<label\s+className=["'](?!ui-|ds-)[\w-]*-field\b/
/** Filas flex de campos del kit: un selector con `.ui-field` como hijo que se dimensiona con `flex:`. */
function filasFlexDeCampos(css: string): string[] {
  return reglas(css).filter(r => /\.ui-field\b/.test(r.selector) && /(^|[;\s])flex\s*:/.test(r.cuerpo)
    && !/\.ui-rejilla-campos/.test(r.selector)).map(r => r.selector)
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

/** Selectores de rejillas de formulario de columnas fijas. */
function rejillasFijasDeFormulario(css: string): string[] {
  return reglas(css).filter(r => COLUMNAS_FIJAS.test(r.cuerpo))
    .flatMap(r => r.selector.split(',').map(s => s.trim()))
    .filter(sel => NOMBRE_DE_FORMULARIO.test(sel))
}

/** Componentes que son campos de formulario (o su envoltorio). */
const CAMPO_DE_FORMULARIO = /<(Input|Select|Textarea|DateInput|CampoFecha|FormField|Checkbox|Switch|Segmentado|GrupoDeOpciones|ClientSelect|UserSelect|ProjectSelect|PortalField|PortalInput|PortalSelect|PortalTextarea)\b/
const UTILIDAD_DE_COLUMNAS = /<div\s+className="[^"]*\bu-grid[23]-\d+\b[^"]*"/

/** Contenedores `u-gridN-NN` de un .tsx cuyo contenido incluye un campo de formulario (línea de apertura). */
function columnasFijasConCampos(tsx: string): string[] {
  const lineas = tsx.replace(/\r\n/g, '\n').split('\n')
  const malas: string[] = []
  lineas.forEach((linea, i) => {
    if (!UTILIDAD_DE_COLUMNAS.test(linea)) return
    let profundidad = 0
    let fin = i
    for (; fin < lineas.length; fin++) {
      profundidad += (lineas[fin].match(/<div[\s>]/g) || []).length - (lineas[fin].match(/<\/div>/g) || []).length
      if (profundidad <= 0) break
    }
    if (CAMPO_DE_FORMULARIO.test(lineas.slice(i, fin + 1).join('\n'))) malas.push(`${i + 1}: ${linea.trim().slice(0, 60)}`)
  })
  return malas
}

describe('rejillas de formulario: la del kit', () => {
  it('detecta campos dentro de columnas fijas `u-grid2-*` (sin falsos positivos)', () => {
    expect(columnasFijasConCampos(`
      <div className="u-grid2-14">
        <div className="u-col-full"><Input label="a" /></div>
      </div>
      <div className="u-grid2-12">
        <div><KpiCard label="a" /></div>
        <div className="ds-card"><span>dato</span></div>
      </div>
      <div className="u-grid3-10"><Select label="b"><option /></Select></div>
      <div className="ui-rejilla-campos"><Input label="c" /></div>
      <div className="u-grid2-10">
        <div className="tkd-fact"><div className="tkd-eyebrow">x</div></div>
      </div>
      <div className="u-grid2-12">
        <PortalField label="p"><PortalInput /></PortalField>
      </div>
    `).map(x => x.split(':')[0])).toEqual(['2', '9', '14'])
  })

  it('ningún .tsx mete campos de formulario en `u-grid2-*` / `u-grid3-*` (usa `ui-rejilla-campos`)', () => {
    const malas: string[] = []
    for (const f of hojas(RAIZ, [], '.tsx')) {
      if (f.includes(`${path.sep}__tests__${path.sep}`)) continue
      for (const m of columnasFijasConCampos(fs.readFileSync(f, 'utf8'))) malas.push(`${path.relative(RAIZ, f).split(path.sep).join('/')}:${m}`)
    }
    expect(malas, 'los campos de un formulario van en `<div className="ui-rejilla-campos">` (components/ui/index.css); `u-grid2-*` '
      + 'es solo para tarjetas, KPI y bloques de datos').toEqual([])
  })


  it('detecta rejillas de formulario de columnas fijas (sin falsos positivos)', () => {
    expect(rejillasFijasDeFormulario(`
      .a-form-grid { display: grid; grid-template-columns: 1fr 1fr; }
      .b-campos { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      @media (width <= 600px) { .c-rejilla { grid-template-columns: 2fr 1fr 1fr; } }
      .d-form, .e-kpis { grid-template-columns: minmax(0, 1fr) 320px; }
      .ui-filtros-lista__rejilla { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .f-kpis { grid-template-columns: 1fr 1fr; }
      .g-form { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }
      .h-form { grid-template-columns: 1fr; }
      .i-form { grid-template-columns: auto 1fr; }
    `)).toEqual(['.a-form-grid', '.b-campos', '.c-rejilla', '.d-form'])
  })

  it('ningún .css declara una rejilla de formulario de columnas fijas', () => {
    const malas: string[] = []
    for (const hoja of hojas(RAIZ)) {
      const rel = path.relative(RAIZ, hoja).split(path.sep).join('/')
      for (const sel of rejillasFijasDeFormulario(fs.readFileSync(hoja, 'utf8'))) {
        if (!FIJAS_PERMITIDAS[`${rel}::${sel}`]) malas.push(`${rel}::${sel}`)
      }
    }
    expect(malas, 'usa `className="ui-rejilla-campos"` del kit (con `--ancho-min-campo` si hace falta otro ancho de columna); si es '
      + 'un diseño de dos zonas (formulario + panel) y no una rejilla de campos, añádelo a FIJAS_PERMITIDAS con el motivo').toEqual([])
  })

  it('las excepciones de columnas fijas siguen existiendo', () => {
    const vivas = new Set<string>()
    for (const hoja of hojas(RAIZ)) {
      const rel = path.relative(RAIZ, hoja).split(path.sep).join('/')
      for (const sel of rejillasFijasDeFormulario(fs.readFileSync(hoja, 'utf8'))) vivas.add(`${rel}::${sel}`)
    }
    expect(Object.keys(FIJAS_PERMITIDAS).filter(k => !vivas.has(k)), 'quita de FIJAS_PERMITIDAS lo que ya no existe').toEqual([])
  })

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

  it('detecta etiquetas de campo propias y filas flex de campos (sin falsos positivos)', () => {
    expect(ETIQUETA_PROPIA.test('<label className="cadm-field"><span/></label>')).toBe(true)
    expect(ETIQUETA_PROPIA.test('<label className="ui-field">')).toBe(false)
    expect(ETIQUETA_PROPIA.test('<label className="u-row-8">')).toBe(false)
    expect(filasFlexDeCampos(`
      .a-tramo > .ui-field { flex: 1 1 110px; min-width: 0; }
      .b { display: flex; flex: 1; }
      .ui-rejilla-campos > .ui-field { display: grid; }
      .c .ui-field { margin: 0; }
    `)).toEqual(['.a-tramo > .ui-field'])
  })

  it('ningún .tsx monta su propia etiqueta de campo (`<label className="xxx-field">`)', () => {
    const malas = hojas(RAIZ, [], '.tsx')
      .filter(f => !f.includes(`${path.sep}__tests__${path.sep}`) && ETIQUETA_PROPIA.test(fs.readFileSync(f, 'utf8')))
      .map(f => path.relative(RAIZ, f).split(path.sep).join('/'))
    expect(malas, 'usa `Input`/`Select`/`Textarea`/`FormField` del kit con `label` dentro de `.ui-rejilla-campos`').toEqual([])
  })

  it('ningún .css dimensiona los `.ui-field` de una fila con `flex:` (usa la rejilla del kit)', () => {
    const malas: string[] = []
    for (const hoja of hojas(RAIZ)) {
      const rel = path.relative(RAIZ, hoja).split(path.sep).join('/')
      for (const sel of filasFlexDeCampos(fs.readFileSync(hoja, 'utf8'))) malas.push(`${rel}::${sel}`)
    }
    expect(malas, 'campos + botón en una fila: `.ui-rejilla-campos` con `.ui-rejilla-campos--con-accion` y el botón en '
      + '`.ui-rejilla-campos__accion` (components/ui/index.css)').toEqual([])
  })

  it('el kit define la acción en la fila (`__accion`, subgrid) y el modificador `--con-accion`', () => {
    const kit = reglas(fs.readFileSync(path.join(RAIZ, 'components/ui/index.css'), 'utf8'))
    const accion = kit.find(r => r.selector === '.ui-rejilla-campos > .ui-rejilla-campos__accion')
    expect(accion?.cuerpo).toMatch(/grid-template-rows\s*:\s*subgrid/)
    expect(kit.some(r => r.selector === '.ui-rejilla-campos > .ui-rejilla-campos__accion > *' && /grid-row\s*:\s*2/.test(r.cuerpo))).toBe(true)
    expect(kit.some(r => r.selector === '.ui-rejilla-campos--con-accion' && /--ancho-min-campo/.test(r.cuerpo))).toBe(true)
  })
})
