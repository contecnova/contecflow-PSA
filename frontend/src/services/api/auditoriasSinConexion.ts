/**
 * services/api/auditoriasSinConexion.ts — Auditorías F4 (docs/AUDITORIAS.md §13): trabajo sin conexión en el
 * móvil. API: `/auditorias/sin-conexion`, `/auditorias/{id}/sin-conexion`, `/auditorias/copias-sin-conexion` y
 * `/auditorias/configuracion/sin-conexion` (app/api/v1/endpoints/auditorias_sin_conexion.py). La subida de lo
 * hecho va por las rutas de siempre de F2 (`audApi`) con el bloque `sin_conexion` para el registro.
 */
import api from './_core'
import { API_BASE_URL } from './urls'
import type { Definicion, Respuestas } from '../../lib/formularios/evaluar'
import type { ResumenAud, TipoAud, Textos } from './auditorias'

export interface PoliticaLocal {
  dias_copia_local: number; dias_descarga: number; borrar_local_al_salir: boolean; fotos_max: number
  foto_max_kb: number; firma_exigida: boolean; ubicacion_permitida: boolean
  /** PENDIENTE 37: tope del vídeo, que se comprime en el dispositivo. */
  video_max_kb: number
}
export interface AmbitoMinimo {
  id: string; codigo: string | null; nombre: string; nivel: string; ruta: string[]
  /** PENDIENTE 37: huella del QR del ámbito (se compara lo leído sin conocer el código). */
  qr_huella: string | null
}
/** Lo que el dispositivo se lleva de una auditoría (definición congelada, ámbito mínimo, respuestas y límites). */
export interface PaqueteAud {
  version_paquete: number
  organization_id: string
  user_id: string
  descargado_en: string
  caduca_en: string
  sello: string
  auditoria: ResumenAud & { idioma: string; bloqueada_por: string | null; iniciada_en: string | null }
  version: { id: string; numero: number; huella: string | null; idiomas: string[] } | null
  plantilla: { id: string; clave: string; nombres: Textos } | null
  tipo_def: TipoAud | null
  definicion: Definicion
  opciones: { umbral_verde?: number; umbral_ambar?: number; nivel_lpa?: number }
  ambito: AmbitoMinimo | null
  respuestas: Respuestas
  evidencias: { id: string; tipo: string; pregunta: string | null }[]
  firma_auditor: boolean
  imagenes: string[]
  ubicacion_permitida: boolean
  politica: PoliticaLocal
}
export interface Descargables { auditorias: ResumenAud[]; politica: PoliticaLocal | null }
export interface EvidenciaDeCopia {
  local_id: string; tipo: string; pregunta: string | null; rol: string | null; tomada_en: string | null
  anotada: boolean; ubicacion: { lat: number; lon: number } | null; document_id: string | null; huella: string | null
}
export interface CopiaSinConexion {
  id: string; auditoria_id: string; codigo: string | null; estado_auditoria_ahora: string | null
  user_id: string | null; autor: string | null; dispositivo: string | null; motivo: string
  /** PENDIENTE 37: la dejó alguien de fuera (no se aplica desde dentro: solo se descarta). */
  de_fuera?: boolean
  estado_auditoria: string | null; bloqueada_por: string | null
  respuestas: { pregunta: string; valor: unknown; na: boolean; comentario: string | null; respondida_en: string | null }[]
  evidencias: EvidenciaDeCopia[]
  capturado_desde: string | null; capturado_hasta: string | null; recibida_en: string | null
  estado: 'pendiente' | 'aplicada' | 'descartada'; resuelta_por: string | null; resuelta_en: string | null
  resolucion: string | null
}

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/auditorias'
const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } }

export const CLAVES_AUD_SC = {
  todo: ['aud', 'sin_conexion'] as const,
  descargables: ['aud', 'sin_conexion', 'descargables'] as const,
  copias: (f: Datos) => ['aud', 'sin_conexion', 'copias', f] as const,
  configuracion: ['aud', 'sin_conexion', 'configuracion'] as const,
}

/** URL de un fichero de una copia sin conexión (la sesión va en la cookie). */
export const urlDeFicheroDeCopia = (copiaId: string, documentId: string) =>
  `${API_BASE_URL}${B}/copias-sin-conexion/${copiaId}/ficheros/${documentId}`

export const audScApi = {
  descargables: () => D<Descargables>(api.get(`${B}/sin-conexion`)),
  paquete: (id: string) => D<PaqueteAud>(api.get(`${B}/${id}/sin-conexion`)),
  /** Imagen del estándar como fichero (para guardarla cifrada en el dispositivo). */
  imagen: (documentId: string) => api.get(`${B}/imagenes/${documentId}`, { responseType: 'blob' }).then(r => r.data as Blob),
  copias: (f: Datos = {}) => D<CopiaSinConexion[]>(api.get(`${B}/copias-sin-conexion`, { params: f })),
  depositar: (auditoriaId: string, d: Datos) => D<CopiaSinConexion>(api.post(`${B}/${auditoriaId}/sin-conexion/copias`, d)),
  subirFicheroDeCopia: (copiaId: string, localId: string, fichero: File) => {
    const fd = new FormData()
    fd.append('fichero', fichero)
    fd.append('local_id', localId)
    return D<CopiaSinConexion>(api.post(`${B}/copias-sin-conexion/${copiaId}/ficheros`, fd, MULTIPART))
  },
  aplicar: (copiaId: string) => D<{ copia: CopiaSinConexion }>(api.post(`${B}/copias-sin-conexion/${copiaId}/aplicar`)),
  descartar: (copiaId: string, motivo: string) =>
    D<CopiaSinConexion>(api.post(`${B}/copias-sin-conexion/${copiaId}/descartar`, { motivo })),
  configuracion: () => D<PoliticaLocal>(api.get(`${B}/configuracion/sin-conexion`)),
  guardarConfiguracion: (d: Datos) => D<PoliticaLocal>(api.patch(`${B}/configuracion/sin-conexion`, d)),
}

const json = (v: unknown) => (v === undefined || v === null ? undefined : JSON.stringify(v))

/**
 * Cliente que usa la sincronización (`lib/auditorias/sincronizar.ts`): las rutas de siempre de F2 con el bloque
 * `sin_conexion` y, en conflicto, el depósito de la copia.
 */
export const clienteDeSincronizacion = {
  empezar: (id: string, d: Datos) => api.post(`${B}/${id}/empezar`, d),
  subirEvidencia: (id: string, fichero: File, d: Datos) => {
    const fd = new FormData()
    fd.append('fichero', fichero)
    fd.append('tipo', String(d.tipo ?? 'foto'))
    if (d.pregunta) fd.append('pregunta', String(d.pregunta))
    if (d.tomada_en) fd.append('tomada_en', String(d.tomada_en))
    if (d.anotada) fd.append('anotada', 'true')
    const ubicacion = json(d.ubicacion)
    if (ubicacion) fd.append('ubicacion', ubicacion)
    const sc = json(d.sin_conexion)
    if (sc) fd.append('sin_conexion', sc)
    return D<{ id: string }>(api.post(`${B}/${id}/evidencias`, fd, MULTIPART))
  },
  responder: (id: string, respuestas: Datos[], sinConexion: Datos) =>
    api.put(`${B}/${id}/respuestas`, { respuestas, sin_conexion: sinConexion }),
  firmar: (id: string, png: Blob, sinConexion: Datos) => {
    const fd = new FormData()
    fd.append('fichero', new File([png], 'firma-auditor.png', { type: 'image/png' }))
    fd.append('rol', 'auditor')
    fd.append('sin_conexion', JSON.stringify(sinConexion))
    return api.post(`${B}/${id}/firmas`, fd, MULTIPART)
  },
  enviar: (id: string, d: Datos) => api.post(`${B}/${id}/enviar`, d),
  depositar: (id: string, d: Datos) => audScApi.depositar(id, d),
  subirFicheroDeCopia: (copiaId: string, localId: string, fichero: File) => audScApi.subirFicheroDeCopia(copiaId, localId, fichero),
}
