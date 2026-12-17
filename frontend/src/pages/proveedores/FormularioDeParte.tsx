/**
 * Parte manual de horas de una persona del proveedor: alta y corrección mientras no esté facturado.
 * Solo de personas sin acceso (las que tienen login imputan ellas mismas); el coste sale de la tarifa, no se teclea.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { enterpriseSubsApi } from '../../services/api'
import type { SubAsignacion } from '../../services/api/tipos-alm'
import { Button, Input, Modal, PieDeModal, Select, useErroresDeCampo } from '../../components/ui'
import DateInput from '../../components/ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import type { Timelog, Worker } from '../SubcontractorsComun'
import { textoONull } from './logica'

export default function FormularioDeParte({ subId, personas, asignaciones, asignacionId = '', personaId = '', parte, onClose }: {
  subId: string; personas: Worker[]; asignaciones: SubAsignacion[]; asignacionId?: string; personaId?: string; parte?: Timelog; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [f, setF] = useState({
    worker_id: personaId, assignment_id: asignacionId, log_date: parte?.log_date ?? new Date().toISOString().slice(0, 10),
    hours: String(parte?.hours ?? 8), description: parte?.description ?? '', task_reference: parte?.task_reference ?? '',
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(x => ({ ...x, [k]: e.target.value })) }
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (): Promise<unknown> => {
      const datos = { log_date: f.log_date, hours: Number(f.hours), description: textoONull(f.description), task_reference: textoONull(f.task_reference) }
      return parte ? enterpriseSubsApi.updateTimelog(subId, parte.id, datos)
        : enterpriseSubsApi.createTimelog(subId, { ...datos, worker_id: f.worker_id, assignment_id: f.assignment_id || null })
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['sub-timelogs', subId] })
      void qc.invalidateQueries({ queryKey: ['sub-assignments', subId] })
      toast.success(parte ? t('prov88.parte_guardado') : t('subcontractors.hours_logged'))
      onClose()
    },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  return (
    <Modal open title={parte ? t('prov88.editar_parte') : t('subcontractors.registrar_horas')}
      subtitle={parte ? [parte.worker_name, parte.project_name].filter(Boolean).join(' · ') : undefined} onClose={onClose} size="sm">
      {!parte && <p className="u-text2-sm">{t('externos.parte_manual_ayuda')}</p>}
      <div className="ui-rejilla-campos">
        {!parte && <>
          <Select className="ui-rejilla-campos__ancho" label={t('externos.persona_sin_acceso')} required value={f.worker_id} onChange={set('worker_id')}
            placeholder={personas.length ? t('subcontractors.seleccionar') : t('externos.nadie_sin_acceso')} error={campos.de('worker_id')}
            options={personas.map(w => ({ value: w.id, label: w.name }))} />
          <Select label={t('subcontractors.asignacion')} value={f.assignment_id} onChange={set('assignment_id')} placeholder={t('subcontractors.sin_asignacion')}
            error={campos.de('assignment_id')} options={asignaciones.map(a => ({ value: a.id, label: `${a.project_code} — ${a.project_name}` }))} />
        </>}
        <DateInput label={t('subcontractors.col_fecha')} value={f.log_date} onChange={set('log_date')} />
        <Input label={t('subcontractors.horas_obligatorio')} type="number" min="0.5" max="24" step="0.5" value={f.hours} onChange={set('hours')} error={campos.de('hours')} />
        <Input label={t('subcontractors.referencia_de_tarea')} value={f.task_reference} onChange={set('task_reference')} error={campos.de('task_reference')} />
        <Input className="ui-rejilla-campos__ancho" label={t('subcontractors.descripcion')} value={f.description} onChange={set('description')}
          placeholder={t('subcontractors.descripcion_del_parte')} error={campos.de('description')} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!f.log_date || !(Number(f.hours) > 0) || (!parte && !f.worker_id)}>
          {parte ? t('common.save') : t('subcontractors.registrar_horas')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}
