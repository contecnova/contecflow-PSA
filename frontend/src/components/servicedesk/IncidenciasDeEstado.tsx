/**
 * Incidencias publicadas de un componente de la página de estado (PENDIENTE 88): las abiertas y las resueltas con todo
 * lo que se ha ido contando a los clientes, y publicar una novedad. Antes se declaraban y no se volvían a ver.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Megaphone } from 'lucide-react'
import { Button, EmptyState, Modal, Select, Spinner, StatusBadge, Textarea } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { sdStatusPageApi } from '../../services/api'
import type { SdComponenteDeEstado, SdIncidenciaDeEstado } from '../../services/api/tipos-sd'

const FASES = ['investigating', 'identified', 'monitoring', 'resolved'] as const

function Incidencia({ i, onHecho }: { i: SdIncidenciaDeEstado; onHecho: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const [fase, setFase] = useState<string>(i.status)
  const [mensaje, setMensaje] = useState('')
  const publicar = useMutation({
    mutationFn: () => sdStatusPageApi.actualizarIncidencia(i.id, { status: fase, message: mensaje.trim() }),
    onSuccess: () => { setMensaje(''); onHecho(); toast.success(t('sd_cfg.sp_novedad_publicada')) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <section className="ds-card ds-card--compacto u-stack-12" aria-label={i.title}>
      <div className="u-row-between">
        <strong>{i.title}</strong>
        <StatusBadge kind={i.resolved_at ? 'success' : 'warning'} caps={false}>{t(`sd_cfg.sp_fase_${i.status}`)}</StatusBadge>
      </div>
      <div className="u-text2-sm">
        {t(`sd_cfg.sp_st_${i.impact}`)} · {fmtDateTime(i.started_at)}{i.resolved_at && ` – ${fmtDateTime(i.resolved_at)}`}
        {i.ticket_id && <> · <EnlaceAFicha tipo="ticket" id={i.ticket_id} nombre={i.ticket_number} /></>}
      </div>
      <ul className="u-stack-8">
        {i.updates.map((u, n) => (
          <li key={n} className="u-sm"><span className="u-text2">{fmtDateTime(u.time)} · {t(`sd_cfg.sp_fase_${u.status}`)}:</span> {u.message}</li>
        ))}
      </ul>
      {!i.resolved_at && (
        <>
          <Select label={t('sd_cfg.sp_fase')} placeholder={false} value={fase} onChange={e => setFase(e.target.value)}
            options={FASES.map(x => ({ value: x, label: t(`sd_cfg.sp_fase_${x}`) }))} />
          <Textarea label={t('sd_cfg.sp_message')} rows={2} value={mensaje} onChange={e => setMensaje(e.target.value)} />
          <div className="u-actions-8">
            <Button size="sm" loading={publicar.isPending} disabled={!mensaje.trim()} onClick={() => publicar.mutate()}>{t('sd_cfg.sp_publicar_novedad')}</Button>
          </div>
        </>
      )}
    </section>
  )
}

export default function IncidenciasDeEstado({ componente, onClose }: { componente: SdComponenteDeEstado; onClose: () => void }) {
  const t = useAppT()
  const qc = useQueryClient()
  const { data = [], isLoading } = useQuery({
    queryKey: ['sd-status-incidents', componente.id], queryFn: () => sdStatusPageApi.incidencias(componente.id).then(r => r.data),
  })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['sd-status-incidents'] }); qc.invalidateQueries({ queryKey: ['sd-status-components'] }) }
  return (
    <Modal open title={`${t('sd_cfg.sp_incidencias')} · ${componente.name}`} onClose={onClose} size="lg">
      {isLoading ? <Spinner /> : data.length === 0 ? <EmptyState icon={<Megaphone />} title={t('sd_cfg.sp_sin_incidencias')} />
        : <div className="u-stack-12">{data.map(i => <Incidencia key={i.id} i={i} onHecho={refrescar} />)}</div>}
    </Modal>
  )
}
