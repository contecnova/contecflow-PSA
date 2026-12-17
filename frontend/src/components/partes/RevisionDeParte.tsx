/**
 * El parte de horas de otra persona (PENDIENTE 88): las líneas día a día y, si está enviado, su revisión.
 * Los ya resueltos se abren igual, en solo lectura, con quién los revisó y sus notas.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Clock, Undo2, X } from 'lucide-react'
import { imputationsApi, timesheetsApi } from '../../services/api'
import type { Imputacion, Timesheet } from '../../services/api/tipos-personas'
import { Aviso, Button, EmptyState, Modal, Spinner, Textarea } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { LARGE_PAGE_SIZE } from '../../constants/pagination'
import { extractErr, fmtCurrency, fmtDate, fmtHours } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

type Decision = 'aprobar' | 'rechazar' | 'devolver'

export default function RevisionDeParte({ timesheet: ts, onClose }: { timesheet: Timesheet; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const monedaEmpresa = useFormatoMoneda().moneda
  const [notes, setNotes] = useState('')
  const pendiente = ts.status === 'submitted'
  const { mutate: decidir, isPending, variables } = useMutation({
    mutationFn: (d: Decision) => d === 'devolver' ? timesheetsApi.sendBack(ts.id, notes) : timesheetsApi.review(ts.id, { approved: d === 'aprobar', notes }),
    onSuccess: () => {
      for (const clave of ['timesheets-pending', 'timesheets-team', 'timesheets-mine']) qc.invalidateQueries({ queryKey: [clave] })
      onClose()
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const boton = (d: Decision) => ({ onClick: () => decidir(d), loading: isPending && variables === d, disabled: isPending })
  const cifras = [
    { label: t('timesheets.horas_totales'), value: fmtHours(ts.total_hours) },
    { label: t('timesheets.horas_facturables_corto'), value: fmtHours(ts.billable_hours) },
    { label: t('timesheets.coste'), value: fmtCurrency(ts.total_cost, monedaEmpresa) },
  ]
  return (
    <Modal open onClose={onClose} size="lg"
      title={t(pendiente ? 'timesheets.modal_revisar' : 'timesheets.modal_parte', { persona: ts.user_name ?? '', semana: fmtDate(ts.week_start) })}
      footer={pendiente ? (
        <>
          <Button variant="danger" icon={<X />} {...boton('rechazar')}>{t('timesheets.rechazar')}</Button>
          <Button variant="secondary" icon={<Undo2 />} {...boton('devolver')}>{t('timesheets.devolver')}</Button>
          <Button icon={<Check />} {...boton('aprobar')}>{t('timesheets.approve')}</Button>
        </>
      ) : undefined}>
      <div className="u-stack-16">
        <div className="ts-review-kpis">
          {cifras.map(({ label, value }) => (
            <div key={label} className="ts-review-kpi">
              <div className="u-text2-xs-mb4">{label}</div>
              <div className="ts-review-kpi-value">{value}</div>
            </div>
          ))}
        </div>
        <LineasDelParte ts={ts} />
        {ts.reviewed_at && <p className="u-text2-sm">{t('timesheets.revisado_por', { quien: ts.reviewer_name ?? '—', fecha: fmtDate(ts.reviewed_at) })}</p>}
        {ts.review_notes && <Aviso tono={ts.status === 'rejected' ? 'peligro' : 'info'}>{ts.review_notes}</Aviso>}
        {pendiente && <Textarea label={t('timesheets.notas_opcional')} value={notes} onChange={e => setNotes(e.target.value)} rows={3} placeholder={t('timesheets.notas_de_revision')} hint={t('timesheets.devolver_ayuda')} />}
      </div>
    </Modal>
  )
}

function LineasDelParte({ ts }: { ts: Timesheet }) {
  const t = useAppT()
  const { data = [], isLoading, isError, error } = useQuery({
    queryKey: ['imputations', 'parte', ts.user_id, ts.week_start],
    queryFn: () => imputationsApi.list({ user_id: ts.user_id, date_from: ts.week_start, date_to: ts.week_end, page_size: LARGE_PAGE_SIZE }).then(r => r.data),
  })
  if (isLoading) return <Spinner />
  if (isError) return <Aviso tono="peligro">{extractErr(error, GENERIC_ERROR_FALLBACK)}</Aviso>
  if (data.length === 0) return <EmptyState compacto icon={<Clock />} title={t('timesheets.sin_imputaciones')} description={t('timesheets.sin_lineas_semana')} />
  const porDia = new Map<string, Imputacion[]>()
  for (const l of data) porDia.set(l.date, [...(porDia.get(l.date) ?? []), l])
  return (
    <div className="u-stack-12">
      {[...porDia].sort(([a], [b]) => a.localeCompare(b)).map(([dia, lineas]) => (
        <div key={dia}>
          <div className="ts-day-head">{fmtDate(dia)}</div>
          {lineas.map(l => (
            <div key={l.id} className="ts-line">
              <div className="ts-line-view">
                <span className="ts-line-hours">{fmtHours(l.hours)}</span>
                <div className="u-flex1-min0">
                  <div className="u-base-600"><EnlaceAFicha tipo="proyecto" id={l.project?.id} codigo={l.project?.code} nombre={l.project?.name} /></div>
                  {l.task && <div className="u-text2-sm"><EnlaceAFicha tipo="tarea" id={l.task.id} codigo={l.task.code} nombre={l.task.title} /></div>}
                  {l.description && <div className="ts-line-desc">{l.description}</div>}
                </div>
                {l.is_billable && <span className="ts-tag ts-tag--billable">{t('timesheets.facturable')}</span>}
              </div>
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}
