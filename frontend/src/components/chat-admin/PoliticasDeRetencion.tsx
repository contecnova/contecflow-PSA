/** Retención del chat: la lista de políticas, que se abren para cambiarlas, y el alta al lado (`colaboracion.administrar`). */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, RefreshCcw, Trash2 } from 'lucide-react'
import { AccionesDeFila, Button, EmptyState, EstadoDeError, IconButton, Modal, Spinner, Table } from '../ui'
import { collabApi } from '../../services/collaborationApi'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { RuntimeGroupEditor, CLAVE_RETENCION_PROPUESTA_CHAT } from '../../pages/settings-sections/SettingsAdvancedSections'
import FormularioDeRetencion from './FormularioDeRetencion'
import AjustesDeRetencion from './AjustesDeRetencion'
import { APPLY_KEYS, SCOPE_KEYS, useCanales, useEquipos, type PoliticaDeRetencionDelChat } from './comun'

/** A qué se aplica: todo el chat, o el equipo o canal por su nombre. */
function useAmbitoDePolitica() {
  const t = useAppT()
  const equipos = useEquipos()
  const canales = useCanales()
  return (p: PoliticaDeRetencionDelChat) => {
    const ambito = SCOPE_KEYS[p.scope] ? t(SCOPE_KEYS[p.scope]) : p.scope
    if (p.scope === 'workspace') return ambito
    const destino = (p.scope === 'team' ? equipos : canales).find(x => x.id === p.target_id)?.nombre
    return `${ambito}: ${destino ?? t('chat_admin.sin_destino')}`
  }
}

export default function PoliticasDeRetencion() {
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const ambitoDe = useAmbitoDePolitica()
  const [abierta, setAbierta] = useState<PoliticaDeRetencionDelChat | null>(null)
  const q = useQuery<PoliticaDeRetencionDelChat[]>({ queryKey: ['retention'], queryFn: () => collabApi.listRetention() as Promise<PoliticaDeRetencionDelChat[]> })
  const data = q.data ?? []
  const purgar = useMutation({
    mutationFn: () => collabApi.runRetention(),
    onSuccess: (d: { deleted?: number }) => toast.success(t('chat_admin.executed_purged', { deleted: d.deleted || 0 })),
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })
  const borrar = useMutation({
    mutationFn: (id: string) => collabApi.deleteRetention(id),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['retention'] }); toast.success(t('chat_admin.politica_eliminada')) },
    onError: e => toast.error(extractErr(e, t('common.error_delete'))),
  })
  const pedirBorrar = (p: PoliticaDeRetencionDelChat) => openConfirmGlobal({
    title: t('settings_sections.eliminar_x', { nombre: p.name }), message: t('chat_admin.politica_eliminar_aviso'),
    confirmLabel: t('common.delete'), danger: true, onConfirm: () => borrar.mutate(p.id),
  })

  return (
    <div className="cadm-split">
      <div className="ds-card cadm-card">
        <div className="cadm-card-head">
          <h3 className="cadm-h3">{t('chat_admin.retention_policies')}</h3>
          {/* 23-11-2026: la purga borra mensajes de forma irreversible: pide confirmación. */}
          <Button variant="secondary" icon={<RefreshCcw aria-hidden />} onClick={() => openConfirmGlobal({
            title: t('chat_admin.confirm_purge_title'), message: t('chat_admin.confirm_purge_msg'),
            confirmLabel: t('chat_admin.run_sweep'), danger: true, onConfirm: () => purgar.mutate(),
          })}>{t('chat_admin.run_sweep')}</Button>
        </div>
        {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => { void q.refetch() }} />
          : data.length === 0 ? <EmptyState compacto title={t('chat_admin.no_policies_hint')} /> : (
          <Table
            data={data}
            onRowClick={setAbierta}
            columns={[
              { key: 'name', label: t('chat_admin.col_name') },
              { key: 'scope', label: t('chat_admin.col_scope'), render: (_v, r) => ambitoDe(r) },
              { key: 'apply_to', label: t('chat_admin.col_apply_to'), render: (_v, r) => APPLY_KEYS[r.apply_to] ? t(APPLY_KEYS[r.apply_to]) : r.apply_to },
              { key: 'retention_months', label: t('chat_admin.col_months') },
              { key: 'is_active', label: t('chat_admin.col_active'), render: (_v, r) => t(r.is_active ? 'common.yes' : 'common.no') },
              { key: 'id', label: t('common.col_acciones'), render: (_v, r) => (
                <AccionesDeFila>
                  <IconButton variante="caja" ariaLabel={t('settings_sections.editar_x', { nombre: r.name })} title={t('common.edit')} onClick={() => setAbierta(r)}><Pencil aria-hidden /></IconButton>
                  <IconButton variante="caja" tono="peligro" ariaLabel={t('settings_sections.eliminar_x', { nombre: r.name })} title={t('common.delete')} onClick={() => pedirBorrar(r)}><Trash2 aria-hidden /></IconButton>
                </AccionesDeFila>) },
            ]}
          />
        )}
      </div>
      <div className="ds-card cadm-card">
        <h4 className="cadm-h4">{t('chat_admin.new_policy')}</h4>
        <FormularioDeRetencion />
        <RuntimeGroupEditor groupId="audit" solo={[CLAVE_RETENCION_PROPUESTA_CHAT]} />
        <AjustesDeRetencion />
      </div>
      {abierta && (
        <Modal open title={t('settings_sections.editar_x', { nombre: abierta.name })} onClose={() => setAbierta(null)}>
          <FormularioDeRetencion politica={abierta} onHecho={() => setAbierta(null)} />
        </Modal>
      )}
    </div>
  )
}
