/**
 * Índice del manual (16-12-2026, PENDIENTE 82; docs/MANUAL.md): qué páginas hay, para quién y qué pantallas explican.
 *
 * - `capacidad`: quién ve la página (la misma matriz de permisos que las pantallas). Sin ella, cualquiera con sesión.
 * - `rutas`: pantallas que explica: el botón «Ayuda» de la barra abre la página de la pantalla en la que se está.
 * - `portal`: escrita para el cliente; secciones del portal que explica. Él la abre en `/portal/ayuda`, sin sesión.
 * El texto está en `contenido/<idioma>/<id>.md`; el castellano es la fuente.
 */
import { matchPath } from 'react-router-dom'
import type { Capacidad } from '../permisos/capacidades'

export type PaginaDelManual = { id: string; capacidad?: Capacidad; rutas?: string[]; portal?: string[] }
export type SeccionDelManual = { id: string; paginas: PaginaDelManual[] }

export const MANUAL: SeccionDelManual[] = [
  { id: 'empezar', paginas: [
    { id: 'empezar-entrar', rutas: ['/'] },
    { id: 'mi-dia-y-avisos', rutas: ['/work-dashboard', '/inbox'] },
    { id: 'mi-cuenta', rutas: ['/settings/mfa'] },
  ] },
  { id: 'flujos', paginas: [
    { id: 'flujo-oportunidad-a-cobro', capacidad: 'finanzas.ver' },
    { id: 'flujo-gasto-a-reembolso', capacidad: 'gastos.ver' },
    { id: 'flujo-ticket-resuelto', capacidad: 'sd.ver' },
    { id: 'flujo-idea-a-proyecto' },
    { id: 'flujo-persona-nueva', capacidad: 'equipo.ver' },
    { id: 'flujo-cierre-de-mes', capacidad: 'finanzas.ver' },
  ] },
  { id: 'trabajador', paginas: [
    { id: 'registrar-horas', rutas: ['/time', '/imputar', '/timer', '/timesheets'] },
    { id: 'tareas', rutas: ['/tasks'] },
    { id: 'gastos', capacidad: 'gastos.ver', rutas: ['/expenses'] },
    { id: 'ausencias-y-horas-extra', rutas: ['/absences', '/overtime'] },
    { id: 'aprobaciones', capacidad: 'colaboracion.ver', rutas: ['/approvals'] },
    { id: 'solicitudes', rutas: ['/demand'] },
    { id: 'reuniones-y-calendario', capacidad: 'reuniones.usar', rutas: [
      '/meetings-ai', '/calendar', '/chat/call/:callId',
    ] },
    { id: 'chat', capacidad: 'colaboracion.ver', rutas: ['/chat'] },
    { id: 'documentos-y-wiki', capacidad: 'documentos.ver', rutas: ['/documents', '/wiki', '/search'] },
    { id: 'cuaderno', capacidad: 'cuaderno.usar', rutas: ['/notebook'] },
    { id: 'formacion-y-habilidades', capacidad: 'colaboracion.ver', rutas: ['/skills', '/training'] },
    { id: 'mis-equipos', rutas: ['/my-equipment'] },
  ] },
  { id: 'proyectos', paginas: [
    { id: 'proyectos', capacidad: 'proyectos.ver', rutas: ['/projects-dashboard', '/projects', '/projects/:id'] },
    { id: 'planificar-el-trabajo', capacidad: 'proyectos.trabajo', rutas: [
      '/epics', '/sprints', '/gantt', '/epic-gantt', '/dependencies', '/sprint-planning',
    ] },
    { id: 'cambios-riesgos-y-entregables', capacidad: 'proyectos.gobierno', rutas: [
      '/changes', '/risks', '/deliverables', '/raci',
    ] },
    { id: 'firma-electronica', capacidad: 'proyectos.gobierno', rutas: ['/esign'] },
    { id: 'pruebas-y-versiones', capacidad: 'proyectos.trabajo', rutas: ['/uat', '/changelog', '/git'] },
    { id: 'lecciones-y-pir', capacidad: 'proyectos.trabajo', rutas: ['/lessons', '/pir'] },
    { id: 'cuentas-en-cliente', capacidad: 'fde.trabajo', rutas: ['/fde'] },
  ] },
  { id: 'equipo', paginas: [
    { id: 'equipo-y-capacidad', capacidad: 'equipo.ver', rutas: [
      '/team-dashboard', '/resources', '/resources/planning', '/capacity',
    ] },
    { id: 'prevision-de-personas', capacidad: 'equipo.ver', rutas: [
      '/resource-forecast', '/resource-scheduler', '/semantic-engine',
    ] },
    { id: 'objetivos-y-evaluaciones', capacidad: 'colaboracion.ver', rutas: [
      '/org-chart', '/okrs', '/performance-reviews',
    ] },
  ] },
  { id: 'negocio', paginas: [
    { id: 'clientes', capacidad: 'finanzas.ver', rutas: ['/clients', '/nps'] },
    { id: 'oportunidades-y-contratos', capacidad: 'finanzas.ver', rutas: [
      '/pipeline', '/contracts', '/contracts-ai',
    ] },
    { id: 'facturas-y-cobros', capacidad: 'finanzas.ver', rutas: ['/invoices', '/milestone-billing'] },
    { id: 'presupuestos-y-rentabilidad', capacidad: 'finanzas.ver', rutas: [
      '/finance-dashboard', '/budgets', '/profitability', '/revenue', '/scenarios',
    ] },
    { id: 'proveedores', capacidad: 'proveedores.ver', rutas: ['/subcontractors'] },
    { id: 'clientes-internos', capacidad: 'interno.gestionar', rutas: ['/internal-clients'] },
    { id: 'gestionar-el-portal', capacidad: 'clientes.gestionar', rutas: [
      '/client-portal', '/portal-alertas', '/formacion-portal', '/portal-autoservicio',
    ] },
  ] },
  { id: 'soporte', paginas: [
    { id: 'tickets', capacidad: 'sd.ver', rutas: ['/service-desk', '/support-dashboard'] },
    { id: 'cambios-problemas-y-conocimiento', capacidad: 'sd.ver' },
    { id: 'inventario-cmdb', capacidad: 'cmdb.ver', rutas: ['/cmdb', '/agent-dashboard'] },
    { id: 'activos-y-licencias', capacidad: 'equipo.ver', rutas: ['/alm', '/alm/altas-y-bajas'] },
  ] },
  { id: 'analisis', paginas: [
    { id: 'informes', capacidad: 'colaboracion.ver', rutas: ['/reports', '/informes', '/exports'] },
    { id: 'preguntar-y-metricas', capacidad: 'analitica.preguntar', rutas: [
      '/preguntar', '/metricas', '/metricas/catalogo',
    ] },
    { id: 'cartera', capacidad: 'analitica.ver', rutas: ['/executive', '/portfolio', '/portfolio/intake'] },
    { id: 'salud-de-los-proyectos', capacidad: 'analitica.ver', rutas: [
      '/evm', '/sprint-charts', '/cumulative-flow', '/risk-scores', '/predictions', '/alerts',
      '/projects/:id/analytics',
    ] },
    { id: 'plataforma-de-datos', capacidad: 'datos.plataforma', rutas: ['/data-platform', '/data-governance'] },
  ] },
  { id: 'cumplimiento', paginas: [
    { id: 'auditorias', capacidad: 'auditorias.ver', rutas: [
      '/auditorias', '/auditorias/:id', '/auditorias/formularios',
    ] },
    { id: 'auditar-en-campo', capacidad: 'auditorias.ejecutar', rutas: [
      '/auditorias/:id/movil', '/auditorias/qr/:codigo',
    ] },
    { id: 'certificaciones', capacidad: 'certificaciones.ver', rutas: ['/certificaciones'] },
  ] },
  { id: 'ia', paginas: [
    { id: 'asistentes-de-ia', capacidad: 'ia.ver', rutas: ['/nexus-agent', '/oracle'] },
    { id: 'automatizaciones-y-procesos', capacidad: 'bpm.usar', rutas: ['/automations', '/bpm'] },
  ] },
  { id: 'externos', paginas: [
    { id: 'trabajar-como-externo' },
    { id: 'portal-del-proveedor', capacidad: 'proveedores.portal', rutas: ['/supplier-portal'] },
    { id: 'mi-departamento', capacidad: 'interno.portal', rutas: ['/mi-departamento'] },
  ] },
  { id: 'portal', paginas: [
    { id: 'portal-entrar', capacidad: 'finanzas.ver', portal: ['dashboard', 'valor', 'notifications', 'profile'] },
    { id: 'portal-proyecto', capacidad: 'finanzas.ver', portal: ['roadmap', 'proyecto', 'uat', 'aprobaciones', 'requests', 'votaciones', 'reuniones'] },
    { id: 'portal-soporte', capacidad: 'finanzas.ver', portal: ['support', 'messages', 'estado', 'alertas'] },
    { id: 'portal-documentos-y-facturas', capacidad: 'finanzas.ver', portal: ['documents', 'wiki', 'documentacion', 'formacion', 'invoices'] },
    { id: 'portal-mi-empresa', capacidad: 'finanzas.ver', portal: ['autoservicio', 'integraciones', 'cumplimiento', 'surveys', 'autoevaluaciones'] },
  ] },
  { id: 'administracion', paginas: [
    // PENDIENTE 98: importar desde Excel; el botón está en la lista de cada ficha. PENDIENTE 99: también las horas y
    // los gastos propios (cualquiera con sesión), así que la página es para todos. Antes: capacidad 'proyectos.dirigir'.
    { id: 'importar-desde-excel' },
    { id: 'admin-empresa', capacidad: 'org.administrar', rutas: [
      '/settings/setup', '/settings/general', '/settings/branding', '/settings/offices', '/settings/depts',
      '/settings/numbering', '/settings/documentos', '/settings/almacenamiento', '/settings',
      '/settings/:seccion',
    ] },
    { id: 'admin-personas-y-permisos', capacidad: 'personas.config', rutas: [
      '/settings/users', '/settings/roles', '/settings/menu-por-defecto', '/settings/ausencias',
      '/settings/vacations', '/settings/horas-extra', '/settings/cuaderno',
    ] },
    { id: 'admin-proyectos', capacidad: 'proyectos.config', rutas: [
      '/settings/catalogos', '/settings/project-templates', '/settings/issue-types',
      '/settings/project-workflows', '/settings/custom-fields', '/settings/project-permissions',
      '/settings/cartera', '/settings/pir',
    ] },
    { id: 'admin-service-desk', capacidad: 'sd.config', rutas: [
      '/settings/sd', '/settings/sla-calendars', '/settings/sd-workflows', '/settings/sd-agente',
      '/settings/sd-autorresolucion', '/settings/sd-voz', '/settings/sd-cambios-estandar',
      '/settings/cmdb-software', '/sd/workflow-designer',
    ] },
    { id: 'admin-finanzas', capacidad: 'tarifas.config', rutas: [
      '/settings/rates', '/settings/cierre-de-periodos', '/settings/divisas', '/settings/user-costs',
      '/settings/proveedores', '/settings/clientes-internos', '/settings/propuestas',
    ] },
    { id: 'admin-aprobaciones-y-politicas', capacidad: 'org.administrar', rutas: [
      '/settings/approval-workflows', '/settings/policies', '/settings/demanda',
    ] },
    { id: 'admin-ia-e-idiomas', capacidad: 'org.administrar', rutas: [
      '/settings/ai-hub', '/settings/ai-governance', '/settings/idiomas', '/settings/traduccion',
      '/settings/ia-asignacion', '/settings/reuniones',
    ] },
    { id: 'admin-integraciones', capacidad: 'integraciones.desarrollo', rutas: [
      '/settings/integrations', '/settings/esign', '/settings/alm-fuentes', '/settings/m365',
      '/settings/m365-informes', '/settings/git', '/settings/jira', '/settings/enterprise',
      '/settings/webhook-log', '/settings/developer', '/settings/mcp', '/settings/ticket-a-pr',
      '/settings/import', '/settings/bi-incrustacion',
    ] },
    { id: 'admin-seguridad', capacidad: 'org.administrar', rutas: [
      '/settings/seguridad-cuentas', '/settings/recertificacion', '/settings/grc', '/settings/certificaciones',
      '/settings/elevaciones', '/settings/clasificacion', '/settings/cifrado', '/settings/chat-admin',
    ] },
    { id: 'admin-portal', capacidad: 'portal.formularios', rutas: [
      '/settings/public-forms', '/settings/portal-translations', '/settings/portal-chat',
    ] },
    { id: 'admin-sistema', capacidad: 'org.administrar', rutas: [
      '/settings/alert-config', '/settings/metrics', '/settings/runtime-flags', '/settings/log-level',
      '/settings/system-state',
    ] },
    { id: 'plataforma-empresas', capacidad: 'plataforma.empresas', rutas: [
      '/settings/organizations', '/settings/actualizaciones',
    ] },
    { id: 'instalar-y-mantener', capacidad: 'plataforma.actualizaciones' },
  ] },
]

type Filtro = (p: PaginaDelManual) => boolean

/** El índice con las páginas que cumplen `ver`, sin secciones vacías. */
export const indiceVisible = (ver: Filtro): SeccionDelManual[] =>
  MANUAL.map(s => ({ ...s, paginas: s.paginas.filter(ver) })).filter(s => s.paginas.length > 0)

/** La página que explica una pantalla, entre las que la persona puede ver. Gana la ruta exacta (`/settings/users`)
 *  sobre la que lleva variables (`/settings/:seccion`). */
export function paginaDeLaRuta(ruta: string, ver: Filtro): string | undefined {
  const paginas = MANUAL.flatMap(s => s.paginas).filter(ver)
  const exacta = paginas.find(p => p.rutas?.includes(ruta))
  return (exacta ?? paginas.find(p => p.rutas?.some(r => matchPath({ path: r, end: true }, ruta))))?.id
}

/** La página que explica una sección del portal de clientes. */
export const paginaDelPortal = (seccion: string): string | undefined =>
  MANUAL.flatMap(s => s.paginas).find(p => p.portal?.includes(seccion))?.id
