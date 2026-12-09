/**
 * services/api/auditorias.ts — Auditorías F2 (docs/AUDITORIAS.md §11): ejecución, hallazgos y acciones, informe
 * y bandeja única. API: `/auditorias` (app/api/v1/endpoints/auditorias.py).
 *
 * Capacidades: `auditorias.ver` (bandeja, lista, ficha, informe, evidencias), `auditorias.ejecutar` (empezar,
 * responder, evidencias, firmas, enviar; corregir; acciones propias), `auditorias.gestionar` (crear, asignar,
 * revisar, cerrar, anular, hallazgos, acciones, verificar y panel) y `auditorias.plantillas` (imagen del estándar).
 * El interceptor de `_core` desenvuelve `{ data, meta }`.
 */
import type { DecisionIa } from './formulariosIa'
import api from './_core'
import { API_BASE_URL } from './urls'
import type { Definicion, Evaluacion, Respuestas } from '../../lib/formularios/evaluar'

export type Textos = Record<string, string>

export interface TipoAud {
  clave: string; familia: string; nombres: Textos; umbral_verde: number; umbral_ambar: number
  clasificaciones: string[]; exige_independencia: boolean; exige_firma_auditado: boolean; exige_ubicacion: boolean
  plantilla_clave: string | null; activo: boolean
}
export interface AmbitoAud {
  id: string; padre_id: string | null; codigo: string | null; nombre: string; nivel: string; profundidad: number
  responsable_id: string | null
}
export interface CatalogoAud {
  tipos: TipoAud[]
  plantillas: { id: string; clave: string; nombres: Textos; familia: string | null; version_vigente: number | null }[]
  ambitos: AmbitoAud[]; estados: string[]; conclusiones: string[]; clasificaciones: string[]
  clases_accion: string[]; metodos: string[]; destinos: string[]
}
export interface ResumenAud {
  id: string; codigo: string; origen: string; tipo: string; tipo_nombres: Textos; familia: string | null
  titulo: string | null; estado: string; ambito_id: string | null; ambito: string | null; nivel_lpa: number | null
  fecha_prevista: string | null; ventana_hasta: string | null; fecha_inicio: string | null; fecha_fin: string | null
  nota: number | null; semaforo: string | null; conclusion: string | null; auditor_usuario_id: string | null
  auditor: string | null; auditado_id: string | null; auditado: string | null; responsable_id: string | null
  responsable: string | null; programa_cert_id: string | null; vencida: boolean; cerrada_en: string | null
  /** F5 (docs/AUDITORIAS.md §14): la hace alguien de fuera (auditor por enlace, proveedor o cliente por su portal). */
  ejecutor_externo?: 'auditor' | 'proveedor' | 'cliente' | null; externo_objeto_id?: string | null
}
export interface AccionAud {
  id: string; origen: string; hallazgo_id: string; clase: string; metodo: string
  analisis: Record<string, unknown> | null; analisis_causa: string | null; plan: string
  responsable_id: string | null; responsable: string | null; fecha_limite: string | null; estado: string
  vencida: boolean; tarea: { id: string; code: string; status: string; project_id: string } | null
  hecho_por: string | null; hecho: string | null; hecho_en: string | null; verificar_el: string | null
  verificacion: string | null; verificado: string | null; verificado_en: string | null
}
export interface HallazgoAud {
  id: string; codigo: string; origen: string; auditoria_id: string; auditoria: string | null; tipo: string
  critica: boolean; pregunta: string | null; titulo: string; descripcion: string | null; estado: string
  fecha_limite: string | null; vencido: boolean; destino: string; riesgo_id: string | null; leccion_id: string | null
  corregido_por: string | null; corregido: string | null; cerrado: string | null; url: string
  acciones?: AccionAud[]
}
export interface EvidenciaAud {
  id: string; tipo: string; pregunta: string | null; document_id: string | null; huella: string | null
  anotada: boolean; tomada_en: string | null; subida_por: string | null; created_at: string | null
}
export interface RespuestaGuardada {
  valor?: unknown; na?: boolean; comentario?: string | null; evidencias?: number; id: string
  cambiada_tras_envio: boolean; motivo_cambio: string | null
}
export interface PermisosAud {
  empezar?: boolean; responder?: boolean; cambiar_tras_envio?: boolean; firmar_auditado?: boolean; editar?: boolean
  revisar?: boolean; cerrar?: boolean; anular?: boolean; hallazgos?: boolean; informe?: boolean
  /** PENDIENTE 37: auditoría in situ desde esta autoevaluación. */
  in_situ?: boolean
}
/** PENDIENTE 37 (docs/AUDITORIAS.md §17): enlace entre una autoevaluación y su auditoría in situ (código, nunca id a la vista). */
export interface EnlaceAud { id: string; codigo: string; titulo: string | null; estado: string }
/** Topes de evidencias de la empresa (foto y vídeo se preparan en el navegador antes de subir). */
export interface PoliticaEvidencias { fotos_max: number; foto_max_kb: number; video_max_kb: number }
/** Ámbito auditado (Configuración › Ámbitos). */
export interface AmbitoGestion {
  id: string; padre_id: string | null; padre: string | null; codigo: string | null; nombre: string; nivel: string
  profundidad: number; responsable_id: string | null; responsable: string | null; objeto_tipo: string | null
  activo: boolean; tiene_qr: boolean
}
export interface FichaAud extends ResumenAud {
  hallazgos: HallazgoAud[]
  permisos: PermisosAud
  version?: { id: string; numero: number; huella: string | null; idiomas: string[] } | null
  plantilla?: { id: string; clave: string; nombres: Textos } | null
  tipo_def?: TipoAud | null
  definicion?: Definicion
  idioma?: string
  equipo?: string[]
  bloqueada_por?: string | null
  ejecutor?: string | null
  respuestas?: Record<string, RespuestaGuardada>
  evidencias?: EvidenciaAud[]
  firma_auditor?: boolean
  firma_auditado?: boolean
  evaluacion?: Evaluacion
  ubicacion_permitida?: boolean
  resultado?: string | null
  // PENDIENTE 37: QR del ámbito leído en el sitio, política de evidencias e in situ.
  ambito_qr_en?: string | null
  ambito_qr_coincide?: boolean | null
  ambito_qr_huella?: string | null
  politica_evidencias?: PoliticaEvidencias
  origen_auditoria?: EnlaceAud | null
  auditorias_in_situ?: EnlaceAud[]
}
export interface ElementoBandeja {
  clase: string; origen: string; id: string; codigo: string; titulo: string | null; estado: string
  auditoria_id: string | null; auditoria: string | null; fecha: string | null; vencido: boolean; url: string
  clasificacion?: string; clase_accion?: string
}
export interface Bandeja { elementos: ElementoBandeja[]; totales: Record<string, number> }
export interface PanelAud {
  auditorias: number; estados: Record<string, number>; semaforos: Record<string, number>; nota_media: number | null
  vencidas: number; hallazgos_abiertos: Record<string, number>; acciones_abiertas: number; acciones_vencidas: number
  eficacia: number | null; recientes: ResumenAud[]
  // F6 (docs/AUDITORIAS.md §15.1): respaldo de las teselas del catálogo (mismas funciones que las métricas).
  cumplimiento_plan: number | null; nc_repetidas: number; semaforo_rojo_pct: number | null; escalados_abiertos: number
}

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/auditorias'
const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } }

export const CLAVES_AUD = {
  todo: ['aud'] as const,
  catalogo: ['aud', 'catalogo'] as const,
  ambitos: (todos: boolean) => ['aud', 'ambitos', todos] as const,
  qr: (codigo: string) => ['aud', 'qr', codigo] as const,
  bandeja: (origen?: string) => ['aud', 'bandeja', origen ?? ''] as const,
  panel: (origen?: string) => ['aud', 'panel', origen ?? ''] as const,
  lista: (f: Datos) => ['aud', 'lista', f] as const,
  ficha: (id: string) => ['aud', 'ficha', id] as const,
  hallazgos: (f: Datos) => ['aud', 'hallazgos', f] as const,
  acciones: (f: Datos) => ['aud', 'acciones', f] as const,
}

/** URL del fichero de una evidencia o firma (la sesión va en la cookie). */
export const urlDeEvidencia = (id: string) => `${API_BASE_URL}${B}/evidencias/${id}/contenido`
/** URL de la imagen del estándar de una pregunta. */
export const urlDeImagen = (documentId: string) => `${API_BASE_URL}${B}/imagenes/${documentId}`
/** URL del informe PDF. */
export const urlDeInforme = (id: string, idioma?: string) =>
  `${API_BASE_URL}${B}/${id}/informe${idioma ? `?idioma=${encodeURIComponent(idioma)}` : ''}`

export const audApi = {
  catalogo: () => D<CatalogoAud>(api.get(`${B}/catalogo`)),
  bandeja: (origen?: string) => D<Bandeja>(api.get(`${B}/bandeja`, { params: { origen } })),
  panel: (origen?: string) => D<PanelAud>(api.get(`${B}/panel`, { params: { origen } })),
  lista: (f: Datos = {}) => D<ResumenAud[]>(api.get(B, { params: f })),
  ficha: (id: string) => D<FichaAud>(api.get(`${B}/${id}`)),
  crear: (d: Datos) => D<FichaAud>(api.post(B, d)),
  editar: (id: string, d: Datos) => D<FichaAud>(api.patch(`${B}/${id}`, d)),
  empezar: (id: string, d: Datos = {}) => D<FichaAud>(api.post(`${B}/${id}/empezar`, d)),
  /** `ia` (PENDIENTE 49): token y preguntas del lote tomadas de la propuesta de la IA. */
  responder: (id: string, respuestas: Datos[], motivo?: string, ia?: DecisionIa) =>
    D<{ evaluacion: Evaluacion; guardadas: number }>(api.put(`${B}/${id}/respuestas`, { respuestas, motivo, ...(ia ? { ia } : {}) })),
  subirEvidencia: (id: string, fichero: File, d: { tipo: string; pregunta?: string; anotada?: boolean }) => {
    const fd = new FormData()
    fd.append('fichero', fichero)
    fd.append('tipo', d.tipo)
    if (d.pregunta) fd.append('pregunta', d.pregunta)
    fd.append('tomada_en', new Date().toISOString())
    if (d.anotada) fd.append('anotada', 'true')
    return D<EvidenciaAud>(api.post(`${B}/${id}/evidencias`, fd, MULTIPART))
  },
  borrarEvidencia: (id: string) => D<{ borrada: boolean }>(api.delete(`${B}/evidencias/${id}`)),
  firmar: (id: string, png: Blob, rol: 'auditor' | 'auditado') => {
    const fd = new FormData()
    fd.append('fichero', new File([png], `firma-${rol}.png`, { type: 'image/png' }))
    fd.append('rol', rol)
    return D<FichaAud>(api.post(`${B}/${id}/firmas`, fd, MULTIPART))
  },
  enviar: (id: string, d: Datos = {}) => D<FichaAud>(api.post(`${B}/${id}/enviar`, d)),
  // PENDIENTE 37 (docs/AUDITORIAS.md §17): ámbitos y su QR, leer un QR y auditoría in situ.
  ambitos: (todos = false) => D<AmbitoGestion[]>(api.get(`${B}/ambitos`, { params: { todos } })),
  crearAmbito: (d: Datos) => D<AmbitoGestion>(api.post(`${B}/ambitos`, d)),
  editarAmbito: (id: string, d: Datos) => D<AmbitoGestion>(api.patch(`${B}/ambitos/${id}`, d)),
  nuevoQr: (id: string) => D<AmbitoGestion>(api.post(`${B}/ambitos/${id}/qr`)),
  etiquetaQr: (id: string) => api.get(`${B}/ambitos/${id}/qr`, { responseType: 'blob' }).then(r => r.data as Blob),
  porQr: (codigo: string) => D<{ ambito: AmbitoGestion; auditorias: ResumenAud[] }>(api.get(`${B}/ambitos/qr/${encodeURIComponent(codigo)}`)),
  inSitu: (id: string, d: Datos = {}) => D<FichaAud>(api.post(`${B}/${id}/in-situ`, d)),
  revisar: (id: string, hallazgos?: Datos[]) => D<FichaAud>(api.post(`${B}/${id}/revisar`, { hallazgos })),
  cerrar: (id: string, conclusion: string, resultado?: string) =>
    D<FichaAud>(api.post(`${B}/${id}/cerrar`, { conclusion, resultado })),
  anular: (id: string, motivo: string) => D<FichaAud>(api.post(`${B}/${id}/anular`, { motivo })),
  crearHallazgo: (id: string, d: Datos) => D<HallazgoAud>(api.post(`${B}/${id}/hallazgos`, d)),
  hallazgos: (f: Datos = {}) => D<HallazgoAud[]>(api.get(`${B}/hallazgos`, { params: f })),
  editarHallazgo: (id: string, d: Datos) => D<HallazgoAud>(api.patch(`${B}/hallazgos/${id}`, d)),
  corregido: (id: string) => D<HallazgoAud>(api.post(`${B}/hallazgos/${id}/corregido`)),
  cerrarHallazgo: (id: string, comentario?: string) => D<HallazgoAud>(api.post(`${B}/hallazgos/${id}/cerrar`, { comentario })),
  destino: (id: string, d: Datos) => D<HallazgoAud>(api.post(`${B}/hallazgos/${id}/destino`, d)),
  crearAccion: (hallazgoId: string, d: Datos) => D<AccionAud>(api.post(`${B}/hallazgos/${hallazgoId}/acciones`, d)),
  acciones: (f: Datos = {}) => D<AccionAud[]>(api.get(`${B}/acciones`, { params: f })),
  editarAccion: (id: string, d: Datos) => D<AccionAud>(api.patch(`${B}/acciones/${id}`, d)),
  hecha: (id: string) => D<AccionAud>(api.post(`${B}/acciones/${id}/hecha`)),
  verificar: (id: string, eficaz: boolean, verificacion?: string) =>
    D<AccionAud>(api.post(`${B}/acciones/${id}/verificar`, { eficaz, verificacion })),
  subirImagen: (fichero: File) => {
    const fd = new FormData()
    fd.append('fichero', fichero)
    return D<{ document_id: string }>(api.post(`${B}/imagenes`, fd, MULTIPART))
  },
}

export type { Definicion, Evaluacion, Respuestas }
