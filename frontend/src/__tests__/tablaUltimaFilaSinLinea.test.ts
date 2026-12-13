// @vitest-environment node
// 13-12-2026: la última fila de las tablas del kit dejaba una línea solo bajo la primera columna: la regla base
// quitaba el borde de las `td` pero no el de la celda que titula la fila (`th` en el cuerpo, `cabeceraDeFila`).
// Se vio en Formación del portal (back) y Mi formación (portal). Este vigilante exige que la regla cubra las dos.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const CSS = fs.readFileSync(path.resolve(__dirname, '..', 'index.css'), 'utf8')
const TABLA_CSS = fs.readFileSync(path.resolve(__dirname, '..', 'components', 'ui', 'Tabla.css'), 'utf8')
const TABLA = fs.readFileSync(path.resolve(__dirname, '..', 'components', 'ui', 'Tabla.tsx'), 'utf8')

describe('tabla del kit: la última fila sin línea en ninguna celda', () => {
  it('la regla de la última fila quita el borde de td y del th del cuerpo', () => {
    const regla = CSS.split('}').find(r => r.includes('tr:last-child') && r.includes('.contecflow-table'))
    expect(regla, 'falta la regla .contecflow-table tr:last-child').toBeTruthy()
    expect(regla).toMatch(/tr:last-child td/)
    expect(regla).toMatch(/tbody tr:last-child th/)
    expect(regla).toMatch(/border-bottom:\s*none/)
  })

  // 13-12-2026: «ALR-0023» se partía en dos líneas (Alertas del portal). La columna `codigo` no se parte nunca.
  it('la columna codigo nunca se parte', () => {
    expect(TABLA).toMatch(/c\.key === 'codigo'/)
    expect(TABLA_CSS).toMatch(/\.ui-tabla__sin-salto\s*\{\s*white-space:\s*nowrap/)
  })
})
