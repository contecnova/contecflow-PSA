/**
 * Shared context, auth, API client, and styles for the client portal.
 * Import from here in all portal-client sub-pages.
 */
import { PRODUCT_FULL_NAME, PRODUCT_NAME } from '../../constants/brand'
import React, { createContext, useContext, useState, useEffect, useId } from 'react'
import { type AxiosResponse } from 'axios'
import { useQuery } from '@tanstack/react-query'
import { IDIOMA_FUENTE, diccionarioDelPortal, idiomaDelPortalListo, idiomasActivosDelPortal, prepararIdiomaDelPortal } from '../../i18n/portalIdiomas'
import { STATUS_CFG } from '../../constants/sharedStatus'
import { useIdleTimeout } from '../../hooks/useIdleTimeout'
import { crearClienteDeApi, desenvolverSobre } from '../../services/api/clienteBase'
import StatusBadge from '../../components/ui/StatusBadge'
import { useDialogo } from '../../components/ui/useDialogo'
import { TextosDeInterfazProvider, type TraductorDeCodigos } from '../../components/ui/useTextoUi'
import { mensajeDeError } from '../../utils/mensajeDeError'
import { Button, EnlaceBoton, Pulsable, Input, Aviso } from '../../components/ui'
import { Timer, Map as MapIcon, Headphones, FlaskConical, Receipt } from 'lucide-react'
import { OlvideMiContrasena } from './RecuperarContrasena'  // 23-11-2026: «¿Olvidaste tu contraseña?»
import { borrarCachesDeApi, CLAVES_DE_SESION_DEL_PORTAL, vaciarCacheDeConsultas } from '../../utils/limpiezaDeSesion'
import './portalClientContext.css'
import { BotonesSsoDelPortal, CLAVE_SSO_DEL_PORTAL, cerrarEnElProveedor } from './EntrarConSso'  // PENDIENTE 63

// ── API client ────────────────────────────────────────────────────────────────
// Instancia propia: el portal de clientes tiene su propia sesión y su propio
// manejo de 401 (no debe disparar el refresco de la sesión de empleado).
export const CLIENT_API = crearClienteDeApi({ withCredentials: true })  // base y límite comunes (19-11-2026)

// Desenvuelve los dos sobres del servidor, como el cliente de la aplicación.
// Auditoría 2026-11: solo desenvolvía las listas, y desde julio el login del
// portal responde `{data, meta}`; `res.data.client` salía vacío y nadie podía
// entrar. 23-11-2026: la misma función que `_core.ts` (`desenvolverSobre`).
CLIENT_API.interceptors.response.use((res: AxiosResponse<unknown>) => desenvolverSobre(res))

// ─────────────────────────────────────────────────────────────────────────────
// La sesion del portal de cliente
//
// Auditoria 2026-09 (modo estricto): `createContext(null)` sin argumento de tipo
// fija el contexto a `null` **para siempre**, asi que `useClientAuth()` devolvia
// `null` y cualquier `const { login } = useClientAuth()` era un error que nadie
// veia. Declarar el valor del contexto es lo que arregla los 15 errores de este
// fichero de raiz.
//
// El contexto puede ser `null` de verdad —fuera del proveedor no hay sesion— y
// eso queda en el tipo a proposito: `useClientAuth()` devuelve
// `SesionDeCliente | null` y quien lo use tiene que decidir que hace sin sesion.
// ─────────────────────────────────────────────────────────────────────────────

/** El cliente autenticado, con lo que el portal puede o no puede hacer. */
export interface ClienteDelPortal {
  id?: string | number
  email?: string
  name?: string
  full_name?: string
  /** Solo el idioma que eligió a mano (`null` si no eligió). PENDIENTE 64. */
  language?: string | null
  /** Eslabones (3) y (4) de la cadena del idioma: su empresa y la instalación. */
  idioma_de_la_empresa?: string | null
  idioma_de_la_instalacion?: string | null
  /** PENDIENTE 97: los idiomas que ofrece el portal de su empresa y el de por defecto. */
  idiomas_activos?: string[] | null
  idioma_por_defecto?: string | null
  organization_name?: string
  company?: string
  project_id?: string | number | null
  project_ids?: Array<string | number>
  projects?: unknown[]
  can_approve_deliverables?: boolean
  can_request_changes?: boolean
  can_view_budget?: boolean
  can_view_team?: boolean
  /** 23-11-2026: contraseña generada por el sistema (alta o «Reenviar acceso»):
   *  el portal solo enseña la pantalla de cambio hasta cambiarla. */
  must_change_password?: boolean
}

/** Una empresa en la que vale la contraseña (migración 208: el correo del
 *  portal es único por empresa; con varias, el portal pregunta). */
export interface EmpresaDelPortal { id: string; name: string }

/** Resultado del login cuando la contraseña vale en varias empresas: no hay
 *  sesión hasta elegir una. */
export interface EleccionDeEmpresa { elegirEmpresa: EmpresaDelPortal[] }

/** Código de acceso del portal (`/portal?empresa=<código>`): resuelve la empresa
 *  sin preguntar. Un código que no casa se ignora en el servidor. */
export function codigoDeAccesoDelPortal(): string | undefined {
  try {
    return new URLSearchParams(window.location.search).get('empresa')?.trim() || undefined
  } catch { return undefined }
}

/** Lo que el proveedor de sesion ofrece a sus hijos. */
export interface SesionDeCliente {
  client: ClienteDelPortal | null
  /** Con `organizationId`, entra en esa empresa (segunda vuelta). Devuelve el
   *  cliente o, si la contraseña vale en varias empresas, `EleccionDeEmpresa`. */
  login: (email: string, password: string, organizationId?: string) => Promise<unknown>
  /** PENDIENTE 63: canjea el código del proveedor SSO (Entra ID) y abre la sesión del portal. */
  entrarConSso?: (configId: string, code: string, state: string, redirectUri: string) => Promise<unknown>
  logout: () => Promise<void>
  /** Tras el cambio obligatorio de contraseña: quita la marca y abre el portal. */
  contrasenaCambiada?: () => void
  /** `false` mientras se comprueba la sesion contra el servidor: distinto de
   *  «no hay sesion», y por eso es un campo aparte y no un `client === null`. */
  isReady: boolean
}

// ── Language Context ──────────────────────────────────────────────────────────
// Incidencia 5 (23-11-2026): sin proveedor, inglés (el idioma por defecto del portal).
export const LangContext = createContext('en')
/** Revisión 2026-11: las traducciones que personaliza el administrador llegan
 *  con la marca del portal (`/portal/branding`). Antes se leían del
 *  localStorage, que solo existía en el navegador del administrador. */
export type TraduccionesDelPortal = Record<string, Record<string, string>>
export const PortalCustomContext = createContext<TraduccionesDelPortal>({})

/** PENDIENTE 131 (22-12-2026): los diccionarios se cargan por idioma (`portalIdiomas.ts`); aquí solo se lee lo
 *  cargado. `ProveedorDeIdiomaDelPortal` no pinta el portal hasta tener el idioma activo y el fuente. */

/**
 * Da el idioma del portal a sus hijos cuando su diccionario (y el castellano, respaldo de las claves) ya está
 * descargado. Al cambiar de idioma sigue enseñando el anterior hasta que llega el nuevo, sin parpadeo; la primera vez
 * no pinta nada (el chunk del idioma tarda lo que una petición pequeña). Sustituye a `<LangContext.Provider>`.
 */
export function ProveedorDeIdiomaDelPortal({ lang, children }: { lang: string; children?: React.ReactNode }) {
  const [listo, setListo] = useState<string | null>(() => (idiomaDelPortalListo(lang) ? lang : null))
  useEffect(() => {
    if (idiomaDelPortalListo(lang)) { setListo(lang); return }
    let vigente = true
    prepararIdiomaDelPortal(lang)
      .then(() => { if (vigente) setListo(lang) })
      .catch((e: unknown) => {
        // Sin red para el chunk: se sigue con lo que haya (el fuente, si llegó) en vez de dejar la pantalla en blanco.
        console.warn('[portal] no se ha podido cargar el idioma', lang, e)
        if (vigente) setListo(lang)
      })
    return () => { vigente = false }
  }, [lang])
  if (listo == null) return null
  return <LangContext.Provider value={listo}>{children}</LangContext.Provider>
}

/** Código del idioma de la pantalla del portal (traducción en tiempo real, 16-11-2026):
 *  se manda como `?lang=` a la KB para recibir la versión publicada en ese idioma. */
export function useIdiomaDelPortal(): string {
  return useContext(LangContext)
}

/** Rellena los `{{x}}` de un texto del portal (16-11-2026). */
export function rellenar(texto: string, vars: Record<string, string | number | null | undefined> = {}): string {
  return texto.replace(/\{\{(\w+)\}\}/g, (_m, k: string) => String(vars[k] ?? ''))
}

/** Variables de un texto del portal: `t(<clave>, { n: 3 })` rellena `{{n}}`. */
export type VariablesDelPortal = Record<string, string | number | null | undefined>
/** El traductor del portal (8 idiomas). */
export type TraductorDelPortal = (key: string, vars?: VariablesDelPortal) => string

/** Texto de `key` en `lang` con las personalizaciones del administrador; sin hooks. */
export function textoDelPortal(lang: string, key: string, custom: TraduccionesDelPortal = {}): string {
  if (custom[lang]?.[key]) return custom[lang][key]
  // PENDIENTE 70: el último respaldo es el idioma fuente de los textos (antes 'es' escrito aquí).
  if (custom[IDIOMA_FUENTE]?.[key] && !diccionarioDelPortal(lang)?.[key]) return custom[IDIOMA_FUENTE][key]
  return diccionarioDelPortal(lang)?.[key] || diccionarioDelPortal(IDIOMA_FUENTE)?.[key] || key
}

/** Traductor del portal de clientes: lee los diccionarios `i18n/portal/*` (8
 *  idiomas). Todo texto visible del portal pasa por aquí, nunca por el
 *  traductor de operador (`useAppLang`/`useAppT`, solo es/en/zh). 16-11-2026:
 *  acepta variables (`{{x}}`) como segundo argumento. */
export function useLang(): TraductorDelPortal {
  const lang = useContext(LangContext)
  const custom = useContext(PortalCustomContext)
  return (key: string, vars?: VariablesDelPortal): string => {
    const texto = textoDelPortal(lang, key, custom)
    return vars ? rellenar(texto, vars) : texto
  }
}

/** Error del servidor con código estable (`err_srv.<code>`, 16-11-2026) en el
 *  idioma del portal; null si el portal no tiene ese código (se enseña `detail`). */
export function traductorDeCodigosDelPortal(lang: string, custom: TraduccionesDelPortal = {}): TraductorDeCodigos {
  return (codigo, params) => {
    const clave = `err_srv.${codigo}`
    const texto = textoDelPortal(lang, clave, custom)
    if (!texto || texto === clave) return null
    return params ? rellenar(texto, params as VariablesDelPortal) : texto
  }
}

/** Mensaje de un error del servidor para el cliente: el código traducido a su
 *  idioma o, si no lo hay, `fallback` (y antes el `detail`). Sustituye a
 *  `extractErr` en el portal (16-11-2026). */
export function useErrorDelPortal(): (e: unknown, fallback: string) => string {
  const lang = useContext(LangContext)
  const custom = useContext(PortalCustomContext)
  const traducirCodigo = traductorDeCodigosDelPortal(lang, custom)
  return (e, fallback) => mensajeDeError(e, traducirCodigo, fallback)
}

/** Da al kit (Spinner, Modal, Pagination, Confirm…) y al aviso global los
 *  textos del portal, en sus 8 idiomas (16-11-2026). Fuera de esto, el kit usa
 *  el traductor de operador (es/en/zh). */
export function TextosDeInterfazDelPortal({ children }: { children?: React.ReactNode }) {
  const lang = useContext(LangContext)
  const custom = useContext(PortalCustomContext)
  const t = useLang()
  return (
    <TextosDeInterfazProvider t={(clave, params) => t(clave, params)} lang={lang}
      errorDelServidor={traductorDeCodigosDelPortal(lang, custom)}>
      {children}
    </TextosDeInterfazProvider>
  )
}

// ── Client Auth Context ───────────────────────────────────────────────────────
export const ClientAuthContext = createContext<SesionDeCliente | null>(null)
export function useClientAuth() { return useContext(ClientAuthContext) }

/** Las traducciones que personaliza el administrador (`/portal/branding`) para
 *  todo el portal. 16-11-2026: va por ENCIMA de `TextosDeInterfazDelPortal`
 *  para que el kit (Spinner, Pagination, Confirm…) y el aviso global también
 *  las usen; antes se daban dentro de la aplicación y el proveedor del kit,
 *  montado más arriba, no las veía. */
export function PersonalizacionesDelPortal({ children }: { children?: React.ReactNode }) {
  const client = useClientAuth()?.client ?? null
  const { data: marca } = useQuery({
    queryKey: ['portal-branding'],
    queryFn: () => CLIENT_API.get('/portal/branding').then(r => r.data),
    enabled: !!client,
  })
  return (
    <PortalCustomContext.Provider value={(marca as { translations?: Record<string, Record<string, string>> } | undefined)?.translations ?? {}}>
      {children}
    </PortalCustomContext.Provider>
  )
}

function _pickClientUiFields(client: ClienteDelPortal | null) {
  if (!client) return null
  const {
    id,
    email,
    name,
    full_name,
    language,
    idioma_de_la_empresa,
    idioma_de_la_instalacion,
    idiomas_activos,
    idioma_por_defecto,
    organization_name,
    company,
    project_id,
    project_ids,
    projects,
    can_approve_deliverables,
    can_request_changes,
    can_view_budget,
    can_view_team,
    must_change_password,
    phone,
    job_title,
  } = client as ClienteDelPortal & { phone?: string | null; job_title?: string | null }
  return {
    id,
    email,
    name,
    full_name: full_name || name,
    language,
    idioma_de_la_empresa,
    idioma_de_la_instalacion,
    idiomas_activos: Array.isArray(idiomas_activos) ? idiomas_activos : null,
    idioma_por_defecto: idioma_por_defecto ?? null,
    organization_name,
    company,
    project_id,
    project_ids: Array.isArray(project_ids) ? project_ids : (project_id ? [project_id] : []),
    projects: Array.isArray(projects) ? projects : [],
    can_approve_deliverables: Boolean(can_approve_deliverables),
    can_request_changes: Boolean(can_request_changes),
    can_view_budget: Boolean(can_view_budget),
    can_view_team: Boolean(can_view_team),
    must_change_password: Boolean(must_change_password),
    // Auditoría 2026-11: sin estos dos, el perfil se abría vacío y al guardar
    // los borraba.
    phone: phone ?? null,
    job_title: job_title ?? null,
  }
}

// 23-11-2026: localStorage puede estar bloqueado (modo privado, política del navegador): nunca debe tumbar el portal.
const leerAlmacen = (clave: string): string | null => {
  try { return localStorage.getItem(clave) } catch { /* accesorio: sin almacenamiento */ return null }
}
const guardarAlmacen = (clave: string, valor: string) => {
  try { localStorage.setItem(clave, valor) } catch { /* accesorio: sin almacenamiento, la sesión no se recuerda entre visitas */ }
}
const borrarAlmacen = (clave: string) => {
  try { localStorage.removeItem(clave) } catch { /* accesorio: sin almacenamiento */ }
}

/** PENDIENTE 150 (22-12-2026): en el navegador solo queda una PISTA de que hubo sesión y las preferencias de idioma
 *  (para abrir en el idioma bueno antes de que responda el servidor). Nada de la persona: ni nombre, ni correo, ni
 *  ids; el perfil vive en memoria y se pide a `/portal/auth/me` al abrir (la sesión es la cookie del servidor). */
export const CLAVE_PISTA_DEL_PORTAL = 'portal_sesion'
export function pistaDelPortal(ficha: Record<string, unknown> | null | undefined): string {
  const f = ficha || {}
  return JSON.stringify({
    language: f.language ?? null,
    idioma_de_la_empresa: f.idioma_de_la_empresa ?? null,
    idioma_de_la_instalacion: f.idioma_de_la_instalacion ?? null,
    idiomas_activos: Array.isArray(f.idiomas_activos) ? f.idiomas_activos : null,
    idioma_por_defecto: f.idioma_por_defecto ?? null,
  })
}

export function ClientAuthProvider({ children }: { children?: React.ReactNode }) {
  const traducir = useLang()
  // PENDIENTE 150: el perfil no se guarda en el navegador; hasta que responde `/me` se muestra la carga.
  const [client, setClient] = useState<ClienteDelPortal | null>(null)
  const [isReady, setIsReady] = useState(false)
  const [idleEnabled, setIdleEnabled] = useState(false)
  const [idleMinutes, setIdleMinutes] = useState(30)
  useEffect(() => {
    let mounted = true
    // Only probe /portal/auth/me when localStorage has a hint that a portal
    // session existed in this browser. First-time visitors of /portal go
    // straight to the login screen without a noisy 401 in the console.
    borrarAlmacen('client_user')   // lo que guardaban las versiones anteriores (con datos de la persona)
    const hasPortalHint = !!leerAlmacen(CLAVE_PISTA_DEL_PORTAL)
    if (!hasPortalHint) {
      setIsReady(true)
      return () => { mounted = false }
    }
    CLIENT_API.get('/portal/auth/me')
      .then((res) => {
        if (!mounted) return
        const me = _pickClientUiFields(res?.data)
        setClient(me)
        if (me) guardarAlmacen(CLAVE_PISTA_DEL_PORTAL, pistaDelPortal(me))
        else borrarAlmacen(CLAVE_PISTA_DEL_PORTAL)
        setIsReady(true)
      })
      .catch(() => {
        // Caso esperado: la sesión caducó (401); se vuelve a la pantalla de entrada sin avisar.
        if (!mounted) return
        setClient(null)
        borrarAlmacen(CLAVE_PISTA_DEL_PORTAL)
        setIsReady(true)
      })
    return () => { mounted = false }
  }, [])
  const login = async (email: string, password: string, organizationId?: string) => {
    const res = await CLIENT_API.post('/portal/auth/login', {
      email, password,
      organization_id: organizationId || undefined,
      organization_code: codigoDeAccesoDelPortal(),
    })
    if (res.data?.choose_organization) {
      return { elegirEmpresa: (res.data.organizations || []) as EmpresaDelPortal[] } satisfies EleccionDeEmpresa
    }
    return aceptarSesion(res)
  }
  const entrarConSso = async (configId: string, code: string, state: string, redirectUri: string) => {
    const res = await CLIENT_API.post(`/portal/auth/sso/${encodeURIComponent(configId)}/callback`,
      { code, state, redirect_uri: redirectUri })
    // Para cerrar también la sesión del proveedor al salir (puestos compartidos en planta).
    guardarAlmacen(CLAVE_SSO_DEL_PORTAL, configId)
    return aceptarSesion(res)
  }
  const aceptarSesion = (res: AxiosResponse) => {
    const clientData = _pickClientUiFields(res.data.client)
    // 29-11-2026 (revisión multitenant): nada de la sesión anterior en la caché.
    vaciarCacheDeConsultas()
    guardarAlmacen(CLAVE_PISTA_DEL_PORTAL, pistaDelPortal(clientData))
    if (res.data.client?.language) {
      guardarAlmacen('portal_lang', res.data.client.language)
    }
    setClient(clientData)
    return res.data.client
  }
  const contrasenaCambiada = () => {
    setClient((c) => {
      if (!c) return c
      return { ...c, must_change_password: false }
    })
  }
  const logout = async () => {
    const ssoId = leerAlmacen(CLAVE_SSO_DEL_PORTAL)
    try { await CLIENT_API.post('/portal/auth/logout') } catch { /* accesorio: si el servidor no responde, la sesión local se cierra igualmente */ }
    borrarAlmacen(CLAVE_SSO_DEL_PORTAL)
    // 29-11-2026 (revisión multitenant): antes solo se borraba `client_user` y la caché
    // de react-query (claves sin el id del cliente) seguía enseñando al siguiente
    // cliente de la misma pestaña las facturas y tickets del anterior.
    CLAVES_DE_SESION_DEL_PORTAL.forEach(borrarAlmacen)
    vaciarCacheDeConsultas()
    void borrarCachesDeApi()
    setClient(null)
    if (ssoId) await cerrarEnElProveedor(ssoId)
  }

  useEffect(() => {
    if (!client) return
    CLIENT_API.get('/portal/auth/session-config')
      .then((res) => {
        const cfg = res?.data || {}
        setIdleEnabled(Boolean(cfg.idle_timeout_enabled))
        setIdleMinutes(Math.max(1, parseInt(cfg.idle_timeout_minutes, 10) || 30))
      })
      .catch(() => {
        // accesorio: sin configuración de sesión se mantienen los valores seguros por defecto.
        setIdleEnabled(false)
        setIdleMinutes(30)
      })
  }, [client])

  const { showWarning, secondsLeft, dismiss } = useIdleTimeout({
    enabled: !!client && idleEnabled,
    timeoutMinutes: idleMinutes,
    onTimeout: logout,
    warningSeconds: 60,
  })
  // Auditoria 2026-11 (#41): trampa de foco y Esc (= continuar sesion).
  const avisoRef = useDialogo<HTMLDivElement>(showWarning, dismiss)

  return (
    <ClientAuthContext.Provider value={{ client, login, entrarConSso, logout, contrasenaCambiada, isReady }}>
      {children}
      {showWarning && (
        <div role="presentation" className="portal-client-context-fondo-modal">
          <div ref={avisoRef} role="alertdialog" aria-modal="true" aria-labelledby="aviso-portal-titulo" aria-describedby="aviso-portal-texto" tabIndex={-1} className="portal-client-context-tarjeta">
            <div aria-hidden="true" className="poclco-icono-temporizador"><Timer size={28} /></div>
            <h3 id="aviso-portal-titulo" className="poclco-titulo-modal">
              {traducir('portalclientcontext.sesion_a_punto_de_expirar')}
            </h3>
            <p id="aviso-portal-texto" className="poclco-texto-modal">
              {traducir('portalclientcontext.tu_sesion_del_portal_se_cerrara_por')}{' '}
              <strong className={`${secondsLeft <= 15 ? 'portal-client-context-cuenta-atras-urgente' : 'portal-client-context-cuenta-atras-normal'}`}>
                {secondsLeft}s
              </strong>.
            </p>
            <div className="poclco-fila-centrada">
              <Button onClick={dismiss}>
                {traducir('portalclientcontext.continuar_sesion')}
              </Button>
              <Button variant="secondary" onClick={logout}>
                {traducir('portalclientcontext.cerrar_sesion')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </ClientAuthContext.Provider>
  )
}

// ── Shared styles ─────────────────────────────────────────────────────────────
export const S = {
  page: { minHeight: '100vh', background: 'var(--surface-0)', color: 'var(--text-1)', fontFamily: "'Inter', system-ui, sans-serif" },
  card: { background: 'var(--surface-1)', border: '1px solid var(--surface-4)', borderRadius: 'var(--radius-lg)', padding: 'var(--space-4) var(--space-5)' },
  btn: { background: 'var(--accent)', border: 'none', borderRadius: 8, padding: 'var(--space-3) var(--space-4)', color: 'var(--portal-bg)', fontSize: "var(--text-md)", fontWeight: 700, cursor: 'pointer', fontFamily: 'inherit' },
  btnSec: { background: 'transparent', border: '1px solid var(--surface-4)', borderRadius: 8, padding: 'var(--space-3) var(--space-4)', color: 'var(--text-2)', fontSize: "var(--text-base)", cursor: 'pointer', fontFamily: 'inherit' },
  input: { background: 'var(--surface-4)', border: '1px solid var(--surface-4)', borderRadius: 8, padding: 'var(--space-3) var(--space-4)', color: 'var(--text-1)', fontSize: "var(--text-md)", outline: 'none', fontFamily: 'inherit', width: '100%', boxSizing: 'border-box' },
  label: { fontSize: "var(--text-xs)", fontWeight: 700, color: 'var(--text-2)', textTransform: 'uppercase', letterSpacing: '0.07em', display: 'block', marginBottom: 6 },
}

// ── Shared components ─────────────────────────────────────────────────────────
/** Nombre visible de un estado que manda el servidor (`in_progress`…), en el
 *  idioma del portal (`st_<código>`); nunca el código crudo (16-11-2026). */
export function useEtiquetaEstado() {
  const t = useLang()
  return (status?: string | null): string => {
    if (!status) return ''
    const clave = `st_${status}`
    const v = t(clave)
    if (v && v !== clave) return v
    // 16-11-2026: ya no se cae a `STATUS_CFG[status].label`, que está en
    // castellano; un estado nuevo sin clave sale con su código legible.
    const texto = String(status).replace(/_/g, ' ')
    return texto.charAt(0).toUpperCase() + texto.slice(1)
  }
}

export function Badge({ status }: { status?: string }) {
  const etiqueta = useEtiquetaEstado()
  const cfg = (status && STATUS_CFG[status]) || { label: status, color: 'var(--text-2)' }
  return <StatusBadge color={cfg.color}>{etiqueta(status)}</StatusBadge>
}

interface LangSelectorProps {
  onChange: (code: string) => void
  current?: string
  /** Variante para fondos oscuros. */
  dark?: boolean
}

export function LangSelector({ onChange, current, dark = false }: LangSelectorProps) {
  // PENDIENTE 97: solo los idiomas que ofrece el portal de la empresa del cliente (sin sesión, los 8).
  const idiomas = idiomasActivosDelPortal(useClientAuth()?.client as ClienteDelPortal | null | undefined)
  return (
    <div className="u-row-6">
      {idiomas.map(l => (
        <Pulsable className={`poclco-boton-empresa portal-client-context-boton-redondeado portal-client-context-idioma${current === l.code ? ' portal-client-context-idioma--activo' : ''}${dark ? ' portal-client-context-idioma--oscuro' : ''}`} key={l.code} onClick={() => onChange(l.code)}
          title={l.label}>
          {l.code.toUpperCase()}
        </Pulsable>
      ))}
    </div>
  )
}

export function LoginScreen({ _changeLang, _currentLang }: { _changeLang?: (code: string) => void; _currentLang?: string }) {
  const traducir = useLang()
  // Sin proveedor no hay sesion. Pasa solo si alguien monta esta pantalla
  // fuera del portal, y con el `?.` falla en el sitio y no cinco lineas mas
  // abajo con un «login is not a function».
  const login = useClientAuth()?.login
  const entrarConSso = useClientAuth()?.entrarConSso
  const errorDelPortal = useErrorDelPortal()
  const t = useLang()
  const idPrefix = useId()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [olvido, setOlvido] = useState(false)
  // Migración 208: la contraseña vale en varias empresas; se elige una.
  const [empresas, setEmpresas] = useState<EmpresaDelPortal[] | null>(null)

  const handleLogin = async (organizationId?: string) => {
    setError(''); setLoading(true)
    try {
      const r = await login?.(email, password, organizationId)
      const lista = (r as Partial<EleccionDeEmpresa> | undefined)?.elegirEmpresa
      setEmpresas(lista && lista.length ? lista : null)
    }
    catch { setError(t('login_error')) }
    finally { setLoading(false) }
  }
  const volverDeEmpresas = () => { setEmpresas(null); setPassword(''); setError('') }


  return (
    <div className="poclco-pagina-completa">
      {/* Brand panel (oculto en pantallas pequeñas) */}
      <div className="portal-login-brand poclco-panel-marca">
        <div className="poclco-fila-marca">
          <div className="poclco-logo-marca">◈</div>
          <div>
            <div className="poclco-nombre-producto">{PRODUCT_NAME}</div>
            <div className="poclco-lema-producto">{traducir('wiki.vis_portal_cliente')}</div>
          </div>
        </div>
        <div>
          <h1 className="poclco-titulo-bienvenida">
            {t('login_title')}
          </h1>
          <p className="poclco-descripcion-bienvenida">
            {t('login_subtitle')}
          </p>
          <div className="poclco-rejilla-dos-columnas">
            {[
              { n: 1, Icono: MapIcon },
              { n: 2, Icono: Headphones },
              { n: 3, Icono: FlaskConical },
              { n: 4, Icono: Receipt },
            ].map(({ n, Icono }) => (
              <div key={n} className="ds-card ds-card--compacto">
                <div className="u-sm-700 poclco-feat"><Icono size={14} aria-hidden="true" />{t(`login_feat_${n}_title`)}</div>
                <div className="u-text3-xs-mt2">{t(`login_feat_${n}_desc`)}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="u-text3-xs">
          © {new Date().getFullYear()} {PRODUCT_FULL_NAME} {traducir('portalclientcontext.portal_cliente')}
        </div>
      </div>

      {/* Form panel */}
      <div className="poclco-columna-formulario">
        <div className="poclco-contenedor-formulario">
          {olvido ? <OlvideMiContrasena onVolver={() => setOlvido(false)} /> : empresas ? (
            <div className="u-stack-14">
              <h2 className="poclco-titulo-seleccion">{t('portal_empresa.elegir_titulo')}</h2>
              <p className="poclco-descripcion-seleccion">{t('portal_empresa.elegir_explicacion')}</p>
              <div className="u-stack-12" role="group" aria-label={t('portal_empresa.elegir_titulo')}>
                {empresas.map(e => (
                  <div key={e.id}>
                    <Button className="poclco-boton-ancho-completo" size="lg" loading={loading} onClick={() => handleLogin(e.id)}>
                      {e.name}
                    </Button>
                  </div>
                ))}
              </div>
              {error && <Aviso tono="peligro">{error}</Aviso>}
              <Button variant="ghost" onClick={volverDeEmpresas}>{t('portal_empresa.volver')}</Button>
            </div>
          ) : (<>
          <h2 className="poclco-titulo-seleccion">{traducir('portalclientcontext.acceder_al_portal')}</h2>
          <p className="poclco-descripcion-seleccion">
            {traducir('portalclientcontext.usa_tu_correo_corporativo_para_acceder')}
          </p>
          <form onSubmit={e => { e.preventDefault(); void handleLogin() }} className="u-stack-14">
            <div>
              <Input label={t('login_email')} id={`${idPrefix}-email`} type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder={t('login_email_placeholder')} />
            </div>
            <div>
              <Input label={t('login_password')} id={`${idPrefix}-password`} type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••" />
            </div>
            {error && (
              <Aviso tono="peligro">{error}</Aviso>
            )}
            <Button className="poclco-boton-ancho-completo" size="lg" type="submit" loading={loading} disabled={!email || !password}>
              {loading ? t('login_loading') : t('login_btn')}
            </Button>
          </form>
          {/* PENDIENTE 63: «Entrar con Microsoft» (Entra ID) u otro proveedor SSO del portal. */}
          <BotonesSsoDelPortal email={email} t={t} entrar={entrarConSso} onError={setError} mensajeError={errorDelPortal} />
          {/* 24-11-2026: enlace, centrado y separado de «Entrar» (antes un botón con borde pegado al formulario). */}
          <div className="poclco-olvido">
            <Button variant="link" onClick={() => { setError(''); setOlvido(true) }}>{t('portal_recuperar.enlace')}</Button>
            <EnlaceBoton variant="ghost" externo href="/portal/ayuda">{t('ayuda.abrir')}</EnlaceBoton>
          </div>
          </>)}
        </div>
      </div>

      <style>{`
        @media (width <= 900px) {
          .portal-login-brand { display: none !important; }
        }
      `}</style>
    </div>
  )
}