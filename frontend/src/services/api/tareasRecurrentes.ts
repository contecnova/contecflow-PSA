/**
 * services/api/tareasRecurrentes.ts — reglas de tareas que se repiten (PENDIENTE 90).
 * Las frecuencias las da el servidor (`/options`, leídas de su enumerado): la pantalla no las escribe.
 * El interceptor de `_core` ya desenvuelve `{ data, meta }`: `r.data` es el contenido.
 */
import api from './_core'

export interface TareaRecurrente {
  id: string
  project_id: string; project_code: string; project_name: string
  title: string; description?: string | null
  freq: string; interval_days: number; weekday_mask?: number | null
  start_date: string; end_date?: string | null; last_generated?: string | null; next_date?: string | null
  is_active: boolean; priority: string
  assignee_id?: string | null; assignee_name?: string | null; due_offset_days: number
  estimated_hours?: number | null; story_points?: number | null
}

export interface TareaRecurrenteIn {
  project_id: string; title: string; description?: string | null; priority: string
  assignee_id?: string | null; estimated_hours?: number | null; story_points?: number | null
  freq: string; interval_days: number; weekday_mask?: number | null
  start_date: string; end_date?: string | null; due_offset_days: number; is_active: boolean
}

const BASE = '/activity/recurring-tasks'
const D = <T,>(p: Promise<{ data: unknown }>) => p.then(r => r.data as T)
const lista = (d: unknown) => (Array.isArray(d) ? d : ((d as { items?: unknown[] })?.items ?? [])) as TareaRecurrente[]

export const tareasRecurrentesApi = {
  opciones: () => D<{ freqs: string[] }>(api.get(`${BASE}/options`)),
  listar: (params: { project_id?: string }) => api.get(BASE, { params }).then(r => lista(r.data)),
  crear: (body: TareaRecurrenteIn) => D<{ id: string; title: string }>(api.post(BASE, body)),
  editar: (id: string, body: TareaRecurrenteIn) => D<{ ok: boolean }>(api.patch(`/activity/recurring-tasks/${id}`, body)),
  borrar: (id: string) => D<{ ok: boolean }>(api.delete(`/activity/recurring-tasks/${id}`)),
}
