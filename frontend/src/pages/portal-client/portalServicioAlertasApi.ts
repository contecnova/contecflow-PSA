/**
 * Portal de servicio (PENDIENTE 76, bloques 5-7; docs/portal/PORTAL_SERVICIO.md): llamadas del portal a
 * `/portal/servicio/*` (app/api/v1/endpoints/portal_servicio.py) de alertas, mi formación, documentación viva y
 * reuniones, y sus tipos. Las fichas van por código (ALR-, CUR-, CER-); las claves internas (documento, reunión,
 * tarea del acta, persona del equipo, reserva) solo viajan en la URL o el cuerpo y nunca se pintan.
 */
import { CLIENT_API } from './portalClientContext'

const B = '/portal/servicio'
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const c = encodeURIComponent

export const CLAVES_PSA = {
  alertas: ['portal-servicio', 'alertas'] as const,
  banner: ['portal-servicio', 'alertas', 'banner'] as const,
  formacion: ['portal-servicio', 'formacion'] as const,
  curso: (codigo: string) => ['portal-servicio', 'formacion', 'curso', codigo] as const,
  equipo: ['portal-servicio', 'formacion', 'equipo'] as const,
  documentacion: ['portal-servicio', 'documentacion'] as const,
  documento: (clave: string) => ['portal-servicio', 'documentacion', 'doc', clave] as const,
  buscar: (q: string) => ['portal-servicio', 'documentacion', 'buscar', q] as const,
  agenda: ['portal-servicio', 'agenda'] as const,
  huecos: ['portal-servicio', 'agenda', 'huecos'] as const,
}

// ── Alertas ─────────────────────────────────────────────────────────────────────────────────────────────────────────
export type Gravedad = 'info' | 'aviso' | 'critica'
export interface EnlaceDeAlerta { texto: string; url: string }
export interface Alerta {
  codigo: string; tipo: string; gravedad: Gravedad; titulo: string; cuerpo: string | null; pasos: string | null
  traducida: boolean; enlaces: EnlaceDeAlerta[]; fuente: string | null; fuente_ref: string | null; fuente_url: string | null
  publicada: string | null; vigente_hasta: string | null; pide_medida: boolean; leida: string | null; aplicada: string | null
  estado: string; curso: { codigo: string; titulo: string } | null
}
export interface MisAlertas { vigentes: Alerta[]; historial: Alerta[]; sin_leer: number }
export interface AlertaDelBanner { codigo: string; titulo: string }
export interface AcuseIn { accion: 'leida' | 'aplicada'; nota?: string | null }

// ── Formación ───────────────────────────────────────────────────────────────────────────────────────────────────────
export type TipoDeContenido = 'curso' | 'documento' | 'presentacion' | 'video' | 'enlace' | 'cuestionario' | 'ruta'
export interface Curso {
  codigo: string; titulo: string; descripcion: string | null; tipo: TipoDeContenido; idioma: string | null; nivel: string | null
  duracion_h: number | null; etiquetas: string[]; version: string | number | null; obligatoria: boolean; plazo: string | null
  vencida: boolean; estado: string; avance_pct: number; nota: number | null; intentos: number; completado: string | null
  con_certificado: boolean; con_cuestionario: boolean; en_ruta: string | null
}
export interface Posicion { pagina?: number; segundo?: number; diapositiva?: number }
export interface CursoAbierto extends Curso {
  posicion: Posicion; enlace: string | null; url: string | null; mime: string | null; fichero: string | null
  preguntas: { texto: string; opciones: string[] }[]; pasos?: Curso[]
}
export interface Certificado { codigo: string; nombre: string; obtenido: string | null; caduca: string | null; caducado: boolean; con_pdf: boolean }
export interface MiFormacion {
  obligatorias: Curso[]; recomendadas: Curso[]; certificados: Certificado[]
  resumen: { total: number; completadas: number; pct: number | null; vencidas: number }; responsable: boolean
}
export interface ResultadoDeCuestionario {
  nota: number; aprobado: boolean; minimo: number; aciertos: number; preguntas: number; intentos: number; completado: string | null
}
export interface CursoDePersona { codigo: string; titulo: string; obligatoria: boolean; plazo: string | null; vencida: boolean; estado: string; avance_pct: number; nota: number | null; completado: string | null }
export interface PersonaDelEquipo { nombre: string; correo: string; asignadas: number; completadas: number; vencidas: number; pct: number | null; cursos: CursoDePersona[] }
export interface FormacionDelEquipo {
  personas: PersonaDelEquipo[]
  resumen: { personas: number; asignadas: number; completadas: number; vencidas: number; pct: number | null }
}

// ── Documentación viva ──────────────────────────────────────────────────────────────────────────────────────────────
export interface DocumentoVivo {
  clave: string; titulo: string; descripcion: string | null; categoria: string; fichero: string | null; enlace: string | null
  fecha: string | null; versiones: number; comentarios: number
}
export interface ComentarioDeDocumento { clave: string; texto: string; fecha: string | null; autor: string | null; del_equipo: boolean; mio: boolean }
export interface DetalleDeDocumento extends Omit<DocumentoVivo, 'versiones' | 'comentarios'> {
  url: string | null
  versiones: { numero: number; fecha: string | null; fichero: string | null; nota: string | null }[]
  comentarios: ComentarioDeDocumento[]
}
export interface CitaDeDocumentacion {
  n: number; fuente: string; fuente_id: string | null; titulo: string | null; pagina: number | null; parrafo: number | null
  hoja: string | null; segundo: number | null; segundo_fin: number | null; extracto: string | null; extracto_retenido: boolean
}
export interface BusquedaDeDocumentacion { resultados: CitaDeDocumentacion[]; modo: string | null }

// ── Reuniones ───────────────────────────────────────────────────────────────────────────────────────────────────────
export interface TareaDelActa { clave: string; texto: string; responsable: string | null; fecha: string | null; hecha: boolean; pedida: boolean }
export interface Reunion {
  clave: string; titulo: string; fecha: string | null; fin: string | null; plataforma: string | null; enlace: string | null
  resumen: string | null; decisiones: string[]; tareas: TareaDelActa[]; con_acta: boolean
}
export interface Reserva { clave: string; motivo: string; inicio: string | null; fin: string | null; estado: string; con: string | null; nota: string | null; con_reunion: boolean }
export interface Agenda { proximas: Reunion[]; pasadas: Reunion[]; reservas: Reserva[] }
export interface PersonaConHuecos { clave: string; nombre: string; cargo: string | null; huecos: string[]; minutos: number }

export const portalServicioAlertasApi = {
  alertas: () => D<MisAlertas>(CLIENT_API.get(`${B}/alertas`)),
  banner: () => D<AlertaDelBanner[]>(CLIENT_API.get(`${B}/alertas/banner`)),
  acuse: (codigo: string, d: AcuseIn) => D<{ codigo: string; leida: string | null; aplicada: string | null }>(CLIENT_API.post(`${B}/alertas/${c(codigo)}/acuse`, d)),

  formacion: () => D<MiFormacion>(CLIENT_API.get(`${B}/formacion`)),
  abrir: (codigo: string) => D<CursoAbierto>(CLIENT_API.get(`${B}/formacion/${c(codigo)}`)),
  avance: (codigo: string, avance_pct: number, posicion?: Posicion | null) => D<Curso>(CLIENT_API.post(`${B}/formacion/${c(codigo)}/avance`, { avance_pct, posicion: posicion ?? null })),
  responder: (codigo: string, respuestas: number[]) => D<ResultadoDeCuestionario>(CLIENT_API.post(`${B}/formacion/${c(codigo)}/cuestionario`, { respuestas })),
  pdfDeCertificado: (codigo: string) => CLIENT_API.get(`${B}/formacion/certificados/${c(codigo)}/pdf`, { responseType: 'blob' }).then(r => r.data as Blob),
  equipo: () => D<FormacionDelEquipo>(CLIENT_API.get(`${B}/formacion/equipo`)),

  documentacion: () => D<DocumentoVivo[]>(CLIENT_API.get(`${B}/documentacion`)),
  documento: (clave: string) => D<DetalleDeDocumento>(CLIENT_API.get(`${B}/documentacion/${c(clave)}`)),
  comentar: (clave: string, texto: string) => D<DetalleDeDocumento>(CLIENT_API.post(`${B}/documentacion/${c(clave)}/comentarios`, { texto })),
  buscar: (q: string) => D<BusquedaDeDocumentacion>(CLIENT_API.get(`${B}/documentacion/buscar`, { params: { q } })),

  agenda: () => D<Agenda>(CLIENT_API.get(`${B}/agenda`)),
  huecos: () => D<PersonaConHuecos[]>(CLIENT_API.get(`${B}/agenda/huecos`)),
  reservar: (d: { con: string; inicio: string; motivo: string }) => D<Reserva>(CLIENT_API.post(`${B}/agenda/reservas`, d)),
  cancelarReserva: (clave: string) => D<Reserva>(CLIENT_API.post(`${B}/agenda/reservas/${c(clave)}/cancelar`)),
  aPeticion: (reunion: string, accion: string) => D<{ codigo: string }>(CLIENT_API.post(`${B}/agenda/acciones`, { reunion, accion })),
}
