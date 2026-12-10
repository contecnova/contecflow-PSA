// @vitest-environment node
// Vigilante «Cada importe con SU moneda» (PENDIENTE 70, 10-12-2026).
//
// `fmtCurrency(n, moneda)` exige la moneda (el tipo ya no la deja fuera). La auditoría 55 (A4 §4.3)
// midió 69 llamadas sin ella: la cifra salía sin símbolo («COSTES 68.252») aunque el dato estuviera
// en dólares. La regla es: la moneda del registro y, si el dato no la trae, la de la empresa,
// resuelta de forma explícita en la pantalla (`fila.currency || useFormatoMoneda().moneda`).
//
// El tipo no basta: sin `strictNullChecks` (tsconfig.json) pasa `fila.currency` aunque sea null.
// Este test recorre src/ con el árbol sintáctico de TypeScript y falla si una llamada:
//  - no lleva segundo argumento;
//  - lleva una moneda fija ('EUR', "USD"…) o `undefined`/`null`, o `x ?? undefined`;
//  - lleva la moneda de un registro (`algo.currency`, `algo?.moneda`) sin respaldo `||`/`??`.
// Las del hook (`fmtMoneda.moneda`, `useFormatoMoneda().moneda`) ya son la de la empresa.
import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { describe, expect, it } from 'vitest'
import { fmtCurrency, fmtSumaPorMoneda } from '../utils/helpers'

const RAIZ = path.resolve(__dirname, '..')
const HOOKS_DE_EMPRESA = new Set(['fmtMoneda', 'dinero', 'useFormatoMoneda'])

function ficheros(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) return e.name === '__tests__' ? [] : ficheros(p)
    return /\.tsx?$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [p] : []
  })
}

function raiz(e: ts.Expression): string {
  let x: ts.Expression = e
  while (ts.isPropertyAccessExpression(x) || ts.isCallExpression(x) || ts.isNonNullExpression(x)) x = x.expression
  return ts.isIdentifier(x) ? x.text : ''
}

function problema(arg: ts.Expression | undefined): string | null {
  if (!arg) return 'sin moneda'
  let a = arg
  while (ts.isParenthesizedExpression(a) || ts.isAsExpression(a)) a = a.expression
  if (ts.isStringLiteralLike(a)) return 'moneda fija'
  if (a.kind === ts.SyntaxKind.NullKeyword || (ts.isIdentifier(a) && a.text === 'undefined')) return 'moneda vacía'
  if (ts.isBinaryExpression(a)) {
    const der = a.right
    if (der.kind === ts.SyntaxKind.NullKeyword || (ts.isIdentifier(der) && der.text === 'undefined')) return 'respaldo vacío'
    return null
  }
  if (ts.isPropertyAccessExpression(a) && /^(currency|moneda)$/.test(a.name.text) && !HOOKS_DE_EMPRESA.has(raiz(a))) {
    return 'moneda del registro sin respaldo de la empresa'
  }
  return null
}

describe('fmtCurrency: cada importe con su moneda', () => {
  it('ninguna llamada de src/ sin moneda, con una fija o con la del registro sin respaldo', () => {
    const malas: string[] = []
    let llamadas = 0
    for (const f of ficheros(RAIZ)) {
      const texto = fs.readFileSync(f, 'utf8')
      if (!texto.includes('fmtCurrency(')) continue
      const sf = ts.createSourceFile(f, texto, ts.ScriptTarget.Latest, true, f.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS)
      const visitar = (n: ts.Node): void => {
        if (ts.isCallExpression(n) && ts.isIdentifier(n.expression) && n.expression.text === 'fmtCurrency') {
          llamadas++
          const p = problema(n.arguments[1])
          if (p) malas.push(`${path.relative(RAIZ, f)}:${sf.getLineAndCharacterOfPosition(n.getStart()).line + 1} ${p}: ${n.getText().slice(0, 100)}`)
        }
        ts.forEachChild(n, visitar)
      }
      visitar(sf)
    }
    expect(llamadas).toBeGreaterThan(50)   // el recorrido encuentra las llamadas (no pasa en vacío)
    expect(malas).toEqual([])
  }, 60_000)   // lee todo src/ (unos miles de ficheros)

  it('la regla caza lo que debe (mutación)', () => {
    const casos: [string, boolean][] = [
      ['fmtCurrency(n)', true], ["fmtCurrency(n, 'EUR')", true], ['fmtCurrency(n, undefined)', true],
      ['fmtCurrency(n, f.moneda ?? undefined)', true], ['fmtCurrency(n, f.currency)', true],
      ['fmtCurrency(n, r.data?.currency)', true],
      ['fmtCurrency(n, f.currency || monedaEmpresa)', false], ['fmtCurrency(n, moneda)', false],
      ['fmtCurrency(n, fmtMoneda.moneda)', false], ['fmtCurrency(n, useFormatoMoneda().moneda)', false],
    ]
    for (const [codigo, malo] of casos) {
      const sf = ts.createSourceFile('x.ts', codigo, ts.ScriptTarget.Latest, true)
      const llamada = (sf.statements[0] as ts.ExpressionStatement).expression as ts.CallExpression
      expect([codigo, problema(llamada.arguments[1]) !== null]).toEqual([codigo, malo])
    }
  })

  it('pinta el símbolo de la moneda que se le da y suma sin mezclar monedas', () => {
    expect(fmtCurrency(1234, 'USD')).toMatch(/\$/)
    expect(fmtCurrency(null, 'EUR')).toMatch(/€/)
    const filas = [{ n: 100, m: 'EUR' }, { n: 50, m: 'USD' }, { n: 20, m: 'EUR' }, { n: 0, m: 'GBP' }]
    const suma = fmtSumaPorMoneda(filas, f => f.n, f => f.m)
    expect(suma.split(' · ')).toHaveLength(2)          // EUR y USD; la de cero no aparece
    expect(suma).toMatch(/120/)
    expect(suma).toMatch(/\$/)
    expect(fmtSumaPorMoneda([], () => 1, () => 'EUR')).toBe('')
  })
})
