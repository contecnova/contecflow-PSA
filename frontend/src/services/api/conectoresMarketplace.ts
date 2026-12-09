/**
 * services/api/conectoresMarketplace.ts — Conectores del marketplace con código (PENDIENTE 42, 09-12-2026).
 *
 * Catálogo, instalaciones y, por instalación: configuración (los secretos nunca vuelven: solo si están
 * puestos), prueba de conexión, sincronización y lo traído. El interceptor de `_core` ya desenvuelve
 * `{ data, meta }`: `r.data` es el contenido.
 */
import api from './_core'

const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)

export interface CampoDeConector {
  clave: string; obligatorio: boolean; secreto: boolean; tipo: 'texto' | 'url' | 'numero' | 'opcion' | 'json'
  opciones: string[]; defecto: string | null; valor?: string | null; puesto?: boolean
}
export interface ConectorDelCatalogo {
  id: string; name: string; slug: string; category: string; description: string | null
  is_certified: boolean; is_installed: boolean; con_codigo: boolean
  campos: CampoDeConector[]; entidades: string[]; sentidos: string[]
}
export interface InstalacionDeConector {
  id: string; name: string; connector_slug: string; connector_name: string
  sync_direction: string; sync_frequency: string; is_enabled: boolean
  last_sync_at: string | null; last_sync_status: string | null; last_sync_records: number | null; last_error: string | null
}
export interface ConfigDeInstalacion {
  nombre: string; conector: string; conector_nombre: string; campos: CampoDeConector[]
  entidades: string[]; sentidos: string[]; sync_direction: string; sync_frequency: string; con_codigo: boolean
}
export interface ResultadoDePrueba {
  ok: boolean; verificado: string; codigo?: string; status?: number | null; llamadas?: number | null
  salida?: boolean | string
}
export interface ResultadoDeSincronizacion {
  ok?: boolean; status?: string; estado?: string; errores?: { entidad: string; codigo: string }[]
  entidades?: Record<string, { leidos: number; nuevos: number; cambiados: number; borrados: number }>
  synced_inbound?: number; synced_outbound?: number; conflicts?: { codigo: string; nombre: string; ganador: string }[]
}
export interface RegistroTraido {
  id: string; entidad: string; codigo: string | null; nombre: string | null; correo: string | null
  persona: string | null; cliente: string | null; inicio: string | null; fin: string | null
  importe: number | null; moneda: string | null; estado: string | null; visto_en: string | null
}

export const conectoresMarketplaceApi = {
  catalogo: () => D<ConectorDelCatalogo[]>(api.get('/integrations/marketplace')),
  instalaciones: () => D<InstalacionDeConector[]>(api.get('/integrations/instances')),
  instalar: (datos: { connector_slug: string; name: string; config: Record<string, string>;
    sync_direction?: string; sync_frequency?: string }) => D<{ id: string }>(api.post('/integrations/instances', datos)),
  desinstalar: (id: string) => D<{ ok: boolean }>(api.delete(`/integrations/instances/${id}`)),
  config: (id: string) => D<ConfigDeInstalacion>(api.get(`/integrations/instances/${id}/config`)),
  guardarConfig: (id: string, config: Record<string, string>) =>
    D<ConfigDeInstalacion>(api.put(`/integrations/instances/${id}/config`, { config })),
  probar: (id: string) => D<ResultadoDePrueba>(api.post(`/integrations/instances/${id}/test`)),
  sincronizar: (id: string) => D<ResultadoDeSincronizacion>(api.post(`/integrations/instances/${id}/sync`)),
  registros: (id: string, params: { entidad?: string; limit?: number; offset?: number }) =>
    D<{ total: number; items: RegistroTraido[] }>(api.get(`/integrations/instances/${id}/records`, { params })),
}
