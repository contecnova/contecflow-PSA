/** Nombre, categoría, responsable, plazo y descripción de un proceso propio (PENDIENTE 88); antes solo se fijaban al crearlo. */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button, Input, Modal, PieDeModal, Select, Textarea } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { bpmnProcessesApi, apiErrorMsg } from '../../services/api'

export interface DatosDeProceso { name: string; category: string; description: string; owner: string; sla: string }

export default function DatosDelProceso({ id, datos, categorias, onHecho, onClose }: {
  id: string; datos: DatosDeProceso; categorias: { value: string; label: string }[]; onHecho: () => Promise<void>; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const [d, setD] = useState(datos)
  const guardar = useMutation({
    // Los vacíos viajan como texto vacío: el servidor ignora los nulos y no se podrían borrar.
    mutationFn: () => bpmnProcessesApi.update(id, { ...d, name: d.name.trim(), owner: d.owner.trim(), sla: d.sla.trim(), description: d.description.trim() }),
    onSuccess: async () => { toast.success(t('bpm.datos_guardados')); await onHecho(); onClose() },
    onError: e => toast.error(apiErrorMsg(e, t('bpm.error_guardar'))),
  })
  const texto = (k: 'name' | 'owner' | 'sla', etiqueta: string, tope: number) => (
    <Input label={etiqueta} value={d[k]} maxLength={tope} onChange={e => setD({ ...d, [k]: e.target.value })} />
  )
  return (
    <Modal open title={t('bpm.editar_datos')} subtitle={datos.name} onClose={onClose}>
      <div className="u-stack-14">
        <div className="ui-rejilla-campos">
          {texto('name', t('bpm.nombre_del_proceso'), 255)}
          <Select label={t('bpm.categoria')} placeholder={false} value={d.category} options={categorias} onChange={e => setD({ ...d, category: e.target.value })} />
          {texto('owner', t('bpm.responsable'), 120)}
          {texto('sla', t('bpm.sla'), 120)}
        </div>
        <Textarea label={t('bpm.descripcion')} rows={3} value={d.description} onChange={e => setD({ ...d, description: e.target.value })} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!d.name.trim()} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
