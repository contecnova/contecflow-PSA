/** Tickets vinculados: abrirlos, vincular otro y quitar el vínculo (PENDIENTE 88). Escribir pide `sd.completo`. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link2, X } from 'lucide-react'
import { ticketsApi } from '../../services/api'
import { Button, IconButton, Modal, Select } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { SBadge } from '../../pages/service-desk/sdUtils'
import { BuscarTicket } from './EnlacesDeTicket'

const TIPOS = ['relates_to', 'duplicates', 'caused_by', 'blocks', 'child_of']

export default function VinculosDelTicket({ ticketId }: { ticketId: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const edita = puede('sd.completo')
  const [vinculando, setVinculando] = useState(false)
  const [tipo, setTipo] = useState(TIPOS[0])
  const { data: links = [] } = useQuery({ queryKey: ['sd-ticket-links', ticketId], queryFn: () => ticketsApi.links(ticketId).then(r => r.data) })
  const alFallar = (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  // Sin id: el otro ticket también muestra el vínculo.
  const refrescar = () => qc.invalidateQueries({ queryKey: ['sd-ticket-links'] })
  const vincular = useMutation({
    mutationFn: (destino: string) => ticketsApi.createLink(ticketId, { target_id: destino, link_type: tipo }),
    onSuccess: () => { refrescar(); setVinculando(false); toast.success(t('soporte88.vinculo_creado')) }, onError: alFallar,
  })
  const quitar = useMutation({ mutationFn: (linkId: string) => ticketsApi.deleteLink(ticketId, linkId), onSuccess: refrescar, onError: alFallar })
  if (links.length === 0 && !edita) return null
  return (
    <div className="u-mb-20">
      <div className="u-row-between">
        <div className="tkd-section-title">{t('service_desk.detail_linked')} ({links.length})</div>
        {edita && <Button size="sm" variant="secondary" icon={<Link2 />} onClick={() => setVinculando(true)}>{t('soporte88.vincular')}</Button>}
      </div>
      {links.map(lk => (
        <div key={lk.link_id} className="tkd-link-row">
          <span className="tkd-link-row__type">{etiquetaCodigo(t, lk.direction === 'inbound' ? 'sd_inverso' : 'ticketdetail.enlace', lk.link_type)}</span>
          <span className="u-flex1-min0"><EnlaceAFicha tipo="ticket" id={lk.ticket_id} codigo={lk.ticket_number} nombre={lk.ticket_title} /></span>
          <SBadge v={lk.ticket_status} />
          {edita && (
            <IconButton ariaLabel={t('soporte88.quitar_vinculo', { n: lk.ticket_number })} onClick={async () => {
              if (await confirmar({ message: t('soporte88.quitar_vinculo_confirmar', { n: lk.ticket_number }) })) quitar.mutate(lk.link_id)
            }}><X aria-hidden /></IconButton>
          )}
        </div>
      ))}
      {vinculando && (
        <Modal open title={t('soporte88.vincular_titulo')} onClose={() => setVinculando(false)}>
          <div className="u-stack-12">
            <Select label={t('soporte88.tipo_vinculo')} placeholder={false} value={tipo} onChange={e => setTipo(e.target.value)}>
              {TIPOS.map(x => <option key={x} value={x}>{etiquetaCodigo(t, 'ticketdetail.enlace', x)}</option>)}
            </Select>
            <BuscarTicket etiqueta={t('soporte88.buscar_ticket')} boton={t('soporte88.vincular')} ocupado={vincular.isPending}
              excluir={[ticketId, ...links.map(l => l.ticket_id)]} onElegir={x => vincular.mutate(x.id)} />
          </div>
        </Modal>
      )}
    </div>
  )
}
