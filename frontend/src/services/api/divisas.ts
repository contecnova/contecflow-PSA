/**
 * services/api/divisas.ts — Configuración → Divisas (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md).
 * Estado de los tipos del BCE (última actualización y aviso de tipos antiguos), «Actualizar ahora»,
 * «Cargar histórico» (eurofxref-hist.xml, gratuito) y la tabla de tipos con buscador.
 * El interceptor de `_core` ya desenvuelve `{ data }`.
 */
import api from './_core'

export interface EstadoDeDivisas {
  ultima_fecha: string | null; primera_fecha: string | null; actualizado_en: string | null
  filas: number; monedas: number; dias_sin_actualizar: number | null; dias_aviso: number
  antiguos: boolean; actualizacion_automatica: boolean
}
export interface FilaDeTipo { clave: string; de: string; a: string; tipo: number; fecha: string; origen: string; propio: boolean }
export interface PaginaDeTipos { total: number; pagina: number; por_pagina: number; items: FilaDeTipo[] }
/** Respuesta de una carga: hecha aquí (con su recuento) o en cola del worker. */
export interface ResultadoDeCarga { ok?: boolean; status?: string; dias?: number; insertados?: number; upserted?: number; date?: string }

export const divisasApi = {
  estado: () => api.get<EstadoDeDivisas>('/currency/estado').then(r => r.data),
  tipos: (q: string, pagina: number, porPagina: number) =>
    api.get<PaginaDeTipos>('/currency/tipos', { params: { q, pagina, por_pagina: porPagina } }).then(r => r.data),
  actualizar: () => api.post<ResultadoDeCarga>('/currency/sync-ecb', null, { params: { force: true } }).then(r => r.data),
  cargarHistorico: (desde?: string) =>
    api.post<ResultadoDeCarga>('/currency/cargar-historico', null, { params: desde ? { desde } : {} }).then(r => r.data),
}
