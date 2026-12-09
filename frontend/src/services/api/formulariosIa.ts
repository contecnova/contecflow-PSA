/**
 * IA que PROPONE respuestas (PENDIENTE 49; docs/AUDITORIAS.md §16.5 y docs/PIR.md §11). Solo PIR y auditorías: en
 * desempeño, actas y formularios públicos el servidor lo prohíbe (`frm_ia_prohibida`). Nada se guarda al pedirlas:
 * la persona acepta o edita y guarda por la ruta de siempre con `ia` ({token, preguntas}).
 */
import api from './_core'

export interface RespuestaPropuesta { pregunta: string; valor: unknown; comentario: string | null; motivo: string | null }
export interface PropuestaIa { propuestas: RespuestaPropuesta[]; descartadas: number; token: string | null }
/** Lo que se manda al guardar: el token de la propuesta y las preguntas tomadas de ella. */
export interface DecisionIa { token: string; preguntas: string[] }

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)

export const iaRespuestasApi = {
  pir: (id: string, idioma?: string) => D<PropuestaIa>(api.post(`/pir/${id}/ia/respuestas`, { idioma })),
  auditoria: (id: string, idioma?: string) => D<PropuestaIa>(api.post(`/auditorias/${id}/ia/respuestas`, { idioma })),
}
