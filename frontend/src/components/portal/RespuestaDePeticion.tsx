/**
 * Respuesta del equipo a una petición del portal: la primera y su corrección (PENDIENTE 88). Se corrige mientras el
 * cliente no haya decidido; después, la respuesta es lo que aprobó o rechazó y no se toca.
 */
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { portalApi } from '../../services/api'
import type { PortalPeticion } from '../../services/api/tipos-alm'
import { Button, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr } from '../../utils/helpers'

export const seResponde = (p: PortalPeticion) => ['new', 'reviewing'].includes(p.status)
export const seCorrige = (p: PortalPeticion) => p.client_approved == null && ['estimated', 'rejected'].includes(p.status)

const texto = (v: string | number | null) => (v == null ? '' : String(v))

export default function RespuestaDePeticion({ peticion, onClose }: { peticion: PortalPeticion; onClose: () => void }) {
  const id = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const campos = useErroresDeCampo()
  const corrige = seCorrige(peticion)
  const [form, setForm] = useState({
    pm_response: texto(peticion.pm_response), estimated_hours: texto(peticion.estimated_hours),
    estimated_cost: texto(peticion.estimated_cost), estimated_delivery_weeks: texto(peticion.estimated_delivery_weeks),
    status: corrige ? peticion.status : 'estimated',
  })
  const poner = (k: keyof typeof form) => (e: { target: { value: string } }) => { campos.limpiar(k); setForm(f => ({ ...f, [k]: e.target.value })) }
  const enviar = useMutation({
    mutationFn: () => portalApi.respondFeatureRequest(peticion.id, Object.fromEntries(Object.entries(form).filter(([, v]) => v !== ''))),
    onMutate: () => campos.limpiar(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['portal-frs'] })
      void qc.invalidateQueries({ queryKey: ['portal-frs-client'] })
      void qc.invalidateQueries({ queryKey: ['portal-stats'] })
      toast.success(t(corrige ? 'portaleq.respuesta_corregida' : 'portaleq.respuesta_enviada'))
      onClose()
    },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, t('clientstabs.error_responder'))) },
  })
  return (
    <Modal open title={`${t(corrige ? 'portaleq.corregir_respuesta' : 'client_portal.fr_modal_title')}: ${peticion.code} ${peticion.title}`} onClose={onClose}>
      <div className="u-stack-14">
        {corrige && <p className="u-text2-sm">{t('portaleq.corregir_ayuda')}</p>}
        <Textarea label={`${t('client_portal.fr_label_response')} *`} id={`${id}-r`} rows={3} value={form.pm_response} onChange={poner('pm_response')}
          error={campos.de('pm_response')} placeholder={t('client_portal.fr_response_placeholder')} />
        <div className="ui-rejilla-campos">
          <Input label={t('client_portal.fr_label_hours')} id={`${id}-h`} type="number" min={0} value={form.estimated_hours} onChange={poner('estimated_hours')} error={campos.de('estimated_hours')} />
          <Input label={`${t('client_portal.fr_label_cost')} (${fmtMoneda.simbolo})`} id={`${id}-c`} type="number" min={0} value={form.estimated_cost} onChange={poner('estimated_cost')} error={campos.de('estimated_cost')} />
          <Input label={t('client_portal.fr_label_weeks')} id={`${id}-s`} type="number" min={0} value={form.estimated_delivery_weeks} onChange={poner('estimated_delivery_weeks')} error={campos.de('estimated_delivery_weeks')} />
        </div>
        <Select label={t('client_portal.fr_label_status')} placeholder={false} id={`${id}-e`} value={form.status} onChange={poner('status')} error={campos.de('status')}>
          <option value="estimated">{t('clients.presupuestada_pendiente_aprobacion_cliente')}</option>
          <option value="rejected">{t('clients.rechazada_no_factible')}</option>
        </Select>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => enviar.mutate()} loading={enviar.isPending} disabled={enviar.isPending || form.pm_response.trim().length < 4}>
            {t(corrige ? 'portaleq.guardar_correccion' : 'client_portal.fr_send_response')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
