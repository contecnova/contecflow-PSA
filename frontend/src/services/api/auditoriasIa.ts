/**
 * IA de auditorías (F7, D11; docs/AUDITORIAS.md §16.4): siempre propuesta que confirma una persona.
 * Rutas de `app/api/v1/endpoints/auditorias_ia.py` (montadas en `/auditorias`).
 */
import api from './_core'
import type { PreguntaDef } from '../../lib/formularios/evaluar'

export interface ConfiguracionIaAud { ia_activada: boolean; tope_ia_externa: string; hay_proveedor_local: boolean }
export interface HallazgoPropuestoIa {
  pregunta: string; clasificacion: string; titulo: string; descripcion: string
  causa_raiz: { metodo: string; porques: string[] }; accion: string
}

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/auditorias'

export const CLAVES_AUD_IA = { configuracion: ['auditorias', 'ia', 'configuracion'] as const }

export const audIaApi = {
  configuracion: () => D<ConfiguracionIaAud>(api.get(`${B}/configuracion/ia`)),
  guardarConfiguracion: (ia_activada: boolean) => D<ConfiguracionIaAud>(api.patch(`${B}/configuracion/ia`, { ia_activada })),
  preguntas: (datos: { norma?: string; texto?: string; idioma?: string }) =>
    D<{ preguntas: PreguntaDef[]; descartadas: number }>(api.post(`${B}/ia/preguntas`, datos)),
  resumen: (id: string, idioma?: string) => D<{ resumen: string }>(api.post(`${B}/${id}/ia/resumen`, { idioma })),
  hallazgos: (id: string, idioma?: string) =>
    D<{ hallazgos: HallazgoPropuestoIa[] }>(api.post(`${B}/${id}/ia/hallazgos`, { idioma })),
}
