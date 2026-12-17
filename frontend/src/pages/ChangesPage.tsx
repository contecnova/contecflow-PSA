import { useId, useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { projectChangesApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { SolicitudDeCambio } from '../services/api/tipos-proyectos'
import { Button, Modal, PieDeModal, Spinner, EmptyState, Tabs, KpiCard, IconButton, Pulsable, Select, Textarea, SelectorDeContexto } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { ArrowLeftRight, CalendarClock, Check, Coins, FolderOpen, Hourglass, ListChecks, MessageSquare, Pencil, Plus, Trash2, User, Users, Wrench, X, Zap } from 'lucide-react'
import { fmtCurrency, extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import { useAppT } from '../i18n/AppLangContext'
import { useFormValidation } from '../hooks/useFormValidation'
import { alpha } from '../constants/theme'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import ComiteDeCambios from '../components/cambios/ComiteDeCambios'
import FichaDeCambio from '../components/cambios/FichaDeCambio'
import FormularioDeCambio from '../components/cambios/FormularioDeCambio'
import { impactoDe, StatusBadge, STATUS_CFG, tone } from '../components/cambios/comun'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import './ChangesPage.css'
type ChangesTab = 'project' | 'pending' | 'cab'

type TFn = (key: string, params?: Record<string, unknown>) => string

const crearReviewSchema = (t: TFn) => z.object({
  approved: z.boolean(),
  resolution_notes: z.string().trim().optional(),
}).superRefine((values, ctx) => {
  if (!values.approved && !values.resolution_notes) {
    ctx.addIssue({
      code: 'custom',
      path: ['resolution_notes'],
      message: t('changes.err_notes_required'),
    })
  }
})

function ReviewCRModal({ cr, projectId, onClose }: { cr: SolicitudDeCambio; projectId: string | number; onClose: () => void }) {
  const t = useAppT()
  // El impacto se da en la moneda de la empresa (el formulario lo pide con su símbolo).
  const monedaEmpresa = useFormatoMoneda().moneda
  const idPrefix = useId()
  const toast = useToast()
  const qc = useQueryClient()
  const [notes, setNotes] = useState('')
  const reviewSchema = useMemo(() => crearReviewSchema(t), [t])
  const validation = useFormValidation(reviewSchema)
  const { mutate, isPending } = useMutation({
    mutationFn: ({ approved, resolution_notes }: { approved: boolean; resolution_notes?: string }) => projectChangesApi.review(projectId, cr.id, { approved, resolution_notes }),
    onSuccess: () => { validation.setErrors({}); qc.invalidateQueries({ queryKey: ['changes'] }); qc.invalidateQueries({ queryKey: ['all-pending-crs'] }); onClose() },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const impact = impactoDe(cr.impact)
  const notesErr = validation.errors.resolution_notes

  const submitReview = (approved: boolean) => {
    const result = validation.validateForm({ approved, resolution_notes: notes })
    if (!result.success) return
    mutate({ ...result.data, approved })
  }

  return (
    <Modal open title={t('changes.review_cr_title', { code: cr.code })} onClose={onClose}>
      <div className="u-mb-16">
        <div className="chg-review-title">{cr.title}</div>
        <p className="chg-review-desc">{cr.description}</p>
        <div className="chg-review-grid">
          {[
            { key: 'impact', label: t('changes.impact'), value: <span className="chg-tone" style={tone(impact.color)}>{t(impact.labelKey)}</span> },
            { key: 'cost', label: t('changes.extra_cost'), value: cr.cost_impact ? fmtCurrency(cr.cost_impact, monedaEmpresa) : '—' },
            { key: 'days', label: t('changes.extra_days'), value: cr.schedule_impact_days ? t('changes.plus_days', { n: cr.schedule_impact_days }) : '—' },
          ].map(({ key, label, value }) => (
            <div key={key} className="chg-review-cell">
              <div className="chg-review-cell__label">{label}</div>
              <div className="u-base-600">{value}</div>
            </div>
          ))}
        </div>
        {cr.scope_impact && <p className="chg-review-scope"><ListChecks size={14} aria-hidden="true" />{cr.scope_impact}</p>}
      </div>
      <div className="u-mb-16">
        <Textarea label={t('changes.notas_de_resolucion')} id={`${idPrefix}-resolution-notes`} value={notes} onChange={e => { setNotes(e.target.value); validation.clearFieldError('resolution_notes') }} rows={2} aria-invalid={!!notesErr || undefined} aria-describedby={notesErr ? `${idPrefix}-resolution-notes-err` : undefined} />
        {notesErr && <p id={`${idPrefix}-resolution-notes-err`} className="u-field-error">{notesErr}</p>}
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button variant="secondary" icon={<X />} onClick={() => submitReview(false)} disabled={isPending} loading={isPending}>{t('changes.reject')}</Button>
        <Button icon={<Check />} onClick={() => submitReview(true)} disabled={isPending} loading={isPending}>{t('changes.approve')}</Button>
      </PieDeModal>
    </Modal>
  )
}

export default function ChangesPage(): JSX.Element {
  const t = useAppT()
  const monedaEmpresa = useFormatoMoneda().moneda
  const toast = useToast()

  const { puede } = useAuth()
  const gestiona = puede('cambios.responsables')
  const [abierta, abrirCambio, cerrarCambio] = useFichaEnUrl()
  const [filtro, setFiltro] = useState<string[]>([])
  const filtrar = (estados: string[]) => setFiltro(f => (f[0] === estados[0] ? [] : estados))
  const qc = useQueryClient()
  const [selectedProject, setSelectedProject] = useState<string | number>('')
  const [showCreate, setShowCreate] = useState(false)
  const [editing, setEditing] = useState<SolicitudDeCambio | null>(null)
  const [reviewing, setReviewing] = useState<SolicitudDeCambio | null>(null)
  const [tab, setTab] = useState<ChangesTab>('project')

  const { data: projects = [] } = useListaDeProyectos() // 23-11-2026 (04 A8): lista compartida

  const { data: changesData, isLoading } = useQuery({
    queryKey: ['changes', selectedProject],
    queryFn: () => projectChangesApi.list(selectedProject).then(r => r.data),
    enabled: !!selectedProject,
  })

  const { data: allPending = [] } = useQuery({
    queryKey: ['all-pending-crs'],
    queryFn: () => projectChangesApi.allPending().then(r => r.data),
    enabled: puede('cambios.gestionar') && tab === 'pending',
  })

  const { mutate: submit, isPending: saving } = useMutation({
    mutationFn: (cr: SolicitudDeCambio) => projectChangesApi.submit(cr.project_id, cr.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['changes'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: implement } = useMutation({
    mutationFn: (cr: SolicitudDeCambio) => projectChangesApi.implement(cr.project_id, cr.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['changes'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: del } = useMutation({
    mutationFn: (cr: SolicitudDeCambio) => projectChangesApi.delete(cr.project_id, cr.id),
    onSuccess: () => { cerrarCambio(); qc.invalidateQueries({ queryKey: ['changes'], predicate: c => c.queryKey[1] !== 'ficha' }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const todas = changesData?.change_requests || []
  const crs = filtro.length ? todas.filter(c => filtro.includes(c.status)) : todas
  const summary = changesData?.summary
  const newCrButton = gestiona
    ? <Button icon={<Plus />} onClick={() => setShowCreate(true)} disabled={!selectedProject}>{t('changes.nueva_cr')}</Button>
    : undefined

  const acciones = (cr: SolicitudDeCambio) => (
    <>
      {gestiona && ['draft', 'submitted'].includes(cr.status) && (
        <IconButton variante="caja" onClick={() => setEditing(cr)} ariaLabel={t('changes.edit_aria', { code: cr.code ?? '' })}><Pencil /></IconButton>
      )}
      {gestiona && cr.status === 'draft' && <Button size="sm" onClick={() => submit(cr)} loading={saving}>{t('changes.send')}</Button>}
      {['submitted', 'under_review'].includes(cr.status) && puede('cambios.gestionar') && (
        <Button size="sm" onClick={() => setReviewing(cr)}>{t('changes.review')}</Button>
      )}
      {gestiona && cr.status === 'approved' && <Button size="sm" icon={<Wrench />} onClick={() => implement(cr)}>{t('changes.implement')}</Button>}
      {gestiona && !['approved', 'implemented'].includes(cr.status) && (
        <IconButton variante="caja" tono="peligro" onClick={() => openConfirmGlobal({ message: t('changes.delete_confirm'), onConfirm: () => del(cr), danger: true })}
          ariaLabel={t('changes.delete_aria', { code: cr.code ?? '' })}><Trash2 /></IconButton>
      )}
    </>
  )

  return (
    <PageShell>
      <PageHeader
        icon={<ArrowLeftRight />}
        title={t('nav.changes')}
        subtitle={t('changes.subtitle')}
        showListExport={(tab === 'project' && crs.length > 0) || (tab === 'pending' && allPending.length > 0)}
        exportTargetSelector='[data-export-table="changes-list"]'
        exportFilePrefix='changes'
        actions={tab === 'project' ? newCrButton : undefined}
      />
      <div className="ds-page">
      <Tabs
        items={[
          { id: 'project', label: t('changes.tab_project'), icon: <FolderOpen size={14} /> },
          ...(puede('cambios.gestionar') ? [{ id: 'pending', label: t('changes.tab_pending'), count: allPending.length, icon: <Hourglass size={14} /> }] : []),
          ...(puede('cab.gestionar') ? [{ id: 'cab', label: t('changes.tab_cab'), icon: <Users size={14} /> }] : []),
        ]}
        active={tab}
        onChange={(id: string) => setTab(id as ChangesTab)}
      />
      {tab === 'cab' && <ComiteDeCambios abrir={abrirCambio} />}
      {tab === 'project' && (
        <>
          <SelectorDeContexto>
            <Select label={t('uikit.etiqueta_proyecto')} placeholder={false} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
              <option value="">{t('changes.select_project_ph')}</option>
              {projects.map((p) => <option key={p.id} value={String(p.id)}>{p.code} — {p.name}</option>)}
            </Select>
          </SelectorDeContexto>

          {selectedProject && summary && (summary.total ?? 0) > 0 && (
            <div className="ds-grid-stats">
              <KpiCard label={t('changes.stat_total')} value={summary.total ?? 0} onClick={() => setFiltro([])} icon={<ArrowLeftRight />} />
              <KpiCard label={t('changes.stat_pending')} value={summary.pending ?? 0} warning={(summary.pending ?? 0) > 0} onClick={() => filtrar(['submitted', 'under_review'])} icon={<Hourglass />} />
              <KpiCard label={t('changes.stat_approved')} value={summary.approved ?? 0} onClick={() => filtrar(['approved'])} icon={<Check />} />
              <KpiCard label={t('changes.extra_cost')} value={fmtCurrency(summary.total_cost_impact, monedaEmpresa)} danger={Number(summary.total_cost_impact ?? 0) > 0} icon={<Coins />} />
              <KpiCard label={t('changes.extra_days')} value={t('changes.plus_days', { n: summary.total_schedule_impact ?? 0 })} danger={Number(summary.total_schedule_impact ?? 0) > 0} icon={<CalendarClock />} />
            </div>
          )}

          {!selectedProject ? (
            <EmptyState icon={<FolderOpen />} title={t('changes.selecciona_un_proyecto')} description={t('changes.select_project_desc')} />
          ) : isLoading ? <Spinner /> : crs.length === 0 && filtro.length > 0 ? (
            <EmptyState icon={<ArrowLeftRight />} title={t('changes.nada_con_filtro')} action={<Button variant="secondary" onClick={() => setFiltro([])}>{t('changes.ver_todas')}</Button>} />
          ) : crs.length === 0 ? (
            <EmptyState icon={<ArrowLeftRight />} title={t('changes.no_changes')} description={t('changes.no_crs_desc')} action={newCrButton} />
          ) : (
            <div data-export-table="changes-list" className="u-stack-10">
              {crs.map((cr) => {
                const impact = impactoDe(cr.impact)
                const borde = alpha((STATUS_CFG[cr.status ?? '']?.color ?? 'var(--surface-4)'), '30')
                return (
                  <div key={cr.id} className="ds-card chg-cr" style={{ '--chg-border': borde } as CSSProperties}>
                    <div className="chg-cr__row">
                      <div className="u-flex1-min0">
                        <div className="chg-cr__head">
                          <span className="u-text2-mono-xs">{cr.code}</span>
                          <Pulsable className="u-md-700 ficha-enlace" onClick={() => abrirCambio(cr.id)}>{cr.title}</Pulsable>
                        </div>
                        <p className="chg-cr__desc">{cr.description}</p>
                        <div className="chg-facts chg-facts--wide">
                          <span className="chg-tone chg-fact" style={tone(impact.color)}><Zap size={14} aria-hidden="true" />{t(impact.labelKey)}</span>
                          {cr.cost_impact && <span className="u-danger chg-fact"><Coins size={14} aria-hidden="true" />+{fmtCurrency(cr.cost_impact, monedaEmpresa)}</span>}
                          {cr.schedule_impact_days && <span className="u-warning chg-fact"><CalendarClock size={14} aria-hidden="true" />{t('changes.plus_days', { n: cr.schedule_impact_days })}</span>}
                          {cr.requester_name && <span className="u-text2 chg-fact"><User size={14} aria-hidden="true" /><EnlaceAFicha tipo="persona" id={cr.requested_by} nombre={cr.requester_name} /></span>}
                        </div>
                        {cr.resolution_notes && <div className="chg-cr__notes chg-fact"><MessageSquare size={14} aria-hidden="true" />{cr.resolution_notes}</div>}
                      </div>
                      <div className="chg-cr__side">
                        <StatusBadge status={cr.status} />
                        <div className="u-row-6">{acciones(cr)}</div>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </>
      )}

      {tab === 'pending' && (
        allPending.length === 0 ? (
          <EmptyState icon={<Hourglass />} title={t('changes.sin_pendientes')} description={t('changes.no_pending_desc')} />
        ) : (
          <div data-export-table="changes-list" className="u-stack-10">
            {allPending.map((cr) => {
              const impact = impactoDe(cr.impact)
              return (
                <div key={cr.id} className="ds-card chg-cr chg-cr--pending">
                  <div className="chg-cr__row">
                    <div className="u-flex1-min0">
                      <div className="u-text2-xs-mb4"><EnlaceAFicha tipo="proyecto" id={cr.project_id} codigo={cr.project_code} nombre={cr.project_name} /> · {cr.code}</div>
                      <Pulsable className="chg-cr__title ficha-enlace" onClick={() => abrirCambio(cr.id)}>{cr.title}</Pulsable>
                      <div className="chg-facts chg-facts--wide">
                        <span className="chg-tone" style={tone(impact.color)}>{t(impact.labelKey)}</span>
                        {cr.cost_impact && <span className="u-danger">+{fmtCurrency(cr.cost_impact, monedaEmpresa)}</span>}
                        {cr.schedule_impact_days && <span className="u-warning">{t('changes.plus_days', { n: cr.schedule_impact_days })}</span>}
                      </div>
                    </div>
                    <Button size="sm" onClick={() => { setSelectedProject(cr.project_id); setReviewing(cr); setTab('project') }}>{t('changes.review')}</Button>
                  </div>
                </div>
              )
            })}
          </div>
        )
      )}

      {abierta && !editing && !reviewing && <FichaDeCambio id={abierta} onClose={cerrarCambio} acciones={acciones} />}
      {showCreate && selectedProject && <FormularioDeCambio projectId={selectedProject} onClose={() => setShowCreate(false)} />}
      {editing && <FormularioDeCambio cr={editing} projectId={editing.project_id} onClose={() => setEditing(null)} />}
      {reviewing && <ReviewCRModal cr={reviewing} projectId={reviewing.project_id || selectedProject} onClose={() => setReviewing(null)} />}
      </div>
    </PageShell>
  )
}
