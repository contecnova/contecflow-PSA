/**
 * Sin identificadores a la vista (30-11-2026; docs/GUIA_DE_DISENO.md «Nunca ids a la vista»).
 *
 * Regla permanente: ninguna pantalla pinta UUID, ids internos, campos `*_id` ni
 * nombres técnicos. Se pinta «código · nombre» («PRJ-0001 · Rediseño web») o el
 * nombre de la persona; si el registro no trae ninguno de los dos, un respaldo
 * traducido («Proyecto no disponible»), nunca el id. Los ids siguen valiendo en
 * URLs, `key`, `data-*` y enlaces.
 *
 * El servidor añade la etiqueta junto al id (`*_label`, `*_name`, `*_code`,
 * `app/services/etiquetas_legibles.py`); estas utilidades la juntan y traducen
 * los tipos y verbos de los registros de auditoría.
 * Vigilante: `src/__tests__/sinIdsALaVista.test.ts`.
 */
import { etiquetaCodigo } from '../i18n/etiquetaCodigo'

type Traducir = (clave: string, ...resto: never[]) => string

/** «código · nombre» con lo que haya; '' si no hay nada. */
export function codigoYNombre(codigo?: string | number | null, nombre?: string | null): string {
  return [codigo, nombre].filter(x => x !== null && x !== undefined && String(x).trim() !== '').join(' · ')
}

/** La etiqueta legible o el respaldo traducido (`legible.<respaldo>`); nunca el id. */
export function legibleO(t: Traducir, etiqueta: string | null | undefined, respaldo:
  'sin_nombre' | 'persona_no_disponible' | 'proyecto_no_disponible' | 'tarea_no_disponible'
  | 'ticket_no_disponible' | 'elemento_no_disponible' | 'paso_sin_nombre' = 'elemento_no_disponible'): string {
  return etiqueta && etiqueta.trim() ? etiqueta : (t as unknown as (c: string) => string)(`legible.${respaldo}`)
}

/** El tipo de registro traducido («message» → «Mensaje»). */
export function etiquetaDeTipo(t: Traducir, tipo?: string | null): string {
  if (!tipo) return '—'
  return etiquetaCodigo(t as never, 'legible.tipo', tipo, tipo.replace(/_/g, ' '))
}

/** Una acción de auditoría («message.deleted») como texto: «Mensaje · borrado». */
export function etiquetaDeAccion(t: Traducir, accion?: string | null): string {
  if (!accion) return '—'
  const partes = accion.split('.')
  const verbo = partes.length > 1 ? partes.slice(1).join('_') : partes[0]
  const textoVerbo = etiquetaCodigo(t as never, 'legible.accion', verbo, verbo.replace(/_/g, ' '))
  return partes.length > 1 ? `${etiquetaDeTipo(t, partes[0])} · ${textoVerbo}` : textoVerbo
}

/** «in_review» / «PASSWORD_RESET» → «In review» / «Password reset»: último recurso, nunca el código en crudo. */
export function humanizar(codigo: string): string {
  const texto = codigo.replace(/[_.-]+/g, ' ').trim().toLowerCase()
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : codigo
}

/**
 * Un código de enumeración (estado, prioridad, severidad, origen, acción…) con su
 * etiqueta del catálogo (`<catalogo>.<código>`, es/en/zh). Si el catálogo no lo
 * tiene, el código humanizado; nunca el código técnico tal cual (30-11-2026).
 * Catálogos habituales: `estado` (estados y prioridades), `rol_usuario`,
 * `legible.tipo`, `legible.accion`, `legible.severidad`, `legible.origen`.
 * Vigilante: `src/__tests__/sinEnumeracionesEnCrudo.test.ts`.
 */
export function etiquetaDeCodigo(t: Traducir, catalogo: string, codigo?: string | null): string {
  if (codigo === null || codigo === undefined || String(codigo).trim() === '') return '—'
  const texto = etiquetaCodigo(t as never, catalogo, String(codigo), humanizar(String(codigo)))
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

/** Nombre de fichero legible a partir de un nombre («Revisión de accesos Q4» → «revision-de-accesos-q4»); nunca el id. */
export function nombreDeFichero(...partes: (string | number | null | undefined)[]): string {
  const limpio = partes
    .filter(p => p !== null && p !== undefined && String(p).trim() !== '')
    .map(p => String(p).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
      .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''))
    .filter(Boolean)
    .join('-')
  return limpio.slice(0, 80) || 'documento'
}
