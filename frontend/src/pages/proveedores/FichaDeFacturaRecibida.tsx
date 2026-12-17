/**
 * Factura recibida de un proveedor: sus datos, descripción y fecha de pago (se corrigen) y sus pagos, parciales o no.
 * El importe no se cambia: es el del documento del proveedor. Si está mal, se rechaza y se registra la correcta.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { enterpriseSubsApi } from '../../services/api'
import { Button, DatosDeFicha, PieDeModal, Textarea } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import StatusBadge from '../../components/ui/StatusBadge'
import MarcoDeFicha from '../../components/fichas/MarcoDeFicha'
import CobrosDeFactura from '../../components/invoices/CobrosDeFactura'
import { pagosDeProveedor } from '../../components/invoices/fuentesDeCobros'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtDate, fmtNumber } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { ESTADOS_FACTURA, type Invoice, TIPO_FACTURA } from '../SubcontractorsComun'

export default function FichaDeFacturaRecibida({ subId, factura: f, acciones, onClose }: {
  subId: string; factura: Invoice; acciones: React.ReactNode; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const dinero = (n: number) => fmtMoneda(n, { moneda: f.currency })
  const [edicion, setEdicion] = useState<{ description: string; paid_date: string } | null>(null)
  const refrescar = () => { void qc.invalidateQueries({ queryKey: ['sub-invoices', subId] }) }
  const guardar = useMutation({
    mutationFn: (e: { description: string; paid_date: string }) => enterpriseSubsApi.updateInvoice(subId, f.id, {
      description: e.description.trim() || null, ...(f.status === 'paid' && e.paid_date ? { paid_date: e.paid_date } : {}),
    }),
    onSuccess: () => { refrescar(); setEdicion(null) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  return (
    <MarcoDeFicha titulo={t('prov88.factura_n', { numero: f.invoice_number })} onClose={onClose} avisarSinGuardar={!!edicion} acciones={acciones}>
      <DatosDeFicha datos={[
        { clave: 'estado', etiqueta: t('subcontractors.col_estado'), valor: (
          <StatusBadge kind={TIPO_FACTURA[f.status] || 'neutral'} caps={false}>{ESTADOS_FACTURA.includes(f.status) ? t(`subcontractors.factura_${f.status}`) : f.status}</StatusBadge>) },
        { clave: 'emision', etiqueta: t('subcontractors.fecha_emision'), valor: fmtDate(f.issue_date) },
        { clave: 'vence', etiqueta: t('prov88.vence'), valor: f.due_date ? fmtDate(f.due_date) : '—' },
        { clave: 'base', etiqueta: t('subcontractors.col_importe'), valor: dinero(f.amount) },
        { clave: 'iva', etiqueta: t('subcontractors.iva_pct'), valor: f.tax_pct != null ? fmtNumber(f.tax_pct, 2) : '—' },
        { clave: 'total', etiqueta: t('subcontractors.col_total_iva'), valor: dinero(f.total) },
        { clave: 'pagada', etiqueta: t('prov88.fecha_de_pago'), valor: f.paid_date ? fmtDate(f.paid_date) : '—' },
      ]} />
      {edicion ? (
        <div className="u-stack-12">
          <Textarea label={t('subcontractors.descripcion')} rows={3} value={edicion.description} onChange={e => setEdicion({ ...edicion, description: e.target.value })} />
          {f.status === 'paid' && <DateInput label={t('prov88.fecha_de_pago')} value={edicion.paid_date} onChange={e => setEdicion({ ...edicion, paid_date: e.target.value })} />}
          <PieDeModal>
            <Button variant="secondary" onClick={() => setEdicion(null)}>{t('common.cancel')}</Button>
            <Button loading={guardar.isPending} onClick={() => guardar.mutate(edicion)}>{t('common.save')}</Button>
          </PieDeModal>
        </div>
      ) : (
        <div className="u-stack-8">
          <p className="u-sm u-prewrap">{f.description || t('prov88.sin_descripcion')}</p>
          <div><Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setEdicion({ description: f.description ?? '', paid_date: f.paid_date ?? '' })}>{t('subcontractors.edit')}</Button></div>
          <p className="u-text3-xs">{t('prov88.importe_no_se_cambia')}</p>
        </div>
      )}
      <CobrosDeFactura id={f.id} fuente={pagosDeProveedor(subId)} onCambio={refrescar} />
    </MarcoDeFicha>
  )
}
