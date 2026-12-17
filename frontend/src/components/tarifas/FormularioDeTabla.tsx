/** Alta y edición de una tabla de tarifas con el mismo formulario (PENDIENTE 88: antes solo se creaba, duplicaba o borraba). */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Checkbox, Input, Modal, PieDeModal, Select, useErroresDeCampo } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { rateCardsApi } from '../../services/api'
import type { TablaDeTarifas, TarifaAplicaA } from '../../services/api/tipos-finanzas'

export default function FormularioDeTabla({ tabla, onHecho, onClose }: {
  tabla?: TablaDeTarifas; onHecho: (id: string) => void; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [d, setD] = useState({ name: tabla?.name ?? '', description: tabla?.description ?? '',
    applies_to: tabla?.applies_to ?? ('role' as TarifaAplicaA), is_default: tabla?.is_default ?? false })
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => {
      const datos = { ...d, name: d.name.trim() }
      return tabla ? rateCardsApi.update(tabla.id, datos) : rateCardsApi.create(datos)
    },
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: ['rate-cards'] })
      qc.invalidateQueries({ queryKey: ['rate-card'] })
      toast.success(t(tabla ? 'tarifas_ui.tabla_actualizada' : 'tarifas_ui.tabla_creada'))
      onHecho(r.data.id)
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e)) },
  })
  return (
    <Modal open title={t(tabla ? 'tarifas_ui.editar_tabla' : 'ratecards.nueva_tabla_de_tarifas_2')} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={t('tarifas_ui.nombre_req')} value={d.name} maxLength={120} error={campos.de('name')}
          onChange={e => setD(f => ({ ...f, name: e.target.value }))} placeholder={t('ratecards.nombre_de_la_tabla')} />
        <Input label={t('ratecards.descripcion')} value={d.description} maxLength={500} error={campos.de('description')}
          onChange={e => setD(f => ({ ...f, description: e.target.value }))} placeholder={t('tarifas_ui.descripcion_opcional')} />
        <Select label={t('tarifas_ui.aplicar_a')} value={d.applies_to} placeholder={false}
          onChange={e => setD(f => ({ ...f, applies_to: e.target.value as TarifaAplicaA }))} options={[
            { value: 'role', label: t('ratecards.por_rol_perfil') },
            { value: 'department', label: t('ratecards.por_departamento') },
            { value: 'client', label: t('ratecards.por_cliente') },
          ]} />
        <Checkbox className="rc-check" checked={d.is_default} onChange={v => setD(f => ({ ...f, is_default: v }))}
          label={t('ratecards.tabla_por_defecto_se_usa_cuando_no')} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!d.name.trim()}>
            {t(tabla ? 'tarifas_ui.guardar' : 'tarifas_ui.crear_tabla')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
