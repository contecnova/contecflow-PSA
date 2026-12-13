// Precomprime los estáticos del build para nginx (`gzip_static on`, PENDIENTE 78, 13-12-2026; docs/RENDIMIENTO.md §3).
//
// nginx comprimía cada petición al vuelo con su nivel por defecto (1). Con el fichero `.gz` al lado (nivel 9, una vez
// al construir la imagen) sirve el comprimido sin gastar CPU y pesa menos: medido en el build del 13-12-2026, el JS
// total pasa de 4.107 kB (gzip 6) a lo que imprime este script al acabar. Solo se escribe el `.gz` si ahorra algo.
//
// Uso: node scripts/comprimir_estaticos.mjs [carpeta=dist]
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { join, extname } from 'node:path'
import { gzipSync, constants } from 'node:zlib'

const CARPETA = process.argv[2] || 'dist'
const TIPOS = new Set(['.js', '.mjs', '.css', '.html', '.svg', '.json', '.txt', '.xml', '.webmanifest', '.map'])
const MINIMO = 1024

let crudo = 0
let comprimido = 0
let ficheros = 0
function recorrer(dir) {
  for (const nombre of readdirSync(dir)) {
    const ruta = join(dir, nombre)
    if (statSync(ruta).isDirectory()) { recorrer(ruta); continue }
    if (!TIPOS.has(extname(nombre).toLowerCase())) continue
    const datos = readFileSync(ruta)
    if (datos.length < MINIMO) continue
    const gz = gzipSync(datos, { level: constants.Z_BEST_COMPRESSION })
    if (gz.length >= datos.length) continue
    writeFileSync(ruta + '.gz', gz)
    crudo += datos.length
    comprimido += gz.length
    ficheros += 1
  }
}
recorrer(CARPETA)
console.log(`comprimir_estaticos: ${ficheros} ficheros, ${Math.round(crudo / 1024)} kB -> ${Math.round(comprimido / 1024)} kB (.gz nivel 9)`)
