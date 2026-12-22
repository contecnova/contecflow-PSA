/**
 * Selector de empresa en la cabecera (revisión multitenant 2026-11).
 *
 * Solo aparece si el usuario pertenece a más de una empresa activa y el
 * despliegue entra con «correo + selector»: en los modos subdominio y código de
 * empresa, la empresa la fija el acceso. Cambiar emite una sesión nueva y
 * recarga la página, para que nada de la empresa anterior quede en caché.
 *
 * 30-11-2026 (multitenant §5.1): el superadmin no pertenece a empresas; elige la empresa
 * cuyos datos ve con motivo y caducidad en `SelectorDeEmpresaDePlataforma`.
 */
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { authApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { Select } from '../ui'
import { useAuth } from '../../context/AuthContext'
import SelectorDeEmpresaDePlataforma from './SelectorDeEmpresaDePlataforma'
import './SelectorDeEmpresa.css'

export default function SelectorDeEmpresa() {
  const { puede } = useAuth()
  // `plataforma.empresas` solo la tiene el superadmin (app/core/capacidades.py).
  if (puede('plataforma.empresas')) return <SelectorDeEmpresaDePlataforma />
  return <SelectorDeEmpresaDeMiembro />
}

function SelectorDeEmpresaDeMiembro() {
  const t = useAppT()
  const [cambiando, setCambiando] = useState(false)
  const { data: entrada } = useQuery({
    queryKey: ['entry-config'],
    queryFn: () => authApi.entryConfig().then(r => r.data),
    staleTime: Infinity,
    retry: false,  // un backend sin la ruta (anterior a 2026-11-05): sin selector, sin reintentos
  })
  const { data } = useQuery({
    queryKey: ['my-organizations'],
    queryFn: () => authApi.myOrganizations().then(r => r.data),
    enabled: entrada?.mode === 'email_selector',
  })
  if (entrada?.mode !== 'email_selector' || !data || data.items.length < 2) return null

  async function cambiar(id: string) {
    if (!id || id === data?.current) return
    setCambiando(true)
    try {
      await authApi.switchOrganization(id)
      window.location.reload()
    } catch {
      setCambiando(false)
    }
  }

  return (
    <Select
      suelto
      placeholder={false}
      aria-label={t('login.switch_org')}
      title={t('login.switch_org')}
      value={data.current ?? ''}
      disabled={cambiando}
      onChange={e => { void cambiar(e.target.value) }}
      className="sedeem-selector"
    >
      {data.items.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
    </Select>
  )
}
