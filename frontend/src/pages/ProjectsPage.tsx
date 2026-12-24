import { useState, useMemo } from 'react'
import type { CSSProperties } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { projectsApi, tasksApi } from '../services/api'
import type { ProjectStatus, ProjectType } from '../services/api'
import useListaPaginada, { aPagina } from '../hooks/useListaPaginada'
import { useListaDeProyectos } from '../hooks/useListas'
import { DEFAULT_PAGE_SIZE } from '../constants/pagination'
import { Buscador, Badge, Button, EmptyState, useOrdenDeServidor, SortableTH, CabeceraSinOrden, CargarMas, VirtualList, Pulsable, Select, SelectorDeContexto, FiltroArchivado, valorDeArchivo, ARCHIVO_POR_DEFECTO } from '../components/ui'
import { SkeletonProjects } from '../components/ui/Skeletons'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { FolderOpen, Plus, LayoutGrid, List, Calendar, FileStack, GanttChartSquare } from 'lucide-react'
import GanttChart from '../components/GanttChart'
import { extractErr, fmtFijo } from '../utils/helpers'
import { EtiquetaDeCatalogo, OpcionesDeCatalogo } from '../components/catalogos/Catalogo'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import BotonImportar from '../components/importar/BotonImportar'
import { useColVisibility } from '../components/ui/ColVisibility'
import { useAppT } from '../i18n/AppLangContext'
import { useTono } from '../hooks/useOrgSettings'
import { ETIQUETA_DE_RIESGO, PROJ_COLS, PROJECT_STATUSES, estaTerminado } from './proyectos/compartido'
import type { ProjectSummary, ProjectDetail } from './proyectos/compartido'
import { EstadoEditable, ProjectCard } from './proyectos/TarjetaDeProyecto'
import { ProjectFormModal } from './proyectos/FormularioDeProyecto'
import { ProjectDetailModal } from './proyectos/DetalleDeProyecto'
import { TemplatesTab } from './proyectos/PlantillasDeProyecto'
import { GanttWithDeps } from './proyectos/GanttConDependencias'
import './ProjectsPage.css'

/** Alto de una fila de la lista (nombre y código en dos líneas) y alto máximo de la lista virtualizada. */
const ALTO_DE_FILA = 80   // dos líneas de nombre, el código y sus márgenes (PENDIENTE 166)
const ALTO_DE_LISTA = 600

// Troceada el 23-11-2026 (sin cambio de comportamiento): tipos y constantes en
// `proyectos/compartido.tsx`; tarjeta, formulario, ficha, plantillas y Gantt en `proyectos/`.
export default function ProjectsPage() {
  const traducir = useAppT()
  const tono = useTono()
  const t = useAppT()
  const { puede } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const search = searchParams.get('search') || ''
  const statusFilter = searchParams.get('status') || ''
  const typeFilter = searchParams.get('type') || ''
  // PENDIENTE 79: lo terminado hace más de N años sale de la lista salvo que se pida (`FiltroArchivado` del kit).
  const archivo = valorDeArchivo(searchParams.get('archivo'))
  const view = searchParams.get('view') || 'grid'
  const setParam = (k: string, v: string) => setSearchParams((p: URLSearchParams) => { const n = new URLSearchParams(p); v ? n.set(k, v) : n.delete(k); return n }, { replace: true })
  const setSearch = (v: string) => setParam('search', v)
  const setStatusFilter = (v: string) => setParam('status', v)
  const setTypeFilter = (v: string) => setParam('type', v)
  const setArchivo = (v: string) => setParam('archivo', v === ARCHIVO_POR_DEFECTO ? '' : v)
  const setView = (v: string) => setParam('view', v)
  const [crear, abrirAlta, cerrarAlta] = useFichaEnUrl('create')   // `/projects?create=1` (menú «Crear»)
  const [editTarget, setEditTarget] = useState<ProjectSummary | null>(null)
  const [selected, setSelected] = useState<ProjectSummary | null>(null)
  const [ganttMode, setGanttMode] = useState('portfolio')  // portfolio | project
  const projCols = useMemo(() => PROJ_COLS.map(c => ({ ...c, label: traducir(c.label) })), [traducir])
  const { visibleCols, colTemplate, ColToggle, visible: visCols } = useColVisibility(projCols, 'projects')

  // PENDIENTE 138 (22-12-2026): filtros, cifra pulsada, orden y búsqueda en el servidor, página a página (antes se
  // pedían todas las páginas y se filtraba, ordenaba y contaba en el navegador).
  const cifra = searchParams.get('cifra')
  const filtros = {
    search: search || undefined,
    // `statusFilter` y `typeFilter` salen de selects: texto que el servidor valida contra su enumeración o catálogo.
    status: (statusFilter || undefined) as ProjectStatus | undefined,
    project_type: (typeFilter || undefined) as ProjectType | undefined,
    archivo,
  }
  const { sort: projSort, setSort: setProjSort, param: orden } = useOrdenDeServidor('name')
  const lista = useListaPaginada<ProjectSummary>(
    ['projects', 'lista', filtros, cifra, orden],
    page => projectsApi.list({ ...filtros, cifra: (cifra || undefined) as 'riesgo' | 'presupuesto' | undefined,
      sort: orden, page, page_size: DEFAULT_PAGE_SIZE }).then(r => aPagina<ProjectSummary>(r)),
  )
  const proyectos = lista.items
  const isLoading = lista.isLoading
  // Las cifras de la cabecera, de TODOS los proyectos con estos filtros (agregado en SQL, `GET /projects/summary`).
  const { data: resumen } = useQuery({
    queryKey: ['projects', 'resumen', filtros],
    queryFn: () => projectsApi.resumen(filtros),
  })
  // El selector del Gantt por proyecto: todos los visibles, ligeros (`/projects/opciones`).
  const { data: opcionesDeGantt = [] } = useListaDeProyectos(filtros, { enabled: view === 'gantt' })

  const { data: projectDetail } = useQuery({
    queryKey: ['project', selected?.id],
    queryFn: () => projectsApi.get(selected?.id ?? '').then(r => r.data as ProjectDetail),
    enabled: !!selected,
  })

  // `ProjectOut` no trae tareas: el Gantt por proyecto las pide a `GET /tasks`.
  const ganttProjectId = view === 'gantt' && ganttMode === 'project' ? selected?.id : undefined
  const { data: ganttTasks = [] } = useQuery({
    queryKey: ['tasks', 'gantt', ganttProjectId],
    queryFn: () => tasksApi.list({ project_id: ganttProjectId }).then(r => r.data),
    enabled: !!ganttProjectId,
  })

  const { mutate: updateStatus } = useMutation({
    // `status` sale de un select con los valores de `ProjectStatus`.
    mutationFn: ({ id, status }: { id: string; status: string }) => projectsApi.update(id, { status: status as ProjectStatus }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['projects'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  // PENDIENTE 109: en riesgo y sobre presupuesto solo cuentan los proyectos en marcha (lo aplica el servidor).
  const stats = {
    total: resumen?.total ?? 0,
    active: resumen?.activos ?? 0,
    atRisk: resumen?.en_riesgo ?? 0,
    overBudget: resumen?.sobre_presupuesto ?? 0,
  }
  const pieDeLista = (
    <CargarMas cargadas={proyectos.length} total={lista.total} hayMas={lista.hayMas} cargando={lista.cargandoMas} onCargar={lista.cargarMas} />
  )

  const filtrarPor = (filtro: { status?: string; cifra?: string }) => setSearchParams(previos => {
    const n = new URLSearchParams(previos)
    for (const k of ['status', 'cifra', 'type'] as const) n.delete(k)
    for (const [k, v] of Object.entries(filtro)) n.set(k, v)
    return n
  }, { replace: true })
  const esFiltroActual = (f: { status?: string; cifra?: string }) => (f.status ?? '') === statusFilter && (f.cifra ?? null) === cifra

  return (
    <PageShell>
      <PageHeader
        icon={<FolderOpen />}
        title={t('nav.projects')}
        subtitle={t('projects.subtitle', { total: stats.total, active: stats.active, atRisk: stats.atRisk })}
        exportTargetSelector='[data-export-table="projects-list"]'
        exportFilePrefix='projects'
        actions={
          <div className="ds-row">
            <div className="ds-segmented" role="group" aria-label={traducir('proyectos_ui.vista')}>
              {[
                { v: 'grid',      label: traducir('proyectos_ui.vista_tarjetas'), icon: LayoutGrid },
                { v: 'list',      label: traducir('proyectos_ui.vista_lista'), icon: List },
                { v: 'gantt',     label: 'Gantt',     icon: Calendar },
                { v: 'templates', label: traducir('proyectos_ui.vista_plantillas'),icon: FileStack },
              ].map(({ v, label, icon: Icon }) => (
                <Pulsable aria-label={label} key={v} aria-pressed={view === v}
                  onClick={() => setView(v)} title={label}>
                  <Icon size={12} />
                </Pulsable>
              ))}
            </div>
            {puede('proyectos.dirigir') && <BotonImportar tipo="proyectos" />}
            {puede('proyectos.dirigir') && (
              <Button onClick={() => abrirAlta('1')}>
                <Plus /> {traducir('projects.nuevo_proyecto')}
              </Button>
            )}
          </div>
        }
      />

      {/* Stats strip */}
      <div className="ds-grid-stats prj-margen-inferior">
        {[
          { label: traducir('proyectos_ui.stat_total'), value: stats.total, color: 'var(--text-1)', filtro: {} },
          { label: traducir('proyectos_ui.stat_activos'), value: stats.active, color: 'var(--accent)', filtro: { status: 'active' } },
          { label: traducir('proyectos_ui.stat_en_riesgo'), value: stats.atRisk, color: 'var(--warning)', filtro: { cifra: 'riesgo' } },
          { label: traducir('proyectos_ui.stat_sobre_presupuesto'), value: stats.overBudget, color: 'var(--danger)', filtro: { cifra: 'presupuesto' } },
        ].map(s => (
          <Pulsable key={s.label} className="ds-card ds-card--compacto prj-tarjeta-filtro" aria-pressed={esFiltroActual(s.filtro)} onClick={() => filtrarPor(s.filtro)}>
            <div className="prj-text-2xl-strong prj-cifra-coloreada" style={{ '--prj-cifra-coloreada-color': s.color } as CSSProperties}>{s.value}</div>
            <div className="ds-eyebrow">{s.label}</div>
          </Pulsable>
        ))}
      </div>

      {/* Toolbar */}
      <div className="ds-toolbar prj-margen-inferior">
        <Buscador className="prj-buscador" value={search} onChange={setSearch} aria-label={traducir('projects.buscar_proyecto_por_nombre_o_codigo')} placeholder={traducir('projects.buscar_proyecto_por_nombre_o_codigo')} />
        <Select suelto placeholder={false} aria-label={traducir('proyectos_ui.filtro_estado')} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
          className="prj-campo-filtro">
          <option value="">{traducir('projects.todos_los_estados')}</option>
          {PROJECT_STATUSES.map(s => <option key={s.value} value={s.value}>{traducir(s.label)}</option>)}
        </Select>
        <Select suelto placeholder={false} aria-label={traducir('proyectos_ui.filtro_tipo')} value={typeFilter} onChange={e => setTypeFilter(e.target.value)} className="prj-campo-filtro">
          <option value="">{traducir('projects.todos_los_tipos')}</option>
          <OpcionesDeCatalogo catalogo="project-types" />
        </Select>
        <FiltroArchivado valor={archivo} onChange={setArchivo} />
      </div>

      {isLoading ? (
        <SkeletonProjects />
      ) : proyectos.length === 0 && view !== 'templates' ? (
        <EmptyState icon="folder" title={traducir('projects.sin_proyectos')} description={traducir('proyectos_ui.sin_proyectos_desc')} ctaLabel={puede('proyectos.dirigir') ? traducir('proyectos_ui.crear_proyecto') : undefined} onCta={puede('proyectos.dirigir') ? () => abrirAlta('1') : undefined} />
      ) : view === 'grid' ? (
        <>
          <div className="ds-grid-cards">
            {proyectos.map(p => (
              <ProjectCard key={p.id} project={p} onClick={setSelected}
                onStatusChange={(id, status) => updateStatus({ id, status })} onEdit={setEditTarget} />
            ))}
          </div>
          {pieDeLista}
        </>
      ) : view === 'list' ? (
        <div data-export-table="projects-list" className="ds-card prj-tarjeta-tabla">
          <div className="prj-tabla-ancho-minimo">
          <div className="prj-grid-muted prj-fila-cabecera-tabla" style={{ '--prj-fila-cabecera-tabla-grid-template-columns': colTemplate } as CSSProperties}>
            {(visibleCols as typeof PROJ_COLS).map(c => {
              // Consumo y avance salen del cálculo por página: no se ordenan en el servidor (PENDIENTE 138).
              const cabecera = c.sortKey
                ? <SortableTH key={c.id} col={c.sortKey} sort={projSort} onSort={setProjSort}>{c.label}</SortableTH>
                : <CabeceraSinOrden key={c.id}>{c.label}</CabeceraSinOrden>
              return c.id === 'risk'
                ? <div className="prj-fila-cliente" key={c.id}>{cabecera}<ColToggle /></div>
                : cabecera
            })}
          </div>
          {/* PENDIENTE 154: solo se pintan las filas visibles; al llegar al final se pide la página siguiente. */}
          <VirtualList items={proyectos} rowHeight={ALTO_DE_FILA} height={Math.min(proyectos.length * ALTO_DE_FILA, ALTO_DE_LISTA)}
            onFinal={lista.cargarMas} renderRow={(p: ProjectSummary) => (
            <div className="prj-rejilla-fila-proyecto prj-fila-proyecto" key={p.id}
              style={{ '--prj-fila-proyecto-grid-template-columns': colTemplate } as CSSProperties}
            >
              {visCols.includes('name') && (
                <Pulsable className="prj-boton-enlace" onClick={() => setSelected(p)}>
                  <div className="u-base-600 ui-dos-lineas" title={p.name}>{p.name}</div>
                  <div className="u-text2-mono-xs">{p.code}</div>
                </Pulsable>
              )}
              {visCols.includes('type') && <span className="u-text2-sm"><EtiquetaDeCatalogo catalogo="project-types" clave={p.project_type} /></span>}
              {visCols.includes('pm') && <span className="u-sm">{p.pm_name || '—'}</span>}
              {visCols.includes('status') && <EstadoEditable project={p} onUpdate={status => updateStatus({ id: p.id, status })} />}
              {visCols.includes('budget') && <span className={`prj-presupuesto-fila${tono('presupuesto', p.budget_used_pct ?? 0) === 'danger' ? ' prj-presupuesto-fila--excedido' : ''}`}>{fmtFijo(p.budget_used_pct ?? 0, 0)}%</span>}
              {visCols.includes('progress') && <span className="u-text2-sm">{fmtFijo(p.progress_pct ?? 0, 0)}%</span>}
              {visCols.includes('risk') && (estaTerminado(p.status) || !p.risk_level
                ? <span className="u-text2-sm">—</span>
                : <Badge label={p.risk_level} display={ETIQUETA_DE_RIESGO[p.risk_level] ? traducir(ETIQUETA_DE_RIESGO[p.risk_level]) : undefined} _color={undefined} />)}
            </div>
          )} />
          </div>
          {pieDeLista}
        </div>
      ) : view === 'templates' ? (
        <TemplatesTab />
      ) : null}

      {/* ─── GANTT VIEW ─── */}
      {view === 'gantt' && (
        <div>
          <div className="prj-barra-filtros">
            {[['portfolio', traducir('proyectos_ui.gantt_portfolio')], ['project', traducir('proyectos_ui.gantt_por_proyecto')]].map(([m, label]) => (
              <Pulsable className={`prj-modo-gantt${ganttMode === m ? ' prj-modo-gantt--activo' : ''}`} aria-pressed={ganttMode === m} key={m} onClick={() => setGanttMode(m)}>
                {label}
              </Pulsable>
            ))}
            {ganttMode === 'project' && (
              <SelectorDeContexto><Select label={traducir('uikit.etiqueta_proyecto')} placeholder={false} value={selected?.id || ''} onChange={e => { const p = opcionesDeGantt.find(x => x.id === e.target.value); setSelected(p ?? null) }}>
                <option value="">{traducir('projects.selecciona_un_proyecto')}</option>
                {opcionesDeGantt.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
              </Select></SelectorDeContexto>
            )}
          </div>
          {ganttMode === 'portfolio' && (
            <>
            <GanttChart
              mode="portfolio"
              abre="proyecto"
              projects={proyectos.map(p => ({
                id: p.id, code: p.code, name: p.name, status: p.status,
                start_date: p.start_date, end_date_planned: p.end_date_planned,
                progress_pct: p.progress_pct,
              }))}
            />
            {pieDeLista}
            </>
          )}
          {ganttMode === 'project' && selected && (
            <GanttWithDeps
              projectId={selected.id}
              tasks={ganttTasks.map(t => ({
                id: t.id, code: t.code, title: t.title,
                status: t.status, priority: t.priority,
                story_points: t.story_points,
                start_date: t.start_date || t.created_at?.slice(0,10),
                due_date: t.due_date,
                progress_pct: t.status === 'done' ? 100 : t.status === 'in_progress' ? 50 : 0,
              }))}
            />
          )}
          {ganttMode === 'project' && !selected && (
            <EmptyState icon={<GanttChartSquare />} title={traducir('projects.selecciona_un_proyecto_para_ver_su_gantt')} />
          )}
        </div>
      )}


      <ProjectDetailModal project={selected} detail={projectDetail} open={!!selected && view !== 'gantt'} onClose={() => setSelected(null)} onEdit={setEditTarget} />
      <ProjectFormModal open={!!crear} onClose={cerrarAlta} />
      {editTarget && <ProjectFormModal key={editTarget.id} open={!!editTarget} onClose={() => setEditTarget(null)} project={editTarget} />}
    </PageShell>
  )
}