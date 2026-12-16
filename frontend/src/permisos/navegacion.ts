/**
 * Matriz de permisos (19-11-2026): la ÚNICA declaración de qué capacidad abre
 * cada pantalla. La leen a la vez:
 *
 * - las rutas (`ProtectedRoute` en App.tsx busca aquí la de la ruta pedida;
 *   sin capacidad → a /403),
 * - el menú (`components/layout/Layout.tsx`: un elemento se ve si su `to`
 *   está permitido aquí),
 * - y la página de inicio tras entrar (`paginaDeInicio`).
 *
 * Antes las rutas llevaban `roles={[...]}` y el menú `roles: [...]`, escritos
 * a mano y en desacuerdo (p. ej. /lessons, /projects, /expenses, /documents).
 * Una ruta sin capacidad aquí la abre cualquier persona con sesión. El bloqueo
 * por módulo del rol personalizado (`blocked_routes`) se sigue aplicando aparte
 * (`canOpen`).
 *
 * Auditoría 22-11-2026 (M16), 23-11-2026: cada ruta pide la capacidad que exige
 * la API que carga (`app/core/capacidades.py` + guardas de los endpoints):
 * /bpm → `bpm.usar`, /agent-dashboard → `cmdb.gestionar`, /portfolio/intake →
 * `cartera.usar`; /reports se queda en `colaboracion.ver` (API abierta a
 * cualquiera con sesión).
 */
import { matchPath } from 'react-router-dom'
import type { Capacidad } from './capacidades'

export type RutaDeclarada = { patron: string; capacidad?: Capacidad }

const con = (capacidad: Capacidad | undefined, patrones: string[]): RutaDeclarada[] =>
  patrones.map(patron => ({ patron, capacidad }))

export const RUTAS: RutaDeclarada[] = [
  // Cualquiera con sesión (cada uno lo suyo; el servidor acota los datos).
  ...con(undefined, [
    '/', '/403', '/work-dashboard', '/tasks', '/time', '/imputar', '/timer', '/timesheets', '/absences', '/overtime',
    '/inbox', '/my-equipment', '/settings', '/settings/:seccion',
    // El manual (docs/MANUAL.md): cada página filtra por la capacidad de lo que explica.
    '/ayuda', '/ayuda/:pagina',
  ]),
  ...con('proyectos.ver', ['/projects', '/projects/:id']),
  ...con('colaboracion.ver', [
    '/chat', '/chat/call/:callId', '/calendar', '/wiki', '/search', '/approvals',
    '/skills', '/training',
    // 16-12-2026: cada persona interna abre SUS evaluaciones (el servidor acota); gestionar ciclos pide `evaluaciones.gestionar`.
    '/performance-reviews',
    // M16 (23-11-2026): /reports se queda aquí a propósito: su API (`/analytics/catalogue|query`) la abre
    // cualquiera con sesión y `colaboracion.ver` (internos) dice «…informes». La pestaña de programados
    // se ve solo con `informes.programar` (ReportsPage).
    '/reports',
  ]),
  // Gestor documental F3 (30-11-2026, docs/DOCUMENTOS.md §25): /documents pide la capacidad de su API (`documentos.ver`).
  ...con('documentos.ver', ['/documents']),
  // M16: la API del intake de cartera es `cartera.usar` (proponer) / `cartera.gestionar` (decidir).
  ...con('cartera.usar', ['/portfolio/intake']),
  ...con('gastos.ver', ['/expenses']),
  // Flujo de demanda (22-11-2026): «Mis solicitudes» es para cualquiera con sesión; las vistas de gestión las acota el servidor (demanda.ver).
  ...con(undefined, ['/demand']),
  ...con('proyectos.trabajo', [
    '/lessons', '/sprints', '/raci', '/changelog', '/uat', '/gantt', '/epic-gantt', '/epics', '/dependencies',
  ]),
  // Asistente de reuniones (19-11-2026): antes con `proyectos.trabajo`.
  ...con('reuniones.usar', ['/meetings-ai']),
  // «Mi cuaderno» (migración 202): cada persona con acceso a gestión (no el portal de clientes).
  ...con('cuaderno.usar', ['/notebook']),
  // Revisiones posteriores a la implantación (migración 206): las mías, todas (acotadas) e informes.
  ...con('pir.ver', ['/pir']),
  // Certificaciones (migración 212, docs/CERTIFICACIONES.md): panel, programas, matriz, auditorías y NIS2.
  ...con('certificaciones.ver', ['/certificaciones']),
  // PENDIENTE 75 (docs/FDE.md): «Mis cuentas» del FDE (escritorio, despliegues, valor, campo, agenda…). La gestión
  // (asignaciones, todas las cuentas, necesidades) la acota el servidor con `fde.gestionar`.
  ...con('fde.trabajo', ['/fde']),
  // PENDIENTE 76, bloques 5-7 (docs/portal/PORTAL_SERVICIO.md): el lado del equipo del portal de servicio. Cada ruta
  // pide la capacidad de su API: alertas (`/portal-alertas`), formación (`/formacion-portal`) y autoservicio.
  ...con('portal.alertas.gestionar', ['/portal-alertas']),
  ...con('formacion.gestionar', ['/formacion-portal']),
  ...con('clientes.gestionar', ['/portal-autoservicio']),
  // Auditorías (docs/AUDITORIAS.md): F1 formularios (§10); F2 (30-11-2026, §11) módulo en el menú (D1): bandeja,
  // lista, hallazgos y panel, y la ficha con el ejecutor. Lo que se puede hacer dentro lo acota el servidor.
  // PENDIENTE 37 (§17): la etiqueta QR del ámbito abre `/auditorias/qr/:codigo` (el ámbito y lo que hay por hacer).
  ...con('auditorias.ver', ['/auditorias', '/auditorias/:id', '/auditorias/formularios', '/auditorias/qr/:codigo']),
  // F4 (30-11-2026, §13): el ejecutor móvil sin conexión (lo de dentro lo acota el servidor al sincronizar).
  ...con('auditorias.ejecutar', ['/auditorias/:id/movil']),
  ...con('proyectos.panel', ['/projects-dashboard']),
  ...con('proyectos.gobierno', ['/deliverables', '/changes', '/risks', '/git', '/esign']),
  ...con('equipo.ver', ['/team-dashboard', '/resources/planning', '/alm/altas-y-bajas']),
  ...con('recursos.ver', ['/resources', '/capacity', '/org-chart', '/okrs']),
  ...con('recursos.prevision', ['/resource-forecast', '/resource-scheduler']),
  // M16: la API de procesos e instancias BPMN es `bpm.usar` (catálogo, bandeja) / `bpm.gestionar` (editar).
  ...con('bpm.usar', ['/bpm']),
  ...con('finanzas.ver', [
    '/finance-dashboard', '/clients', '/pipeline', '/contracts', '/invoices', '/milestone-billing', '/profitability',
    '/revenue', '/budgets', '/scenarios', '/nps', '/client-portal',
  ]),
  // Proveedores (migración 191): la ficha la ven los gestores (`proveedores.ver`, como
  // `/api/v1/suppliers`), no solo finanzas; el portal, los externos contacto de su proveedor.
  ...con('proveedores.ver', ['/subcontractors']),
  ...con('proveedores.portal', ['/supplier-portal']),
  // Clientes internos (22-11-2026): cuadro de dirección y cargos (gestión) y portal «Mi departamento».
  ...con('interno.gestionar', ['/internal-clients']),
  ...con('interno.portal', ['/mi-departamento']),
  ...con('soporte.panel', ['/support-dashboard']),
  ...con('sd.ver', ['/service-desk']),
  ...con('sd.disenar_flujos', ['/sd/workflow-designer']),
  ...con('cmdb.ver', ['/cmdb']),
  // M16: `GET /cmdb/agent-dashboard/{id}` exige `cmdb.gestionar`; con `cmdb.ver` la pantalla abría y daba 403.
  ...con('cmdb.gestionar', ['/agent-dashboard']),
  ...con('alm.ver', ['/alm']),
  ...con('analitica.ver', [
    '/executive', '/predictions', '/evm', '/portfolio', '/sprint-charts',
    '/cumulative-flow', '/risk-scores', '/projects/:id/analytics',
  ]),
  // Motor analítico, F3 (29-11-2026; docs/MOTOR_ANALITICO.md §8 y §12): cada pantalla pide la capacidad de su API.
  ...con('analitica.preguntar', ['/preguntar']),
  ...con('analitica.metricas', ['/metricas']),
  ...con('analitica.catalogo', ['/metricas/catalogo']),
  // D4 (30-11-2026): generador único de informes (`/analitica/informes`: `informes.usar` + `analitica.metricas`,
  // que la pantalla comprueba). (`/report-builder` se retiró el 08-12-2026.)
  // 01-12-2026: la redirección no es una ruta protegida (rutasAntiguas.ts): no se declara aquí.
  ...con('informes.usar', ['/informes']),
  ...con('alertas.ver', ['/alerts']),
  ...con('exportar.ver', ['/exports']),
  ...con('datos.plataforma', ['/data-platform', '/data-governance']),
  ...con('automatizacion.gestionar', ['/automations']),
  ...con('ia.ver', ['/nexus-agent', '/oracle', '/contracts-ai', '/sprint-planning']),
  ...con('ia.asignacion', ['/semantic-engine']),
  // 01-12-2026: `/chat/admin` es una redirección (rutasAntiguas.ts) a Ajustes, que comprueba su sección.
]

/** La declaración de una ruta concreta (`/projects/7/analytics`), o undefined si no está declarada. */
export function rutaDeclarada(ruta: string): RutaDeclarada | undefined {
  const limpia = ruta.split(/[?#]/)[0]
  // PENDIENTE 72 (11-12-2026): el menú pregunta por cada entrada en cada render y `matchPath` compila una
  // expresión regular por patrón y llamada: medido ~215 ms de CPU del enrutador al abrir `/tasks`. `RUTAS` es fija,
  // así que la respuesta por ruta también; se recuerda (las rutas distintas son las del menú y las visitadas).
  if (RESUELTAS.has(limpia)) return RESUELTAS.get(limpia)
  const r = RUTAS.find(d => matchPath({ path: d.patron, end: true }, limpia))
  // Las rutas con ids (`/projects/7/analytics`) son una entrada cada una: tope para una sesión muy larga.
  if (RESUELTAS.size >= RESUELTAS_MAXIMO) RESUELTAS.clear()
  RESUELTAS.set(limpia, r)
  return r
}

const RESUELTAS = new Map<string, RutaDeclarada | undefined>()
const RESUELTAS_MAXIMO = 2000

type Puede = (capacidad: Capacidad) => boolean

/**
 * ¿Abre esta persona la ruta? Declarada: según su capacidad. No declarada:
 * `noDeclarada` (las rutas protegidas de App.tsx están todas declaradas; lo
 * comprueba `permisos.test.ts`).
 */
export function puedeAbrir(ruta: string, puede: Puede, noDeclarada = false): boolean {
  const r = rutaDeclarada(ruta)
  if (!r) return noDeclarada
  return !r.capacidad || puede(r.capacidad)
}

/**
 * Página de inicio tras entrar: salud del portfolio para quien la ve (dirección,
 * PM, jefe de equipo), capacidad del equipo para quien gestiona personas (RRHH),
 * «Mi día» para el resto (empleado, externo).
 */
export function paginaDeInicio(puede: Puede): string {
  if (puede('proyectos.panel')) return '/projects-dashboard'
  if (puede('equipo.ver')) return '/team-dashboard'
  return '/work-dashboard'
}
