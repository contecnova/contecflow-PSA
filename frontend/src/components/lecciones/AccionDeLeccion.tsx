/** Una acción de mejora entera: qué, quién, para cuándo, estado y resultado. La corrige quien puede; el resto la lee. */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { leccionesApi } from '../../services/api'
import type { AccionDeMejora as Accion } from '../../services/api'
import { Button, Modal, Select, Textarea, UserSelect } from '../ui'
import DateInput from '../ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

const ESTADOS: Accion['estado'][] = ['abierta', 'en_curso', 'hecha', 'descartada']

export default function AccionDeLeccion({ accion, onClose, onGuardada }: { accion: Accion; onClose: () => void; onGuardada: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const lee = !accion.puedo_editar
  const [v, setV] = useState({
    descripcion: accion.descripcion, responsable_id: accion.responsable_id ?? '', fecha_limite: accion.fecha_limite ?? '',
    estado: accion.estado, resultado: accion.resultado ?? '',
  })
  const pon = (c: Partial<typeof v>) => setV(a => ({ ...a, ...c }))
  const guardar = useMutation({
    mutationFn: () => leccionesApi.editarAccion(accion.id, {
      ...v, descripcion: v.descripcion.trim(), responsable_id: v.responsable_id || null, fecha_limite: v.fecha_limite || null, resultado: v.resultado.trim() || null,
    }),
    onSuccess: onGuardada, onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <Modal open onClose={onClose} title={t('lec.accion_de_mejora')} footer={lee ? undefined : <>
      <Button variant="secondary" onClick={onClose}>{t('lec.cancelar')}</Button>
      <Button loading={guardar.isPending} disabled={v.descripcion.trim().length < 3} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
    </>}>
      <div className="u-stack-16">
        <Textarea label={t('lec.que_hay_que_hacer')} value={v.descripcion} disabled={lee} rows={4} onChange={e => pon({ descripcion: e.target.value })} />
        <UserSelect label={t('lec.responsable')} value={v.responsable_id} disabled={lee} onChange={(id: string) => pon({ responsable_id: id })} placeholder={t('lec.sin_responsable')} />
        <DateInput label={t('lec.fecha_limite')} value={v.fecha_limite} disabled={lee} onChange={e => pon({ fecha_limite: e.target.value })} />
        <Select label={t('lec.estado')} placeholder={false} value={v.estado} disabled={lee} onChange={e => pon({ estado: e.target.value as Accion['estado'] })}>
          {ESTADOS.map(s => <option key={s} value={s}>{t(`lec.accion_${s}`)}</option>)}
        </Select>
        <Textarea label={t('lec.resultado')} value={v.resultado} disabled={lee} rows={3} onChange={e => pon({ resultado: e.target.value })} />
      </div>
    </Modal>
  )
}
