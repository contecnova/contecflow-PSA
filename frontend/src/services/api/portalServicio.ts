/**
 * services/api/portalServicio.ts — portal de servicio, lado del equipo (PENDIENTE 76, bloques 5-7;
 * docs/portal/PORTAL_SERVICIO.md). API: app/api/v1/endpoints/portal_servicio_equipo.py.
 *
 * - `/portal-alertas` (`portal.alertas.gestionar`; aprobar con `portal.alertas.aprobar`, SoD en el servidor).
 * - `/formacion-portal` (`formacion.gestionar`): catálogo con aprobación, asignaciones, reglas e informe por cliente.
 * - `/portal-autoservicio` (`clientes.gestionar`): peticiones, reservas, comentarios de la documentación y modo demo.
 *
 * Las fichas van por su código (ALR-, CUR-, PET-); las claves internas (cliente, persona, reserva, documento,
 * asignación, regla) solo viajan como valor de un select o en la URL y nunca se pintan. El interceptor de `_core`
 * desenvuelve `{ data, meta }`: `r.data` es el contenido.
 */
import api from './_core'

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const c = encodeURIComponent
const A = '/portal-alertas'
const F = '/formacion-portal'
const S = '/portal-autoservicio'

export const CLAVES_PS = {
  alertas: ['portal-servicio-equipo', 'alertas'] as const,
  alerta: (codigo: string) => ['portal-servicio-equipo', 'alertas', 'ficha', codigo] as const,
  seguimiento: (codigo: string) => ['portal-servicio-equipo', 'alertas', 'seguimiento', codigo] as const,
  opciones: ['portal-servicio-equipo', 'opciones'] as const,
  formacion: ['portal-servicio-equipo', 'formacion'] as const,
  curso: (codigo: string) => ['portal-servicio-equipo', 'formacion', 'curso', codigo] as const,
  autoservicio: ['portal-servicio-equipo', 'autoservicio'] as const,
}

// ── Catálogos (tuplas de app/models/portal_*.py y training.py) ─────────────────────────────────────────────────────
export const TIPOS_DE_ALERTA = ['amenaza', 'vulnerabilidad', 'phishing', 'mantenimiento', 'novedad', 'buenas_practicas'] as const
export const GRAVEDADES = ['info', 'aviso', 'critica'] as const
export const ESTADOS_DE_ALERTA = ['borrador', 'revision', 'aprobada', 'publicada', 'caducada', 'retirada'] as const
export const MODOS_DE_DESTINO = ['todos', 'clientes', 'afectados', 'rol', 'personas'] as const
export const IDIOMAS_DEL_PORTAL = ['es', 'en', 'fr', 'de', 'pt', 'it', 'pl', 'zh'] as const
export const TIPOS_DE_CONTENIDO = ['curso', 'documento', 'presentacion', 'video', 'enlace', 'cuestionario', 'ruta'] as const
export const ESTADOS_DE_CURSO = ['borrador', 'aprobado', 'publicado', 'retirado'] as const
export const NIVELES_DE_CURSO = ['basico', 'intermedio', 'avanzado'] as const
export const NIVELES_DE_ASIGNACION = ['todos', 'cliente', 'rol', 'persona'] as const
export const EVENTOS_DE_REGLA = ['alta_usuario', 'alerta', 'despliegue'] as const
export const ESTADOS_DE_PETICION = ['pendiente', 'en_curso', 'hecha', 'rechazada', 'cancelada', 'pendiente_cliente'] as const
export const RESOLUCIONES = ['en_curso', 'hecha', 'rechazada'] as const

export type ModoDestino = typeof MODOS_DE_DESTINO[number]
export type NivelAsignacion = typeof NIVELES_DE_ASIGNACION[number]
export type EventoRegla = typeof EVENTOS_DE_REGLA[number]
export type Resolucion = typeof RESOLUCIONES[number]

/** Referencia a un cliente: siempre código y nombre (nunca la clave). */
export interface RefCliente { codigo: string; nombre: string }
export interface RefPersona { nombre: string | null; correo: string | null }
export interface RefCurso { codigo: string; titulo: string }

// ── Alertas ─────────────────────────────────────────────────────────────────────────────────────────────────────────
export interface Destino {
  modo: ModoDestino; clientes?: string[]; productos?: string[]; despliegues?: boolean; papeles?: string[]; personas?: string[]
}
export interface EnlaceDeAlerta { texto: string; url: string }
export interface AlertaFila {
  codigo: string; tipo: string; gravedad: string; idioma: string; titulo: string; estado: string
  fuente: string | null; fuente_ref: string | null; automatica: boolean; pide_medida: boolean
  vigente_desde: string | null; vigente_hasta: string | null; creada: string | null; publicada: string | null
  destinatarios: number; leidas: number; aplicadas: number; pct_leidas: number | null; pct_aplicadas: number | null
  en_bandeja: boolean; puede_decidir?: boolean
}
export interface Traduccion { titulo: string; cuerpo: string; pasos: string }
export interface PasoDelCircuito { paso: string; quien: string | null; cuando: string | null }
export interface DestinoLegible {
  modo: ModoDestino; despliegues: boolean; papeles: string[]; clientes: RefCliente[]; productos: string[]
  personas: RefPersona[]
}
export interface AlertaFicha extends AlertaFila {
  cuerpo: string | null; pasos: string | null; enlaces: EnlaceDeAlerta[]; fuente_url: string | null
  traducciones: Record<string, Traduccion>; idiomas_traducidos: string[]; destino: Destino
  destino_legible: DestinoLegible; propuesta: Destino | null; curso: RefCurso | null
  nota_aprobacion: string | null; motivo_retirada: string | null; circuito: PasoDelCircuito[]; puede_decidir: boolean
  traducidas_ahora?: number
}
export interface AlertaIn {
  tipo?: string; gravedad?: string; idioma?: string; titulo?: string; cuerpo?: string | null; pasos?: string | null
  enlaces?: EnlaceDeAlerta[]; vigente_desde?: string | null; vigente_hasta?: string | null; pide_medida?: boolean
  destino?: Destino; curso?: string | null
}
export interface SeguimientoCliente {
  cliente: RefCliente | null; destinatarios: number; leidas: number; aplicadas: number; clave: string
  pct_leidas: number | null; pct_aplicadas: number | null
}
export interface SeguimientoPersona {
  nombre: string | null; correo: string | null; cliente: RefCliente | null; avisada: string | null
  leida: string | null; aplicada: string | null; nota: string | null; reenvios: number
}
export interface Seguimiento { codigo: string; pide_medida: boolean; clientes: SeguimientoCliente[]; personas: SeguimientoPersona[] }
/** Opción de destino: `valor` solo viaja (value del select); se pinta código · nombre o nombre · correo. */
export interface OpcionCliente { valor: string; codigo: string; nombre: string }
export interface OpcionProducto { valor: string; nombre: string }
export interface OpcionPersona { valor: string; nombre: string | null; correo: string | null }
export interface OpcionesDeDestino {
  clientes: OpcionCliente[]; productos: OpcionProducto[]; papeles: string[]; personas: OpcionPersona[]
}

export const alertasApi = {
  listar: (f: { estado?: string; tipo?: string } = {}) =>
    D<AlertaFila[]>(api.get(A, { params: { estado: f.estado || undefined, tipo: f.tipo || undefined } })),
  pendientes: () => D<AlertaFila[]>(api.get(`${A}/pendientes`)),
  opciones: () => D<OpcionesDeDestino>(api.get(`${A}/opciones`)),
  crear: (datos: AlertaIn) => D<AlertaFicha>(api.post(A, datos)),
  ver: (codigo: string) => D<AlertaFicha>(api.get(`${A}/${c(codigo)}`)),
  editar: (codigo: string, datos: AlertaIn) => D<AlertaFicha>(api.patch(`${A}/${c(codigo)}`, datos)),
  traducir: (codigo: string) => D<AlertaFicha>(api.post(`${A}/${c(codigo)}/traducir`)),
  guardarTraduccion: (codigo: string, idioma: string, t: Traduccion) =>
    D<AlertaFicha>(api.put(`${A}/${c(codigo)}/traducciones`, { idioma, ...t })),
  enviar: (codigo: string) => D<AlertaFicha>(api.post(`${A}/${c(codigo)}/enviar`)),
  decidir: (codigo: string, aprobar: boolean, nota: string | null) =>
    D<AlertaFicha>(api.post(`${A}/${c(codigo)}/decision`, { aprobar, nota })),
  publicar: (codigo: string) => D<AlertaFicha>(api.post(`${A}/${c(codigo)}/publicar`)),
  retirar: (codigo: string, motivo: string | null) => D<AlertaFicha>(api.post(`${A}/${c(codigo)}/retirar`, { motivo })),
  reenviar: (codigo: string, clientId?: string | null) =>
    D<{ codigo: string; reenviados: number }>(api.post(`${A}/${c(codigo)}/reenviar`, { client_id: clientId ?? null })),
  seguimiento: (codigo: string) => D<Seguimiento>(api.get(`${A}/${c(codigo)}/seguimiento`)),
}

// ── Formación ───────────────────────────────────────────────────────────────────────────────────────────────────────
export interface Pregunta { texto: string; opciones: string[]; correcta: number }
export interface Cuestionario { preguntas: Pregunta[] }
export interface CursoFila {
  codigo: string; titulo: string; descripcion: string | null; tipo: string; idioma: string | null; nivel: string | null
  etiquetas: string[]; version: number; duracion_h: number | null; caduca_el: string | null; estado: string
  categoria: string | null; enlace: string | null; con_fichero: boolean; fichero: string | null
  con_cuestionario: boolean; preguntas: number; ruta: string[]; con_certificado: boolean; validez_meses: number | null
  asignados: number; completados: number; publicado: string | null; creado: string | null
}
export interface CursoFicha extends CursoFila {
  cuestionario: Cuestionario | null; url_contenido: string | null; puede_aprobar: boolean
}
export interface CursoIn {
  titulo?: string; descripcion?: string | null; categoria?: string | null; duracion_h?: number | null
  enlace?: string | null; proveedor?: string | null; tipo?: string; idioma?: string | null; nivel?: string | null
  etiquetas?: string[]; caduca_el?: string | null; cuestionario?: Cuestionario | null; ruta?: string[]
  con_certificado?: boolean; validez_meses?: number | null
}
export interface Asignacion {
  clave: string; curso: RefCurso | null; nivel: NivelAsignacion; cliente: RefCliente | null; papel: string | null
  persona: RefPersona | null; obligatoria: boolean; plazo_dias: number | null; plazo: string | null
  origen: string; activa: boolean; creada: string | null
}
export interface AsignacionIn {
  curso: string; nivel: NivelAsignacion; client_id?: string | null; papel?: string | null; client_user_id?: string | null
  obligatoria: boolean; plazo_dias?: number | null; plazo?: string | null
}
export interface Regla {
  clave: string; evento: EventoRegla; tipo_alerta: string | null; obligatoria: boolean; plazo_dias: number | null
  activa: boolean; curso: RefCurso | null
}
export interface ReglaIn { evento: EventoRegla; curso: string; tipo_alerta?: string | null; obligatoria: boolean; plazo_dias?: number | null }
export interface Certificados { emitidos: number; caducados: number; vigentes: number }
export interface Adopcion { usuarios: number; activos: number; dias: number; pct: number | null }
export interface ResumenCliente {
  clave: string; cliente: RefCliente | null; asignadas: number; completadas: number; pct: number | null
  vencidas: number; nota_media: number | null; certificados: Certificados; adopcion: Adopcion
}
export interface InformeCurso {
  codigo: string; titulo: string; tipo: string; asignadas: number; completadas: number; pct: number | null
  nota_media: number | null; vencidas: number
}
export interface InformePersona {
  persona: string | null; correo: string | null; curso: string; titulo: string; obligatoria: boolean
  plazo: string | null; estado: string; avance_pct: number; nota: number | null; completado: string | null; vencida: boolean
}
export interface InformeCliente {
  cliente: RefCliente | null; cursos: InformeCurso[]; personas: InformePersona[]; certificados: Certificados
  adopcion: Adopcion
}

export const formacionApi = {
  opciones: () => D<Pick<OpcionesDeDestino, 'clientes' | 'papeles' | 'personas'>>(api.get(`${F}/opciones`)),
  cursos: (f: { estado?: string; tipo?: string } = {}) =>
    D<CursoFila[]>(api.get(`${F}/cursos`, { params: { estado: f.estado || undefined, tipo: f.tipo || undefined } })),
  crear: (datos: CursoIn) => D<CursoFicha>(api.post(`${F}/cursos`, datos)),
  ver: (codigo: string) => D<CursoFicha>(api.get(`${F}/cursos/${c(codigo)}`)),
  editar: (codigo: string, datos: CursoIn) => D<CursoFicha>(api.patch(`${F}/cursos/${c(codigo)}`, datos)),
  subir: (codigo: string, fichero: File) => {
    const fd = new FormData()
    fd.append('fichero', fichero)
    return D<CursoFicha>(api.post(`${F}/cursos/${c(codigo)}/contenido`, fd, { headers: { 'Content-Type': 'multipart/form-data' } }))
  },
  aprobar: (codigo: string) => D<CursoFicha>(api.post(`${F}/cursos/${c(codigo)}/aprobar`)),
  publicar: (codigo: string) => D<CursoFicha>(api.post(`${F}/cursos/${c(codigo)}/publicar`)),
  nuevaVersion: (codigo: string) => D<CursoFicha>(api.post(`${F}/cursos/${c(codigo)}/version`)),
  retirar: (codigo: string) => D<CursoFicha>(api.post(`${F}/cursos/${c(codigo)}/retirar`)),
  asignaciones: (f: { curso?: string; client_id?: string } = {}) =>
    D<Asignacion[]>(api.get(`${F}/asignaciones`, { params: { curso: f.curso || undefined, client_id: f.client_id || undefined } })),
  asignar: (datos: AsignacionIn) => D<{ clave: string; inscripciones: number }>(api.post(`${F}/asignaciones`, datos)),
  cambiarPlazo: (clave: string, datos: { plazo_dias: number | null; plazo: string | null }) =>
    D<{ inscripciones: number }>(api.patch(`${F}/asignaciones/${c(clave)}`, datos)),
  quitar: (clave: string) => D<{ quitada: boolean }>(api.delete(`${F}/asignaciones/${c(clave)}`)),
  reglas: () => D<Regla[]>(api.get(`${F}/reglas`)),
  crearRegla: (datos: ReglaIn) => D<{ clave: string }>(api.post(`${F}/reglas`, datos)),
  activarRegla: (clave: string, activa: boolean) => D<{ activa: boolean }>(api.post(`${F}/reglas/${c(clave)}/activa`, { activa })),
  resumen: () => D<ResumenCliente[]>(api.get(`${F}/resumen`)),
  informe: (clientId: string) => D<InformeCliente>(api.get(`${F}/informe/${c(clientId)}`)),
  descargar: (clientId: string, formato: 'csv' | 'pdf') =>
    api.get(`${F}/informe/${c(clientId)}/descarga`, { params: { formato }, responseType: 'blob' }).then(r => r.data as Blob),
}

// ── Autoservicio, reservas, comentarios y demo ──────────────────────────────────────────────────────────────────────
export interface Peticion {
  codigo: string; tipo: string; titulo: string | null; estado: string; horas: number | null; importe: number | null
  moneda: string | null; plazo_dias: number | null; creada: string | null; resuelta: string | null
  nota_cliente: string | null; nota_equipo: string | null; solicitante: RefPersona | null; aprobador: RefPersona | null
  aprobada_cliente: string | null; cliente: RefCliente | null
}
export interface Reserva {
  clave: string; motivo: string; inicio: string | null; fin: string | null; estado: string; con: string | null
  nota: string | null; con_reunion: boolean; cliente: RefCliente | null; solicitante: RefPersona | null; mia: boolean
}
export interface Comentario {
  clave: string; texto: string; fecha: string | null; autor: string | null; del_equipo: boolean
  documento: string | null; documento_clave: string; cliente: RefCliente | null
}
export interface Demo { activo: boolean; clientes: OpcionCliente[] }
/** Lo que devuelve la entrada como cliente de demostración (`respuesta_de_entrada` sin el token, que va en cookie). */
export interface ClienteDeDemo { full_name?: string; email?: string; language?: string; [k: string]: unknown }

export const autoservicioApi = {
  peticiones: (f: { estado?: string; client_id?: string } = {}) =>
    D<Peticion[]>(api.get(`${S}/peticiones`, { params: { estado: f.estado || undefined, client_id: f.client_id || undefined } })),
  resolver: (codigo: string, estado: Resolucion, nota: string | null) =>
    D<Peticion>(api.post(`${S}/peticiones/${c(codigo)}/resolver`, { estado, nota })),
  reservas: (todas: boolean) => D<Reserva[]>(api.get(`${S}/reservas`, { params: { todas } })),
  decidirReserva: (clave: string, confirmar: boolean, nota: string | null) =>
    D<unknown>(api.post(`${S}/reservas/${c(clave)}/decision`, { confirmar, nota })),
  comentarios: () => D<Comentario[]>(api.get(`${S}/comentarios`)),
  responder: (doc: string, texto: string) => D<unknown>(api.post(`${S}/comentarios/${c(doc)}`, { texto })),
  demo: () => D<Demo>(api.get(`${S}/demo`)),
  entrarEnDemo: (clientId: string) =>
    D<{ ok: boolean; client: ClienteDeDemo }>(api.post(`${S}/demo/sesion`, { client_id: clientId })),
}
