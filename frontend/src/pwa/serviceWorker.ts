/**
 * Registro del ÚNICO service worker de la aplicación (`public/sw.js`, ámbito `/`).
 *
 * PENDIENTE 55 [A5] (docs/auditoria/55_SERVICE_WORKER.md): el chat registraba `/collab-sw.js` con el mismo ámbito y
 * los dos scripts se turnaban en el registro; con eventos en curso la versión nueva quedaba en espera y la navegación
 * siguiente se colgaba 30 s. Todos registran desde aquí y con la MISMA URL (cambiarla también cambia el script).
 * Los ajustes viajan en la URL (`sw.js` los lee de `self.location`).
 */
import { SW_ESPERA_NAVEGACION_MS, SW_MAX_ESTATICOS } from '../constants/timings'

export const SCRIPT_DEL_SERVICE_WORKER = '/sw.js'

export function urlDelServiceWorker(): string {
  const ajustes = new URLSearchParams({ espera: String(SW_ESPERA_NAVEGACION_MS), max: String(SW_MAX_ESTATICOS) })
  return `${SCRIPT_DEL_SERVICE_WORKER}?${ajustes.toString()}`
}

export function registrarServiceWorker(): Promise<ServiceWorkerRegistration> {
  return navigator.serviceWorker.register(urlDelServiceWorker(), { scope: '/' })
}
