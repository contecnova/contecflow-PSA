/** Cambiar una integración o un webhook del chat sin borrarlos: nombre, canal y si están activos. */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, DatosDeFicha, Input, Modal, PieDeModal, Select, Switch } from '../ui'
import { collabApi } from '../../services/collaborationApi'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { etiquetaDeIntegracion, useCanales, type IntegracionDelChat, type WebhookDelChat } from './comun'

function useGuardar(guardar: () => Promise<unknown>, clave: string, onClose: () => void) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  return useMutation({
    mutationFn: guardar,
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['chat-admin', clave] }); toast.success(t('chat_admin.cambios_guardados')); onClose() },
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })
}

export function EditarIntegracion({ integracion: it, onClose }: { integracion: IntegracionDelChat; onClose: () => void }) {
  const t = useAppT()
  const [nombre, setNombre] = useState(it.name ?? '')
  const [activa, setActiva] = useState(it.is_enabled !== false)
  const guardar = useGuardar(() => collabApi.updateIntegration(it.id, { name: nombre.trim(), is_enabled: activa }), 'integraciones', onClose)
  return (
    <Modal open size="sm" title={t('settings_sections.editar_x', { nombre: it.name ?? '' })} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'tipo', etiqueta: t('chat_admin.kind_label'), valor: etiquetaDeIntegracion(t, it.kind) },
          { clave: 'alta', etiqueta: t('chat_admin.creada_el'), valor: fmtDateTime(it.created_at) },
        ]} />
        <Input label={t('chat_admin.col_name')} value={nombre} maxLength={120} onChange={e => setNombre(e.target.value)} />
        <Switch label={t('chat_admin.col_active')} checked={activa} onChange={setActiva} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!nombre.trim()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function EditarWebhook({ webhook: w, onClose }: { webhook: WebhookDelChat; onClose: () => void }) {
  const t = useAppT()
  const canales = useCanales()
  const [nombre, setNombre] = useState(w.name ?? '')
  const [canal, setCanal] = useState(w.target_channel_id ?? '')
  const [activo, setActivo] = useState(w.is_active !== false)
  const guardar = useGuardar(() => collabApi.updateWebhook(w.id, { name: nombre.trim(), is_active: activo, ...(canal ? { target_channel_id: canal } : {}) }), 'webhooks', onClose)
  return (
    <Modal open size="sm" title={t('settings_sections.editar_x', { nombre: w.name ?? '' })} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'ultima', etiqueta: t('chat_admin.webhook_ultima_llamada'), valor: w.last_called_at ? fmtDateTime(w.last_called_at) : t('chat_admin.webhook_sin_llamadas') },
          { clave: 'fallos', etiqueta: t('chat_admin.webhook_fallos'), valor: String(w.failure_count ?? 0) },
        ]} />
        <Input label={t('chat_admin.col_name')} value={nombre} onChange={e => setNombre(e.target.value)} />
        <Select label={t('chat_admin.target_channel_label')} value={canal} placeholder={t('chat_admin.elige_canal')}
          options={canales.map(c => ({ value: c.id, label: c.nombre }))} onChange={e => setCanal(e.target.value)} />
        <Switch label={t('chat_admin.webhook_activo')} checked={activo} onChange={setActivo} />
        <p className="u-text2-sm">{t('chat_admin.webhook_secreto_no_cambia')}</p>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!nombre.trim()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
