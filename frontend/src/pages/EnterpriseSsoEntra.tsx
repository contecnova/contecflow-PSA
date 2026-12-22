// Campos de Entra ID / OIDC del formulario de SSO (PENDIENTE 63 [M4], 09-12-2026): ámbito (aplicación o portal),
// inquilinos admitidos, certificado de la aplicación y su clave (cifrada), MFA delegada y asignación de quien entra
// en el portal al cliente o unidad interna (por grupo de Entra o dominio de correo). Los clientes se eligen por
// nombre: nunca se enseña su id.
import { useId } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import { clientsApi, enterpriseApi } from '../services/api'
import { extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { Aviso, Button, Checkbox, IconButton, Input, Select, Textarea } from '../components/ui'

export interface Asignacion { tipo: 'grupo' | 'dominio'; valor: string; cliente: string }

export interface CamposEntra {
  ambito: string
  entra_tenant_ids: string
  oidc_client_certificate: string
  oidc_client_private_key: string
  confiar_mfa_del_idp: boolean
  asignaciones: Asignacion[]
}

export const ENTRA_VACIO: CamposEntra = {
  ambito: 'app', entra_tenant_ids: '', oidc_client_certificate: '', oidc_client_private_key: '',
  confiar_mfa_del_idp: false, asignaciones: [],
}

/** `{grupos, dominios}` del servidor -> filas del editor. */
export function asignacionesDesde(mapa?: { grupos?: Record<string, string>; dominios?: Record<string, string> } | null): Asignacion[] {
  return [
    ...Object.entries(mapa?.grupos || {}).map(([valor, cliente]) => ({ tipo: 'grupo' as const, valor, cliente })),
    ...Object.entries(mapa?.dominios || {}).map(([valor, cliente]) => ({ tipo: 'dominio' as const, valor, cliente })),
  ]
}

/** Filas del editor -> lo que espera el servidor (las incompletas no se mandan). */
export function asignacionesA(filas: Asignacion[]): { grupos: Record<string, string>; dominios: Record<string, string> } {
  const salida = { grupos: {} as Record<string, string>, dominios: {} as Record<string, string> }
  for (const f of filas) {
    if (!f.valor.trim() || !f.cliente) continue
    salida[f.tipo === 'grupo' ? 'grupos' : 'dominios'][f.valor.trim()] = f.cliente
  }
  return salida
}

export interface FilaDeRol { grupo: string; rol: string }

/** Grupos del inquilino de Entra, para elegirlos por su nombre (PENDIENTE 84). Sin lista, se escribe el identificador. */
export interface GruposDeEntra { grupos: { id: string; name: string }[]; aviso: string | null }

export function useGruposDeEntra(configId: string | null, esEntra: boolean): GruposDeEntra {
  const tr = useAppT()
  const { data, error } = useQuery({
    queryKey: ['sso-grupos', configId],
    queryFn: () => enterpriseApi.ssoGroups(configId as string).then(r => r.data),
    enabled: esEntra && !!configId,
    retry: false,
    meta: { errorToast: false },  // el motivo se enseña junto a los campos, no como aviso suelto
  })
  if (!esEntra) return { grupos: [], aviso: null }
  if (!configId) return { grupos: [], aviso: tr('enterprise.sso_grupos_guarda') }
  if (error) return { grupos: [], aviso: tr('enterprise.sso_grupos_manual', { motivo: extractErr(error, GENERIC_ERROR_FALLBACK) }) }
  return { grupos: data?.items ?? [], aviso: data?.truncated ? tr('enterprise.sso_grupos_mas') : null }
}

/** Un grupo: de la lista de Entra si se ha podido leer; si no (u otro proveedor), escrito a mano. */
function CampoDeGrupo({ id, valor, cambiar, entra }: { id: string; valor: string; cambiar: (v: string) => void; entra: GruposDeEntra }) {
  const tr = useAppT()
  // Con la lista incompleta también se puede escribir: el grupo puede ser uno de los que no caben.
  if (!entra.grupos.length || entra.aviso) {
    return (
      <Input label={tr('enterprise.sso_mapeo_grupo')} id={id} value={valor} onChange={e => cambiar(e.target.value)}
        hint={entra.grupos.find(g => g.id === valor)?.name} />
    )
  }
  return (
    <Select label={tr('enterprise.sso_mapeo_grupo')} id={id} value={valor} placeholder={tr('enterprise.sso_grupo_elige')} onChange={e => cambiar(e.target.value)}>
      {valor && !entra.grupos.some(g => g.id === valor) && <option value={valor}>{tr('enterprise.sso_grupo_fuera')}</option>}
      {entra.grupos.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}
    </Select>
  )
}

/** Rol que recibe quien entra según su grupo: filas de grupo y rol, los dos elegidos por su nombre. */
export function MapeoDeRoles({ filas, cambiar, roles, entra }: {
  filas: FilaDeRol[]
  cambiar: (filas: FilaDeRol[]) => void
  roles: { id: string; etiqueta: string }[]
  entra: GruposDeEntra
}) {
  const tr = useAppT()
  const id = useId()
  const fila = (i: number, cambio: Partial<FilaDeRol>) => cambiar(filas.map((f, j) => (j === i ? { ...f, ...cambio } : f)))
  return (
    <div className="u-col-full u-stack-12" role="group" aria-label={tr('enterprise.sso_mapeo')}>
      <strong className="u-text1">{tr('enterprise.sso_mapeo')}</strong>
      <div className="u-text2-xs">{tr('enterprise.sso_mapeo_ayuda')}</div>
      {entra.aviso && <Aviso>{entra.aviso}</Aviso>}
      {filas.map((f, i) => (
        <div key={i} className="u-actions-8">
          <CampoDeGrupo id={`${id}-g${i}`} valor={f.grupo} cambiar={grupo => fila(i, { grupo })} entra={entra} />
          <Select label={tr('enterprise.sso_mapeo_rol')} id={`${id}-r${i}`} placeholder={false} value={f.rol} onChange={e => fila(i, { rol: e.target.value })}>
            {roles.map(r => <option key={r.id} value={r.id}>{r.etiqueta}</option>)}
          </Select>
          <IconButton variante="caja" tono="peligro" ariaLabel={tr('enterprise.sso_mapeo_quitar')}
            onClick={() => cambiar(filas.filter((_, j) => j !== i))}><Trash2 aria-hidden /></IconButton>
        </div>
      ))}
      <div>
        <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => cambiar([...filas, { grupo: '', rol: roles[0]?.id ?? '' }])}>
          {tr('enterprise.sso_mapeo_anadir')}
        </Button>
      </div>
    </div>
  )
}

interface Props {
  valor: CamposEntra
  cambiar: (cambio: Partial<CamposEntra>) => void
  claveGuardada: boolean
  huella?: string | null
  entra: GruposDeEntra
}

export function CamposEntraId({ valor, cambiar, claveGuardada, huella, entra }: Props) {
  const tr = useAppT()
  const id = useId()
  const esPortal = valor.ambito === 'portal'
  const { data: clientes = [] } = useQuery({
    queryKey: ['clientes-para-sso'],
    queryFn: () => clientsApi.list({ limit: 500 }).then(r => (Array.isArray(r.data) ? r.data : [])),
    enabled: esPortal,
  })
  const fila = (i: number, cambio: Partial<Asignacion>) =>
    cambiar({ asignaciones: valor.asignaciones.map((a, j) => (j === i ? { ...a, ...cambio } : a)) })

  return (<>
    <Select label={tr('enterprise.sso_ambito')} placeholder={false} id={`${id}-ambito`} value={valor.ambito}
      onChange={e => cambiar({ ambito: e.target.value })}>
      <option value="app">{tr('enterprise.sso_ambito_app')}</option>
      <option value="portal">{tr('enterprise.sso_ambito_portal')}</option>
    </Select>
    <Input label={tr('enterprise.sso_inquilinos')} id={`${id}-tid`} value={valor.entra_tenant_ids}
      onChange={e => cambiar({ entra_tenant_ids: e.target.value })} hint={tr('enterprise.sso_inquilinos_ayuda')} />
    <div className="u-col-full">
      <Textarea label={tr('enterprise.sso_certificado_app')} id={`${id}-cert`} rows={3} inputClassName="ds-codigo"
        value={valor.oidc_client_certificate} onChange={e => cambiar({ oidc_client_certificate: e.target.value })}
        placeholder={huella ? `${tr('enterprise.sso_huella')}: ${huella}` : '-----BEGIN CERTIFICATE-----'} />
    </div>
    <div className="u-col-full">
      <Textarea label={tr('enterprise.sso_clave_privada')} id={`${id}-clave`} rows={3} inputClassName="ds-codigo"
        value={valor.oidc_client_private_key} onChange={e => cambiar({ oidc_client_private_key: e.target.value })}
        placeholder={claveGuardada ? tr('enterprise.sso_clave_privada_guardada') : '-----BEGIN PRIVATE KEY-----'} />
    </div>
    <label className="ent-etiqueta-casilla">
      <Checkbox aria-label={tr('enterprise.sso_confiar_mfa')} checked={valor.confiar_mfa_del_idp}
        onChange={(_, e) => cambiar({ confiar_mfa_del_idp: e.target.checked })} />
      {tr('enterprise.sso_confiar_mfa')}
    </label>
    {esPortal && (
      <div className="u-col-full u-stack-12" role="group" aria-label={tr('enterprise.sso_asignacion')}>
        <strong className="u-text1">{tr('enterprise.sso_asignacion')}</strong>
        <div className="u-text2-xs">{tr('enterprise.sso_asignacion_ayuda')}</div>
        {valor.asignaciones.map((a, i) => (
          <div key={i} className="u-actions-8">
            <Select label={tr('enterprise.sso_asignacion_valor')} placeholder={false} id={`${id}-t${i}`} value={a.tipo}
              onChange={e => fila(i, { tipo: e.target.value as Asignacion['tipo'], valor: '' })}>
              <option value="grupo">{tr('enterprise.sso_asignacion_tipo_grupo')}</option>
              <option value="dominio">{tr('enterprise.sso_asignacion_tipo_dominio')}</option>
            </Select>
            {a.tipo === 'grupo'
              ? <CampoDeGrupo id={`${id}-v${i}`} valor={a.valor} cambiar={v => fila(i, { valor: v })} entra={entra} />
              : <Input label={tr('enterprise.sso_asignacion_tipo_dominio')} id={`${id}-v${i}`} value={a.valor}
                  onChange={e => fila(i, { valor: e.target.value })} />}
            <Select label={tr('enterprise.sso_asignacion_cliente')} id={`${id}-c${i}`} value={a.cliente}
              onChange={e => fila(i, { cliente: e.target.value })}>
              {clientes.map(c => <option key={c.id} value={c.id}>{c.code ? `${c.code} · ${c.name}` : c.name}</option>)}
            </Select>
            <IconButton variante="caja" tono="peligro" ariaLabel={tr('enterprise.sso_asignacion_quitar')}
              onClick={() => cambiar({ asignaciones: valor.asignaciones.filter((_, j) => j !== i) })}><Trash2 aria-hidden /></IconButton>
          </div>
        ))}
        <div>
          <Button size="sm" variant="secondary" icon={<Plus />}
            onClick={() => cambiar({ asignaciones: [...valor.asignaciones, { tipo: 'grupo', valor: '', cliente: '' }] })}>
            {tr('enterprise.sso_asignacion_anadir')}
          </Button>
        </div>
      </div>
    )}
  </>)
}
