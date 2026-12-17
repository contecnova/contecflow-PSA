/**
 * Enlaces públicos con el estado de un proyecto (PENDIENTE 88: existían en la API sin pantalla). Quien tenga el enlace
 * lo ve sin entrar; caduca solo y se puede revocar. La dirección se enseña al crearlo: después no se vuelve a mostrar.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, Link2, Plus, Trash2 } from 'lucide-react'
import { portalApi } from '../../services/api'
import type { PortalEnlacePublico } from '../../services/api/tipos-alm'
import { Aviso, Button, EmptyState, Input, Spinner, StatusBadge, Tabla } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'

export default function EnlacesDeSeguimiento({ projectId }: { projectId: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const [direccion, setDireccion] = useState('')
  const { data: enlaces = [], isLoading } = useQuery({
    queryKey: ['portal-enlaces', projectId],
    queryFn: () => portalApi.shareLinks({ project_id: projectId, incluir_inactivos: true }).then(r => r.data),
    enabled: !!projectId,
  })
  const refrescar = () => { void qc.invalidateQueries({ queryKey: ['portal-enlaces', projectId] }) }
  const fallo = (e: unknown) => toast.error(extractErr(e, t('ai.generic_error')))
  const crear = useMutation({
    mutationFn: () => portalApi.createShareLink(projectId),
    onSuccess: r => { setDireccion(`${window.location.origin}${r.data.url}`); refrescar() }, onError: fallo,
  })
  const revocar = useMutation({
    mutationFn: (id: string) => portalApi.revokeShareLink(id),
    onSuccess: () => { setDireccion(''); refrescar(); toast.success(t('portaleq.enlace_revocado')) }, onError: fallo,
  })
  const copiar = () => {
    navigator.clipboard.writeText(direccion).then(() => toast.success(t('portaleq.enlace_copiado')), () => toast.error(t('portaleq.enlace_no_copiado')))
  }
  const gestiona = puede('clientes.gestionar')
  return (
    <div className="u-stack-16">
      <div className="cpp-tab-head">
        <div className="u-text2-base">{t('portaleq.enlaces_ayuda')}</div>
        {gestiona && <Button icon={<Plus />} loading={crear.isPending} onClick={() => crear.mutate()}>{t('portaleq.enlace_crear')}</Button>}
      </div>
      {direccion && (
        <Aviso tono="exito" accion={<Button size="sm" icon={<Copy />} onClick={copiar}>{t('portaleq.enlace_copiar')}</Button>}>
          <Input label={t('portaleq.enlace_nuevo')} value={direccion} readOnly onFocus={e => e.target.select()} />
        </Aviso>
      )}
      {isLoading ? <Spinner /> : enlaces.length === 0 ? <EmptyState svgIcon={<Link2 />} title={t('portaleq.enlaces_vacio')} /> : (
        <Tabla<PortalEnlacePublico> etiqueta={t('portaleq.enlaces')} filas={enlaces} claveDeFila={e => e.id} columnas={[
          { key: 'created_at', label: t('portaleq.enlace_creado'), render: (_v, e) => fmtDateTime(e.created_at) },
          { key: 'created_by_name', label: t('portaleq.enlace_creado_por'), render: (_v, e) => <EnlaceAFicha tipo="persona" id={e.created_by} nombre={e.created_by_name} /> },
          { key: 'expires_at', label: t('portaleq.enlace_caduca'), render: (_v, e) => fmtDateTime(e.expires_at) },
          { key: 'active', label: t('common.status'), render: (_v, e) => (
            <StatusBadge kind={e.active ? 'success' : 'neutral'}>
              {e.revoked_at ? t('portaleq.enlace_revocado_por', { nombre: e.revoked_by_name ?? '—', fecha: fmtDateTime(e.revoked_at) }) : t(e.active ? 'portaleq.enlace_vigente' : 'portaleq.enlace_caducado')}
            </StatusBadge>) },
          { key: 'id', label: t('common.col_acciones'), sortable: false, render: (_v, e) => e.active && gestiona && (
            <Button variant="ghost" icon={<Trash2 />} onClick={() => openConfirmGlobal({ message: t('portaleq.enlace_confirmar_revocar'), danger: true, onConfirm: () => revocar.mutate(e.id) })}>
              {t('portaleq.enlace_revocar')}
            </Button>) },
        ]} />
      )}
    </div>
  )
}
