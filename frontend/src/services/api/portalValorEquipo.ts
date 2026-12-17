/**
 * services/api/portalValorEquipo.ts — lado del equipo del portal de valor (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md).
 * API: `/portal-valor` (app/api/v1/endpoints/portal_valor_equipo.py), capacidad `fde.trabajo` y solo las cuentas que la
 * persona ve. Informes ejecutivos (revisar, corregir, publicar, retirar), aprobaciones pedidas al cliente y lo que el
 * cliente ve de su cuenta (mantenimientos, riesgos con su texto y demos de entregas). Todo por código; los ids solo viajan.
 */
import api from './_core'

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const B = '/portal-valor'

export const TIPOS_DE_APROBACION = ['presupuesto', 'cambio_alcance', 'hito', 'acta', 'pase_produccion'] as const
export const ESTADOS_DE_INFORME = ['borrador', 'publicado', 'retirado'] as const
export const IMPACTOS = ['sin_corte', 'degradado', 'corte'] as const

export const CLAVES_PVE = {
  informes: (cuenta: string) => ['portal-valor-equipo', 'informes', cuenta] as const,
  informe: (codigo: string) => ['portal-valor-equipo', 'informe', codigo] as const,
  aprobaciones: (cuenta: string) => ['portal-valor-equipo', 'aprobaciones', cuenta] as const,
  cuenta: (cuenta: string) => ['portal-valor-equipo', 'cuenta', cuenta] as const,
}

export interface InformeDelEquipo {
  codigo: string; periodo: string; estado: string; motor: string | null; idioma: string | null
  generado_at: string | null; publicado_at: string | null; enviado_at: string | null; enviados: number
  datos: Record<string, unknown>; texto?: string; cliente?: string
}
export interface AprobacionDelEquipo {
  id: string; codigo: string; tipo: string; titulo: string; descripcion: string | null; importe: number | null; moneda: string | null
  estado: string; fecha_limite: string | null; creada: string | null; decidida: string | null; nota: string | null
  firma: { nombre?: string; cargo?: string; fecha?: string } | null; proyecto: { codigo: string; nombre: string } | null; cliente: string | null
}
export interface AprobacionIn {
  client_id: string; proyecto?: string | null; tipo: string; titulo: string; descripcion?: string | null
  importe?: number | null; moneda?: string | null; fecha_limite?: string | null
}
export interface MantenimientoDelEquipo {
  id: string; nombre: string; inicio: string | null; fin: string | null; despliegue: string | null; despliegue_codigo: string | null
  impacto: string | null; nota: string | null; visible: boolean
}
export interface MantenimientoIn { nombre: string; inicio: string; fin: string; despliegue?: string | null; impacto?: string | null; nota?: string | null; visible: boolean }
export interface VistaDeCuenta {
  despliegues: { codigo: string; nombre: string }[]
  mantenimientos: MantenimientoDelEquipo[]
  riesgos: { codigo: string; titulo: string; proyecto: { codigo: string; nombre: string } | null; nivel: string; estado: string; visible: boolean; descripcion_cliente: string | null }[]
  entregas: { codigo: string; nombre: string; proyecto: { codigo: string; nombre: string } | null; estado: string; fecha: string | null; demo_url: string | null }[]
}

const c = encodeURIComponent

export const portalValorEquipoApi = {
  informes: (cuenta: string) => D<InformeDelEquipo[]>(api.get(`${B}/informes`, { params: cuenta ? { client_id: cuenta } : {} })),
  informe: (codigo: string) => D<InformeDelEquipo>(api.get(`${B}/informes/${c(codigo)}`)),
  generar: (client_id: string, periodo: string) => D<InformeDelEquipo>(api.post(`${B}/informes`, { client_id, periodo })),
  pdf: (codigo: string) => api.get(`${B}/informes/${c(codigo)}/pdf`, { responseType: 'blob' }).then(r => r.data as Blob),
  texto: (codigo: string, texto: string) => D<InformeDelEquipo>(api.put(`${B}/informes/${c(codigo)}/texto`, { texto })),
  publicar: (codigo: string) => D<InformeDelEquipo>(api.post(`${B}/informes/${c(codigo)}/publicar`)),
  retirar: (codigo: string) => D<InformeDelEquipo>(api.post(`${B}/informes/${c(codigo)}/retirar`)),
  aprobaciones: (cuenta: string) => D<AprobacionDelEquipo[]>(api.get(`${B}/aprobaciones`, { params: cuenta ? { client_id: cuenta } : {} })),
  pedir: (d: AprobacionIn) => D<AprobacionDelEquipo>(api.post(`${B}/aprobaciones`, d)),
  retirarAprobacion: (codigo: string) => D<AprobacionDelEquipo>(api.post(`${B}/aprobaciones/${c(codigo)}/retirar`)),
  cuenta: (cuenta: string) => D<VistaDeCuenta>(api.get(`${B}/cuentas/${c(cuenta)}`)),
  crearMantenimiento: (cuenta: string, d: MantenimientoIn) => D<unknown>(api.post(`${B}/cuentas/${c(cuenta)}/mantenimientos`, d)),
  cambiarMantenimiento: (cuenta: string, id: string, d: MantenimientoIn) => D<unknown>(api.put(`${B}/cuentas/${c(cuenta)}/mantenimientos/${c(id)}`, d)),
  riesgo: (cuenta: string, d: { proyecto: string; codigo: string; visible: boolean; descripcion_cliente?: string | null }) => D<unknown>(api.put(`${B}/cuentas/${c(cuenta)}/riesgos`, d)),
  demo: (cuenta: string, d: { proyecto: string; codigo: string; demo_url: string | null }) => D<unknown>(api.put(`${B}/cuentas/${c(cuenta)}/demos`, d)),
}
