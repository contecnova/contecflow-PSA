/**
 * Rutas antiguas que redirigen a la pantalla viva (D-40, docs/propuestas/DUPLICADOS.md, 30-11-2026).
 *
 * Antes eran 12 `<Route … element={<Navigate …/>}>` sueltos por `App.tsx`, cada uno con su comentario. Ahora
 * hay UNA tabla y `App.tsx` la pinta con un solo `map`. Se conservan (quitarlas rompe marcadores y
 * enlaces de correos antiguos), salvo las que se anunciaron por una sola versión. `conSesion`: la redirección pide sesión (`ProtectedRoute`) porque el
 * destino lo pedía y no se quiere revelar a quien no ha entrado.
 *
 * 09-12-2026 (PENDIENTE 34): TODAS las redirecciones están aquí, también las que antes iban aparte en `App.tsx`:
 * - las de Ajustes (19; su lista sigue en el registro de secciones `SECCIONES_DE_AJUSTES`, de donde se generan)
 *   con `conservarConsulta` (`/enterprise?tab=sso` → `/settings/enterprise?tab=sso`, y el `#`);
 * - las de BI con parámetro: `/bi/<sección>` (una entrada por sección conocida y `/bi/:section` para el resto) y
 *   `/bi/project/:projectId`, con el parámetro sustituido en `hasta`.
 * Las del motor analítico D7 leen su destino de `pages/analitica/rutas.ts`, sin repetirlo.
 * `App.tsx` las pinta todas con un solo componente (`RedireccionAntigua`).
 */
import { REDIRECCIONES_D7 } from './pages/analitica/rutas'
import { SECCIONES_DE_AJUSTES } from './pages/settings/catalogoDeAjustes'

export interface RutaAntigua {
  desde: string
  hasta: string
  conSesion?: boolean
  /** Conserva `?consulta` y `#ancla` de la URL antigua (las de Ajustes). */
  conservarConsulta?: boolean
  /** Por qué existe (solo documentación). */
  motivo: string
}

/** Secciones del antiguo `/bi/<sección>` y su pantalla de hoy; cualquier otra va a `/executive`. */
const BI_POR_SECCION: Record<string, string> = {
  // F5 (29-11-2026): el explorador se retiró; lo que hacía está en `/preguntar` (D7).
  explore: '/preguntar',
  analytics: '/preguntar',
  intelligence: '/predictions',
  data: '/data-platform',
  'data-sources': '/data-platform',
  govern: '/data-governance',
  governance: '/data-governance',
  collaboration: '/data-governance',
  dashboard: '/executive',
  hub: '/executive',
}

function biConSeccion(): RutaAntigua[] {
  const motivo = 'el antiguo /bi/<sección> pasó a rutas de primer nivel'
  return [
    ...Object.entries(BI_POR_SECCION).map(([seccion, hasta]) => ({ desde: `/bi/${seccion}`, hasta, motivo })),
    { desde: '/bi/:section', hasta: '/executive', motivo: `${motivo} (sección desconocida)` },
  ]
}

export const RUTAS_ANTIGUAS: RutaAntigua[] = [
  { desde: '/settings/workflows', hasta: '/settings/project-workflows', motivo: 'flujos de proyecto en Ajustes' },
  { desde: '/workflows', hasta: '/settings/project-workflows', motivo: 'flujos de proyecto en Ajustes' },
  { desde: '/fts-search', hasta: '/search', motivo: 'auditoría 2026-11 #45: la búsqueda de texto completo está en /search' },
  { desde: '/wiki-tags', hasta: '/wiki', motivo: 'auditoría 2026-11 #45: las etiquetas de la wiki viven en /wiki' },
  { desde: '/kanban-advanced', hasta: '/tasks?view=kanban', motivo: 'revisión 2026-11: Kanban es la vista de Tareas' },
  { desde: '/mentions', hasta: '/inbox?tab=mentions', motivo: 'las menciones viven en la bandeja' },
  { desde: '/notifications', hasta: '/inbox?tab=notifications', motivo: 'las notificaciones viven en la bandeja' },
  { desde: '/bi', hasta: '/executive', motivo: 'el antiguo /bi pasó a rutas de primer nivel' },
  { desde: '/chat/admin', hasta: '/settings/chat-admin', conSesion: true, motivo: 'administración del chat en Ajustes' },
  { desde: '/ask-company', hasta: REDIRECCIONES_D7['/ask-company'], motivo: 'D7: pantalla externa retirada en F0' },
  // `/report-builder` y `/data-explorer` se retiraron el 08-12-2026 (PENDIENTE 33), tras una versión redirigiendo.
  ...biConSeccion(),
  { desde: '/bi/project/:projectId', hasta: '/projects/:projectId/analytics', motivo: 'la analítica de un proyecto vive en su ficha' },
  ...SECCIONES_DE_AJUSTES.filter((s) => s.rutaAntigua).map((s) => ({
    desde: s.rutaAntigua as string, hasta: `/settings/${s.id}`, conservarConsulta: true,
    motivo: '18-11-2026: la configuración vive en /settings/<sección>',
  })),
]

/** Sustituye `:parametro` en `hasta` y, si toca, añade la consulta y el ancla de la URL antigua. */
export function destinoDe(ruta: RutaAntigua, params: Record<string, string | undefined>,
  search = '', hash = ''): string {
  const destino = ruta.hasta.replace(/:([A-Za-z_]\w*)/g, (_, k: string) => encodeURIComponent(params[k] ?? ''))
  return ruta.conservarConsulta ? `${destino}${search}${hash}` : destino
}
