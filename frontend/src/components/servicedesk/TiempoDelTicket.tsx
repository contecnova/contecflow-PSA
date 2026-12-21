/** Tiempo del ticket: registrarlo, ver quién y cuándo lo puso, corregirlo o quitarlo (PENDIENTE 88). Pide `sd.trabajar`. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Trash2 } from 'lucide-react'
import { ticketsApi } from '../../services/api'
import type { SdApunteDeTiempo } from '../../services/api/tipos-sd'
import { Button, Checkbox, IconButton, Input, Modal, PieDeModal, Select, StatusBadge } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { fmtDate, fmtMinutes } from '../../pages/service-desk/sdUtils'

export default function TiempoDelTicket({ ticketId, onCambio }: { ticketId: string; onCambio: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const trabaja = puede('sd.trabajar')
  const [cantidad, setCantidad] = useState('')
  const [unidadDeTiempo, setUnidadDeTiempo] = useState('minutes')
  const [descripcion, setDescripcion] = useState('')
  const [facturable, setFacturable] = useState(false)
  const { data: apuntes = [] } = useQuery({
    queryKey: ['sd-ticket-time', ticketId], queryFn: () => ticketsApi.timeLogs(ticketId).then(r => r.data), enabled: trabaja,
  })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['sd-ticket-time', ticketId] }); onCambio() }
  const registrar = useMutation({
    mutationFn: () => ticketsApi.timelog(ticketId, { minutes: Number(cantidad), unit: unidadDeTiempo, billable: facturable, description: descripcion.trim() || null }),
    onSuccess: res => {
      refrescar(); setCantidad(''); setDescripcion('')
      // Dice si el tiempo llegó a los partes o por qué no: sin eso, el agente
      // daba por imputado lo que se había quedado en el ticket.
      const r = res.data
      if (r?.timesheet === 'created') toast.success(t('sd_cfg.time_to_timesheet', { h: r.hours ?? 0 }))
      else if (r?.timesheet === 'skipped') toast.info(t('sd_cfg.time_not_to_timesheet', { reason: r.reason ?? '' }))
      else toast.success(t('soporte88.tiempo_registrado'))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  if (!trabaja) return null
  return (
    <div className="u-mb-20">
      <div className="tkd-section-title">{t('service_desk.detail_log_time')}</div>
      <div className="u-wrap-center-8">
        <Input type="number" min={1} aria-label={t('service_desk.detail_time_spent')} placeholder={t('service_desk.detail_time_spent')} value={cantidad} onChange={e => setCantidad(e.target.value)} className="tkd-input--flex1" />
        <Select suelto placeholder={false} aria-label={t('ticketdetail.unidad')} value={unidadDeTiempo} onChange={e => setUnidadDeTiempo(e.target.value)} className="tkd-input--unit">
          <option value="minutes">{t('ticketdetail.unidad_min')}</option>
          <option value="hours">{t('ticketdetail.unidad_h')}</option>
          <option value="days">{t('ticketdetail.unidad_d')}</option>
        </Select>
        <Input aria-label={t('soporte88.tiempo_en_que')} placeholder={t('soporte88.tiempo_en_que')} maxLength={255} value={descripcion} onChange={e => setDescripcion(e.target.value)} className="tkd-input--flex1" />
        <Checkbox className="tkd-check tkd-check--nowrap" checked={facturable} onChange={setFacturable} aria-label={t('sd_cfg.time_billable')} label={t('sd_cfg.time_billable')} />
        <Button onClick={() => registrar.mutate()} disabled={registrar.isPending || !cantidad} loading={registrar.isPending}>{t('service_desk.detail_add_btn')}</Button>
      </div>
      {apuntes.map(a => <Apunte key={a.id} ticketId={ticketId} apunte={a} onCambio={refrescar} />)}
    </div>
  )
}

function Apunte({ ticketId, apunte: a, onCambio }: { ticketId: string; apunte: SdApunteDeTiempo; onCambio: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const [editando, setEditando] = useState(false)
  const quitar = useMutation({
    mutationFn: () => ticketsApi.deleteTimeLog(ticketId, a.id), onSuccess: onCambio,
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const pedirQuitar = async () => {
    if (await confirmar({ message: t('soporte88.tiempo_quitar_confirmar', { n: fmtMinutes(a.minutes) }), danger: true })) quitar.mutate()
  }
  return (
    <div className="tkd-hist">
      <span className="tkd-hist__text">
        <strong>{fmtMinutes(a.minutes)}</strong> · <EnlaceAFicha tipo="persona" id={a.user_id} nombre={a.user_name} />
        {a.description ? ` · ${a.description}` : ''}
        {a.billable && <> <StatusBadge caps={false}>{t('sd_cfg.time_billable')}</StatusBadge></>}
        {a.en_partes && <> <StatusBadge kind="info" caps={false}>{t('soporte88.tiempo_en_partes')}</StatusBadge></>}
      </span>
      <span className="tkd-hist__date">
        {fmtDate(a.logged_at)}
        {a.puede_corregir && <>
          <IconButton ariaLabel={t('soporte88.tiempo_editar')} onClick={() => setEditando(true)}><Pencil aria-hidden /></IconButton>
          <IconButton tono="peligro" ariaLabel={t('soporte88.tiempo_quitar')} onClick={() => { void pedirQuitar() }}><Trash2 aria-hidden /></IconButton>
        </>}
      </span>
      {editando && <EditarApunte ticketId={ticketId} apunte={a} onClose={() => setEditando(false)} onGuardado={() => { setEditando(false); onCambio() }} />}
    </div>
  )
}

function EditarApunte({ ticketId, apunte, onClose, onGuardado }: { ticketId: string; apunte: SdApunteDeTiempo; onClose: () => void; onGuardado: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const [minutos, setMinutos] = useState(String(apunte.minutes))
  const [descripcion, setDescripcion] = useState(apunte.description ?? '')
  const [facturable, setFacturable] = useState(apunte.billable)
  const guardar = useMutation({
    mutationFn: () => ticketsApi.updateTimeLog(ticketId, apunte.id, { minutes: Number(minutos), description: descripcion.trim() || null, billable: facturable }),
    onSuccess: onGuardado, onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <Modal open title={t('soporte88.tiempo_editar')} onClose={onClose}>
      <form className="u-stack-12" onSubmit={e => { e.preventDefault(); guardar.mutate() }}>
        <Input type="number" min={1} label={t('soporte88.minutos')} value={minutos} onChange={e => setMinutos(e.target.value)} required />
        <Input label={t('soporte88.tiempo_en_que')} maxLength={255} value={descripcion} onChange={e => setDescripcion(e.target.value)} />
        <Checkbox checked={facturable} onChange={setFacturable} label={t('sd_cfg.time_billable')} />
        <PieDeModal>
          <Button type="button" variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button type="submit" loading={guardar.isPending} disabled={!(Number(minutos) > 0)}>{t('common.save')}</Button>
        </PieDeModal>
      </form>
    </Modal>
  )
}
