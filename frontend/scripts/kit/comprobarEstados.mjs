// Comprobación de estados (29-11-2026, paso 6 del programa de estabilidad de diseño: pastillas, cargas,
// vacíos y avisos). La usa scripts/kit_pendientes.mjs (sección `estados` de kit-pendientes.json, cupo que
// solo baja). Mira todo `src` salvo el kit (`components/ui`), `index.css`, las pruebas y los textos.
//
// Cuatro reglas, contadas por fichero:
//   pastillaPropia  regla CSS con radio de pastilla (`--radius-full`, 999px, 9999px), fondo y relleno que no es un
//                   círculo (ancho = alto): una pastilla de estado es `StatusBadge` (tonos `kind` o `color`), un
//                   filtro o una etiqueta con aspa es `Chip`, un contador es `Contador`/`BotonConContador`.
//   cargaAMano      un «Cargando…» escrito a mano (un elemento cuyo único contenido es un texto `…loading…` o
//                   `…cargando…`) o una caja propia cuyo único hijo es `<Spinner />`: se usa `<Cargando />` del kit
//                   (spinner de 22 px centrado, texto opcional, mismo aire que `EmptyState`; `compacto` dentro
//                   de tarjetas) o los esqueletos (`SkeletonRows`, `SkeletonTable`).
//   vacioAMano      el vacío de una lista hecho con un texto suelto (`lista.length === 0 && <p>{t('…')}</p>`) o con
//                   un emoji (`u-empty-icon`): se usa `<EmptyState />` (`compacto` dentro de tarjetas y paneles).
//   avisoPropio     regla CSS de una caja de aviso o error propia (nombre con aviso/alert/error/warning/notice/
//                   nota/banner y fondo `--danger|warning|info|success-bg`): se usa `<Aviso tono>` del kit
//                   (o `EstadoDeError` si falla una carga, o la prop `error` del campo).
import fs from 'node:fs'
import path from 'node:path'

export const COMPROBACIONES_ESTADOS = ['pastillaPropia', 'cargaAMano', 'vacioAMano', 'avisoPropio']

const EXCLUIDOS = /^src\/(components\/ui\/|__tests__\/|i18n\/|index\.css$)|\.test\.tsx?$/

function archivos(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules') archivos(p, salida) } else if (/\.(tsx|css)$/.test(e.name)) salida.push(p)
  }
  return salida
}

const RADIO_PASTILLA = /border-radius:\s*(var\(--radius-full\)|9{3,4}px)/
const FONDO = /(?:^|[;\s{])background(?:-color)?:\s*(?!transparent|none|inherit)[^;\s]/
const FONDO_DE_TONO = /(?:^|[;\s{])background(?:-color)?:\s*var\(--(danger|warning|info|success)-bg\)/
const NOMBRE_DE_AVISO = /aviso|alert|error|warn|notice|nota\b|note\b|banner/i

const TEXTO_DE_CARGA = />\s*\{\s*\w+\(\s*['"`][\w.]*(?:loading|cargando)[\w.]*['"`]\s*\)\s*\}\s*</g
const CAJA_DE_SPINNER = /<div\s+className="[^"]+"[^>]*>\s*<Spinner\b[^>]*\/>\s*<\/div>/g
const COND_VACIA = String.raw`(?:\(?[\w.?!\[\]()]*\.length\s*===\s*0\)?|!\(?[\w.?\[\]()]+\.length\)?)`
const VACIO_DE_TEXTO = new RegExp(COND_VACIA + String.raw`(?:\s*&&\s*![\w.]+)*\s*(?:&&|\?)\s*\(?\s*<(p|div)\b[^>]*>\s*\{\s*\w+\(\s*['"\`][^'"\`]+['"\`][^{}]*\)\s*\}\s*</\1>`, 'g')
const VACIO_CON_EMOJI = /className="u-empty-icon"/g

export function recuentoEstados(raiz) {
  const r = Object.fromEntries(COMPROBACIONES_ESTADOS.map((c) => [c, {}]))
  for (const f of archivos(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (EXCLUIDOS.test(rel)) continue
    const texto = fs.readFileSync(f, 'utf8')
    const suma = (regla, n = 1) => { if (n) r[regla][rel] = (r[regla][rel] || 0) + n }
    if (rel.endsWith('.css')) {
      const css = texto.replace(/\/\*[\s\S]*?\*\//g, '')
      for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
        const selector = m[1].trim()
        const cuerpo = m[2]
        if (selector.startsWith('@')) continue
        const tienePadding = /(?:^|[;\s])padding(?:-[a-z]+)?:/.test(cuerpo)
        if (RADIO_PASTILLA.test(cuerpo) && FONDO.test(cuerpo) && tienePadding) {
          const ancho = /(?:^|[;\s])width:\s*([^;]+)/.exec(cuerpo)?.[1]?.trim()
          const alto = /(?:^|[;\s])height:\s*([^;]+)/.exec(cuerpo)?.[1]?.trim()
          if (!(ancho && alto && ancho === alto)) suma('pastillaPropia')
        } else if (FONDO_DE_TONO.test(cuerpo) && tienePadding && NOMBRE_DE_AVISO.test(selector)) {
          suma('avisoPropio')
        }
      }
      continue
    }
    for (const linea of texto.split('\n')) {
      if (/<(Button|PortalButton|option)\b|aria-label|placeholder|title=|label=/.test(linea)) continue
      suma('cargaAMano', [...linea.matchAll(TEXTO_DE_CARGA)].length)
    }
    suma('cargaAMano', [...texto.matchAll(CAJA_DE_SPINNER)].length)
    suma('vacioAMano', [...texto.matchAll(VACIO_DE_TEXTO)].length + [...texto.matchAll(VACIO_CON_EMOJI)].length)
  }
  for (const c of COMPROBACIONES_ESTADOS) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
