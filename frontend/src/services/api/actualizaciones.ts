/**
 * services/api/actualizaciones.ts — actualizaciones de la plataforma (PENDIENTE 53, docs/DESPLIEGUE.md
 * «Actualizaciones desde Configuración»). Solo el superadministrador de plataforma (`plataforma.actualizaciones`).
 * Todo en `/plataforma/actualizaciones`; las solicitudes se nombran por su código (ACT-0001), nunca por id.
 */
import api from './_core'

export type EstadoDeSolicitud = 'propuesta' | 'aprobada' | 'en_curso' | 'completada' | 'revertida' | 'fallida'
  | 'fallida_sin_revertir' | 'rechazada'

export interface PasoDeActualizacion { n: number; paso: string; estado: 'inicio' | 'ok' | 'fallo'; detalle?: string; fecha?: string }

export interface SolicitudDeActualizacion {
  codigo: string; desde: string; hasta: string; motivo: string; referencia_cab: string | null
  estado: EstadoDeSolicitud; propuesta_por_nombre: string; propuesta_el: string
  aprobada_por_nombre: string | null; aprobada_el: string | null; comentario: string | null
  rechazada_por_nombre?: string | null; pasos: PasoDeActualizacion[]
  resultado: { estado: string; paso?: string; motivo?: string; fecha?: string } | null
}

export interface VersionPublicada { version: string; fecha: string; notas: string; permitida: boolean; instalada: boolean }

export interface PlanDeActualizacion {
  instalada: string; ultima: string | null; permitidas: string[]; recomendada: string | null
  hay_nueva: boolean; fuera_de_n1: boolean; mayores_intermedias: number[]; pasos_hasta_la_ultima: number
}

export interface AvisoDeActualizaciones {
  clave: 'sin_firmantes' | 'sin_segundo_aprobador' | 'sin_ejecutor'
  ultimo?: string | null
}

export interface EstadoDeActualizaciones {
  instalada: string; historial: { desde: string; hasta: string; codigo: string; fecha: string }[]
  plan: PlanDeActualizacion | null; publicadas: VersionPublicada[]; consultado_el: string | null
  error_origen: string | null; solicitudes: SolicitudDeActualizacion[]
  ejecutor: 'anfitrion' | 'proceso'; modo: 'docker' | 'local'; origen: 'github' | 'carpeta'; exigir_cab: boolean
  /** PENDIENTE 160: el origen respondió sin ninguna versión (no es «al día»: no hay con qué comparar). */
  sin_publicadas?: boolean
  /** PENDIENTE 160: lo que impediría completar una actualización. */
  avisos?: AvisoDeActualizaciones[]
}

export interface AvisoDeActualizacion { instalada: string; hay_nueva: boolean; obligatoria: boolean; ultima: string | null; recomendada: string | null }

const BASE = '/plataforma/actualizaciones'

export const actualizacionesApi = {
  estado: (refrescar = false) =>
    api.get<EstadoDeActualizaciones>(BASE, { params: refrescar ? { refrescar: true } : undefined }).then(r => r.data),
  aviso: () => api.get<AvisoDeActualizacion>(`${BASE}/aviso`).then(r => r.data),
  proponer: (version: string, motivo: string, referencia_cab?: string | null) =>
    api.post<SolicitudDeActualizacion>(`${BASE}/solicitudes`, { version, motivo, referencia_cab: referencia_cab || null }).then(r => r.data),
  aprobar: (codigo: string, comentario?: string | null) =>
    api.post<SolicitudDeActualizacion>(`${BASE}/solicitudes/${encodeURIComponent(codigo)}/aprobar`, { comentario: comentario || null }).then(r => r.data),
  rechazar: (codigo: string, motivo: string) =>
    api.post<SolicitudDeActualizacion>(`${BASE}/solicitudes/${encodeURIComponent(codigo)}/rechazar`, { motivo }).then(r => r.data),
}
