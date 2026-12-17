/** Ficha de una petición del portal (PENDIENTE 88): entera, con su respuesta, la decisión del cliente y su cambio. */
import type { ReactNode } from 'react'
import { MessageSquare } from 'lucide-react'
import type { PortalPeticion } from '../../services/api/tipos-alm'
import { Button } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import MarcoDeFicha from '../fichas/MarcoDeFicha'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { fmtDate } from '../../utils/helpers'
import { seCorrige, seResponde } from './RespuestaDePeticion'

export default function FichaDePeticionDelPortal({ peticion: p, onClose, onResponder }: {
  peticion: PortalPeticion; onClose: () => void; onResponder: () => void
}) {
  const t = useAppT()
  const { puede } = useAuth()
  const fmtMoneda = useFormatoMoneda()
  const datos = (lista: Array<[string, string, ReactNode]>) => (
    <DatosDeFicha datos={lista.filter(([, , valor]) => valor != null && valor !== '').map(([clave, etiqueta, valor]) => ({ clave, etiqueta, valor }))} />
  )
  const decision = p.client_approved === true ? t('client_portal.fr_client_approved')
    : p.client_approved === false ? t('client_portal.fr_client_rejected') : t('portaleq.sin_decidir')
  const admite = puede('clientes.gestionar') && (seResponde(p) || seCorrige(p))
  return (
    <MarcoDeFicha titulo={`${p.code} ${p.title}`} onClose={onClose}
      acciones={admite && <Button icon={<MessageSquare />} onClick={onResponder}>{t(seCorrige(p) ? 'portaleq.corregir_respuesta' : 'client_portal.fr_respond')}</Button>}>
      {datos([
        ['estado', t('common.status'), p.status_label],
        ['prioridad', t('common.priority'), p.priority_label],
        ['proyecto', t('uikit.etiqueta_proyecto'), <EnlaceAFicha key="p" tipo="proyecto" id={p.project_id} nombre={p.project_name} />],
        ['cliente', t('portaleq.solicitante'), p.client_name],
        ['area', t('portaleq.area'), p.affected_area],
        ['enviada', t('portaleq.enviada_el'), p.submitted_at && fmtDate(p.submitted_at)],
      ])}
      <SeccionDeFicha titulo={t('common.description')}><p className="u-prewrap">{p.description || '—'}</p></SeccionDeFicha>
      {p.business_justification && <SeccionDeFicha titulo={t('portaleq.justificacion')}><p className="u-prewrap">{p.business_justification}</p></SeccionDeFicha>}
      <SeccionDeFicha titulo={t('client_portal.fr_pm_response')}>
        {p.pm_response ? <>
          <p className="u-prewrap">{p.pm_response}</p>
          {datos([
            ['horas', t('client_portal.fr_label_hours'), p.estimated_hours],
            ['coste', t('client_portal.fr_label_cost'), p.estimated_cost != null ? fmtMoneda(p.estimated_cost) : null],
            ['semanas', t('client_portal.fr_label_weeks'), p.estimated_delivery_weeks],
            ['decision', t('portaleq.decision_del_cliente'), <>{decision}{p.client_approved_at && ` · ${fmtDate(p.client_approved_at)}`}</>],
          ])}
        </> : <p className="u-text3-sm">{t('portaleq.sin_respuesta')}</p>}
      </SeccionDeFicha>
      <SeccionDeFicha titulo={t('clientstabs.peticion_de_cambio')}>
        {p.change_request_id ? <>
          <p><EnlaceAFicha tipo="cambio" id={p.change_request_id} nombre={p.cr_status_label ? t('portaleq.abrir_cambio', { estado: p.cr_status_label }) : t('clientstabs.peticion_de_cambio')} /></p>
          {datos([
            ['impacto', t('portaleq.impacto'), p.impact_label || p.impact],
            ['coste', t('portaleq.impacto_coste'), p.cost_impact != null ? fmtMoneda(p.cost_impact) : null],
            ['plazo', t('portaleq.impacto_plazo'), p.schedule_impact_days != null ? t('clientstabs.n_dias', { n: p.schedule_impact_days }) : null],
            ['aprobado', t('portaleq.aprobado_el'), p.approved_at && fmtDate(p.approved_at)],
            ['implantado', t('portaleq.implantado_el'), p.implemented_at && fmtDate(p.implemented_at)],
          ])}
          {p.resolution_notes && <p className="u-prewrap">{p.resolution_notes}</p>}
        </> : <p className="u-text3-sm">{t('portaleq.sin_cambio')}</p>}
      </SeccionDeFicha>
    </MarcoDeFicha>
  )
}
