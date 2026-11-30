/**
 * services/api/formularios.ts — Motor de formularios común de Auditorías, F1 (docs/AUDITORIAS.md §10).
 * API: `/formularios` (app/api/v1/endpoints/formularios.py).
 *
 * Capacidades: `auditorias.ver` (leer, exportar, evaluar la vista previa) y `auditorias.plantillas`
 * (crear, guardar, publicar, versionar, duplicar, importar, generar desde norma, traducir, bancos).
 * El interceptor de `_core` desenvuelve `{ data, meta }`.
 */
import api from './_core'
import type { Definicion, Evaluacion, OpcionesDeEvaluacion, PreguntaDef, Respuestas, SeccionDef } from '../../lib/formularios/evaluar'

export type Textos = Record<string, string>
export type EstadoPlantilla = 'borrador' | 'publicada' | 'retirada'

export interface VersionFrm {
  id: string; plantilla_id: string; numero: number; estado: EstadoPlantilla; idiomas: string[]
  huella: string | null; notas_cambio: string | null; publicada_por: string | null; publicada_en: string | null
  created_by: string | null; created_at: string | null
}
export interface PlantillaFrm {
  id: string; clave: string; nombres: Textos; descripciones: Textos | null; uso: string; familia: string | null
  estado: EstadoPlantilla; version_vigente: number | null; sembrada: boolean; editada: boolean
  autor_id: string | null; created_at: string | null; updated_at: string | null
  borrador?: number | null
}
/** En la lista `versiones` es el número de versiones; en la ficha, la lista. */
export type PlantillaEnLista = PlantillaFrm & { versiones: number }
export type PlantillaConVersiones = PlantillaFrm & { versiones: VersionFrm[] }

export interface Problema {
  codigo: string; nivel: 'error' | 'aviso'; seccion?: string; pregunta?: string; campo?: string; idioma?: string
  opcion?: string; referencia?: string
}
export interface VersionConContenido {
  version: VersionFrm; plantilla: PlantillaFrm; contenido: Definicion; problemas: Problema[]; publicable: boolean
  intacta: boolean | null
}
export interface CatalogoFrm {
  tipos: string[]; puntuables: string[]; evidencias: string[]; usos: string[]; familias: string[]
  clasificaciones: string[]; operadores: string[]; combinadores: string[]; idiomas: string[]
  niveles_lpa: { nivel: number; nombres: Textos }[]
}
export interface Diferencias {
  a: VersionFrm; b: VersionFrm; iguales: boolean
  secciones: { anadidas: string[]; quitadas: string[]; cambiadas: { clave: string; campos: string[] }[] }
  preguntas: {
    anadidas: { clave: string; seccion: string }[]; quitadas: { clave: string; seccion: string }[]
    cambiadas: { clave: string; seccion: string; campos: string[]; antes: Record<string, unknown>; despues: Record<string, unknown> }[]
  }
}
/** `controles`: controles ACTIVOS de la norma; `propio`: marco creado por la empresa en la Biblioteca (30-11-2026). */
export interface Norma { clave: string; nombre: string; version: string | null; controles: number; propio?: boolean }
export interface BancoFrm {
  id: string; clave: string; nombres: Textos; descripciones: Textos | null; activo: boolean; sembrado: boolean
  n_preguntas?: number; preguntas?: PreguntaDef[]; problemas?: Problema[]
}
export interface InformeTraduccion {
  idiomas: Record<string, { catalogo: number; servicio: number; pendientes: number }>
  servicio: string | null
}

export type { Definicion, Evaluacion, OpcionesDeEvaluacion, PreguntaDef, Respuestas, SeccionDef }

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/formularios'

export const CLAVES_FRM = {
  todo: ['frm'] as const,
  catalogo: ['frm', 'catalogo'] as const,
  plantillas: (f: Datos) => ['frm', 'plantillas', f] as const,
  plantilla: (id: string) => ['frm', 'plantilla', id] as const,
  version: (id: string) => ['frm', 'version', id] as const,
  diferencias: (a: string, b: string) => ['frm', 'diferencias', a, b] as const,
  normas: ['frm', 'normas'] as const,
  bancos: ['frm', 'bancos'] as const,
  banco: (id: string) => ['frm', 'banco', id] as const,
}

export const frmApi = {
  catalogo: () => D<CatalogoFrm>(api.get(`${B}/catalogo`)),
  plantillas: (f: Datos = {}) => D<PlantillaEnLista[]>(api.get(`${B}/plantillas`, { params: f })),
  plantilla: (id: string) => D<PlantillaConVersiones>(api.get(`${B}/plantillas/${id}`)),
  crear: (d: Datos) => D<PlantillaConVersiones>(api.post(`${B}/plantillas`, d)),
  editar: (id: string, d: Datos) => D<PlantillaConVersiones>(api.patch(`${B}/plantillas/${id}`, d)),
  borrar: (id: string) => D<{ borrada: boolean }>(api.delete(`${B}/plantillas/${id}`)),
  retirar: (id: string) => D<PlantillaConVersiones>(api.post(`${B}/plantillas/${id}/retirar`)),
  reactivar: (id: string) => D<PlantillaConVersiones>(api.post(`${B}/plantillas/${id}/reactivar`)),
  duplicar: (id: string, d: Datos) => D<PlantillaConVersiones>(api.post(`${B}/plantillas/${id}/duplicar`, d)),
  nuevaVersion: (id: string, desde_id?: string) =>
    D<VersionConContenido>(api.post(`${B}/plantillas/${id}/versiones`, { desde_id })),
  exportar: (id: string, version_id?: string) =>
    D<Datos>(api.get(`${B}/plantillas/${id}/exportar`, { params: { version_id } })),
  importar: (datos: Datos, clave?: string) => D<PlantillaConVersiones>(api.post(`${B}/importar`, { datos, clave })),
  normas: () => D<Norma[]>(api.get(`${B}/normas`)),
  desdeNorma: (d: Datos) => D<PlantillaConVersiones>(api.post(`${B}/desde-norma`, d)),
  version: (id: string) => D<VersionConContenido>(api.get(`${B}/versiones/${id}`)),
  guardar: (id: string, d: { secciones: SeccionDef[]; idiomas?: string[]; notas_cambio?: string | null }) =>
    D<VersionConContenido>(api.put(`${B}/versiones/${id}`, d)),
  descartar: (id: string) => D<{ borrada: boolean }>(api.delete(`${B}/versiones/${id}`)),
  publicar: (id: string, notas_cambio?: string) =>
    D<VersionConContenido>(api.post(`${B}/versiones/${id}/publicar`, { notas_cambio })),
  traducir: (id: string, d: { idiomas?: string[]; usar_servicio?: boolean; sobrescribir?: boolean }) =>
    D<InformeTraduccion>(api.post(`${B}/versiones/${id}/traducir`, d)),
  evaluar: (id: string, respuestas: Respuestas, opciones?: OpcionesDeEvaluacion) =>
    D<Evaluacion>(api.post(`${B}/versiones/${id}/evaluar`, { respuestas, opciones })),
  diferencias: (a: string, b: string) => D<Diferencias>(api.get(`${B}/diferencias`, { params: { a, b } })),
  bancos: () => D<BancoFrm[]>(api.get(`${B}/bancos`)),
  banco: (id: string) => D<BancoFrm>(api.get(`${B}/bancos/${id}`)),
  crearBanco: (d: Datos) => D<BancoFrm>(api.post(`${B}/bancos`, d)),
  guardarBanco: (id: string, d: Datos) => D<BancoFrm>(api.put(`${B}/bancos/${id}`, d)),
  borrarBanco: (id: string) => D<{ borrado: boolean }>(api.delete(`${B}/bancos/${id}`)),
}
