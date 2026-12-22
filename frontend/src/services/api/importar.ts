/**
 * services/api/importar.ts — importar desde Excel (PENDIENTE 98 y 99, docs/IMPORTAR_DESDE_EXCEL.md).
 * Tres llamadas por tipo: plantilla (.xlsx), vista previa (no guarda) y confirmar (todo o nada); y el historial de
 * importaciones (cada confirmación deja su trabajo).
 * El interceptor de `_core` ya desenvuelve `{ data, meta }`: `r.data` es el contenido.
 */
import api from './_core'

export type TipoDeImportacion = 'clientes' | 'personas' | 'proyectos' | 'cmdb' | 'imputaciones' | 'gastos'

/** Los seis, en el orden en que se ofrecen (Ajustes › Importar datos). */
export const TIPOS_DE_IMPORTACION: TipoDeImportacion[] = ['clientes', 'personas', 'proyectos', 'cmdb', 'imputaciones', 'gastos']

/** Cada tipo cuelga de la lista de su ficha (mismo módulo y permisos que el alta a mano). */
const RUTA: Record<TipoDeImportacion, string> = {
  clientes: '/clients/import',
  personas: '/users/import',
  proyectos: '/projects/import',
  cmdb: '/sd/cmdb/import',
  // PENDIENTE 99: de quien importa, como su alta a mano.
  imputaciones: '/imputations/import',
  gastos: '/expenses/import',
}

export interface ErrorDeFila {
  columna: string | null
  code: string
  params: Record<string, unknown>
}

export type EstadoDeFila = 'nueva' | 'repetida' | 'error'

export interface FilaDeVistaPrevia {
  /** Número de fila del Excel (la cabecera es la 1). */
  fila: number
  estado: EstadoDeFila
  /** Lo que se leyó de cada columna, tal cual. */
  valores: Record<string, string>
  errores: ErrorDeFila[]
  /** Lo que daría de alta la fila: cliente, contacto, persona, proyecto, tarea, activo, imputacion o gasto. */
  acciones: string[]
}

export interface ColumnaDeImportacion { clave: string; titulo: string; obligatoria: boolean }

export interface TotalesDeImportacion { nuevas: number; repetidas: number; con_errores: number }

export interface VistaPreviaDeImportacion {
  tipo: TipoDeImportacion
  columnas: ColumnaDeImportacion[]
  filas: FilaDeVistaPrevia[]
  totales: TotalesDeImportacion
  max_filas: number
}

export interface ResultadoDeImportacion {
  tipo: TipoDeImportacion
  /** Cuántos de cada cosa: clientes, contactos, personas, proyectos, tareas, activos, imputaciones, gastos. */
  creados: Record<string, number>
  totales: TotalesDeImportacion
}

function conFichero(fichero: File): FormData {
  const fd = new FormData()
  fd.append('file', fichero)
  return fd
}

/** Un error guardado en el historial: código y parámetros (se traducen) y el texto de respaldo. */
export interface ErrorDeTrabajo {
  row: number | null
  field: string | null
  code?: string
  params?: Record<string, unknown>
  error: string
}

/** Un trabajo del historial (`ImportJobHistoryOut`). Los antiguos de la importación CSV retirada traen su tipo en
 * inglés (projects, tasks, users, imputations, expenses) y no traen `creados`. */
export interface TrabajoDeImportacion {
  id: string
  entity_type: string
  filename: string | null
  status: string
  total_rows: number
  succeeded: number
  failed_rows: number
  started_at: string | null
  completed_at: string | null
  created_by_name: string | null
  creados: Record<string, number>
  repetidas: number
  errors: ErrorDeTrabajo[]
}

export interface PaginaDeTrabajos { items: TrabajoDeImportacion[]; total: number }

export const importarApi = {
  plantilla: (tipo: TipoDeImportacion) =>
    api.get(`${RUTA[tipo]}/template`, { responseType: 'blob' }).then(r => r.data as Blob),
  vistaPrevia: (tipo: TipoDeImportacion, fichero: File) =>
    api.post<VistaPreviaDeImportacion>(`${RUTA[tipo]}/preview`, conFichero(fichero)).then(r => r.data),
  confirmar: (tipo: TipoDeImportacion, fichero: File) =>
    api.post<ResultadoDeImportacion>(`${RUTA[tipo]}/confirm`, conFichero(fichero)).then(r => r.data),
  historial: (params: { page: number; page_size: number }): Promise<PaginaDeTrabajos> =>
    api.get<TrabajoDeImportacion[]>('/billing-reports/import/jobs', { params }).then(r => ({
      items: r.data,
      total: Number(r.headers?.['x-total-count'] ?? r.data.length),
    })),
}
