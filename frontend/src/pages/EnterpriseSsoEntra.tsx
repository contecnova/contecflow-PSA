// Campos de Entra ID / OIDC del formulario de SSO (PENDIENTE 63 [M4], 09-12-2026): ámbito (aplicación o portal),
// inquilinos admitidos, certificado de la aplicación y su clave (cifrada), MFA delegada y asignación de quien entra
// en el portal al cliente o unidad interna (por grupo de Entra o dominio de correo). Los clientes se eligen por
// nombre: nunca se enseña su id.
import { useId } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import { clientsApi } from '../services/api'
import { Button, Checkbox, IconButton, Input, Select, Textarea } from '../components/ui'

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

interface Props {
  valor: CamposEntra
  cambiar: (cambio: Partial<CamposEntra>) => void
  claveGuardada: boolean
  huella?: string | null
}

export function CamposEntraId({ valor, cambiar, claveGuardada, huella }: Props) {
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
    <label className="ent-label-9">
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
            <Select label={tr('enterprise.sso_asignacion_tipo_grupo')} placeholder={false} id={`${id}-t${i}`} value={a.tipo}
              onChange={e => fila(i, { tipo: e.target.value as Asignacion['tipo'] })}>
              <option value="grupo">{tr('enterprise.sso_asignacion_tipo_grupo')}</option>
              <option value="dominio">{tr('enterprise.sso_asignacion_tipo_dominio')}</option>
            </Select>
            <Input label={tr('enterprise.sso_asignacion_valor')} id={`${id}-v${i}`} value={a.valor}
              onChange={e => fila(i, { valor: e.target.value })} />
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
