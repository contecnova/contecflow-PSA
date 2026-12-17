import axios, { type AxiosError } from 'axios'
import { API_BASE_URL } from './urls'
import { TIMEOUT_API_MS, desenvolverSobre, idiomaDeLaInterfaz } from './clienteBase'
import { trasEscritura } from './refrescoTrasEscritura'

const BASE_URL = API_BASE_URL
/** Identificador o segmento que se interpola en la ruta (UUID, código, año...). */
export type PathId = string | number
/** Parámetros de query: axios los serializa tal cual. */
export type QueryParams = Record<string, unknown>
/** Error de una llamada al cliente: axios con el cuerpo de error de FastAPI. */
export type ApiError = AxiosError<{ detail?: string }>
const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,  // send httpOnly cookies on every request
  timeout: TIMEOUT_API_MS,  // límite común (clienteBase.ts, 19-11-2026)
})
/** Rutas que esperan a un modelo de IA y su límite de espera. */
// 29-11-2026: también la pregunta del motor analítico (`/analitica/preguntar`), que espera al modelo.
const RUTAS_DE_IA = /^\/?((ai|ai-providers)\/|analitica\/preguntar)/
const TIMEOUT_DE_IA_MS = 150000
// Helper: read a non-httpOnly cookie by name (used for CSRF double-submit token).
function _readCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/[.$?*|{}()[\]\\/+^]/g, '\\$&') + '=([^;]*)'))
  return m ? decodeURIComponent(m[1]) : null
}
// Strip Content-Type for FormData so the browser sets the correct multipart boundary.
// Authentication is handled exclusively via httpOnly cookies (withCredentials: true).
// No tokens are read from or written to localStorage to prevent XSS exposure.
// Audit #C1: also echo the CSRF token from the readable `csrf_token` cookie into
// the X-CSRF-Token header on unsafe methods (no-op if the cookie is absent —
// preparation for backend-side CSRF_DOUBLE_SUBMIT=1).
/** Cuándo salió la petición: lo usa el freno de `refrescoTrasEscritura`. */
type ConInicio = { iniciadaEn?: number }

api.interceptors.request.use((config) => {
  ;(config as ConInicio).iniciadaEn = Date.now()
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type']
  }
  // 18-11-2026: las llamadas que esperan a un modelo de IA (auto-planificar,
  // resúmenes, sugerencias…) tardan más de 30 s; el backend espera al
  // proveedor hasta OUTBOUND_AI_TIMEOUT_SECONDS (60 s) y puede reintentar con
  // otro. Con el límite general salía «timeout of 30000ms exceeded».
  if (RUTAS_DE_IA.test(config.url || '') && (config.timeout ?? 0) < TIMEOUT_DE_IA_MS) {
    config.timeout = TIMEOUT_DE_IA_MS
  }
  // 24-11-2026 (barrido de traducciones): idioma de la interfaz para el contenido que
  // traduce el servidor (biblioteca de Certificaciones…). Ver clienteBase.idiomaDeLaInterfaz.
  config.headers = (config.headers || {}) as typeof config.headers
  ;(config.headers as Record<string, string>)['X-Idioma'] = idiomaDeLaInterfaz()
  const method = (config.method || 'get').toUpperCase()
  if (method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS') {
    const csrf = _readCookie('csrf_token')
    if (csrf) {
      config.headers = (config.headers || {}) as typeof config.headers
      ;(config.headers as Record<string, string>)['X-CSRF-Token'] = csrf
    }
  }
  return config
})
// Singleton refresh promise — ensures only one /auth/refresh call is in flight at a time.
// All concurrent 401s wait for the same promise instead of each firing their own refresh,
// which would invalidate the rotating refresh token for all but the first caller.
let _refreshPromise: Promise<unknown> | null = null
/** Refresca la sesión (cookie httpOnly). Comparte la petición en vuelo. */
function refrescarSesion(): Promise<unknown> {
  if (!_refreshPromise) {
    // Auditoría 22-11-2026 (M3): axios directo no pasa por el interceptor de
    // `api`; sin esto, con CSRF_DOUBLE_SUBMIT=1 el refresco daba 403.
    const csrf = _readCookie('csrf_token')
    _refreshPromise = axios
      .post(`${BASE_URL}/auth/refresh`, null, {
        withCredentials: true,
        headers: csrf ? { 'X-CSRF-Token': csrf } : undefined,
      })
      .then((r) => { programarRenovacionDeSesion(); return r })
      .finally(() => { _refreshPromise = null })
  }
  return _refreshPromise
}
/**
 * Auditoría 22-11-2026 (H1 del 05): al recargar con el acceso caducado, `AuthContext`
 * intenta un refresco antes de dar la sesión por perdida (`/auth/me` no pasa por el
 * refresco automático del interceptor, para no entrar en bucle).
 */
export function refrescarSesionAlArrancar(): Promise<unknown> {
  return refrescarSesion()
}
// ── Renovación anticipada de la sesión (19-11-2026) ─────────────────────────
// El backend deja en la cookie legible `session_expires_at` (segundos epoch)
// cuándo caduca la de acceso. Se renueva MARGEN_DE_RENOVACION_S antes, así la
// petición siguiente no recibe un 401 (que el navegador anota en la consola
// aunque el refresco silencioso lo arregle). Si algo falla, sigue valiendo el
// refresco al recibir un 401 de más abajo.
const MARGEN_DE_RENOVACION_S = 60
const MINIMO_DE_ESPERA_S = 5
let _temporizadorDeSesion: ReturnType<typeof setTimeout> | null = null
function finDeSesion(): number | null {
  const v = Number(_readCookie('session_expires_at'))
  return Number.isFinite(v) && v > 0 ? v : null
}
/** Programa la renovación según la cookie; sin cookie (sin sesión) no hace nada. */
export function programarRenovacionDeSesion(): void {
  if (_temporizadorDeSesion) clearTimeout(_temporizadorDeSesion)
  _temporizadorDeSesion = null
  const fin = finDeSesion()
  if (fin === null) return
  const espera = Math.max(MINIMO_DE_ESPERA_S, fin - Date.now() / 1000 - MARGEN_DE_RENOVACION_S)
  _temporizadorDeSesion = setTimeout(() => {
    refrescarSesion().then(programarRenovacionDeSesion, () => { /* el 401 de una petición lo resolverá */ })
  }, espera * 1000)
}
if (typeof window !== 'undefined') {
  programarRenovacionDeSesion()
  // Una pestaña en segundo plano puede dormir el temporizador: al volver, se revisa.
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return
    const fin = finDeSesion()
    if (fin !== null && fin - Date.now() / 1000 < MARGEN_DE_RENOVACION_S) {
      refrescarSesion().then(programarRenovacionDeSesion, () => {})
    } else {
      programarRenovacionDeSesion()
    }
  })
}
// APIListResponse compatibility — audit #67 migrated many list endpoints to
// `{ items: T[], meta: { total, page, page_size, has_more } }`. Consumers that
// iterate `response.data` directly would crash with "X is not iterable". This
// interceptor detects the exact APIListResponse shape and unwraps it to the
// items array, exposing the meta on `response.meta` for callers that need
// pagination. Endpoints that return bare arrays or single objects are unchanged.
api.interceptors.response.use((res) => {
  // 23-11-2026: el desenvoltorio de sobres vive en un solo sitio (`clienteBase.desenvolverSobre`).
  desenvolverSobre(res)
  // 18-11-2026: tras crear/editar/borrar con éxito se refrescan las pantallas
  // (ver refrescoTrasEscritura.ts); antes cada pantalla lo hacía a mano y fallaba.
  trasEscritura(res?.config?.method, res?.config?.url, (res?.config as ConInicio | undefined)?.iniciadaEn)
  // Tras entrar, cambiar de empresa o renovar, la cookie de fin de sesión es nueva.
  if (/\/auth\/|\/organizations\/.*(switch|entrar|impersonate)/.test(res?.config?.url || '')) programarRenovacionDeSesion()
  return res
})
// Auto-refresh on 401 — cookies are sent automatically; no localStorage needed
api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config
    const status = err.response?.status
    const requestPath = original?.url || ''
    const isAuthFlowRequest = requestPath.includes('/auth/login') || requestPath.includes('/auth/refresh') || requestPath.includes('/auth/me')

    // Avoid infinite loops: skip if already retried or if there's no response
    if (!err.response || original._retry || isAuthFlowRequest) {
      return Promise.reject(err)
    }

    // 401 — token expirado: intentar refresh silencioso via cookie
    if (status === 401) {
      original._retry = true
      try {
        // Reuse an in-flight refresh instead of firing a new one — prevents token rotation
        // from invalidating the refresh token before all concurrent callers have retried.
        await refrescarSesion()
        // New access_token cookie is now set — retry original request
        return api(original)
      } catch {
        _refreshPromise = null
        // Refresh falló — notificar a la UI para que el usuario vuelva a hacer login
        window.dispatchEvent(new CustomEvent('auth:session-expired'))
      }
    }

    // 409 `empresa_requerida` (30-11-2026, multitenant §5.1): el superadmin sin empresa elegida
    // pide datos de empresa; el selector de empresa de la cabecera abre la elección. Un sondeo (`deFondo`) no:
    // la ventana saltaba cada minuto sin que nadie hubiera pedido nada (16-12-2026).
    if (status === 409 && !original?.deFondo && err.response?.data?.code === 'empresa_requerida') {
      window.dispatchEvent(new CustomEvent('contecflow:empresa-requerida', { detail: { path: requestPath } }))
    }

    // 429 — Rate limit: dispatch event so the UI can show a user-facing warning
    if (status === 429) {
      const retryAfter = err.response?.headers?.['retry-after']
      window.dispatchEvent(new CustomEvent('api:rate-limited', {
        detail: {
          retryAfter: retryAfter ? Number(retryAfter) : null,
          path: original?.url || '',
        },
      }))
    }

    return Promise.reject(err)
  }
)
/**
 * Petición con `fetch` para lo que axios no da en el navegador: leer la
 * respuesta como flujo (SSE sobre POST). Mismo contrato que el cliente: base
 * URL, cookies, cabecera CSRF en métodos que escriben y un reintento tras
 * refrescar la sesión si llega un 401. Devuelve la `Response` sin consumir:
 * quien llama comprueba `ok` y lee `body`.
 */
export async function apiStream(
  path: string,
  init: { method?: string; body?: unknown; signal?: AbortSignal } = {},
): Promise<Response> {
  const method = (init.method || 'POST').toUpperCase()
  const pedir = () => {
    // 29-11-2026 (motor analítico, F3): el flujo también lleva el idioma de la interfaz.
    const headers: Record<string, string> = { 'X-Idioma': idiomaDeLaInterfaz() }
    let body: BodyInit | undefined
    if (init.body instanceof FormData) body = init.body
    else if (init.body !== undefined) {
      headers['Content-Type'] = 'application/json'
      body = JSON.stringify(init.body)
    }
    if (method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS') {
      const csrf = _readCookie('csrf_token')
      if (csrf) headers['X-CSRF-Token'] = csrf
    }
    // Única llamada a fetch del cliente: axios no expone el cuerpo como flujo en el navegador.
    return fetch(`${BASE_URL}${path}`, { method, headers, body, credentials: 'include', signal: init.signal })
  }
  const resp = await pedir()
  if (resp.status !== 401) return resp
  try {
    await refrescarSesion()
  } catch {
    window.dispatchEvent(new CustomEvent('auth:session-expired'))
    return resp
  }
  return pedir()
}
export default api
// ── Response shape helpers ────────────────────────────────────────────────────
/**
 * Normaliza la respuesta de un endpoint de listado a un array garantizado.
 * Soporta tres shapes que el backend usa indistintamente:
 *   1) array crudo: `[a, b, c]`
 *   2) paginado: `{ items: [...], count?, total? }`
 *   3) clave alternativa: `{ rows | results | data | tickets | sessions: [...] }`
 *
 * Uso:
 *   unwrapList(response)                  → busca array en data, items, rows...
 *   unwrapList(response, 'tickets')       → fuerza la clave 'tickets' como prioridad
 *
 * Nunca devuelve null/undefined — siempre array (vacío si no hay match).
 */
export function unwrapList(response: unknown, key?: string): unknown[] {
  const data = (response as { data?: unknown } | null | undefined)?.data ?? response
  if (Array.isArray(data)) return data
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>
    if (key && Array.isArray(obj[key])) return obj[key] as unknown[]
    for (const k of ['items', 'results', 'rows', 'data', 'list']) {
      if (Array.isArray(obj[k])) return obj[k] as unknown[]
    }
  }
  return []
}
/** Normalise a Pydantic v2 / FastAPI error detail to a plain string.
 *  detail can be an array of {type,loc,msg,input,url} objects or a plain string. */
export function apiErrorMsg(e: unknown, fallback = 'Error'): string {
  const err = e as { response?: { data?: { detail?: unknown } }; message?: string } | null | undefined
  const raw = err?.response?.data?.detail
  if (Array.isArray(raw)) return raw.map((d: { msg?: string }) => d.msg).join(', ')
  return (raw as string) || err?.message || fallback
}
