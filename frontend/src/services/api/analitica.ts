/**
 * services/api/analitica.ts — Motor analítico (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §12).
 * API: `/analitica` (app/api/v1/endpoints/analitica.py). El interceptor de `_core` desenvuelve `{ data, meta }`.
 *
 * Capacidades: `analitica.preguntar` (preguntar y SQL libre validado), `analitica.metricas` (consultar
 * métricas certificadas y sus recibos), `analitica.catalogo` (capa semántica, borradores, ensayo y
 * almacén), `analitica.certificar` (certificar y retirar; D9: nunca quien la creó) y `analitica.auditar`.
 *
 * Rutas de F1 (existen): métricas, consulta gobernada, consulta SQL, catálogo, recibos, auditoría y
 * almacén. Rutas de F2 (flujo de la pregunta): `POST /preguntar`, `POST /preguntar/stream` (SSE),
 * `GET|DELETE /conversaciones[/{id}]`, `POST /preguntas/{id}/valorar` y el banco de ejemplos
 * (`GET /preguntas/ejemplos`, `PUT /preguntas/ejemplos/{id}`; 30-11-2026). El cliente las deja preparadas
 * según el plan (docs/propuestas/MOTOR_ANALITICO.md §5.7) y es tolerante con los nombres de campo
 * (`normalizarRespuesta`): si F2 aún no las sirve, la pantalla lo dice con un aviso traducido.
 */
import api, { apiStream } from './_core'

type Datos = Record<string, unknown>
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/analitica'

/** Claves de react-query del módulo (invalidar `todo` tras un cambio). */
export const CLAVES_ANALITICA = {
  todo: ['analitica'] as const,
  metricas: (estado?: string, categoria?: string) => ['analitica', 'metricas', estado ?? '', categoria ?? ''] as const,
  metrica: (clave: string) => ['analitica', 'metrica', clave] as const,
  entidades: ['analitica', 'entidades'] as const,
  relaciones: ['analitica', 'relaciones'] as const,
  glosario: ['analitica', 'glosario'] as const,
  almacen: ['analitica', 'almacen'] as const,
  auditoria: (f: Datos) => ['analitica', 'auditoria', f] as const,
  conversaciones: ['analitica', 'conversaciones'] as const,
  conversacion: (id: string) => ['analitica', 'conversacion', id] as const,
  recibo: (id: string) => ['analitica', 'recibo', id] as const,
  informes: ['analitica', 'informes'] as const,
  ejemplos: (f: object) => ['analitica', 'ejemplos', f] as const,
  informe: (clave: string) => ['analitica', 'informe', clave] as const,
}

// ── Tipos de F1 ─────────────────────────────────────────────────────────────

export type EstadoMetrica = 'borrador' | 'certificada' | 'retirada'
export type TipoMetrica = 'declarativa' | 'calculada'
export type Sensibilidad = 'publica' | 'interna' | 'personal' | 'salarial'
export type Preferencia = 'auto' | 'postgres' | 'duckdb'
export type I18n = Partial<Record<'es' | 'en' | 'zh', string>>

/** Lista blanca de gráficos del motor (si no se sabe dibujar, tabla). */
export const GRAFICOS = ['table', 'bar_chart', 'line_chart', 'timeseries_line', 'area_chart', 'pie_chart', 'scatter_chart',
  'heatmap', 'funnel_chart', 'combo_chart', 'kpi_card', 'map_points'] as const
export type TipoDeGrafico = typeof GRAFICOS[number]
export const GRANOS = ['day', 'week', 'month', 'quarter', 'year'] as const
export const OPERADORES = ['eq', 'ne', 'lt', 'lte', 'gt', 'gte', 'in', 'not_in', 'between', 'is_null'] as const
export type Operador = typeof OPERADORES[number]

export interface Metrica {
  id: string; clave: string; etiqueta: string; descripcion: string; categoria: string | null; tipo: TipoMetrica
  entidad_base: string | null; dimensiones: string[]; grano: string | null; grafico_defecto: string | null
  /** §18.7: etiqueta de negocio de cada dimensión (nunca se enseña `usuario_id` ni `proyectos.nombre`). */
  dimensiones_etiquetas?: Record<string, string>
  estado: EstadoMetrica; version: string | null; certificada_por: string | null; certificada_en: string | null
  propietario_id: string | null; origen: string | null
  // Con `analitica.catalogo` (detalle):
  etiqueta_i18n?: I18n; descripcion_i18n?: I18n; expresion?: string | null; filtros_defecto?: Datos
  handler?: string | null; creada_por?: string | null; validada_en?: string | null; validada_version?: string | null
  retirada_en?: string | null
}

export interface FiltroDeConsulta { column: string; op: Operador; values: unknown[] }
export interface VentanaTemporal { column?: string; start?: string; end?: string; granularity?: typeof GRANOS[number] }
/** `MetricQuery` del servidor: lo que decide quien consulta; nunca SQL. */
export interface ConsultaMetrica {
  metric: string; dimensions: string[]; filters: FiltroDeConsulta[]; time?: VentanaTemporal
  order_by?: string; descending?: boolean; limit?: number
}

/** De dónde sale el dato (D1): motor, motivo del enrutado y hasta cuándo está al día. */
export interface OrigenDelMotor { motor: string; motivo: string; frescura: string | null; en_directo: boolean; detalle?: Datos }
export interface MetricaDeRespuesta { clave: string; version: string | null; estado?: string; uniones?: unknown[] }
export interface ReciboCorto { id: string; firmado: boolean }

/** Etiqueta de negocio de una dimensión de la métrica (§18.7): la del servidor o, sin ella, legible a mano. */
export function etiquetaDeDimension(m: Pick<Metrica, 'dimensiones_etiquetas'> | null | undefined, d: string): string {
  const e = m?.dimensiones_etiquetas?.[d]
  if (e) return e
  const limpio = d.replace(/\.|_id$|_/g, ' ').replace(/\s+/g, ' ').trim()
  return limpio ? limpio[0].toUpperCase() + limpio.slice(1) : d
}

/** Respuesta de `POST /metricas/{clave}/consultar` y `/consulta-sql`. */
export interface ResultadoDeConsulta {
  pregunta_id: string | null; columnas: string[]; filas: unknown[][]; truncado: boolean
  motor: OrigenDelMotor | null; sql: string | null; metrica: MetricaDeRespuesta | null; alcance: Datos | null
  recibo: ReciboCorto | null; ms: number | null; coste_estimado: number | null; avisos: string[]
  /** Columna → etiqueta de negocio (30-11-2026, `salida/legible.py`): la cabecera nunca es un nombre técnico. */
  etiquetas?: Record<string, string>
}

export interface Columna {
  id: string; columna: string; tipo: string | null; etiqueta: string; etiqueta_i18n: I18n; descripcion_i18n: I18n
  value_map: Datos; unidad: string | null; sinonimos: string[]; sensibilidad: Sensibilidad
  capacidad_requerida: string | null; visible: boolean; origen: string | null
}
export interface AlmacenDeEntidad { estado: string | null; filas: number | null; cargado_en: string | null }
export interface Entidad {
  id: string; clave: string; vista: string; etiqueta: string; etiqueta_i18n: I18n; descripcion: string
  descripcion_i18n: I18n; columna_fecha: string | null; activa: boolean; origen: string | null
  version_semilla: string | null; almacen: AlmacenDeEntidad; columnas?: Columna[]
}
export interface Relacion {
  id: string; origen: string | null; columna_origen: string; destino: string | null; columna_destino: string
  cardinalidad: string; admite_nulos: boolean; origen_dato: string; activa: boolean
}
export interface Termino {
  id: string; termino: string; definicion: string; definicion_i18n: I18n; alias: string[]
  entidad_id: string | null; metrica_clave: string | null; origen: string | null
}
export interface EstadoDeEntidadEnAlmacen {
  clave: string; estado: string | null; filas: number | null; cargado_en: string | null; completa_en: string | null
  antiguedad_min: number | null; error: string | null
}
export interface EstadoDelAlmacen {
  activo: boolean; duckdb: boolean; fichero: boolean; tamano_bytes: number; entidades: EstadoDeEntidadEnAlmacen[]
  rol_solo_lectura?: unknown
}
export interface Recibo {
  id: string; pregunta_id: string; recibo: Datos; firma: string | null; kid: string | null; formato: string | null
  verificacion?: { valido: boolean; kid: string | null; motivo?: string }
}
export interface PreguntaAuditada {
  id: string; user_id: string | null; canal: string; pregunta: string; modo: string | null; sql: string | null
  metrica: string | null; version: string | null; motor: string | null; motivo_motor: string | null
  frescura: string | null; alcance: Datos; filas: number | null; estado: string; motivo_rechazo: string | null
  ms: number | null; recibo_id: string | null; created_at: string | null
}
export interface PaginaDeAuditoria { items: PreguntaAuditada[]; total: number; page: number; page_size: number }

// ── Tipos de F2 (flujo de la pregunta) ──────────────────────────────────────

export type EstadoDeRespuesta = 'ok' | 'vacio' | 'aclarar' | 'error' | 'rechazada'
export interface SerieDeGrafico { key: string; label: string; render?: 'bar' | 'line' | 'area' }
/** Gráfico de la lista blanca: lo propone el servidor o se deduce de las filas (`graficoDeFilas`). */
export interface GraficoDeRespuesta {
  type: TipoDeGrafico; title?: string; xAxis?: { key: string; label: string }; yAxis?: { key: string; label: string }
  series: SerieDeGrafico[]; data: Record<string, unknown>[]; unit?: string | null
}
/** Comprobación de la verificación (F2: `{nombre, estado, codigo, datos}`). */
export type EstadoDeComprobacion = 'ok' | 'fallo' | 'atencion' | 'sin_evaluar'
export interface Comprobacion { clave: string; estado: EstadoDeComprobacion; codigo: string | null; detalle?: string | null }
/** Confianza 0..1 (F2: `{valor, fragil, factores}`): cuánto respaldo tiene la cifra, no si es correcta. */
export interface Confianza { puntuacion: number | null; nivel: 'alta' | 'media' | 'baja' | null; fragil: boolean; factores: string[] }
export interface PreguntaDeVuelta { texto: string; opciones?: string[] }
export interface Aclaracion { motivo?: string | null; preguntas: PreguntaDeVuelta[] }

/** Una respuesta del motor ya normalizada para pintar (`RespuestaAnalitica`). */
export interface RespuestaAnalitica extends ResultadoDeConsulta {
  conversacion_id: string | null; pregunta: string | null; estado: EstadoDeRespuesta; modo: string | null
  texto: string | null; grafico: GraficoDeRespuesta | null; verificacion: Comprobacion[]; confianza: Confianza | null
  aclaracion: Aclaracion | null; seguimiento: string[]; motivo_rechazo: string | null
  /** Código de error con `err_srv` si el servidor lo da. */
  codigo: string | null; parametros: Record<string, string | number> | null
}
export interface Conversacion {
  id: string; titulo: string | null; canal: string | null; creada_en: string | null; actualizada_en: string | null
  preguntas: number | null
}
export interface Turno { id: string; pregunta: string; fecha: string | null; respuesta: RespuestaAnalitica | null }
export interface DetalleDeConversacion extends Conversacion { turnos: Turno[] }

/**
 * Entrada de `/preguntar` (F2, `PreguntaIn`): las opciones elegidas tras una aclaración van en `aclaraciones`
 * (se pegan a la pregunta). `sin_aclarar` («Contesta igual»): el servidor no vuelve a aclarar (desde el 29-11-2026);
 * va además una aclaración que pide contestar con la interpretación más probable (docs/MOTOR_ANALITICO.md §12).
 */
export interface CuerpoDePregunta {
  pregunta: string; conversacion_id?: string | null; aclaraciones?: string[]; sin_aclarar?: boolean
  canal?: 'pantalla' | 'api'; preferencia?: Preferencia; frescura_max_min?: number
}
/** Fases del flujo (SSE): entendiendo, consultando, verificando, dibujando. */
export type EventoDePregunta =
  | { tipo: 'fase'; fase: string; conversacion_id?: string | null }
  | { tipo: 'texto'; texto: string }
  | { tipo: 'conversacion'; conversacion_id: string }
  | { tipo: 'respuesta'; respuesta: RespuestaAnalitica }
  | { tipo: 'error'; codigo: string | null; parametros: Record<string, string | number> | null; mensaje: string | null }

// ── Normalización (tolerante con los nombres de F2) ─────────────────────────

const lista = <T,>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : [])
const cadena = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)
const objeto = (v: unknown): Datos | null => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Datos) : null)
const primero = (o: Datos, ...claves: string[]): unknown => {
  for (const c of claves) if (o[c] !== undefined && o[c] !== null) return o[c]
  return undefined
}

const ESTADOS: EstadoDeRespuesta[] = ['ok', 'vacio', 'aclarar', 'error', 'rechazada']

/**
 * El gráfico del servidor, solo si es de la lista blanca y trae lo mínimo para dibujarse. Acepta la forma
 * de F2 (`{tipo, x, y: [...], z, titulo}` con los datos en `columnas`/`filas`) y la de datos embebidos
 * (`{type, xAxis, series, data}`).
 */
export function graficoValido(v: unknown, columnas: string[] = [], filas: unknown[][] = []): GraficoDeRespuesta | null {
  const g = objeto(v)
  if (!g) return null
  if (typeof g.tipo === 'string') {
    const tipo = g.tipo as TipoDeGrafico
    if (!GRAFICOS.includes(tipo) || tipo === 'table' || !filas.length) return null
    const y = (Array.isArray(g.y) ? g.y : g.y ? [g.y] : []).map(String).filter(c => columnas.includes(c))
    const x = cadena(g.x)
    const data = filasComoObjetos(columnas, filas).map(d => ({ ...d, ...Object.fromEntries(y.map(c => [c, d[c] == null ? null : Number(d[c])])) }))
    return { type: tipo, title: cadena(g.titulo) ?? undefined, xAxis: x ? { key: x, label: x } : undefined,
      series: y.map(c => ({ key: c, label: c })), data }
  }
  if (!GRAFICOS.includes(g.type as TipoDeGrafico) || !Array.isArray(g.data)) return null
  return { ...(g as unknown as GraficoDeRespuesta), series: lista<SerieDeGrafico>(g.series) }
}

const esNumero = (v: unknown) => typeof v === 'number' || (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v)))
const esFecha = (v: unknown) => typeof v === 'string' && /^\d{4}-\d{2}(-\d{2})?([T ].*)?$/.test(v)

/** Filas (listas) a objetos con el nombre de columna como clave. */
export function filasComoObjetos(columnas: string[], filas: unknown[][]): Record<string, unknown>[] {
  return filas.map(f => Object.fromEntries(columnas.map((c, i) => [c, Array.isArray(f) ? f[i] : undefined])))
}

/**
 * Gráfico por defecto cuando el servidor no propone uno (las consultas de métrica de F1): 1×1 → cifra;
 * categoría o fecha + números → barras o línea temporal; el resto, solo tabla (si no se sabe, tabla).
 */
export function graficoDeFilas(columnas: string[], filas: unknown[][], preferido?: string | null): GraficoDeRespuesta | null {
  if (!columnas.length || !filas.length) return null
  const data = filasComoObjetos(columnas, filas)
  if (columnas.length === 1 && filas.length === 1 && esNumero(filas[0][0])) {
    return { type: 'kpi_card', series: [{ key: columnas[0], label: columnas[0] }], data }
  }
  if (columnas.length < 2 || filas.length > 500) return null
  const [x, ...resto] = columnas
  const numericas = resto.filter((_c, i) => filas.every(f => f[i + 1] == null || esNumero(f[i + 1])))
  if (!numericas.length || numericas.length !== resto.length) return null
  const temporal = filas.every(f => esFecha(f[0]))
  const tipo: TipoDeGrafico = preferido && GRAFICOS.includes(preferido as TipoDeGrafico) && preferido !== 'table'
    && preferido !== 'kpi_card' && preferido !== 'heatmap' && preferido !== 'map_points'
    ? preferido as TipoDeGrafico : temporal ? 'timeseries_line' : 'bar_chart'
  const datos = data.map(d => ({ ...d, ...Object.fromEntries(numericas.map(c => [c, d[c] == null ? null : Number(d[c])])) }))
  return { type: tipo, xAxis: { key: x, label: x }, series: numericas.map(c => ({ key: c, label: c })), data: datos }
}

function comprobaciones(v: unknown): Comprobacion[] {
  const o = objeto(v)
  const filas = Array.isArray(v) ? v : o ? lista(primero(o, 'comprobaciones', 'checks', 'resultados')) : []
  if (!filas.length && o && !('comprobaciones' in o) && !('checks' in o)) {
    // `{ventana: true, grano: false, …}`
    return Object.entries(o).filter(([, x]) => typeof x === 'boolean')
      .map(([clave, ok]) => ({ clave, estado: (ok ? 'ok' : 'fallo') as EstadoDeComprobacion, codigo: null }))
  }
  return filas.map(f => {
    const c = objeto(f) ?? {}
    const ok = primero(c, 'ok', 'paso', 'passed')
    const e = cadena(c.estado)
    const estado: EstadoDeComprobacion = e === 'ok' || e === 'fallo' || e === 'atencion' || e === 'sin_evaluar' ? e
      : ok === true ? 'ok' : ok === false ? 'fallo' : 'sin_evaluar'
    const datos = objeto(c.datos)
    return { clave: String(primero(c, 'nombre', 'clave', 'name', 'check') ?? ''), estado, codigo: cadena(c.codigo),
      detalle: cadena(primero(c, 'detalle', 'motivo', 'detail')) ?? (datos ? JSON.stringify(datos) : null) }
  }).filter(c => c.clave)
}

function confianza(v: unknown): Confianza | null {
  if (typeof v === 'number') return { puntuacion: v, nivel: v >= 0.8 ? 'alta' : v >= 0.5 ? 'media' : 'baja', fragil: v < 0.5, factores: [] }
  const o = objeto(v)
  if (!o) return null
  const p = primero(o, 'puntuacion', 'score', 'valor')
  const puntuacion = typeof p === 'number' ? p : null
  const n = cadena(primero(o, 'nivel', 'level'))
  const nivel = n === 'alta' || n === 'high' ? 'alta' : n === 'media' || n === 'medium' ? 'media' : n === 'baja' || n === 'low' ? 'baja'
    : puntuacion == null ? null : puntuacion >= 0.8 ? 'alta' : puntuacion >= 0.5 ? 'media' : 'baja'
  const factores = lista<unknown>(primero(o, 'factores', 'faltan', 'missing')).map(f => {
    const x = objeto(f)
    return x ? `${String(x.codigo ?? '')}${typeof x.efecto === 'number' ? ` (${x.efecto > 0 ? '+' : ''}${x.efecto})` : ''}` : String(f)
  })
  return { puntuacion, nivel, fragil: typeof o.fragil === 'boolean' ? o.fragil : puntuacion != null && puntuacion < 0.5, factores }
}

function aclaracion(o: Datos): Aclaracion | null {
  const a = objeto(primero(o, 'aclaracion', 'clarification'))
  const preguntas = lista<Datos>(a ? primero(a, 'preguntas', 'questions') : primero(o, 'preguntas'))
    .map(p => (typeof p === 'string' ? { texto: p } : { texto: String(primero(p, 'texto', 'text') ?? ''),
      opciones: lista<unknown>(primero(p, 'opciones', 'options')).map(String) }))
    .filter(p => p.texto)
  if (!preguntas.length) return null
  return { motivo: cadena(a ? primero(a, 'motivo', 'reason') : primero(o, 'motivo')), preguntas }
}

/** Convierte lo que devuelva el servidor (F1 o F2) en una `RespuestaAnalitica` que se puede pintar sin miedo. */
export function normalizarRespuesta(bruto: unknown): RespuestaAnalitica {
  const o = objeto(bruto) ?? {}
  const columnas = lista<unknown>(primero(o, 'columnas', 'columns')).map(String)
  const filas = lista<unknown[]>(primero(o, 'filas', 'rows')).filter(Array.isArray)
  const recibo = objeto(primero(o, 'recibo', 'receipt'))
  const metrica = objeto(primero(o, 'metrica', 'metric'))
  const motor = objeto(primero(o, 'motor', 'origen_del_dato', 'engine'))
  const ac = aclaracion(o)
  const estadoBruto = cadena(primero(o, 'estado', 'status'))
  const estado: EstadoDeRespuesta = ac ? 'aclarar' : ESTADOS.includes(estadoBruto as EstadoDeRespuesta)
    ? estadoBruto as EstadoDeRespuesta : filas.length || cadena(primero(o, 'texto', 'text')) ? 'ok' : 'vacio'
  // Si el servidor decide «tabla» (el gráfico no encaja con los datos), no se deduce otro.
  const g = objeto(primero(o, 'grafico', 'chart'))
  const soloTabla = g?.tipo === 'table' || g?.type === 'table'
  const etiquetas = Object.fromEntries(Object.entries(objeto(o.etiquetas) ?? {})
    .filter(([, v]) => typeof v === 'string' && v !== '')) as Record<string, string>
  const conEtiqueta = (c: string) => etiquetas[c] ?? c
  const crudo = soloTabla ? null : graficoValido(g, columnas, filas)
    ?? graficoDeFilas(columnas, filas, metrica ? cadena(metrica.grafico_defecto) : null)
  // Ejes y series con la etiqueta de negocio (la clave sigue siendo la columna).
  const grafico = crudo && {
    ...crudo, xAxis: crudo.xAxis && { ...crudo.xAxis, label: conEtiqueta(crudo.xAxis.key) },
    series: crudo.series.map(s => ({ ...s, label: s.label === s.key ? conEtiqueta(s.key) : s.label })),
  }
  const params = objeto(primero(o, 'parametros', 'params'))
  return {
    pregunta_id: cadena(primero(o, 'pregunta_id', 'id', 'question_id')),
    conversacion_id: cadena(primero(o, 'conversacion_id', 'conversation_id')),
    pregunta: cadena(primero(o, 'pregunta', 'question')),
    estado,
    modo: cadena(primero(o, 'accion', 'modo', 'mode')),
    texto: cadena(primero(o, 'texto', 'text', 'narrativa', 'respuesta')),
    columnas, etiquetas, filas, truncado: Boolean(o.truncado),
    grafico,
    motor: motor ? { motor: String(motor.motor ?? ''), motivo: String(motor.motivo ?? ''), frescura: cadena(motor.frescura),
      en_directo: motor.en_directo === undefined ? motor.motor !== 'duckdb' : Boolean(motor.en_directo),
      detalle: objeto(motor.detalle) ?? undefined } : null,
    sql: cadena(o.sql),
    metrica: metrica ? { clave: String(metrica.clave ?? ''), version: cadena(metrica.version), estado: cadena(metrica.estado) ?? undefined,
      uniones: lista(metrica.uniones) } : null,
    alcance: objeto(o.alcance),
    recibo: recibo && cadena(recibo.id) ? { id: String(recibo.id), firmado: Boolean(primero(recibo, 'firmado', 'signed')) } : null,
    ms: typeof o.ms === 'number' ? o.ms : null,
    coste_estimado: typeof o.coste_estimado === 'number' ? o.coste_estimado : null,
    avisos: lista<unknown>(o.avisos).map(String),
    verificacion: comprobaciones(primero(o, 'verificacion', 'verification')),
    confianza: confianza(primero(o, 'confianza', 'confidence', 'trust')),
    aclaracion: ac,
    seguimiento: lista<unknown>(primero(o, 'seguimiento', 'follow_ups', 'sugerencias')).map(String).filter(Boolean),
    motivo_rechazo: cadena(primero(o, 'motivo_rechazo', 'motivo_error')),
    codigo: cadena(primero(o, 'codigo', 'code')),
    parametros: params as Record<string, string | number> | null,
  }
}

function conversacion(v: unknown): Conversacion {
  const o = objeto(v) ?? {}
  const n = primero(o, 'preguntas', 'n_preguntas', 'turnos')
  return {
    id: String(o.id ?? ''), titulo: cadena(primero(o, 'titulo', 'title')), canal: cadena(o.canal),
    creada_en: cadena(primero(o, 'creada_en', 'created_at')),
    actualizada_en: cadena(primero(o, 'actualizada_en', 'updated_at', 'ultima_en')),
    preguntas: typeof n === 'number' ? n : Array.isArray(n) ? n.length : null,
  }
}

/**
 * La respuesta del motor dentro de NexusAssist (`POST /ai/chat` con `context_type: "analitica"`): `datos` es
 * `data.analitica` y `mensaje` el texto del turno (con la línea de fuente). `metrica` y `motor` vacíos (`{}`)
 * se quitan para no pintar una métrica o un motor sin nombre.
 */
export function respuestaDelChat(datos: unknown, mensaje: string | null | undefined, pregunta?: string | null): RespuestaAnalitica {
  const o = { ...(objeto(datos) ?? {}) }
  if (!cadena(objeto(o.metrica)?.clave)) delete o.metrica
  if (!cadena(objeto(o.motor)?.motor)) delete o.motor
  return normalizarRespuesta({ ...o, texto: mensaje ?? null, pregunta: pregunta ?? null })
}

/** Una conversación con sus turnos: cada turno trae la pregunta y la respuesta anidada o plana. */
/**
 * NexusAssist (30-11-2026, F5b): al restaurar una conversación guardada en modo «Preguntar a los datos», cada
 * respuesta del asistente recupera la respuesta del motor (tabla, gráfico, recibo) de su turno. Empareja por la
 * pregunta (la del usuario justo antes) y, si no coincide, por orden. Pura: no cambia los mensajes de entrada.
 */
export function emparejarTurnosDelMotor<M extends { role: string; content: string; analitica?: RespuestaAnalitica; pregunta?: string }>(
  mensajes: M[], turnos: Turno[],
): M[] {
  const libres = turnos.filter(tu => tu.respuesta)
  const usados = new Set<number>()
  const tomar = (pregunta: string): Turno | null => {
    const limpia = pregunta.trim()
    let i = libres.findIndex((tu, k) => !usados.has(k) && tu.pregunta.trim() === limpia)
    if (i < 0) i = libres.findIndex((_tu, k) => !usados.has(k))
    if (i < 0) return null
    usados.add(i)
    return libres[i]
  }
  return mensajes.map((m, i) => {
    const anterior = mensajes[i - 1]
    if (m.role !== 'assistant' || m.analitica || anterior?.role !== 'user') return m
    const turno = tomar(anterior.content)
    return turno?.respuesta ? { ...m, analitica: turno.respuesta, pregunta: anterior.content } : m
  })
}

export function normalizarConversacion(v: unknown): DetalleDeConversacion {
  const o = objeto(v) ?? {}
  const turnos = lista<Datos>(primero(o, 'turnos', 'preguntas', 'mensajes', 'turns')).map((t, i) => {
    const anidada = objeto(primero(t, 'respuesta', 'resultado', 'answer'))
    // 30-11-2026: el turno guardado lleva fuera de `respuesta` el gráfico, el motor, la verificación… y
    // dentro el texto y la tabla: se juntan (antes solo se leía lo de dentro y se perdían).
    const respuesta = normalizarRespuesta(anidada ? { ...t, ...anidada } : t)
    // El turno guardado puede no repetir su id ni su recibo dentro de `respuesta`: se completan.
    if (!respuesta.pregunta_id) respuesta.pregunta_id = cadena(primero(t, 'pregunta_id', 'id'))
    if (!respuesta.recibo && cadena(t.recibo_id)) respuesta.recibo = { id: String(t.recibo_id), firmado: false }
    return {
      id: String(primero(t, 'id', 'pregunta_id') ?? i), pregunta: String(primero(t, 'pregunta', 'question') ?? ''),
      fecha: cadena(primero(t, 'creada_en', 'created_at', 'fecha')), respuesta,
    }
  })
  return { ...conversacion(o), turnos }
}

/** Un evento del flujo SSE (`data: {…}`), con el `event:` como tipo si el JSON no lo trae. */
export function eventoDePregunta(datos: unknown, nombre?: string | null): EventoDePregunta | null {
  const o = objeto(datos)
  if (!o) return null
  const tipo = String(o.tipo ?? o.type ?? nombre ?? '')
  if (tipo === 'fase' || tipo === 'phase' || tipo === 'progreso') {
    return { tipo: 'fase', fase: String(o.fase ?? o.phase ?? o.nombre ?? ''), conversacion_id: cadena(o.conversacion_id) }
  }
  if (tipo === 'texto' || tipo === 'token') return { tipo: 'texto', texto: String(o.texto ?? o.text ?? '') }
  if (tipo === 'conversacion') return { tipo: 'conversacion', conversacion_id: String(o.conversacion_id ?? o.id ?? '') }
  if (tipo === 'respuesta' || tipo === 'aclaracion' || tipo === 'resultado' || tipo === 'done' || tipo === 'fin' || tipo === 'result') {
    const cuerpo = objeto(o.respuesta ?? o.resultado ?? o.result) ?? o
    return { tipo: 'respuesta', respuesta: normalizarRespuesta(cuerpo) }
  }
  if (tipo === 'error') {
    return { tipo: 'error', codigo: cadena(o.codigo ?? o.code), parametros: objeto(o.parametros ?? o.params) as Record<string, string | number> | null,
      mensaje: cadena(o.mensaje ?? o.message) }
  }
  return null
}

/**
 * Trocea lo recibido del flujo en bloques SSE (separados por línea en blanco o por líneas `data:` sueltas)
 * y devuelve los eventos completos y lo que queda a medias. Pura: la prueban los tests.
 */
export function partirSse(buffer: string): { eventos: EventoDePregunta[]; resto: string } {
  const eventos: EventoDePregunta[] = []
  const lineas = buffer.split(/\r?\n/)
  const resto = lineas.pop() ?? ''
  let nombre: string | null = null
  for (const linea of lineas) {
    if (!linea.trim()) { nombre = null; continue }
    if (linea.startsWith('event:')) { nombre = linea.slice(6).trim(); continue }
    if (!linea.startsWith('data:')) continue
    const crudo = linea.slice(5).trim()
    if (!crudo || crudo === '[DONE]') continue
    try {
      const e = eventoDePregunta(JSON.parse(crudo), nombre)
      if (e) eventos.push(e)
    } catch { /* accesorio: una línea que no es JSON se salta; el resto del flujo sigue llegando */ }
  }
  return { eventos, resto }
}

/** Error de la pregunta con código traducible (`err_srv.<codigo>` o `analitica.<codigo>`). */
export class ErrorDePregunta extends Error {
  codigo: string | null
  parametros: Record<string, string | number> | null
  constructor(codigo: string | null, mensaje: string | null, parametros: Record<string, string | number> | null = null) {
    super(mensaje ?? codigo ?? 'error')
    this.codigo = codigo
    this.parametros = parametros
  }
}

/**
 * Pregunta con streaming (SSE). Si la ruta de flujo no existe todavía (404/405), cae a la petición
 * normal; si tampoco existe, lanza `analitica_pregunta_no_disponible` (F2 sin desplegar).
 */
export async function preguntarEnFlujo(cuerpo: CuerpoDePregunta, onEvento: (e: EventoDePregunta) => void,
  signal?: AbortSignal): Promise<RespuestaAnalitica | null> {
  const resp = await apiStream(`${B}/preguntar/stream`, { body: cuerpo, signal })
  if (!resp.ok) {
    // Errores con código (`{detail, code, params}`, app/main.py): se traducen con `err_srv`.
    const err = await resp.json().catch(() => null) as { detail?: unknown; code?: string; codigo?: string; params?: unknown } | null
    const det = objeto(err?.detail)
    const codigo = cadena(det?.code ?? det?.codigo ?? err?.code ?? err?.codigo)
    const params = objeto(det?.params ?? err?.params) as Record<string, string | number> | null
    // Sin código y 404/405: la ruta de flujo no existe en este servidor; se prueba la petición normal.
    if ((resp.status === 404 || resp.status === 405) && !codigo) {
      try {
        const r = normalizarRespuesta(await D<unknown>(api.post(`${B}/preguntar`, cuerpo, { signal })))
        onEvento({ tipo: 'respuesta', respuesta: r })
        return r
      } catch (e) {
        const x = e as { response?: { status?: number; data?: { code?: string } } }
        if ((x?.response?.status === 404 || x?.response?.status === 405) && !x.response.data?.code) {
          throw new ErrorDePregunta('analitica_pregunta_no_disponible', null)
        }
        throw e
      }
    }
    throw new ErrorDePregunta(codigo, typeof err?.detail === 'string' ? err.detail : null, params)
  }
  if (!resp.body) throw new ErrorDePregunta('analitica_sin_flujo', null)
  const lector = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  let final: RespuestaAnalitica | null = null
  for (;;) {
    const { done, value } = await lector.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const { eventos, resto } = partirSse(buf)
    buf = resto
    for (const e of eventos) {
      if (e.tipo === 'respuesta') final = e.respuesta
      onEvento(e)
    }
  }
  if (buf.trim()) for (const e of partirSse(`${buf}\n`).eventos) { if (e.tipo === 'respuesta') final = e.respuesta; onEvento(e) }
  return final
}

/** Periodo de «¿Por qué ha cambiado?»: fechas ISO (`YYYY-MM-DD`). */
export interface PeriodoDeCambio { start: string; end: string }
/** Respuesta de `POST /metricas/{clave}/explicar` (`explicar/cambio.py`, docs/MOTOR_ANALITICO.md §11.10). */
export interface ExplicacionDeCambio {
  metrica: MetricaDeRespuesta; periodo_a: Partial<PeriodoDeCambio>; periodo_b: Partial<PeriodoDeCambio>; dimension: string | null
  /** §18.7: la etiqueta de negocio de la dimensión (la cabecera; `dimension` es la clave técnica). */
  dimension_etiqueta?: string | null
  resumen: { total_a: number; total_b: number; diferencia: number; variacion_pct: number | null; aditiva: boolean }
  /** `[valor|total, periodo_a, periodo_b, diferencia, aporte_pct]`; `aporte_pct` es `null` si no es aditiva. */
  columnas: string[]; filas: Array<[string, number, number, number, number | null]>; truncado: boolean
  motor: OrigenDelMotor | null; recibo: ReciboCorto | null; recibos: ReciboCorto[]; avisos: string[]; ms: number | null
}
export type TipoDeEjemplo = 'validada' | 'correccion' | 'certificada'
/** Un ejemplo del banco (`GET /preguntas/ejemplos`, `analitica.catalogo`; 30-11-2026, §17.1). */
export interface EjemploValidado {
  id: string; pregunta: string; plan: Datos | null; sql: string | null; tipo: TipoDeEjemplo; activa: boolean
  origen: 'motor' | 'ask_data' | string; usos: number; validada_por: string | null; validada_por_nombre: string | null
  creado_en: string | null; ultimo_uso_en: string | null
}
export interface FiltroDeEjemplos {
  activa?: boolean; tipo?: TipoDeEjemplo; origen?: string; texto?: string; page?: number; page_size?: number
}
export interface PaginaDeEjemplos { items: EjemploValidado[]; total: number; page: number; page_size: number }

// ── Cliente ─────────────────────────────────────────────────────────────────

export const analiticaApi = {
  // Métricas (F1)
  metricas: (estado?: string, categoria?: string) =>
    D<Metrica[]>(api.get(`${B}/metricas`, { params: { estado: estado || undefined, categoria: categoria || undefined } })),
  metrica: (clave: string) => D<Metrica>(api.get(`${B}/metricas/${encodeURIComponent(clave)}`)),
  // `canal`: `panel` para las teselas de DashKit (auditoría propia, 30-11-2026); por defecto `api`.
  consultar: (clave: string, consulta: ConsultaMetrica, preferencia: Preferencia = 'auto', pregunta?: string, canal: 'api' | 'panel' = 'api') =>
    D<unknown>(api.post(`${B}/metricas/${encodeURIComponent(clave)}/consultar`, { consulta, preferencia, pregunta, canal }))
      .then(normalizarRespuesta),
  crearMetrica: (d: Datos) => D<Metrica>(api.post(`${B}/metricas`, d)),
  editarMetrica: (clave: string, d: Datos) => D<Metrica>(api.put(`${B}/metricas/${encodeURIComponent(clave)}`, d)),
  ensayar: (clave: string) => D<Datos>(api.post(`${B}/metricas/${encodeURIComponent(clave)}/ensayar`)),
  certificar: (clave: string) => D<Datos>(api.post(`${B}/metricas/${encodeURIComponent(clave)}/certificar`)),
  retirar: (clave: string) => D<Datos>(api.post(`${B}/metricas/${encodeURIComponent(clave)}/retirar`)),
  consultaSql: (sql: string, pregunta?: string, preferencia: Preferencia = 'auto') =>
    D<unknown>(api.post(`${B}/consulta-sql`, { sql, pregunta, preferencia })).then(normalizarRespuesta),
  // Capa semántica (F1)
  entidades: () => D<Entidad[]>(api.get(`${B}/catalogo/entidades`)),
  editarEntidad: (clave: string, d: Datos) => D<Entidad>(api.put(`${B}/catalogo/entidades/${encodeURIComponent(clave)}`, d)),
  editarColumna: (clave: string, columna: string, d: Datos) =>
    D<Columna>(api.put(`${B}/catalogo/entidades/${encodeURIComponent(clave)}/columnas/${encodeURIComponent(columna)}`, d)),
  glosario: () => D<Termino[]>(api.get(`${B}/catalogo/glosario`)),
  crearTermino: (d: Datos) => D<Termino>(api.post(`${B}/catalogo/glosario`, d)),
  editarTermino: (id: string, d: Datos) => D<Termino>(api.put(`${B}/catalogo/glosario/${id}`, d)),
  borrarTermino: (id: string) => D<{ id: string }>(api.delete(`${B}/catalogo/glosario/${id}`)),
  relaciones: () => D<Relacion[]>(api.get(`${B}/catalogo/relaciones`)),
  crearRelacion: (d: Datos) => D<Relacion>(api.post(`${B}/catalogo/relaciones`, d)),
  activarRelacion: (id: string, activa: boolean) => D<Relacion>(api.put(`${B}/catalogo/relaciones/${id}`, { activa })),
  // Recibos, auditoría y almacén (F1)
  recibo: (id: string) => D<Recibo>(api.get(`${B}/recibos/${id}`)),
  verificarRecibo: (id: string) => D<Recibo>(api.post(`${B}/recibos/${id}/verificar`)),
  auditoria: (f: Datos) => D<PaginaDeAuditoria>(api.get(`${B}/auditoria`, { params: f })),
  almacen: () => D<EstadoDelAlmacen>(api.get(`${B}/almacen/estado`)),
  cargarAlmacen: (completa: boolean) => D<Datos>(api.post(`${B}/almacen/cargar`, { completa })),
  // Flujo de la pregunta (F2)
  preguntar: (cuerpo: CuerpoDePregunta) => D<unknown>(api.post(`${B}/preguntar`, cuerpo)).then(normalizarRespuesta),
  preguntarEnFlujo,
  conversaciones: () => D<unknown>(api.get(`${B}/conversaciones`))
    .then(v => lista<unknown>(Array.isArray(v) ? v : objeto(v)?.items).map(conversacion)),
  conversacion: (id: string) => D<unknown>(api.get(`${B}/conversaciones/${id}`)).then(normalizarConversacion),
  borrarConversacion: (id: string) => D<unknown>(api.delete(`${B}/conversaciones/${id}`)),
  valorar: (preguntaId: string, valor: 1 | -1, comentario?: string) =>
    D<unknown>(api.post(`${B}/preguntas/${preguntaId}/valorar`, { valor, comentario: comentario || undefined })),
  // «¿Por qué ha cambiado?» (`analitica.metricas`) y guardar como ejemplo (`analitica.catalogo`)
  explicar: (clave: string, periodoA: PeriodoDeCambio, periodoB: PeriodoDeCambio, dimension?: string, preferencia: Preferencia = 'auto') =>
    D<ExplicacionDeCambio>(api.post(`${B}/metricas/${encodeURIComponent(clave)}/explicar`,
      { periodo_a: periodoA, periodo_b: periodoB, dimension: dimension || undefined, preferencia })),
  guardarEjemplo: (preguntaId: string, tipo: TipoDeEjemplo = 'validada') =>
    D<Datos>(api.post(`${B}/preguntas/${preguntaId}/ejemplo`, { tipo })),
  // Banco de ejemplos validados (`analitica.catalogo`; pestaña «Ejemplos» de `/metricas/catalogo`)
  ejemplos: (f: FiltroDeEjemplos = {}) => D<PaginaDeEjemplos>(api.get(`${B}/preguntas/ejemplos`, { params: f })),
  activarEjemplo: (id: string, activa: boolean) => D<Datos>(api.put(`${B}/preguntas/ejemplos/${id}`, { activa })),
}

// ── Generador único de informes (30-11-2026, D4; docs/MOTOR_ANALITICO.md §15.1) ─────────────────
// `/analitica/informes` (app/api/v1/endpoints/analitica_informes.py). Un informe es una lista de BLOQUES y
// cada bloque es una métrica del catálogo con su consulta (dimensiones, periodo relativo, grano, límite).
// Se ejecuta por el camino gobernado del motor: alcance, certificación, auditoría y recibo por bloque.
// Sustituye a `reportBuilderApi` (`/reports/*`), `biReportBuilderV2Api` (`/bi/reports/v2/*`) y los presets
// de `/bi/intelligence/reports/*`. Ver y ejecutar: `analitica.metricas` + `informes.usar`; guardar y
// borrar: `informes.gestionar`; exportar: además `exportar.usar`.

export const PERIODOS_DE_INFORME = ['sin_periodo', 'mes_en_curso', 'ultimos_3_meses', 'ultimos_12_meses', 'proximas_12_semanas'] as const
export type PeriodoDeInforme = typeof PERIODOS_DE_INFORME[number]
export const CATEGORIAS_DE_INFORME = ['direccion', 'finanzas', 'comercial', 'entrega', 'operaciones', 'recursos', 'personas',
  'service_desk', 'panel', 'otros'] as const
export type CategoriaDeInforme = typeof CATEGORIAS_DE_INFORME[number]
export const ORIGENES_DE_INFORME = ['sistema', 'empresa', 'propio', 'compartido'] as const
export type OrigenDeInforme = typeof ORIGENES_DE_INFORME[number]
export const FORMATOS_DE_INFORME = ['csv', 'xlsx', 'pdf'] as const
export type FormatoDeInforme = typeof FORMATOS_DE_INFORME[number]
/** Tope de bloques por informe (`informes.MAX_BLOQUES`): cada bloque es una consulta auditada. */
export const MAX_BLOQUES_DE_INFORME = 12

export interface BloqueDeInforme {
  metrica: string; dimensiones: string[]; periodo: PeriodoDeInforme; grano?: typeof GRANOS[number] | null
  /** 0 = el máximo de la empresa. */
  limite: number
  /** Filtros guardados (`FiltroDeConsulta`); la pantalla los conserva sin editarlos. */
  filtros?: Datos[]
}

export interface Informe {
  /** `null` en un informe de sistema sin personalizar. */
  id: string | null; clave: string; alias: string[]; nombre: string; nombre_i18n: I18n; descripcion: string
  categoria: string; grafico: string; bloques: BloqueDeInforme[]; origen: OrigenDeInforme; is_public: boolean
  editable: boolean
  /** Traído por la migración de un constructor anterior: hay que revisar sus bloques. */
  revisar: boolean
  diseno?: unknown; creado_por?: string | null; created_at?: string | null
}

/** Cuerpo de `POST`/`PUT /analitica/informes`. Con `clave` de un informe de sistema guarda la personalización. */
export interface CuerpoDeInforme {
  clave?: string | null; nombre: string; descripcion: string; categoria: string; grafico: string; is_public: boolean
  bloques: BloqueDeInforme[]
}

export interface ErrorDeBloque { code: string; params: Record<string, string | number> }

/** Un bloque ejecutado: el resultado de la consulta gobernada o, si el motor no lo sirve, su `error`. */
export interface BloqueEjecutado {
  metrica: string; etiqueta: string; columnas: string[]; filas: unknown[][]; truncado: boolean
  /** §18.7: cabecera de negocio de cada columna (idioma de quien mira, con su unidad). */
  etiquetas?: Record<string, string>
  motor: OrigenDelMotor | null; version: string | null; recibo: ReciboCorto | null; pregunta_id: string | null
  avisos: string[]; error: ErrorDeBloque | null
}
export interface InformeEjecutado { informe: Informe; bloques: BloqueEjecutado[] }

/**
 * El bloque como respuesta del motor, para pintarlo con `RespuestaAnalitica` (gráfico, tabla, origen del dato
 * y recibo). Con el gráfico `table` del informe solo hay tabla; con otro, se usa de preferido.
 */
export function respuestaDeBloque(b: BloqueEjecutado, grafico?: string | null): RespuestaAnalitica {
  return normalizarRespuesta({
    columnas: b.columnas, etiquetas: b.etiquetas ?? {}, filas: b.filas, truncado: b.truncado, motor: b.motor, recibo: b.recibo,
    pregunta_id: b.pregunta_id, avisos: b.avisos, estado: b.filas.length ? 'ok' : 'vacio',
    metrica: { clave: b.metrica, version: b.version, grafico_defecto: grafico ?? null },
    ...(grafico === 'table' ? { grafico: { tipo: 'table' } } : {}),
  })
}

const BI = `${B}/informes`
const ruta = (clave: string) => `${BI}/${encodeURIComponent(clave)}`

export const informesApi = {
  listar: () => D<Informe[]>(api.get(BI)),
  ver: (clave: string) => D<Informe>(api.get(ruta(clave))),
  crear: (cuerpo: CuerpoDeInforme) => D<Informe>(api.post(BI, cuerpo)),
  cambiar: (id: string, cuerpo: CuerpoDeInforme) => D<Informe>(api.put(ruta(id), cuerpo)),
  borrar: (id: string) => D<{ ok: boolean; id: string }>(api.delete(ruta(id))),
  ejecutar: (clave: string) => D<InformeEjecutado>(api.post(`${ruta(clave)}/ejecutar`)),
  exportar: (clave: string, formato: FormatoDeInforme) =>
    api.post(`${ruta(clave)}/exportar`, null, { params: { formato }, responseType: 'blob' }).then(r => r.data as Blob),
}
