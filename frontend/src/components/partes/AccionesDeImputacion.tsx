/**
 * Editar y borrar una imputación propia (PENDIENTE 88), igual en Imputar y en el historial del cronómetro.
 * Aprobada o facturada ya no se toca: se dice en lugar de los botones, como responde el servidor.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil, Trash2 } from 'lucide-react'
import { imputationsApi } from '../../services/api'
import type { Imputacion } from '../../services/api/tipos-personas'
import { Button, Checkbox, IconButton, Input, Modal, PieDeModal, StatusBadge, Textarea, useErroresDeCampo } from '../ui'
import { useConfirm } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { HORAS_MAXIMAS_POR_DIA } from '../../utils/umbrales'

const CONSULTAS = ['my-week', 'imputations-today', 'timer-history', 'dash-hours-week', 'timesheets-mine', 'timesheets-pending', 'timesheets-team']

function useRefrescarHoras() {
  const qc = useQueryClient()
  return () => CONSULTAS.forEach(clave => void qc.invalidateQueries({ queryKey: [clave] }))
}

function EditarImputacion({ imputacion, onClose }: { imputacion: Imputacion; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const refrescar = useRefrescarHoras()
  const campos = useErroresDeCampo()
  const [f, setF] = useState({ hours: String(imputacion.hours), description: imputacion.description ?? '', is_billable: imputacion.is_billable })
  const horas = Number(f.hours)
  const guardar = useMutation({
    mutationFn: () => imputationsApi.update(imputacion.id, { ...f, hours: horas }),
    onMutate: () => campos.limpiar(),
    onSuccess: () => { refrescar(); toast.success(t('imputa_page.updated_ok')); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e)) },
  })
  return (
    <Modal open size="sm" title={t('imputa_page.edit_aria')} onClose={onClose}
      subtitle={[imputacion.project?.name, imputacion.task?.title, fmtDate(imputacion.date)].filter(Boolean).join(' · ')}>
      <div className="u-stack-14">
        <Input label={t('imputa_page.hours_edit')} type="number" step="0.25" min="0.25" max={HORAS_MAXIMAS_POR_DIA} error={campos.de('hours')}
          value={f.hours} onChange={e => setF({ ...f, hours: e.target.value })} />
        <Textarea label={t('imputa_page.description_edit')} rows={3} error={campos.de('description')}
          value={f.description} onChange={e => setF({ ...f, description: e.target.value })} />
        <Checkbox label={t('imputa_page.billable_label')} checked={f.is_billable} onChange={m => setF({ ...f, is_billable: m })} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button loading={guardar.isPending} disabled={!(horas > 0)} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </PieDeModal>
    </Modal>
  )
}

export default function AccionesDeImputacion({ imputacion }: { imputacion: Imputacion }) {
  const t = useAppT()
  const toast = useToast()
  const { confirmar } = useConfirm()
  const refrescar = useRefrescarHoras()
  const [editando, setEditando] = useState(false)
  const borrar = useMutation({
    mutationFn: () => imputationsApi.delete(imputacion.id),
    onSuccess: () => { refrescar(); toast.success(t('imputa_page.deleted_ok')) },
    onError: e => toast.error(extractErr(e)),
  })
  if (imputacion.is_invoiced) return <StatusBadge kind="neutral" caps={false}>{t('imputa_page.facturada')}</StatusBadge>
  if (imputacion.is_approved) return <StatusBadge kind="success" caps={false}>{t('imputa_page.aprobada')}</StatusBadge>
  return (
    <span className="u-row-center-8">
      <IconButton variante="caja" ariaLabel={t('imputa_page.edit_aria')} onClick={() => setEditando(true)}><Pencil /></IconButton>
      <IconButton variante="caja" tono="peligro" ariaLabel={t('imputa_page.delete_aria')} disabled={borrar.isPending}
        onClick={async () => { if (await confirmar({ message: t('imputa_page.confirm_delete'), danger: true })) borrar.mutate() }}><Trash2 /></IconButton>
      {editando && <EditarImputacion imputacion={imputacion} onClose={() => setEditando(false)} />}
    </span>
  )
}
