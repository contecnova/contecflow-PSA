/**
 * Facturas del portal (PENDIENTE 76, bloque 2; docs/portal/PORTAL_DE_VALOR.md §5.3): estado de cobro (pendiente,
 * vencida con sus días, pagada), descarga del PDF, pago online con la pasarela que la empresa configura y la
 * previsión de lo que se facturará (hitos con importe aún sin facturar). La revisión de siempre (aprobar o rechazar
 * una factura) queda en su pestaña. Cobro y previsión, con el permiso de presupuesto (`can_view_budget`; el servidor
 * lo exige); sin él, solo la revisión de siempre.
 *
 * Vuelta de la pasarela de pruebas (`?pago_doble=PAG-…`, nunca en producción): se confirma el pago al volver.
 */
import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, CreditCard, Download, Lock, Receipt } from 'lucide-react'
import { AccionesDeFila, Button, StatusBadge, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtDate } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalBanner, PortalKpi, PortalPageHeader, PortalTabs, formatMoney } from './PortalUI'
import { PortalInvoices } from './PortalMensajesYFacturasSections'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { Factura, Facturas } from './portalValorApi'
import { usePermisosDelCliente } from './PortalValor'

const TONO: Record<Factura['cobro'], StatusBadgeKind> = { pendiente: 'warning', vencida: 'danger', pagada: 'success', rectificada: 'neutral', saldada: 'neutral', por_devolver: 'info' }
type Prevision = Facturas['prevision'][number]

/** Vuelta de la pasarela de pruebas: confirma el pago una vez y limpia el parámetro. */
function useVueltaDeLaPasarela() {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const qc = useQueryClient()
  const hecho = useRef(false)
  useEffect(() => {
    const q = new URLSearchParams(window.location.search)
    const codigo = q.get('pago_doble')
    if (!codigo || hecho.current) return
    hecho.current = true
    q.delete('pago_doble')
    window.history.replaceState(null, '', `${window.location.pathname}${q.toString() ? `?${q}` : ''}`)
    portalValorApi.confirmarPagoDePruebas(codigo)
      .then(r => { toast.success(t('pv.pago_confirmado', { factura: r.factura ?? '' })); qc.invalidateQueries({ queryKey: CLAVES_PV.facturas }) })
      .catch(e => toast.error(error(e, t('pv.error'))))
  }, [t, toast, error, qc])
}

function Cobro({ datos }: { datos: Facturas }) {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const pagar = useMutation({
    mutationFn: (f: Factura) => portalValorApi.pagar(f.numero),
    onSuccess: r => { window.location.assign(r.url) },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const bajar = async (f: Factura) => {
    try { downloadBlob(await portalValorApi.pdfDeFactura(f.numero), `${f.numero}.pdf`) } catch (e) { toast.error(error(e, t('pv.error'))) }
  }
  return (
    <div className="u-stack-16">
      {datos.resumen.length > 0 && (
        <div className="ds-grid-stats">
          {datos.resumen.flatMap(r => [
            <PortalKpi key={`p-${r.moneda}`} tone={r.pendiente > 0 ? 'warning' : 'default'} label={t('pv.pendiente_de_pago')} value={formatMoney(r.pendiente, r.moneda)} />,
            <PortalKpi key={`v-${r.moneda}`} tone={r.vencido > 0 ? 'danger' : 'default'} label={t('pv.vencido')} value={formatMoney(r.vencido, r.moneda)} />,
            <PortalKpi key={`a-${r.moneda}`} tone="success" label={t('pv.pagado_este_anio')} value={formatMoney(r.pagado_anio, r.moneda)} />,
          ])}
        </div>
      )}
      {!datos.pago_online && <PortalBanner tone="info" icon={<Lock size={18} />} title={t('pv.sin_pago_online')} body={t('pv.sin_pago_online_ayuda')} />}
      <Tabla<Factura> etiqueta={t('pv.facturas')} filas={datos.facturas} claveDeFila={f => f.numero}
        vacio={{ icono: <Receipt />, titulo: t('pv.sin_facturas') }}
        columnas={[
          { key: 'numero', label: t('pv.factura'), cabeceraDeFila: true, render: (_v, f) => (
            <>{f.numero}{f.rectifica && <div className="u-text3-xs">{t('pv.rectifica_a', { numero: f.rectifica })}</div>}</>) },
          { key: 'proyecto', label: t('pv.proyecto'), render: (_v, f) => (f.proyecto ? `${f.proyecto.codigo} · ${f.proyecto.nombre}` : '—') },
          { key: 'emitida', label: t('pv.emitida'), render: (_v, f) => fmtDate(f.emitida) },
          { key: 'vence', label: t('pv.vence'), render: (_v, f) => fmtDate(f.vence) },
          { key: 'total', label: t('pv.total'), alinear: 'derecha', render: (_v, f) => formatMoney(f.total, f.moneda) },
          { key: 'cobro', label: t('pv.cobro'), render: (_v, f) => (
            <StatusBadge kind={TONO[f.cobro]} caps={false}>
              {f.cobro === 'vencida' ? t('pv.vencida_hace', { n: f.dias_vencida }) : f.cobro === 'pagada' ? t('pv.pagada_el', { fecha: fmtDate(f.pagada) }) : t(f.cobro === 'pendiente' ? 'pv.cobro_pendiente' : `pv.${f.cobro}`)}
            </StatusBadge>) },
          { key: 'acciones', label: <span className="u-sr-only">{t('pv.acciones')}</span>, alinear: 'derecha', render: (_v, f) => (
            <AccionesDeFila>
              <Button variant="secondary" icon={<Download />} onClick={() => bajar(f)}>{t('pv.pdf')}</Button>
              {datos.pago_online && (f.por_cobrar ?? 0) > 0 && (
                <Button icon={<CreditCard />} loading={pagar.isPending && pagar.variables?.numero === f.numero} onClick={() => pagar.mutate(f)}>
                  {t(f.pago_en_curso ? 'pv.reintentar_pago' : 'pv.pagar')}
                </Button>
              )}
            </AccionesDeFila>
          ) },
        ]} />
    </div>
  )
}

function PrevisionDeFacturacion({ filas }: { filas: Prevision[] }) {
  const t = useLang()
  return (
    <Tabla<Prevision> etiqueta={t('pv.prevision')} filas={filas} claveDeFila={(p, i) => `${p.proyecto.codigo}-${p.hito}-${i}`}
      vacio={{ icono: <CalendarClock />, titulo: t('pv.sin_prevision') }}
      columnas={[
        { key: 'hito', label: t('pv.hito'), cabeceraDeFila: true },
        { key: 'proyecto', label: t('pv.proyecto'), render: (_v, p) => `${p.proyecto.codigo} · ${p.proyecto.nombre}` },
        { key: 'fecha', label: t('pv.fecha_prevista'), render: (_v, p) => fmtDate(p.fecha) },
        { key: 'importe', label: t('pv.importe'), alinear: 'derecha', render: (_v, p) => formatMoney(p.importe, p.moneda) },
        { key: 'cumplido', label: t('pv.hito_cumplido'), render: (_v, p) => (
          <StatusBadge kind={p.cumplido ? 'success' : 'neutral'} caps={false}>{t(p.cumplido ? 'pv.cumplido_pendiente_factura' : 'pv.por_cumplir')}</StatusBadge>) },
      ]} />
  )
}

export function PortalFacturas() {
  const t = useLang()
  const ve = !!usePermisosDelCliente().can_view_budget
  const [pestana, setPestana] = useState('cobro')
  useVueltaDeLaPasarela()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PV.facturas, queryFn: portalValorApi.facturas, enabled: ve })
  // Sin permiso de presupuesto: la revisión de siempre (aprobar o rechazar), sin cobro ni previsión.
  if (!ve) return <PortalInvoices />
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.facturas')} subtitle={t('pv.facturas_subtitulo')} icon={Receipt} />
      <PortalTabs ariaLabel={t('pv.facturas')} value={pestana} onChange={setPestana}
        tabs={[{ id: 'cobro', label: t('pv.pestana_cobro') }, { id: 'prevision', label: t('pv.pestana_prevision') }, { id: 'revision', label: t('pv.pestana_revision') }]} />
      {pestana === 'revision' ? <PortalInvoices incrustada />
        : isLoading || !data ? <Tabla etiqueta={t('pv.facturas')} filas={[]} cargando columnas={[{ key: 'numero', label: t('pv.factura') }]} />
          : pestana === 'cobro' ? <Cobro datos={data} /> : <PrevisionDeFacturacion filas={data.prevision} />}
    </div>
  )
}
