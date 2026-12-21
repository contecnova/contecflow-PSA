import { Component, Suspense, useState } from 'react'
import type { ReactNode } from 'react'
import ErrorBoundary from './components/ErrorBoundary'
import { withRouteBoundary } from './components/RouteBoundary'
import { Routes, Route, Navigate, useLocation, useParams } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import { paginaDeInicio, puedeAbrir } from './permisos/navegacion'
import Layout from './components/layout/Layout'
import { GuardaDeSeguridadDeCuenta } from './components/security/EstadoDeCuenta'
import AppShell from './components/layout/AppShell'
import { AlertTriangle } from 'lucide-react'
import { Button, Cargando, EmptyState } from './components/ui'
import TopProgressBar from './components/layout/TopProgressBar'
import { useAppLang } from './i18n/AppLangContext'
import useOfflineSync from './hooks/useOfflineSync'
import OfflineIndicator from './components/OfflineIndicator'
import {
  SkeletonDashboard, SkeletonTable, SkeletonProjects,
  SkeletonGantt, SkeletonServiceDesk,
  SkeletonFinance,
} from './components/ui/Skeletons'
import './App.estilos.css'
import { guardarDestinoTrasLogin, tomarDestinoTrasLogin } from './utils/destinoTrasLogin'
import { RUTAS_ANTIGUAS, destinoDe, type RutaAntigua } from './rutasAntiguas'
import { pantallaPerezosa, precargarPantallasDe } from './utils/pantallaPerezosa'

// ── Lazy page imports (code-splitting) ────────────────────────────────────────
const LoginPage              = pantallaPerezosa(() => import('./pages/LoginPage'))
const ResetPasswordPage      = pantallaPerezosa(() => import('./pages/ResetPasswordPage'))
const AprobacionPorCorreoPage = pantallaPerezosa(() => import('./pages/AprobacionPorCorreoPage'))
const ProjectsPage           = pantallaPerezosa(() => import('./pages/ProjectsPage'))
const TasksPage              = pantallaPerezosa(() => import('./pages/TasksPage'))
const ImputarPage            = pantallaPerezosa(() => import('./pages/ImputarPage'))
const ResourcesPage          = pantallaPerezosa(() => import('./pages/ResourcesPage'))
const AlertsPage             = pantallaPerezosa(() => import('./pages/AlertsPage'))
const ExportsPage            = pantallaPerezosa(() => import('./pages/ExportsPage'))
const ReportsPage            = pantallaPerezosa(() => import('./pages/ReportsPage'))
const SettingsPage           = pantallaPerezosa(() => import('./pages/SettingsPage'))
const TimesheetsPage         = pantallaPerezosa(() => import('./pages/TimesheetsPage'))
const CapacityPage           = pantallaPerezosa(() => import('./pages/CapacityPage'))
const ProfitabilityPage      = pantallaPerezosa(() => import('./pages/ProfitabilityPage'))
const PipelinePage           = pantallaPerezosa(() => import('./pages/PipelinePage'))
const ContractsPage          = pantallaPerezosa(() => import('./pages/ContractsPage'))
const RisksPage              = pantallaPerezosa(() => import('./pages/RisksPage'))
const SkillsPage             = pantallaPerezosa(() => import('./pages/SkillsPage'))
const AbsencesPage           = pantallaPerezosa(() => import('./pages/AbsencesPage'))
const HorasExtraPage         = pantallaPerezosa(() => import('./pages/HorasExtraPage'))
const ChangesPage            = pantallaPerezosa(() => import('./pages/ChangesPage'))
const DeliverablesPage       = pantallaPerezosa(() => import('./pages/DeliverablesPage'))
const ClientPortalPage       = pantallaPerezosa(() => import('./pages/ClientPortalPage'))
const CalendarPage           = pantallaPerezosa(() => import('./pages/CalendarPage'))
const PortalClientePage      = pantallaPerezosa(() => import('./pages/PortalClientePage'))
const PortalPublicViewPage   = pantallaPerezosa(() => import('./pages/PortalPublicViewPage'))
const PortalAyudaPage = pantallaPerezosa(() => import('./pages/portal-client/PortalAyudaPage'))  // docs/MANUAL.md
const PortalRestablecerContrasenaPage = pantallaPerezosa(() => import('./pages/portal-client/RecuperarContrasena'))  // 23-11-2026
const ServiceDeskPage        = pantallaPerezosa(() => import('./pages/ServiceDeskPage'))
const InvoicesPage           = pantallaPerezosa(() => import('./pages/InvoicesPage'))
const SprintsPage            = pantallaPerezosa(() => import('./pages/SprintsPage'))
const ExpensesPage           = pantallaPerezosa(() => import('./pages/ExpensesPage'))
const AutomationsPage        = pantallaPerezosa(() => import('./pages/AutomationsPage'))
const RevenuePage            = pantallaPerezosa(() => import('./pages/RevenuePage'))
const ScenariosPage          = pantallaPerezosa(() => import('./pages/ScenariosPage'))
const BudgetsPage            = pantallaPerezosa(() => import('./pages/BudgetsPage'))
const ContecflowAgentPage    = pantallaPerezosa(() => import('./pages/NexusAgentPage'))
const OraclePage             = pantallaPerezosa(() => import('./pages/OraclePage'))
const MeetingsAIPage         = pantallaPerezosa(() => import('./pages/MeetingsAIPage'))
const ContractsAIPage        = pantallaPerezosa(() => import('./pages/ContractsAIPage'))
const SemanticEnginePage     = pantallaPerezosa(() => import('./pages/SemanticEnginePage'))
const ResourceForecastPage   = pantallaPerezosa(() => import('./pages/ResourceForecastPage'))
const ResourceSchedulerPage  = pantallaPerezosa(() => import('./pages/ResourceSchedulerPage'))
const MilestoneBillingPage   = pantallaPerezosa(() => import('./pages/MilestoneBillingPage'))
const ApprovalsPage          = pantallaPerezosa(() => import('./pages/ApprovalsPage'))
const DocumentsPage          = pantallaPerezosa(() => import('./pages/DocumentsPage'))
const TimerPage              = pantallaPerezosa(() => import('./pages/TimerPage'))
const AyudaPage              = pantallaPerezosa(() => import('./pages/AyudaPage'))
const GanttPage              = pantallaPerezosa(() => import('./pages/GanttPage'))
const SubcontractorsPage     = pantallaPerezosa(() => import('./pages/SubcontractorsPage'))
// Migración 191: portal del proveedor (externos contacto de su proveedor).
const PortalDelProveedorPage = pantallaPerezosa(() => import('./pages/proveedores/PortalDelProveedor'))
// Clientes internos (22-11-2026): gestión y portal «Mi departamento».
const ClientesInternosPage = pantallaPerezosa(() => import('./pages/internos/ClientesInternosPage'))
const MiDepartamentoPage = pantallaPerezosa(() => import('./pages/internos/MiDepartamentoPage'))
const WorkflowDesignerPage   = pantallaPerezosa(() => import('./pages/service-desk/WorkflowDesignerPage'))
const WikiPage               = pantallaPerezosa(() => import('./pages/WikiPage'))
const EpicsPage              = pantallaPerezosa(() => import('./pages/EpicsPage'))
const SearchPage             = pantallaPerezosa(() => import('./pages/SearchPage'))
const CumulativeFlowPage     = pantallaPerezosa(() => import('./pages/CumulativeFlowPage'))
const DependenciesPage       = pantallaPerezosa(() => import('./pages/DependenciesPage'))
const EpicGanttPage          = pantallaPerezosa(() => import('./pages/EpicGanttPage'))
const CMDBPage               = pantallaPerezosa(() => import('./pages/CMDBPage'))
const AgentDashboardPage     = pantallaPerezosa(() => import('./pages/AgentDashboardPage'))
const SprintPlanningPage     = pantallaPerezosa(() => import('./pages/SprintPlanningPage'))
const ALMPage                = pantallaPerezosa(() => import('./pages/ALMPage'))
// Licencias y hardware, fase 4: autoservicio para todos y altas y bajas.
const MisEquiposPage         = pantallaPerezosa(() => import('./pages/MisEquiposPage'))
const ALMAltasBajasPage      = pantallaPerezosa(() => import('./pages/ALMAltasBajasPage'))
const ClientsPage            = pantallaPerezosa(() => import('./pages/ClientsPage'))
const RiskScoresPage         = pantallaPerezosa(() => import('./pages/RiskScoresPage'))
const EVMPage                = pantallaPerezosa(() => import('./pages/EVMPage'))
const PortfolioPage          = pantallaPerezosa(() => import('./pages/PortfolioPage'))
// Proyectos — rev. 173: intake de cartera y planificación de recursos
const CarteraIntakePage      = pantallaPerezosa(() => import('./pages/CarteraIntakePage'))
const DemandaPage            = pantallaPerezosa(() => import('./pages/DemandaPage'))
// «Mi cuaderno» (migración 202, docs/CUADERNO.md)
const CuadernoPage           = pantallaPerezosa(() => import('./pages/CuadernoPage'))
// PIR (migración 206, docs/PIR.md): revisiones posteriores a la implantación.
const PirPage                = pantallaPerezosa(() => import('./pages/PirPage'))
// Certificaciones (migración 212, docs/CERTIFICACIONES.md) y la vista pública del auditor externo.
const CertificacionesPage    = pantallaPerezosa(() => import('./pages/CertificacionesPage'))
// Contecflow para FDE (PENDIENTE 75, docs/FDE.md): «Mis cuentas» y el trabajo de campo.
const FdePage                = pantallaPerezosa(() => import('./pages/FdePage'))
// Portal de servicio, lado del equipo (PENDIENTE 76, bloques 5-7; docs/portal/PORTAL_SERVICIO.md).
const PortalAlertasPage      = pantallaPerezosa(() => import('./pages/PortalAlertasPage'))
const FormacionPortalPage    = pantallaPerezosa(() => import('./pages/FormacionPortalPage'))
const PortalAutoservicioPage = pantallaPerezosa(() => import('./pages/PortalAutoservicioPage'))
// Auditorías F1 (30-11-2026, docs/AUDITORIAS.md §10): formularios (constructor, versiones, biblioteca, bancos).
// Solo por ruta hasta F2, que añade el menú «Auditorías» (D1).
const FormulariosPage        = pantallaPerezosa(() => import('./pages/auditorias/FormulariosPage'))
const AuditoriasPage         = pantallaPerezosa(() => import('./pages/auditorias/AuditoriasPage'))
const AuditoriaPage          = pantallaPerezosa(() => import('./pages/auditorias/AuditoriaPage'))
const EjecutorMovilPage      = pantallaPerezosa(() => import('./pages/auditorias/EjecutorMovilPage'))  // F4: sin conexión (docs/AUDITORIAS.md §13)
const QrDelAmbitoPage        = pantallaPerezosa(() => import('./pages/auditorias/QrDelAmbitoPage'))  // PENDIENTE 37: etiqueta QR del ámbito (§17)
const AuditorPublicoPage     = pantallaPerezosa(() => import('./pages/AuditorPublicoPage'))
// Auditorías F5 (docs/AUDITORIAS.md §14): enlace del auditor externo que ejecuta (sin sesión).
const AuditorExternoPage     = pantallaPerezosa(() => import('./pages/auditorias/AuditorExternoPage'))
const PlanificacionDeRecursosPage = pantallaPerezosa(() => import('./pages/PlanificacionDeRecursosPage'))
const GitPage                = pantallaPerezosa(() => import('./pages/GitPage'))
const SprintChartsPage       = pantallaPerezosa(() => import('./pages/SprintChartsPage'))
const ESignPage              = pantallaPerezosa(() => import('./pages/ESignPage'))
const ReportBuilderPage      = pantallaPerezosa(() => import('./pages/ReportBuilderPage'))
const NPSPage                = pantallaPerezosa(() => import('./pages/NPSPage'))
const OrgChartPage           = pantallaPerezosa(() => import('./pages/OrgChartPage'))
const OKRsPage               = pantallaPerezosa(() => import('./pages/OKRsPage'))
const PerformanceReviewsPage = pantallaPerezosa(() => import('./pages/PerformanceReviewsPage'))
const TrainingPage           = pantallaPerezosa(() => import('./pages/TrainingPage'))
const InboxPage              = pantallaPerezosa(() => import('./pages/InboxPage'))
const RACIPage               = pantallaPerezosa(() => import('./pages/RACIPage'))
const ChangelogPage          = pantallaPerezosa(() => import('./pages/ChangelogPage'))
const UATPage                = pantallaPerezosa(() => import('./pages/UATPage'))
const IntakeFormPage         = pantallaPerezosa(() => import('./pages/IntakeFormPage'))
const BIPage                 = pantallaPerezosa(() => import('./pages/BIPage'))
const BIProjectDetailPage    = pantallaPerezosa(() => import('./pages/BIProjectDetailPage'))
// Motor analítico, F3 (29-11-2026; docs/MOTOR_ANALITICO.md §12): preguntar, métricas y capa semántica.
const PreguntarPage          = pantallaPerezosa(() => import('./pages/analitica/PreguntarPage'))
const MetricasPage           = pantallaPerezosa(() => import('./pages/analitica/MetricasPage'))
const CatalogoSemanticoPage  = pantallaPerezosa(() => import('./pages/analitica/CatalogoSemanticoPage'))
const LeccionesPage = pantallaPerezosa(() => import('./pages/LeccionesPage'))
const PredictionsPage        = pantallaPerezosa(() => import('./pages/PredictionsPage'))
const DataPlatformPage       = pantallaPerezosa(() => import('./pages/DataPlatformPage'))
const DataGovernancePage     = pantallaPerezosa(() => import('./pages/DataGovernancePage'))
const ForbiddenPage          = pantallaPerezosa(() => import('./pages/ForbiddenPage'))
const NotFoundPage           = pantallaPerezosa(() => import('./pages/NotFoundPage'))
const WorkDashboardPage      = pantallaPerezosa(() => import('./pages/WorkDashboardPage'))
const TimePage               = pantallaPerezosa(() => import('./pages/TimePage'))
const ProjectDetailPage      = pantallaPerezosa(() => import('./pages/ProjectDetailPage'))
const ProjectsDashboardPage  = pantallaPerezosa(() => import('./pages/ProjectsDashboardPage'))
const TeamDashboardPage      = pantallaPerezosa(() => import('./pages/TeamDashboardPage'))
const FinanceDashboardPage   = pantallaPerezosa(() => import('./pages/FinanceDashboardPage'))
const SupportDashboardPage   = pantallaPerezosa(() => import('./pages/SupportDashboardPage'))
const BPMPage                = pantallaPerezosa(() => import('./pages/BPMPage'))
const ChatPage               = pantallaPerezosa(() => import('./pages/ChatPage'))
const CallPage               = pantallaPerezosa(() => import('./pages/CallPage'))

// ── Per-section Error Boundaries (audit #84) ─────────────────────────────────
// Pages especially prone to render-time failures (heavy dashboards, AI views,
// complex data viz, service desk) are wrapped in their own RouteBoundary so
// a crash in one section never derails the rest of the app.
const SafeBIPage              = withRouteBoundary(BIPage, 'BI')
const SafeBIProjectDetail     = withRouteBoundary(BIProjectDetailPage, 'BI')
const SafePreguntar           = withRouteBoundary(PreguntarPage, 'BI')
const SafeMetricas            = withRouteBoundary(MetricasPage, 'BI')
const SafeCatalogoSemantico   = withRouteBoundary(CatalogoSemanticoPage, 'BI')
const SafePredictions         = withRouteBoundary(PredictionsPage, 'BI')
const SafeDataPlatform        = withRouteBoundary(DataPlatformPage, 'BI')
const SafeDataGovernance      = withRouteBoundary(DataGovernancePage, 'BI')
const SafeContecflowAgent     = withRouteBoundary(ContecflowAgentPage, 'AI')
const SafeOracle              = withRouteBoundary(OraclePage, 'AI')
const SafeMeetingsAI          = withRouteBoundary(MeetingsAIPage, 'AI')
const SafeContractsAI         = withRouteBoundary(ContractsAIPage, 'AI')
const SafeSemanticEngine      = withRouteBoundary(SemanticEnginePage, 'AI')
const SafeServiceDesk         = withRouteBoundary(ServiceDeskPage, 'ServiceDesk')
const SafeWorkflowDesigner    = withRouteBoundary(WorkflowDesignerPage, 'ServiceDesk')
const SafeAgentDashboard      = withRouteBoundary(AgentDashboardPage, 'ServiceDesk')
const SafeSupportDashboard    = withRouteBoundary(SupportDashboardPage, 'Dashboards')
const SafeProjectsDashboard   = withRouteBoundary(ProjectsDashboardPage, 'Dashboards')
const SafeFinanceDashboard    = withRouteBoundary(FinanceDashboardPage, 'Dashboards')
const SafeTeamDashboard       = withRouteBoundary(TeamDashboardPage, 'Dashboards')
const SafeWorkDashboard       = withRouteBoundary(WorkDashboardPage, 'Dashboards')
const SafeReports             = withRouteBoundary(ReportsPage, 'Reports')
const SafeReportBuilder       = withRouteBoundary(ReportBuilderPage, 'Reports')
const SafeGantt               = withRouteBoundary(GanttPage, 'Gantt')
const SafeEpicGantt           = withRouteBoundary(EpicGanttPage, 'Gantt')

// ── Fallback de carga para lazy pages — skeleton por tipo de módulo ───────────
const TABLE_ROUTES = new Set([
  '/tasks','/timesheets','/resources','/resources/planning','/absences','/overtime','/risks','/changes',
  '/deliverables','/contracts','/expenses','/approvals','/invoices',
  '/clients','/alerts','/exports','/import','/skills','/documents',
  '/subcontractors','/rate-cards','/sprint-charts','/cumulative-flow',
  '/risk-scores','/raci','/changelog','/uat','/alm','/cmdb','/reports',
  '/okrs','/performance-reviews','/training','/webhook-log','/notifications',
])
const FINANCE_ROUTES = new Set([
  '/profitability','/revenue','/budgets','/pipeline','/evm','/portfolio','/portfolio/intake',
  '/scenarios','/nps','/informes','/milestone-billing',
  '/predictions','/data-platform','/data-governance',
])

function SmartPageLoader() {
  const { pathname } = useLocation()
  if (pathname === '/executive') return <SkeletonDashboard />
  if (pathname === '/projects')                 return <SkeletonProjects />
  if (pathname === '/gantt' || pathname === '/epic-gantt') return <SkeletonGantt />
  if (pathname === '/service-desk')             return <SkeletonServiceDesk />
  if (TABLE_ROUTES.has(pathname))               return <SkeletonTable />
  if (FINANCE_ROUTES.has(pathname))             return <SkeletonFinance />
  return <PageLoader />
}

function PageLoader() {
  return (
    <div className="app-pantalla-carga">
      {/* 23-11-2026 (B5): `@keyframes spin` vive en index.css; ya no se inyecta un <style> en cada carga. */}
      <div className="app-rueda-carga" />
    </div>
  )
}

// ── ErrorBoundary por página — captura errores de una page sin derribar el layout ─
interface PageErrorBoundaryProps {
  children?: ReactNode
  resetKey: string
  // i18n translator (`useAppLang().t`)
  t: (key: string, vars?: Record<string, unknown>) => string
}
interface PageErrorBoundaryState {
  error: Error | null
}
class PageErrorBoundary extends Component<PageErrorBoundaryProps, PageErrorBoundaryState> {
  constructor(props: PageErrorBoundaryProps) {
    super(props)
    this.state = { error: null }
  }
  static getDerivedStateFromError(error: Error): PageErrorBoundaryState { return { error } }
  componentDidUpdate(prevProps: PageErrorBoundaryProps) {
    // Reset boundary when navigation changes so one broken page does not
    // keep the whole app section in an error state.
    if (this.state.error && this.props.resetKey !== prevProps.resetKey) {
      this.setState({ error: null })
    }
  }
  componentDidCatch(error: Error) { console.error('[Contecflow] Page render error:', error) }
  render() {
    if (!this.state.error) return this.props.children
    const isChunk = this.state.error?.message?.includes('Failed to fetch dynamically imported module')
      || this.state.error?.message?.includes('Loading chunk')
    return (
      <div className="app-error-pagina" role="alert">
        <EmptyState
          svgIcon={<AlertTriangle strokeWidth={1.5} aria-hidden />}
          title={isChunk ? this.props.t('app_errors.page_load_outdated') : this.props.t('app_errors.page_load_failed')}
          description={isChunk ? this.props.t('app_errors.page_outdated_desc') : this.props.t('app_errors.page_unexpected_desc')}
          action={
            <div className="app-error-acciones">
              <Button
                onClick={() => { this.setState({ error: null }); window.location.href = '/' }}
              >
                {/* Auditoría 22-11-2026 (B4 del 04): con sesión abierta, «Ir al login» confundía. */}
                {this.props.t('app_errors.go_home')}
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  if ('caches' in window) caches.keys().then(keys => Promise.all(keys.map(k => caches.delete(k))))
                  window.location.reload()
                }}
              >
                {this.props.t('app_errors.reload')}
              </Button>
            </div>
          }
        />
      </div>
    )
  }
}

function RouteScopedBoundary({ children }: { children?: ReactNode }) {
  const { pathname } = useLocation()
  const { t } = useAppLang()
  const legacyT = (key: string, vars?: Record<string, unknown>) => String(t(key as never, vars as never))
  return <PageErrorBoundary resetKey={pathname} t={legacyT}>{children}</PageErrorBoundary>
}

interface ProtectedRouteProps {
  children?: ReactNode
}
/**
 * 19-11-2026 (matriz de permisos): la capacidad que pide cada ruta no se
 * escribe aquí; sale de `permisos/navegacion.ts` (la misma declaración que
 * usa el menú). Además, el bloqueo por módulo del rol (`canOpen`).
 */
/** Con sesión en /login: al enlace profundo guardado o a la página de inicio. */
function VolverTrasLogin({ porDefecto }: { porDefecto: string }) {
  const [destino] = useState(() => tomarDestinoTrasLogin() ?? porDefecto)
  return <Navigate to={destino} replace />
}

function ProtectedRoute({ children }: ProtectedRouteProps) {
  const location = useLocation()
  const { user, loading, puede, canOpen = () => true } = useAuth()
  // PENDIENTE 72: el código de la pantalla baja mientras se comprueba la sesión (antes, después).
  if (loading) precargarPantallasDe(children)
  if (loading) return (
    <div className="app-pantalla-carga">
      <Cargando />
    </div>
  )
  if (!user) {
    // Auditoría 22-11-2026 (M1 del 04): se recuerda el enlace profundo para volver tras entrar.
    guardarDestinoTrasLogin(location.pathname + location.search + location.hash)
    return <Navigate to="/login" replace />
  }
  if (!puedeAbrir(location.pathname, puede, true) || !canOpen(location.pathname)) {
    return <Navigate to="/403" state={{ from: location.pathname }} replace />
  }
  // 23-11-2026: cambio de contraseña obligatorio, MFA obligatorio y avisos de la cuenta.
  return <GuardaDeSeguridadDeCuenta>{children}</GuardaDeSeguridadDeCuenta>
}


/** D-40 / PENDIENTE 34: una ruta antigua → su pantalla de hoy (parámetros y, si toca, consulta y ancla). */
function RedireccionAntigua({ ruta }: { ruta: RutaAntigua }) {
  const params = useParams()
  const { search, hash } = useLocation()
  return <Navigate to={destinoDe(ruta, params, search, hash)} replace />
}

function AppRoutes() {
  const { user, puede } = useAuth()
  // Página de inicio según las capacidades (permisos/navegacion.ts → paginaDeInicio).
  const defaultPath = paginaDeInicio(puede)

  return (
    <>
    <TopProgressBar />
    <RouteScopedBoundary>
    <Suspense fallback={<SmartPageLoader />}>
    <Routes>
      <Route path="/login" element={user ? <VolverTrasLogin porDefecto={defaultPath} /> : <LoginPage />} />
      <Route path="/reset-password" element={user ? <Navigate to={defaultPath} replace /> : <ResetPasswordPage />} />
      {/* Aprobar desde el correo: sin sesión, el enlace firmado identifica al aprobador. */}
      <Route path="/approvals/decide" element={<AprobacionPorCorreoPage />} />
      <Route path="/403" element={<ProtectedRoute><ForbiddenPage /></ProtectedRoute>} />

      <Route path="/" element={
        <ProtectedRoute>
          <Layout>
            <Navigate to={defaultPath} replace />
          </Layout>
        </ProtectedRoute>
      } />

      <Route path="/work-dashboard" element={
        <ProtectedRoute>
          <Layout><SafeWorkDashboard /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/projects" element={
        <ProtectedRoute>
          <Layout><ProjectsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/projects/:id" element={
        <ProtectedRoute>
          <Layout><ProjectDetailPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/projects-dashboard" element={
        <ProtectedRoute>
          <Layout><SafeProjectsDashboard /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/tasks" element={
        <ProtectedRoute>
          <Layout><TasksPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/time" element={
        <ProtectedRoute>
          <Layout><TimePage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/imputar" element={
        <ProtectedRoute>
          <Layout><ImputarPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/resources" element={
        <ProtectedRoute>
          <Layout><ResourcesPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/alerts" element={
        <ProtectedRoute>
          <Layout><AlertsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/exports" element={
        <ProtectedRoute>
          <Layout><ExportsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/reports" element={
        <ProtectedRoute>
          <Layout><SafeReports /></Layout>
        </ProtectedRoute>
      } />

      {/* 18-11-2026: toda la configuración en /settings/:seccion (pages/settings/catalogoDeAjustes.tsx).
          La página decide qué secciones ve cada rol; las rutas sueltas de antes redirigen aquí. */}
      <Route path="/settings" element={
        <ProtectedRoute>
          <Layout><SettingsPage /></Layout>
        </ProtectedRoute>
      } />
      <Route path="/settings/:seccion" element={
        <ProtectedRoute>
          <Layout><SettingsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/timesheets" element={
        <ProtectedRoute>
          <Layout><TimesheetsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/capacity" element={
        <ProtectedRoute>
          <Layout><CapacityPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/profitability" element={
        <ProtectedRoute>
          <Layout><ProfitabilityPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/pipeline" element={
        <ProtectedRoute>
          <Layout><PipelinePage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/contracts" element={
        <ProtectedRoute>
          <Layout><ContractsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/risks" element={
        <ProtectedRoute>
          <Layout><RisksPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/skills" element={
        <ProtectedRoute>
          <Layout><SkillsPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/absences" element={
        <ProtectedRoute>
          <Layout><AbsencesPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/overtime" element={
        <ProtectedRoute>
          <Layout><HorasExtraPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/changes" element={
        <ProtectedRoute>
          <Layout><ChangesPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/deliverables" element={
        <ProtectedRoute>
          <Layout><DeliverablesPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/client-portal" element={
        <ProtectedRoute>
          <Layout><ClientPortalPage /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/support-dashboard" element={
        <ProtectedRoute>
          <Layout><SafeSupportDashboard /></Layout>
        </ProtectedRoute>
      } />

      {/* El externo (subcontractor) entra acotado: el servidor solo le da sus tickets. */}
      <Route path="/service-desk" element={
        <ProtectedRoute>
          <Layout><SafeServiceDesk /></Layout>
        </ProtectedRoute>
      } />

      <Route path="/sd/workflow-designer" element={
        <ProtectedRoute>
          <Layout><SafeWorkflowDesigner /></Layout>
        </ProtectedRoute>
      } />

      {/* External client portal – no Layout, standalone app */}
      <Route path="/invoices" element={<ProtectedRoute><Layout><InvoicesPage /></Layout></ProtectedRoute>} />
      <Route path="/portal" element={<PortalClientePage />} />
      <Route path="/portal/view/:token" element={<PortalPublicViewPage />} />
      {/* Migración 212: acceso temporal de solo lectura del auditor externo (token; todo queda registrado). */}
      <Route path="/auditor/:token" element={<AuditorPublicoPage />} />
      <Route path="/auditoria-externa/:token" element={<AuditorExternoPage />} />
      <Route path="/portal/ayuda" element={<PortalAyudaPage />} />
      <Route path="/portal/ayuda/:pagina" element={<PortalAyudaPage />} />
      <Route path="/portal/reset-password" element={<PortalRestablecerContrasenaPage />} />

      <Route path="/sprints" element={<ProtectedRoute><Layout><SprintsPage /></Layout></ProtectedRoute>} />
      <Route path="/expenses" element={<ProtectedRoute><Layout><ExpensesPage /></Layout></ProtectedRoute>} />
      <Route path="/revenue" element={<ProtectedRoute><Layout><RevenuePage /></Layout></ProtectedRoute>} />
      <Route path="/risk-scores" element={<ProtectedRoute><Layout><RiskScoresPage /></Layout></ProtectedRoute>} />
      <Route path="/evm" element={<ProtectedRoute><Layout><EVMPage /></Layout></ProtectedRoute>} />
      <Route path="/portfolio" element={<ProtectedRoute><Layout><PortfolioPage /></Layout></ProtectedRoute>} />
      <Route path="/portfolio/intake" element={<ProtectedRoute><Layout><CarteraIntakePage /></Layout></ProtectedRoute>} />
      <Route path="/demand" element={<ProtectedRoute><Layout><DemandaPage /></Layout></ProtectedRoute>} />
      <Route path="/notebook" element={<ProtectedRoute><Layout><CuadernoPage /></Layout></ProtectedRoute>} />
      <Route path="/pir" element={<ProtectedRoute><Layout><PirPage /></Layout></ProtectedRoute>} />
      <Route path="/certificaciones" element={<ProtectedRoute><Layout><CertificacionesPage /></Layout></ProtectedRoute>} />
      <Route path="/fde" element={<ProtectedRoute><Layout><FdePage /></Layout></ProtectedRoute>} />
      <Route path="/portal-alertas" element={<ProtectedRoute><Layout><PortalAlertasPage /></Layout></ProtectedRoute>} />
      <Route path="/formacion-portal" element={<ProtectedRoute><Layout><FormacionPortalPage /></Layout></ProtectedRoute>} />
      <Route path="/portal-autoservicio" element={<ProtectedRoute><Layout><PortalAutoservicioPage /></Layout></ProtectedRoute>} />
      <Route path="/auditorias/formularios" element={<ProtectedRoute><Layout><FormulariosPage /></Layout></ProtectedRoute>} />
      {/* Auditorías F2 (docs/AUDITORIAS.md §11): bandeja, lista, hallazgos y panel; ficha y ejecutor. */}
      <Route path="/auditorias" element={<ProtectedRoute><Layout><AuditoriasPage /></Layout></ProtectedRoute>} />
      <Route path="/auditorias/qr/:codigo" element={<ProtectedRoute><Layout><QrDelAmbitoPage /></Layout></ProtectedRoute>} />
      <Route path="/auditorias/:id" element={<ProtectedRoute><Layout><AuditoriaPage /></Layout></ProtectedRoute>} />
      <Route path="/auditorias/:id/movil" element={<ProtectedRoute><Layout><EjecutorMovilPage /></Layout></ProtectedRoute>} />
      <Route path="/resources/planning" element={<ProtectedRoute><Layout><PlanificacionDeRecursosPage /></Layout></ProtectedRoute>} />
      <Route path="/git" element={<ProtectedRoute><Layout><GitPage /></Layout></ProtectedRoute>} />
      <Route path="/sprint-charts" element={<ProtectedRoute><Layout><SprintChartsPage /></Layout></ProtectedRoute>} />
      <Route path="/esign" element={<ProtectedRoute><Layout><ESignPage /></Layout></ProtectedRoute>} />
      {/* D4 (30-11-2026): el generador único de informes vive en /informes; /report-builder se retiró el 08-12-2026 (PENDIENTE 33). */}
      <Route path="/informes" element={<ProtectedRoute><Layout><SafeReportBuilder /></Layout></ProtectedRoute>} />
      <Route path="/nps" element={<ProtectedRoute><Layout><NPSPage /></Layout></ProtectedRoute>} />
      <Route path="/automations" element={<ProtectedRoute><Layout><AutomationsPage /></Layout></ProtectedRoute>} />

      <Route path="/scenarios" element={<ProtectedRoute><Layout><ScenariosPage /></Layout></ProtectedRoute>} />
      <Route path="/budgets" element={<ProtectedRoute><Layout><BudgetsPage /></Layout></ProtectedRoute>} />
      <Route path="/nexus-agent" element={<ProtectedRoute><Layout><SafeContecflowAgent /></Layout></ProtectedRoute>} />
      <Route path="/oracle" element={<ProtectedRoute><Layout><SafeOracle /></Layout></ProtectedRoute>} />
      <Route path="/meetings-ai" element={<ProtectedRoute><Layout><SafeMeetingsAI /></Layout></ProtectedRoute>} />
      <Route path="/contracts-ai" element={<ProtectedRoute><Layout><SafeContractsAI /></Layout></ProtectedRoute>} />
      <Route path="/calendar" element={<ProtectedRoute><Layout><CalendarPage /></Layout></ProtectedRoute>} />
      <Route path="/wiki" element={<ProtectedRoute><Layout><WikiPage/></Layout></ProtectedRoute>}/>
      <Route path="/epics" element={<ProtectedRoute><Layout><EpicsPage/></Layout></ProtectedRoute>}/>
      <Route path="/search" element={<ProtectedRoute><Layout><SearchPage/></Layout></ProtectedRoute>}/>
      <Route path="/cumulative-flow" element={<ProtectedRoute><Layout><CumulativeFlowPage/></Layout></ProtectedRoute>}/>
      <Route path="/dependencies"   element={<ProtectedRoute><Layout><DependenciesPage/></Layout></ProtectedRoute>}/>
      <Route path="/cmdb"              element={<ProtectedRoute><Layout><CMDBPage/></Layout></ProtectedRoute>}/>
      <Route path="/agent-dashboard"   element={<ProtectedRoute><Layout><SafeAgentDashboard/></Layout></ProtectedRoute>}/>
      <Route path="/sprint-planning"   element={<ProtectedRoute><Layout><SprintPlanningPage/></Layout></ProtectedRoute>}/>
      <Route path="/epic-gantt"     element={<ProtectedRoute><Layout><SafeEpicGantt/></Layout></ProtectedRoute>}/>
      <Route path="/semantic-engine"  element={<ProtectedRoute><Layout><SafeSemanticEngine /></Layout></ProtectedRoute>} />
      <Route path="/resource-forecast" element={<ProtectedRoute><Layout><ResourceForecastPage /></Layout></ProtectedRoute>} />
      <Route path="/resource-scheduler" element={<ProtectedRoute><Layout><ResourceSchedulerPage /></Layout></ProtectedRoute>} />
      <Route path="/milestone-billing" element={<ProtectedRoute><Layout><MilestoneBillingPage /></Layout></ProtectedRoute>} />
      {/* Revisión 2026-11: cualquier usuario interno puede ser aprobador (rol, grupo, departamento, responsable, delegado). */}
      <Route path="/approvals" element={<ProtectedRoute><Layout><ApprovalsPage mode="inbox" /></Layout></ProtectedRoute>} />
      <Route path="/documents" element={<ProtectedRoute><Layout><DocumentsPage /></Layout></ProtectedRoute>} />
      <Route path="/ayuda" element={<ProtectedRoute><Layout><AyudaPage /></Layout></ProtectedRoute>} />
      <Route path="/ayuda/:pagina" element={<ProtectedRoute><Layout><AyudaPage /></Layout></ProtectedRoute>} />
      <Route path="/timer" element={<ProtectedRoute><Layout><TimerPage /></Layout></ProtectedRoute>} />
      <Route path="/gantt" element={<ProtectedRoute><Layout><SafeGantt /></Layout></ProtectedRoute>} />
      {/* Nuevas rutas top-level (sustituyen al antiguo /bi) */}
      {/* Motor analítico, F3 (29-11-2026): «Preguntar a los datos», «Métricas» y «Capa semántica». */}
      <Route path="/preguntar"       element={<ProtectedRoute><Layout><SafePreguntar /></Layout></ProtectedRoute>} />
      <Route path="/metricas"        element={<ProtectedRoute><Layout><SafeMetricas /></Layout></ProtectedRoute>} />
      <Route path="/metricas/catalogo" element={<ProtectedRoute><Layout><SafeCatalogoSemantico /></Layout></ProtectedRoute>} />
      <Route path="/lessons"         element={<ProtectedRoute><Layout><LeccionesPage /></Layout></ProtectedRoute>} />
      <Route path="/predictions"     element={<ProtectedRoute><Layout><SafePredictions    /></Layout></ProtectedRoute>} />
      <Route path="/data-platform"   element={<ProtectedRoute>     <Layout><SafeDataPlatform   /></Layout></ProtectedRoute>} />
      <Route path="/data-governance" element={<ProtectedRoute>     <Layout><SafeDataGovernance /></Layout></ProtectedRoute>} />
      <Route path="/projects/:id/analytics" element={<ProtectedRoute><Layout><SafeBIProjectDetail /></Layout></ProtectedRoute>} />
      <Route path="/subcontractors" element={<ProtectedRoute><Layout><SubcontractorsPage /></Layout></ProtectedRoute>} />
      <Route path="/supplier-portal" element={<ProtectedRoute><Layout><PortalDelProveedorPage /></Layout></ProtectedRoute>} />
      <Route path="/internal-clients" element={<ProtectedRoute><Layout><ClientesInternosPage /></Layout></ProtectedRoute>} />
      <Route path="/mi-departamento" element={<ProtectedRoute><Layout><MiDepartamentoPage /></Layout></ProtectedRoute>} />
      <Route path="/finance-dashboard"   element={<ProtectedRoute><Layout><SafeFinanceDashboard /></Layout></ProtectedRoute>} />
      <Route path="/team-dashboard"     element={<ProtectedRoute><Layout><SafeTeamDashboard /></Layout></ProtectedRoute>} />
      <Route path="/clients"             element={<ProtectedRoute><Layout><ClientsPage /></Layout></ProtectedRoute>} />
      <Route path="/alm"        element={<ProtectedRoute><Layout><ALMPage /></Layout></ProtectedRoute>} />
      <Route path="/alm/altas-y-bajas" element={<ProtectedRoute><Layout><ALMAltasBajasPage /></Layout></ProtectedRoute>} />
      <Route path="/my-equipment" element={<ProtectedRoute><Layout><MisEquiposPage /></Layout></ProtectedRoute>} />
      <Route path="/org-chart" element={<ProtectedRoute><Layout><OrgChartPage /></Layout></ProtectedRoute>} />
      <Route path="/okrs"                element={<ProtectedRoute><Layout><OKRsPage /></Layout></ProtectedRoute>} />
      <Route path="/performance-reviews" element={<ProtectedRoute><Layout><PerformanceReviewsPage /></Layout></ProtectedRoute>} />
      <Route path="/training"            element={<ProtectedRoute><Layout><TrainingPage /></Layout></ProtectedRoute>} />
      <Route path="/executive"           element={<ProtectedRoute><Layout><SafeBIPage /></Layout></ProtectedRoute>} />
      <Route path="/inbox"               element={<ProtectedRoute><Layout><InboxPage /></Layout></ProtectedRoute>} />
      <Route path="/raci"                element={<ProtectedRoute><Layout><RACIPage /></Layout></ProtectedRoute>} />
      <Route path="/changelog"           element={<ProtectedRoute><Layout><ChangelogPage /></Layout></ProtectedRoute>} />
      <Route path="/uat"                element={<ProtectedRoute><Layout><UATPage /></Layout></ProtectedRoute>} />
      <Route path="/intake/:token"      element={<IntakeFormPage />} />
      <Route path="/bpm" element={<ProtectedRoute><Layout><BPMPage /></Layout></ProtectedRoute>} />
      <Route path="/chat" element={<ProtectedRoute><Layout><ChatPage /></Layout></ProtectedRoute>} />
      <Route path="/chat/call/:callId" element={<ProtectedRoute><CallPage /></ProtectedRoute>} />
      {/* D-40 / PENDIENTE 34: TODAS las rutas antiguas → pantalla viva, una sola tabla (rutasAntiguas.ts). */}
      {RUTAS_ANTIGUAS.map((r) => (
        <Route key={r.desde} path={r.desde}
          element={r.conSesion
            ? <ProtectedRoute><RedireccionAntigua ruta={r} /></ProtectedRoute>
            : <RedireccionAntigua ruta={r} />} />
      ))}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
    </Suspense>
    </RouteScopedBoundary>
    </>
  )
}


export default function App() {
  // Toast/Confirm providers live in AppProviders (main.tsx). They were previously
  // duplicated here, creating a second parallel provider tree so AuthContext toasts
  // and component toasts landed in different containers.
  return (
    <ErrorBoundary>
      <AppShell>
        <OfflineBanner />
        <OfflineIndicator />
        <AppRoutes />
      </AppShell>
    </ErrorBoundary>
  )
}

function OfflineBanner() {
  const { isOnline, pendingCount } = useOfflineSync()
  const { t } = useAppLang()
  if (isOnline) return null
  return (
    <div
      role="status"
      aria-live="polite"
      className="app-banner-sin-conexion"
    >
      {t('offline_indicator.banner_offline')}
      {pendingCount > 0 && ` ${t('offline_indicator.banner_pending', { count: pendingCount })}`}
    </div>
  )
}
