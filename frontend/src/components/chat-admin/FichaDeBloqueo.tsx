/** Un bloqueo legal del chat entero: a quién y qué canales conserva. No se cambia: se libera y se abre otro caso. */
import { Aviso, DatosDeFicha, Modal, StatusBadge } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useListaDeUsuarios } from '../../hooks/useListas'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime } from '../../utils/helpers'
import { useCanales, type BloqueoLegalDelChat } from './comun'

export default function FichaDeBloqueo({ bloqueo: b, onClose }: { bloqueo: BloqueoLegalDelChat; onClose: () => void }) {
  const t = useAppT()
  const canales = useCanales()
  const { data: usuarios = [] } = useListaDeUsuarios()
  const personas = b.custodian_user_ids ?? []
  const clientes = b.custodian_client_ids?.length ?? 0
  const retenidos = b.channel_ids ?? []
  return (
    <Modal open title={b.case_reference} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'estado', etiqueta: t('common.status'), valor: <StatusBadge kind={b.is_active ? 'warning' : 'neutral'} caps={false}>{t(b.is_active ? 'chat_admin.bloqueo_vigente' : 'chat_admin.bloqueo_liberado')}</StatusBadge> },
          { clave: 'desde', etiqueta: t('chat_admin.started_label'), valor: fmtDateTime(b.started_at) },
          { clave: 'hasta', etiqueta: t('chat_admin.closed_label'), valor: b.ended_at ? fmtDateTime(b.ended_at) : '—' },
          { clave: 'descripcion', etiqueta: t('chat_admin.description_label'), valor: <span className="u-prewrap">{b.description || '—'}</span> },
          { clave: 'personas', etiqueta: t('chat_admin.custodians_label'), valor: personas.length === 0 ? '—' : (
            <div className="u-stack-6">{personas.map(id => <EnlaceAFicha key={id} tipo="persona" id={id} nombre={usuarios.find(u => u.id === id)?.full_name ?? t('legible.persona_no_disponible')} />)}</div>) },
          ...(clientes ? [{ clave: 'clientes', etiqueta: t('chat_admin.bloqueo_contactos'), valor: String(clientes) }] : []),
          { clave: 'canales', etiqueta: t('chat_admin.channels_label'), valor: retenidos.length === 0 ? '—' : retenidos.map(id => canales.find(c => c.id === id)?.nombre ?? t('legible.elemento_no_disponible')).join(', ') },
        ]} />
        <Aviso tono="info">{t('chat_admin.bloqueo_no_se_cambia')}</Aviso>
      </div>
    </Modal>
  )
}
