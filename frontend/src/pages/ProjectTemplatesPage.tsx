/**
 * ProjectTemplatesPage — Manage and instantiate project templates.
 * Templates predefine phases, tasks, risks and deliverables for fast project creation.
 *
 * 16-11-2026: pasada de diseño. «Crear plantilla desde cero» pasa a la
 * cabecera (estaba en el cuerpo con «+ » en el texto); el vacío era propio
 * (emoji grande, título gris) y decía «Solicita al administrador» aunque hay
 * botón para crearla: ahora EmptyState con icono lucide y el mismo botón.
 * Modales y campos del kit (antes diálogos y campos grises propios), tipo de
 * proyecto como lista traducida (antes texto libre «consulting») y cliente
 * con el selector de clientes. Título = el del menú.
 */
import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { templatesApi } from '../services/api'
import { extractErr } from '../utils/helpers'
import type { PlantillaDeProyecto, ProyectoDesdePlantilla } from '../services/api/tipos-proyectos'
import { Button, Card, ClientSelect, EmptyState, Input, Modal, PieDeModal, IconButton, Cargando, Aviso } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useAppT } from '../i18n/AppLangContext'
import FichaDePlantilla from '../components/plantillas/FichaDePlantilla'
import FormularioDePlantilla from '../components/plantillas/FormularioDePlantilla'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Eye, LayoutTemplate, Plus, FolderPlus, X } from 'lucide-react'
import StatusBadge from '../components/ui/StatusBadge'
import DateInput from '../components/ui/DateInput'
import { SUCCESS_MESSAGE_LONG_MS } from '../constants/timings'
import './ProjectTemplatesPage.css'

type Tpl = PlantillaDeProyecto
type Traducir = ReturnType<typeof useAppT>


function TemplateCard({ tpl, onInstantiate, onAbrir, t }: { tpl: Tpl; onInstantiate: (tpl: Tpl) => void; onAbrir: (tpl: Tpl) => void; t: Traducir }) {
  const crea = useAuth().puede('proyectos.responsables')
  const phaseCount = tpl.phases?.length || 0
  const taskCount = (tpl.phases || []).reduce((acc, p) => acc + (p.tasks?.length || 0), 0)
  const riskCount = tpl.risk_count
  const deliverableCount = tpl.deliverable_count

  return (
    <Card className="ptpl-tarjeta">
      <div className="ptpl-tarjeta__cabecera">
        <div className="u-min0">
          <div className="ptpl-tarjeta__nombre">{tpl.name}</div>
          {tpl.description && <div className="ptpl-tarjeta__desc">{tpl.description}</div>}
        </div>
        <div className="u-wrap-8">
          {tpl.estimated_weeks && (
            <StatusBadge caps={false}>{`${tpl.estimated_weeks} ${t('project_templates.weeks_abbr')}`}</StatusBadge>
          )}
          {tpl.estimated_hours && (
            <StatusBadge caps={false}>{`${tpl.estimated_hours} h`}</StatusBadge>
          )}
        </div>
      </div>

      {/* Stats row */}
      <div className="u-wrap-8">
        {phaseCount > 0 && <StatusBadge kind="accent" caps={false}>{`${phaseCount} ${t('projects.phases').toLowerCase()}`}</StatusBadge>}
        {taskCount > 0 && <StatusBadge kind="success" caps={false}>{`${taskCount} ${t('tasks.title').toLowerCase()}`}</StatusBadge>}
        {riskCount > 0 && <StatusBadge kind="warning" caps={false}>{`${riskCount} ${t('risks.title').toLowerCase()}`}</StatusBadge>}
        {deliverableCount > 0 && <StatusBadge kind="accent" caps={false}>{`${deliverableCount} ${t('project_templates.deliverables').toLowerCase()}`}</StatusBadge>}
        {(tpl.dependency_count ?? 0) > 0 && <StatusBadge kind="neutral" caps={false}>{t('planificador.plantilla_dependencias', { n: tpl.dependency_count ?? 0 })}</StatusBadge>}
        {(tpl.role_count ?? 0) > 0 && <StatusBadge kind="neutral" caps={false}>{t('planificador.plantilla_roles', { n: tpl.role_count ?? 0 })}</StatusBadge>}
        {(tpl.document_count ?? 0) > 0 && <StatusBadge kind="neutral" caps={false}>{t('planificador.plantilla_documentos', { n: tpl.document_count ?? 0 })}</StatusBadge>}
      </div>

      <div className="u-wrap-8">
        <Button size="sm" variant="secondary" icon={<Eye />} onClick={() => onAbrir(tpl)}>
          {t('project_templates.view_detail')}
        </Button>
        <Button size="sm" icon={<FolderPlus />} disabled={!crea} title={crea ? undefined : t('plantillas_ui.solo_responsables')} onClick={() => onInstantiate(tpl)}>
          {t('project_templates.create_from_template')}
        </Button>
      </div>
    </Card>
  )
}

// ── Modal: instantiate template ───────────────────────────────────────────────

function InstantiateModal({ tpl, onClose, onDone, t }: { tpl: Tpl; onClose: () => void; onDone: (data: ProyectoDesdePlantilla) => void; t: Traducir }) {
  const [projectName, setProjectName] = useState(tpl?.name || '')
  const [clientId, setClientId] = useState('')
  const [clientName, setClientName] = useState('')
  const [startDate, setStartDate] = useState('')
  const [error, setError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => templatesApi.instantiate(tpl.id, data),
    onSuccess: (res) => {
      onDone(res.data)
    },
    onError: (err: unknown) => setError(extractErr(err, t('project_templates.creation_error'))),
  })

  const submit = () => {
    if (!projectName.trim()) { setError(t('project_templates.project_name_required')); return }
    mutation.mutate({
      // `instantiate_template` lee `name`; con `project_name` (auditoría 2026-11) el nombre
      // escrito se perdía y el proyecto se llamaba como la plantilla y la fecha.
      name: projectName.trim(),
      client_name: clientName.trim() || undefined,
      start_date: startDate || undefined,
    })
  }

  return (
    <Modal open onClose={onClose} title={`${t('project_templates.create_project_from')} «${tpl?.name}»`}>
      <div className="u-stack-14">
        <Input label={t('project_templates.project_name_label')} value={projectName}
          onChange={e => setProjectName(e.target.value)} placeholder={t('project_templates.project_name_placeholder')} />
        <ClientSelect label={t('project_templates.client_label')} id="ptpl-cliente" value={clientId} placeholder={t('project_templates.client_placeholder')}
            onChange={(id, client) => { setClientId(id); setClientName(client?.name ?? '') }} />
        <DateInput label={t('project_templates.start_date_label')} id="ptpl-inicio" value={startDate} onChange={e => setStartDate(e.target.value)} />

        {error && <Aviso tono="peligro">{error}</Aviso>}

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('project_templates.cancel')}</Button>
          <Button icon={<FolderPlus />} onClick={submit} loading={mutation.isPending}>
            {mutation.isPending ? t('project_templates.creating') : t('project_templates.create_project')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function ProjectTemplatesPage() {
  const t = useAppT()
  const queryClient = useQueryClient()
  const [selectedTpl, setSelectedTpl] = useState<Tpl | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const crea = useAuth().puede('proyectos.responsables')
  const [abierta, setAbierta] = useState<Tpl | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const { data: templates = [], isLoading } = useQuery({
    queryKey: ['project-templates'],
    queryFn: () => templatesApi.list().then(r => r.data),
  })

  const handleInstantiateSuccess = (result: ProyectoDesdePlantilla) => {
    setSelectedTpl(null)
    setSuccessMsg(
      t('project_templates.created_ok')
        .replace('{project_name}', result.project_name)
        .replace('{project_code}', result.project_code)
    )
    queryClient.invalidateQueries({ queryKey: ['projects'] })
    setTimeout(() => setSuccessMsg(null), SUCCESS_MESSAGE_LONG_MS)
  }

  return (
    <PageShell>
      <PageHeader
        icon={<LayoutTemplate />}
        title={t('nav.project_templates')}
        subtitle={t('project_templates.subtitle')}
        showListExport={templates.length > 0}
        exportTargetSelector='[data-export-table="project-templates-list"]'
        exportFilePrefix='project_templates'
        actions={crea ? (
          <Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('plantillas_ui.crear_desde_cero')}</Button>
        ) : undefined}
      />

      <div className="u-stack-16">
      {/* Success banner */}
      {successMsg && (
        <Aviso tono="exito" accion={<IconButton variante="caja" ariaLabel={t('common.close')} onClick={() => setSuccessMsg(null)}><X aria-hidden /></IconButton>}>
          {successMsg}
        </Aviso>
      )}

      {isLoading ? (
        <Cargando />
      ) : templates.length === 0 ? (
        <EmptyState icon={<LayoutTemplate />} title={t('project_templates.empty_title')}
          description={t('project_templates.empty_subtitle')}
          ctaLabel={crea ? t('plantillas_ui.crear_desde_cero') : undefined} onCta={crea ? () => setShowCreate(true) : undefined} />
      ) : (
        <div data-export-table="project-templates-list" className="u-stack-16">
          {templates.map(tpl => (
            <TemplateCard
              key={tpl.id}
              tpl={tpl}
              onInstantiate={setSelectedTpl}
              onAbrir={setAbierta}
              t={t}
            />
          ))}
        </div>
      )}
      </div>

      {selectedTpl && (
        <InstantiateModal
          tpl={selectedTpl}
          onClose={() => setSelectedTpl(null)}
          onDone={handleInstantiateSuccess}
          t={t}
        />
      )}
      {showCreate && <FormularioDePlantilla onClose={() => setShowCreate(false)} />}
      {abierta && <FichaDePlantilla plantilla={abierta} onClose={() => setAbierta(null)} onUsar={() => setSelectedTpl(abierta)} />}
    </PageShell>
  )
}
