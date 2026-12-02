// Exporta todos los textos del frontend a un JSON plano para revisarlos (02-12-2026).
//
// Lo usa `scripts/i18n_revisar_con_ia.py` (revisión de calidad con la IA de la empresa). Lee los ficheros igual
// que `check_i18n_traducido.mjs` (operador es/en/zh y los 8 idiomas del portal) y no escribe nada en ellos.
//
// Uso:  node scripts/i18n_exportar.mjs <salida.json>
// Salida: {"operador": {"ns.clave": {"es": "...", "en": "...", "zh": "..."}},
//          "portal":   {"clave": {"es": "...", "en": "...", "fr": "...", ...}}}
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import ts from 'typescript'

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const salida = process.argv[2]
if (!salida) { console.error('Uso: node scripts/i18n_exportar.mjs <salida.json>'); process.exit(1) }

const cargar = async p => (await import(pathToFileURL(join(RAIZ, p)).href)).default
const IDIOMAS_PORTAL = ['es', 'en', 'fr', 'de', 'pt', 'it', 'pl', 'zh']
function cargarPortal(code) {
  const src = readFileSync(join(RAIZ, 'src/i18n/portal', `${code}.ts`), 'utf8')
  const js = ts.transpileModule(src, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
  const m = { exports: {} }
  new Function('module', 'exports', 'require', js)(m, m.exports, () => ({}))
  return m.exports.default
}
const hojas = (obj, pref = '', out = {}) => {
  for (const [k, v] of Object.entries(obj || {})) {
    const key = pref ? `${pref}.${k}` : k
    if (v && typeof v === 'object') hojas(v, key, out)
    else if (typeof v === 'string') out[key] = v
  }
  return out
}
const juntar = (idiomas, fuentes) => {
  const out = {}
  for (const k of Object.keys(fuentes.es)) out[k] = Object.fromEntries(idiomas.map(i => [i, fuentes[i][k] ?? null]))
  return out
}
const op = { es: hojas(await cargar('src/i18n/langs/es.mjs')), en: hojas(await cargar('src/i18n/langs/en.mjs')),
  zh: hojas(await cargar('src/i18n/langs/zh.mjs')) }
const po = Object.fromEntries(IDIOMAS_PORTAL.map(c => [c, hojas(cargarPortal(c))]))
const datos = { operador: juntar(['es', 'en', 'zh'], op), portal: juntar(IDIOMAS_PORTAL, po) }
writeFileSync(salida, JSON.stringify(datos))
console.log(`operador: ${Object.keys(datos.operador).length} claves · portal: ${Object.keys(datos.portal).length} claves`)
