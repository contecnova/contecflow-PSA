// Dividido desde `_core.ts` (PENDIENTE 72, propuesta G): cliente por dominio, cargable aparte del arranque.
import type { AxiosRequestConfig, AxiosResponse } from 'axios'
import type { DisponibilidadDeRecursos, MapaDeCarga, ProyeccionDePersona, ResumenDeCapacidad } from './tipos-personas'
import type { AnalisisDeContratoIa, AnalisisDelOraculo, BorradorDeFacturaDesdePartes, CargaDePresetsDePais, CierreAsc606, ConfigDeFirma, ContratoAsc606, ContratoDeServicio, ContratoIa, ContratoIaDetalle, CobrosDeFactura, DatosDeRecurrente, EntradaAsc606, EntradaAsc606DelDiario, EscenarioCreado, EscenarioDetalle, EscenarioResumen, EstadoDeSincronizacionContable, Factura, FacturaRecurrente, FinOk, FinOkConMensaje, Gasto, GastosDelEquipo, HitoConMensaje, HitoDeFacturacion, HitoDeRentabilidad, HitoFacturado, HitoPendiente, NuevaRectificativa, NuevoCobro, ObligacionAsc606, OpcionesDeRecurrentes, OrdenDeTrabajoCreada, PanelAsc606, PerfilDeCoste, PrediccionDelOraculo, PresetDePais, ReciboEscaneado, ReconocimientoMensual, RentabilidadCalculada, RentabilidadDetallada, ResultadoDeEscenario, ResultadoSmartMatch, ResumenDeCostes, ResumenDeFacturas, ResumenDeRentabilidad, RevisionDeGasto, SincronizacionContableEnLote, TablaDeTarifas, TarifaEfectiva, TarifaEntrada, TarifaExcepcion, TipoDeCambio, TipoDeCambioGuardado } from './tipos-finanzas'
import api, { type PathId, type QueryParams } from './_core'

// ── Rate Cards ────────────────────────────────────────────────────────────────
export const rateCardsApi = {
  list:            (): Promise<AxiosResponse<TablaDeTarifas[]>> => api.get('/rate-cards'),
  get:             (id: PathId): Promise<AxiosResponse<TablaDeTarifas>> => api.get(`/rate-cards/${id}`),
  create:          (d: unknown): Promise<AxiosResponse<TablaDeTarifas>> => api.post('/rate-cards', d),
  update:          (id: PathId, d: unknown): Promise<AxiosResponse<TablaDeTarifas>> => api.patch(`/rate-cards/${id}`, d),
  delete:          (id: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/rate-cards/${id}`),
  duplicate:       (id: PathId, d: unknown): Promise<AxiosResponse<TablaDeTarifas>> => api.post(`/rate-cards/${id}/duplicate`, d),
  addEntry:        (id: PathId, d: unknown): Promise<AxiosResponse<TarifaEntrada>> => api.post(`/rate-cards/${id}/entries`, d),
  updateEntry:     (id: PathId,eid: PathId,d: unknown): Promise<AxiosResponse<TarifaEntrada>> => api.patch(`/rate-cards/${id}/entries/${eid}`, d),
  deleteEntry:     (id: PathId,eid: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/rate-cards/${id}/entries/${eid}`),
  addOverride:     (id: PathId, d: unknown): Promise<AxiosResponse<TarifaExcepcion>> => api.post(`/rate-cards/${id}/overrides`, d),
  deleteOverride:  (id: PathId, oid: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/rate-cards/${id}/overrides/${oid}`),
  effectiveRate:   (params?: QueryParams): Promise<AxiosResponse<TarifaEfectiva>> => api.get('/rate-cards/effective', { params }),
}
// ── Milestones (SOW flow) ─────────────────────────────────────────────────────
export const milestonesApi = {
  list:            (projectId: PathId): Promise<AxiosResponse<HitoDeFacturacion[]>> => api.get(`/milestones/project/${projectId}`),
  create:          (pid: PathId, d: unknown): Promise<AxiosResponse<HitoDeFacturacion>> => api.post(`/milestones/project/${pid}`, d),
  update:          (id: PathId, d: unknown): Promise<AxiosResponse<HitoDeFacturacion>> => api.patch(`/milestones/${id}`, d),
  delete:          (id: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/milestones/${id}`),
  complete:        (id: PathId): Promise<AxiosResponse<HitoDeFacturacion>> => api.post(`/milestones/${id}/complete`),
  uncomplete:      (id: PathId): Promise<AxiosResponse<HitoDeFacturacion>> => api.post(`/milestones/${id}/uncomplete`),
  requestApproval: (id: PathId, d: unknown): Promise<AxiosResponse<HitoConMensaje>> => api.post(`/milestones/${id}/request-approval`, d || {}),
  approve:         (id: PathId, d: unknown): Promise<AxiosResponse<HitoConMensaje>> => api.post(`/milestones/${id}/approve`, d),
  generateInvoice: (id: PathId): Promise<AxiosResponse<HitoFacturado>> => api.post(`/milestones/${id}/generate-invoice`),
  dashboard:       (): Promise<AxiosResponse<HitoPendiente[]>> => api.get('/milestones/dashboard/pending'),
}
// ── Resource Forecast ─────────────────────────────────────────────────────────
export const forecastApi = {
  heatmap:      (params?: QueryParams): Promise<AxiosResponse<MapaDeCarga>> => api.get('/resource-forecast/weeks',        { params }),
  userDetail:   (uid: PathId, p: QueryParams): Promise<AxiosResponse<ProyeccionDePersona>> => api.get(`/resource-forecast/users/${uid}`, { params: p }),
  availability: (params?: QueryParams): Promise<AxiosResponse<DisponibilidadDeRecursos>> => api.get('/resource-forecast/availability',  { params }),
  summary:      (params?: QueryParams): Promise<AxiosResponse<ResumenDeCapacidad>> => api.get('/resource-forecast/summary',       { params }),
}
// ── Contracts ─────────────────────────────────────────────────────────────────
export const contractsApi = {
  list:                (params?: QueryParams): Promise<AxiosResponse<ContratoDeServicio[]>> => api.get('/contracts', { params }),
  get:                 (id: PathId): Promise<AxiosResponse<ContratoDeServicio>> => api.get(`/contracts/${id}`),
  create:              (data: unknown): Promise<AxiosResponse<ContratoDeServicio>> => api.post('/contracts', data),
  update:              (id: PathId, data: unknown): Promise<AxiosResponse<ContratoDeServicio>> => api.patch(`/contracts/${id}`, data),
  delete:              (id: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/contracts/${id}`),
  createWorkOrder:     (id: PathId, data: unknown): Promise<AxiosResponse<OrdenDeTrabajoCreada>> => api.post(`/contracts/${id}/work-orders`, data),
  updateWorkOrder:     (id: PathId, woId: PathId, data: unknown): Promise<AxiosResponse<{ id: string; code: string; status: string }>> => api.patch(`/contracts/${id}/work-orders/${woId}`, data),
  updateWorkOrderStatus:(id: PathId, woId: PathId, status: string): Promise<AxiosResponse<FinOk>> => api.patch(`/contracts/${id}/work-orders/${woId}/status`, null, { params: { status } }),
}
// ── Expenses ──────────────────────────────────────────────────────────────────
export const expensesApi = {
  list:      (params?: QueryParams): Promise<AxiosResponse<Gasto[]>> => api.get('/expenses', { params }),
  my:        (params?: QueryParams): Promise<AxiosResponse<Gasto[]>> => api.get('/expenses/my', { params }),
  pending:   (): Promise<AxiosResponse<Gasto[]>> => api.get('/expenses/pending'),
  team:      (params?: QueryParams): Promise<AxiosResponse<GastosDelEquipo>> => api.get('/expenses/team', { params }),
  create:    (data: unknown): Promise<AxiosResponse<Gasto>> => api.post('/expenses', data),
  update:    (id: PathId, data: unknown): Promise<AxiosResponse<Gasto>> => api.patch(`/expenses/${id}`, data),
  updateMy:  (id: PathId, data: unknown): Promise<AxiosResponse<Gasto>> => api.patch(`/expenses/my/${id}`, data),
  review:    (id: PathId, data: unknown): Promise<AxiosResponse<RevisionDeGasto>> => api.post(`/expenses/${id}/review`, data),
  submitMy:  (id: PathId): Promise<AxiosResponse<FinOk>> => api.post(`/expenses/my/${id}/submit`),
  recall:    (id: PathId): Promise<AxiosResponse<FinOk>> => api.post(`/expenses/my/${id}/recall`),
  reimburse: (id: PathId): Promise<AxiosResponse<FinOk>> => api.post(`/expenses/${id}/reimburse`),
  deleteMy:  (id: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/expenses/my/${id}`),
  ocr:       (fd: FormData): Promise<AxiosResponse<ReciboEscaneado>> => api.post('/expenses/ocr', fd),
  exportExcel: (): Promise<AxiosResponse<Blob>> => api.get('/expenses/export', { responseType: 'blob' }),
}
// ── Invoices ──────────────────────────────────────────────────────────────────
export const invoicesApi = {
  list:          (params?: QueryParams): Promise<AxiosResponse<Factura[]>> => api.get('/invoices', { params }),
  summary:       (): Promise<AxiosResponse<ResumenDeFacturas>> => api.get('/invoices/summary'),
  create:        (data: unknown): Promise<AxiosResponse<Factura>> => api.post('/invoices', data),
  updateStatus:  (id: PathId, status: string): Promise<AxiosResponse<Factura>> => api.patch(`/billing-reports/invoices/${id}/status`, { status }),
  pdf:           (id: PathId): Promise<AxiosResponse<Blob>> => api.get(`/invoices/${id}/pdf`, { responseType: 'blob' }),
  // Revisión 2026-11: ficha, edición de borradores y borrado.
  get:           (id: PathId): Promise<AxiosResponse<Factura>> => api.get(`/invoices/${id}`),
  update:        (id: PathId, data: unknown): Promise<AxiosResponse<Factura>> => api.patch(`/invoices/${id}`, data),
  remove:        (id: PathId): Promise<AxiosResponse<{ deleted: string }>> => api.delete(`/invoices/${id}`),
  /** PENDIENTE 85: borrador de la factura rectificativa, con todo lo que le queda por rectificar. */
  rectificar:    (id: PathId, data: NuevaRectificativa): Promise<AxiosResponse<Factura>> => api.post(`/invoices/${id}/rectificar`, data),
  fromTimesheets:(data: unknown): Promise<AxiosResponse<BorradorDeFacturaDesdePartes>> => api.post('/invoices/from-timesheets', data),
  // PENDIENTE 74: cobros (totales o parciales), conciliación con el banco y quitar uno mal apuntado.
  cobros:        (id: PathId): Promise<AxiosResponse<CobrosDeFactura>> => api.get(`/invoices/${id}/cobros`),
  registrarCobro:(id: PathId, data: NuevoCobro): Promise<AxiosResponse<CobrosDeFactura>> => api.post(`/invoices/${id}/cobros`, data),
  conciliarCobro:(id: PathId, cobroId: PathId, conciliado: boolean): Promise<AxiosResponse<CobrosDeFactura>> => api.post(`/invoices/${id}/cobros/${cobroId}/conciliar`, { conciliado }),
  /** Enlace de cobro de Stripe: reutiliza el abierto si cobra el total actual. */
  enlaceDePago:  (id: PathId): Promise<AxiosResponse<{ url: string; id: string; reused: boolean }>> => api.post(`/invoices/${id}/payment-link`),
  quitarCobro:   (id: PathId, cobroId: PathId): Promise<AxiosResponse<CobrosDeFactura>> => api.delete(`/invoices/${id}/cobros/${cobroId}`),
}
// ── Facturas recurrentes (PENDIENTE 90) ───────────────────────────────────────
export const recurringInvoicesApi = {
  list:     (): Promise<AxiosResponse<FacturaRecurrente[]>> => api.get('/bookings/recurring'),
  opciones: (): Promise<AxiosResponse<OpcionesDeRecurrentes>> => api.get('/bookings/recurring/options'),
  create:   (data: DatosDeRecurrente): Promise<AxiosResponse<FacturaRecurrente>> => api.post('/bookings/recurring', data),
  update:   (id: PathId, data: Partial<DatosDeRecurrente>): Promise<AxiosResponse<FacturaRecurrente>> => api.patch(`/bookings/recurring/${id}`, data),
  remove:   (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/bookings/recurring/${id}`),
}
// ── Accounting Hub (Xero / QuickBooks) ────────────────────────────────────────
export const accountingApi = {
  syncStatus:    (): Promise<AxiosResponse<EstadoDeSincronizacionContable>> => api.get('/accounting/sync-status'),
  pushBulk:      (data: unknown): Promise<AxiosResponse<SincronizacionContableEnLote>> => api.post('/accounting/push-invoices-bulk', data),
}
// ── Currency Rates ────────────────────────────────────────────────────────────
const getWithFallback = async <T>(paths: string[], config?: AxiosRequestConfig): Promise<AxiosResponse<T>> => {
  let lastErr: unknown
  for (const path of paths) {
    try {
      return await api.get<T>(path, config)
    } catch (err) {
      lastErr = err
      if ((err as { response?: { status?: number } })?.response?.status !== 404) throw err
    }
  }
  throw lastErr
}
const postWithFallback = async <T>(paths: string[], data?: unknown, config?: AxiosRequestConfig): Promise<AxiosResponse<T>> => {
  let lastErr: unknown
  for (const path of paths) {
    try {
      return await api.post<T>(path, data, config)
    } catch (err) {
      lastErr = err
      if ((err as { response?: { status?: number } })?.response?.status !== 404) throw err
    }
  }
  throw lastErr
}
export const currencyApi = {
  // Canonical platform routes go first to avoid dev-console 404 noise from legacy probes.
  rates:   (params?: QueryParams)        => getWithFallback<TipoDeCambio[]>(['/currency/rates', '/currency-rates/currency/rates', '/bookings/currency/rates'], { params }),
  upsert:  (data: unknown)          => postWithFallback<TipoDeCambioGuardado>(['/currency/rates', '/currency-rates/currency/rates', '/bookings/currency/rates'], data),
  borrar:  (id: PathId)             => api.delete(`/currency/rates/${id}`),
}
// ── Revenue Recognition (ASC 606) ─────────────────────────────────────────────
export const revenueRecognitionApi = {
  dashboard:           (year: PathId, months?: number): Promise<AxiosResponse<PanelAsc606>> => api.get('/revenue-recognition/dashboard', { params: { year, months } }),
  contracts:           (params?: QueryParams): Promise<AxiosResponse<ContratoAsc606[]>> => api.get('/revenue-recognition/contracts', { params }),
  createContract:      (data: unknown): Promise<AxiosResponse<ContratoAsc606>> => api.post('/revenue-recognition/contracts', data),
  updateContract:      (id: PathId, data: unknown): Promise<AxiosResponse<ContratoAsc606>> => api.patch(`/revenue-recognition/contracts/${id}`, data),
  deleteContract:      (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/revenue-recognition/contracts/${id}`),
  obligations:         (contractId: PathId): Promise<AxiosResponse<ObligacionAsc606[]>> => api.get(`/revenue-recognition/contracts/${contractId}/obligations`),
  createObligation:    (contractId: PathId, d: unknown): Promise<AxiosResponse<ObligacionAsc606>> => api.post(`/revenue-recognition/contracts/${contractId}/obligations`, d),
  updateObligation:    (id: PathId, data: unknown): Promise<AxiosResponse<ObligacionAsc606>> => api.patch(`/revenue-recognition/obligations/${id}`, data),
  deleteObligation:    (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/revenue-recognition/obligations/${id}`),
  entries:             (params?: QueryParams): Promise<AxiosResponse<EntradaAsc606DelDiario[]>> => api.get('/revenue-recognition/entries', { params }),
  reverseEntry:        (id: PathId): Promise<AxiosResponse<EntradaAsc606>> => api.post(`/revenue-recognition/entries/${id}/reverse`),
  periodCloses:        (): Promise<AxiosResponse<CierreAsc606[]>> => api.get('/revenue-recognition/period-closes'),
  closePeriod:         (data: unknown): Promise<AxiosResponse<CierreAsc606>> => api.post('/revenue-recognition/period-closes', data),
  // PENDIENTE 54: pide la reapertura (la aprueba otra persona en Configuración › Cierre de periodos).
  reopenPeriod:        (year: PathId, month: PathId, motivo?: string): Promise<AxiosResponse<FinOk & { reapertura?: string; pendiente?: boolean }>> => api.delete(`/revenue-recognition/period-closes/${year}/${month}`, { params: motivo ? { motivo } : undefined }),
  runMonthly:          (data: unknown): Promise<AxiosResponse<ReconocimientoMensual>> => api.post('/revenue-recognition/run-monthly', data),
}
// ── Profitability ─────────────────────────────────────────────────────────────
export const profitabilityApi = {
  get:             (projectId: PathId): Promise<AxiosResponse<RentabilidadDetallada>> => api.get(`/profitability/${projectId}`),
  summary:         (params?: QueryParams): Promise<AxiosResponse<ResumenDeRentabilidad>> => api.get('/profitability/summary', { params }),
  createMilestone: (projectId: PathId, data: unknown): Promise<AxiosResponse<HitoDeRentabilidad>> => api.post(`/profitability/${projectId}/milestones`, data),
  updateMilestone: (projectId: PathId, id: PathId, data: unknown): Promise<AxiosResponse<HitoDeRentabilidad>> => api.patch(`/profitability/${projectId}/milestones/${id}`, data),
  /** Lista plana para paneles (`GET /profitability/projects`), de más a menos margen. */
  projects:        (params?: QueryParams): Promise<AxiosResponse<RentabilidadCalculada[]>> => api.get('/profitability/projects', { params }),
  deleteMilestone: (projectId: PathId, id: PathId): Promise<AxiosResponse<FinOkConMensaje>> => api.delete(`/profitability/${projectId}/milestones/${id}`),
}
// ── eSign ─────────────────────────────────────────────────────────────────────
export const esignApi = {
  getConfig:   (): Promise<AxiosResponse<ConfigDeFirma>> => api.get('/esign/config'),
  saveConfig:  (data: unknown): Promise<AxiosResponse<FinOk>> => api.patch('/esign/config', data),
}
// ── Scenarios ─────────────────────────────────────────────────────────────────
export const scenariosApi = {
  list:    (): Promise<AxiosResponse<EscenarioResumen[]>> => api.get('/scenarios'),
  get:     (id: PathId): Promise<AxiosResponse<EscenarioDetalle>> => api.get(`/scenarios/${id}`),
  create:  (data: unknown): Promise<AxiosResponse<EscenarioCreado>> => api.post('/scenarios', data),
  update:  (id: PathId, data: unknown): Promise<AxiosResponse<EscenarioCreado>> => api.patch(`/scenarios/${id}`, data),
  compute: (id: PathId): Promise<AxiosResponse<ResultadoDeEscenario>> => api.post(`/scenarios/${id}/compute`),
  delete:  (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/scenarios/${id}`),
}
// ── Contracts AI (H22) ────────────────────────────────────────────────────────
export const contractsAIApi = {
  list:       (params?: QueryParams): Promise<AxiosResponse<ContratoIa[]>> => api.get('/contracts-ai', { params }),
  get:        (id: PathId): Promise<AxiosResponse<ContratoIaDetalle>> => api.get(`/contracts-ai/${id}`),
  analyze:    (data: unknown): Promise<AxiosResponse<AnalisisDeContratoIa>> => api.post('/contracts-ai/analyze', data),
  link:       (id: PathId, contract: string | null): Promise<AxiosResponse<ContratoIaDetalle>> => api.patch(`/contracts-ai/${id}`, { contract }),
  analyzePdf: (formData: FormData): Promise<AxiosResponse<AnalisisDeContratoIa>> => api.post('/contracts-ai/analyze-pdf', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
}
// ── Oracle Predictions ────────────────────────────────────────────────────────
export const oracleApi = {
  predictions: (params?: QueryParams): Promise<AxiosResponse<PrediccionDelOraculo[]>> => api.get('/oracle/predictions', { params }),
  run:         (): Promise<AxiosResponse<AnalisisDelOraculo>> => api.post('/oracle/run'),
  acknowledge: (id: PathId): Promise<AxiosResponse<FinOk>> => api.post(`/oracle/predictions/${id}/acknowledge`),
}
// ── Billing Smart Match ───────────────────────────────────────────────────────
export const billingSmartMatchApi = {
  match: (data: unknown): Promise<AxiosResponse<ResultadoSmartMatch>> => api.post('/billing-reports/smartmatch', data),
}
// ── User Costs (cost-per-hour, salary, employer cost) ────────────────────────
export const userCostsApi = {
  // Country presets
  listCountries:    (): Promise<AxiosResponse<PresetDePais[]>> => api.get('/user-costs/countries'),
  upsertCountry:    (data: unknown): Promise<AxiosResponse<PresetDePais>> => api.post('/user-costs/countries', data),
  seedCountries:    (force: boolean): Promise<AxiosResponse<CargaDePresetsDePais>> => api.post('/user-costs/countries/seed', null, { params: { force: !!force } }),
  updateCountry:    (id: PathId, d: unknown): Promise<AxiosResponse<PresetDePais>> => api.patch(`/user-costs/countries/${id}`, d),
  deleteCountry:    (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/user-costs/countries/${id}`),
  // User profiles
  listProfiles:     (uid: PathId): Promise<AxiosResponse<PerfilDeCoste[]>> => api.get(`/user-costs/users/${uid}/profiles`),
  createProfile:    (uid: PathId, d: unknown): Promise<AxiosResponse<PerfilDeCoste>> => api.post(`/user-costs/users/${uid}/profiles`, d),
  updateProfile:    (id: PathId, d: unknown): Promise<AxiosResponse<PerfilDeCoste>> => api.patch(`/user-costs/profiles/${id}`, d),
  deleteProfile:    (id: PathId): Promise<AxiosResponse<FinOk>> => api.delete(`/user-costs/profiles/${id}`),
  // Bulk summary
  summary:          (on?: string): Promise<AxiosResponse<ResumenDeCostes>> => api.get('/user-costs/summary', { params: { on } }),
}
