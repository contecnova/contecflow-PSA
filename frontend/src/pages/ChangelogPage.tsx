/**
 * ChangelogPage — Release notes y changelog por proyecto
 * Genera automáticamente entradas desde tareas completadas o permite añadirlas manualmente.
 */
import { useState, useId, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { changelogApi } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import { EmptyState, Button, Modal, Tabs, IconButton, Select, useErroresDeCampo, Input, Textarea, SelectorDeContexto, Cargando, Pulsable, PieDeModal } from '../components/ui'
import { DatosDeFicha } from '../components/ui/FichaLateral'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Bug, Flag, Pencil, Plus, ScrollText, Sparkles, Trash2, TriangleAlert, Wand2, Zap, type LucideIcon } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtDate, fmtDateTime } from '../utils/helpers'
import { useAppT } from '../i18n/AppLangContext'
import { useFormValidation } from '../hooks/useFormValidation'
import { openConfirmGlobal } from '../context/ConfirmContext'
import DateInput from '../components/ui/DateInput'
import './ChangelogPage.css'

type EntryType = 'feature' | 'bugfix' | 'improvement' | 'milestone' | 'breaking'
type TFn = ReturnType<typeof useAppT>


interface AuthorInfo {
  id?: string
  full_name?: string
}

interface ChangelogEntry {
  id: string | number
  version_tag?: string
  entry_date?: string
  entry_type?: EntryType
  is_auto_generated?: boolean
  title?: string
  description?: string
  author?: AuthorInfo | null
  created_at?: string | null
}

interface ChangelogResponse {
  entries?: ChangelogEntry[]
}

interface GenerateResult {
  generated: number
  period_weeks?: number
  message?: string
}

interface ManualEntryPayload {
  version_tag?: string
  entry_date: string
  entry_type: EntryType
  title: string
  description?: string
}

interface GeneratePayload {
  weeks: number
  version_tag?: string
}

function getTypeMeta(t: TFn): Record<EntryType, { label: string; Icon: LucideIcon }> {
  return {
    feature:     { label: t('changelog.type_feature'),     Icon: Sparkles },
    bugfix:      { label: t('changelog.type_bugfix'),      Icon: Bug },
    improvement: { label: t('changelog.type_improvement'), Icon: Zap },
    milestone:   { label: t('changelog.type_milestone'),   Icon: Flag },
    breaking:    { label: t('changelog.type_breaking'),    Icon: TriangleAlert },
  }
}

const manualEntrySchema = (t: TFn) => z.object({
  version_tag: z.string().optional(),
  entry_date: z.string().min(1, t('changelog.err_date_required')),
  entry_type: z.enum(['feature', 'bugfix', 'improvement', 'milestone', 'breaking']),
  title: z.string().trim().min(1, t('changelog.err_title_required')),
  description: z.string().optional(),
})

const generateSchema = (t: TFn) => z.object({
  weeks: z.coerce.number().int(t('changelog.err_weeks_int')).min(1, t('changelog.err_weeks_min')).max(52, t('changelog.err_weeks_max')),
  version_tag: z.string().optional(),
})

function EntryCard({ entry, onAbrir, onEditar, onDelete }: {
  entry: ChangelogEntry; onAbrir: () => void; onEditar?: () => void; onDelete?: (id: string | number) => void
}) {
  const t = useAppT()
  const typeMeta = getTypeMeta(t)
  const tipo: EntryType = entry.entry_type && typeMeta[entry.entry_type] ? entry.entry_type : 'feature'
  const meta = typeMeta[tipo]
  return (
    <div className="ds-card ds-card--compacto chl-card">
      <div className={`chl-card-icon chl-type--${tipo}`} aria-hidden="true"><meta.Icon size={16} /></div>
      <div className="u-flex1-min0">
        <div className="chl-card-head">
          <div className="u-min0">
            <div className="chl-card-tags">
              {entry.version_tag && (
                <span className="chl-version">{entry.version_tag}</span>
              )}
              <span className={`chl-type-badge chl-type--${tipo}`}>{meta.label}</span>
              {entry.is_auto_generated && (
                <span className="chl-auto">{t('changelog.auto')}</span>
              )}
            </div>
            <Pulsable className="chl-card-title" onClick={onAbrir}>{entry.title}</Pulsable>
          </div>
          <div className="chl-card-side">
            <span className="u-text3-xs">{entry.entry_date ? fmtDate(entry.entry_date) : ''}</span>
            {onEditar && <IconButton variante="caja" onClick={onEditar} ariaLabel={t('changelog.edit_entry')}><Pencil /></IconButton>}
            {onDelete && <IconButton variante="caja" tono="peligro" onClick={() => onDelete(entry.id)}
              ariaLabel={t('changelog.delete_entry')}><Trash2 /></IconButton>}
          </div>
        </div>
        {entry.description && (
          <div className="chl-card-desc chl-card-desc--corta">{entry.description}</div>
        )}
        {entry.author && (
          <div className="chl-card-author">{t('changelog.by_author', {author: entry.author.full_name})}</div>
        )}
      </div>
    </div>
  )
}

/** La nota entera: texto completo, autor, cuándo se apuntó y, a quien puede, editar y borrar. */
function FichaDeEntrada({ entry, onClose, onEditar, onBorrar }: { entry: ChangelogEntry; onClose: () => void; onEditar?: () => void; onBorrar?: () => void }) {
  const t = useAppT()
  const typeMeta = getTypeMeta(t)
  const tipo: EntryType = entry.entry_type && typeMeta[entry.entry_type] ? entry.entry_type : 'feature'
  return (
    <Modal open title={entry.title ?? ''} subtitle={typeMeta[tipo].label} onClose={onClose}>
      <div className="u-stack-14">
        <DatosDeFicha datos={[
          { clave: 'version', etiqueta: t('changelog.version_tag'), valor: entry.version_tag || '—' },
          { clave: 'fecha', etiqueta: t('changelog.date'), valor: entry.entry_date ? fmtDate(entry.entry_date) : '—' },
          { clave: 'autor', etiqueta: t('changelog.autor'), valor: <EnlaceAFicha tipo="persona" id={entry.author?.id} nombre={entry.author?.full_name} /> },
          { clave: 'origen', etiqueta: t('changelog.origen'), valor: t(entry.is_auto_generated ? 'changelog.origen_auto' : 'changelog.origen_manual') },
          ...(entry.created_at ? [{ clave: 'alta', etiqueta: t('changelog.apuntada_el'), valor: fmtDateTime(entry.created_at) }] : []),
        ]} />
        <div className="chl-card-desc">{entry.description || t('changelog.sin_descripcion')}</div>
        {(onEditar || onBorrar) && (
          <PieDeModal>
            {onBorrar && <Button variant="ghost" icon={<Trash2 />} onClick={onBorrar}>{t('changelog.delete_entry')}</Button>}
            {onEditar && <Button icon={<Pencil />} onClick={onEditar}>{t('changelog.edit_entry')}</Button>}
          </PieDeModal>
        )}
      </div>
    </Modal>
  )
}

function ManualEntryModal({ projectId, entry, onClose, onSaved }: { projectId: string; entry?: ChangelogEntry; onClose: () => void; onSaved: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const typeMeta = getTypeMeta(t)
  const today = new Date().toISOString().split('T')[0]
  const [form, setForm] = useState<ManualEntryPayload>({
    version_tag: entry?.version_tag ?? '', entry_date: entry?.entry_date?.slice(0, 10) ?? today,
    entry_type: entry?.entry_type ?? 'feature', title: entry?.title ?? '', description: entry?.description ?? '',
  })
  const schema = useMemo(() => manualEntrySchema(t), [t])
  const validation = useFormValidation(schema)

  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate: save, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (data: ManualEntryPayload) => entry ? changelogApi.editar(projectId, entry.id, data) : changelogApi.crear(projectId, data),
    onSuccess: () => { validation.setErrors({}); onSaved(); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('changelog.err_save'))) },
  })

  const submit = () => {
    const result = validation.validateForm(form)
    if (!result.success || !result.data) return
    save(result.data as ManualEntryPayload)
  }

  return (
    <div className="u-stack-14">
      <div className="ui-rejilla-campos">
        <Input error={campos.de('version_tag') ?? validation.errors.version_tag} label={t('changelog.version_tag')} id={`${idCampo}-1`} value={form.version_tag} onChange={e => { setForm(f => ({ ...f, version_tag: e.target.value })); validation.clearFieldError('version_tag') }} aria-invalid={!!validation.errors.version_tag} placeholder={t('changelog.version_tag_ph')} />
        <DateInput error={campos.de('entry_date') ?? validation.errors.entry_date} label={t('changelog.date')} id={`${idCampo}-2`} value={form.entry_date} onChange={e => { setForm(f => ({ ...f, entry_date: e.target.value })); validation.clearFieldError('entry_date') }} aria-invalid={!!validation.errors.entry_date} />
        <Select error={campos.de('entry_type')} label={t('changelog.type')} placeholder={false} id={`${idCampo}-3`} value={form.entry_type} onChange={e => { setForm((f) => ({ ...f, entry_type: e.target.value as EntryType })); validation.clearFieldError('entry_type') }} aria-invalid={!!validation.errors.entry_type}>
          {Object.entries(typeMeta).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </Select>
      </div>
      <div>
        <Input label={t('changelog.title_label')} id={`${idCampo}-4`} value={form.title} onChange={e => { setForm(f => ({ ...f, title: e.target.value })); validation.clearFieldError('title') }} aria-invalid={!!validation.errors.title} placeholder={t('changelog.title_ph')} />{msg('title')}
        {validation.errors.title && <p className="u-field-error">{validation.errors.title}</p>}
      </div>
      <div>
        <Textarea label={t('changelog.description')} id={`${idCampo}-5`} value={form.description} onChange={e => { setForm(f => ({ ...f, description: e.target.value })); validation.clearFieldError('description') }} rows={3} aria-invalid={!!validation.errors.description} placeholder={t('changelog.description_ph')} />{msg('description')}
      </div>
      <div className="u-actions-10">
        <Button variant="secondary" onClick={onClose}>{t('changelog.cancel')}</Button>
        <Button onClick={submit} disabled={isPending}>{isPending ? t('changelog.saving') : t(entry ? 'changelog.guardar_cambios' : 'changelog.add_entry')}</Button>
      </div>
    </div>
  )
}

function GenerateModal({ projectId, onClose, onSaved }: { projectId: string; onClose: () => void; onSaved: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const [weeks, setWeeks] = useState(2)
  const [versionTag, setVersionTag] = useState('')
  const schema = useMemo(() => generateSchema(t), [t])
  const validation = useFormValidation(schema)

  const [genResult, setGenResult] = useState<GenerateResult | null>(null)

  const { mutate: generate, isPending } = useMutation({
    mutationFn: ({ weeks: validWeeks, version_tag }: GeneratePayload) => changelogApi.generar(projectId, { weeks: validWeeks, version_tag: version_tag || null }),
    onSuccess: (res) => { setGenResult(res.data as GenerateResult); onSaved() },
    onError: (e: unknown) => toast.error(extractErr(e, t('changelog.err_generate'))),
  })

  const submitGenerate = () => {
    const result = validation.validateForm({ weeks, version_tag: versionTag })
    if (!result.success || !result.data) return
    generate(result.data as GeneratePayload)
  }

  return (
    <div className="u-stack-14">
      <div className="chl-note chl-note--info">
        {t('changelog.generate_info')}
      </div>
      <div className="ui-rejilla-campos">
        <Input error={validation.errors.weeks} label={t('changelog.period_weeks')} id={`${idCampo}-1`} type="number" value={weeks} onChange={e => { setWeeks(Number(e.target.value)); validation.clearFieldError('weeks') }} min={1} max={52} />
        <Input label={t('changelog.version_tag_optional')} id={`${idCampo}-2`} value={versionTag} onChange={e => { setVersionTag(e.target.value); validation.clearFieldError('version_tag') }} aria-invalid={!!validation.errors.version_tag} placeholder={t('changelog.version_tag_ph')} />
      </div>
      {genResult && genResult.generated > 0 && (
        <div className="chl-note chl-note--ok" role="status">
          {t('changelog.generated_success', {count: genResult.generated, weeks: genResult.period_weeks})}
        </div>
      )}
      {genResult && genResult.generated === 0 && (
        <div className="chl-note chl-note--empty" role="status">
          {t('changelog.generated_empty', {message: genResult.message ?? ''})}
        </div>
      )}
      <div className="u-actions-10">
        <Button variant="secondary" onClick={onClose}>{genResult ? t('changelog.close') : t('changelog.cancel')}</Button>
        {!genResult && <Button onClick={submitGenerate} disabled={isPending}>{isPending ? t('changelog.generating') : t('changelog.generate')}</Button>}
      </div>
    </div>
  )
}

export default function ChangelogPage(): JSX.Element {
  const t = useAppT()
  const typeMeta = getTypeMeta(t)
  const toast = useToast()
  const qc = useQueryClient()
  const [selectedProject, setSelectedProject] = useState('')
  const [typeFilter, setTypeFilter] = useState<'all' | EntryType>('all')
  const [showManual, setShowManual] = useState(false)
  const [abierta, setAbierta] = useState<ChangelogEntry | null>(null)
  const [editada, setEditada] = useState<ChangelogEntry | null>(null)
  const [showGenerate, setShowGenerate] = useState(false)
  // 15-12-2026: lo que la API reserva no se ofrece (antes el botón salía para todos y acababa en 403).
  const gestiona = useAuth().puede('proyectos.responsables')

  // 23-11-2026 (04 A8): lista compartida de proyectos.
  const { data: projects = [] } = useListaDeProyectos()

  const { data: changelogRaw, isLoading } = useQuery({
    queryKey: ['changelog', selectedProject],
    queryFn: () => changelogApi.listar<ChangelogResponse>(String(selectedProject)).then(r => r.data),
    enabled: !!selectedProject,
  })
  const changelog = (changelogRaw ?? null) as ChangelogResponse | null

  const { mutate: deleteEntry } = useMutation({
    mutationFn: (id: string | number) => changelogApi.borrar(String(selectedProject), id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['changelog', selectedProject] }),
    onError: (e: unknown) => toast.error(extractErr(e, t('changelog.err_delete'))),
  })

  const pedirBorrado = (e: ChangelogEntry) => openConfirmGlobal({
    message: t('changelog.confirm_delete', { title: e.title ?? '' }), danger: true, onConfirm: () => { setAbierta(null); deleteEntry(e.id) },
  })
  const invalidate = () => qc.invalidateQueries({ queryKey: ['changelog', selectedProject] })
  const allEntries = changelog?.entries || []
  // El filtro por tipo es local: así los contadores de cada pestaña no se
  // vacían al elegir una (antes se filtraba en el servidor).
  const entries = typeFilter === 'all' ? allEntries : allEntries.filter(e => e.entry_type === typeFilter)
  const typeTabs = [
    { id: 'all', label: t('changelog.all'), count: allEntries.length },
    ...Object.entries(typeMeta)
      .map(([k, v]) => ({ id: k, label: v.label, icon: <v.Icon size={14} />, count: allEntries.filter(e => e.entry_type === k).length }))
      .filter(x => x.count > 0),
  ]
  const addButton = gestiona ? (
    <Button icon={<Plus />} onClick={() => setShowManual(true)} disabled={!selectedProject}>{t('changelog.add_entry')}</Button>
  ) : undefined

  return (
    <PageShell>
      <PageHeader
        title={t('nav.changelog')}
        subtitle={t('changelog.subtitle')}
        icon={<ScrollText />}
        showListExport={Boolean(selectedProject && entries.length)}
        exportTargetSelector='[data-export-table="changelog-list"]'
        exportFilePrefix='changelog'
        actions={gestiona ? <>
          <Button variant="secondary" icon={<Wand2 />} onClick={() => setShowGenerate(true)} disabled={!selectedProject}>{t('changelog.generate')}</Button>
          {addButton}
        </> : undefined}
      />

      <div className="ds-page">
        <SelectorDeContexto>
          <Select label={t('uikit.etiqueta_proyecto')} placeholder={false} value={selectedProject} onChange={e => { setSelectedProject(e.target.value); setTypeFilter('all') }}>
            <option value="">{t('changelog.select_project')}</option>
            {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
          </Select>
        </SelectorDeContexto>

        {selectedProject && allEntries.length > 0 && (
          <Tabs items={typeTabs} active={typeFilter} onChange={id => setTypeFilter(id as 'all' | EntryType)} ariaLabel={t('changelog.filter_aria')} />
        )}

        {!selectedProject ? (
          <EmptyState icon={<ScrollText />} title={t('changelog.no_project_title')} description={t('changelog.no_project_desc')} />
        ) : isLoading ? (
          <Cargando texto={t('changelog.loading')} />
        ) : entries.length === 0 ? (
          <EmptyState icon={<ScrollText />} title={t('changelog.empty_title')}
            description={t('changelog.empty_desc')}
            action={addButton}
          />
        ) : (
          <div data-export-table="changelog-list" className="u-stack-10">
            {entries.map(e => <EntryCard key={e.id} entry={e} onAbrir={() => setAbierta(e)} onEditar={gestiona ? () => setEditada(e) : undefined}
              onDelete={gestiona ? () => pedirBorrado(e) : undefined} />)}
          </div>
        )}
      </div>

      {showManual && (
        <Modal open title={t('changelog.add_entry')} onClose={() => setShowManual(false)}>
          <ManualEntryModal projectId={selectedProject} onClose={() => setShowManual(false)} onSaved={invalidate} />
        </Modal>
      )}

      {abierta && (
        <FichaDeEntrada entry={abierta} onClose={() => setAbierta(null)} onBorrar={gestiona ? () => pedirBorrado(abierta) : undefined}
          onEditar={gestiona ? () => { setEditada(abierta); setAbierta(null) } : undefined} />
      )}

      {editada && (
        <Modal open title={t('changelog.edit_entry')} onClose={() => setEditada(null)}>
          <ManualEntryModal projectId={selectedProject} entry={editada} onClose={() => setEditada(null)} onSaved={invalidate} />
        </Modal>
      )}

      {showGenerate && (
        <Modal open title={t('changelog.generate')} onClose={() => setShowGenerate(false)} size="sm">
          <GenerateModal projectId={selectedProject} onClose={() => setShowGenerate(false)} onSaved={invalidate} />
        </Modal>
      )}
    </PageShell>
  )
}
