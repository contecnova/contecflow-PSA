// Comprobación de diálogos (24-11-2026, paso 3 del programa de estabilidad de diseño).
// La usa scripts/kit_pendientes.mjs (sección `modales` de kit-pendientes.json, cupo que solo baja).
//
// Tres reglas, contadas por fichero:
//   anchoSuelto       `width=` en `<Modal>`, `<Drawer>` o `<PortalModal>`. El ancho lo da `size`: Modal y PortalModal
//                     `sm` 480 / `md` 620 (defecto) / `lg` 760 (+ `xl` excepcional); Drawer `sm` 480 (defecto) / `lg` 640.
//   pieDeModalAMano   pie de un `<Modal>` hecho a mano: el último bloque del contenido es un `<div>` de botones
//                     (clase de acciones, botonera, pie, `u-row-end`…) con un botón dentro, en vez de `PieDeModal`
//                     o la prop `footer`. Secundario («Cancelar») a la izquierda del principal, todo a la derecha.
//   modalXl           `size="xl"`: excepcional (vista grande de lectura o tabla ancha). Los permitidos, con su motivo
//                     y cuántos, están en XL_PERMITIDOS (09-12-2026, PENDIENTE 56: dejan de ser cupo de deuda; son
//                     excepciones revisadas, ver docs/GUIA_DE_DISENO.md §8.2). Un `xl` nuevo o de más cuenta: se baja a
//                     `lg` o se añade A MANO a XL_PERMITIDOS con motivo (y a la guía).
//   dialogoPropio     (30-11-2026, duplicados D-36) `role="dialog"` escrito a mano fuera del kit: el diálogo es
//                     `Modal` (con `PieDeModal`/`footer`) o `Drawer`. Las excepciones, con su motivo, están en
//                     DIALOGOS_PROPIOS_PERMITIDOS (no son diálogos modales con título y pie).
import fs from 'node:fs'
import path from 'node:path'

export const COMPROBACIONES_MODALES = ['anchoSuelto', 'pieDeModalAMano', 'modalXl', 'dialogoPropio']

/** Ficheros con `role="dialog"` propio permitido (D-36) y por qué no son `Modal`/`Drawer`. */
export const DIALOGOS_PROPIOS_PERMITIDOS = {
  'src/components/avisos/BandejaDesplegable.tsx': 'desplegable anclado a la campana, no modal',
  'src/components/layout/GlobalChatPanel.tsx': 'panel de chat flotante que convive con la página, no modal',
  'src/components/layout/GlobalSearch.tsx': 'paleta de órdenes (⌘K) sin título ni pie',
  'src/pages/portal-client/PortalQuickCreateMenu.tsx': 'menú desplegable del portal',
  'src/pages/portal-client/PortalUI.tsx': 'es el kit del portal (PortalModal)',
  'src/pages/ResourceSchedulerPage.tsx': 'popover anclado a la celda pulsada',
  'src/pages/WikiPage.tsx': 'modo presentación a pantalla completa',
}

/** Modales `size="xl"` permitidos: fichero → [cuántos, motivo]. Revisados el 24-11-2026 y el 09-12-2026. */
export const XL_PERMITIDOS = {
  'src/components/certificaciones/AplicabilidadCert.tsx': [1, 'tres tablas de la matriz de aplicabilidad'],
  'src/components/certificaciones/Nis2Cert.tsx': [1, 'relojes de plazos y tabla de comunicaciones de 5 columnas'],
  'src/components/certificaciones/PlanDeAuditoriaCert.tsx': [1, 'agenda editable en tabla de 7 columnas y tabla de muestras'],
  'src/components/cmdb/software/DetalleDeHallazgo.tsx': [1, 'pestañas y tablas'],
  'src/components/cmdb/software/FichaDeSoftware.tsx': [1, 'pestañas y tablas'],
  'src/components/cmdb/software/riesgo/Plan.tsx': [1, 'tabla de 7 columnas'],
  'src/components/cuaderno/ModalDibujo.tsx': [1, 'el lienzo fija el ancho'],
  'src/components/invoices/FichaDeFactura.tsx': [1, 'ficha de lectura con líneas y totales'],
  'src/components/lecciones/FichaDeLeccion.tsx': [1, 'tabla y rejilla'],
  'src/components/pir/FichaDePir.tsx': [2, 'ficha grande; la carga con su Spinner va igual de ancha para que no salte'],
  'src/components/portal/AdjuntoDelChat.tsx': [1, 'vista previa del adjunto'],
  'src/components/presupuestos/FichaDePresupuesto.tsx': [1, 'ficha con pestañas'],
  'src/pages/bpm/BpmRunPanel.tsx': [1, 'traza de la instancia BPM'],
}

const KIT = /^src\/(components\/ui\/|__tests__\/)|\.test\.tsx?$/

function archivos(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules' && e.name !== '__tests__') archivos(p, salida) } else if (/\.tsx$/.test(e.name)) salida.push(p)
  }
  return salida
}

/** Fin de la etiqueta de apertura que empieza en `i` (respeta llaves y `=>`). */
function finDeEtiqueta(s, i) {
  let depth = 0
  for (let j = i; j < s.length; j++) {
    const c = s[j]
    if (c === '{') depth++
    else if (c === '}') depth--
    else if (c === '>' && depth === 0 && s[j - 1] !== '=') return j
  }
  return s.length
}

function cierreDiv(s, desde) {
  let depth = 1
  const re = /<div\b|<\/div>/g
  re.lastIndex = desde
  let m
  while ((m = re.exec(s))) {
    if (m[0] === '</div>') { depth--; if (depth === 0) return [m.index, m.index + 6] } else { const fin = s.indexOf('>', m.index); if (s[fin - 1] === '/') continue; depth++ }
  }
  return null
}

const CLASE_DE_PIE = /(actions|acciones|botonera|footer|pie|u-row-end|u-row-8|u-row-10|btns|buttons)/i

export function recuentoModales(raiz) {
  const r = Object.fromEntries(COMPROBACIONES_MODALES.map((c) => [c, {}]))
  const suma = (c, rel) => { r[c][rel] = (r[c][rel] || 0) + 1 }
  for (const f of archivos(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (KIT.test(rel)) continue
    const s = fs.readFileSync(f, 'utf8')
    if (!DIALOGOS_PROPIOS_PERMITIDOS[rel]) {
      for (const _ of s.matchAll(/(^|\s)role="dialog"/gm)) suma('dialogoPropio', rel) // eslint-disable-line no-unused-vars
    }
    let xl = 0
    const re = /<(Modal|Drawer|PortalModal)\b/g
    let m
    while ((m = re.exec(s))) {
      const i = m.index + m[0].length
      const j = finDeEtiqueta(s, i)
      const tag = s.slice(i, j)
      if (/\swidth=/.test(tag)) suma('anchoSuelto', rel)
      if (/\ssize="xl"/.test(tag)) { xl += 1; if (xl > (XL_PERMITIDOS[rel]?.[0] ?? 0)) suma('modalXl', rel) }
      if (m[1] !== 'Modal') continue
      const fin = s.indexOf('</Modal>', j)
      if (fin < 0) continue
      const cuerpo = s.slice(j, fin)
      let ultimo = null
      for (const d of cuerpo.matchAll(/<div className="([^"]*)">/g)) {
        if (!CLASE_DE_PIE.test(d[1])) continue
        const ini = j + d.index
        const c = cierreDiv(s, ini + d[0].length)
        if (!c || c[1] > fin) continue
        if (!/^(\s|\)|\}|<\/\w+>|<\/>)*$/.test(s.slice(c[1], fin))) continue
        if (!/<(Button|PortalButton|button)\b/.test(s.slice(ini, c[1]))) continue
        ultimo = true
      }
      if (ultimo) suma('pieDeModalAMano', rel)
    }
  }
  for (const c of COMPROBACIONES_MODALES) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
