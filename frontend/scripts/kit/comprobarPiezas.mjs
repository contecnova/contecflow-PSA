// Comprobación de piezas hechas a mano (21-12-2026, PENDIENTE 99). La usa scripts/kit_pendientes.mjs (sección
// `piezas` de kit-pendientes.json, nace en 0 y solo puede encoger). Al dar nombre con sentido a las clases CSS
// (`*-pie-acciones`, `*-barra-*`, `*-celda-*`, `*-etiqueta-*`…) salieron piezas que repetían una del kit con su
// propio CSS y que ninguna regla veía: se miran por sus DECLARACIONES y por dónde se usan, no solo por el nombre.
// Ver docs/GUIA_DE_DISENO.md §8.12.
//
// Seis reglas, contadas por fichero (.tsx fuera de components/ui, salvo `esqueletoAMano`, que mira también el kit):
//   pieAMano        `<div className="x">` con SOLO botones dentro (Button, PortalButton, EnlaceBoton, IconButton…) cuya
//                   clase propia (no utilidad de index.css) es una fila flex alineada a la derecha o a los extremos
//                   (`justify-content: flex-end|end|space-between`), dentro de un diálogo (Modal, PortalModal, Drawer)
//                   o con nombre de pie (`pie`, `foot`, `botonera`, `botones-derecha`). Es `<PieDeModal>` (en un
//                   formulario incrustado, `<PieDeModal enLinea>`).
//   botonAMano      `<Pulsable>`/`<button>` con contenido de botón (texto, expresiones e iconos; nada de bloques) cuya
//                   clase propia lo pinta como un botón del kit: fondo de acento, peligro o éxito con texto `--on-*`
//                   (→ `Button`), quita fondo y borde otra vez con un color de texto (`background: none` +
//                   `border: none` → `Button variant="link"`; `Pulsable` ya los quita), o es una pestaña o un filtro
//                   por nombre (`pestana`, `filtro` → `Tabs`, `Segmentado` o `Chip`). Excepciones: el botón que ya lleva
//                   `eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: …` (motivo escrito en el propio
//                   botón) y los ficheros de BOTONES_PERMITIDOS.
//   barraAMano      `role="progressbar"` escrito a mano o un relleno con ancho en % por variable (`'--x-width': `${n}%``)
//                   → `<BarraDeProgreso>` (o `LoadBar`), con su tono por token, alto con nombre y accesible.
//   celdaConRelleno `<th>`/`<td>` dentro de `TablaSimple`/`Tabla` con una clase propia que pone `padding`: el relleno de
//                   la celda lo da la densidad de la tabla (`densidad="compacta|normal|comoda"`).
//   insigniaAMano   `<span>`/`<div>` con clase de etiqueta o insignia (`etiqueta`, `insignia`) que pinta una pastilla:
//                   relleno + radio + fondo o borde → `StatusBadge` (tono por `kind`; color de un dato por `color`).
//   esqueletoAMano  `className="skeleton-line|skeleton-rect|skeleton-circle"` fuera de `<Esqueleto>` (kit,
//                   components/ui/Skeletons.tsx), o una regla `.uiskel-*` con `height`/`width`: el alto es una
//                   variante con nombre de `Esqueleto` (`alto="titulo|control|kpi|…"`) y el ancho, la prop `ancho`.
//
// Las cajas de aviso hechas a mano (`*-aviso-*` con fondo de tono) las ve `avisoPropio` (sección `estados`) y las
// rejillas de campos propias, `src/__tests__/rejillaDeCamposDelKit.test.ts`.
import fs from 'node:fs'
import path from 'node:path'

export const COMPROBACIONES_PIEZAS = ['pieAMano', 'botonAMano', 'barraAMano', 'celdaConRelleno', 'insigniaAMano', 'esqueletoAMano']

/** `fichero` → motivo. Barras con `role="progressbar"` que no son una barra de avance de la página. */
export const BARRAS_PERMITIDAS = {
  'src/components/layout/TopProgressBar.tsx': 'barra de carga de la navegación, fija arriba del todo y animada (no es un avance de un dato)',
}

/** `fichero` → motivo. Ficheros con un botón propio a propósito (motivo escrito). */
export const BOTONES_PERMITIDOS = {
  'src/components/chat/BotonDeChat.tsx': 'botón redondo de enviar o grabar del editor del chat único (src/components/chat): es la pieza compartida de todos los chats, no una pantalla',
  'src/pages/DemandaPage.tsx': 'la cifra de una métrica (`dem-metrica__filtro`) se pulsa para filtrar la lista: es la propia cifra de la tarjeta, con su tamaño, no un chip de filtro ni una pestaña',
}

const FUERA = /^src\/(__tests__\/|i18n\/)|\.test\.tsx?$/
const KIT = /^src\/components\/ui\//

function archivos(dir, ext, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules') archivos(p, ext, salida) } else if (e.name.endsWith(ext)) salida.push(p)
  }
  return salida
}

/** Reglas `selector { cuerpo }` de una hoja (también las de dentro de @media). */
export function reglasCss(css) {
  const limpio = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const salida = []
  for (const m of limpio.matchAll(/([^{}]+)\{([^{}]*)\}/g)) salida.push({ selector: m[1].trim().replace(/\s+/g, ' '), cuerpo: m[2] })
  return salida
}

function propiedades(cuerpo) {
  const p = {}
  for (const d of cuerpo.split(';')) {
    const i = d.indexOf(':')
    if (i > 0) p[d.slice(0, i).trim().toLowerCase()] = d.slice(i + 1).trim()
  }
  return p
}

/** Clases propias de una sola clase (`.x { … }`) → { hoja, props } (las declaraciones de todas sus reglas juntas). */
export function clasesPropias(hojas) {
  const clases = new Map()
  for (const { rel, css } of hojas) {
    for (const r of reglasCss(css)) {
      for (const s of r.selector.split(',')) {
        const m = /^\.([\w-]+)$/.exec(s.trim())
        if (!m) continue
        const previa = clases.get(m[1]) ?? { hoja: rel, props: {} }
        Object.assign(previa.props, propiedades(r.cuerpo))
        clases.set(m[1], previa)
      }
    }
  }
  return clases
}

/** Fin de la etiqueta de apertura que empieza en `i` (respeta llaves y `=>`). */
function finDeEtiqueta(s, i) {
  let d = 0
  for (let j = i; j < s.length; j++) {
    const c = s[j]
    if (c === '{') d++
    else if (c === '}') d--
    else if (c === '>' && d === 0 && s[j - 1] !== '=') return j
  }
  return s.length
}

/** Índice del cierre `</tag>` que empareja con la etiqueta abierta antes de `desde` (o -1). */
function cierre(s, desde, tag) {
  let d = 1
  const re = new RegExp(`<${tag}\\b|</${tag}>`, 'g')
  re.lastIndex = desde
  let m
  while ((m = re.exec(s))) {
    if (m[0].startsWith('</')) { d--; if (d === 0) return m.index } else { const fin = finDeEtiqueta(s, m.index + 1); if (s[fin - 1] !== '/') d++ }
  }
  return -1
}

/** Contenido entre la etiqueta de apertura en `i` y su cierre (null si se cierra sola). */
function contenido(s, i, tag) {
  const fin = finDeEtiqueta(s, i + 1)
  if (s[fin - 1] === '/') return null
  const c = cierre(s, fin + 1, tag)
  return c < 0 ? null : { ini: fin + 1, fin: c, texto: s.slice(fin + 1, c) }
}

/** Zonas [inicio, fin] de los elementos `tag` de un fichero. */
function zonas(s, tags) {
  const z = []
  for (const m of s.matchAll(new RegExp(`<(${tags})\\b`, 'g'))) {
    const c = contenido(s, m.index, m[1])
    if (c) z.push([m.index, c.fin])
  }
  return z
}
const dentro = (z, i) => z.some(([a, b]) => i > a && i < b)

const COMPONENTE_BOTON = /<(Button|PortalButton|EnlaceBoton|IconButton|BotonConContador|BotonFichero)\b/
/** El contenido es solo botones (y expresiones o fragmentos entre ellos). */
export function soloBotones(texto) {
  if (!COMPONENTE_BOTON.test(texto)) return false
  let c = texto
  for (let k = 0; k < 40; k++) {
    const m = COMPONENTE_BOTON.exec(c)
    if (!m) break
    const fin = finDeEtiqueta(c, m.index + 1)
    if (c[fin - 1] === '/') { c = c.slice(0, m.index) + c.slice(fin + 1); continue }
    const cierreI = c.indexOf(`</${m[1]}>`, fin)
    if (cierreI < 0) return false
    c = c.slice(0, m.index) + c.slice(cierreI + m[1].length + 3)
  }
  return !/<[A-Za-z]/.test(c)
}

/** Contenido de botón: texto, expresiones e iconos (componentes que se cierran solos), sin bloques. */
export const contenidoDeBoton = (texto) => !/<[A-Za-z]/.test(texto.replace(/<[A-Z]\w*\b[^<>]*\/>/g, ''))

const clasesDe = (etiqueta) => {
  const m = /className=\{?\s*["'`]([^"'`]*)["'`]/.exec(etiqueta)
  return m ? m[1].split(/[\s${}?:'"]+/).filter(Boolean) : []
}

const NOMBRE_DE_PIE = /pie|foot|botonera|botones-derecha/i
/** Clase de una fila de botones alineada a la derecha (o a los extremos). */
export function esFilaALaDerecha(p) {
  return !!p && /flex/.test(p.display ?? '') && /^(flex-end|end|space-between)$/.test(p['justify-content'] ?? '')
}

/** Cómo pinta una clase propia un `Pulsable`: 'principal', 'sinEstilo' o null. */
export function aspectoDeBoton(p) {
  if (!p) return null
  const fondo = (p.background ?? p['background-color'] ?? '').trim()
  const borde = (p.border ?? '').trim()
  const color = (p.color ?? '').trim()
  if (/^var\(--(accent|danger|success)\)$/.test(fondo) && /--on-/.test(color)) return 'principal'
  if (/^(none|transparent)$/.test(fondo) && /^(none|0)$/.test(borde) && color) return 'sinEstilo'
  return null
}

/** Pastilla: relleno + radio + (fondo o borde sólido). */
export function esPastilla(p) {
  if (!p) return false
  const fondo = (p.background ?? p['background-color'] ?? '').trim()
  return !!(p.padding && p['border-radius'] && ((fondo && !/^(none|transparent)$/.test(fondo)) || /solid/.test(p.border ?? '')))
}

const RELLENO_POR_VARIABLE = /style=\{\{[^}]*'--[\w-]*(width|ancho)[\w-]*':\s*`[^`]*%`/
/** Cualquier variable con un `%` en una pieza con nombre de barra (`--pct`, `--sdp-w`… en `*-barra__relleno`, `*-fill`). */
const PCT_POR_VARIABLE = /style=\{\{[^}]*'--[\w-]+':\s*`[^`]*%`/
const CLASE_DE_BARRA = /className=["'`{][^>]*?(relleno|fill|barra|progres|track|pista)/i
/** Un tramo con posición de inicio (`--x-left`, `--x-izq`) es un cronograma (Gantt), no una barra de avance. */
const TRAMO_POSICIONADO = /'--[\w-]*(left|izq|inicio|start|offset)[\w-]*':/

export function recuentoPiezas(raiz, detalle = false) {
  const r = Object.fromEntries(COMPROBACIONES_PIEZAS.map((c) => [c, {}]))
  const suma = (c, rel, d) => { if (detalle) (r[c][rel] ??= []).push(d); else r[c][rel] = (r[c][rel] || 0) + 1 }
  const src = path.join(raiz, 'src')
  const relDe = (f) => path.relative(raiz, f).split(path.sep).join('/')
  const hojas = archivos(src, '.css').map((f) => ({ rel: relDe(f), css: fs.readFileSync(f, 'utf8') }))
  const propias = clasesPropias(hojas.filter((h) => !KIT.test(h.rel)))
  const deLaPantalla = (c) => { const e = propias.get(c); return e && e.hoja !== 'src/index.css' ? e.props : null }

  for (const h of hojas) {
    if (FUERA.test(h.rel)) continue
    for (const regla of reglasCss(h.css)) {
      if (!/\.uiskel-/.test(regla.selector)) continue
      const p = propiedades(regla.cuerpo)
      if ('height' in p || 'width' in p) suma('esqueletoAMano', h.rel, regla.selector)
    }
  }

  for (const f of archivos(src, '.tsx')) {
    const rel = relDe(f)
    if (FUERA.test(rel)) continue
    const s = fs.readFileSync(f, 'utf8')
    const linea = (i) => s.slice(0, i).split('\n').length
    if (rel !== 'src/components/ui/Skeletons.tsx') {
      for (const m of s.matchAll(/className=\{?\s*["'`][^"'`]*\bskeleton-(line|rect|circle)\b/g)) suma('esqueletoAMano', rel, linea(m.index))
    }
    if (KIT.test(rel)) continue

    const dialogos = zonas(s, 'Modal|PortalModal|Drawer')
    for (const m of s.matchAll(/<div\s+className=\{?\s*["'`]([^"'`]*)["'`]\}?\s*>/g)) {
      const clase = m[1].split(/\s+/).find((c) => esFilaALaDerecha(deLaPantalla(c)))
      if (!clase || !(NOMBRE_DE_PIE.test(clase) || dentro(dialogos, m.index))) continue
      const c = contenido(s, m.index, 'div')
      if (c && soloBotones(c.texto)) suma('pieAMano', rel, `${linea(m.index)} ${clase}`)
    }

    for (const m of s.matchAll(/<(Pulsable|button)\b/g)) {
      const etiqueta = s.slice(m.index, finDeEtiqueta(s, m.index + 1))
      // Excepción ya escrita con su motivo en el propio botón (aspa dentro de un chip, chevrón de un lienzo, cromo del
      // portal, paleta oscura de la llamada): la regla `contec/sin-boton-de-icono-propio` la admite y aquí también.
      if (/eslint-disable-line contec\/sin-boton-de-icono-propio -- excepción:/.test(etiqueta)) continue
      if (BOTONES_PERMITIDOS[rel]) continue
      const c = contenido(s, m.index, m[1])
      if (!c || !contenidoDeBoton(c.texto)) continue
      const clase = clasesDe(etiqueta).find((x) => aspectoDeBoton(propias.get(x)?.props) || (/pestana|filtro/.test(x) && propias.has(x)))
      if (clase) suma('botonAMano', rel, `${linea(m.index)} ${clase}`)
    }

    if (!BARRAS_PERMITIDAS[rel]) {
      for (const m of s.matchAll(/\brole=["']progressbar["']/g)) suma('barraAMano', rel, `${linea(m.index)} role=progressbar`)
      for (const m of s.matchAll(/<(div|span)\b/g)) {
        const etiqueta = s.slice(m.index, finDeEtiqueta(s, m.index + 1))
        if ((RELLENO_POR_VARIABLE.test(etiqueta) || (PCT_POR_VARIABLE.test(etiqueta) && CLASE_DE_BARRA.test(etiqueta))) && !TRAMO_POSICIONADO.test(etiqueta) && !/role=["']progressbar/.test(etiqueta)) suma('barraAMano', rel, `${linea(m.index)} relleno`)
      }
    }

    const tablas = zonas(s, 'TablaSimple|Tabla')
    for (const m of s.matchAll(/<(th|td)\b/g)) {
      if (!dentro(tablas, m.index)) continue
      const etiqueta = s.slice(m.index, finDeEtiqueta(s, m.index + 1))
      const clase = clasesDe(etiqueta).find((x) => Object.keys(propias.get(x)?.props ?? {}).some((k) => /^padding/.test(k)))
      if (clase) suma('celdaConRelleno', rel, `${linea(m.index)} ${clase}`)
    }

    for (const m of s.matchAll(/<(span|div)\b/g)) {
      const etiqueta = s.slice(m.index, finDeEtiqueta(s, m.index + 1))
      const clase = clasesDe(etiqueta).find((x) => /etiqueta|insignia/.test(x) && esPastilla(propias.get(x)?.props))
      if (clase) suma('insigniaAMano', rel, `${linea(m.index)} ${clase}`)
    }
  }
  for (const c of COMPROBACIONES_PIEZAS) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
