/**
 * services/api/auditoriasPlanificacion.ts — Auditorías F3 (docs/AUDITORIAS.md §12): programas, planes recurrentes,
 * calendario, cumplimiento, LPA (niveles y cobertura) y escalado. API: `/auditorias/...`
 * (app/api/v1/endpoints/auditorias_planificacion.py, montado dentro del router de auditorías).
 *
 * Capacidades: `auditorias.ver` (programas, planes, calendario, cumplimiento, niveles y cobertura),
 * `auditorias.gestionar` (programas, planes, generar, reglas y registro de escalados) y `auditorias.administrar`
 * (niveles LPA, reglas de escalado e interruptores). El interceptor de `_core` desenvuelve `{ data, meta }`.
 */
import api from './_core'
import type { ResumenAud, Textos } from './auditorias'

export interface ProgramaAud {
  id: string; codigo: string; nombre: string; anio: number | null; objetivos: string | null; riesgos: string | null
  alcance: string | null; responsable_id: string | null; responsable: string | null; estado: string
  aprobado_por: string | null; aprobado_en: string | null; planes: number; auditorias: number; hechas: number
  transiciones: string[]; lista_planes?: PlanAud[]
}
export interface PlanAud {
  id: string; codigo: string; nombre: string; tipo: string; tipo_nombres: Textos; plantilla_id: string | null
  programa_id: string | null; ambito_ids: string[]; ambitos: string[]; rrule: string | null; regla_efectiva: string | null
  ventana_dias: number; nivel_lpa: number | null; auditores: string[]; auditores_nombres: (string | null)[]
  estrategia: string; aviso_dias: number; antelacion_dias: number; banco_clave: string | null
  banco_preguntas: number | null; banco_seleccion: string | null; generado_hasta: string | null
  ultima_generacion: string | null; activo: boolean; proximas: string[]
}
export interface PrevistaAud {
  plan_id: string; plan: string; nombre: string; tipo: string; nivel_lpa: number | null; fecha: string; ambitos: number
  virtual: true
}
export interface CalendarioAud { desde: string; hasta: string; auditorias: ResumenAud[]; previstas: PrevistaAud[] }
export interface GrupoCumplimiento {
  clave: string | number | null; nombre?: string | null; total: number; a_tiempo: number; tarde: number
  vencida: number; pendiente: number; cumplimiento: number | null
}
export interface CumplimientoAud {
  desde: string; hasta: string; agrupar: string; total: GrupoCumplimiento; grupos: GrupoCumplimiento[]
}
export interface NivelLpa {
  id: string; nivel: number; nombres: Textos; rol: string | null; equipo: string | null; frecuencia: string | null
  escala_a_nivel: number | null; activo: boolean; planes: number
}
export interface CoberturaNivel extends GrupoCumplimiento {
  nivel: number; nombres: Textos; rol: string | null; frecuencia: string | null; respuestas: number; nok: number
  pct_nok: number | null; nok_repetidos: number; ambitos_previstos: number; ambitos_cubiertos: number
}
export interface CoberturaLpa { desde: string; hasta: string; niveles: CoberturaNivel[] }
export interface ReglaEscalado {
  id: string; clave: string; nombres: Textos; evento: string; condicion: { tipos?: string[]; familias?: string[]; nota_max?: number }
  tras_horas: number; destino: string; destino_valor: string | null; proceso_bpm: string | null; activo: boolean
}
export interface EscaladoAud {
  id: string; regla_id: string | null; regla: string | null; regla_nombres: Textos; evento: string; entidad: string
  entidad_id: string; codigo: string | null; nivel: number; destinatario_id: string | null; destinatario: string | null
  bpm_instancia_id: string | null; proceso_bpm: string | null; en: string | null; resuelto_en: string | null
  url: string | null
}
export interface InformeGeneracion { plan: string; creadas: number; saltadas: number; sin_auditor: number; codigos: string[] }
export interface ConfigPlanificacion {
  planificador_activo: boolean; escalado_activo: boolean; firma_exigida: boolean; independencia_por_defecto: boolean
  disenador_no_publica: boolean; dias_verificacion_eficacia: number; proyecto_acciones_id: string | null
}

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/auditorias'

export const CLAVES_AUD_PLAN = {
  todo: ['aud'] as const,
  programas: (anio?: number) => ['aud', 'programas', anio ?? ''] as const,
  programa: (id: string) => ['aud', 'programa', id] as const,
  planes: (f: Datos) => ['aud', 'planes', f] as const,
  calendario: (f: Datos) => ['aud', 'calendario', f] as const,
  cumplimiento: (f: Datos) => ['aud', 'cumplimiento', f] as const,
  niveles: ['aud', 'niveles-lpa'] as const,
  cobertura: (f: Datos) => ['aud', 'cobertura', f] as const,
  reglas: ['aud', 'reglas-escalado'] as const,
  escalados: (f: Datos) => ['aud', 'escalados', f] as const,
  configuracion: ['aud', 'configuracion-planificacion'] as const,
  bancos: ['frm', 'bancos'] as const,
}

export const audPlanApi = {
  programas: (anio?: number) => D<ProgramaAud[]>(api.get(`${B}/programas`, { params: { anio } })),
  programa: (id: string) => D<ProgramaAud>(api.get(`${B}/programas/${id}`)),
  crearPrograma: (d: Datos) => D<ProgramaAud>(api.post(`${B}/programas`, d)),
  editarPrograma: (id: string, d: Datos) => D<ProgramaAud>(api.patch(`${B}/programas/${id}`, d)),
  estadoPrograma: (id: string, estado: string) => D<ProgramaAud>(api.post(`${B}/programas/${id}/estado`, { estado })),
  planes: (f: Datos = {}) => D<PlanAud[]>(api.get(`${B}/planes`, { params: f })),
  plan: (id: string) => D<PlanAud>(api.get(`${B}/planes/${id}`)),
  crearPlan: (d: Datos) => D<PlanAud>(api.post(`${B}/planes`, d)),
  editarPlan: (id: string, d: Datos) => D<PlanAud>(api.patch(`${B}/planes/${id}`, d)),
  borrarPlan: (id: string) => D<{ borrado: boolean; desactivado: boolean }>(api.delete(`${B}/planes/${id}`)),
  generar: (id: string) => D<InformeGeneracion>(api.post(`${B}/planes/${id}/generar`)),
  previsualizar: (d: Datos) =>
    D<{ regla: string; partes: Record<string, string>; fechas: string[] }>(api.post(`${B}/planes/previsualizar`, d)),
  calendario: (f: Datos) => D<CalendarioAud>(api.get(`${B}/calendario`, { params: f })),
  cumplimiento: (f: Datos) => D<CumplimientoAud>(api.get(`${B}/cumplimiento`, { params: f })),
  niveles: () => D<NivelLpa[]>(api.get(`${B}/niveles-lpa`)),
  crearNivel: (d: Datos) => D<NivelLpa>(api.post(`${B}/niveles-lpa`, d)),
  editarNivel: (id: string, d: Datos) => D<NivelLpa>(api.patch(`${B}/niveles-lpa/${id}`, d)),
  borrarNivel: (id: string) => D<{ borrado: boolean }>(api.delete(`${B}/niveles-lpa/${id}`)),
  cobertura: (f: Datos) => D<CoberturaLpa>(api.get(`${B}/lpa/cobertura`, { params: f })),
  reglas: () => D<ReglaEscalado[]>(api.get(`${B}/reglas-escalado`)),
  crearRegla: (d: Datos) => D<ReglaEscalado>(api.post(`${B}/reglas-escalado`, d)),
  editarRegla: (id: string, d: Datos) => D<ReglaEscalado>(api.patch(`${B}/reglas-escalado/${id}`, d)),
  borrarRegla: (id: string) => D<{ borrado: boolean; desactivado: boolean }>(api.delete(`${B}/reglas-escalado/${id}`)),
  escalados: (f: Datos = {}) => D<EscaladoAud[]>(api.get(`${B}/escalados`, { params: f })),
  resolver: (id: string) => D<EscaladoAud>(api.post(`${B}/escalados/${id}/resolver`)),
  configuracion: () => D<ConfigPlanificacion>(api.get(`${B}/configuracion/planificacion`)),
  guardarConfiguracion: (d: Partial<ConfigPlanificacion>) =>
    D<ConfigPlanificacion>(api.patch(`${B}/configuracion/planificacion`, d)),
  /** Bancos de preguntas de la empresa (los del constructor de formularios, F1). */
  bancos: () => D<{ id: string; clave: string; nombres: Textos; activo: boolean; n_preguntas?: number }[]>(
    api.get('/formularios/bancos')),
}
