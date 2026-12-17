/**
 * services/api/certificar.ts — «Certificar contecflow» (PENDIENTE 54): elevación temporal (JIT) y cifrado en reposo
 * con KMS por empresa. Docs: docs/seguridad/elevacion_temporal.md y docs/seguridad/cifrado_en_reposo.md.
 * Las elevaciones se nombran por su código (ELV-0001) y las claves por su versión; nunca por id.
 */
import api from './_core'

export type EstadoDeElevacion = 'pendiente' | 'activa' | 'rechazada' | 'cancelada' | 'revocada' | 'caducada'

export interface Elevacion {
  codigo: string; solicitante: string | null; es_mia: boolean; capacidades: string[]; capacidades_nombres: string[]; motivo: string; minutos: number
  estado: EstadoDeElevacion; pedida_el: string; solicitud_caduca_el: string | null
  decidida_por: string | null; decidida_el: string | null; comentario: string | null
  empieza_el: string | null; caduca_el: string | null; terminada_por: string | null; terminada_el: string | null
  motivo_fin: string | null; usos: number
}

export interface EstadoDeElevaciones {
  elevaciones: Elevacion[]; puede_aprobar: boolean; elevables: { capacidad: string; descripcion: string }[]
  activa: boolean; minutos_por_defecto: number; minutos_max: number; motivo_min: number; solicitud_caduca_horas: number
}

const PAM = '/pam/elevaciones'
const cod = (c: string) => encodeURIComponent(c)

export const pamApi = {
  estado: () => api.get<EstadoDeElevaciones>(PAM).then(r => r.data),
  pedir: (capacidades: string[], motivo: string, minutos: number) =>
    api.post<Elevacion>(PAM, { capacidades, motivo, minutos }).then(r => r.data),
  aprobar: (codigo: string, comentario?: string | null) =>
    api.post<Elevacion>(`${PAM}/${cod(codigo)}/aprobar`, { comentario: comentario || null }).then(r => r.data),
  rechazar: (codigo: string, comentario: string) =>
    api.post<Elevacion>(`${PAM}/${cod(codigo)}/rechazar`, { comentario }).then(r => r.data),
  terminar: (codigo: string, comentario?: string | null) =>
    api.post<Elevacion>(`${PAM}/${cod(codigo)}/terminar`, { comentario: comentario || null }).then(r => r.data),
}

export interface ClaveDeCifrado {
  version: number; proveedor: string; referencia: string | null; estado: 'activa' | 'retirada'; huella: string
  creada_el: string; retirada_el: string | null; comprobada_el: string | null
}

export interface EstadoDeCifrado {
  claves: ClaveDeCifrado[]; proveedores: string[]; local_configurada: boolean; ficheros_locales: boolean
  s3_cifrado_servidor: string | null
}

export interface ComprobacionDeClave { version: number; proveedor: string; ok: boolean; motivo: string | null }

export interface InformeDeCifrado {
  format: string; generated_at: string; version_activa: number | null; comprobacion: ComprobacionDeClave[]
  secretos: Record<string, number>; ficheros: { almacen: string; comprobados: number; cifrados: number; cifrado_servidor?: string | null }
  base_de_datos: { evidencia_declarada: string | null }; avisos: string[]; signature: string
}

export const cifradoApi = {
  estado: () => api.get<EstadoDeCifrado>('/cifrado/claves').then(r => r.data),
  crear: (proveedor: string, referencia: string | null) =>
    api.post<ClaveDeCifrado>('/cifrado/claves', { proveedor, referencia }).then(r => r.data),
  comprobar: () => api.post<ComprobacionDeClave[]>('/cifrado/claves/comprobar').then(r => r.data),
  recifrar: () => api.post<{ version: number; recifrados: number; ilegibles: number }>('/cifrado/claves/recifrar').then(r => r.data),
  informe: () => api.post<InformeDeCifrado>('/cifrado/informe').then(r => r.data),
}

// ── Clasificación de la información (docs/seguridad/clasificacion_de_la_informacion.md) ──
export interface NivelDeClasificacion {
  clave: string; nombre: string | null; descripcion: string | null; base: string; orden: number; color: string
  exportable: boolean; prototipo: boolean; activo: boolean; propio: boolean; sale_en_exportaciones: boolean
  en_uso?: number
}

export interface CatalogoDeClasificacion {
  niveles: NivelDeClasificacion[]; bases: string[]; colores: string[]; max_exportacion: string
}

export type NivelIn = Partial<Pick<NivelDeClasificacion, 'nombre' | 'descripcion' | 'base' | 'orden' | 'color' |
  'exportable' | 'prototipo' | 'activo'>>

export const clasificacionApi = {
  niveles: () => api.get<NivelDeClasificacion[]>('/clasificacion/niveles').then(r => r.data),
  admin: () => api.get<CatalogoDeClasificacion>('/clasificacion/niveles/admin').then(r => r.data),
  guardar: (clave: string, datos: NivelIn) =>
    api.put<NivelDeClasificacion>(`/clasificacion/niveles/${encodeURIComponent(clave)}`, datos).then(r => r.data),
  borrar: (clave: string) => api.delete(`/clasificacion/niveles/${encodeURIComponent(clave)}`).then(r => r.data),
  asignar: (tipo: 'proyecto' | 'ticket', codigo: string, nivel: string | null) =>
    api.put<import('../../components/ui').MarcaDeClasificacionDatos>(
      `/clasificacion/${tipo === 'proyecto' ? 'proyectos' : 'tickets'}/${encodeURIComponent(codigo)}`, { nivel }).then(r => r.data),
}

// ── Cierre de periodos (docs/CIERRE_DE_PERIODOS.md) ──
export type AmbitoDeCierre = 'imputaciones' | 'gastos' | 'facturas' | 'ingresos'

export interface PeriodoCerrado { ambito: AmbitoDeCierre; periodo: string; cerrado_por: string | null; cerrado_el: string; notas: string | null }

export interface ReaperturaDePeriodo {
  codigo: string; ambito: AmbitoDeCierre; periodo: string; motivo: string; estado: 'pendiente' | 'aprobada' | 'rechazada' | 'caducada'
  pedida_por: string | null; pedida_el: string; es_mia: boolean; decidida_por: string | null; decidida_el: string | null
  comentario: string | null
}

export interface EstadoDeCierre { ambitos: AmbitoDeCierre[]; periodos: PeriodoCerrado[]; reaperturas: ReaperturaDePeriodo[]; puede_aprobar: boolean }

export const cierreApi = {
  estado: () => api.get<EstadoDeCierre>('/cierre/periodos').then(r => r.data),
  cerrar: (ambito: string, anio: number, mes: number, notas?: string | null) =>
    api.post('/cierre/periodos', { ambito, anio, mes, notas: notas || null }).then(r => r.data),
  pedirReapertura: (ambito: string, anio: number, mes: number, motivo: string) =>
    api.post<{ codigo: string }>('/cierre/reaperturas', { ambito, anio, mes, motivo }).then(r => r.data),
  aprobar: (codigo: string, comentario?: string | null) =>
    api.post(`/cierre/reaperturas/${encodeURIComponent(codigo)}/aprobar`, { comentario: comentario || null }).then(r => r.data),
  rechazar: (codigo: string, comentario: string) =>
    api.post(`/cierre/reaperturas/${encodeURIComponent(codigo)}/rechazar`, { comentario }).then(r => r.data),
}

// ── Zonas y conductos de la CMDB (docs/CMDB_ZONAS_Y_CONDUCTOS.md) ──
export type NivelesSL = Record<string, number>

export interface ZonaDeSeguridad {
  code: string; name: string; descripcion: string | null; sl_objetivo: NivelesSL; sl_alcanzado: NivelesSL; brecha: NivelesSL
  cumple: boolean; cis: number; responsable: string | null
}

export interface ConductoDeSeguridad {
  code: string; name: string; descripcion: string | null; origen: string; origen_nombre: string; destino: string
  destino_nombre: string; protocolos: string | null; cifrado: boolean; sl_objetivo: NivelesSL; sl_alcanzado: NivelesSL
  brecha: NivelesSL; cumple: boolean
}

export interface EstadoDeZonas {
  requisitos: string[]; objetivo_por_defecto: number; zonas: ZonaDeSeguridad[]; conductos: ConductoDeSeguridad[]; cis_sin_zona: number
}

export interface ZonaIn { name: string; descripcion?: string | null; sl_objetivo?: NivelesSL; sl_alcanzado?: NivelesSL }
export interface ConductoIn extends ZonaIn { origen: string; destino: string; protocolos?: string | null; cifrado?: boolean }

const ZONAS = '/cmdb/zonas'
export const zonasApi = {
  estado: () => api.get<EstadoDeZonas>(ZONAS).then(r => r.data),
  guardarZona: (codigo: string, datos: ZonaIn) => api.put(`${ZONAS}/${encodeURIComponent(codigo)}`, datos).then(r => r.data),
  cisDeLaZona: (codigo: string) => api.get<{ id: string; code: string; name: string }[]>(`${ZONAS}/${encodeURIComponent(codigo)}/cis`).then(r => r.data),
  borrarZona: (codigo: string) => api.delete(`${ZONAS}/${encodeURIComponent(codigo)}`).then(r => r.data),
  guardarConducto: (codigo: string, datos: ConductoIn) =>
    api.put(`${ZONAS}/conductos/${encodeURIComponent(codigo)}`, datos).then(r => r.data),
  borrarConducto: (codigo: string) => api.delete(`${ZONAS}/conductos/${encodeURIComponent(codigo)}`).then(r => r.data),
  asignarCi: (ci: string, zona: string | null) => api.put(`${ZONAS}/cis/${encodeURIComponent(ci)}`, { zona }).then(r => r.data),
}
