/**
 * PENDIENTE 110 (22-12-2026): las cifras de pantalla salen en el idioma activo («35,8» en castellano), no con el
 * punto fijo de `.toFixed()`. `fmtFijo` es su sustituto (decimales fijos) y la regla de ESLint impide que vuelva.
 */
import fs from 'node:fs'
import path from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { fijarIdiomaDeFormato, fmtFijo, fmtNumber, fmtPct } from '../utils/helpers'

afterEach(() => fijarIdiomaDeFormato(null))

describe('cifras en el idioma activo (110)', () => {
  it('castellano con coma decimal y decimales fijos', () => {
    fijarIdiomaDeFormato('es')
    expect(fmtFijo(35.8, 1)).toBe('35,8')
    expect(fmtFijo(1, 2)).toBe('1,00')
    expect(fmtFijo(35.84, 0)).toBe('36')
    expect(fmtNumber(35.8)).toBe('35,8')
    expect(fmtPct(12.34, 0)).toBe('12%')
  })

  it('inglés con punto decimal', () => {
    fijarIdiomaDeFormato('en')
    expect(fmtFijo(35.8, 1)).toBe('35.8')
    expect(fmtFijo(0.5, 2)).toBe('0.50')
  })

  it('sin dato, raya; un texto numérico del servidor se formatea', () => {
    expect(fmtFijo(null, 1)).toBe('—')
    expect(fmtFijo(undefined, 1)).toBe('—')
    expect(fmtFijo('abc', 1)).toBe('—')
    fijarIdiomaDeFormato('es')
    expect(fmtFijo('2.5', 1)).toBe('2,5')
  })

  it('ninguna pantalla usa .toFixed() salvo excepción justificada en la línea', () => {
    const raiz = path.resolve(__dirname, '..')
    const sinJustificar: string[] = []
    const recorrer = (dir: string) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, e.name)
        if (e.isDirectory()) { recorrer(p); continue }
        if (!e.name.endsWith('.tsx') || /\.test\.tsx$/.test(e.name)) continue
        const lineas = fs.readFileSync(p, 'utf8').split('\n')
        lineas.forEach((l, i) => {
          if (/\.toFixed\(/.test(l) && !/eslint-disable-next-line contec\/sin-tofixed-en-pantalla -- \S/.test(lineas[i - 1] ?? '')) {
            sinJustificar.push(`${path.relative(raiz, p)}:${i + 1}`)
          }
        })
      }
    }
    for (const d of ['pages', 'components']) recorrer(path.join(raiz, d))
    expect(sinJustificar).toEqual([])
  })
})
