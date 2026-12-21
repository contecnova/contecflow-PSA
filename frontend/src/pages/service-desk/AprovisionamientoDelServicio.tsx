/**
 * PENDIENTE 90: el aprovisionamiento automático de un servicio del catálogo
 * (`GET/PUT /sd/catalog/smart/services/{id}/provisioning`), desde su fila en Configuración → Service desk → Catálogo.
 *
 * Se editan el interruptor, el aviso en el historial y los pasos que se rellenan aquí (comentario en el ticket,
 * cambio de estado y asignación a un grupo, elegido por su nombre). Los pasos de proveedores externos (AD, Terraform, Ansible) llevan credenciales y su propia
 * configuración: se ven por su nombre y se conservan tal cual, o se quitan. Los tipos los da el servidor.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, Checkbox, EmptyState, EstadoDeError, IconButton, Modal, Select, Spinner, Switch, Textarea } from '../../components/ui'
import { sdCatalogApi, sdGroupsApi } from '../../services/api'
import type { SdPasoDeAprovisionamiento } from '../../services/api/tipos-sd'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { extractErr } from '../../utils/helpers'
import { ESTADOS_DE_TICKET, etiquetaDeEstadoSd } from './sdUtils'

/** Los pasos que tienen campos en esta pantalla; el resto se conserva sin tocar. */
const EDITABLES = new Set(['comment', 'status_change', 'assign_group'])

export default function AprovisionamientoDelServicio({ servicio, onClose }: { servicio: { id: string; name: string }; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const clave = ['sd-aprovisionamiento', servicio.id]
  const q = useQuery({ queryKey: clave, queryFn: () => sdCatalogApi.provisioning(servicio.id).then(r => r.data) })
  const [activo, setActivo] = useState(false)
  const [avisar, setAvisar] = useState(true)
  const [pasos, setPasos] = useState<SdPasoDeAprovisionamiento[]>([])
  const [nuevo, setNuevo] = useState('')
  const { data: grupos = [] } = useQuery({ queryKey: ['sd-groups'], queryFn: () => sdGroupsApi.list().then(r => r.data) })
  useEffect(() => {
    if (!q.data) return
    setActivo(!!q.data.config.enabled)
    setAvisar(q.data.config.notify_on_provision ?? true)
    setPasos(q.data.config.steps ?? [])
  }, [q.data])

  const guardar = useMutation({
    mutationFn: () => sdCatalogApi.saveProvisioning(servicio.id, {
      ...q.data?.config, enabled: activo, notify_on_provision: avisar, steps: pasos,
    }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: clave })
      toast.success(t('sd_cfg.aprov_guardado'))
      onClose()
    },
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })

  const cambiar = (i: number, cambios: Partial<SdPasoDeAprovisionamiento>) => setPasos(ps => ps.map((p, j) => (j === i ? { ...p, ...cambios } : p)))
  const nombreDePaso = (tipo: string) => etiquetaCodigo(t, 'sd_cfg.aprov_paso', tipo)
  const tiposNuevos = (q.data?.step_types ?? []).filter(x => EDITABLES.has(x))
  const inicial = q.data ? JSON.stringify([!!q.data.config.enabled, q.data.config.notify_on_provision ?? true, q.data.config.steps ?? []]) : ''

  return (
    <Modal open size="lg" onClose={onClose} title={t('sd_cfg.aprov_titulo', { nombre: servicio.name })}
      cambiosSinGuardar={!!q.data && JSON.stringify([activo, avisar, pasos]) !== inicial}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button disabled={!q.data} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </>}>
      {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => { void q.refetch() }} /> : (
        <div className="u-stack-14">
          <Switch label={t('sd_cfg.aprov_activo')} ayuda={t('sd_cfg.aprov_activo_ayuda')} checked={activo} onChange={setActivo} />
          <Checkbox label={t('sd_cfg.aprov_avisar')} checked={avisar} onChange={setAvisar} />
          <h4 className="u-text1-sm-600">{t('sd_cfg.aprov_pasos')}</h4>
          {pasos.length === 0 && <EmptyState compacto title={t('sd_cfg.aprov_sin_pasos')} />}
          {pasos.map((p, i) => (
            <div key={i} className="u-row-between">
              <div className="u-flex1-min0 u-stack-6">
                <span className="u-text1-sm-600">{`${i + 1}. ${nombreDePaso(p.type)}`}</span>
                {p.type === 'comment' && (
                  <Textarea label={t('sd_cfg.aprov_comentario')} rows={2} value={p.content ?? ''} onChange={e => cambiar(i, { content: e.target.value })} />
                )}
                {p.type === 'status_change' && (
                  <Select label={t('sd_cfg.aprov_estado')} value={p.target_status ?? ''} placeholder={t('sd_cfg.aprov_elige_estado')}
                    options={ESTADOS_DE_TICKET.map(v => ({ value: v, label: etiquetaDeEstadoSd(v) }))}
                    onChange={e => cambiar(i, { target_status: e.target.value })} />
                )}
                {p.type === 'assign_group' && (
                  <Select label={t('sd_cfg.aprov_grupo')} value={String(p.group ?? '')} placeholder={t('sd_cfg.aprov_elige_grupo')}
                    options={grupos.map(g => ({ value: g.id, label: g.name }))}
                    onChange={e => cambiar(i, { group: e.target.value })} />
                )}
                {!EDITABLES.has(p.type) && <span className="u-text2-xs">{t('sd_cfg.aprov_paso_externo')}</span>}
              </div>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('sd_cfg.aprov_quitar_paso', { nombre: nombreDePaso(p.type) })}
                title={t('common.delete')} onClick={() => setPasos(ps => ps.filter((_, j) => j !== i))}><Trash2 aria-hidden /></IconButton>
            </div>
          ))}
          <div className="u-row-center-6">
            <Select suelto aria-label={t('sd_cfg.aprov_nuevo_paso')} value={nuevo} placeholder={t('sd_cfg.aprov_nuevo_paso')}
              options={tiposNuevos.map(x => ({ value: x, label: nombreDePaso(x) }))} onChange={e => setNuevo(e.target.value)} />
            <Button variant="secondary" icon={<Plus aria-hidden />} disabled={!nuevo}
              onClick={() => { setPasos(ps => [...ps, { type: nuevo }]); setNuevo('') }}>{t('sd_cfg.aprov_anadir')}</Button>
          </div>
        </div>
      )}
    </Modal>
  )
}
