/**
 * Empresa elegida del superadmin (30-11-2026; backend `app/api/v1/endpoints/acceso_de_superadmin.py`,
 * docs/seguridad/multitenant.md §5.1). Ruta de plataforma: solo el superadmin.
 */
import type { AxiosResponse } from 'axios'
import api from './_core'

/** La empresa elegida de la sesión (null si no hay). */
export interface AccesoDeEmpresa {
  id: string
  organization_id: string
  organization_name: string | null
  organization_slug: string | null
  motivo: string
  minutos: number
  desde: string | null
  expira: string | null
}

export interface EstadoDeAccesoDeEmpresa {
  acceso: AccesoDeEmpresa | null
  /** False con una clave de API: no hay sesión en la que elegir. */
  con_sesion: boolean
  minutos_por_defecto: number
  minutos_maximo: number
}

export interface EmpresaParaElegir {
  id: string
  name: string
  slug: string
}

export interface EleccionDeEmpresa {
  organization_id: string
  motivo: string
  minutos?: number
}

/** Evento que lanza el cliente al recibir 409 `empresa_requerida` (lo escucha el selector del superadmin). */
export const EVENTO_EMPRESA_REQUERIDA = 'contecflow:empresa-requerida'

export const accesoEmpresaApi = {
  estado: (): Promise<AxiosResponse<EstadoDeAccesoDeEmpresa>> => api.get('/plataforma/acceso-empresa'),
  empresas: (): Promise<AxiosResponse<EmpresaParaElegir[]>> => api.get('/plataforma/acceso-empresa/empresas'),
  elegir: (d: EleccionDeEmpresa): Promise<AxiosResponse<EstadoDeAccesoDeEmpresa>> => api.post('/plataforma/acceso-empresa', d),
  salir: (): Promise<AxiosResponse<EstadoDeAccesoDeEmpresa>> => api.delete('/plataforma/acceso-empresa'),
}
