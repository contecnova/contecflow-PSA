/**
 * PENDIENTE 153 (22-12-2026): ningún `.catch(() => {})` (ni `() => null`/`undefined`) que se trague un error sin
 * dejar rastro. Lo accesorio pasa por `utils/registrarFallo`; lo que la persona tiene que saber, por un aviso. Se
 * admite `resp.json().catch(() => null)` (el cuerpo de un error que no es JSON no es un fallo).
 */
import fs from 'node:fs'
import path from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { registrarFallo, registrarYNulo } from '../utils/registrarFallo'

const RAIZ = path.resolve(__dirname, '..')
const VACIO = /\.catch\(\(\w*\) => (\{\s*\}|null|undefined)\)/

afterEach(() => vi.restoreAllMocks())

describe('sin catch vacíos (153)', () => {
  it('ningún fichero de src se traga un error en silencio', () => {
    const malos: string[] = []
    const recorrer = (dir: string) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, e.name)
        if (e.isDirectory()) { if (e.name !== '__tests__') recorrer(p); continue }
        if (!/\.(ts|tsx)$/.test(e.name) || /\.test\.tsx?$/.test(e.name)) continue
        fs.readFileSync(p, 'utf8').split('\n').forEach((linea, i) => {
          if (/^\s*(\/\/|\*)/.test(linea)) return
          const l = linea.replace(/\/\/.*$/, '')   // sin el comentario del final de la línea
          if (VACIO.test(l) && !/\.json\(\)\.catch\(\(\) => null\)/.test(l)) malos.push(`${path.relative(RAIZ, p)}:${i + 1}`)
        })
      }
    }
    recorrer(RAIZ)
    expect(malos).toEqual([])
  })

  it('registrarFallo deja el error en la consola con su contexto; con unaVez, solo el primero', () => {
    const aviso = vi.spyOn(console, 'warn').mockImplementation(() => {})
    registrarFallo('prueba: suelto')(new Error('a'))
    const sondeo = registrarFallo('prueba: sondeo', { unaVez: true })
    sondeo(new Error('b')); sondeo(new Error('c'))
    expect(aviso).toHaveBeenCalledTimes(2)
    expect(aviso.mock.calls[0][0]).toBe('[prueba: suelto]')
    expect(registrarYNulo('prueba: nulo')(new Error('d'))).toBeNull()
  })

  it('la subida fallida de auditorías sin conexión avisa a la persona', () => {
    const hook = fs.readFileSync(path.join(RAIZ, 'hooks/useOfflineSync.ts'), 'utf8')
    const sesion = fs.readFileSync(path.join(RAIZ, 'context/AuthContext.tsx'), 'utf8')
    expect(hook).toMatch(/dispatchEvent\(new CustomEvent\(EVENTO_AUDITORIAS_SIN_SUBIR/)
    expect(sesion).toMatch(/addEventListener\(EVENTO_AUDITORIAS_SIN_SUBIR[\s\S]{0,10}/)
    expect(sesion).toMatch(/authcontext\.auditorias_sin_subir/)
  })
})
