/**
 * services/api/almacen.ts — almacenamiento S3 por empresa (PENDIENTE 52, docs/ALMACENAMIENTO.md).
 * Solo la administración de la empresa (`org.administrar`). El destino y sus claves se guardan con
 * `settingsApi.setIntegration('almacen_empresa', ...)`; las migraciones se nombran por su código (MIG-0001), nunca por id.
 */
import api from './_core'
import type { IntegrationField } from './settings'

export type ModoDeAlmacen = 'plataforma' | 'propio'
export type EstadoDeMigracion = 'pendiente' | 'en_curso' | 'terminada' | 'interrumpida' | 'fallida'

export interface MigracionDeAlmacen {
  codigo: string; origen: ModoDeAlmacen; destino: ModoDeAlmacen; estado: EstadoDeMigracion
  total: number; copiados: number; omitidos: number; retenidos: number; fallidos: number; hechos: number
  porcentaje: number; error: string | null; created_at: string | null; updated_at: string | null; terminada_en: string | null
}

export interface EstadoDeAlmacen {
  modo: ModoDeAlmacen; cifrado: string; modos: ModoDeAlmacen[]; cifrados: string[]
  destino: IntegrationField[]; completo: boolean
  verificado_en: string | null; verificacion_ok: boolean | null; verificacion_detalle: string | null
  migraciones: MigracionDeAlmacen[]
}

export interface PruebaDeAlmacen { ok: boolean; codigo?: string; cifrado_aplicado?: string; pasos: { paso: string; ok: boolean; detalle?: string }[] }

const BASE = '/settings/almacen'

export const almacenApi = {
  estado: () => api.get<EstadoDeAlmacen>(BASE).then(r => r.data),
  guardar: (cambios: { modo?: ModoDeAlmacen; cifrado?: string }) => api.put<EstadoDeAlmacen>(BASE, cambios).then(r => r.data),
  probar: () => api.post<PruebaDeAlmacen>(`${BASE}/probar`).then(r => r.data),
  migrar: (destino: ModoDeAlmacen) => api.post<MigracionDeAlmacen>(`${BASE}/migraciones`, { destino }).then(r => r.data),
  reanudar: (codigo: string) =>
    api.post<MigracionDeAlmacen>(`${BASE}/migraciones/${encodeURIComponent(codigo)}/reanudar`).then(r => r.data),
}
