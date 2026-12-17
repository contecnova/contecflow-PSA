/**
 * Rectificar una factura emitida (PENDIENTE 85, docs/FACTURACION_COBROS.md §Rectificativas).
 *
 * Pide el motivo y crea el borrador con todo en negativo; ese borrador se abre en la ficha de siempre, donde se
 * quitan líneas o se bajan cantidades si la rectificación es parcial, y se emite.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { invoicesApi } from '../../services/api'
import type { Factura, MotivoDeRectificacion } from '../../services/api/tipos-finanzas'
import { Button, Checkbox, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

export const MOTIVOS_DE_RECTIFICACION: MotivoDeRectificacion[] = [
  'datos_erroneos', 'importe_erroneo', 'devolucion', 'descuento_posterior', 'operacion_anulada', 'impagada', 'otro',
]

export default function RectificarFactura({ factura, onClose, onCreada }: { factura: Factura; onClose: () => void; onCreada: (id: string) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [form, setForm] = useState({ motivo: '' as MotivoDeRectificacion | '', issue_date: new Date().toISOString().slice(0, 10), notes: '', volver_a_facturar: false })
  const crear = useMutation({
    mutationFn: () => invoicesApi.rectificar(factura.id, { ...form, motivo: form.motivo as MotivoDeRectificacion, notes: form.notes || null }).then(r => r.data),
    onMutate: () => campos.limpiar(),
    onSuccess: r => {
      toast.success(t('rectificativas.creada', { numero: r.number }))
      for (const clave of ['invoice', 'invoices', 'invoice-summary']) qc.invalidateQueries({ queryKey: [clave] })
      onCreada(r.id)
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open onClose={onClose} title={t('rectificativas.titulo', { numero: factura.number })}>
      <form className="ds-stack-sm" onSubmit={e => { e.preventDefault(); crear.mutate() }}>
        <p className="u-text2-sm">{t('rectificativas.explicacion')}</p>
        <div className="ui-rejilla-campos">
          <Select label={t('rectificativas.motivo')} required placeholder={t('rectificativas.elige_motivo')} value={form.motivo} error={campos.de('motivo')}
            onChange={e => setForm(f => ({ ...f, motivo: e.target.value as MotivoDeRectificacion }))}>
            {MOTIVOS_DE_RECTIFICACION.map(m => <option key={m} value={m}>{t(`rectificativas.motivo_${m}`)}</option>)}
          </Select>
          <DateInput label={t('invoices.campo_issue_date')} required value={form.issue_date} error={campos.de('issue_date')} onChange={e => setForm(f => ({ ...f, issue_date: e.target.value }))} />
          <Textarea label={t('invoices.campo_notes')} rows={2} value={form.notes} error={campos.de('notes')} className="ui-rejilla-campos__ancho" onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
        </div>
        <Checkbox label={t('rectificativas.volver_a_facturar')} checked={form.volver_a_facturar} onChange={(_, e) => setForm(f => ({ ...f, volver_a_facturar: e.target.checked }))} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('invoices.cancel')}</Button>
          <Button type="submit" loading={crear.isPending} disabled={!form.motivo}>{t('rectificativas.crear')}</Button>
        </PieDeModal>
      </form>
    </Modal>
  )
}
