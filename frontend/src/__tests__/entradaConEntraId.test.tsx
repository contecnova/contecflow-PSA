// PENDIENTE 63 [M4]: «Entrar con Microsoft» en el portal de clientes y campos de Entra ID en la configuración SSO.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const { get } = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('../services/api/clienteBase', async (orig) => ({ ...(await orig<object>()), crearClienteDeApi: () => ({ get }) }))
vi.mock('../services/api', () => ({ clientsApi: { list: vi.fn(() => Promise.resolve({ data: [
  { id: 'uuid-planta', code: 'PL-N', name: 'Planta Norte' }, { id: 'uuid-cli', code: 'CLI-1', name: 'Cliente Uno' }] })) } }))
vi.mock('../i18n/AppLangContext', () => ({ useAppT: () => (k: string) => k }))

import { BotonesSsoDelPortal, cerrarEnElProveedor } from '../pages/portal-client/EntrarConSso'
import { CamposEntraId, ENTRA_VACIO, asignacionesA, asignacionesDesde } from '../pages/EnterpriseSsoEntra'

const t = (k: string, v?: Record<string, unknown>) => (v?.name ? `${k}:${v.name}` : k)
const asignar = vi.fn()

describe('Portal: entrar con el proveedor SSO de la empresa', () => {
  beforeEach(() => {
    vi.clearAllMocks(); sessionStorage.clear()
    Object.defineProperty(window, 'location', { configurable: true, value: { ...window.location, origin: 'https://app.test', search: '', assign: asignar } })
  })

  it('enseña «Entrar con Microsoft» y va a la URL de autorización con la vuelta a /portal', async () => {
    get.mockImplementation((url: string) => url.endsWith('/providers')
      ? Promise.resolve({ data: [{ id: 'cfg-p', name: 'Microsoft', provider: 'azure_ad' }] })
      : Promise.resolve({ data: { authorization_url: 'https://login.microsoftonline.com/x/authorize?a=1' } }))
    render(<BotonesSsoDelPortal email="ana@cliente.com" t={t} onError={vi.fn()} />)
    fireEvent.click(await screen.findByText('sso_entrar_con:Microsoft', undefined, { timeout: 2000 }))
    await waitFor(() => expect(asignar).toHaveBeenCalledWith('https://login.microsoftonline.com/x/authorize?a=1'))
    expect(get).toHaveBeenCalledWith('/portal/auth/sso/cfg-p/authorize', { params: { redirect_uri: 'https://app.test/portal' } })
    expect(get).toHaveBeenCalledWith('/portal/auth/sso/providers', { params: { email: 'ana@cliente.com' } })
    expect(sessionStorage.getItem('portal_sso_en_curso')).toBe('cfg-p')
  })

  it('sin proveedores del dominio no enseña nada (queda correo y contraseña)', async () => {
    get.mockResolvedValue({ data: [] })
    const { container } = render(<BotonesSsoDelPortal email="x@otro.com" t={t} onError={vi.fn()} />)
    await waitFor(() => expect(get).toHaveBeenCalled(), { timeout: 2000 })
    expect(container.textContent).toBe('')
  })

  it('a la vuelta canjea el código una vez y limpia la URL', async () => {
    get.mockResolvedValue({ data: [] })
    sessionStorage.setItem('portal_sso_en_curso', 'cfg-p')
    window.location.search = '?code=abc&state=s.sig'
    const entrar = vi.fn(() => Promise.resolve({}))
    const replace = vi.spyOn(window.history, 'replaceState')
    render(<BotonesSsoDelPortal email="" t={t} entrar={entrar} onError={vi.fn()} />)
    await waitFor(() => expect(entrar).toHaveBeenCalledWith('cfg-p', 'abc', 's.sig', 'https://app.test/portal'))
    expect(entrar).toHaveBeenCalledTimes(1)
    expect(replace).toHaveBeenCalledWith({}, '', '/portal')
    expect(sessionStorage.getItem('portal_sso_en_curso')).toBeNull()
  })

  it('un rechazo (inquilino ajeno) se enseña con el traductor de errores del portal', async () => {
    get.mockResolvedValue({ data: [] })
    sessionStorage.setItem('portal_sso_en_curso', 'cfg-p')
    window.location.search = '?code=abc&state=s.sig'
    const onError = vi.fn()
    const err = { response: { data: { code: 'sso_inquilino_no_permitido' } } }
    render(<BotonesSsoDelPortal email="" t={t} entrar={() => Promise.reject(err)} onError={onError}
      mensajeError={(e) => (e as typeof err).response.data.code} />)
    await waitFor(() => expect(onError).toHaveBeenCalledWith('sso_inquilino_no_permitido'))
  })

  it('al salir cierra también la sesión del proveedor si publica la URL', async () => {
    get.mockResolvedValue({ data: { logout_url: 'https://login.microsoftonline.com/x/logout?post_logout_redirect_uri=y' } })
    await cerrarEnElProveedor('cfg-p')
    expect(get).toHaveBeenCalledWith('/portal/auth/sso/cfg-p/logout', { params: { post_logout_redirect_uri: 'https://app.test/portal' } })
    expect(asignar).toHaveBeenCalledWith('https://login.microsoftonline.com/x/logout?post_logout_redirect_uri=y')
  })
})

describe('Configuración SSO: campos de Entra ID', () => {
  it('la asignación va y vuelve del formato del servidor y descarta filas incompletas', () => {
    const filas = asignacionesDesde({ grupos: { 'g-1': 'uuid-planta' }, dominios: { 'cliente.com': 'uuid-cli' } })
    expect(filas).toHaveLength(2)
    expect(asignacionesA([...filas, { tipo: 'grupo', valor: ' ', cliente: 'uuid-cli' }, { tipo: 'dominio', valor: 'x.com', cliente: '' }]))
      .toEqual({ grupos: { 'g-1': 'uuid-planta' }, dominios: { 'cliente.com': 'uuid-cli' } })
  })

  it('en el ámbito portal enseña la asignación con los clientes por código y nombre, nunca por id', async () => {
    const cambiar = vi.fn()
    const valor = { ...ENTRA_VACIO, ambito: 'portal', asignaciones: [{ tipo: 'grupo' as const, valor: 'g-1', cliente: 'uuid-planta' }] }
    render(<QueryClientProvider client={new QueryClient()}>
      <CamposEntraId valor={valor} cambiar={cambiar} claveGuardada huella="AB12" entra={{ grupos: [], aviso: null }} />
    </QueryClientProvider>)
    expect(await screen.findByText('PL-N · Planta Norte')).toBeTruthy()
    expect(screen.queryByText('uuid-planta')).toBeNull()
    expect(screen.getByPlaceholderText('enterprise.sso_clave_privada_guardada')).toBeTruthy()
    fireEvent.click(screen.getByText('enterprise.sso_asignacion_anadir'))
    expect(cambiar).toHaveBeenCalledWith({ asignaciones: [...valor.asignaciones, { tipo: 'grupo', valor: '', cliente: '' }] })
  })

  it('en el ámbito aplicación no enseña la asignación', () => {
    render(<QueryClientProvider client={new QueryClient()}>
      <CamposEntraId valor={ENTRA_VACIO} cambiar={vi.fn()} claveGuardada={false} entra={{ grupos: [], aviso: null }} />
    </QueryClientProvider>)
    expect(screen.queryByText('enterprise.sso_asignacion')).toBeNull()
  })
})
