/**
 * Pestaña de informes programados.
 * Troceado de ReportsPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { useState, useId } from 'react'
import {
  type LucideIcon,
  CalendarDays,
  Trash2,
  Plus,
  X,
  Mail,
  Paperclip,
  FileText,
  Pencil,
  Pause,
  PlayCircle,
  Send,
  CalendarClock,
  CalendarRange,
  } from 'lucide-react'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { scheduledReportsApi, biDeliveryApi, apiUrl } from '../../services/api'
import { Button, EmptyState, Select, IconButton, Checkbox, Input, Cargando, Aviso } from '../../components/ui'
import StatusBadge from '../../components/ui/StatusBadge'
import { fmtDateTime, extractErr, formateadorDeFecha } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useAppT } from '../../i18n/AppLangContext'
import { POLL_FREQUENT_MS } from '../../constants/timings'
import { type ScheduledReportCreate } from './compartido'
import type { InformeProgramado } from '../../services/api/tipos-bi'
import { EntregaDeInforme, cambioDeEntrega, type FormDeEntrega } from './EntregaDeInforme'

const VACIO = {
  name: '', metric: 'hours_by_month', recipients: '', frequency: 'weekly', include_pdf: true,
  include_narrative: false, day_of_week: 0, day_of_month: 1, send_hour: 8,
}

// ── ScheduledReportsTab ────────────────────────────────────────────────────────
export function ScheduledReportsTab() {
  const idCampo = useId()
  const traducir = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const [showCreate, setShowCreate] = useState(false)
  const [editando, setEditando] = useState<InformeProgramado | null>(null)
  const [form, setForm] = useState(VACIO)
  // PENDIENTE 90: canales, formato y webhooks si el programa es una entrega de BI (`report_type = informe`).
  const [entrega, setEntrega] = useState<FormDeEntrega | null>(null)
  const esEntrega = editando?.report_type === 'informe'
  const cerrar = () => { setShowCreate(false); setEditando(null); setForm(VACIO); setEntrega(null) }
  const editar = (r: InformeProgramado) => {
    setForm({ name: r.name, metric: r.metric ?? '', recipients: r.recipients.join(', '), frequency: r.frequency, include_pdf: r.include_pdf,
      include_narrative: r.include_narrative, day_of_week: r.day_of_week ?? 0, day_of_month: r.day_of_month ?? 1, send_hour: r.send_hour ?? 8 })
    setEditando(r); setShowCreate(true)
  }

  const { data: scheduled = [], isLoading } = useQuery({
    queryKey: ['scheduled-reps'],
    queryFn: () => scheduledReportsApi.list().then(r => r.data),
    refetchInterval: POLL_FREQUENT_MS,
  })

  const { mutate: create, isPending: creating } = useMutation({
    mutationFn: async (d: ScheduledReportCreate) => {
      await (editando ? scheduledReportsApi.toggle(editando.id, d) : scheduledReportsApi.create(d))
      if (editando && esEntrega && entrega) await biDeliveryApi.update(editando.id, cambioDeEntrega(entrega))
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['scheduled-reps'] })
      if (editando) qc.invalidateQueries({ queryKey: ['bi-delivery', editando.id] })
      cerrar()
      toast.success(traducir(editando ? 'reportes_ui.programado_guardado' : 'reportes_ui.programado_creado'))
    },
    onError: e => toast.error(extractErr(e, traducir('reportes_ui.error_crear'))),
  })

  const { mutate: remove } = useMutation({
    mutationFn: (id: string) => scheduledReportsApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['scheduled-reps'] }); toast.success(traducir('reportes_ui.informe_eliminado')) },

    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  })

  const { mutate: runNow, isPending: running } = useMutation({
    mutationFn: (id: string) => scheduledReportsApi.run(id).then(r => r.data),
    onSuccess: data => {
      qc.invalidateQueries({ queryKey: ['scheduled-reps'] })
      const to = data.recipients.join(', ') || '—'
      toast.success(data.status === 'queued' ? traducir('reportes_ui.envio_en_curso', { to }) : traducir('reportes_ui.informe_enviado', { to }))
    },
    onError: e => toast.error(extractErr(e, traducir('reportes_ui.error_ejecutar'))),
  })

  const { mutate: toggle } = useMutation({
    mutationFn: ({ id, val }: { id: string; val: boolean }) => scheduledReportsApi.toggle(id, { is_active: val }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['scheduled-reps'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK))
  })

  const FREQ_LABELS: Record<string, string> = { daily: traducir('reportes_ui.frec_daily'), weekly: traducir('reportes_ui.frec_weekly'), monthly: traducir('reportes_ui.frec_monthly') }
  const FREQ_ICONS: Record<string, LucideIcon> = { daily: CalendarClock, weekly: CalendarDays, monthly: CalendarRange }

  const METRICS = [
    { id: 'hours_by_month',        label: traducir('reportes_ui.m_horas_mes') },
    { id: 'margin_by_project',     label: traducir('reportes_ui.m_margen_proyecto') },
    { id: 'ticket_volume_trend',   label: traducir('reportes_ui.m_volumen_tickets') },
    { id: 'sprint_velocity',       label: traducir('reportes_ui.m_velocidad_sprint') },
    { id: 'productivity_by_person',label: traducir('reportes_ui.m_productividad_persona') },
    { id: 'pipeline_by_stage',     label: traducir('reportes_ui.m_pipeline_etapa') },
    { id: 'tasks_overdue',         label: traducir('reportes_ui.m_tareas_vencidas') },
    { id: 'cost_vs_budget',        label: traducir('reportes_ui.m_coste_presupuesto') },
  ]


  // 5 de enero de 2026 es lunes: de ahí salen los siete nombres en el idioma de la persona.
  const DIAS = Array.from({ length: 7 }, (_, i) => formateadorDeFecha({ weekday: 'long', timeZone: 'UTC' }).format(new Date(Date.UTC(2026, 0, 5 + i))))

  const submitForm = () => {
    const data = {
      name:       form.name,
      // Los informes del catálogo no llevan métrica: no se les inventa una al editar.
      ...(editando?.informe_clave ? {} : { metric: form.metric }),
      frequency:  form.frequency,
      include_pdf: form.include_pdf,
      include_narrative: form.include_narrative,
      day_of_week: form.frequency === 'weekly' ? form.day_of_week : null,
      day_of_month: form.frequency === 'monthly' ? form.day_of_month : null,
      send_hour: form.send_hour,
      recipients: form.recipients.split(',').map(r => r.trim()).filter(Boolean),
    }
    create(data)
  }

  return (
    <div>
      <div className="u-row-between-mb16">
        <div>
          <div className="rep-text-md-strong">{traducir('reportes_ui.informes_programados')}</div>
          <div className="u-text2-sm">
            {traducir('reports.envio_automatico_por_email_los_informes_se')}
          </div>
        </div>
        <Button variant={showCreate ? 'secondary' : 'primary'} icon={showCreate ? <X /> : <Plus />} onClick={() => (showCreate ? cerrar() : setShowCreate(true))}>
          {showCreate ? traducir('reportes_ui.cancelar_x') : traducir('reportes_ui.nuevo_informe')}
        </Button>
      </div>

      {/* Aviso de correo */}
      <Aviso tono="aviso">{traducir('reportes_ui.aviso_correo')}</Aviso>

      {/* Formulario nuevo */}
      {showCreate && (
        <div className="ds-card rep-ps rep-tarjeta-resaltada">
          <div className="rep-text-accent-md-strong">
            {editando ? traducir('settings_sections.editar_x', { nombre: editando.name }) : traducir('reports.nuevo_informe_programado')}
          </div>
          <div className="ui-rejilla-campos">
            <Input label={traducir('reportes_ui.nombre_req')} id={`${idCampo}-1`} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder={traducir('reports.report_name')} />
            {!editando?.informe_clave && <Select label={traducir('reports.metrica_2')} placeholder={false} id={`${idCampo}-2`} value={form.metric} onChange={e => setForm(f => ({ ...f, metric: e.target.value }))}>
                {METRICS.map(m => <option key={m.id} value={m.id}>{m.label}</option>)}
              </Select>}
            <Select label={traducir('reportes_ui.frecuencia')} placeholder={false} id={`${idCampo}-3`} value={form.frequency} onChange={e => setForm(f => ({ ...f, frequency: e.target.value }))}>
                {Object.entries(FREQ_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            {form.frequency === 'weekly' && <Select label={traducir('reportes_ui.dia_de_la_semana')} placeholder={false} value={String(form.day_of_week)}
              onChange={e => setForm(f => ({ ...f, day_of_week: Number(e.target.value) }))} options={DIAS.map((d, i) => ({ value: String(i), label: d }))} />}
            {form.frequency === 'monthly' && <Input label={traducir('reportes_ui.dia_del_mes')} type="number" min={1} max={31} value={form.day_of_month}
              onChange={e => setForm(f => ({ ...f, day_of_month: Number(e.target.value) }))} />}
            <Input label={traducir('reportes_ui.hora_de_envio')} type="number" min={0} max={23} value={form.send_hour} onChange={e => setForm(f => ({ ...f, send_hour: Number(e.target.value) }))} />
            <Input label={traducir('reports.destinatarios_emails_separados_por_coma')} id={`${idCampo}-4`} value={form.recipients} onChange={e => setForm(f => ({ ...f, recipients: e.target.value }))} placeholder={traducir('reportes_ui.emails_ejemplo')} />
          </div>
          <Checkbox className="rep-label-sm" checked={!!form.include_pdf}
            onChange={v => setForm(f => ({ ...f, include_pdf: v }))}
            label={traducir('reports.adjuntar_pdf_del_informe_al_email')} />
          <Checkbox className="rep-label-sm" checked={form.include_narrative}
            onChange={v => setForm(f => ({ ...f, include_narrative: v }))} label={traducir('reportes_ui.incluir_narrativa')} />
          {editando && esEntrega && <EntregaDeInforme id={editando.id} valor={entrega} onCambio={setEntrega} />}
          <div className="u-actions-8">
            <Button variant="secondary" onClick={cerrar}>
              {traducir('common.cancel')}
            </Button>
            <Button icon={<CalendarClock />} onClick={submitForm} loading={creating}
              disabled={!form.name || !form.recipients || (esEntrega && !entrega?.channels.length) || form.send_hour < 0 || form.send_hour > 23 || form.day_of_month < 1 || form.day_of_month > 31}>
              {traducir(editando ? 'common.save' : 'reportes_ui.programar')}
            </Button>
          </div>
        </div>
      )}

      {/* Lista */}
      {isLoading ? (
        <Cargando />
      ) : scheduled.length === 0 ? (
        <EmptyState icon={<CalendarClock />} title={traducir('reports.sin_informes_programados')}
          description={traducir('reports.crea_informes_para_recibir_datos_automaticamente_por')}
          ctaLabel={traducir('reportes_ui.nuevo_informe')} onCta={() => setShowCreate(true)} />
      ) : (
        scheduled.map(rep => {
          const IconoFrecuencia = FREQ_ICONS[rep.frequency] || CalendarDays
          return (
          <div className={`ds-card rep-ps${rep.is_active ? '' : ' rep-ps--pausado'}`} key={rep.id}>
            <div className="rep-cabecera-reporte">
              <div className="u-flex1-min0">
                <div className="rep-fila-titulo">
                  <IconoFrecuencia size={16} className="rep-icono-frecuencia" aria-hidden />
                  <span className="u-md-700">{rep.name}</span>
                  {!rep.is_active && (
                    <StatusBadge kind="warning" caps={false}>{traducir('reportes_ui.pausado')}</StatusBadge>
                  )}
                  {rep.include_pdf && (
                    <StatusBadge kind="neutral" caps={false}><Paperclip size={12} aria-hidden />PDF</StatusBadge>
                  )}
                </div>
                <div className="rep-descripcion-reporte">
                  {FREQ_LABELS[rep.frequency]}
                  {rep.frequency === 'weekly' && rep.day_of_week != null && ` · ${DIAS[rep.day_of_week]}`}
                  {rep.frequency === 'monthly' && rep.day_of_month != null && ` · ${traducir('reportes_ui.dia_n', { n: rep.day_of_month })}`}
                  {rep.send_hour != null && ` · ${String(rep.send_hour).padStart(2, '0')}:00`}
                  {rep.metric && ` · ${METRICS.find(m => m.id === rep.metric)?.label || rep.metric}`}
                </div>
                <div className="rep-destinatarios">
                  <Mail size={12} aria-hidden /> {(rep.recipients || []).join(', ')}
                </div>
                {rep.last_status === 'error' && (
                  <Aviso tono="peligro" titulo={traducir('reportes_ui.ultimo_envio_fallo')}>{rep.last_error}</Aviso>
                )}
                {(rep.last_run_at || rep.next_run_at) && (
                  <div className="rep-text-muted-2xs-nota-reporte">
                    {rep.last_run_at && traducir('reportes_ui.ultimo_envio', { fecha: fmtDateTime(rep.last_run_at) })}
                    {rep.last_run_at && rep.next_run_at && ' · '}
                    {rep.next_run_at && traducir('reportes_ui.proximo', { fecha: fmtDateTime(rep.next_run_at) })}
                  </div>
                )}
              </div>
              <div className="rep-acciones-reporte">
                <Button size="sm" variant="secondary" icon={rep.is_active ? <Pause /> : <PlayCircle />} onClick={() => toggle({ id: rep.id, val: !rep.is_active })}>
                  {rep.is_active ? traducir('reportes_ui.pausar') : traducir('reportes_ui.activar')}
                </Button>
                <Button size="sm" variant="secondary" icon={<Send />} onClick={() => runNow(rep.id)} disabled={!rep.is_active} loading={running}>
                  {traducir('reportes_ui.enviar_ahora')}
                </Button>
                {/* Enlace y no el cliente: el navegador abre el PDF en otra pestaña con la cookie de sesión. */}
                <a className="rep-enlace-pdf" href={apiUrl(`/billing-reports/scheduled-reports/${rep.id}/preview-pdf`)} target="_blank"
                  rel="noopener noreferrer">
                  <FileText size={12} aria-hidden /> PDF
                </a>
                <IconButton variante="caja" ariaLabel={traducir('settings_sections.editar_x', { nombre: rep.name })} title={traducir('common.edit')} onClick={() => editar(rep)}><Pencil aria-hidden /></IconButton>
                <IconButton variante="caja" tono="peligro" ariaLabel={traducir('common.delete')} title={traducir('common.delete')} onClick={() => { openConfirmGlobal({ message: traducir('reportes_ui.eliminar_confirm', { nombre: rep.name }), onConfirm: () => remove(rep.id), danger: true }) }}>
                  <Trash2 aria-hidden />
                </IconButton>
              </div>
            </div>
          </div>
          )
        })
      )}
    </div>
  )
}
