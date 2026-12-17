/** La resolución del ticket y su artículo: se convierte en borrador de la base de conocimiento (PENDIENTE 88). */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { BookPlus } from 'lucide-react'
import { ticketsApi } from '../../services/api'
import type { SdTicketDetalle } from '../../services/api/tipos-sd'
import { Button, Input, Modal, PieDeModal } from '../ui'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { ArticuloKb } from './EnlacesDeTicket'

export default function ResolucionDelTicket({ ticket, onCambio }: { ticket: SdTicketDetalle; onCambio: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const { puede } = useAuth()
  const [titulo, setTitulo] = useState<string | null>(null)
  const convertir = useMutation({
    mutationFn: (x: string) => ticketsApi.toKb(ticket.id, x),
    onSuccess: r => { setTitulo(null); onCambio(); toast.success(t('soporte88.articulo_creado', { n: r.data.number })) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <div className="u-mb-20 u-stack-6">
      <div className="tkd-section-title tkd-section-title--ok">{t('service_desk.edit_resolution')}</div>
      <div className="tkd-resolution sdm-pre">{ticket.resolution}</div>
      <div>
        {ticket.kb_article_id
          ? <ArticuloKb id={ticket.kb_article_id} titulo={t('soporte88.ver_articulo')} />
          : puede('sd.completo') && <Button size="sm" variant="secondary" icon={<BookPlus />} onClick={() => setTitulo(ticket.title)}>{t('soporte88.convertir_en_articulo')}</Button>}
      </div>
      {titulo !== null && (
        <Modal open title={t('soporte88.convertir_en_articulo')} onClose={() => setTitulo(null)}>
          <form className="u-stack-12" onSubmit={e => { e.preventDefault(); convertir.mutate(titulo.trim()) }}>
            <Input label={t('soporte88.titulo_articulo')} value={titulo} maxLength={500} onChange={e => setTitulo(e.target.value)} hint={t('soporte88.articulo_ayuda')} required />
            <PieDeModal>
              <Button type="button" variant="secondary" onClick={() => setTitulo(null)}>{t('common.cancel')}</Button>
              <Button type="submit" loading={convertir.isPending} disabled={!titulo.trim()}>{t('soporte88.crear_borrador')}</Button>
            </PieDeModal>
          </form>
        </Modal>
      )}
    </div>
  )
}
