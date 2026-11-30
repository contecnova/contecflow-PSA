// Comprobación de tarjetas y separaciones (24-11-2026, paso 2 del programa de estabilidad de diseño).
// La usa scripts/kit_pendientes.mjs (sección `tarjetas` de kit-pendientes.json, cupo que solo baja).
//
// Dos reglas, contadas por hoja de estilos (fuera de src/components/ui y de src/index.css):
//   tarjetaAMano  una regla CSS con aspecto de tarjeta: fondo de superficie (`background: var(--surface-N)`), borde
//                 (`border: 1px solid …`) y radio, todo en la misma regla. Una tarjeta es SIEMPRE `<Card>` del kit
//                 (o `.ds-card` donde no haya componente): mismo fondo, borde, radio y relleno por tamaño (normal
//                 `--card-pad` 20 px, compacto `--card-pad-compacto` 12 px 16 px) y separación entre hijos `--card-gap`.
//                 No cuentan los controles y capas flotantes que comparten ese aspecto sin ser tarjetas (botones,
//                 campos, chips, pastillas, menús, desplegables, globos, modales, paneles laterales, pestañas…).
//   gapSinFlex    una regla con `gap` (o `row-gap`/`column-gap`) sin `display: flex|grid` y cuya clase no recibe
//                 ese `display` en ninguna otra regla de la aplicación: el `gap` no hace nada y los hijos quedan
//                 pegados (pasó con «Previsualizar» y con «Enviar»). Se pone el `display` o se usa `.ds-stack`/`.ds-row`.
// Ver docs/GUIA_DE_DISENO.md §8.5.
import fs from 'node:fs'
import path from 'node:path'
import { declaraciones, hojasFueraDelKit } from './comprobarCss.mjs'

export const COMPROBACIONES_TARJETAS = ['tarjetaAMano', 'rellenoDeTarjeta', 'gapSinFlex']

const RE_FONDO_SUPERFICIE = /var\(--surface-\d/
const RE_BORDE = /\bsolid\b/
const RE_RADIO_PILDORA = /9999|50%|--radius-full|999px/
/** Selectores que comparten el aspecto de tarjeta sin serlo (controles y capas flotantes). */
export const RE_NO_TARJETA = /btn|button|boton|\binput|select|textarea|campo|field|chip|pill|pildora|badge|tag\b|-tag|etiqueta|\btab\b|-tab|tabs|toggle|switch|seg(mento)?\b|menu|dropdown|desplegable|popover|tooltip|globo|modal|drawer|dialog|kbd|tecla|avatar|toast|search|buscador|buscar|option|opcion|::|:hover|:focus|:active|\[aria-|\[data-|placeholder|scrollbar|thumb|miniatura|galeria|lienzo|canvas|diagrama|ghost|drag|track|code\b|pre\b|bubble|burbuja/i
const RE_DISPLAY_FLEX = /^(inline-)?(flex|grid)$/

/** Agrupa las declaraciones de una hoja por regla: [{ selector, props: {prop: valor}, linea }]. */
export function reglas(texto) {
  const salida = []
  let actual = null
  for (const d of declaraciones(texto)) {
    if (!actual || actual.selector !== d.selector) {
      actual = { selector: d.selector, props: {}, linea: d.linea }
      salida.push(actual)
    }
    actual.props[d.propiedad] = d.valor
  }
  return salida
}

export function esTarjetaAMano(regla) {
  const p = regla.props
  const fondo = p.background ?? p['background-color']
  const borde = p.border
  const radio = p['border-radius']
  if (!fondo || !borde || !radio) return false
  if (!RE_FONDO_SUPERFICIE.test(fondo) || !RE_BORDE.test(borde)) return false
  if (RE_RADIO_PILDORA.test(radio) || /^0(px)?$/.test(radio)) return false
  if (/^\s*(@|from|to|\d)/.test(regla.selector)) return false
  // Un campo hecho a mano (quita el contorno, se redimensiona o hereda la letra) no es una tarjeta: va con los campos.
  if ('outline' in p || 'resize' in p || (p['font-family'] || '').trim() === 'inherit') return false
  if (pareceCapaOControl(p)) return false
  return !RE_NO_TARJETA.test(regla.selector)
}

const RE_TAMANO_FIJO = /^\d+(\.\d+)?(px|vh|vw|rem|em)$|^(min|max|clamp)\(/
/** Capas flotantes (modal, menú, panel fijo), lienzos y chips/barras comparten fondo, borde y radio sin ser tarjetas:
 *  posición fija/absoluta o z-index, en línea, ancho/alto fijos, relleno mínimo (≤ 5 px), radio o sombra de modal. */
function pareceCapaOControl(p) {
  if (/^(fixed|absolute)$/.test((p.position || '').trim()) || 'z-index' in p) return true
  if (/^inline/.test((p.display || '').trim())) return true
  if (RE_TAMANO_FIJO.test((p.width || '').trim()) || RE_TAMANO_FIJO.test((p.height || '').trim())) return true
  const pad = /^(\d+(\.\d+)?)px$/.exec((p.padding || '').trim().split(/\s+/)[0])
  if (pad && parseFloat(pad[1]) <= 5) return true
  if (/^(1[6-9]|[2-9]\d)px$|radius-xl/.test((p['border-radius'] || '').trim())) return true
  return /shadow-(sheet|modal|lg|xl)/.test(p['box-shadow'] || '')
}

/** Última clase de cada selector de una lista («.a .b, .c:hover» → ['b', 'c']). */
function clasesFinales(selector) {
  return selector.split(',').map((s) => {
    const m = /\.([\w-]+)[^.\s>+~]*\s*$/.exec(s.trim())
    return m ? m[1] : null
  }).filter(Boolean)
}

/** Clases que reciben `display: flex|grid` en alguna regla (kit incluido). */
function clasesConFlex(raiz) {
  const con = new Set()
  const todas = [...hojasFueraDelKit(raiz), 'src/index.css']
  const ui = path.join(raiz, 'src/components/ui')
  for (const e of fs.readdirSync(ui)) if (e.endsWith('.css')) todas.push(`src/components/ui/${e}`)
  for (const rel of todas) {
    for (const r of reglas(fs.readFileSync(path.join(raiz, rel), 'utf8'))) {
      if (RE_DISPLAY_FLEX.test((r.props.display || '').trim())) for (const c of clasesFinales(r.selector)) con.add(c)
    }
  }
  return con
}

/** Dónde aparece cada clase en el código (.tsx/.ts): { clase: [contexto, …] }; el contexto va desde la etiqueta
 *  que abre el elemento (`<div`, `<Drawer`…) hasta el final de la línea del uso. */
function usosEnCodigo(raiz, interesan) {
  const usos = new Map()
  const recorrer = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = path.join(dir, e.name)
      if (e.isDirectory()) { if (e.name !== 'node_modules') recorrer(p); continue }
      if (!/\.tsx?$/.test(e.name)) continue
      const texto = fs.readFileSync(p, 'utf8')
      for (const m of texto.matchAll(/[A-Za-z][\w-]*/g)) {
        if (!interesan.has(m[0]) || /[\w-]/.test(texto[m.index - 1] || '')) continue // `--x` o `a-x` no son la clase x
        const antes = texto.slice(Math.max(0, m.index - 800), m.index)
        const etiqueta = antes.search(/<[A-Za-z][\w.]*[^<]*$/)
        // hasta el final de la etiqueta (primer `>` que no sea de `=>`) o de la línea
        const resto = texto.slice(m.index, m.index + 400)
        const corte = resto.search(/(?<!=)>|\n/)
        const contexto = (etiqueta >= 0 ? antes.slice(etiqueta) : '') + (corte < 0 ? resto : resto.slice(0, corte))
        const l = usos.get(m[0])
        if (l) l.push(contexto); else usos.set(m[0], [contexto])
      }
    }
  }
  recorrer(path.join(raiz, 'src'))
  return usos
}

/** Raíces de componentes del kit que ya son flex (la clase se les pasa por `className`). */
const RE_COMPONENTE_FLEX = /<(Card|PortalCard|Drawer)\b/

/** El elemento ya es flex/grid por otra clase suya (`ds-card x`, `u-row-… x`) o por ser un componente flex del kit. */
function lineaConFlex(linea, conFlex) {
  if (RE_COMPONENTE_FLEX.test(linea)) return true
  for (const m of linea.matchAll(/[A-Za-z][\w-]*/g)) if (conFlex.has(m[0])) return true
  return false
}

export function esGapSinFlex(regla, ctx) {
  const p = regla.props
  const gaps = ['gap', 'row-gap', 'column-gap'].filter((g) => g in p)
  if (!gaps.length || gaps.every((g) => /^0(px)?$/.test(p[g].trim()))) return false // `gap: 0` solo anula
  if (RE_DISPLAY_FLEX.test((p.display || '').trim())) return false
  if (/^\s*@/.test(regla.selector)) return false
  const clases = clasesFinales(regla.selector)
  if (!clases.length) return false // selector de elemento (`ul`, `li`…): no se puede saber
  return clases.some((c) => {
    if (ctx.conFlex.has(c)) return false
    if (!ctx.usos) return true // primera pasada: candidata
    const lineas = ctx.usos.get(c)
    if (!lineas) return false // clase sin uso en el código: CSS muerto, no separa nada
    return lineas.some((l) => !lineaConFlex(l, ctx.conFlex))
  })
}

/** Controles del kit que comparten el aspecto de tarjeta sin serlo: una clase que solo se pasa a ellos no cuenta. */
const RE_CONTROL_DEL_KIT = /^<(Select|Input|Textarea|DateInput|CampoFecha|Checkbox|Switch|SelectRico|IconButton|GrupoDeOpciones|Opciones|Button)\b/
/** Raíces que ya son tarjeta del kit: `.ds-card` en la clase o `<Card>`/`<PortalCard>`. */
const RE_TARJETA_DEL_KIT = /(?<![\w-])ds-card(?![\w-])|<(Card|PortalCard)\b/
const RE_SELECTOR_TARJETA_DEL_KIT = /\.(ds-card|ui-card|portal-card)(?![\w-])/

function soloEnControles(regla, ctx) {
  const clases = clasesFinales(regla.selector)
  return clases.length > 0 && clases.every((c) => {
    const usos = ctx.usos?.get(c)
    return usos && usos.length && usos.every((u) => RE_CONTROL_DEL_KIT.test(u))
  })
}

/** `padding` propio (no 0) en una clase que va sobre una tarjeta del kit: el relleno es el del tamaño. */
export function esRellenoDeTarjeta(regla, ctx) {
  const pads = Object.entries(regla.props).filter(([k, v]) => /^padding/.test(k) && !/^0(px)?$/.test(v.trim()))
  if (!pads.length || /^\s*@/.test(regla.selector)) return false
  if (RE_SELECTOR_TARJETA_DEL_KIT.test(regla.selector)) return /^[^,\s>+~]*$/.test(regla.selector.trim()) // `.ds-card.x`, no `.ds-card .hijo`
  const clases = clasesFinales(regla.selector)
  if (!clases.length || /[\s>+~]/.test(regla.selector.trim().replace(/\s*,\s*/g, ','))) return false
  return clases.some((c) => (ctx.usos?.get(c) || []).some((u) => RE_TARJETA_DEL_KIT.test(u)))
}

/** Incumplimientos de una hoja: { comprobacion: [{ linea, selector }] }. */
export function analizarTarjetas(texto, ctx) {
  const r = Object.fromEntries(COMPROBACIONES_TARJETAS.map((c) => [c, []]))
  for (const regla of reglas(texto)) {
    if (esTarjetaAMano(regla) && !soloEnControles(regla, ctx)) r.tarjetaAMano.push({ linea: regla.linea, selector: regla.selector })
    if (esRellenoDeTarjeta(regla, ctx)) r.rellenoDeTarjeta.push({ linea: regla.linea, selector: regla.selector })
    if (esGapSinFlex(regla, ctx)) r.gapSinFlex.push({ linea: regla.linea, selector: regla.selector })
  }
  return r
}

/** Recuento por comprobación y fichero: { comprobacion: { fichero: n } }. */
export function recuentoTarjetas(raiz, detalle = false) {
  const conFlex = clasesConFlex(raiz)
  const hojas = Object.fromEntries(hojasFueraDelKit(raiz).map((rel) => [rel, fs.readFileSync(path.join(raiz, rel), 'utf8')]))
  // Solo se buscan en el código las clases que pueden incumplir: con `gap` sin `display` propio, con aspecto de
  // tarjeta o con relleno propio.
  const interesan = new Set()
  for (const texto of Object.values(hojas)) {
    for (const regla of reglas(texto)) {
      const candidata = esGapSinFlex(regla, { conFlex, usos: null }) || esTarjetaAMano(regla)
        || Object.keys(regla.props).some((k) => /^padding/.test(k))
      if (candidata) for (const c of clasesFinales(regla.selector)) interesan.add(c)
    }
  }
  const ctx = { conFlex, usos: usosEnCodigo(raiz, interesan) }
  const r = Object.fromEntries(COMPROBACIONES_TARJETAS.map((c) => [c, {}]))
  for (const [rel, texto] of Object.entries(hojas)) {
    const a = analizarTarjetas(texto, ctx)
    for (const c of COMPROBACIONES_TARJETAS) if (a[c].length) r[c][rel] = detalle ? a[c] : a[c].length
  }
  return r
}
