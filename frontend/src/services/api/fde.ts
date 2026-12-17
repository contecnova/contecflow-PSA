/**
 * services/api/fde.ts — Contecflow para FDE (PENDIENTE 75, docs/FDE.md). API: `/fde` (app/api/v1/endpoints/fde.py).
 *
 * Capacidades: `fde.trabajo` (internos: cuentas asignadas, despliegues, valor, campo, activos, datos, agenda y
 * carrera) y `fde.gestionar` (dirección y PM: asignaciones, todas las cuentas, necesidades y preparar el perfil).
 * Las fichas van por su código (`DSP-0001`, `VAL-0001`…); los ids solo viajan, nunca se pintan. El interceptor de
 * `_core` desenvuelve `{ data, meta }`: `r.data` es el contenido.
 */
import api from './_core'

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/fde'

// ── Catálogos (las tuplas de app/models/fde.py) ──────────────────────────────
export const PAPELES = ['lider', 'fde', 'apoyo'] as const
export const ENTORNOS = ['dev', 'pre', 'pro', 'otro'] as const
export const ALOJAMIENTOS = ['nube_propia', 'nube_cliente', 'local'] as const
export const ESTADOS_DE_DESPLIEGUE = ['activo', 'degradado', 'caido', 'retirado'] as const
export const ESTADOS_DE_RESULTADO = ['propuesto', 'en_curso', 'conseguido', 'no_conseguido', 'cancelado'] as const
export const FUENTES_DE_MEDICION = ['manual', 'bi', 'integracion'] as const
export const ESTADOS_DE_NECESIDAD = ['abierta', 'aceptada', 'descartada', 'entregada'] as const
export const URGENCIAS = ['baja', 'media', 'alta', 'critica'] as const
export const TIPOS_DE_ACTIVO = ['conector', 'script', 'transformacion', 'plantilla_despliegue', 'prompt', 'cuadro_bi', 'otro'] as const
export const ESTADOS_DE_ACTIVO = ['borrador', 'validado', 'obsoleto'] as const
export const FASES = ['acceso_pedido', 'acceso_concedido', 'conectada', 'calidad_revisada', 'mapeo_hecho', 'validada_por'] as const
export const RESULTADOS_DE_CALIDAD = ['ok', 'con_reservas', 'ko'] as const
export const MODALIDADES = ['in_situ', 'remoto'] as const
export const PRIORIDADES = ['low', 'medium', 'high', 'critical'] as const
export const COMPONENTES_DE_SALUD = ['uso', 'incidencias', 'sla', 'nps', 'uat', 'valor', 'hitos', 'riesgos'] as const

export type Papel = typeof PAPELES[number]
export type Entorno = typeof ENTORNOS[number]
export type Alojamiento = typeof ALOJAMIENTOS[number]
export type EstadoDespliegue = typeof ESTADOS_DE_DESPLIEGUE[number]
export type EstadoResultado = typeof ESTADOS_DE_RESULTADO[number]
export type FuenteMedicion = typeof FUENTES_DE_MEDICION[number]
export type EstadoNecesidad = typeof ESTADOS_DE_NECESIDAD[number]
export type Urgencia = typeof URGENCIAS[number]
export type TipoActivo = typeof TIPOS_DE_ACTIVO[number]
export type EstadoActivo = typeof ESTADOS_DE_ACTIVO[number]
export type Fase = typeof FASES[number]
export type ResultadoCalidad = typeof RESULTADOS_DE_CALIDAD[number]
export type Modalidad = typeof MODALIDADES[number]
export type Prioridad = typeof PRIORIDADES[number]
export type ComponenteSalud = typeof COMPONENTES_DE_SALUD[number]
export type ColorSalud = 'verde' | 'ambar' | 'rojo' | 'sin_datos'

// ── Cuentas y salud ──────────────────────────────────────────────────────────
export interface MedidaDeSalud {
  value: number | null; peso: number; peso_efectivo: number; con_datos: boolean
  /** Detalle de cada componente (abiertas, sesiones, vencidos…): se pintan solo los números con etiqueta conocida. */
  [detalle: string]: unknown
}
export interface Salud {
  puntuacion: number | null; color: ColorSalud; con_datos: boolean; cobertura: number
  componentes: Partial<Record<ComponenteSalud, MedidaDeSalud>>
}
export interface SaludConTendencia extends Salud {
  tendencia: { mes: string; puntuacion: number | null; color: ColorSalud }[]
}
export interface IndicadoresDeValor {
  resultados: number; vivos: number; conseguidos: number; pct_objetivos_cumplidos: number | null
  dias_hasta_primer_valor: number | null; ahorro_anual: number; coste_proyectos: number
  roi_estimado_pct: number | null; progreso_medio: number | null
}
export interface Cuenta {
  client_id: string; cliente: string; papel: Papel | null
  equipo: { usuario: string; papel: Papel }[]
  salud: Salud; valor: IndicadoresDeValor
  despliegues: { codigo: string; nombre: string; entorno: Entorno; estado: EstadoDespliegue; version: string | null }[]
  uat_pendiente: number; incidencias: { abiertas: number; sla_en_riesgo: number }
  siguiente_hito: { nombre: string; fecha: string | null; proyecto: string; proyecto_nombre: string; vencido: boolean; ruta: string } | null
  horas_mes: number; mis_horas_mes: number
  peticiones: { abiertas: number; de_campo: number }
  incorporacion: { fuentes: number; avance: number | null; validadas: number }
  proyectos: { codigo: string; nombre: string; ruta: string }[]
  rutas: { cliente: string; uat: string; incidencias: string; horas: string; peticiones: string }
}
export interface Cuentas { puede_gestionar: boolean; todas: boolean; cuentas: Cuenta[] }

export interface Asignacion {
  id: string; user_id: string; usuario: string | null; client_id: string; cliente: string | null
  papel: Papel; desde: string; hasta: string | null; vigente: boolean
}
export interface AsignacionIn { user_id: string; client_id: string; papel: Papel; desde?: string | null; hasta?: string | null }

// ── Despliegues ──────────────────────────────────────────────────────────────
export interface Despliegue {
  id: string; codigo: string; nombre: string; client_id: string; cliente: string | null
  entorno: Entorno; alojamiento: Alojamiento | null; region: string | null; version: string | null; url: string | null
  estado: EstadoDespliegue; responsable_user_id: string | null; responsable: string | null
  repositorio: string | null; tiene_credenciales: boolean; actualizado: string | null
}
export interface HitoDeHistorial {
  origen: 'git' | 'auditoria'; fecha: string | null; version: string | null
  estado?: string | null; url?: string | null; anterior?: string | null; por?: string | null
}
export interface FichaDespliegue extends Despliegue {
  configuracion: Record<string, unknown> | null; credenciales_ref: string | null; entorno_git: string | null
  integraciones: { id: string; nombre: string; activa: boolean; ultima_sincronizacion: string | null; estado: string | null }[]
  runbook: string | null; runbook_kb: { id: string; codigo: string; titulo: string } | null
  historial: HitoDeHistorial[]
}
export interface DespliegueIn {
  client_id?: string; nombre?: string; entorno?: Entorno; alojamiento?: Alojamiento; region?: string | null
  version?: string | null; url?: string | null; estado?: EstadoDespliegue; responsable_user_id?: string | null
  configuracion?: Record<string, unknown> | null; credenciales_ref?: string | null; repositorio?: string | null
  entorno_git?: string | null; integraciones?: string[]; runbook?: string | null; runbook_kb_id?: string | null
}

// ── Valor ────────────────────────────────────────────────────────────────────
export interface Medicion { fecha: string; valor: number; fuente: FuenteMedicion; nota: string | null }
export interface Resultado {
  codigo: string; client_id: string; indicador: string; unidad: string | null
  proyecto: { codigo: string; nombre: string } | null
  valor_partida: number | null; objetivo: number | null; fecha_comprometida: string | null
  estado: EstadoResultado; responsable_contacto_id: string | null; responsable: string | null
  ahorro_anual: number | null; publicado_en_portal: boolean
  ultima: { fecha: string; valor: number; fuente: FuenteMedicion } | null
  progreso: number | null; n_mediciones: number; mediciones: Medicion[]
}
export interface Valor { resultados: Resultado[]; indicadores: IndicadoresDeValor }
export interface ResultadoIn {
  client_id?: string; proyecto?: string | null; indicador?: string; unidad?: string | null
  valor_partida?: number | null; objetivo?: number | null; fecha_comprometida?: string | null
  estado?: EstadoResultado; responsable_contacto_id?: string | null; ahorro_anual?: number | null
  publicado_en_portal?: boolean
}
export interface MedicionIn { fecha?: string | null; valor: number; fuente: FuenteMedicion; nota?: string | null }

// ── Del campo al producto ────────────────────────────────────────────────────
export interface Peticion {
  id: string; codigo: string; titulo: string; estado: string; prioridad: Prioridad | null; origen: string | null
  project_id?: string | null; proyecto: string | null; proyecto_nombre: string | null; client_id: string | null; cliente: string | null
  descripcion?: string | null; justificacion?: string | null; area?: string | null
  creada: string | null
}
export interface PeticionIn {
  client_id: string; proyecto?: string | null; titulo: string; descripcion: string
  justificacion?: string | null; area?: string | null; prioridad: Prioridad
}
export interface Necesidad {
  codigo: string; titulo: string; descripcion: string | null; estado: EstadoNecesidad; urgencia: Urgencia
  epica: { id: string; titulo: string; proyecto: string; estado: string; ruta: string } | null
  peticiones: Peticion[]
  peso: { valor: number; clientes: number; ingresos_12m: number; factor_urgencia: number }
  creada: string | null
}
export interface NecesidadIn { titulo?: string; descripcion?: string | null; urgencia?: Urgencia; peticiones?: string[] }
export interface DecisionIn { estado: EstadoNecesidad; epica_id?: string | null; proyecto?: string | null }
export interface Parches {
  tareas: { codigo: string; titulo: string; estado: string }[]
  prs: { id: string; repositorio: string; numero: number; titulo: string; estado: string; url: string | null }[]
}

// ── Activos reutilizables ────────────────────────────────────────────────────
export interface UsoDeActivo {
  id: string; client_id: string; cliente: string | null; despliegue: string | null; version_usada: string | null; desde: string | null
}
export interface Activo {
  codigo: string; nombre: string; tipo: TipoActivo; descripcion: string | null; repositorio: string | null
  version: string | null; autor: string | null; estado: EstadoActivo; usos: UsoDeActivo[]; clientes: number
  actualizado: string | null
}
export interface ActivoIn {
  nombre?: string; tipo?: TipoActivo; descripcion?: string | null; repositorio?: string | null
  version?: string | null; estado?: EstadoActivo
}
export interface UsoIn { client_id: string; despliegue?: string | null; version_usada?: string | null; desde?: string | null }

// ── Incorporación de datos ───────────────────────────────────────────────────
export interface FaseDeFuente {
  fase: Fase; hecha: boolean; fecha: string | null; por: string | null; contacto: string | null
  resultado: ResultadoCalidad | null; notas: string | null
}
export interface Fuente {
  codigo: string; nombre: string; client_id: string; responsable_contacto_id: string | null; responsable: string | null
  despliegue?: { codigo: string; nombre: string } | null; fases: FaseDeFuente[]; siguiente: Fase | null; avance: number
}
export interface FuenteIn { client_id?: string; nombre?: string; responsable_contacto_id?: string | null; despliegue?: string | null }
export interface FaseIn {
  fase: Fase; fecha?: string | null; resultado?: ResultadoCalidad | null; contacto_id?: string | null
  notas?: string | null; deshacer?: boolean
}

// ── Agenda de campo ──────────────────────────────────────────────────────────
export interface Estancia {
  codigo: string; user_id: string; usuario: string | null; client_id: string; cliente: string | null
  desde: string; hasta: string; modalidad: Modalidad; ubicacion: string | null; notas: string | null
}
export interface FichaEstancia extends Estancia {
  gastos: { codigo: string; fecha: string | null; descripcion: string | null; importe: number; moneda: string; estado: string; por_viaje: boolean }[]
  total_gastos: number
  ausencias: { desde: string; hasta: string; estado: string }[]
}
export interface EstanciaIn {
  user_id?: string | null; client_id?: string; desde?: string; hasta?: string; modalidad?: Modalidad
  ubicacion?: string | null; notas?: string | null
}
export interface FiltroEstancias { desde?: string; hasta?: string; client_id?: string; user_id?: string }

// ── Carrera ──────────────────────────────────────────────────────────────────
export interface Carrera {
  competencias: { nombre: string; descripcion: string | null; nivel: string | null }[]
  cursos: { titulo: string; horas: number | null; estado: string | null }[]
  evaluacion: { nombre: string; estado: string }[]
  mis_evaluaciones: number; preparado: boolean
  rutas: { competencias: string; formacion: string; evaluaciones: string }
}
/** Cuántas piezas creó cada paso (0 = ya estaba); `rol_y_menu` es null sin `org.administrar`. */
export interface PerfilPreparado { competencias: number; cursos: number; evaluacion: number; rol_y_menu: number | null }

/** Claves de React Query (todo lo de FDE cuelga de `['fde']`). */
export const CLAVES_FDE = {
  todo: ['fde'] as const,
  cuentas: (todas: boolean) => ['fde', 'cuentas', todas] as const,
  salud: (clientId: string) => ['fde', 'salud', clientId] as const,
  asignaciones: ['fde', 'asignaciones'] as const,
  despliegues: (clientId: string, retirados: boolean) => ['fde', 'despliegues', clientId, retirados] as const,
  despliegue: (codigo: string) => ['fde', 'despliegue', codigo] as const,
  valor: (clientId: string) => ['fde', 'valor', clientId] as const,
  peticiones: (clientId: string, origen: string) => ['fde', 'peticiones', clientId, origen] as const,
  necesidades: (estado: string) => ['fde', 'necesidades', estado] as const,
  parches: (clientId: string) => ['fde', 'parches', clientId] as const,
  activos: (q: string, tipo: string, estado: string) => ['fde', 'activos', q, tipo, estado] as const,
  incorporacion: (clientId: string) => ['fde', 'incorporacion', clientId] as const,
  estancias: (f: FiltroEstancias) => ['fde', 'estancias', f] as const,
  estancia: (codigo: string) => ['fde', 'estancia', codigo] as const,
  carrera: ['fde', 'carrera'] as const,
}

const sinVacios = (f: object) => Object.fromEntries(Object.entries(f).filter(([, v]) => v !== '' && v != null))

export const fdeApi = {
  cuentas: (todas = false) => D<Cuentas>(api.get(`${B}/cuentas`, { params: { todas } })),
  salud: (clientId: string) => D<SaludConTendencia>(api.get(`${B}/cuentas/${clientId}/salud`)),

  asignaciones: (f: { client_id?: string; vigentes?: boolean } = {}) =>
    D<Asignacion[]>(api.get(`${B}/asignaciones`, { params: sinVacios(f) })),
  asignar: (d: AsignacionIn) => D<Asignacion>(api.post(`${B}/asignaciones`, d)),
  terminar: (id: string, hasta?: string | null) => D<Asignacion>(api.post(`${B}/asignaciones/${id}/terminar`, { hasta: hasta || null })),

  despliegues: (f: { client_id?: string; retirados?: boolean } = {}) =>
    D<Despliegue[]>(api.get(`${B}/despliegues`, { params: sinVacios(f) })),
  despliegue: (codigo: string) => D<FichaDespliegue>(api.get(`${B}/despliegues/${codigo}`)),
  crearDespliegue: (d: DespliegueIn) => D<FichaDespliegue>(api.post(`${B}/despliegues`, d)),
  cambiarDespliegue: (codigo: string, d: DespliegueIn) => D<FichaDespliegue>(api.patch(`${B}/despliegues/${codigo}`, d)),

  valor: (clientId: string) => D<Valor>(api.get(`${B}/valor`, { params: { client_id: clientId } })),
  crearResultado: (d: ResultadoIn) => D<Resultado>(api.post(`${B}/valor`, d)),
  cambiarResultado: (codigo: string, d: ResultadoIn) => D<Resultado>(api.patch(`${B}/valor/${codigo}`, d)),
  medir: (codigo: string, d: MedicionIn) => D<Resultado>(api.post(`${B}/valor/${codigo}/mediciones`, d)),

  peticiones: (f: { client_id?: string; origen?: string; sin_necesidad?: boolean } = {}) =>
    D<Peticion[]>(api.get(`${B}/peticiones`, { params: sinVacios(f) })),
  crearPeticion: (d: PeticionIn) => D<Peticion>(api.post(`${B}/peticiones`, d)),
  necesidades: (estado?: string) => D<Necesidad[]>(api.get(`${B}/necesidades`, { params: sinVacios({ estado }) })),
  crearNecesidad: (d: NecesidadIn) => D<Necesidad>(api.post(`${B}/necesidades`, d)),
  cambiarNecesidad: (codigo: string, d: NecesidadIn) => D<Necesidad>(api.patch(`${B}/necesidades/${codigo}`, d)),
  quitarPeticion: (codigo: string, peticion: string) => D<Necesidad>(api.delete(`${B}/necesidades/${codigo}/peticiones/${peticion}`)),
  decidir: (codigo: string, d: DecisionIn) => D<Necesidad>(api.post(`${B}/necesidades/${codigo}/decision`, d)),
  parches: (clientId: string) => D<Parches>(api.get(`${B}/cuentas/${clientId}/parches`)),
  marcarTarea: (codigo: string, solo: boolean) => D<unknown>(api.put(`${B}/parches/tareas/${codigo}`, { solo_para_cliente: solo })),
  marcarPr: (id: string, solo: boolean) => D<unknown>(api.put(`${B}/parches/prs/${id}`, { solo_para_cliente: solo })),

  activos: (f: { q?: string; tipo?: string; estado?: string } = {}) => D<Activo[]>(api.get(`${B}/activos`, { params: sinVacios(f) })),
  crearActivo: (d: ActivoIn) => D<Activo>(api.post(`${B}/activos`, d)),
  cambiarActivo: (codigo: string, d: ActivoIn) => D<Activo>(api.patch(`${B}/activos/${codigo}`, d)),
  anotarUso: (codigo: string, d: UsoIn) => D<Activo>(api.post(`${B}/activos/${codigo}/usos`, d)),
  quitarUso: (codigo: string, usoId: string) => D<Activo>(api.delete(`${B}/activos/${codigo}/usos/${usoId}`)),

  fuentes: (clientId: string) => D<Fuente[]>(api.get(`${B}/incorporacion`, { params: { client_id: clientId } })),
  crearFuente: (d: FuenteIn) => D<Fuente>(api.post(`${B}/incorporacion`, d)),
  cambiarFuente: (codigo: string, d: FuenteIn) => D<Fuente>(api.patch(`${B}/incorporacion/${codigo}`, d)),
  marcarFase: (codigo: string, d: FaseIn) => D<Fuente>(api.post(`${B}/incorporacion/${codigo}/fases`, d)),

  estancias: (f: FiltroEstancias = {}) => D<Estancia[]>(api.get(`${B}/estancias`, { params: sinVacios(f) })),
  estancia: (codigo: string) => D<FichaEstancia>(api.get(`${B}/estancias/${codigo}`)),
  crearEstancia: (d: EstanciaIn) => D<Estancia>(api.post(`${B}/estancias`, d)),
  cambiarEstancia: (codigo: string, d: EstanciaIn) => D<Estancia>(api.patch(`${B}/estancias/${codigo}`, d)),
  borrarEstancia: (codigo: string) => D<{ ok: boolean }>(api.delete(`${B}/estancias/${codigo}`)),

  carrera: () => D<Carrera>(api.get(`${B}/carrera`)),
  prepararPerfil: () => D<PerfilPreparado>(api.post(`${B}/perfil/preparar`)),
}
