/**
 * Rutas antiguas que redirigen a la pantalla viva (D-40, docs/propuestas/DUPLICADOS.md, 30-11-2026).
 *
 * Antes eran 12 `<Route … element={<Navigate …/>}>` sueltos por `App.tsx`, cada uno con su comentario. Ahora
 * hay UNA tabla y `App.tsx` la pinta con un solo `map`. Se conservan todas (quitarlas rompe marcadores y
 * enlaces de correos antiguos). `conSesion`: la redirección pide sesión (`ProtectedRoute`) porque el
 * destino lo pedía y no se quiere revelar a quien no ha entrado.
 *
 * Fuera de la tabla, por necesitar lógica: las de Ajustes (`RedirigirAAjustes`, conservan query y hash; su
 * lista está en el registro de secciones de Ajustes), las de BI con parámetro (`/bi/:section`,
 * `/bi/project/:projectId`) y las del motor analítico D7, cuyo destino sale de `pages/analitica/rutas.ts`
 * (aquí se leen de allí, sin repetir el destino).
 */
import { DATA_EXPLORER_RETIRADO, REDIRECCIONES_D7, REPORT_BUILDER_RETIRADO } from './pages/analitica/rutas'

export interface RutaAntigua {
  desde: string
  hasta: string
  conSesion?: boolean
  /** Por qué existe (solo documentación). */
  motivo: string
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
  ...(REPORT_BUILDER_RETIRADO
    ? [{ desde: '/report-builder', hasta: REDIRECCIONES_D7['/report-builder'], conSesion: true, motivo: 'D4: generador único de informes' }]
    : []),
  ...(DATA_EXPLORER_RETIRADO
    ? [{ desde: '/data-explorer', hasta: REDIRECCIONES_D7['/data-explorer'], conSesion: true, motivo: 'D7: /preguntar desde F5' }]
    : []),
]
