/** Paso entre los filtros de una consulta (`FiltroDeConsulta`) y las filas que se escriben en pantalla. */
import type { FiltroDeConsulta, Operador } from '../../services/api/analitica'

/** Un filtro tal como se escribe. `guardado` es el que ya existía: si no se toca, se devuelve igual (un código «007» no pasa a 7). */
export interface FilaDeFiltro { column: string; op: Operador; valor: string; guardado?: FiltroDeConsulta }

export const conLista = (op: Operador) => op === 'in' || op === 'not_in' || op === 'between'
const textoDeValores = (v: unknown[] | undefined) => (v ?? []).map(String).join(', ')

/** Valores del filtro: listas separadas por comas para `in`, `not_in` y `between`; nada para `is_null`. */
export function valoresDeFiltro(op: Operador, valor: string): unknown[] {
  if (op === 'is_null') return []
  const partes = conLista(op) ? valor.split(',').map(v => v.trim()).filter(Boolean) : [valor.trim()]
  return partes.map(v => (v !== '' && Number.isFinite(Number(v)) ? Number(v) : v))
}

export const filasDeFiltros = (filtros: FiltroDeConsulta[] | undefined): FilaDeFiltro[] =>
  (filtros ?? []).map(f => ({ column: f.column, op: f.op ?? 'eq', valor: textoDeValores(f.values), guardado: f }))

const sinTocar = (f: FilaDeFiltro, g: FiltroDeConsulta) =>
  g.column === f.column && (g.op ?? 'eq') === f.op && textoDeValores(g.values) === f.valor

export const filtrosDeFilas = (filas: FilaDeFiltro[]): FiltroDeConsulta[] => filas
  .filter(f => f.column && (f.op === 'is_null' || f.valor.trim()))
  .map(f => (f.guardado && sinTocar(f, f.guardado) ? f.guardado : { column: f.column, op: f.op, values: valoresDeFiltro(f.op, f.valor) }))
