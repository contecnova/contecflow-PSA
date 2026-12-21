/**
 * Asistente único del portal (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8): llamadas a `/portal/asistente`
 * (app/api/v1/endpoints/portal_asistente.py) y sus tipos. Los ids (sesión, mensaje, propuesta) solo viajan: en
 * pantalla van códigos (INC-…, KB-…, FR-…) y títulos.
 */
import { CLIENT_API } from './portalClientContext'

const B = '/portal/asistente'
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)

/** Resumen que «Hablar con una persona» deja al chat en vivo de Soporte (sesión del navegador), y el aviso para abrirlo. */
export const CLAVE_RESUMEN_PARA_PERSONA = 'portal_chat_en_vivo_resumen'
export const EVENTO_ABRIR_CHAT_EN_VIVO = 'portal:abrir-chat-en-vivo'

export type TipoDePropuesta = 'peticion' | 'catalogo' | 'contrasena'

export interface PropuestaDelAsistente { accion: string; tipo: TipoDePropuesta; titulo: string; caduca: string | null }

export interface CitaDelAsistente { n?: number; titulo?: string | null; fuente?: string | null; extracto?: string | null }

export interface RespuestaDelAsistente {
  sesion: string
  /** Id de la respuesta guardada: solo para valorarla. */
  mensaje: string
  idioma: string
  motor: 'ia' | 'reglas'
  /** Intención de soporte (`ticket_status`, `kb_answer`, `catalog_request`, `catalog_no_match`…) o `none`. */
  intencion: string
  aviso: 'ia_no_disponible' | null
  respuesta: string | null
  tickets: { numero: string; titulo: string; estado: string }[]
  ticket_pedido: string | null
  articulos: { numero: string | null; titulo: string | null; resumen: string | null }[]
  /** Tarjetas de datos de la cuenta por herramienta (`cuenta_incidencias`, `cuenta_proyectos`…). */
  datos: Record<string, Record<string, unknown>>
  herramientas: string[]
  citas: CitaDelAsistente[]
  fuentes: { numero: string; titulo: string }[]
  propuesta: PropuestaDelAsistente | null
}

export interface MensajeDelHistorial { id: string; role: 'user' | 'assistant'; content: string; created_at: string | null }

export interface PropuestaConfirmada { tipo: TipoDePropuesta; codigo: string | null; pendiente_de_aprobacion: boolean }

export const portalAsistenteApi = {
  preguntar: (mensaje: string, sesion: string | null, idioma: string) =>
    D<RespuestaDelAsistente>(CLIENT_API.post(B, { mensaje, sesion: sesion || undefined, idioma })),
  confirmar: (accion: string) => D<PropuestaConfirmada>(CLIENT_API.post(`${B}/acciones/${encodeURIComponent(accion)}/confirmar`)),
  cancelar: (accion: string) => D<{ estado: string }>(CLIENT_API.post(`${B}/acciones/${encodeURIComponent(accion)}/cancelar`)),
  historial: (sesion: string) => D<MensajeDelHistorial[]>(CLIENT_API.get(`${B}/historial`, { params: { sesion } })),
  valorar: (mensaje: string, util: boolean) => D<{ util: boolean }>(CLIENT_API.post(`${B}/mensajes/${encodeURIComponent(mensaje)}/valoracion`, { util })),
}
