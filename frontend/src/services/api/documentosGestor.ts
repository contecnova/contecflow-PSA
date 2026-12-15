/**
 * services/api/documentosGestor.ts — gestor documental (F3, 30-11-2026; docs/DOCUMENTOS.md).
 *
 * Tipos y llamadas del gestor sobre `/documents` (F1: `app/api/v1/endpoints/documentos_gestor.py` y la
 * API de siempre ampliada en `documents.py`) y del índice de conocimiento (F2:
 * `app/api/v1/endpoints/conocimiento.py`, prefijo `/conocimiento`; en pantalla es «Documentos», D15).
 * El interceptor de `_core` ya desenvuelve `{ data }` y las listas `{ items, meta }`.
 */
import api, { type PathId, type QueryParams } from './_core'
import type { DocumentoEnLista, Documento, VersionDeDocumento } from './tipos-documentos'

// ── Tipos comunes ────────────────────────────────────────────────────────────

/** Niveles de clasificación (D6), de menos a más. */
export const CLASIFICACIONES = ['publico', 'interno', 'confidencial', 'restringido'] as const
export type Clasificacion = typeof CLASIFICACIONES[number]

/** Estados de una versión (docs/DOCUMENTOS.md §5). */
export const ESTADOS_DE_VERSION = ['borrador', 'en_aprobacion', 'vigente', 'obsoleto'] as const
export type EstadoDeVersion = typeof ESTADOS_DE_VERSION[number]

export type NivelDeAcceso = 'viewer' | 'editor' | 'admin'

/** Motivos de `permisos.py` (MOTIVO_*). */
export type MotivoDeAcceso =
  | 'autor' | 'documento_denegado' | 'documento_concedido' | 'carpeta_denegada' | 'carpeta_concedida'
  | 'direccion' | 'proyecto' | 'sin_acceso' | 'de_modulo'

export type DecisionDeAcceso = { nivel: NivelDeAcceso | null; motivo: MotivoDeAcceso }

/** Clave de una ficha enlazable con un documento. PENDIENTE 40 (09-12-2026): ya no es una lista fija; las declara
 *  cada modelo del servidor y las da `GET /documents/fichas-enlazables` (solo las que puedo buscar). */
export type EntidadEnlazable = string
/** Una clase de ficha que puedo buscar para enlazar, con la ruta de su pantalla (`{id}`) si la tiene. */
export type FichaEnlazable = { entidad: EntidadEnlazable; ruta: string | null }
/** Una ficha encontrada en el selector: su id (no se enseña) y su etiqueta «código · nombre». */
export type FichaEncontrada = { id: string; etiqueta: string | null }
/** Un documento favorito mío (PENDIENTE 40). */
export type DocumentoFavorito = { id: string; title: string; marcado_en: string | null }

/** Tipos de campo de metadatos que el servidor sabe validar (§4). */
export const TIPOS_DE_CAMPO = ['texto', 'texto_largo', 'numero', 'fecha', 'booleano', 'lista', 'persona', 'url'] as const
export type TipoDeCampo = typeof TIPOS_DE_CAMPO[number]

export type Textos3 = { es: string; en: string; zh: string }

export type CampoDeTipo = {
  clave: string
  tipo: TipoDeCampo
  obligatorio?: boolean
  opciones?: string[]
  etiquetas: Textos3
}

export type Disposicion = 'papelera' | 'aprobar' | 'conservar'

/** `tipos.a_dict`. */
export type TipoDocumental = {
  id: string
  clave: string
  nombres: Partial<Textos3>
  descripciones: Partial<Textos3>
  campos: CampoDeTipo[]
  clasificacion_minima: Clasificacion | null
  retencion_dias: number | null
  disposicion: Disposicion
  requiere_aprobacion: boolean
  flujo_aprobacion_id: string | null
  revision_meses: number | null
  activo: boolean
  orden: number
}

export type TipoDocumentalIn = Omit<TipoDocumental, 'id' | 'activo'> & { activo?: boolean }

/** `carpetas.a_dict` (+ `camino` y `puede` en el detalle). */
export type Carpeta = {
  id: string
  padre_id: string | null
  nombre: string
  ruta: string
  profundidad: number
  entidad: string | null
  entidad_id: string | null
  tipo_por_defecto_id: string | null
  clasificacion: Clasificacion | null
  retencion_dias: number | null
  hereda_permisos: boolean
  protegida: boolean
  clasificacion_efectiva: Clasificacion | null
  retencion_efectiva: number | null
  mi_nivel: DecisionDeAcceso | null
  eliminado_en: string | null
}

export type CarpetaDetalle = Carpeta & {
  camino: { id: string; nombre: string }[]
  puede: { crear: boolean; administrar: boolean }
}

export type CarpetaIn = {
  nombre?: string
  padre_id?: string | null
  tipo_por_defecto_id?: string | null
  clasificacion?: Clasificacion | null
  retencion_dias?: number | null
  hereda_permisos?: boolean
}

/** Sujeto de una concesión: exactamente uno. */
export type Sujeto = { user_id?: string; role?: string; department?: string; team?: string }

/** `concesiones.a_dict` (carpeta) y `DocumentPermissionOut` (documento) comparten forma. */
export type Concesion = Sujeto & {
  id: string
  user_name?: string | null
  access_level: NivelDeAcceso
  denegar: boolean
  granted_at: string | null
  granted_by_name?: string | null
  expires_at: string | null
}

export type ConcesionIn = Sujeto & { access_level: NivelDeAcceso; denegar?: boolean; expires_at?: string | null }

export type Clasificaciones = { niveles: Clasificacion[]; por_defecto: Clasificacion; tope_ia_externa: Clasificacion }

/** `servicio.mi_acceso`. */
export type MiAcceso = {
  acceso: DecisionDeAcceso
  clasificacion: Clasificacion | null
  clasificacion_efectiva: Clasificacion
  ia_externa_permitida: boolean
  /** PENDIENTE 50: por encima del tope, el resumen y las preguntas van a la IA local de la empresa. */
  ia_local_disponible?: boolean
  retencion_dias: number | null
  version_vigente: number | null
  proxima_revision: string | null
}

/** Campos del gestor que añade el servidor a la lista y a la ficha (`servicio.resumen_para_lista`). */
export type CamposDelGestor = {
  carpeta_id?: string | null
  tipo_id?: string | null
  clasificacion?: Clasificacion | null
  clasificacion_efectiva?: Clasificacion | null
  metadatos?: Record<string, unknown>
  version_vigente?: number | null
  eliminado_en?: string | null
  estado_indice?: string | null
  proxima_revision?: string | null
  /** F5: la descarga lleva marca de agua; entonces `download_url`/`s3_url` vienen `null` (también en
   *  `latest_version` y en cada versión) y todo va por `GET /documents/{id}/descarga-marcada`. */
  requiere_marca?: boolean
}

export type VersionGestor = VersionDeDocumento & {
  estado?: EstadoDeVersion | null
  vigente_desde?: string | null
  huella?: string | null
}

export type DocumentoGestorEnLista = DocumentoEnLista & CamposDelGestor & { latest_version: VersionGestor | null }
export type DocumentoGestor = Omit<Documento, 'versions'> & CamposDelGestor & {
  versions: VersionGestor[]
  disposicion_pendiente_desde?: string | null
}

export type EnPapelera = {
  id: string
  title: string
  carpeta_id: string | null
  eliminado_en: string
  eliminado_por: string | null
  lote: string | null
}

/** Carpeta en la papelera (F4, `papelera.listar_carpetas`). */
export type CarpetaEnPapelera = {
  id: string
  nombre: string
  padre_id: string | null
  eliminado_en: string
  eliminado_por: string | null
  lote: string | null
  /** La que se tiró (las de dentro van en su mismo lote). */
  es_raiz_del_lote: boolean
  /** Su padre también está en la papelera: hay que restaurar antes ese. */
  padre_en_papelera: boolean
  carpetas: number
  documentos: number
}

/** A dónde vuelve un documento cuya carpeta está en la papelera (F4). */
export type DestinoAlRestaurar = 'carpeta' | 'raiz'

/** Estado de la marca de agua de una descarga (`X-Marca-De-Agua`, F4 §26). F5: `marcada-pdf` = ofimática
 *  convertida a PDF y marcada (el fichero baja como `.pdf`, con el nombre de `Content-Disposition`). */
export type EstadoDeMarca = 'marcada' | 'marcada-pdf' | 'no-aplicable' | 'no-necesaria'

/** Descarga por la ruta marcada: el fichero, el estado de la marca y el nombre con que baja. */
export type DescargaMarcada = { blob: Blob; marca: EstadoDeMarca | null; nombre: string | null }

/** Nombre del fichero de `Content-Disposition` (`filename*=UTF-8''…` o `filename="…"`); null si no lo trae. */
export function nombreDeContentDisposition(cd: string | null | undefined): string | null {
  if (!cd) return null
  const extendido = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(cd)?.[1]
  if (extendido) { try { return decodeURIComponent(extendido.trim().replace(/^"|"$/g, '')) } catch { /* sigue con filename= */ } }
  const simple = /filename\s*=\s*"?([^";]+)"?/i.exec(cd)?.[1]
  return simple ? simple.trim() : null
}

/** Nombre con que se guarda una descarga marcada: el del servidor; si no lo da, el propio, en `.pdf` si
 *  se convirtió (`marcada-pdf`). */
export function nombreDeLaDescarga(d: Pick<DescargaMarcada, 'marca' | 'nombre'>, propio: string): string {
  if (d.nombre) return d.nombre
  return d.marca === 'marcada-pdf' ? `${propio.replace(/\.[^./\\]+$/, '')}.pdf` : propio
}

/** Estados de la transcripción de un medio (F5, D11). */
export const ESTADOS_DE_TRANSCRIPCION = ['pendiente', 'en_curso', 'hecha', 'sin_proveedor', 'fallida'] as const
export type EstadoDeTranscripcion = typeof ESTADOS_DE_TRANSCRIPCION[number]

export type SegmentoDeTranscripcion = { ini: number; fin: number; texto: string }

/** `GET /documents/{id}/transcripcion`. */
export type Transcripcion = {
  es_medio: boolean
  estado: EstadoDeTranscripcion | null
  proveedor: string | null
  local: boolean
  idioma: string | null
  duracion_s: number | null
  /** Los tiempos de los segmentos son aproximados (el proveedor no los da exactos). */
  aproximada: boolean
  segmentos: SegmentoDeTranscripcion[]
  error: string | null
  intentos: number
  actualizado_en: string | null
  version_id: string | null
}

export type EnlaceDeDocumento = { id: string; entidad: EntidadEnlazable; entidad_id: string; nombre?: string | null; ruta?: string | null; created_at?: string | null }

/** Entrada de `/enterprise/audit-log` (`empresa.administrar`). */
export type EntradaDeAuditoria = {
  id: string
  user_name: string | null
  action: string
  resource: string
  resource_id: string | null
  resource_name: string | null
  old_values: Record<string, unknown> | null
  new_values: Record<string, unknown> | null
  created_at: string
}

// ── Índice de conocimiento (F2) ──────────────────────────────────────────────

/** `buscar.Resultado.cita`: una fuente con su sitio exacto. */
export type Cita = {
  n: number
  fuente: string
  fuente_id: string
  documento_id: string | null
  titulo: string | null
  version_id: string | null
  version: number | null
  pagina: number | null
  parrafo: number | null
  hoja: string | null
  /** F5 (D11): vídeo o audio transcrito; el enlace es `/documents?doc=…&segundo=N`. */
  segundo?: number | null
  segundo_fin?: number | null
  /** PENDIENTE 50: `imagen` si el acierto es una imagen o un fotograma (búsqueda de imágenes). */
  origen?: 'imagen' | null
  fragmento_id: string | null
  clasificacion: Clasificacion | null
  puntuacion?: number
  similitud?: number | null
  /** `/documents?doc=…&pagina=…` (lo arma el adaptador de la fuente). */
  enlace: string | null
  extracto: string | null
  extracto_retenido: boolean
}

/** PENDIENTE 50: lo que hizo el indexado con imágenes, tablas y datos personales (solo conteos). */
export type AnalisisDelIndice = {
  imagenes?: number
  descritas?: number
  vectores_de_imagen?: number
  vision_local?: boolean
  tablas?: number
  datos_personales?: Record<string, number>
  datos_personales_modo?: 'no' | 'detectar' | 'enmascarar'
}

/** `GET /conocimiento/documentos/{id}/estado`. */
export type EstadoDeIndiceDelDocumento = {
  estado_indice: string | null
  detalle: { estado: string; fragmentos: number; error: string | null; analisis: AnalisisDelIndice } | null
}

export type ResultadoDeBusqueda = {
  items: Cita[]
  total: number
  /** `hibrida` o `texto` (sin vectores). */
  modo: string
  motivo: string | null
  abstencion: boolean
  texto_completo?: boolean
}

export type ModoDeRespuesta = 'generada' | 'local' | 'extractos' | 'abstencion'

export type RespuestaConCita = {
  pregunta_id: string
  respuesta: string
  modo: ModoDeRespuesta
  abstencion: boolean
  citas: Cita[]
  fuentes: Cita[]
  sin_citas: boolean
  busqueda: string
  motivo: string | null
  proveedor: string | null
  clasificacion_max: Clasificacion | null
  aviso: string | null
  idioma: string
  ms: number
}

export type PreguntaPasada = {
  id: string
  canal: string
  pregunta: string
  respuesta: string
  citas: Cita[]
  modo: ModoDeRespuesta
  abstencion: boolean
  created_at: string | null
  /** F4: +1 / −1 de quien preguntó (null sin valorar). */
  valoracion?: 1 | -1 | null
  valoracion_comentario?: string | null
}

/** `GET /conocimiento/estado` (salud del índice de la empresa, F4). */
export type SaludDelIndice = {
  fuentes: { pendiente: number; indexado: number; sin_texto: number; fallido: number }
  sin_indexar: number
  fragmentos: number
  con_vector: number
  retenidos_por_bloqueo: number
  texto_completo: boolean
  pgvector: boolean
  vectores: { proveedor: string | null; firma: string | null }
  fallidos: { fuente: string; fuente_id: string; titulo?: string | null; intentos: number; error: string | null }[]
}

/** Fuentes del índice de conocimiento (F4).
 *  PENDIENTE 70: paridad con las fuentes del índice del backend; `gestorDocumentalPantallas.test` exige
 *  su nombre traducido (la pantalla las pinta por su código). */
export const FUENTES_DEL_INDICE = ['documento', 'kb', 'wiki', 'leccion', 'cuaderno'] as const

export type ReindexadoDeEmpresa = {
  estado?: string | { pendientes?: number; primer_lote?: number }
  pendientes?: number
  primer_lote?: number
}

export type Valoracion = { pregunta_id: string; valoracion: 1 | -1; comentario: string | null }

type Lista<T> = { items: T[]; total: number }

/** Código y variables de un error del servidor (`{code, params}` del manejador de `app/main.py`). */
export function codigoDelError(e: unknown): { codigo: string | null; params: Record<string, unknown> } {
  const d = (e as { response?: { data?: { code?: unknown; params?: unknown } } } | null | undefined)?.response?.data
  return {
    codigo: typeof d?.code === 'string' ? d.code : null,
    params: d?.params && typeof d.params === 'object' ? d.params as Record<string, unknown> : {},
  }
}

// ── Claves de React Query ────────────────────────────────────────────────────

export const CLAVES_DOCUMENTOS = {
  todo: ['documentos'] as const,
  lista: (filtros: QueryParams) => ['documentos', 'lista', filtros] as const,
  ficha: (id: string) => ['documentos', 'ficha', id] as const,
  acceso: (id: string) => ['documentos', 'acceso', id] as const,
  enlaces: (id: string) => ['documentos', 'enlaces', id] as const,
  favoritos: ['documentos', 'favoritos'] as const,
  fichasEnlazables: ['documentos', 'fichas-enlazables'] as const,
  buscarFichas: (entidad: string, q: string) => ['documentos', 'fichas-enlazables', entidad, q] as const,
  permisosDoc: (id: string) => ['documentos', 'permisos-doc', id] as const,
  historial: (id: string) => ['documentos', 'historial', id] as const,
  carpetas: ['documentos', 'carpetas'] as const,
  carpeta: (id: string) => ['documentos', 'carpeta', id] as const,
  permisosCarpeta: (id: string) => ['documentos', 'permisos-carpeta', id] as const,
  tipos: (inactivos = false) => ['documentos', 'tipos', inactivos] as const,
  clasificaciones: ['documentos', 'clasificaciones'] as const,
  papelera: (deLaEmpresa: boolean) => ['documentos', 'papelera', deLaEmpresa] as const,
  papeleraDeCarpetas: (deLaEmpresa: boolean) => ['documentos', 'papelera-carpetas', deLaEmpresa] as const,
  saludDelIndice: ['documentos', 'salud-indice'] as const,
  estadoDeIndice: (id: string) => ['documentos', 'estado-indice', id] as const,
  busqueda: (q: string, carpeta?: string | null) => ['documentos', 'buscar', q, carpeta ?? null] as const,
  // F5: el fichero de una versión pedido por la ruta marcada (vista previa) y la transcripción de un medio.
  ficheroDeVersion: (id: string, version: string | null) => ['documentos', 'fichero', id, version] as const,
  transcripcion: (id: string) => ['documentos', 'transcripcion', id] as const,
  preguntas: ['documentos', 'preguntas'] as const,
}

// ── Llamadas ─────────────────────────────────────────────────────────────────

const D = '/documents'

export const documentosApi = {
  // Lista y ficha (API de siempre, ampliada)
  lista: (params: QueryParams) => api.get<DocumentoGestorEnLista[]>(D, { params }).then(r => r.data),
  porProyecto: (id: PathId) => api.get<DocumentoGestorEnLista[]>(`${D}/by-project/${id}`, { params: { page_size: 200 } }).then(r => r.data),
  porTicket: (id: PathId) => api.get<DocumentoGestorEnLista[]>(`${D}/by-ticket/${id}`, { params: { page_size: 200 } }).then(r => r.data),
  porTarea: (id: PathId) => api.get<DocumentoGestorEnLista[]>(`${D}/by-task/${id}`, { params: { page_size: 200 } }).then(r => r.data),
  // F4 (D13): por enlaces con cliente e hito (misma forma que `/by-project`).
  porCliente: (id: PathId) => api.get<DocumentoGestorEnLista[]>(`${D}/by-client/${id}`, { params: { page_size: 200 } }).then(r => r.data),
  porHito: (id: PathId) => api.get<DocumentoGestorEnLista[]>(`${D}/by-milestone/${id}`, { params: { page_size: 200 } }).then(r => r.data),
  ficha: (id: PathId) => api.get<DocumentoGestor>(`${D}/${id}`).then(r => r.data),
  cambiar: (id: PathId, datos: { title?: string; description?: string | null; requires_approval?: boolean }) =>
    api.patch<DocumentoGestor>(`${D}/${id}`, datos).then(r => r.data),
  subir: (fd: FormData) => api.post<DocumentoGestor>(`${D}/upload`, fd).then(r => r.data),
  subirVersion: (id: PathId, fd: FormData) => api.post<VersionGestor>(`${D}/${id}/versions`, fd).then(r => r.data),
  reservar: (id: PathId) => api.post(`${D}/${id}/checkout`).then(r => r.data),
  liberar: (id: PathId, forzar = false) => api.post(`${D}/${id}/checkin`, null, { params: forzar ? { force: true } : undefined }).then(r => r.data),
  resumenIa: (id: PathId) => api.post<{ document_id: string; summary: string }>(`${D}/${id}/ai-summary`).then(r => r.data),
  ponerEtiqueta: (id: PathId, tag: string) => api.post(`${D}/${id}/tags`, { tag }).then(r => r.data),
  quitarEtiqueta: (id: PathId, tag: string) => api.delete(`${D}/${id}/tags/${encodeURIComponent(tag)}`).then(r => r.data),
  // Aprobación de siempre (con flujo del motor): decide el paso actual.
  decidirPaso: (id: PathId, status: 'approved' | 'rejected', note?: string) =>
    api.post<DocumentoGestor>(`${D}/${id}/approve`, { status, note }).then(r => r.data),

  // Gestor F1
  clasificaciones: () => api.get<Clasificaciones>(`${D}/clasificaciones`).then(r => r.data),
  carpetas: () => api.get<Lista<Carpeta>>(`${D}/carpetas`).then(r => r.data.items),
  carpeta: (id: PathId) => api.get<CarpetaDetalle>(`${D}/carpetas/${id}`).then(r => r.data),
  crearCarpeta: (datos: CarpetaIn & { nombre: string }) => api.post<CarpetaDetalle>(`${D}/carpetas`, datos).then(r => r.data),
  cambiarCarpeta: (id: PathId, datos: CarpetaIn) => api.patch<CarpetaDetalle>(`${D}/carpetas/${id}`, datos).then(r => r.data),
  moverCarpeta: (id: PathId, destino: string) => api.post<CarpetaDetalle>(`${D}/carpetas/${id}/mover`, { carpeta_id: destino }).then(r => r.data),
  tirarCarpeta: (id: PathId) => api.post<{ carpetas: number; documentos: number; lote: string }>(`${D}/carpetas/${id}/papelera`).then(r => r.data),
  restaurarCarpeta: (id: PathId) => api.post(`${D}/carpetas/${id}/restaurar`).then(r => r.data),
  permisosDeCarpeta: (id: PathId) => api.get<Lista<Concesion>>(`${D}/carpetas/${id}/permisos`).then(r => r.data.items),
  concederEnCarpeta: (id: PathId, datos: ConcesionIn) => api.post<Concesion>(`${D}/carpetas/${id}/permisos`, datos).then(r => r.data),
  quitarEnCarpeta: (id: PathId, permiso: PathId) => api.delete(`${D}/carpetas/${id}/permisos/${permiso}`).then(r => r.data),

  tipos: (incluirInactivos = false) =>
    api.get<Lista<TipoDocumental>>(`${D}/tipos`, { params: incluirInactivos ? { incluir_inactivos: true } : undefined }).then(r => r.data.items),
  crearTipo: (datos: TipoDocumentalIn) => api.post<TipoDocumental>(`${D}/tipos`, datos).then(r => r.data),
  cambiarTipo: (id: PathId, datos: Partial<TipoDocumentalIn>) => api.patch<TipoDocumental>(`${D}/tipos/${id}`, datos).then(r => r.data),
  borrarTipo: (id: PathId) => api.delete(`${D}/tipos/${id}`).then(r => r.data),

  papelera: () => api.get<Lista<EnPapelera>>(`${D}/papelera`).then(r => r.data.items),
  papeleraDeLaEmpresa: () => api.get<Lista<EnPapelera>>(`${D}/papelera/empresa`).then(r => r.data.items),
  purgar: (id: PathId) => api.post(`${D}/papelera/${id}/purgar`).then(r => r.data),
  papeleraDeCarpetas: (deLaEmpresa = false) =>
    api.get<Lista<CarpetaEnPapelera>>(`${D}/papelera/carpetas`, { params: deLaEmpresa ? { empresa: true } : undefined }).then(r => r.data.items),
  vaciar: () => api.post<{ purgados?: number; retenidos_por_bloqueo?: unknown[] }>(`${D}/papelera/vaciar`).then(r => r.data),

  acceso: (id: PathId) => api.get<MiAcceso>(`${D}/${id}/acceso`).then(r => r.data),
  tirar: (id: PathId) => api.post(`${D}/${id}/papelera`).then(r => r.data),
  /** Sin destino y con la carpeta en la papelera: 409 `documento_carpeta_en_papelera` (params `carpeta_id`, `carpeta`). */
  restaurar: (id: PathId, destino?: DestinoAlRestaurar) =>
    api.post<{ status: string; carpeta_id: string | null }>(`${D}/${id}/restaurar`, destino ? { destino } : undefined).then(r => r.data),
  /** Descarga por la ruta marcada (con la sesión): el fichero como blob, el estado de la marca y el nombre
   *  de `Content-Disposition` (F5: la ofimática marcada baja como PDF). Es la única vía cuando
   *  `requiere_marca` (sin `download_url`). */
  /** 15-12-2026: primeras filas de cada hoja (Excel o CSV); `disponible: false` si lleva marca o el formato no se lee. */
  vistaTabla: (id: PathId, versionId?: string | null) =>
    api.get<{ disponible: boolean; hojas: { nombre: string; filas: (string | null)[][]; recortada: boolean }[] }>(
      `${D}/${id}/vista-tabla`, { params: versionId ? { version_id: versionId } : undefined }).then(r => r.data),
  descargaMarcada: (id: PathId, versionId?: string | null): Promise<DescargaMarcada> =>
    api.get<Blob>(`${D}/${id}/descarga-marcada`, { params: versionId ? { version_id: versionId } : undefined, responseType: 'blob' })
      .then(r => ({
        blob: r.data,
        marca: (r.headers?.['x-marca-de-agua'] ?? null) as EstadoDeMarca | null,
        nombre: nombreDeContentDisposition(r.headers?.['content-disposition'] as string | undefined),
      }))
      .catch(async (e: { response?: { data?: unknown } }) => {
        // Con `responseType: 'blob'` el error también llega como blob: se lee para tener su `code`.
        const d = e?.response?.data
        if (e?.response && d instanceof Blob) { try { e.response.data = JSON.parse(await d.text()) } catch { /* sin cuerpo JSON */ } }
        throw e
      }),
  mover: (id: PathId, destino: string) => api.post<{ carpeta_id: string }>(`${D}/${id}/mover`, { carpeta_id: destino }).then(r => r.data),
  clasificar: (id: PathId, clasificacion: Clasificacion | null) => api.put(`${D}/${id}/clasificacion`, { clasificacion }).then(r => r.data),
  metadatos: (id: PathId, datos: { tipo_id?: string | null; metadatos?: Record<string, unknown> }) =>
    api.put(`${D}/${id}/metadatos`, datos).then(r => r.data),
  enlaces: (id: PathId) => api.get<Lista<EnlaceDeDocumento>>(`${D}/${id}/enlaces`).then(r => r.data.items),
  enlazar: (id: PathId, entidad: EntidadEnlazable, entidadId: string) =>
    api.post<EnlaceDeDocumento>(`${D}/${id}/enlaces`, { entidad, entidad_id: entidadId }).then(r => r.data),
  desenlazar: (id: PathId, enlace: PathId) => api.delete(`${D}/${id}/enlaces/${enlace}`).then(r => r.data),
  // PENDIENTE 40: fichas enlazables (las que puedo buscar) y su búsqueda por código o nombre.
  fichasEnlazables: () => api.get<Lista<FichaEnlazable>>(`${D}/fichas-enlazables`).then(r => r.data.items),
  buscarFichas: (entidad: string, q: string) =>
    api.get<Lista<FichaEncontrada>>(`${D}/fichas-enlazables/${encodeURIComponent(entidad)}`, { params: { q } }).then(r => r.data.items),
  // PENDIENTE 40: favoritos.
  favoritos: () => api.get<Lista<DocumentoFavorito>>(`${D}/favoritos`).then(r => r.data.items),
  marcarFavorito: (id: PathId) => api.put(`${D}/${id}/favorito`).then(r => r.data),
  quitarFavorito: (id: PathId) => api.delete(`${D}/${id}/favorito`).then(r => r.data),
  enviarVersion: (id: PathId, version: PathId) => api.post(`${D}/${id}/versiones/${version}/enviar`).then(r => r.data),
  decidirVersion: (id: PathId, version: PathId, decision: 'approved' | 'rejected', nota?: string) =>
    api.post(`${D}/${id}/versiones/${version}/decidir`, { decision, nota: nota || undefined }).then(r => r.data),
  retirarVersion: (id: PathId, version: PathId) => api.post(`${D}/${id}/versiones/${version}/retirar`).then(r => r.data),
  revisado: (id: PathId) => api.post<{ proxima_revision: string | null }>(`${D}/${id}/revisado`).then(r => r.data),
  disposicion: (id: PathId, decision: 'eliminar' | 'conservar', diasExtra?: number) =>
    api.post(`${D}/${id}/disposicion`, { decision, dias_extra: diasExtra }).then(r => r.data),

  // Concesiones del documento (API de siempre, con `team` y `denegar`)
  permisosDelDocumento: (id: PathId) => api.get<Concesion[]>(`${D}/${id}/permissions`).then(r => r.data),
  concederEnDocumento: (id: PathId, datos: ConcesionIn) => api.post<Concesion>(`${D}/${id}/permissions`, datos).then(r => r.data),
  quitarEnDocumento: (id: PathId, permiso: PathId) => api.delete(`${D}/${id}/permissions/${permiso}`).then(r => r.data),

  // Transcripción de un medio (F5, D11): leer (lector), transcribir de nuevo (editor), borrar (administrador;
  // 409 `documento_bajo_bloqueo_legal`).
  transcripcion: (id: PathId) => api.get<Transcripcion>(`${D}/${id}/transcripcion`).then(r => r.data),
  transcribir: (id: PathId) => api.post<Transcripcion>(`${D}/${id}/transcripcion`).then(r => r.data),
  borrarTranscripcion: (id: PathId) => api.delete(`${D}/${id}/transcripcion`).then(r => r.data),

  // Historial de auditoría del documento (solo con `empresa.administrar`).
  historial: (id: PathId) =>
    api.get<{ logs: EntradaDeAuditoria[]; total: number }>('/enterprise/audit-log', { params: { resource: 'documents', resource_id: id, page_size: 100 } })
      .then(r => r.data.logs),
}

/** Índice de conocimiento (F2): búsqueda híbrida y preguntas con cita. */
export const conocimientoApi = {
  buscar: (q: string, carpetaId?: string | null) =>
    api.get<ResultadoDeBusqueda>('/conocimiento/buscar', { params: { q, carpeta_id: carpetaId || undefined, limite: 30 } }).then(r => r.data),
  preguntar: (pregunta: string, ambito?: { documento_ids?: string[]; carpeta_id?: string | null }) =>
    api.post<RespuestaConCita>('/conocimiento/preguntar', { pregunta, documento_ids: ambito?.documento_ids, carpeta_id: ambito?.carpeta_id || undefined })
      .then(r => r.data),
  misPreguntas: () => api.get<{ items: PreguntaPasada[]; total: number }>('/conocimiento/preguntas', { params: { page_size: 25 } }).then(r => r.data.items),
  reindexar: (id: PathId) => api.post(`/conocimiento/documentos/${id}/reindexar`).then(r => r.data),
  /** PENDIENTE 50: estado del índice del documento con su análisis (imágenes, tablas, datos personales). */
  estadoDeDocumento: (id: PathId) =>
    api.get<EstadoDeIndiceDelDocumento>(`/conocimiento/documentos/${id}/estado`).then(r => r.data),
  // F4
  valorar: (preguntaId: PathId, valor: 1 | -1, comentario?: string) =>
    api.post<Valoracion>(`/conocimiento/preguntas/${preguntaId}/valorar`, { valor, comentario: comentario?.trim() || undefined }).then(r => r.data),
  salud: () => api.get<SaludDelIndice>('/conocimiento/estado').then(r => r.data),
  /** `{estado: 'en_cola'}` o, sin cola, `{estado: {pendientes, primer_lote}}`. */
  reindexarTodo: () => api.post<ReindexadoDeEmpresa>('/conocimiento/reindexar', { forzar: true }).then(r => r.data),
  /** Búsqueda global (`/search`): pocos resultados, sin carpeta. */
  buscarEnTodo: (q: string, limite = 10) =>
    api.get<ResultadoDeBusqueda>('/conocimiento/buscar', { params: { q, limite } }).then(r => r.data),
}
