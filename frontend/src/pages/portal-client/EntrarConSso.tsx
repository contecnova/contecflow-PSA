/**
 * Portal de clientes: «Entrar con Microsoft» (Entra ID) u otro proveedor SSO del portal (PENDIENTE 63 [M4]).
 *
 * El proveedor vuelve a `/portal?code=…&state=…`; aquí se canjea el código (el backend valida state, PKCE, nonce,
 * firma, aud, iss y tid) y se abre la sesión del portal. Sin dependencias del contexto del portal (se le pasan
 * `t`, el canje y el traductor de errores) para no crear un ciclo de imports.
 */
import { useEffect, useRef, useState } from 'react'
import { Button } from '../../components/ui'
import { crearClienteDeApi } from '../../services/api/clienteBase'

/** Clave local con el proveedor por el que se entró (para cerrar también allí la sesión). */
export const CLAVE_SSO_DEL_PORTAL = 'portal_sso_config'
/** Proveedor elegido mientras se va y vuelve del proveedor (solo esta pestaña). */
const CLAVE_EN_CURSO = 'portal_sso_en_curso'
/** Espera antes de pedir los proveedores del dominio mientras se escribe el correo. */
const ESPERA_AL_ESCRIBIR_MS = 400

const api = crearClienteDeApi({ withCredentials: true })

export interface ProveedorSso { id: string; name: string; provider: string }

const vuelta = () => `${window.location.origin}/portal`

/** Pide al backend la URL de cierre del proveedor y va allí (si la publica). Nunca lanza. */
export async function cerrarEnElProveedor(configId: string): Promise<void> {
  try {
    const { data } = await api.get(`/portal/auth/sso/${encodeURIComponent(configId)}/logout`,
      { params: { post_logout_redirect_uri: vuelta() } })
    const url = (data as { logout_url?: string | null })?.logout_url
    if (url && /^https?:\/\//.test(url)) window.location.assign(url)
  } catch { /* accesorio: la sesión del portal ya está cerrada; la del proveedor caduca sola */ }
}

interface Props {
  email: string
  t: (clave: string, vars?: Record<string, string | number | null | undefined>) => string
  entrar?: (configId: string, code: string, state: string, redirectUri: string) => Promise<unknown>
  onError: (mensaje: string) => void
  mensajeError?: (e: unknown, fallback: string) => string
}

export function BotonesSsoDelPortal({ email, t, entrar, onError, mensajeError }: Props) {
  const [proveedores, setProveedores] = useState<ProveedorSso[]>([])
  const [yendo, setYendo] = useState(false)
  const canjeado = useRef(false)
  const error = (e: unknown) => onError(mensajeError ? mensajeError(e, t('sso_error')) : t('sso_error'))

  // Vuelta del proveedor: canjear el código una sola vez.
  useEffect(() => {
    const q = new URLSearchParams(window.location.search)
    const code = q.get('code'), state = q.get('state')
    let configId: string | null = null
    try { configId = sessionStorage.getItem(CLAVE_EN_CURSO) } catch { /* accesorio: sin almacenamiento no hay vuelta */ }
    if (!code || !state || !configId || !entrar || canjeado.current) return
    canjeado.current = true
    try { sessionStorage.removeItem(CLAVE_EN_CURSO) } catch { /* accesorio */ }
    window.history.replaceState({}, '', '/portal')
    setYendo(true)
    entrar(configId, code, state, vuelta()).catch(error).finally(() => setYendo(false))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps -- el código SSO se canjea una sola vez al cargar la página

  // Proveedores del dominio del correo (o los de la empresa del host, sin correo).
  useEffect(() => {
    const id = window.setTimeout(() => {
      api.get('/portal/auth/sso/providers', email.includes('@') ? { params: { email } } : undefined)
        .then(({ data }) => setProveedores(Array.isArray(data) ? data as ProveedorSso[] : []))
        .catch(() => setProveedores([]))   // accesorio: sin proveedores queda el correo y la contraseña
    }, ESPERA_AL_ESCRIBIR_MS)
    return () => window.clearTimeout(id)
  }, [email])

  const ir = async (p: ProveedorSso) => {
    setYendo(true); onError('')
    try {
      try { sessionStorage.setItem(CLAVE_EN_CURSO, p.id) } catch { /* accesorio */ }
      const { data } = await api.get(`/portal/auth/sso/${encodeURIComponent(p.id)}/authorize`,
        { params: { redirect_uri: vuelta() } })
      const url = (data as { authorization_url?: string })?.authorization_url
      if (url) { window.location.assign(url); return }
      onError(t('sso_error'))
    } catch (e) { error(e) }
    setYendo(false)
  }

  if (!proveedores.length) return null
  return (
    <div className="u-stack-12" role="group" aria-label={t('sso_grupo')}>
      <div className="u-text3-xs" aria-hidden="true">{t('sso_o')}</div>
      {proveedores.map(p => (
        <Button key={p.id} variant="secondary" size="lg" loading={yendo} onClick={() => void ir(p)}>
          {yendo ? t('sso_redirigiendo') : t('sso_entrar_con', { name: p.name })}
        </Button>
      ))}
    </div>
  )
}
