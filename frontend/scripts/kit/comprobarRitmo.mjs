// Comprobación del ritmo de página (30-11-2026, punto 11 de diseño).
// La usa scripts/kit_pendientes.mjs (sección `ritmo` de kit-pendientes.json, cupo que solo baja).
// Regla: docs/GUIA_DE_DISENO.md §8 («Separación entre bloques de la página»).
//
// La página (`PageShell` → `.page-content`, `<Page>` → `.ds-page`, la incrustada → `.page-shell--incrustada`) es una
// columna flex que separa sus bloques con un solo hueco (`--space-5`) y anula los márgenes verticales de sus bloques
// (también los de dentro de un envoltorio sin clase o de un panel de pestaña sin clase). Una regla de la pantalla
// que vuelve a poner margen a un bloque de la página con `!important` o con más especificidad (`.ds-row-wrap.x`,
// `#id`…) suma su margen al hueco: doble espacio. Eso cuenta:
//   margenSobreElHueco  bloque directo de PageShell/Page (o de su envoltorio sin clase) cuya clase recibe un margen
//                       vertical (margin, margin-top/bottom/block) con `!important` o con especificidad ≥ (0,2,0),
//                       en una hoja fuera del kit.
import fs from 'node:fs'
import path from 'node:path'
import { parse } from '@typescript-eslint/parser'
import { declaraciones, hojasFueraDelKit } from './comprobarCss.mjs'

export const COMPROBACIONES_RITMO = ['margenSobreElHueco']

const RE_MARGEN = /^margin(-top|-bottom|-block(-start|-end)?)?$/
const RE_CERO = /^0(px)?(\s+0(px)?)*\s*(!important)?$/

/** Especificidad (ids, clases) de un selector, sin contar `:where()`. */
function especificidad(sel) {
  const s = sel.replace(/:where\([^)]*\)/g, '')
  return [(s.match(/#[\w-]+/g) || []).length, (s.match(/\.[\w-]+|\[[^\]]+\]|:(?!:)(?!where)[\w-]+/g) || []).length]
}

/** { clase: [{ hoja, linea, selector, valor }] } de los márgenes verticales que ganan al hueco. */
function margenesQueGanan(raiz) {
  const r = new Map()
  for (const rel of hojasFueraDelKit(raiz)) {
    for (const d of declaraciones(fs.readFileSync(path.join(raiz, rel), 'utf8'))) {
      if (!RE_MARGEN.test(d.propiedad) || RE_CERO.test(d.valor.trim())) continue
      // `margin: 0 auto` y similares no tocan el eje vertical
      if (d.propiedad === 'margin' && /^0(px)?(\s+\S+)?\s*(!important)?$/.test(d.valor.trim())) continue
      for (const sel of d.selector.split(',')) {
        const m = /\.([\w-]+)[^.\s>+~]*\s*$/.exec(sel.trim())
        if (!m || /^\s*@/.test(sel)) continue
        const [ids, clases] = especificidad(sel.trim())
        if (!/!important/.test(d.valor) && ids === 0 && clases < 2) continue
        const l = r.get(m[1]) ?? []
        l.push({ hoja: rel, linea: d.linea, selector: sel.trim(), valor: d.valor })
        r.set(m[1], l)
      }
    }
  }
  return r
}

const nombre = (o) => (o && o.name && o.name.type === 'JSXIdentifier' ? o.name.name : null)
function clasesEstaticas(o, s) {
  const a = o.attributes.find((x) => x.type === 'JSXAttribute' && x.name && x.name.name === 'className')
  if (!a || !a.value) return []
  return s.slice(a.value.range[0], a.value.range[1]).match(/[A-Za-z][\w-]*/g) || []
}
const sinClase = (o) => /^(div|section)$/.test(nombre(o) || '') && !o.attributes.some((x) => x.type === 'JSXAttribute' && x.name && x.name.name === 'className')

/** Bloques de la página: hijos directos (a través de fragmentos, `&&`, ternarios y `.map`) y, si un hijo es un
 *  envoltorio sin clase, los de dentro. */
function bloques(el) {
  const out = []
  const visitar = (n, dentro) => {
    if (!n) return
    if (n.type === 'JSXElement') {
      out.push(n)
      if (!dentro && sinClase(n.openingElement)) n.children.forEach((h) => visitar(h, true))
    } else if (n.type === 'JSXFragment') n.children.forEach((h) => visitar(h, dentro))
    else if (n.type === 'JSXExpressionContainer') visitar(n.expression, dentro)
    else if (n.type === 'LogicalExpression') visitar(n.right, dentro)
    else if (n.type === 'ConditionalExpression') { visitar(n.consequent, dentro); visitar(n.alternate, dentro) }
    else if (n.type === 'CallExpression' && n.arguments[0] && /Function/.test(n.arguments[0].type) && n.arguments[0].body.type !== 'BlockStatement') visitar(n.arguments[0].body, dentro)
  }
  el.children.forEach((h) => visitar(h, false))
  return out
}

function elementos(n, out) {
  if (!n || typeof n.type !== 'string') return
  if (n.type === 'JSXElement') out.push(n)
  for (const k of Object.keys(n)) {
    if (k === 'loc' || k === 'range' || k === 'parent') continue
    const v = n[k]
    if (Array.isArray(v)) v.forEach((x) => elementos(x, out)); else if (v && typeof v.type === 'string') elementos(v, out)
  }
}

function tsx(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules' && e.name !== '__tests__') tsx(p, salida) } else if (/\.tsx$/.test(e.name) && !/\.test\.tsx$/.test(e.name)) salida.push(p)
  }
  return salida
}

/** Recuento por comprobación y fichero (.tsx de la pantalla): { comprobacion: { fichero: n } }. */
export function recuentoRitmo(raiz, detalle = false) {
  const r = Object.fromEntries(COMPROBACIONES_RITMO.map((c) => [c, {}]))
  const margenes = margenesQueGanan(raiz)
  for (const f of tsx(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (rel.startsWith('src/components/ui/')) continue
    const s = fs.readFileSync(f, 'utf8')
    if (!/<(PageShell|Page)\b/.test(s)) continue
    let ast
    try { ast = parse(s, { jsx: true, range: true, loc: true }) } catch { continue }
    const els = []
    elementos(ast, els)
    for (const el of els) {
      if (!/^(PageShell|Page)$/.test(nombre(el.openingElement) || '')) continue
      for (const b of bloques(el)) {
        for (const c of clasesEstaticas(b.openingElement, s)) {
          for (const m of margenes.get(c) || []) {
            if (detalle) (r.margenSobreElHueco[rel] ??= []).push(`${b.loc.start.line} .${c} ← ${m.hoja}:${m.linea} ${m.selector} { ${m.valor} }`)
            else r.margenSobreElHueco[rel] = (r.margenSobreElHueco[rel] || 0) + 1
          }
        }
      }
    }
  }
  for (const c of COMPROBACIONES_RITMO) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
