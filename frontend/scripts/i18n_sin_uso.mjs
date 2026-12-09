#!/usr/bin/env node
/**
 * Claves i18n sin uso (PENDIENTE 55 [A3], 09-12-2026). Conservador: una clave cuenta como usada si
 *  (a) aparece entera en el código (frontend o backend),
 *  (b) la cubre un prefijo dinámico (`ns.algo_${x}`, 'ns.algo' + x, o un literal que es prefijo de clave), o
 *  (c) su resto sin el espacio de nombres aparece entre comillas (traductores con ámbito: `useAppT('ns')`).
 * Uso: node scripts/i18n_sin_uso.mjs [--json]  ·  portal: node --experimental-strip-types scripts/i18n_sin_uso.mjs --portal [--json]
 */
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const raiz = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repo = resolve(raiz, '..')
const portal = process.argv.includes('--portal')

function aplanar(obj, pre = '', out = []) {
  for (const [k, v] of Object.entries(obj)) {
    const c = pre ? `${pre}.${k}` : k
    if (v && typeof v === 'object' && !Array.isArray(v)) aplanar(v, c, out)
    else out.push(c)
  }
  return out
}

function ficheros(dir, exts, excluir) {
  const out = []
  for (const n of readdirSync(dir)) {
    const p = join(dir, n)
    if (excluir(p)) continue
    const st = statSync(p)
    if (st.isDirectory()) out.push(...ficheros(p, exts, excluir))
    else if (exts.some(e => n.endsWith(e))) out.push(p)
  }
  return out
}

const fuera = p => /node_modules|__pycache__|[\\/]i18n[\\/]langs[\\/]|[\\/]i18n[\\/]portal[\\/]|[\\/]__tests__[\\/]|\.test\.tsx?$/.test(p)
const corpus = [
  ...ficheros(join(raiz, 'src'), ['.ts', '.tsx', '.mjs', '.json'], fuera),
  ...ficheros(join(repo, 'app'), ['.py', '.json'], fuera),
].map(f => readFileSync(f, 'utf8')).join('\n')

const claves = portal
  ? aplanar((await import(pathToFileURL(join(raiz, 'src/i18n/portal/es.ts')).href)).default)  // node --experimental-strip-types
  : aplanar((await import(pathToFileURL(join(raiz, 'src/i18n/langs/es.mjs')).href)).default)

// Prefijos dinámicos: plantillas `a.b_${` y concatenaciones 'a.b' +
const dinamicos = new Set()
for (const m of corpus.matchAll(/`([A-Za-z0-9_.-]+)\$\{/g)) dinamicos.add(m[1])
for (const m of corpus.matchAll(/['"]([A-Za-z0-9_.-]+)['"]\s*\+/g)) dinamicos.add(m[1])
// Literales entre comillas (para el uso con ámbito y los prefijos de los ayudantes tipo `etiq(t, 'ns.base', valor)`).
const literales = new Set()
for (const m of corpus.matchAll(/['"`]([A-Za-z0-9_.-]+)['"`]/g)) literales.add(m[1])

// Todos los tokens con forma de clave (sin comillas: también los que salen en comentarios o en Python).
const tokens = new Set(corpus.match(/[A-Za-z0-9_][A-Za-z0-9_.-]*/g))
const prefijos = new Set([...dinamicos, ...[...literales].filter(l => l.includes('.')).flatMap(l => [l + '_', l + '.'])])
const cubiertaPorPrefijo = k => {
  // Todos los prefijos de la clave (por carácter) contra el conjunto: O(longitud), no O(prefijos).
  for (let i = 1; i <= k.length; i++) if (prefijos.has(k.slice(0, i))) return true
  return false
}
const sinUso = claves.filter(k => {
  if (tokens.has(k)) return false
  if (cubiertaPorPrefijo(k)) return false
  const resto = k.split('.').slice(1).join('.')
  if (resto && literales.has(resto)) return false
  return true
})
if (process.argv.includes('--json')) console.log(JSON.stringify(sinUso))
else {
  console.log(`claves: ${claves.length} · sin uso: ${sinUso.length}`)
  for (const k of sinUso.slice(0, 40)) console.log('  ' + k)
}
