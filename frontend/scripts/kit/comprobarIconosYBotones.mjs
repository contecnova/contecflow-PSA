// Comprobación de iconos y botones (24-11-2026, paso 4 del programa de estabilidad de diseño).
// La usa scripts/kit_pendientes.mjs (sección `iconosYBotones` de kit-pendientes.json, cupo que solo baja).
// Regla: docs/GUIA_DE_DISENO.md §8.1 (Button) y §11 (iconos).
//
// Cuatro reglas, contadas por fichero (fuera de src/components/ui y de las pruebas):
//   tamanoDeIconoFueraDeEscala  icono lucide con `size={N}` fuera de la escala 12 · 14 · 16 · 18 · 20 · 28 · 40
//                               (12 texto pequeño y pastillas, 14 texto normal, pestañas y menús, 16 títulos de
//                               sección y tarjeta, 18 títulos grandes, 20 icono destacado en caja, 28 vacío,
//                               40 ilustración de una pantalla de resultado).
//   tamanoDeIconoEnBoton        icono lucide con `size` donde el kit ya fija el tamaño: `icon` de Button/PortalButton/
//                               EnlaceBoton (y su icono hijo directo), hijo de `IconButton variante="caja"`, `icon`/
//                               `svgIcon` de EmptyState, `emptyIcon` de DataTable, `vacio.icono` de Tabla, `icon` de
//                               PageHeader y de KpiCard. El icono va sin `size`.
//   tamanoDeBotonSuelto         Button/PortalButton/EnlaceBoton con `size="xs"` (retirado) o `size="md"` (es el
//                               defecto), con `size="lg"` fuera de las pantallas sueltas, o con `size` dentro de un pie
//                               de diálogo (`PieDeModal`/`footer`: siempre md). El tamaño lo da la zona (ZonaDeBotones).
//   botonQueImitaVariante       regla CSS de una clase de botón propia (`btn`, `boton`, `button` en el selector) que
//                               copia una variante del kit: principal (fondo acento + texto --on-accent), secundaria
//                               (fondo --surface-2/3 + borde sólido), peligro (fondo --danger-bg) o contorno (fondo
//                               transparente + borde sólido), con relleno de botón. Se usa Button o EnlaceBoton.
import fs from 'node:fs'
import path from 'node:path'
import { declaraciones, hojasFueraDelKit } from './comprobarCss.mjs'

export const COMPROBACIONES_ICONOS_Y_BOTONES = ['tamanoDeIconoFueraDeEscala', 'tamanoDeIconoEnBoton', 'tamanoDeBotonSuelto', 'botonQueImitaVariante']

export const ESCALA_DE_ICONOS = [12, 14, 16, 18, 20, 28, 40]
const ESCALA = new Set(ESCALA_DE_ICONOS)
const KIT = /^src\/(components\/ui\/|__tests__\/)|\.test\.tsx?$/
/** Pantallas sueltas (acceso, públicas, errores): las únicas con botón `lg`. */
const PANTALLAS_SUELTAS = /^src\/(main\.tsx|pages\/(LoginPage|ResetPasswordPage|AprobacionPorCorreoPage|PortalPublicViewPage|IntakeFormPage|ForbiddenPage|NotFoundPage|CallPage)\.tsx|pages\/portal-client\/(portalClientContext|PortalLogin\w*|PortalRecuper\w*|EntrarConSso)\.tsx)$/

function archivos(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules' && e.name !== '__tests__') archivos(p, salida) } else if (/\.tsx$/.test(e.name)) salida.push(p)
  }
  return salida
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

/** Prop (`nombre={`) y componente dueños de la llave sin cerrar más interna antes de `pos`. */
function propDuenya(s, pos) {
  let d = 0
  for (let j = pos - 1; j >= Math.max(0, pos - 3000); j--) {
    const c = s[j]
    if (c === '}') d++
    else if (c === '{') {
      if (d > 0) { d--; continue }
      const previo = s.slice(Math.max(0, j - 40), j)
      const m = /(\w+)=$/.exec(previo) || /(\w+)=\{\s*$/.exec(previo)
      if (!m) return { prop: null, j }
      let k = j
      while ((k = s.lastIndexOf('<', k - 1)) >= 0 && j - k <= 3000) {
        const t = /^<([A-Za-z][\w.]*)/.exec(s.slice(k, k + 60))
        if (t && finDeEtiqueta(s, k + 1) > j) return { prop: m[1], tag: t[1], j }
      }
      return { prop: m[1], tag: null, j }
    }
  }
  return null
}

/** Botón del que el icono es hijo directo (sin otra etiqueta en medio). */
function padreDirecto(s, pos) {
  const re = /<(Button|PortalButton|IconButton|EnlaceBoton)\b/g
  re.lastIndex = Math.max(0, pos - 2500)
  let ultimo = null
  let m
  while ((m = re.exec(s)) && m.index < pos) ultimo = m
  if (!ultimo) return null
  const fin = finDeEtiqueta(s, ultimo.index + 1)
  if (fin >= pos || s[fin - 1] === '/' || /</.test(s.slice(fin + 1, pos))) return null
  return { nombre: ultimo[1], tag: s.slice(ultimo.index, fin + 1) }
}

function iconoDimensionadoPorElKit(s, pos) {
  const pd = propDuenya(s, pos)
  if (pd && pd.prop) {
    const antes = s.slice(pd.j + 1, pos)
    if (pd.prop === 'icon' && /^(Button|PortalButton|EnlaceBoton|PageHeader|KpiCard|EmptyState)$/.test(pd.tag || '')) return true
    if (pd.prop === 'svgIcon' && pd.tag === 'EmptyState') return true
    if (pd.prop === 'emptyIcon' && pd.tag === 'DataTable') return true
    if (pd.prop === 'vacio' && /icono:\s*$/.test(antes)) return true
    if (pd.prop !== 'children') return false
  }
  const p = padreDirecto(s, pos)
  if (!p) return false
  if (p.nombre === 'IconButton') return /variante="caja"/.test(p.tag)
  return true
}

/** Zonas de pie de diálogo: `<PieDeModal>…</PieDeModal>` y `footer={…}`. */
function zonasDePie(s) {
  const zonas = []
  for (const m of s.matchAll(/<PieDeModal\b/g)) { const e = s.indexOf('</PieDeModal>', m.index); if (e > 0) zonas.push([m.index, e]) }
  for (const m of s.matchAll(/\bfooter=\{/g)) {
    let d = 0
    for (let j = m.index + 7; j < s.length; j++) { if (s[j] === '{') d++; else if (s[j] === '}') { d--; if (d === 0) { zonas.push([m.index, j]); break } } }
  }
  return zonas
}

const RE_CLASE_DE_BOTON = /btn|boton|button/i
const RE_ESTADO = /:hover|:focus|:active|:disabled|\[aria-|\[data-|::/
export function imitaVariante(selector, p) {
  if (!RE_CLASE_DE_BOTON.test(selector) || RE_ESTADO.test(selector)) return false
  if (/ui-btn|icon-button/.test(selector)) return false
  const fondo = (p.background ?? p['background-color'] ?? '').trim()
  const borde = (p.border ?? '').trim()
  const color = (p.color ?? '').trim()
  const relleno = p.padding ?? p['padding-inline'] ?? ''
  // Relleno de botón: vertical de 3 a 11 px (más es una tesela o una tarjeta; menos, un botón de barra de formato) y horizontal de 8 px o más (no un
  // icono suelto ni un enlace de texto). Vale en px o con la escala `--space-N` (N × 4 px).
  const px = (v) => {
    if (!v) return null
    const m = /^(\d+(?:\.\d+)?)px$/.exec(v) || null
    if (m) return +m[1]
    const t = /^var\(--space-(\d+)(?:-(\d+))?\)$/.exec(v)
    return t ? (+t[1] + (t[2] ? +`0.${t[2]}` : 0)) * 4 : null
  }
  const partes = relleno.trim().split(/\s+(?![^(]*\))/)
  const vertical = px(partes[0])
  const horizontal = px(partes.length === 1 ? partes[0] : partes[1])
  if (vertical == null || horizontal == null || vertical < 3 || vertical > 11 || horizontal < 8) return false
  if (/var\(--accent\)/.test(fondo) && /--on-accent/.test(color)) return true
  if (/var\(--danger-bg\)/.test(fondo)) return true
  if (/var\(--surface-[23]\)/.test(fondo) && /\bsolid\b/.test(borde)) return true
  if (/^(transparent|none)$/.test(fondo) && /\bsolid\b/.test(borde) && !/var\(--dlv|var\(--prj|var\(--pcl|var\(--pae/.test(borde)) return true
  return false
}

export function recuentoIconosYBotones(raiz, detalle = false) {
  const r = Object.fromEntries(COMPROBACIONES_ICONOS_Y_BOTONES.map((c) => [c, {}]))
  const suma = (c, rel, d) => { if (detalle) (r[c][rel] ??= []).push(d); else r[c][rel] = (r[c][rel] || 0) + 1 }
  for (const f of archivos(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (KIT.test(rel)) continue
    const s = fs.readFileSync(f, 'utf8')
    const linea = (i) => s.slice(0, i).split('\n').length
    const iconos = new Set()
    for (const m of s.matchAll(/import\s*\{([^}]*)\}\s*from\s*'lucide-react'/g)) {
      for (const n of m[1].split(',')) { const x = n.trim().split(/\s+as\s+/).pop(); if (x && !/^type\s/.test(x)) iconos.add(x) }
    }
    if (iconos.size) {
      const constantes = new Map([...s.matchAll(/\bconst\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*(?:[;\n]|$)/gm)].map((c) => [c[1], +c[2]]))
      for (const m of s.matchAll(/<([A-Z]\w*)\b/g)) {
        if (!iconos.has(m[1])) continue
        const tag = s.slice(m.index, finDeEtiqueta(s, m.index + 1) + 1)
        // PENDIENTE 94 (21-12-2026): también `size={SZ}` con `const SZ = 13` declarada en el mismo fichero.
        const t = /\ssize=\{(\d+|[A-Za-z_$][\w$]*)\}/.exec(tag)
        if (!t) continue
        const valor = /^\d+$/.test(t[1]) ? +t[1] : constantes.get(t[1])
        if (valor === undefined) continue
        if (iconoDimensionadoPorElKit(s, m.index)) suma('tamanoDeIconoEnBoton', rel, linea(m.index))
        else if (!ESCALA.has(valor)) suma('tamanoDeIconoFueraDeEscala', rel, linea(m.index))
      }
    }
    const pies = zonasDePie(s)
    for (const m of s.matchAll(/<(Button|PortalButton|EnlaceBoton)\b/g)) {
      const tag = s.slice(m.index, finDeEtiqueta(s, m.index + 1))
      const z = /\ssize="(xs|sm|md|lg)"/.exec(tag)
      if (!z) continue
      const enPie = pies.some(([a, b]) => m.index > a && m.index < b)
      if (z[1] === 'xs' || z[1] === 'md' || enPie || (z[1] === 'lg' && !PANTALLAS_SUELTAS.test(rel))) suma('tamanoDeBotonSuelto', rel, linea(m.index))
    }
  }
  for (const rel of hojasFueraDelKit(raiz)) {
    const porRegla = new Map()
    for (const d of declaraciones(fs.readFileSync(path.join(raiz, rel), 'utf8'))) {
      const clave = d.selector
      const actual = porRegla.get(clave) ?? { props: {}, linea: d.linea }
      actual.props[d.propiedad] = d.valor
      porRegla.set(clave, actual)
    }
    for (const [selector, { props, linea }] of porRegla) if (imitaVariante(selector, props)) suma('botonQueImitaVariante', rel, `${linea} ${selector}`)
  }
  for (const c of COMPROBACIONES_ICONOS_Y_BOTONES) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
