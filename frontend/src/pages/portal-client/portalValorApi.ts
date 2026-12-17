/**
 * Portal de valor (PENDIENTE 76, bloques 1-4; docs/portal/PORTAL_DE_VALOR.md): llamadas del portal a
 * `/portal/valor/*` (app/api/v1/endpoints/portal_valor.py) y sus tipos. Todo va por código (INF-, APC-, número de
 * factura, FR-…); los ids solo viajan (la propuesta del asistente) y nunca se pintan.
 */
import { CLIENT_API } from './portalClientContext'

const B = '/portal/valor'
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)

export const CLAVES_PV = {
  portada: ['portal-valor', 'portada'] as const,
  informes: ['portal-valor', 'informes'] as const,
  destinatarios: ['portal-valor', 'destinatarios'] as const,
  aprobaciones: ['portal-valor', 'aprobaciones'] as const,
  facturas: ['portal-valor', 'facturas'] as const,
  estado: ['portal-valor', 'estado'] as const,
  proyecto: ['portal-valor', 'proyecto'] as const,
  votaciones: ['portal-valor', 'votaciones'] as const,
}

export type Semaforo = 'verde' | 'ambar' | 'rojo' | 'mantenimiento'
export interface ProyectoRef { codigo: string; nombre: string }

export interface ResultadoDeValor {
  codigo: string; indicador: string; unidad: string | null; estado: string
  valor_partida: number | null; objetivo: number | null; real: number | null; fecha_real: string | null
  fecha_comprometida: string | null; progreso: number | null; ahorro_anual: number | null
  serie: { fecha: string; valor: number }[]
}
export interface Portada {
  indicadores: {
    resultados: number; conseguidos: number; pct_objetivos_cumplidos: number | null
    dias_hasta_primer_valor: number | null; fecha_primer_valor: string | null
    ahorro_anual: number | null; roi_pct: number | null; moneda: string | null
  }
  resultados: ResultadoDeValor[]
  pendiente: { aprobaciones: number; facturas: number | null; semaforo: Semaforo | null; ultimo_informe: { codigo: string; periodo: string } | null }
}

export interface Informe {
  codigo: string; periodo: string; estado: string; motor: string | null; idioma: string | null
  generado_at: string | null; publicado_at: string | null; enviado_at: string | null; enviados: number
  datos: Record<string, unknown>; texto?: string
}
export interface Destinatario { email: string; nombre: string | null }

export interface Aprobacion {
  codigo: string; tipo: string; titulo: string; descripcion: string | null; importe: number | null; moneda: string | null
  estado: string; fecha_limite: string | null; creada: string | null; decidida: string | null; nota: string | null
  firma: { nombre?: string; cargo?: string; fecha?: string; huella?: string } | null
  proyecto: ProyectoRef | null; con_documento: boolean; puede_decidir: boolean
}
export interface DecisionIn { decision: 'aprobar' | 'rechazar'; nombre: string; cargo?: string | null; nota?: string | null; acepto: true }

export interface Factura {
  numero: string; proyecto: ProyectoRef | null; total: number | null; impuestos: number | null; base: number | null
  moneda: string | null; emitida: string | null; vence: string | null; pagada: string | null
  cobro: 'pendiente' | 'vencida' | 'pagada' | 'rectificada' | 'saldada' | 'por_devolver'; dias_vencida: number; pago_en_curso: boolean
  por_cobrar: number | null; rectifica: string | null
}
export interface Facturas {
  facturas: Factura[]
  resumen: { moneda: string | null; pendiente: number; vencido: number; pagado_anio: number }[]
  prevision: { hito: string; proyecto: ProyectoRef; importe: number | null; moneda: string | null; fecha: string | null; cumplido: boolean }[]
  pago_online: boolean; pasarela: string | null
}

export interface Mantenimiento {
  nombre: string; inicio: string | null; fin: string | null; impacto: string | null; nota: string | null
  despliegue: string | null; general: boolean; en_curso?: boolean
}
export interface EstadoDelServicio {
  semaforo: Semaforo | null
  despliegues: { codigo: string; nombre: string; entorno: string; version: string | null; estado: string; semaforo: Semaforo; actualizado: string | null }[]
  disponibilidad: { dias: number; pct: number; incidencias_criticas: number; minutos_sin_servicio: number }
  incidencias: { numero: string; titulo: string; prioridad: string; estado: string; abierta: string | null; estimada: string | null }[]
  mantenimientos: { proximos: Mantenimiento[]; historial: Mantenimiento[] }
}

export interface ElementoDeRoadmap { tipo: 'entrega' | 'hito'; codigo: string | null; nombre: string; estado: string; fecha: string | null; demo_url: string | null }
export interface ProyectoEnVivo {
  codigo: string; nombre: string; estado: string; inicio: string | null; fin_previsto: string | null
  roadmap: { entregado: ElementoDeRoadmap[]; en_curso: ElementoDeRoadmap[]; proximo: ElementoDeRoadmap[] }
  riesgos: { codigo: string; descripcion: string; nivel: string; en_seguimiento: boolean; revision: string | null }[]
  presupuesto: null | {
    horas_previstas: number | null; horas_consumidas: number; pct_consumido: number | null; avance_pct: number
    prevision_cierre_horas: number | null; desviacion_pct: number | null
    fases: { nombre: string; previstas: number | null; consumidas: number }[]
    contrato: number | null; facturado: number | null; moneda: string | null
  }
}

export interface RespuestaDelAsistente {
  respuesta: string | null; motor: 'ia' | 'reglas'; datos: Record<string, Record<string, unknown>>
  herramientas: string[]; propuesta: { accion: string; titulo: string; caduca: string | null } | null
}

export interface Votacion {
  codigo: string; titulo: string; descripcion: string; estado: string; prioridad: string | null
  proyecto: ProyectoRef | null; votos: number; mio: boolean; creada: string | null; propia: boolean
}
/** Ficha de una petición: explicación entera y respuesta del equipo; horas y coste solo si es propia. */
export interface VotacionDetalle extends Votacion {
  justificacion: string; area: string; actualizada: string | null; respuesta: string
  semanas_estimadas: number | null; horas_estimadas: number | null; coste_estimado: number | null
}

export const portalValorApi = {
  portada: () => D<Portada>(CLIENT_API.get(`${B}/portada`)),
  informes: () => D<Informe[]>(CLIENT_API.get(`${B}/informes`)),
  pdfDeInforme: (codigo: string) => CLIENT_API.get(`${B}/informes/${encodeURIComponent(codigo)}/pdf`, { responseType: 'blob' }).then(r => r.data as Blob),
  destinatarios: () => D<Destinatario[]>(CLIENT_API.get(`${B}/informes/destinatarios`)),
  anadirDestinatario: (d: { email: string; nombre?: string | null }) => D<Destinatario>(CLIENT_API.post(`${B}/informes/destinatarios`, d)),
  quitarDestinatario: (email: string) => D<unknown>(CLIENT_API.delete(`${B}/informes/destinatarios`, { params: { email } })),
  aprobaciones: (estado?: string) => D<Aprobacion[]>(CLIENT_API.get(`${B}/aprobaciones`, { params: estado ? { estado } : {} })),
  decidir: (codigo: string, d: DecisionIn) => D<Aprobacion>(CLIENT_API.post(`${B}/aprobaciones/${encodeURIComponent(codigo)}/decision`, d)),
  facturas: () => D<Facturas>(CLIENT_API.get(`${B}/facturas`)),
  pdfDeFactura: (numero: string) => CLIENT_API.get(`${B}/facturas/pdf`, { params: { numero }, responseType: 'blob' }).then(r => r.data as Blob),
  pagar: (numero: string) => D<{ codigo: string; url: string; pasarela: string }>(CLIENT_API.post(`${B}/facturas/pagar`, null, { params: { numero } })),
  confirmarPagoDePruebas: (codigo: string) => D<{ codigo: string; estado: string; factura: string | null }>(CLIENT_API.post(`${B}/pagos/${encodeURIComponent(codigo)}/confirmar`)),
  estado: () => D<EstadoDelServicio>(CLIENT_API.get(`${B}/estado`)),
  proyecto: () => D<{ proyectos: ProyectoEnVivo[]; ve_presupuesto: boolean }>(CLIENT_API.get(`${B}/proyecto`)),
  preguntar: (mensaje: string, historial: { role: string; content: string }[]) => D<RespuestaDelAsistente>(CLIENT_API.post(`${B}/asistente`, { mensaje, historial })),
  confirmarPropuesta: (accion: string) => D<{ codigo: string | null; titulo: string | null }>(CLIENT_API.post(`${B}/asistente/${encodeURIComponent(accion)}/confirmar`)),
  cancelarPropuesta: (accion: string) => D<unknown>(CLIENT_API.post(`${B}/asistente/${encodeURIComponent(accion)}/cancelar`)),
  votaciones: () => D<Votacion[]>(CLIENT_API.get(`${B}/votaciones`)),
  votacion: (codigo: string) => D<VotacionDetalle>(CLIENT_API.get(`${B}/votaciones/${encodeURIComponent(codigo)}`)),
  votar: (codigo: string) => D<{ codigo: string; votos: number; mio: boolean }>(CLIENT_API.post(`${B}/votaciones/${encodeURIComponent(codigo)}/voto`)),
}
