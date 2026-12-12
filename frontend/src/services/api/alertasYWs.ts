// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosResponse } from 'axios'
import type { ConfirmacionOk, TicketDeWebSocket } from './tipos-alm'
import type { Alerta, EjecucionDeAlertas } from './tipos-documentos'
import api, { type PathId, type QueryParams } from './_core'

export const alertsApi = {
  list:     (params?: QueryParams): Promise<AxiosResponse<Alerta[]>> => api.get('/alerts', { params }),
  run:      (): Promise<AxiosResponse<EjecucionDeAlertas>> => api.post('/alerts/run'),
  read:     (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.patch(`/alerts/${id}/read`),
  resolve:  (id: PathId): Promise<AxiosResponse<ConfirmacionOk>> => api.patch(`/alerts/${id}/resolve`),
}
// ── WebSocket Ticket ──────────────────────────────────────────────────────────
export const wsApi = {
  ticket: (): Promise<AxiosResponse<TicketDeWebSocket>> => api.get('/ws/ticket'),
}
