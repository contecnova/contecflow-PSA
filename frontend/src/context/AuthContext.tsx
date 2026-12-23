import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import type { ReactNode } from 'react'
import api, { authApi, refrescarSesionAlArrancar } from '../services/api'
import { CLAVE_SSO_DE_LA_SESION } from '../services/api/auth'
import { establecerDuenoDeLaCola, syncPending } from '../services/offlineQueue'
import { ambitoSinConexion, fijarAmbitoSinConexion } from '../services/ambitoSinConexion'
import { borrarCachesDeApi, vaciarCacheDeConsultas } from '../utils/limpiezaDeSesion'
import { useToast } from './ToastContext'
import { useIdleTimeout } from '../hooks/useIdleTimeout'
import { EVENTO_AUDITORIAS_SIN_SUBIR } from '../hooks/useOfflineSync'
import { useAppLang } from '../i18n/AppLangContext'
import { useDialogo } from '../components/ui/useDialogo'
import { Button } from '../components/ui'
import { SESSION_EXPIRED_NOTICE_MS } from '../constants/timings'
import { tieneCapacidad } from '../permisos/capacidades'
import { useMarcoAbierto } from '../lib/marcoDiferido'
import { fijarUsuarioDeSesion, puedePedirDatosDeEmpresa } from '../services/empresaActiva'
import type { Capacidad } from '../permisos/capacidades'
import './AuthContext.estilos.css'

// Prevent Vite from hot-replacing this module individually: a partial HMR reload
// creates a new context reference while AuthProvider still injects the old one,
// causing "useAuth must be used inside AuthProvider" in consumers.
// Audit #C9: `.decline()` is removed from Vite's typings but still functions; cast
// to keep strict mode happy without altering runtime behaviour.
if (import.meta.hot) (import.meta.hot as { decline?: () => void }).decline?.()

// ── Public domain types ─────────────────────────────────────────────────
// Other modules (hooks, pages, components) import these via:
//   import type { Role, User, AuthContextValue } from '../context/AuthContext'

/**
 * Rol base del usuario (`users.role`): admin, pm, team_lead, hr, employee,
 * subcontractor. La lista real con etiquetas viene de `GET /auth/roles`
 * (`hooks/useRolesReales`). Los permisos NO se deciden por rol en la pantalla:
 * se pregunta por capacidades (`puede`, `permisos/usePermiso`).
 */
export type Role =
  | 'admin'
  | 'pm'
  | 'team_lead'
  | 'employee'
  | 'hr'
  | 'subcontractor'
  | string

/**
 * Shape of the user returned by /auth/me and /auth/login.
 * Keep this loose: the backend may add fields without breaking the contract.
 */
export interface User {
  id: string
  username: string
  email?: string
  full_name?: string | null
  role: Role
  is_active?: boolean
  organization_id?: string | null
  department?: string | null
  hourly_rate?: number | null
  /** Capacidades efectivas (backend `app/core/capacidades.py`; superadmin y rol personalizado ya resueltos). */
  capacidades?: string[]
  // Allow forwards-compatible extra fields from the API.
  [key: string]: unknown
}

/**
 * Reactive state exposed by the auth context.
 */
export interface AuthState {
  user: User | null
  loading: boolean
  sessionExpired: boolean
}

/**
 * Full value returned by `useAuth()`.
 */
export interface AuthContextValue extends AuthState {
  setUser: (user: User | null) => void
  /** Call after /auth/login succeeds (no MFA) to set state. */
  login: (username: string, password: string) => Promise<User>
  /** Call after MFA or passkey verification — cookies already set by backend. */
  acceptSession: (userData: User) => void
  logout: () => Promise<void>
  /** 19-11-2026: ¿tiene el usuario esta capacidad? (matriz de permisos; sustituye a `hasRole`). */
  puede: (capacidad: Capacidad) => boolean
  /** False when the user's role closes the module this route belongs to. */
  canOpen: (path: string) => boolean
}

export const AuthContext = createContext<AuthContextValue | null>(null)

// Key used to hint that an active session cookie may exist.
// The value is never a token — it's only used to avoid a guaranteed-401
// /auth/me call when the user is definitely not logged in.
const SESSION_HINT_KEY = 'cf_authed'

// Storage keys that are tied to the current user's session and must be
// cleared on logout. UI-only preferences (theme, language, pinned routes,
// column visibility, dashboard layouts, etc.) are intentionally NOT listed
// here so they survive between sessions on the same device.
const SESSION_STORAGE_KEYS: readonly string[] = [
  SESSION_HINT_KEY,
  'nexusassist_last_conversation_id', // points to a per-user AI conversation
  // 29-11-2026 (revisión multitenant): ids de la persona/empresa que se va.
  'chat_global_last_conversation',
  'contecflow.bi.metricas_ci',
]
const SESSION_SESSIONSTORAGE_KEYS: readonly string[] = [
  'collab-notif-asked', // "have we asked this user for OS notif permission yet?"
]

/**
 * Auditoría 22-11-2026 (H3/H4/M2 del 05): al cerrar sesión o caducar, fuera lo
 * de la persona que se va: la caché de react-query (la vacía `main.tsx` al oír
 * `auth:session-cleared`), el dueño de la cola offline y la copia offline de BI.
 */
function limpiarDatosDeSesion(): void {
  establecerDuenoDeLaCola(null)
  // PENDIENTE 72: el ámbito se suelta al momento (síncrono, sin Dexie); los almacenes se cargan aparte para borrar.
  const previo = ambitoSinConexion()
  fijarAmbitoSinConexion(null, null)
  void import('../services/biOfflineDb').then(m => m.borrarCacheBi()).catch(() => { /* accesorio: sin IndexedDB o sin red */ })
  // 29-11-2026 (revisión multitenant): también la caché de BI del service worker
  // (sin usuario ni empresa en la clave) y las copias locales del cuaderno.
  void borrarCachesDeApi()
  void import('../components/cuaderno/colaOffline').then(m => m.borrarCopiasDelCuaderno()).catch(() => { /* accesorio */ })
  // 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): la copia local cifrada de auditorías sin conexión
  // (lo descargado siempre; lo pendiente de subir según la política de la empresa y si hay red).
  void import('../lib/auditorias/almacenSinConexion').then(m => m.borrarAlSalirDe(previo)).catch(() => { /* accesorio */ })
  vaciarCacheDeConsultas()
}

function clearSessionStorage(): void {
  try {
    SESSION_STORAGE_KEYS.forEach(k => {
      try { localStorage.removeItem(k) } catch { /* noop */ }
    })
    SESSION_SESSIONSTORAGE_KEYS.forEach(k => {
      try { sessionStorage.removeItem(k) } catch { /* noop */ }
    })
  } catch { /* noop */ }
}

interface AuthProviderProps {
  children?: ReactNode
}

/** ¿Hay que intentar restaurar la sesión de operador? (no en el portal de clientes ni sin la marca de sesión). */
function hayQueRestaurarSesion(): boolean {
  const path = typeof window !== 'undefined' ? window.location.pathname : ''
  if (path === '/portal' || path.startsWith('/portal/')) return false
  try { return !!localStorage.getItem(SESSION_HINT_KEY) } catch { return false }
}

// PENDIENTE 72 (segunda parte, 12-12-2026): `/auth/me` salía desde el efecto de `AuthProvider`, es decir, después de
// descargar y ejecutar el diccionario y de montar el árbol (medido en `/tasks`: el JS listo a los 240 ms y la
// petición a los 408). `arrancarSesionTemprana()` la lanza desde `main.tsx` al cargar y el efecto usa esa misma
// promesa UNA vez (los reintentos y el resto de llamadas piden de nuevo). Mismo resultado y mismo manejo de errores.
let meTemprano: Promise<{ data: User }> | null = null

export function arrancarSesionTemprana(): void {
  if (meTemprano || !hayQueRestaurarSesion()) return
  meTemprano = api.get('/auth/me') as Promise<{ data: User }>
  // Marca la promesa como atendida: si falla antes de que el efecto la recoja no sale «unhandled rejection»;
  // el efecto la vuelve a encadenar y recibe el mismo error.
  meTemprano.catch(() => { /* lo trata el efecto de AuthProvider */ })
}

/** La petición lanzada al arrancar, una sola vez; después `null`. */
function recogerMeTemprano(): Promise<{ data: User }> | null {
  const p = meTemprano
  meTemprano = null
  return p
}

export function AuthProvider({ children }: AuthProviderProps) {
  const { t } = useAppLang()
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [sessionExpired, setSessionExpired] = useState<boolean>(false)
  const [idleEnabled, setIdleEnabled] = useState<boolean>(false)
  const [idleMinutes, setIdleMinutes] = useState<number>(30)
  const toast = useToast()
  // PENDIENTE 132: la sesión, para lo que se pide solo de fondo (avisos en vivo, contador del chat). En el render y no
  // en un efecto: los efectos de los hijos (que ya piden) corren antes que los del proveedor. Es idempotente.
  fijarUsuarioDeSesion(user)

  useEffect(() => {
    // Skip the operator-session restore entirely on the client portal — that
    // route uses its own ClientAuthContext (ClientUser ≠ User) and the
    // operator /auth/me would always 401 there, polluting the console.
    // Only attempt session restoration if a hint says the user logged in before.
    // This avoids an unnecessary 401 on first visit / after logout.
    if (!hayQueRestaurarSesion()) {
      setLoading(false)
      return
    }
    // Restore session by validating the httpOnly cookie via /auth/me.
    // No token is read from localStorage — cookies are sent automatically.
    // Auditoría 22-11-2026 (H1 del 05): el acceso dura 15 min y el refresco 30 días.
    // `/auth/me` no pasa por el refresco del interceptor: ante un 401 se intenta
    // refrescar una vez y repetir antes de dar la sesión por perdida.
    const pedirMe = () => api.get('/auth/me') as Promise<{ data: User }>
    ;(recogerMeTemprano() ?? pedirMe())
      .catch(async (e: { response?: { status?: number } }) => {
        if (e?.response?.status !== 401) throw e
        await refrescarSesionAlArrancar()
        return pedirMe()
      })
      .then((res: { data: User }) => { setUser(res.data) })
      .catch(() => {
        try { localStorage.removeItem(SESSION_HINT_KEY) } catch { /* accesorio: almacenamiento bloqueado */ }
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  // Cola offline y copia de BI: de la persona y empresa con sesión (H4/M2 del 05).
  const userId = user?.id ?? null
  const orgId = (user?.organization_id as string | null | undefined) ?? null
  useEffect(() => {
    establecerDuenoDeLaCola(userId ? { user_id: userId, org_id: orgId } : null)
    fijarAmbitoSinConexion(userId, orgId)
    // Lo que esta persona dejó sin subir en este navegador sale al volver a entrar.
    if (userId && navigator.onLine) void syncPending(api).catch(() => { /* accesorio: se reintenta al reconectar */ })
  }, [userId, orgId])

  // Aviso de imputaciones offline que no se pudieron subir tras varios intentos.
  useEffect(() => {
    const handler = (e: Event) => {
      const count = (e as CustomEvent<{ count?: number }>).detail?.count ?? 0
      if (count > 0) toast.warning(t('authcontext.imputaciones_offline_abandonadas', { count }), 10000)
    }
    window.addEventListener('offline:imputaciones-abandonadas', handler)
    return () => window.removeEventListener('offline:imputaciones-abandonadas', handler)
  }, [toast, t])

  // PENDIENTE 153: la subida de auditorías hechas sin conexión ha fallado; siguen en este navegador.
  useEffect(() => {
    const handler = (e: Event) => {
      const count = (e as CustomEvent<{ count?: number }>).detail?.count ?? 0
      toast.warning(t('authcontext.auditorias_sin_subir', { count }), 10000)
    }
    window.addEventListener(EVENTO_AUDITORIAS_SIN_SUBIR, handler)
    return () => window.removeEventListener(EVENTO_AUDITORIAS_SIN_SUBIR, handler)
  }, [toast, t])

  // Fetch idle timeout settings whenever a user session is active
  // PENDIENTE 72: espera a que la pantalla tenga sus datos (src/lib/marcoDiferido.ts); el plazo es de minutos.
  const marco = useMarcoAbierto()
  useEffect(() => {
    if (!user || !marco) return
    let vigente = true
    // PENDIENTE 132: el superadmin sin empresa elegida no la pide (daba 409 `empresa_requerida` en cada entrada).
    void puedePedirDatosDeEmpresa(user).then(puede => {
      if (!puede || !vigente) return
      return api.get('/settings/general').then((res: { data: Array<{ key: string; value: string }> }) => {
        const settings = res.data || []
        const find = (k: string): string | undefined => settings.find(s => s.key === k)?.value
        const enabled = find('idle_timeout_enabled')
        const minutes = find('idle_timeout_minutes')
        if (enabled !== undefined) setIdleEnabled(enabled === 'true')
        if (minutes !== undefined) setIdleMinutes(Math.max(1, parseInt(minutes, 10) || 30))
      })
    }).catch((e: unknown) => {
      // PENDIENTE 153: sin los ajustes se queda el cierre por inactividad por defecto; se deja constancia.
      console.warn('[sesión] no se han podido leer los ajustes de inactividad', e)
    })
    return () => { vigente = false }
  }, [user, marco])

  // Listen for session-expired events fired by the axios interceptor when
  // a token refresh fails. Show a brief message before clearing the session.
  useEffect(() => {
    const handler = () => {
      clearSessionStorage()
      limpiarDatosDeSesion()
      setUser(null)
      setSessionExpired(true)
      // Auto-clear the banner after 4 seconds so the login page is clean
      setTimeout(() => setSessionExpired(false), SESSION_EXPIRED_NOTICE_MS)
    }
    window.addEventListener('auth:session-expired', handler)
    return () => window.removeEventListener('auth:session-expired', handler)
  }, [])

  // 429 — Rate limit global handler: shows a toast whenever any endpoint is throttled
  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent<{ retryAfter?: number }>).detail
      const retryAfter = detail?.retryAfter
      // Auditoría 22-11-2026 (M6 del 05): antes en castellano fijo.
      const msg = retryAfter
        ? t('authcontext.demasiadas_peticiones_espera', { segundos: retryAfter })
        : t('authcontext.demasiadas_peticiones')
      toast.warning(msg, 5000)
    }
    window.addEventListener('api:rate-limited', handler)
    return () => window.removeEventListener('api:rate-limited', handler)
  }, [toast, t])

  const acceptSession = useCallback((userData: User): void => {
    localStorage.setItem(SESSION_HINT_KEY, '1')
    setUser(userData)
    setSessionExpired(false)
    // Las rutas cerradas por el rol llegan completas en /auth/me (el paso de
    // MFA o de passkey devuelve un usuario sin ellas).
    api.get('/auth/me').then((res: { data: User }) => setUser(res.data)).catch(() => { /* la sesión ya está */ })
  }, [])

  const login = useCallback(async (username: string, password: string): Promise<User> => {
    const { data } = await api.post('/auth/login', { username, password }) as { data: { user: User } }
    // Tokens are now stored in httpOnly cookies set by the server.
    // We only keep the user profile in React state (never in localStorage).
    acceptSession(data.user)
    return data.user
  }, [acceptSession])

  const logout = useCallback(async (): Promise<void> => {
    // Notify subscribers (chat presence, etc.) BEFORE invalidating the cookie
    // so they can stop firing requests that would otherwise return 401.
    try { window.dispatchEvent(new CustomEvent('auth:logout-start')) } catch { /* noop */ }
    // SLO SAML (23-11-2026): si entró por SAML y su IdP tiene logout, el backend
    // devuelve la URL del IdP para cerrar también allí la sesión.
    let urlSloSaml: string | null = null
    let ssoId: string | null = null
    try { ssoId = localStorage.getItem(CLAVE_SSO_DE_LA_SESION); localStorage.removeItem(CLAVE_SSO_DE_LA_SESION) } catch { /* accesorio */ }
    try {
      const { data } = await api.post<{ saml_logout_url?: string | null }>('/auth/logout')
      urlSloSaml = data?.saml_logout_url ?? null
    } catch { /* noop */ }
    // Clear all session-scoped storage (cookie hint, per-user AI conv id,
    // notification-permission flag, etc.). UI prefs are kept on purpose.
    clearSessionStorage()
    limpiarDatosDeSesion()
    setUser(null)
    if (urlSloSaml && /^https:\/\//.test(urlSloSaml)) { window.location.assign(urlSloSaml); return }
    // PENDIENTE 63: entró por OIDC (Entra ID): cerrar también allí, o en un puesto compartido el siguiente
    // volvería a entrar como el anterior sin contraseña.
    if (ssoId) {
      try {
        const { data } = await authApi.ssoLogout(ssoId, `${window.location.origin}/login`)
        if (data?.logout_url && /^https?:\/\//.test(data.logout_url)) window.location.assign(data.logout_url)
      } catch { /* accesorio: la sesión propia ya está cerrada */ }
    }
  }, [])

  const puede = useCallback((capacidad: Capacidad): boolean => tieneCapacidad(user?.capacidades, capacidad), [user])

  const canOpen = useCallback((path: string): boolean => {
    const blocked = Array.isArray(user?.blocked_routes) ? (user?.blocked_routes as string[]) : []
    return !blocked.some(b => path === b || path.startsWith(b + '/'))
  }, [user])

  // Idle timeout — only active when user is logged in
  const { showWarning, secondsLeft, dismiss } = useIdleTimeout({
    enabled: !!user && idleEnabled,
    timeoutMinutes: idleMinutes,
    onTimeout: logout,
    warningSeconds: 60,
  })
  // Auditoria 2026-11 (#41): el aviso de sesion era un overlay sin trampa de
  // foco ni Esc. Esc = "continuar sesion" (lo mismo que el boton principal).
  const avisoRef = useDialogo<HTMLDivElement>(showWarning, dismiss)

  return (
    <AuthContext.Provider value={{ user, setUser, loading, login, acceptSession, logout, puede, canOpen, sessionExpired }}>
      {children}
      {showWarning && (
        <div role="presentation" className="auth-context-fondo-modal">
          <div ref={avisoRef} role="alertdialog" aria-modal="true" aria-labelledby="aviso-sesion-titulo" aria-describedby="aviso-sesion-texto" tabIndex={-1} className="auth-context-tarjeta">
            <div aria-hidden="true" className="auth-context-icono-grande">⏱️</div>
            <h3 id="aviso-sesion-titulo" className="auth-context-titulo">
              {t('authcontext.sesion_a_punto_de_expirar')}
            </h3>
            <p id="aviso-sesion-texto" className="auth-context-mensaje">
              {t('authcontext.tu_sesion_se_cerrara_por_inactividad_en')}{' '}
              <strong className={`${secondsLeft <= 15 ? 'auth-context-cuenta-atras-urgente' : 'auth-context-cuenta-atras-normal'}`}>
                {secondsLeft}s
              </strong>.
            </p>
            <div className="auth-context-acciones">
              <Button onClick={dismiss}>
                {t('authcontext.continuar_sesion')}
              </Button>
              <Button variant="secondary" onClick={logout}>
                {t('authcontext.cerrar_sesion')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </AuthContext.Provider>
  )
}

export const useAuth = (): AuthContextValue => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
