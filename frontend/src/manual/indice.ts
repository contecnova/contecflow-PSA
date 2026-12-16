/**
 * Índice del manual (16-12-2026, PENDIENTE 82; docs/MANUAL.md): qué páginas hay, para quién y qué pantallas explican.
 *
 * - `capacidad`: quién ve la página (la misma matriz de permisos que las pantallas). Sin ella, cualquiera con sesión.
 * - `rutas`: pantallas que explica: el botón «Ayuda» de la barra abre la página de la pantalla en la que se está.
 * El texto está en `contenido/<idioma>/<id>.md`; el castellano es la fuente.
 */
import { matchPath } from 'react-router-dom'
import type { Capacidad } from '../permisos/capacidades'

export type PaginaDelManual = { id: string; capacidad?: Capacidad; rutas?: string[] }
export type SeccionDelManual = { id: string; paginas: PaginaDelManual[] }

export const MANUAL: SeccionDelManual[] = [
  { id: 'empezar', paginas: [
    { id: 'empezar-entrar', rutas: ['/work-dashboard', '/projects-dashboard', '/team-dashboard', '/'] },
  ] },
  { id: 'flujos', paginas: [
    { id: 'flujo-oportunidad-a-cobro', capacidad: 'finanzas.ver', rutas: ['/pipeline', '/contracts', '/invoices'] },
  ] },
  { id: 'trabajador', paginas: [
    { id: 'registrar-horas', rutas: ['/time', '/imputar', '/timer', '/timesheets'] },
  ] },
]

type Filtro = (p: PaginaDelManual) => boolean

/** El índice con las páginas que cumplen `ver`, sin secciones vacías. */
export const indiceVisible = (ver: Filtro): SeccionDelManual[] =>
  MANUAL.map(s => ({ ...s, paginas: s.paginas.filter(ver) })).filter(s => s.paginas.length > 0)

/** La página que explica una pantalla, entre las que la persona puede ver. */
export function paginaDeLaRuta(ruta: string, ver: Filtro): string | undefined {
  for (const s of MANUAL) {
    for (const p of s.paginas) {
      if (ver(p) && p.rutas?.some(r => matchPath({ path: r, end: true }, ruta))) return p.id
    }
  }
  return undefined
}
