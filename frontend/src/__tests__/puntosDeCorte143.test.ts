// @vitest-environment node
// PENDIENTE 143 (22-12-2026): los puntos de corte son una escala corta en un único sitio
// (`components/ui/puntosDeCorte.ts`, GUIA_DE_DISENO §5.6). Antes, 19 anchos distintos en `@media`, `matchMedia` e
// `innerWidth`. Este vigilante falla si aparece un ancho de pantalla fuera de la escala o una consulta escrita
// a mano en el código (`useMediaQuery('(max-width: …)')` en vez de `hasta('…')`).
// Las consultas de contenedor (`@container`) miden la pieza, no la pantalla: quedan fuera.
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { ANCHOS_DE_CORTE, PUNTOS_DE_CORTE, desde, hasta } from '../components/ui/puntosDeCorte'

const SRC = path.resolve(__dirname, '..')
const ESCALA = new Set(ANCHOS_DE_CORTE)

function ficheros(dir: string, salida: string[] = []): string[] {
  for (const n of fs.readdirSync(dir)) {
    const p = path.join(dir, n)
    if (fs.statSync(p).isDirectory()) { if (n !== '__tests__' && n !== 'node_modules') ficheros(p, salida) }
    else if (/\.(css|tsx?)$/.test(n) && !/\.test\.tsx?$/.test(n)) salida.push(p)
  }
  return salida
}

/** Incumplimientos de un texto (hoja de estilo o código con estilos en plantilla). */
function analizarPuntosDeCorte(texto: string, esCodigo: boolean): string[] {
  const sinComentarios = texto.replace(/\/\*[\s\S]*?\*\//g, '')
  const fallos: string[] = []
  for (const m of sinComentarios.matchAll(/@media\b([^{]*)\{/g)) {
    const consulta = m[1]
    if (/(max|min)-width\s*:/.test(consulta)) fallos.push(`sintaxis antigua «@media${consulta.trim()}»: usa (width <= N)`)
    for (const n of consulta.matchAll(/(\d+(?:\.\d+)?)px/g)) {
      if (!ESCALA.has(Number(n[1]))) fallos.push(`ancho fuera de la escala ${n[1]}px en «@media${consulta.trim()}»`)
    }
  }
  if (esCodigo) {
    for (const m of sinComentarios.matchAll(/(?:useMediaQuery|matchMedia\??\.?)\(\s*['"`]\(\s*(?:max|min)-width[^'"`]*['"`]/g)) {
      fallos.push(`consulta escrita a mano ${m[0]}: usa hasta()/desde() del kit`)
    }
    for (const m of sinComentarios.matchAll(/innerWidth\s*(?:<=|<|>=|>)\s*(\d{3,4})\b/g)) {
      if (!ESCALA.has(Number(m[1]))) fallos.push(`innerWidth con ancho fuera de la escala: ${m[0]}`)
    }
  }
  return fallos
}

describe('puntos de corte (PENDIENTE 143)', () => {
  it('la escala es corta, ordenada y cubre los anchos típicos', () => {
    expect(ANCHOS_DE_CORTE.length).toBeLessThanOrEqual(6)
    expect([...ANCHOS_DE_CORTE]).toEqual([...ANCHOS_DE_CORTE].sort((a, b) => a - b))
    expect(PUNTOS_DE_CORTE.tableta).toBe(768)
    expect(PUNTOS_DE_CORTE.portatil).toBe(1024)
    expect(hasta('tabletaAncha')).toBe('(width <= 900px)')
    expect(desde('tableta')).toBe('(width > 768px)')
  })

  it('detecta lo que no vale', () => {
    expect(analizarPuntosDeCorte('@media (width <= 860px) { .a { color: red } }', false)).toHaveLength(1)
    expect(analizarPuntosDeCorte('@media (max-width: 900px) { }', false)).toHaveLength(1)
    expect(analizarPuntosDeCorte('@media (768px < width <= 1024px) { } @media print { }', false)).toEqual([])
    expect(analizarPuntosDeCorte('@container x (max-width: 880px) { }', false)).toEqual([])
    expect(analizarPuntosDeCorte("useMediaQuery('(max-width: 900px)')", true)).toHaveLength(1)
    expect(analizarPuntosDeCorte('if (window.innerWidth <= 860) {}', true)).toHaveLength(1)
    expect(analizarPuntosDeCorte('if (window.innerWidth <= 1024) {}', true)).toEqual([])
  })

  it('ninguna hoja ni pantalla usa un punto de corte fuera de la escala', () => {
    const fallos: string[] = []
    for (const f of ficheros(SRC)) {
      for (const x of analizarPuntosDeCorte(fs.readFileSync(f, 'utf8'), !f.endsWith('.css'))) {
        fallos.push(`${path.relative(SRC, f).replace(/\\/g, '/')}: ${x}`)
      }
    }
    expect(fallos).toEqual([])
  })
})
