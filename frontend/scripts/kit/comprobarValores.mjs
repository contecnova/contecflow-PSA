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
//                           PENDIENTE 94 (21-12-2026): un ternario o una plantilla cuyas ramas son todas fijas
//                           (`activo ? 'var(--accent)' : 'var(--surface-4)'`) también es fijo: va en una clase
//                           modificadora (`--activo`). El objeto se analiza con TypeScript, no partiendo por comas.
//   estiloCambiadoPorJs     PENDIENTE 94 (E, 21-12-2026). Un .ts/.tsx que cambia el estilo desde JS, donde el vigilante de
//                           `style={…}` no mira: `x.style.prop = …` (también `+=` y `x.style['prop'] = …`),
//                           `x.style.cssText = …`, `x.style = …`, `x.style.setProperty(…)`,
//                           `Object.assign(x.style, …)` y `x.setAttribute('style', …)`. El típico: el paso del ratón o el
//                           foco en onMouseEnter/onMouseLeave/onFocus/onBlur → `:hover`, `:focus`/`:focus-visible` o una
//                           clase modificadora en la hoja; un elemento creado con `document.createElement` → `className`.
//                           Legítimo (no cuenta), y solo esto:
//                           · geometría medida o que sigue al puntero: `left|top|right|bottom|inset|width|height|
//                             min/maxWidth|min/maxHeight|transform|translate` con un valor calculado (no un literal fijo):
//                             fantasmas de arrastre, capas colocadas junto al cursor o a un rectángulo medido, listas
//                             virtuales. Con un literal fijo (`left = '0px'`) cuenta: va en la clase.
//                           · `setProperty('--x', valorCalculado)`: una variable CSS con un valor de ejecución (color de
//                             un dato, acento del usuario), la misma regla que en línea. Con valor literal cuenta.
//                           · `removeProperty(…)`: quita lo puesto (vuelve a mandar la hoja); no pone estilo.
// Excepciones (no cuentan): los .tsx de gráficas y SVG que pintan con la paleta (`src/charts/`, CHART_COLORS) no tienen
// CSS; `.call-side` redefine tokens (definiciones, no cuentan). Ver docs/GUIA_DE_DISENO.md §2.6 y §5.
import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { declaraciones, analizarCss } from './comprobarCss.mjs'

export const COMPROBACIONES_VALORES = ['radioLiteral', 'espacioLiteral', 'colorSinToken', 'altoDeControlAMano', 'estiloEnLineaNoVariable', 'estiloCambiadoPorJs']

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
// PENDIENTE 94 (21-12-2026): también es fijo un ternario cuyas ramas son todas fijas (`activo ? '1' : '0'`) y una
// plantilla cuyos huecos son todos fijos (`${abierto ? 'a' : 'b'}`): la condición se lleva a una clase modificadora.
const fijoAst = (e) => {
  if (!e) return false
  switch (e.kind) {
    case ts.SyntaxKind.StringLiteral: case ts.SyntaxKind.NumericLiteral: case ts.SyntaxKind.NoSubstitutionTemplateLiteral: return true
    case ts.SyntaxKind.PrefixUnaryExpression: return e.operand.kind === ts.SyntaxKind.NumericLiteral
    case ts.SyntaxKind.ParenthesizedExpression: case ts.SyntaxKind.AsExpression: return fijoAst(e.expression)
    case ts.SyntaxKind.PropertyAccessExpression: return /^COLOR\.\w+$/.test(e.getText())
    case ts.SyntaxKind.CallExpression: return /^alpha\(COLOR\.\w+,\s*'\w+'\)$/.test(e.getText())
    case ts.SyntaxKind.ConditionalExpression: return fijoAst(e.whenTrue) && fijoAst(e.whenFalse)
    case ts.SyntaxKind.TemplateExpression: return e.templateSpans.every((s) => fijoAst(s.expression))
    default: return false
  }
}

/** Estilos en línea que no son «variable CSS con valor calculado» en un .tsx. */
export function analizarEstilosEnLinea(texto, lineas = null) {
  let n = 0
  for (const m of texto.matchAll(/\bstyle=\{/g)) {
    let prof = 0, j = m.index + 6
    for (; j < texto.length; j++) { if (texto[j] === '{') prof++; else if (texto[j] === '}') { prof--; if (prof === 0) break } }
    const expr = texto.slice(m.index + 7, j)
    const claves = [...expr.matchAll(/[{,]\s*([a-zA-Z][a-zA-Z0-9]*)\s*:(?!:)/g)].map((x) => x[1])
    const linea = () => lineas?.push(texto.slice(0, m.index).split('\n').length)
    if (claves.some((k) => CSS_CAMEL.test(k))) { n++; linea(); continue }
    // Objeto literal sin `...`: cuenta si todos sus valores son fijos (se analiza con TypeScript: las plantillas y los
    // ternarios con comas o comillas no rompen el reparto en propiedades).
    const sf = ts.createSourceFile('e.ts', `(${expr})`, ts.ScriptTarget.Latest, true)
    let o = sf.statements.length === 1 && sf.statements[0].kind === ts.SyntaxKind.ExpressionStatement ? sf.statements[0].expression : null
    while (o && (o.kind === ts.SyntaxKind.ParenthesizedExpression || o.kind === ts.SyntaxKind.AsExpression)) o = o.expression
    if (!o || o.kind !== ts.SyntaxKind.ObjectLiteralExpression || !o.properties.length) continue
    if (o.properties.every((p) => p.kind === ts.SyntaxKind.PropertyAssignment && fijoAst(p.initializer))) { n++; linea() }
  }
  return n
}

// PENDIENTE 94 (E): propiedades de geometría que pueden ir desde JS si su valor se calcula (medida o puntero).
const GEOMETRIA_JS = new Set(['left', 'top', 'right', 'bottom', 'inset', 'width', 'height', 'minWidth', 'minHeight', 'maxWidth', 'maxHeight', 'transform', 'translate'])
const esPropiedad = (e, nombre) => e && e.kind === ts.SyntaxKind.PropertyAccessExpression && e.name.text === nombre
const textoLiteral = (e) => e && (e.kind === ts.SyntaxKind.StringLiteral || e.kind === ts.SyntaxKind.NoSubstitutionTemplateLiteral) ? e.text : null

/** Cambios de estilo desde JS (ver `estiloCambiadoPorJs` en la cabecera) en un .ts/.tsx. */
export function analizarEstiloDesdeJs(texto, lineas = null, nombre = 'f.tsx') {
  if (!/\.style\b|setAttribute\(\s*['"`]style/.test(texto)) return 0
  const sf = ts.createSourceFile(nombre, texto, ts.ScriptTarget.Latest, true, nombre.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS)
  let n = 0
  const contar = (nodo) => { n++; lineas?.push(sf.getLineAndCharacterOfPosition(nodo.getStart(sf)).line + 1) }
  const visitar = (nodo) => {
    const k = nodo.kind
    if (k === ts.SyntaxKind.BinaryExpression && nodo.operatorToken.kind >= ts.SyntaxKind.FirstAssignment && nodo.operatorToken.kind <= ts.SyntaxKind.LastAssignment) {
      const izq = nodo.left
      if (esPropiedad(izq, 'style')) contar(nodo)
      else if ((izq.kind === ts.SyntaxKind.PropertyAccessExpression || izq.kind === ts.SyntaxKind.ElementAccessExpression) && esPropiedad(izq.expression, 'style')) {
        const prop = izq.kind === ts.SyntaxKind.PropertyAccessExpression ? izq.name.text : textoLiteral(izq.argumentExpression)
        if (!(prop && GEOMETRIA_JS.has(prop) && !fijoAst(nodo.right))) contar(nodo)
      }
    } else if (k === ts.SyntaxKind.CallExpression) {
      const f = nodo.expression, a = nodo.arguments
      if (esPropiedad(f, 'setProperty') && esPropiedad(f.expression, 'style')) {
        if (!((textoLiteral(a[0]) ?? '').startsWith('--') && !fijoAst(a[1]))) contar(nodo)
      } else if (f.kind === ts.SyntaxKind.PropertyAccessExpression && f.getText(sf) === 'Object.assign' && esPropiedad(a[0], 'style')) contar(nodo)
      else if (esPropiedad(f, 'setAttribute') && textoLiteral(a[0]) === 'style') contar(nodo)
    }
    ts.forEachChild(nodo, visitar)
  }
  visitar(sf)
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
      } else if (/\.tsx?$/.test(e.name) && !/\.d\.ts$|\.test\./.test(e.name)) {
        const texto = fs.readFileSync(p, 'utf8')
        if (e.name.endsWith('.tsx')) {
          const n = analizarEstilosEnLinea(texto)
          if (n) r.estiloEnLineaNoVariable[rel] = n
        }
        const m = analizarEstiloDesdeJs(texto, null, e.name)
        if (m) r.estiloCambiadoPorJs[rel] = m
      }
    }
  }
  recorrer(path.join(raiz, 'src'))
  return r
}
