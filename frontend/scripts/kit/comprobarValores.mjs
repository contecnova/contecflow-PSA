// Comprobación de valores de diseño (24-11-2026, paso 5 del programa de estabilidad de diseño).
// La usa scripts/kit_pendientes.mjs (sección `valores` de kit-pendientes.json, cupo que solo baja).
//
// Todas las hojas de src (también el kit y src/index.css; no cuentan las definiciones de tokens `--x: …`) y
// todos los .tsx de src (sin tests):
//   radioLiteral            `border-radius` (o `border-*-radius`) con un valor en px → `--radius-xs|sm|md|lg|xl|full`
//                           (círculo: 50%).
//   espacioLiteral          `gap`, `row-gap`, `column-gap`, `padding*` o `margin*` con un valor en px → escala
//                           `--space-*` (0-5, 1, 1-5, 2, 3, 4, 5, 6, 8, 10, 12). Se permiten `0`, `1px` (ajuste
//                           óptico) y los negativos (compensan un relleno). Lo que no está en la escala se redondea al
//                           escalón más cercano; en empate, al de arriba.
//   colorSinToken           un color escrito a mano (#hex, rgb()/hsl() con números, `white`, `black`) fuera de las
//                           definiciones de tokens → token del tema (`--text-*`, `--surface-*`, `--accent*`,
//                           `--on-accent`, `--success|warning|danger|info…` y sus `-bg`/`-border`, `--shadow-*`,
//                           `--overlay*`). Si hace falta otra opacidad, `color-mix(in srgb, var(--x) N%, transparent)`.
//                           Completa a `colorLiteral` de comprobarCss.mjs (que mira solo fuera del kit y no ve los
//                           nombres de color).
//   altoDeControlAMano      `height`/`min-height` en px (20–48) en un control (campo, botón, interruptor…) que no
//                           cuentan ya `altoFijoControl`/`minAltoCampo` → `--alto-control-xs|sm|lg` o `--alto-control`.
//   estiloEnLineaNoVariable `style={…}` en un .tsx con propiedades CSS (`{ top: … }`, `{ gridColumn: … }`) o con
//                           variables cuyo valor es fijo (un literal o `COLOR.x`/`alpha(COLOR.x, …)`). Regla: en línea
//                           solo van VARIABLES CSS con valores calculados en ejecución (`style={{ '--x': valor }}`) y la
//                           hoja las lee (`width: var(--x)`); lo fijo va en una clase.
// Excepciones (no cuentan): los .tsx de gráficas y SVG que pintan con la paleta (`src/charts/`, CHART_COLORS) no tienen
// CSS; `.call-side` redefine tokens (definiciones, no cuentan). Ver docs/GUIA_DE_DISENO.md §2.6 y §5.
import fs from 'node:fs'
import path from 'node:path'
import { declaraciones, analizarCss } from './comprobarCss.mjs'

export const COMPROBACIONES_VALORES = ['radioLiteral', 'espacioLiteral', 'colorSinToken', 'altoDeControlAMano', 'estiloEnLineaNoVariable']

const sinVar = (v) => v.replace(/var\((?:[^()]|\([^()]*\))*\)/g, ' ')
const RE_PX = /(?<![\w.-])(\d+(?:\.\d+)?)px\b/g
const RE_ESPACIO = /^(gap|row-gap|column-gap|padding|padding-[a-z-]+|margin|margin-[a-z-]+)$/
const RE_COLOR = /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?)\(\s*[\d.]|(?<![\w-])(white|black)(?![\w-])/i
const RE_CONTROL = /\b(input|select|textarea)\b|-input|btn|button|boton|campo|control|ctrl|toggle|switch|interruptor|enviar|attach/i
const RE_ALTO = /^(2\d|3\d|4[0-8])px$/

/** Incumplimientos de una hoja: { comprobacion: n }. */
export function analizarValoresCss(texto) {
  const r = { radioLiteral: 0, espacioLiteral: 0, colorSinToken: 0, altoDeControlAMano: 0 }
  const yaContados = new Set()
  const a = analizarCss(texto)
  for (const x of [...a.altoFijoControl, ...a.minAltoCampo]) yaContados.add(x.linea)
  for (const d of declaraciones(texto)) {
    if (d.propiedad.startsWith('--')) continue
    const v = sinVar(d.valor)
    if (/radius/.test(d.propiedad)) for (const m of v.matchAll(RE_PX)) { if (+m[1] !== 0 && +m[1] < 999) r.radioLiteral++ }
    if (RE_ESPACIO.test(d.propiedad)) for (const m of v.matchAll(RE_PX)) { if (+m[1] > 1) r.espacioLiteral++ }
    if (RE_COLOR.test(d.valor)) r.colorSinToken++
    if ((d.propiedad === 'height' || d.propiedad === 'min-height') && RE_ALTO.test(d.valor.trim()) && RE_CONTROL.test(d.selector) && !yaContados.has(d.linea)) r.altoDeControlAMano++
  }
  return r
}

const CSS_CAMEL = /^(display|position|top|left|right|bottom|width|height|min|max|margin|padding|gap|grid|flex|color|background|border|font|line|text|opacity|transform|translate|transition|z|overflow|cursor|align|justify|white|inset|outline|boxShadow|fill|stroke|visibility|pointer|order|animation|scale|rotate|aspect)/
const FIJO = (v) => { const x = v.trim().replace(/\s+as\s+\w+$/, '').replace(/alpha\(COLOR\.\w+,\s*'\w+'\)/g, 'K').replace(/COLOR\.\w+/g, 'K').replace(/\$\{K\}/g, ''); return /^(K|'[^'$]*'|"[^"$]*"|`[^`$]*`|-?\d+(\.\d+)?)$/.test(x) }

/** Estilos en línea que no son «variable CSS con valor calculado» en un .tsx. */
export function analizarEstilosEnLinea(texto) {
  let n = 0
  for (const m of texto.matchAll(/\bstyle=\{/g)) {
    let prof = 0, j = m.index + 6
    for (; j < texto.length; j++) { if (texto[j] === '{') prof++; else if (texto[j] === '}') { prof--; if (prof === 0) break } }
    const expr = texto.slice(m.index + 7, j)
    const claves = [...expr.matchAll(/[{,]\s*([a-zA-Z][a-zA-Z0-9]*)\s*:(?!:)/g)].map((x) => x[1])
    if (claves.some((k) => CSS_CAMEL.test(k))) { n++; continue }
    const obj = /^\s*\{([\s\S]*)\}\s*(as\s+\w+\s*)?$/.exec(expr)
    if (!obj || obj[1].includes('...')) continue
    const props = obj[1].split(/,(?![^(]*\))(?![^`]*`)/).map((p) => p.trim()).filter(Boolean)
    const valores = props.map((p) => { const k = /^(\[[^\]]+\]|'[^']+'|"[^"]+")\s*:/.exec(p); return k ? p.slice(k[0].length) : null })
    if (valores.length && valores.every((v) => v !== null && FIJO(v))) n++
  }
  return n
}

/** Recuento por comprobación y fichero: { comprobacion: { fichero: n } }. */
export function recuentoValores(raiz) {
  const r = Object.fromEntries(COMPROBACIONES_VALORES.map((c) => [c, {}]))
  const recorrer = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name)
      if (e.isDirectory()) { if (e.name !== '__tests__') recorrer(p); continue }
      const rel = path.relative(raiz, p).split(path.sep).join('/')
      if (e.name.endsWith('.css')) {
        const a = analizarValoresCss(fs.readFileSync(p, 'utf8'))
        for (const [c, n] of Object.entries(a)) if (n) r[c][rel] = n
      } else if (/\.tsx$/.test(e.name) && !/\.test\./.test(e.name)) {
        const n = analizarEstilosEnLinea(fs.readFileSync(p, 'utf8'))
        if (n) r.estiloEnLineaNoVariable[rel] = n
      }
    }
  }
  recorrer(path.join(raiz, 'src'))
  return r
}
