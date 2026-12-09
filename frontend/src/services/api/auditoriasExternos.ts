/**
 * services/api/auditoriasExternos.ts — Auditorías F5 (docs/AUDITORIAS.md §14): externos que ejecutan y
 * autoevaluaciones por los portales.
 *
 * - `extApi` (con sesión, `/auditorias/...`): accesos por enlace del auditor externo (`auditorias.administrar`),
 *   autoevaluaciones asignadas a proveedores y clientes (`auditorias.gestionar`), evaluación de riesgo del proveedor
 *   (D-19) y configuración de externos.
 * - `canalDeEnlace(token)` (sin sesión, `/auditorias/externo/{token}/...`), `canalDelProveedor` (`/supplier-portal/
 *   autoevaluaciones`, sesión del operador) y `canalDelCliente` (`/portal/autoevaluaciones`, sesión del portal):
 *   las MISMAS operaciones de ejecución (`CanalExterno`), así la pantalla del ejecutor externo es una sola.
 */
import type { AxiosInstance } from 'axios'
import api from './_core'
import { apiPublica } from './clienteBase'
import type { ResumenAud, Textos } from './auditorias'
import type { Definicion, Evaluacion, OpcionesDeEvaluacion, Respuestas } from '../../lib/formularios/evaluar'

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
/** Los clientes sin el interceptor de `_core` reciben `{ data, meta }`: se desenvuelve aquí. */
const S = <T,>(p: Promise<{ data: unknown }>) => p.then(r => {
  const d = r.data as { data?: unknown } | undefined
  return ((d && typeof d === 'object' && 'data' in d) ? d.data : d) as T
})
const B = '/auditorias'
const MULTIPART = { headers: { 'Content-Type': 'multipart/form-data' } }

export interface AccesoExterno {
  id: string; auditor_id: string | null; auditor: string | null; auditoria_id: string | null; auditoria: string | null
  plan_id: string | null; plan: string | null; modo: 'lectura' | 'ejecucion'; desde: string | null; hasta: string | null
  revocado_en: string | null; revocado_por: string | null; creado_por: string | null; ultimo_uso_en: string | null
  usos: number; vigente: boolean; exige_codigo: boolean; idioma: string | null; bloqueado_hasta: string | null
  token?: string; url?: string
}
export interface RegistroDeAcceso { recurso: string; detalle: string | null; ip: string | null; en: string | null }
export interface ConfigExternos {
  externos_codigo: boolean; externos_max_dias: number; externos_intentos_max: number
  /** PENDIENTE 37: auditoría in situ sola si la autoevaluación llega en rojo, a N días. */
  in_situ_si_rojo: boolean; in_situ_dias: number
}
export interface AsignadaFuera extends ResumenAud {
  ejecutor_externo: 'auditor' | 'proveedor' | 'cliente'; externo_objeto_id: string | null; destino: string | null
}
export interface Destino { id: string; nombre: string; contactos: number }
export interface PropuestaDeRiesgo {
  proveedor: { id: string; nombre: string; nivel_actual: string | null }
  criterios: Record<string, number>; detalle: Record<string, { preguntas: string[]; cumplimiento: number }>
  score: number | null; nivel: string | null; evaluaciones: Datos[]; estado: string; se_puede: boolean
}

/** Lo que ve quien ejecuta desde fuera (nada interno). */
export interface ResumenExterno {
  id: string; codigo: string; titulo: string | null; tipo_nombres: Textos; estado: string
  fecha_prevista: string | null; ventana_hasta: string | null; enviada_en: string | null; idioma: string
  permisos?: PermisosExternos
}
export interface PermisosExternos { empezar: boolean; responder: boolean; enviar: boolean }
export interface FichaExterna extends ResumenExterno {
  definicion: Definicion; idiomas: string[]; respuestas: Respuestas
  evidencias: { id: string; tipo: string; pregunta: string | null }[]; firma_auditor: boolean
  evaluacion: Evaluacion; ubicacion_permitida: boolean; opciones?: OpcionesDeEvaluacion
  politica: {
    fotos_max: number; foto_max_kb: number; firma_exigida: boolean
    /** PENDIENTE 37: vídeo comprimido en el dispositivo y copia local cifrada sin conexión. */
    video_max_kb?: number; dias_copia_local?: number; borrar_local_al_salir?: boolean
  }
  permisos: PermisosExternos
  /** PENDIENTE 37: nombre (huella) de la copia local de esta persona de fuera en esta empresa. */
  almacen?: string
  /** PENDIENTE 37: ámbito mínimo con la huella de su QR (comprobar el sitio sin conocer el código). */
  ambito?: { codigo: string | null; nombre: string; ruta: string[]; qr_huella: string | null } | null
}
export interface InicioDeEnlace {
  auditor: string | null; hasta: string | null; modo: string; idioma: string | null; requiere_codigo: boolean
  correo?: string | null; auditorias?: ResumenExterno[]
}

export const CLAVES_EXT = {
  todo: ['aud', 'externos'] as const,
  accesos: (f: Datos = {}) => ['aud', 'externos', 'accesos', f] as const,
  registro: (id: string) => ['aud', 'externos', 'registro', id] as const,
  asignadas: (destino?: string) => ['aud', 'externos', 'asignadas', destino ?? ''] as const,
  destinos: (destino: string) => ['aud', 'externos', 'destinos', destino] as const,
  config: ['aud', 'externos', 'config'] as const,
  riesgo: (id: string) => ['aud', 'externos', 'riesgo', id] as const,
}

export const extApi = {
  accesos: (f: Datos = {}) => D<AccesoExterno[]>(api.get(`${B}/accesos`, { params: f })),
  conceder: (d: Datos) => D<AccesoExterno>(api.post(`${B}/accesos`, d)),
  revocar: (id: string) => D<AccesoExterno>(api.post(`${B}/accesos/${id}/revocar`)),
  registro: (id: string) => D<RegistroDeAcceso[]>(api.get(`${B}/accesos/${id}/registro`)),
  config: () => D<ConfigExternos>(api.get(`${B}/configuracion/externos`)),
  guardarConfig: (d: Partial<ConfigExternos>) => D<ConfigExternos>(api.patch(`${B}/configuracion/externos`, d)),
  asignadas: (destino?: string) => D<AsignadaFuera[]>(api.get(`${B}/autoevaluaciones`, { params: { destino } })),
  destinos: (destino: string) => D<Destino[]>(api.get(`${B}/autoevaluaciones/destinos`, { params: { destino } })),
  asignar: (d: Datos) => D<{ creadas: AsignadaFuera[]; sin_contactos: string[] }>(api.post(`${B}/autoevaluaciones`, d)),
  riesgo: (id: string) => D<PropuestaDeRiesgo>(api.get(`${B}/${id}/evaluacion-de-riesgo`)),
  crearRiesgo: (id: string, d: Datos = {}) => D<Datos>(api.post(`${B}/${id}/evaluacion-de-riesgo`, d)),
}

/** Las operaciones de ejecución de fuera: iguales para el enlace, el portal del proveedor y el de clientes. */
export interface CanalExterno {
  ficha: (id: string) => Promise<FichaExterna>
  empezar: (id: string, d?: Datos) => Promise<FichaExterna>
  responder: (id: string, respuestas: Datos[], sinConexion?: Datos) => Promise<{ evaluacion: Evaluacion; guardadas: number }>
  subirEvidencia: (id: string, fichero: File, d: {
    tipo: string; pregunta?: string; tomada_en?: string; anotada?: boolean; sin_conexion?: Datos
  }) => Promise<Datos>
  borrarEvidencia: (id: string, evidenciaId: string) => Promise<Datos>
  verEvidencia: (id: string, evidenciaId: string) => Promise<Blob>
  /** F6: imagen del estándar de una pregunta de esa auditoría (fichero; la ruta de cada canal comprueba que la usa). */
  verImagen: (id: string, documentId: string) => Promise<Blob>
  firmar: (id: string, png: Blob, sinConexion?: Datos) => Promise<FichaExterna>
  enviar: (id: string, d?: Datos) => Promise<FichaExterna>
  /** PENDIENTE 37: lo hecho sin conexión que no se pudo aplicar, como copia (y sus ficheros). */
  depositar: (id: string, d: Datos) => Promise<{ id: string }>
  subirFicheroDeCopia: (id: string, copiaId: string, localId: string, fichero: File) => Promise<Datos>
}

function canal(cliente: AxiosInstance, base: string, cabeceras: () => Record<string, string>, envuelto: boolean): CanalExterno {
  const L = <T,>(p: Promise<{ data: unknown }>) => (envuelto ? S<T>(p) : D<T>(p))
  const h = () => ({ headers: cabeceras() })
  const hm = () => ({ headers: { ...MULTIPART.headers, ...cabeceras() } })
  return {
    ficha: id => L<FichaExterna>(cliente.get(`${base}/${id}`, h())),
    empezar: (id, d = {}) => L<FichaExterna>(cliente.post(`${base}/${id}/empezar`, d, h())),
    responder: (id, respuestas, sinConexion) => L(cliente.put(`${base}/${id}/respuestas`,
      { respuestas, ...(sinConexion ? { sin_conexion: sinConexion } : {}) }, h())),
    subirEvidencia: (id, fichero, d) => {
      const fd = new FormData()
      fd.append('fichero', fichero)
      fd.append('tipo', d.tipo)
      if (d.pregunta) fd.append('pregunta', d.pregunta)
      fd.append('tomada_en', d.tomada_en ?? new Date().toISOString())
      if (d.anotada) fd.append('anotada', 'true')
      if (d.sin_conexion) fd.append('sin_conexion', JSON.stringify(d.sin_conexion))
      return L<Datos>(cliente.post(`${base}/${id}/evidencias`, fd, hm()))
    },
    borrarEvidencia: (id, evidenciaId) => L<Datos>(cliente.delete(`${base}/${id}/evidencias/${evidenciaId}`, h())),
    verEvidencia: (id, evidenciaId) => cliente.get(`${base}/${id}/evidencias/${evidenciaId}`,
      { ...h(), responseType: 'blob' }).then(r => r.data as Blob),
    verImagen: (id, documentId) => cliente.get(`${base}/${id}/imagenes/${encodeURIComponent(documentId)}`,
      { ...h(), responseType: 'blob' }).then(r => r.data as Blob),
    firmar: (id, png, sinConexion) => {
      const fd = new FormData()
      fd.append('fichero', new File([png], 'firma.png', { type: 'image/png' }))
      if (sinConexion) fd.append('sin_conexion', JSON.stringify(sinConexion))
      return L<FichaExterna>(cliente.post(`${base}/${id}/firmas`, fd, hm()))
    },
    enviar: (id, d = {}) => L<FichaExterna>(cliente.post(`${base}/${id}/enviar`, d, h())),
    depositar: (id, d) => L<{ id: string }>(cliente.post(`${base}/${id}/sin-conexion/copias`, d, h())),
    subirFicheroDeCopia: (id, copiaId, localId, fichero) => {
      const fd = new FormData()
      fd.append('fichero', fichero)
      fd.append('local_id', localId)
      return L<Datos>(cliente.post(`${base}/${id}/sin-conexion/copias/${copiaId}/ficheros`, fd, hm()))
    },
  }
}

/** Sesión que abre el código por correo (solo en memoria de la pestaña: se pierde al cerrarla). */
let sesionExterna = ''
export const fijarSesionExterna = (s: string) => { sesionExterna = s }
const cabecerasDelEnlace = (): Record<string, string> => (sesionExterna ? { 'X-Sesion-Externa': sesionExterna } : {})

export const enlaceApi = (token: string) => {
  const base = `${B}/externo/${encodeURIComponent(token)}`
  return {
    inicio: () => S<InicioDeEnlace>(apiPublica.get(base, { headers: cabecerasDelEnlace() })),
    pedirCodigo: () => S<{ enviado: boolean; caduca_en: string; correo: string | null }>(apiPublica.post(`${base}/codigo`)),
    verificar: (codigo: string) => S<{ sesion: string; hasta: string }>(apiPublica.post(`${base}/codigo/verificar`, { codigo })),
    canal: canal(apiPublica, `${base}/auditorias`, cabecerasDelEnlace, true),
  }
}

export const canalDelProveedor: CanalExterno = canal(api, '/supplier-portal/autoevaluaciones', () => ({}), false)
export const listaDelProveedor = () => D<ResumenExterno[]>(api.get('/supplier-portal/autoevaluaciones'))

/** El portal de clientes usa su propio cliente HTTP (cookie de sesión del portal). */
export const canalDelCliente = (cliente: AxiosInstance): CanalExterno =>
  canal(cliente, '/portal/autoevaluaciones', () => ({}), true)
export const listaDelCliente = (cliente: AxiosInstance) =>
  S<ResumenExterno[]>(cliente.get('/portal/autoevaluaciones'))
