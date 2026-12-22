/**
 * Portal de servicio (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md): llamadas del portal a
 * `/portal/servicio/*` (app/api/v1/endpoints/portal_servicio.py) para el autoservicio, las integraciones, el
 * cumplimiento, el inicio guiado, las notificaciones de la PWA y la marca blanca. Todo se pinta por código (`PET-`)
 * y nombre; las claves internas (`clave`) solo viajan en las llamadas, nunca se pintan.
 */
import { registrarServiceWorker } from '../../pwa/serviceWorker'
import { CLIENT_API } from './portalClientContext'
import type { PortalBranding } from './PortalShell'
import { srcDeLaApi } from '../../services/api/urls'

const B = '/portal/servicio'
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const BLOB = (url: string, params?: Record<string, string>) =>
  CLIENT_API.get(url, { params, responseType: 'blob' }).then(r => r.data as Blob)

export const CLAVES_PS = {
  usuarios: ['portal-servicio', 'usuarios'] as const,
  catalogo: ['portal-servicio', 'catalogo'] as const,
  peticiones: ['portal-servicio', 'peticiones'] as const,
  integraciones: ['portal-servicio', 'integraciones'] as const,
  cumplimiento: ['portal-servicio', 'cumplimiento'] as const,
  inicio: ['portal-servicio', 'inicio'] as const,
  comparativa: ['portal-servicio', 'comparativa'] as const,
  adopcion: ['portal-servicio', 'adopcion'] as const,
  push: ['portal-servicio', 'push'] as const,
  marca: ['portal-servicio', 'marca'] as const,
}

// ── Autoservicio ─────────────────────────────────────────────────────────────────────────────────────────────────────
export interface UsuarioDeMiEmpresa {
  clave: string; nombre: string | null; correo: string; cargo: string | null; papeles: string[]
  ultimo_acceso: string | null; con_sso: boolean; soy_yo: boolean
}
export interface Usuarios { usuarios: UsuarioDeMiEmpresa[]; papeles: string[]; soy_admin: boolean; sso: boolean }
export interface ServicioDelCatalogo {
  clave: string; nombre: string; descripcion: string | null; precio: number | null; plazo_dias: number | null
  requiere_aprobacion: boolean
}
export type EstadoDePeticion = 'pendiente_cliente' | 'pendiente' | 'en_curso' | 'hecha' | 'rechazada' | 'cancelada'
export type TipoDePeticion = 'alta_usuario' | 'baja_usuario' | 'servicio' | 'horas' | 'bolsa' | 'formacion' | 'accion_reunion'
export interface PersonaRef { nombre: string | null; correo: string | null }
export interface Peticion {
  codigo: string; tipo: TipoDePeticion; titulo: string; estado: EstadoDePeticion; datos: Record<string, unknown>
  horas: number | null; importe: number | null; moneda: string | null; plazo_dias: number | null
  creada: string | null; resuelta: string | null; nota_cliente: string | null; nota_equipo: string | null
  solicitante: PersonaRef | null; aprobador: PersonaRef | null; aprobada_cliente: string | null
  puedo_aprobar: boolean; mia: boolean
}
export interface Peticiones { peticiones: Peticion[]; soy_admin: boolean; tipos: TipoDePeticion[] }
export interface PeticionNueva {
  tipo: Exclude<TipoDePeticion, 'accion_reunion'>
  nombre?: string; correo?: string; papel?: string; usuario?: string; servicio?: string
  horas?: number; importe?: number; tema?: string; nota?: string
}

// ── Integraciones ────────────────────────────────────────────────────────────────────────────────────────────────────
export type TipoDeIntegracion = 'teams' | 'slack' | 'webhook'
export type EventoDeIntegracion = 'alerta' | 'formacion' | 'peticion' | 'informe'
export interface Integracion {
  clave: string; tipo: TipoDeIntegracion; nombre: string; eventos: EventoDeIntegracion[]; activa: boolean
  ultimo_envio: string | null; ultimo_estado: string | null; con_secreto: boolean
}
export interface ClaveDeApi { clave: string; nombre: string; prefijo: string; creada: string | null; ultimo_uso: string | null }
export interface Integraciones {
  integraciones: Integracion[]; claves: ClaveDeApi[]; puede_gestionar: boolean
  tipos: TipoDeIntegracion[]; eventos: EventoDeIntegracion[]
}
export interface IntegracionNueva { tipo: TipoDeIntegracion; nombre: string; url: string; eventos: EventoDeIntegracion[]; secreto?: string | null }

// ── Cumplimiento ─────────────────────────────────────────────────────────────────────────────────────────────────────
export interface MesDeSla { periodo: string; resueltas: number; a_tiempo: number; sla_pct: number | null }
export interface Cumplimiento {
  sla: MesDeSla[]; retencion: { dato: string; dias: number }[]; evidencia_formacion: boolean
}

// ── Inicio, comparativa, adopción, push y marca ──────────────────────────────────────────────────────────────────────
export interface ResumenDeInicio {
  alertas_sin_leer: number; alertas_criticas: number; formacion_pendiente: number; formacion_obligatoria: number
  formacion_vencida: number; peticiones_abiertas: number; proxima_reunion: { titulo: string; fecha: string | null } | null
}
export type PasoDelPrimerAcceso = 'idioma' | 'avisos' | 'formacion' | 'alertas' | 'documentacion'
export interface PrimerAcceso { mostrar: boolean; pasos: { clave: PasoDelPrimerAcceso; hecho: boolean }[]; resumen: ResumenDeInicio }
export interface Inicio { resumen: ResumenDeInicio; primer_acceso: PrimerAcceso; banner: unknown[] }
export interface Comparativa {
  disponible: boolean; minimo: number; sector: string | null; comparables?: number
  metricas?: { metrica: string; mio: number | null; mediana: number; p25: number; p75: number }[]
}
export interface Adopcion { usuarios: number; activos: number; dias: number; pct: number | null; formacion: number | null }
export interface Marca {
  app_name?: string | null; logo_url?: string | null; favicon_url?: string | null; primary_color?: string | null
  secondary_color?: string | null; accent_color?: string | null; welcome_message?: string | null
  footer_text?: string | null; support_email?: string | null; hide_powered_by?: boolean | null
}

export const portalServicioApi = {
  usuarios: () => D<Usuarios>(CLIENT_API.get(`${B}/usuarios`)),
  cambiarPapel: (usuario: string, papel: string, quitar: boolean) => D<Usuarios>(CLIENT_API.post(`${B}/usuarios/papel`, { usuario, papel, quitar })),
  catalogo: () => D<ServicioDelCatalogo[]>(CLIENT_API.get(`${B}/catalogo`)),
  peticiones: () => D<Peticiones>(CLIENT_API.get(`${B}/peticiones`)),
  pedir: (p: PeticionNueva) => D<Peticion>(CLIENT_API.post(`${B}/peticiones`, p)),
  decidir: (codigo: string, aprobar: boolean) => D<Peticion>(CLIENT_API.post(`${B}/peticiones/${encodeURIComponent(codigo)}/decision`, { aprobar })),
  cancelar: (codigo: string) => D<Peticion>(CLIENT_API.post(`${B}/peticiones/${encodeURIComponent(codigo)}/cancelar`)),

  integraciones: () => D<Integraciones>(CLIENT_API.get(`${B}/integraciones`)),
  crearIntegracion: (i: IntegracionNueva) => D<Integracion>(CLIENT_API.post(`${B}/integraciones`, i)),
  borrarIntegracion: (clave: string) => D<unknown>(CLIENT_API.delete(`${B}/integraciones/${encodeURIComponent(clave)}`)),
  probarIntegracion: (clave: string) => D<{ ok: boolean; estado: string | null }>(CLIENT_API.post(`${B}/integraciones/${encodeURIComponent(clave)}/probar`)),
  crearClave: (nombre: string) => D<ClaveDeApi & { secreto: string }>(CLIENT_API.post(`${B}/claves-api`, { nombre })),
  revocarClave: (clave: string) => D<unknown>(CLIENT_API.delete(`${B}/claves-api/${encodeURIComponent(clave)}`)),
  /** JSON (los datos, que se guardan como fichero) o CSV (fichero). */
  exportar: async (formato: 'json' | 'csv'): Promise<Blob> => {
    if (formato === 'csv') return BLOB(`${B}/exportar`, { formato })
    const datos = await D<unknown>(CLIENT_API.get(`${B}/exportar`, { params: { formato } }))
    return new Blob([JSON.stringify(datos, null, 2)], { type: 'application/json' })
  },

  cumplimiento: () => D<Cumplimiento>(CLIENT_API.get(`${B}/cumplimiento`)),
  certificadoSla: (periodo: string) => BLOB(`${B}/cumplimiento/sla/${encodeURIComponent(periodo)}`),
  evidenciaAlertas: () => BLOB(`${B}/cumplimiento/alertas.csv`),
  evidenciaFormacion: (formato: 'pdf' | 'csv') => BLOB(`${B}/cumplimiento/formacion`, { formato }),

  inicio: () => D<Inicio>(CLIENT_API.get(`${B}/inicio`)),
  marcarPaso: (paso: PasoDelPrimerAcceso | null, terminar = false) => D<PrimerAcceso>(CLIENT_API.post(`${B}/primer-acceso`, { paso, terminar })),
  comparativa: () => D<Comparativa>(CLIENT_API.get(`${B}/comparativa`)),
  adopcion: () => D<Adopcion>(CLIENT_API.get(`${B}/adopcion`)),
  marca: () => D<Marca>(CLIENT_API.get(`${B}/marca`)),
  clavePush: () => D<{ configurado: boolean; clave: string | null }>(CLIENT_API.get(`${B}/push/clave`)),
}

/** Nombres de los ficheros que se descargan (el servidor también los da; aquí por si el navegador no los lee). */
export const FICHEROS_PS = {
  exportar: (formato: 'json' | 'csv') => `portal.${formato}`,
  sla: (periodo: string) => `SLA-${periodo}.pdf`,
  alertas: 'alertas.csv',
  formacion: (formato: 'pdf' | 'csv') => `formacion.${formato}`,
}

/** Ruta de la exportación con clave de API (la que usan las integraciones del cliente, con `X-Api-Key`). */
export const RUTA_API_EXPORTAR = `/api/v1${B}/api/exportar`

// ── Notificaciones de la PWA (el ÚNICO service worker, public/sw.js) ─────────────────────────────────────────────────
function base64UrlABytes(base64: string): Uint8Array {
  const relleno = '='.repeat((4 - (base64.length % 4)) % 4)
  const crudo = atob((base64 + relleno).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(crudo, c => c.charCodeAt(0))
}

export const pushSoportado = () => typeof window !== 'undefined' && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

/** Dispositivo dado de alta en el portal desde este navegador (la suscripción del navegador la comparte el chat). */
const CLAVE_PUSH_DEL_PORTAL = 'portal_push_endpoint'
const leerAlta = () => { try { return localStorage.getItem(CLAVE_PUSH_DEL_PORTAL) } catch { /* accesorio: sin almacenamiento */ return null } }
const guardarAlta = (endpoint: string | null) => {
  try { if (endpoint) localStorage.setItem(CLAVE_PUSH_DEL_PORTAL, endpoint); else localStorage.removeItem(CLAVE_PUSH_DEL_PORTAL) } catch { /* accesorio: sin almacenamiento */ }
}

/** Suscripción de este navegador, si la hay (sin registrar nada). */
export async function suscripcionActual(): Promise<PushSubscription | null> {
  if (!pushSoportado()) return null
  const reg = await navigator.serviceWorker.getRegistration('/')
  return reg ? reg.pushManager.getSubscription() : null
}

/** ¿Este dispositivo recibe ya las notificaciones del portal? */
export async function pushActivo(): Promise<boolean> {
  const sub = await suscripcionActual()
  return !!sub && sub.endpoint === leerAlta()
}

export type ResultadoPush = 'ok' | 'no_soportado' | 'denegado' | 'sin_configurar'

/** Pide permiso, se suscribe con la clave VAPID del servidor y da de alta el dispositivo en el portal. */
export async function activarPush(): Promise<ResultadoPush> {
  if (!pushSoportado()) return 'no_soportado'
  const { configurado, clave } = await portalServicioApi.clavePush()
  if (!configurado || !clave) return 'sin_configurar'
  if (await Notification.requestPermission() !== 'granted') return 'denegado'
  const reg = await registrarServiceWorker()
  const sub = await reg.pushManager.getSubscription()
    ?? await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: base64UrlABytes(clave) as BufferSource })
  const json = sub.toJSON()
  await CLIENT_API.post(`${B}/push`, { endpoint: sub.endpoint, p256dh: json.keys?.p256dh ?? '', auth: json.keys?.auth ?? '' })
  guardarAlta(sub.endpoint)
  return 'ok'
}

/** Baja de este dispositivo en el portal (la suscripción del navegador se mantiene: la puede usar el chat). */
export async function desactivarPush(): Promise<void> {
  const sub = await suscripcionActual()
  if (sub) await CLIENT_API.post(`${B}/push/baja`, { endpoint: sub.endpoint })
  guardarAlta(null)
}

// ── Marca blanca ─────────────────────────────────────────────────────────────────────────────────────────────────────
/**
 * La marca del portal: lo propio de la empresa cliente (`/portal/branding`, su logotipo) manda; si no tiene logotipo
 * propio, se aplica la marca blanca de la empresa proveedora (`/portal/servicio/marca`: nombre, logotipo y color).
 */
export function conMarca<T extends PortalBranding>(branding: T | null | undefined, marca: Marca | null | undefined): T | null | undefined {
  if (!marca || branding?.logo_url) return branding
  return {
    ...(branding ?? {}),
    brand_name: marca.app_name || branding?.brand_name,
    // PENDIENTE 96: el logotipo subido llega como ruta de la API del portal (`/api/v1/portal/servicio/marca/logotipo`).
    logo_url: srcDeLaApi(marca.logo_url) || branding?.logo_url,
    primary_color: marca.primary_color || branding?.primary_color,
  } as T
}
