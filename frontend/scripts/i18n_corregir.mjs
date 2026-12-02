// Corrige el valor de claves QUE YA EXISTEN en un fichero de idioma (02-12-2026).
//
// `i18n_merge.mjs` no sobrescribe a propósito (añade claves nuevas). Este es su complemento para aplicar las
// correcciones revisadas (`scripts/i18n_revisar_con_ia.py` → aplicar.json): localiza cada clave por su ruta en el
// árbol del fichero (analizador de TypeScript, igual para .mjs y .ts) y sustituye SOLO el literal de su valor; el
// resto del fichero no se toca. Una clave que no exista, o cuyo valor no sea un literal de texto, no se toca y se
// informa.
//
// Uso:
//   node scripts/i18n_corregir.mjs operador <idioma> <correcciones.json> [--dry-run]   (src/i18n/langs/<idioma>.mjs)
//   node scripts/i18n_corregir.mjs portal   <idioma> <correcciones.json> [--dry-run]   (src/i18n/portal/<idioma>.ts)
// El JSON es {"ns.clave.anidada": "texto nuevo", ...}
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import ts from 'typescript'

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const [grupo, idioma, fichero] = process.argv.slice(2)
const SECO = process.argv.includes('--dry-run')
if (!['operador', 'portal'].includes(grupo) || !idioma || !fichero) {
  console.error('Uso: node scripts/i18n_corregir.mjs operador|portal <idioma> <correcciones.json> [--dry-run]')
  process.exit(1)
}
const destino = grupo === 'operador' ? join(RAIZ, 'src/i18n/langs', `${idioma}.mjs`) : join(RAIZ, 'src/i18n/portal', `${idioma}.ts`)
const fuente = readFileSync(destino, 'utf8')
const correcciones = JSON.parse(readFileSync(fichero, 'utf8'))
const sf = ts.createSourceFile(destino, fuente, ts.ScriptTarget.Latest, true, destino.endsWith('.ts') ? ts.ScriptKind.TS : ts.ScriptKind.JS)

const nombre = n => (ts.isIdentifier(n) || ts.isStringLiteral(n) || ts.isNumericLiteral(n)) ? n.text : null
const literales = new Map()   // ruta -> nodo del valor
function recorrer(obj, pref) {
  for (const p of obj.properties) {
    if (!ts.isPropertyAssignment(p)) continue
    const k = nombre(p.name)
    if (k == null) continue
    const ruta = pref ? `${pref}.${k}` : k
    const v = p.initializer
    if (ts.isObjectLiteralExpression(v)) recorrer(v, ruta)
    else if (ts.isStringLiteral(v) || ts.isNoSubstitutionTemplateLiteral(v)) literales.set(ruta, v)
  }
}
function raiz(n) {
  if (ts.isExportAssignment(n) && ts.isObjectLiteralExpression(n.expression)) recorrer(n.expression, '')
  else if (ts.isVariableStatement(n)) for (const d of n.declarationList.declarations) {
    let e = d.initializer
    while (e && (ts.isAsExpression(e) || ts.isSatisfiesExpression?.(e))) e = e.expression
    if (e && ts.isObjectLiteralExpression(e)) recorrer(e, '')
  }
}
sf.statements.forEach(raiz)

const cambios = []
const ausentes = []
for (const [ruta, nuevo] of Object.entries(correcciones)) {
  const nodo = literales.get(ruta)
  if (!nodo) { ausentes.push(ruta); continue }
  if (nodo.text === nuevo) continue   // mismo valor: no se reescribe (no cambia el escape de «…» por el carácter)
  const comilla = fuente[nodo.getStart(sf)]
  const texto = comilla === "'" ? `'${nuevo.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\n/g, '\\n')}'` : JSON.stringify(nuevo)
  cambios.push([nodo.getStart(sf), nodo.getEnd(), texto])
}
cambios.sort((a, b) => b[0] - a[0])
let salida = fuente
for (const [ini, fin, texto] of cambios) salida = salida.slice(0, ini) + texto + salida.slice(fin)
if (!SECO && cambios.length) writeFileSync(destino, salida)
console.log(`${grupo}/${idioma}: ${cambios.length} corregidas${SECO ? ' (simulación)' : ''}, ${ausentes.length} sin clave literal`)
if (ausentes.length) console.log('  sin tocar: ' + ausentes.slice(0, 10).join(', ') + (ausentes.length > 10 ? ' …' : ''))
