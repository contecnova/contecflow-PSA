/**
 * Webhooks salientes de la empresa (PENDIENTE 88): alta, edición, prueba, pausa y borrado. El servidor lo tenía todo y
 * ninguna pantalla lo usaba; aquí además se reactivan los que suspende el cortacircuitos (A44).
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, RotateCcw, Send, Trash2, Webhook } from 'lucide-react'
import { Button, Card, Checkbox, IconButton, Input, Modal, PieDeModal, ProjectSelect, StatusBadge, Tabla, useErroresDeCampo } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { enterpriseApi } from '../../services/api'
import type { EventoDeWebhook, WebhookSaliente } from '../../services/api/tipos-plataforma'

const CLAVE = ['outbound-webhooks']

function Formulario({ webhook, eventos, onClose }: { webhook?: WebhookSaliente; eventos: EventoDeWebhook[]; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [d, setD] = useState({ name: webhook?.name ?? '', url: webhook?.url ?? '', secret: '', project_id: '', is_active: webhook?.is_active ?? true })
  const [elegidos, setElegidos] = useState<string[]>(webhook?.events ?? [])
  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => {
      const datos = { name: d.name.trim(), url: d.url.trim(), events: elegidos, ...(d.secret ? { secret: d.secret } : {}) }
      return webhook ? enterpriseApi.updateWebhook(webhook.id, { ...datos, ...(webhook.suspended ? {} : { is_active: d.is_active }) })
        : enterpriseApi.createWebhook({ ...datos, project_id: d.project_id || null })
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVE }); toast.success(t('webhook_log_page.guardado')); onClose() },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e)) },
  })
  return (
    <Modal open title={t(webhook ? 'webhook_log_page.editar_webhook' : 'webhook_log_page.nuevo_webhook')} onClose={onClose}>
      <div className="u-stack-14">
        <Input label={t('common.name')} value={d.name} maxLength={255} error={campos.de('name')} onChange={e => setD({ ...d, name: e.target.value })} />
        <Input label={t('webhook_log_page.col_url')} type="url" placeholder="https://" value={d.url} error={campos.de('url')} onChange={e => setD({ ...d, url: e.target.value })} />
        <Input label={t('webhook_log_page.secreto')} type="password" autoComplete="off" value={d.secret} hint={t(webhook?.has_secret ? 'webhook_log_page.secreto_guardado' : 'webhook_log_page.secreto_ayuda')}
          onChange={e => setD({ ...d, secret: e.target.value })} />
        {!webhook && <ProjectSelect label={t('webhook_log_page.solo_un_proyecto')} value={d.project_id} onChange={id => setD({ ...d, project_id: id })} />}
        <fieldset className="ds-grupo-opciones">
          <legend>{t('webhook_log_page.eventos')}</legend>
          <div className="ui-rejilla-campos">
            {eventos.map(e => (
              <Checkbox key={e.value} label={e.label} checked={elegidos.includes(e.value)}
                onChange={v => setElegidos(x => (v ? [...x, e.value] : x.filter(y => y !== e.value)))} />
            ))}
          </div>
        </fieldset>
        {webhook && !webhook.suspended && <Checkbox label={t('webhook_log_page.activo')} checked={d.is_active} onChange={v => setD({ ...d, is_active: v })} />}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!d.name.trim() || !d.url.trim() || elegidos.length === 0} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function WebhooksDeLaEmpresa({ webhooks, eventos, onVerLlamadas }: {
  webhooks: WebhookSaliente[]; eventos: EventoDeWebhook[]; onVerLlamadas: (id: string) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [abierto, setAbierto] = useState<WebhookSaliente | 'nuevo' | null>(null)
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVE })
  const alFallar = (e: unknown) => toast.error(extractErr(e))
  const reactivar = useMutation({ mutationFn: (id: string) => enterpriseApi.reactivateWebhook(id), onSuccess: refrescar, onError: alFallar })
  const borrar = useMutation({ mutationFn: (id: string) => enterpriseApi.deleteWebhook(id), onSuccess: refrescar, onError: alFallar })
  const probar = useMutation({
    mutationFn: (id: string) => enterpriseApi.testWebhook(id).then(r => r.data),
    onSuccess: r => (r.ok ? toast.success(t('webhook_log_page.prueba_bien', { ms: r.duration_ms ?? 0 }))
      : toast.error(t('webhook_log_page.prueba_mal', { motivo: r.error ?? `HTTP ${r.status_code ?? '—'}` }))),
    onError: alFallar,
  })
  const pedirBorrar = async (w: WebhookSaliente) => {
    if (await confirmar({ message: t('webhook_log_page.confirmar_borrar', { nombre: w.name || w.url }), danger: true, confirmLabel: t('common.delete') })) borrar.mutate(w.id)
  }
  return (
    <Card>
      <div className="u-stack-12">
        <div className="u-row-between">
          <strong>{t('webhook_log_page.webhooks_de_la_empresa')}</strong>
          <Button size="sm" icon={<Plus />} onClick={() => setAbierto('nuevo')}>{t('webhook_log_page.nuevo_webhook')}</Button>
        </div>
        <Tabla<WebhookSaliente> etiqueta={t('webhook_log_page.webhooks_de_la_empresa')} filas={webhooks} densidad="compacta" onFila={w => setAbierto(w)}
          vacio={{ icono: <Webhook />, titulo: t('webhook_log_page.sin_webhooks') }}
          columnas={[
            { key: 'name', label: t('common.name'), cabeceraDeFila: true, render: (_v, w) => w.name || w.url },
            { key: 'url', label: t('webhook_log_page.col_url'), render: (_v, w) => <span className="ds-codigo whl-url" title={w.url}>{w.url}</span> },
            { key: 'events', label: t('webhook_log_page.eventos'), sortable: false, render: (_v, w) => (
              <span title={w.events.join(', ')}>{w.events.length}</span>) },
            { key: 'project_name', label: t('tarifas_ui.un_proyecto'), render: (_v, w) => <EnlaceAFicha tipo="proyecto" id={w.project_id} nombre={w.project_name} /> },
            { key: 'is_active', label: t('common.status'), render: (_v, w) => (
              <StatusBadge kind={w.suspended ? 'danger' : w.is_active ? 'success' : 'neutral'} caps={false}>
                {w.suspended ? t('webhook_log_page.fallos_seguidos', { n: w.consecutive_failures ?? 0 }) : t(w.is_active ? 'webhook_log_page.activo' : 'webhook_log_page.en_pausa')}
              </StatusBadge>) },
            { key: 'total_deliveries', label: t('webhook_log_page.llamadas'), alinear: 'derecha', render: (_v, w) => (
              <Button size="sm" variant="ghost" onClick={e => { e.stopPropagation(); onVerLlamadas(w.id) }}>
                {t('webhook_log_page.llamadas_y_fallos', { n: w.total_deliveries, fallos: w.failed_deliveries })}</Button>) },
            { key: 'last_triggered_at', label: t('webhook_log_page.ultima'), render: (_v, w) => fmtDateTime(w.last_triggered_at) || '—' },
            { key: 'acciones', label: <span className="u-sr-only">{t('common.col_acciones')}</span>, sortable: false, render: (_v, w) => (
              <span className="u-row-8" role="presentation" onClick={e => e.stopPropagation()}>
                {w.suspended && <IconButton variante="caja" ariaLabel={t('webhook_log_page.reactivar')} onClick={() => reactivar.mutate(w.id)}><RotateCcw /></IconButton>}
                <IconButton variante="caja" ariaLabel={t('webhook_log_page.probar')} disabled={probar.isPending} onClick={() => probar.mutate(w.id)}><Send /></IconButton>
                <IconButton variante="caja" ariaLabel={t('common.edit')} onClick={() => setAbierto(w)}><Pencil /></IconButton>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('common.delete')} onClick={() => { void pedirBorrar(w) }}><Trash2 /></IconButton>
              </span>) },
          ]} />
      </div>
      {abierto && <Formulario webhook={abierto === 'nuevo' ? undefined : abierto} eventos={eventos} onClose={() => setAbierto(null)} />}
    </Card>
  )
}
