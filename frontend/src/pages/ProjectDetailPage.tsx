import { lazy, Suspense, useState } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { useParams, useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { projectsApi, plantillasApi, type ProjectDetail } from '../services/api'
import { Spinner, LoadBar as LoadBarRaw, EmptyState as EstadoVacio, Tabs, Button, EnlaceBoton, Cargando } from '../components/ui'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import SelectorDeClasificacion from '../components/clasificacion/SelectorDeClasificacion'
import type { MarcaDeClasificacionDatos } from '../components/ui'
import { PaginaIncrustada, EN_PESTANA } from '../components/layout/incrustacion'
import { extractErr, fmtDate, fmtCurrency, fmtHours } from '../utils/helpers'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'
// 16-11-2026 (pasada de diseño): vacíos de miembros/riesgos y «proyecto no
// encontrado» con EmptyState e icono lucide (antes emojis); enlace de IA sin emoji.
import { FolderOpen, Users, CheckSquare, AlertTriangle, BarChart2, Edit2, Sparkles, FileText, Lightbulb, Laptop, RefreshCw, Wallet, Gauge, Flag, Shield, ClipboardCheck, Brain, Copy, ShieldCheck, SearchX } from 'lucide-react'

import { DocumentosDeFicha } from '../components/documentos/ExploradorDeDocumentos'
import LeccionesDelProyecto from '../components/lecciones/LeccionesDeOrigen'
import RecursosTecnicosDelProyecto from '../components/alm/RecursosTecnicosDelProyecto'
import SmartScheduleModal from '../components/SmartScheduleModal'
import { useAppT } from '../i18n/AppLangContext'
import { etiquetaCodigo } from '../i18n/etiquetaCodigo'
import { alpha } from '../constants/theme'
import { useTono } from '../hooks/useOrgSettings'
import { colorDeTono } from '../utils/umbrales'
import { STALE_SHORT_MS } from '../constants/timings'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import RiesgosDeProyecto from '../components/riesgos/RiesgosDeProyecto'
import FasesDeProyecto from './proyectos/FasesDeProyecto'
import MiembrosDeProyecto from './proyectos/MiembrosDeProyecto'
import { ProjectFormModal } from './proyectos/FormularioDeProyecto'
import { usePuedeEditarProyecto } from './proyectos/permisos'
import './ProjectDetailPage.css'

// LoadBar's inferred props are all-required; expose a loose signature for callers.
const LoadBar = LoadBarRaw as (props: { value: number; max?: number; height?: number; label?: string; color?: string }) => JSX.Element

// ── Loose project / task / member / risk shapes (API slices are narrowly typed) ──
/** `ProjectOut` (app/schemas/projects.py), tal como lo tipa el slice de proyectos. */
type Project = ProjectDetail & { marca_clasificacion?: MarcaDeClasificacionDatos | null }
const STATUS_COLOR_MAP: Record<string, string> = {
  planning:  'var(--text-2)',
  active:    'var(--accent)',
  on_hold:   'var(--warning)',
  paused:    'var(--warning)',
  completed: 'var(--success)',
  closed:    'var(--success)',
  cancelled: 'var(--text-3)',
  archived:  'var(--text-4)',
}

const RISK_COLOR: Record<string, string> = { low: 'var(--success)', medium: 'var(--warning)', high: 'var(--danger)', critical: 'var(--danger)' }

// 19-11-2026: etiquetas y colores de estado de proyecto en UN sitio (antes, dos copias en esta página).
function cfgDeEstadoDeProyecto(t: (k: string) => string) {
  return {
    planning:  { color: STATUS_COLOR_MAP.planning,  label: t('project_detail.status_planning') },
    active:    { color: STATUS_COLOR_MAP.active,    label: t('project_detail.status_active') },
    on_hold:   { color: STATUS_COLOR_MAP.on_hold,   label: t('project_detail.status_on_hold') },
    paused:    { color: STATUS_COLOR_MAP.paused,    label: t('project_detail.status_paused') },
    completed: { color: STATUS_COLOR_MAP.completed, label: t('project_detail.status_completed') },
    closed:    { color: STATUS_COLOR_MAP.closed,    label: t('project_detail.status_closed') },
    cancelled: { color: STATUS_COLOR_MAP.cancelled, label: t('project_detail.status_cancelled') },
    archived:  { color: STATUS_COLOR_MAP.archived,  label: t('project_detail.status_archived') },
  }
}

function MetaItem({ label, value }: { label: string; value?: ReactNode }) {
  if (!value) return null
  return (
    <div>
      <div className="pd-text-muted-2xs-strong">{label}</div>
      <div className="pd-text-base">{value}</div>
    </div>
  )
}

function OverviewTab({ project }: { project: Project }) {
  const t = useAppT()
  // El presupuesto se da en la moneda de la empresa (el formulario la pide con su símbolo).
  const monedaEmpresa = useFormatoMoneda().moneda
  const tono = useTono()
  const budgetPct = project.budget_used_pct ?? 0
  // 19-11-2026: umbrales de la empresa (useUmbrales), no cortes propios.
  const budgetColor = colorDeTono(tono('presupuesto', budgetPct))

  return (
    <div className="u-stack-20">
      {/* Progress */}
      <div className="ds-card pd-card">
        <div className="pd-row">
          <span className="pd-text">{t('project_detail.project_progress')}</span>
          <span className="pd-text-accent-strong-mono">{(project.progress_pct ?? 0).toFixed(0)}%</span>
        </div>
        <LoadBar value={project.progress_pct ?? 0} />
      </div>

      {/* Metadata grid */}
      <div className="ds-card pd-grid">
        <MetaItem label={t('project_detail.meta_type')} value={etiquetaCodigo(t, 'tipo_proyecto', project.project_type)} />
        <MetaItem label={t('project_detail.meta_pm')} value={project.pm_name && <EnlaceAFicha tipo="persona" id={project.pm_id} nombre={project.pm_name} />} />
        <MetaItem label={t('project_detail.meta_client')} value={project.client_name && <EnlaceAFicha tipo="cliente" id={project.client_id} nombre={project.client_name} />} />
        <MetaItem label={t('project_detail.meta_department')} value={project.department} />
        <MetaItem label={t('project_detail.meta_start')} value={project.start_date ? fmtDate(project.start_date) : null} />
        <MetaItem label={t('project_detail.meta_end_planned')} value={project.end_date_planned ? fmtDate(project.end_date_planned) : null} />
        {project.budget_amount && (
          <MetaItem label={t('project_detail.meta_budget')} value={fmtCurrency(project.budget_amount, monedaEmpresa)} />
        )}
        <MetaItem label={t('proyectos_ui.fecha_fin_real')} value={project.end_date_real ? fmtDate(project.end_date_real) : null} />
        <MetaItem label={t('proyectos_ui.horas_presupuestadas')} value={project.budget_hours ? fmtHours(project.budget_hours) : null} />
        <MetaItem label={t('proyectos_ui.etiquetas')} value={project.tags} />
        <MetaItem label={t('project_detail.meta_team')} value={project.team_size ? `${project.team_size} ${t('project_detail.people')}` : null} />
      </div>

      {/* Budget bar */}
      {project.budget_amount && (
        <div className="ds-card pd-card">
          <div className="pd-row">
            <span className="pd-text">{t('project_detail.budget_execution')}</span>
            <span className="pd-text-strong-mono pd-text-3" style={{ '--pd-text-3-color': budgetColor } as CSSProperties}>{budgetPct.toFixed(0)}%</span>
          </div>
          <LoadBar value={Math.min(budgetPct, 100)} color={budgetColor} />
          <div className="pd-text-muted-xs">
            {t('project_detail.total')}: {fmtCurrency(project.budget_amount, monedaEmpresa)}
          </div>
        </div>
      )}

      {/* Description */}
      {project.description && (
        <div className="ds-card pd-card">
          <div className="pd-text-muted-xs-strong">{t('project_detail.description')}</div>
          <p className="pd-text-base-2">{project.description}</p>
        </div>
      )}

      <section className="ds-card pd-card">
        <div className="pd-text-muted-xs-strong">{t('proyectos_ui.tab_fases')}</div>
        <FasesDeProyecto projectId={project.id} fases={project.phases ?? []} />
      </section>

      {/* Quick links */}
      <div className="u-wrap-10">
        {[
          { label: t('project_detail.view_gantt'), to: `/gantt?project=${project.id}`, icon: BarChart2 },
          { label: t('project_detail.view_full_tasks'), to: `/tasks?project_id=${project.id}`, icon: CheckSquare },
        ].map(({ label, to, icon: Icon }) => (
          <EnlaceBoton key={to} to={to} icon={<Icon />}>{label}</EnlaceBoton>
        ))}
      </div>
    </div>
  )
}

// Rev. 173: la pestaña Tareas son las vistas de trabajo (components/planificador/VistasDeTrabajo).

/** Una pestaña de la ficha. `render` pinta su contenido con el id del proyecto;
 *  sin él, la pestaña la pinta el bloque de contenido de siempre. */
interface PestanaDeFicha {
  id: string
  label: string
  icon: typeof FolderOpen
  visible?: boolean
  render?: (projectId: string) => JSX.Element
}

// Las pantallas globales que la ficha reutiliza, cargadas solo al abrir su pestaña.
const GanttPage = lazy(() => import('./GanttPage'))
const SprintsPage = lazy(() => import('./SprintsPage'))
const RACIPage = lazy(() => import('./RACIPage'))
const UATPage = lazy(() => import('./UATPage'))
const MilestoneBillingPage = lazy(() => import('./MilestoneBillingPage'))
const FinanzasDelProyecto = lazy(() => import('../components/planificador/FinanzasDelProyecto'))
const PanelValorGanado = lazy(() => import('../components/planificador/PanelValorGanado'))
const PanelIaDelProyecto = lazy(() => import('../components/planificador/PanelIaDelProyecto'))
const VistasDeTrabajo = lazy(() => import('../components/planificador/VistasDeTrabajo'))
// Migración 206 (docs/PIR.md): PIR de la puesta en marcha y del cierre del proyecto.
const SeccionPir = lazy(() => import('../components/pir/SeccionPir'))

export default function ProjectDetailPage() {
  const t = useAppT()
  const { puede } = useAuth()
  // Rev. 173: la ficha es el hub del proyecto. Cada pestaña es una entrada de
  // esta lista (id, etiqueta, icono, roles y qué pinta): añadir una pestaña es
  // añadir una entrada, sin tocar la barra ni el contenido. Las que vienen de
  // pantallas globales (Gantt, sprints, RACI, UAT, hitos) son esas mismas
  // pantallas con el proyecto fijo, no copias.
  const gestiona = puede('proyectos.gestionar')
  const TABS: PestanaDeFicha[] = [
    { id: 'overview',  label: t('project_detail.tab_overview'), icon: FolderOpen },
    { id: 'tasks',     label: t('project_detail.tab_tasks'),    icon: CheckSquare },
    { id: 'gantt',     label: t('planificador.tab_gantt'),      icon: BarChart2, render: (pid: string) => <GanttPage projectId={pid} /> },
    { id: 'sprints',   label: t('planificador.tab_sprints'),    icon: RefreshCw, render: (pid: string) => <SprintsPage projectId={pid} /> },
    { id: 'finance',   label: t('planificador.tab_finanzas'),   icon: Wallet, visible: gestiona, render: (pid: string) => <FinanzasDelProyecto projectId={pid} /> },
    { id: 'evm',       label: t('planificador.tab_evm'),        icon: Gauge, visible: gestiona, render: (pid: string) => <PanelValorGanado projectId={pid} /> },
    { id: 'milestones', label: t('planificador.tab_hitos'),     icon: Flag, visible: gestiona, render: (pid: string) => <MilestoneBillingPage projectId={pid} /> },
    { id: 'team',      label: t('project_detail.tab_team'),     icon: Users },
    { id: 'risks',     label: t('project_detail.tab_risks'),    icon: AlertTriangle },
    { id: 'raci',      label: t('planificador.tab_raci'),       icon: Shield, render: (pid: string) => <RACIPage projectId={pid} /> },
    { id: 'uat',       label: t('planificador.tab_uat'),        icon: ClipboardCheck, render: (pid: string) => <UATPage projectId={pid} /> },
    { id: 'ai',        label: t('planificador.tab_ia'),         icon: Brain, render: (pid: string) => <PanelIaDelProyecto projectId={pid} /> },
    { id: 'documents', label: t('project_detail.tab_documents'), icon: FileText, visible: puede('documentos.ver') },  // PENDIENTE 23
    { id: 'lessons',   label: t('project_detail.tab_lessons'), icon: Lightbulb },
    { id: 'pir',       label: t('pir.tab_proyecto'),            icon: ShieldCheck, render: (pid: string) => <SeccionPir origen="project" origenId={pid} /> },
    { id: 'tech',      label: t('project_detail.tab_tech_resources'), icon: Laptop },
  ].filter(p => p.visible !== false)
  const STATUS_CFG: Record<string, { color: string; label: string }> = cfgDeEstadoDeProyecto(t)
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const toast = useToast()
  const qc = useQueryClient()
  // La pestaña va en la dirección: se puede enlazar y recargar.
  const [params, setParams] = useSearchParams()
  const pedida = params.get('tab')
  const tab = TABS.some(p => p.id === pedida) ? pedida! : 'overview'
  const setTab = (p: string) => setParams({ tab: p }, { replace: true })
  const puedeEditar = usePuedeEditarProyecto()
  const [editing, setEditing] = useState(false)
  const [smartScheduleOpen, setSmartScheduleOpen] = useState(false)

  const { data: project, isLoading } = useQuery<Project>({
    queryKey: ['project', id],
    queryFn: () => projectsApi.get(id!).then(r => r.data),
    staleTime: STALE_SHORT_MS,
  })

  const { mutate: guardarComoPlantilla, isPending: guardandoPlantilla } = useMutation({
    mutationFn: () => plantillasApi.desdeProyecto(id!, {}),
    onSuccess: r => toast.success(t('planificador.plantilla_creada', { nombre: r.name, n: r.tasks_exported })),
    onError: (e: unknown) => toast.error(extractErr(e, t('project_detail.save_error'))),
  })

  if (isLoading) return (
    <Cargando />
  )

  if (!project) return (
    <EstadoVacio icon={<SearchX size={28} />} title={t('project_detail.project_not_found')} />
  )

  const statusCfg = STATUS_CFG[project.status || ''] || STATUS_CFG.planning
  const riskColor = RISK_COLOR[project.risk_level || ''] || 'var(--text-3)'

  return (
    // 24-11-2026 (paso 1 de estabilidad de diseño): PageShell + PageHeader + Tabs del kit como el
    // resto (antes cabecera, h1 y barra de pestañas a mano). Las pestañas que son pantallas
    // globales (Gantt, Sprints, Hitos, RACI, UAT) van en PaginaIncrustada: solo su barra de acciones.
    <PageShell>
      <PageHeader
        icon={<FolderOpen />}
        breadcrumb={[
          { label: t('project_detail.back_projects'), onClick: () => navigate('/projects') },
          ...(project.code ? [{ label: project.code }] : []),
        ]}
        title={project.name}
        showListExport={false}
        meta={[
          { value: (
            <span className="pd-box-5" style={{ '--pd-box-5-border': `1px solid ${alpha(statusCfg.color, '40')}`, '--pd-box-5-background': alpha(statusCfg.color, '18'), '--pd-box-5-color': statusCfg.color } as CSSProperties}>
              {statusCfg.label}
            </span>
          ) },
          ...(project.risk_level ? [{ value: (
            <span className="pd-box-6" style={{ '--pd-box-6-border': `1px solid ${alpha(riskColor, '35')}`, '--pd-box-6-background': alpha(riskColor, '15'), '--pd-box-6-color': riskColor } as CSSProperties}>
              {t('project_detail.risk_label')} {t(`project_detail.nivel_riesgo_${project.risk_level}`)}
            </span>
          ) }] : []),
          // PENDIENTE 54: marca de clasificación (y selector para quien asigna niveles).
          { value: <SelectorDeClasificacion tipo="proyecto" codigo={project.code} marca={project.marca_clasificacion}
            onCambio={() => qc.invalidateQueries({ queryKey: ['project', id] })} /> },
          ...(project.pm_name ? [{ value: <>{t('project_detail.pm_label')}: <EnlaceAFicha tipo="persona" id={project.pm_id} nombre={project.pm_name} /></> }] : []),
          ...(project.client_name ? [{ value: <EnlaceAFicha tipo="cliente" id={project.client_id} nombre={project.client_name} /> }] : []),
        ]}
        actions={<>
          {puedeEditar(project) && (
            <Button variant="secondary" icon={<Edit2 />} onClick={() => setEditing(true)}>{t('project_detail.edit_button')}</Button>
          )}
          {/* Paso 4 (24-11-2026): botones y enlaces del kit (antes pd-btn-* y pd-enlace-cabecera). */}
          <EnlaceBoton to={`/tasks?project_id=${project.id}`} icon={<CheckSquare />}>{t('project_detail.tab_tasks')}</EnlaceBoton>
          <EnlaceBoton to={`/gantt?project=${project.id}`} icon={<BarChart2 />}>Gantt</EnlaceBoton>
          {/* H22: shortcut a /contracts-ai con project_id pre-rellenado */}
          <EnlaceBoton to={`/contracts-ai?project_id=${project.id}`} icon={<Brain />}>{t('project_detail.analyze_contract_ai')}</EnlaceBoton>
          {/* Rev. 173: plantilla desde el proyecto (fases, tareas, dependencias, roles, documentos) */}
          {gestiona && (
            <Button variant="secondary" icon={<Copy />} loading={guardandoPlantilla}
              onClick={() => guardarComoPlantilla()} title={t('planificador.guardar_como_plantilla_ayuda')}>
              {t('planificador.guardar_como_plantilla')}
            </Button>
          )}
          {/* I27: Auto-planificar tareas del proyecto */}
          <Button variant="secondary" icon={<Sparkles />}
            onClick={() => setSmartScheduleOpen(true)}
            title={t('project_detail.auto_schedule_tooltip')}
          >
            {t('project_detail.auto_schedule')}
          </Button>
        </>}
      />

      <Tabs ariaLabel={project.name} active={tab} onChange={setTab}
        items={TABS.map(({ id: tid, label, icon: Icon }) => ({ id: tid, label, icon: <Icon size={14} aria-hidden /> }))} />

      {/* Content */}
      <PaginaIncrustada.Provider value={EN_PESTANA}>
        {tab === 'overview'  ? <OverviewTab project={project} />
          : tab === 'tasks' && id ? <Suspense fallback={<Spinner />}><VistasDeTrabajo projectId={id} /></Suspense>
          : tab === 'team' && id ? <MiembrosDeProyecto projectId={id} />
          : tab === 'risks' && id ? <RiesgosDeProyecto projectId={id} />
          : tab === 'documents' && id ? <DocumentosDeFicha entidad="project" id={id} />
          : tab === 'lessons' && id ? <LeccionesDelProyecto id={id} cerrado={['completed', 'closed'].includes(String(project?.status))} />
          : tab === 'tech' && id ? <RecursosTecnicosDelProyecto projectId={id} />
          : (() => {
              const pestana = TABS.find(p => p.id === tab)
              return pestana?.render && id
                ? <Suspense fallback={<Spinner />}>{pestana.render(id)}</Suspense>
                : null
            })()
        }
      </PaginaIncrustada.Provider>
      {editing && <ProjectFormModal open project={project} onClose={() => setEditing(false)} />}
      <SmartScheduleModal
        open={smartScheduleOpen}
        onClose={() => setSmartScheduleOpen(false)}
        projectId={id}
        projectName={project?.name}
      />
    </PageShell>
  )
}
