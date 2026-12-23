/**
 * Limpieza de lo que queda en el navegador al cerrar sesión o cambiar de usuario (29-11-2026).
 *
 * Revisión multitenant 29-11-2026. Dos huecos medidos:
 *
 * - El service worker guardaba las respuestas de BI (`/api/v1/bi/`, OLAP, salud de
 *   proyectos) en la caché `contecflow-bi-api-v1` con la URL como única clave, sin
 *   usuario ni empresa, y las servía sin red: la persona siguiente en el mismo
 *   navegador (de otra empresa) recibía los KPI de la anterior. El SW ya no guarda
 *   respuestas de la API (`public/sw.js`); aquí se borra la caché que hubiera.
 * - El portal de clientes no vaciaba la caché de react-query al salir: el cliente
 *   siguiente en la misma pestaña veía las facturas, documentos y tickets del
 *   anterior durante el `gcTime` (5 min). Ahora emite `auth:session-cleared`, que
 *   vacía la caché (`main.tsx`), igual que la app de operadores.
 */

/** Caché del service worker con respuestas de BI (versiones anteriores de `public/sw.js`). */
export const CACHE_DE_API_DEL_SW = 'contecflow-bi-api-v1'

/** Borra las cachés del navegador con respuestas de la API. Nunca lanza. */
export async function borrarCachesDeApi(): Promise<void> {
  try {
    if (typeof caches !== 'undefined') await caches.delete(CACHE_DE_API_DEL_SW)
  } catch { /* accesorio: sin Cache Storage (modo privado, contexto no seguro) */ }
}

/** Vacía la caché de react-query (la escucha `main.tsx`). Nunca lanza. */
export function vaciarCacheDeConsultas(): void {
  try { window.dispatchEvent(new CustomEvent('auth:session-cleared')) } catch { /* accesorio: sin window */ }
}

/** Claves del portal de clientes ligadas a la persona (se borran al salir). */
export const CLAVES_DE_SESION_DEL_PORTAL: readonly string[] = [
  'client_user',     // versiones anteriores al PENDIENTE 150 (perfil de la persona)
  'portal_sesion',
  'portal_selected_project',
  'portal_ai_session_id',
]

/**
 * Claves locales ligadas a la empresa en la que se trabaja (30-11-2026): conversación del
 * asistente, último chat global y métricas de BI. Se borran al cambiar de empresa.
 */
export const CLAVES_LIGADAS_A_LA_EMPRESA: readonly string[] = [
  'nexusassist_last_conversation_id',
  'chat_global_last_conversation',
  'contecflow.bi.metricas_ci',
]

/**
 * Cambio de empresa del superadmin (empresa elegida, 30-11-2026; docs/seguridad/multitenant.md §5.1).
 * La persona es la misma, pero los datos son de otra empresa: fuera la caché de react-query, la de
 * la API del service worker, la copia offline de BI (su clave es persona + empresa de ficha, la misma
 * para todas las empresas elegidas) y las claves locales de la empresa anterior. Nunca lanza.
 */
export async function limpiarAlCambiarDeEmpresa(): Promise<void> {
  vaciarCacheDeConsultas()
  await borrarCachesDeApi()
  try {
    const { borrarCacheBi } = await import('../services/biOfflineDb')
    await borrarCacheBi()
  } catch { /* accesorio: sin IndexedDB */ }
  // 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): la copia local cifrada de auditorías sin conexión de la
  // empresa anterior (su base es por persona Y empresa; aun así, lo descargado se borra al cambiar).
  try {
    const { borrarAlSalir } = await import('../lib/auditorias/almacenSinConexion')
    await borrarAlSalir()
  } catch { /* accesorio: sin IndexedDB */ }
  for (const clave of CLAVES_LIGADAS_A_LA_EMPRESA) {
    try { localStorage.removeItem(clave) } catch { /* accesorio: almacenamiento bloqueado */ }
  }
}
