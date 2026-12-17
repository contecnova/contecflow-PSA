/** Corregir nombre, descripción y «por defecto» de un flujo de aprobación ya creado (PENDIENTE 88). */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Checkbox, Input, Modal, PieDeModal, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { approvalsApi } from '../../services/api'

export default function DatosDelFlujo({ flujo, onClose }: {
  flujo: { id: string; name: string; description?: string | null; is_default?: boolean | null }; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [d, setD] = useState({ name: flujo.name, description: flujo.description ?? '', is_default: !!flujo.is_default })
  const guardar = useMutation({
    mutationFn: () => approvalsApi.updateWorkflow(flujo.id, { ...d, name: d.name.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['approval-workflow'] })
      qc.invalidateQueries({ queryKey: ['approval-workflows'] })
      onClose()
    },
    onError: e => toast.error(extractErr(e, t('approvals.error_generic'))),
  })
  return (
    <Modal open title={t('approvals.editar_flujo')} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={t('common.name')} value={d.name} maxLength={255} onChange={e => setD({ ...d, name: e.target.value })} />
        <Textarea label={t('common.description')} rows={3} value={d.description} onChange={e => setD({ ...d, description: e.target.value })} />
        <Checkbox checked={d.is_default} onChange={v => setD({ ...d, is_default: v })} label={t('approvals.flujo_por_defecto')} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!d.name.trim()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
