/**
 * CSV descargado desde el navegador: UNA sola forma (PENDIENTE 55 [A3]).
 *
 * Antes había cuatro copias (informe, proyecto BI, simulador de aprobaciones, horas extra), todas con
 * coma fija y punto decimal: en un Excel en castellano, alemán o francés todo caía en la primera
 * columna. Mismo criterio que el servidor (`exportar.formato_csv`, `CSV_SEPARADOR=auto`): `;` y coma
 * decimal donde la coma es decimal; `,` y punto donde no. Comillas solo cuando hacen falta y las celdas
 * que una hoja leería como fórmula, neutralizadas con `'` delante (como `app/core/celdas_seguras.py`).
 */
import { downloadBlob, localeActivo } from './helpers'

export interface FormatoCsv { separador: string; coma: string }

/** Separador y coma decimal del idioma activo (o de `locale`). */
export function formatoCsv(locale: string = localeActivo()): FormatoCsv {
  const coma = new Intl.NumberFormat(locale).format(1.5).includes(',') ? ',' : '.'
  return { separador: coma === ',' ? ';' : ',', coma }
}

const FORMULA = /^[ ]*[=+\-@\t\r]/

function celda(v: unknown, f: FormatoCsv): string {
  if (v === null || v === undefined) return ''
  if (typeof v === 'number') return Number.isFinite(v) ? String(v).replace('.', f.coma) : ''
  let s = String(v)
  if (FORMULA.test(s)) s = `'${s}`
  return s.includes(f.separador) || /["\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

/** El texto del CSV (fin de línea CRLF). */
export function aCsv(cabecera: readonly unknown[], filas: ReadonlyArray<readonly unknown[]>, formato: FormatoCsv = formatoCsv()): string {
  return [cabecera, ...filas].map(fila => fila.map(v => celda(v, formato)).join(formato.separador)).join('\r\n')
}

/** Filas en forma de objeto: columnas = la unión de las claves, en orden de aparición. */
export function aCsvDeObjetos(filas: ReadonlyArray<Record<string, unknown>>, formato: FormatoCsv = formatoCsv()): string {
  const claves = Array.from(filas.reduce((acc, f) => { Object.keys(f || {}).forEach(k => acc.add(k)); return acc }, new Set<string>()))
  return aCsv(claves, filas.map(f => claves.map(k => f?.[k])), formato)
}

/** Descarga con BOM (Excel reconoce el UTF-8). */
export function descargarCsv(contenido: string, nombre: string): void {
  downloadBlob(new Blob(['﻿', contenido], { type: 'text/csv;charset=utf-8' }), nombre)
}
