/** De dónde salen los movimientos de `CobrosDeFactura`: cobros de una factura nuestra o pagos de una de proveedor. */
import { enterpriseSubsApi, invoicesApi } from '../../services/api'
import type { CobrosDeFactura, NuevoCobro } from '../../services/api/tipos-finanzas'
import type { PagosDeFactura } from '../../services/api/tipos-alm'

export interface FuenteDeCobros {
  clave: string
  /** Módulo de los textos que cambian entre cobrar y pagar. */
  textos: 'cobros' | 'pagos88' | 'devoluciones85'
  listar: (id: string) => Promise<CobrosDeFactura>
  registrar: (id: string, d: NuevoCobro) => Promise<CobrosDeFactura>
  conciliar: (id: string, movimiento: string, valor: boolean) => Promise<CobrosDeFactura>
  quitar: (id: string, movimiento: string) => Promise<CobrosDeFactura>
}

export const COBROS: FuenteDeCobros = {
  clave: 'invoice-cobros', textos: 'cobros',
  listar: id => invoicesApi.cobros(id).then(r => r.data),
  registrar: (id, d) => invoicesApi.registrarCobro(id, d).then(r => r.data),
  conciliar: (id, c, valor) => invoicesApi.conciliarCobro(id, c, valor).then(r => r.data),
  quitar: (id, c) => invoicesApi.quitarCobro(id, c).then(r => r.data),
}

const comoCobros = ({ data: p }: { data: PagosDeFactura }): CobrosDeFactura =>
  ({ total: p.total, cobrado: p.pagado, saldo: p.saldo, moneda: p.moneda, estado_cobro: null, cobrable: p.pagable, cobros: p.pagos })

export const pagosDeProveedor = (subId: string): FuenteDeCobros => ({
  clave: 'sub-invoice-pagos', textos: 'pagos88',
  listar: id => enterpriseSubsApi.pagos(subId, id).then(comoCobros),
  registrar: (id, d) => enterpriseSubsApi.registrarPago(subId, id, d).then(comoCobros),
  conciliar: (id, p, valor) => enterpriseSubsApi.conciliarPago(subId, id, p, valor).then(comoCobros),
  quitar: (id, p) => enterpriseSubsApi.quitarPago(subId, id, p).then(comoCobros),
})
