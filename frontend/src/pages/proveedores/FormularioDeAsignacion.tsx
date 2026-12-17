/** Alta y edición de la asignación de una persona del proveedor a un proyecto. Proyecto y persona solo se eligen al crear. */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { enterpriseSubsApi } from '../../services/api'
import type { SubAsignacion } from '../../services/api/tipos-alm'
import { Button, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useListaDeProyectos } from '../../hooks/useListas'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { PAPELES, type Sub, type Worker } from '../SubcontractorsComun'
import { numeroONull, texto, textoONull } from './logica'

export default function FormularioDeAsignacion({ sub, personas, asignacion: a, onClose }: {
  sub: Sub; personas: Worker[]; asignacion?: SubAsignacion; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const fmtMoneda = useFormatoMoneda()
  const { data: proyectos = [] } = useListaDeProyectos({ status: 'active' })
  const tarifas = sub.rates || []
  const [f, setF] = useState({
    project_id: texto(a?.project_id), worker_id: texto(a?.worker_id), rate_id: texto(a?.rate_id), member_role: texto(a?.member_role),
    allocation_pct: texto(a?.allocation_pct), po_number: texto(a?.po_number), po_amount: texto(a?.po_amount),
    hours_contracted: texto(a?.hours_contracted), start_date: texto(a?.start_date), end_date: texto(a?.end_date), notes: texto(a?.notes),
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(x => ({ ...x, [k]: e.target.value })) }
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (): Promise<unknown> => {
      const datos = {
        rate_id: f.rate_id || null, member_role: f.member_role || null, allocation_pct: numeroONull(f.allocation_pct),
        po_number: textoONull(f.po_number), po_amount: numeroONull(f.po_amount), hours_contracted: numeroONull(f.hours_contracted),
        start_date: f.start_date || null, end_date: f.end_date || null, notes: textoONull(f.notes),
      }
      return a ? enterpriseSubsApi.updateAssignment(a.id, datos)
        : enterpriseSubsApi.createAssignment(sub.id, { ...datos, project_id: f.project_id, worker_id: f.worker_id })
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['sub-assignments', sub.id] })
      void qc.invalidateQueries({ queryKey: ['sub-workers', sub.id] })
      toast.success(a ? t('prov88.asignacion_guardada') : t('subcontractors.assignment_created'))
      onClose()
    },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  return (
    <Modal open title={a ? t('prov88.editar_asignacion') : t('subcontractors.nueva_asignacion_2')}
      subtitle={a ? [a.worker_name, `${a.project_code} — ${a.project_name}`].filter(Boolean).join(' · ') : undefined} onClose={onClose} size="sm">
      <div className="ui-rejilla-campos">
        {!a && <>
          <Select className="ui-rejilla-campos__ancho" label={t('subcontractors.proyecto_obligatorio')} value={f.project_id} onChange={set('project_id')}
            placeholder={t('subcontractors.seleccionar')} error={campos.de('project_id')} options={proyectos.map(p => ({ value: p.id, label: `${p.code} — ${p.name}` }))} />
          <Select label={t('externos.persona')} required value={f.worker_id} onChange={set('worker_id')} placeholder={t('subcontractors.seleccionar')}
            error={campos.de('worker_id')} options={personas.map(w => ({ value: w.id, label: `${w.name}${w.role ? ` (${w.role})` : ''}` }))} />
        </>}
        <Select label={t('externos.tarifa')} value={f.rate_id} onChange={set('rate_id')} error={campos.de('rate_id')}
          placeholder={tarifas.length ? t('externos.tarifa_de_la_persona') : t('externos.sin_tarifas')}
          options={tarifas.map(r => ({ value: r.id, label: [r.description, r.cost_rate != null ? fmtMoneda(r.cost_rate, { moneda: r.currency }) : null].filter(Boolean).join(' · ') }))} />
        <Select label={t('externos.papel')} value={f.member_role} onChange={set('member_role')} placeholder={t('externos.papel_por_defecto')}
          options={PAPELES.map(r => ({ value: r, label: t(`externos.papel_${r}`) }))} />
        <Input label={t('externos.dedicacion')} type="number" min="1" max="100" step="1" value={f.allocation_pct} onChange={set('allocation_pct')} error={campos.de('allocation_pct')} />
        <Input label={t('subcontractors.n_pedido_po')} value={f.po_number} onChange={set('po_number')} error={campos.de('po_number')} />
        <Input label={t('subcontractors.techo_po_moneda', { moneda: fmtMoneda.simbolo })} type="number" min="0" step="0.01" value={f.po_amount} onChange={set('po_amount')} error={campos.de('po_amount')} />
        <Input label={t('subcontractors.horas_contratadas')} type="number" min="0" value={f.hours_contracted} onChange={set('hours_contracted')} error={campos.de('hours_contracted')} />
        <DateInput label={t('subcontractors.fecha_inicio')} value={f.start_date} onChange={set('start_date')} />
        <DateInput label={t('prov88.fecha_fin')} value={f.end_date} onChange={set('end_date')} />
        <Textarea className="ui-rejilla-campos__ancho" label={t('subcontractors.notes')} rows={2} value={f.notes} onChange={set('notes')} error={campos.de('notes')} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!f.project_id || (!a && !f.worker_id)}>
          {a ? t('common.save') : t('subcontractors.crear_asignacion')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}
