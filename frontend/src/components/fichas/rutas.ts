/**
 * Dónde se abre cada cosa (PENDIENTE 88, 17-12-2026). Única tabla de «tipo de objeto → pantalla»: antes cada sitio
 * escribía la suya y la mitad no abrían nada (`/tasks?id=`, `/risks?id=`…, que ninguna página leía).
 *
 * Convenio: la pantalla de una lista con fichas abre la suya con `?id=` (hook `useFichaEnUrl`).
 */
export type TipoDeFicha =
  | 'tarea' | 'persona' | 'proyecto' | 'cliente' | 'ticket' | 'entregable' | 'riesgo' | 'factura' | 'contrato'
  | 'presupuesto' | 'proveedor' | 'reunion' | 'documento' | 'demanda' | 'leccion' | 'pir' | 'epica' | 'cambio'
  | 'auditoria' | 'wiki' | 'activo' | 'ci' | 'gasto' | 'oportunidad'

const RUTAS: Record<TipoDeFicha, (id: string) => string> = {
  tarea: id => `/tasks?id=${id}`,
  persona: id => `/resources?id=${id}`,
  proyecto: id => `/projects/${id}`,
  cliente: id => `/clients?id=${id}`,
  ticket: id => `/service-desk?ticket=${id}`,
  entregable: id => `/deliverables?id=${id}`,
  riesgo: id => `/risks?id=${id}`,
  factura: id => `/invoices?id=${id}`,
  contrato: id => `/contracts?id=${id}`,
  presupuesto: id => `/budgets?id=${id}`,
  proveedor: id => `/subcontractors?id=${id}`,
  reunion: id => `/meetings-ai?meeting=${id}`,
  documento: id => `/documents?doc=${id}`,
  demanda: id => `/demand?id=${id}`,
  leccion: id => `/lessons?leccion=${id}`,
  pir: id => `/pir?id=${id}`,
  epica: id => `/epics?id=${id}`,
  cambio: id => `/changes?id=${id}`,
  auditoria: id => `/auditorias/${id}`,
  wiki: id => `/wiki?page=${id}`,
  activo: id => `/alm?id=${id}`,
  ci: id => `/cmdb?id=${id}`,
  gasto: id => `/expenses?id=${id}`,
  oportunidad: id => `/pipeline?id=${id}`,
}

export function rutaDeFicha(tipo: TipoDeFicha, id: string): string {
  return RUTAS[tipo](encodeURIComponent(id))
}

/** Los que se abren encima de la pantalla actual, sin perder dónde estaba la persona. */
export type FichaEncima = Extract<TipoDeFicha, 'tarea' | 'persona'>
export const SE_ABREN_ENCIMA: readonly TipoDeFicha[] = ['tarea', 'persona'] satisfies FichaEncima[]
