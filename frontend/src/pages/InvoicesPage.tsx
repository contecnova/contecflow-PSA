/**
 * InvoicesPage — Facturación: crear, gestionar y hacer seguimiento de facturas
 */
import { useState, useId, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { CSSProperties } from 'react'
import { downloadBlob, extractErr, fmtDate, localeActivo } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useToast } from '../context/ToastContext'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { invoicesApi, accountingApi, clientsApi, unwrapList } from '../services/api'
import { useListaDeProyectos } from '../hooks/useListas'
import type { BorradorDeFacturaDesdePartes, Factura } from '../services/api/tipos-finanzas'
import { Button, Modal, PieDeModal, Spinner, EmptyState, FormField, ClientSelect, useSort, SortableTH, CabeceraSinOrden, Toolbar, KpiCard, StatusBadge, IconButton, Pulsable, Select, useErroresDeCampo, Input, SelectorDeContexto, Tabs } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertTriangle, CheckCircle2, ClipboardList, CreditCard, Download, FileText, Hourglass, Loader2, Plus, RefreshCw, Repeat, X } from 'lucide-react'
import { useAppT } from '../i18n/AppLangContext'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import FichaDeFactura from '../components/invoices/FichaDeFactura'
import FacturasRecurrentes from '../components/invoices/FacturasRecurrentes'
import { usePermiso } from '../permisos/usePermiso'
import DateInput from '../components/ui/DateInput'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { useOrgSettings } from '../hooks/useOrgSettings'
import { STALE_DEFAULT_MS } from '../constants/timings'
import { ACCOUNTING_PUSH_BATCH_SIZE } from '../constants/pagination'
import './InvoicesPage.css'
interface InvoiceLine {
  description: string
  quantity: number
  unit_price: number
  amount: number
}

interface ProjectItem {
  id: string | number
  code?: string
  name?: string
  client_id?: string | number
}

interface ClientItem {
  id: string | number
  name?: string
}

type PreviewData = BorradorDeFacturaDesdePartes

interface InvoiceCreateForm {
  project_id: string
  client_id: string
  client_name: string
  client_vat: string
  client_email: string
  issue_date: string
  due_date: string
  tax_rate: number
  notes: string
  period_from: string
  period_to: string
  po_reference: string
  lines: InvoiceLine[]
}

type InvoiceStatus = 'draft' | 'sent' | 'paid' | 'overdue' | 'cancelled'

/** Lo que filtra cada indicador, con la misma cuenta que el resumen del servidor. */
type FiltroDeCobro = 'cobradas' | 'pendientes' | 'vencidas'
const rectificadaEntera = (f: Factura) => (f.importe_rectificado ?? 0) > 0 && !f.rectificable
const abiertaAlCobro = (f: Factura) => f.status === 'sent' || f.status === 'overdue'
const CUMPLE_COBRO: Record<FiltroDeCobro, (f: Factura) => boolean> = {
  cobradas: f => f.status === 'paid' || (f.importe_cobrado ?? 0) > 0,
  pendientes: abiertaAlCobro,
  vencidas: f => abiertaAlCobro(f) && !!f.due_date && new Date(f.due_date) < new Date(new Date().toDateString()),
}
const ETIQUETA_DE_COBRO: Record<FiltroDeCobro, string> = {
  cobradas: 'invoices.total_paid', pendientes: 'invoices.total_pending', vencidas: 'invoices.overdue',
}


// ── Invoices Tab ──────────────────────────────────────────────────────────────
// 16-11-2026 (pasada de diseño): la cabecera de página va aquí para que la acción
// principal («Nueva factura») esté en ella y abra el mismo modal.
function InvoicesTab() {
  const fmtMoneda = useFormatoMoneda()
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()

  // ── Sync contable ────────────────────────────────────────────────────────
  const [syncProvider, setSyncProvider] = useState('xero')
  const { data: syncStatus = null } = useQuery({
    queryKey: ['accounting-sync-status'],
    queryFn: () => accountingApi.syncStatus().then(r => r.data), // 23-11-2026: sin `.catch(() => null)`; avisa el onError global
    staleTime: STALE_DEFAULT_MS,
  })
  // get_sync_status: la última sincronización es por integración (`xero` o `quickbooks`) y
  // los pendientes van en `invoices.pending_sync` (antes se leían `last_sync_at` y `pending_count`, que no llegan).
  const ultimaSync = syncStatus?.active_integrations.find(i => i.type === syncProvider)?.last_sync ?? null
  const pendientesDeSync = syncStatus?.invoices.pending_sync ?? 0
  const { mutate: syncBulk, isPending: syncing } = useMutation({
    mutationFn: () => accountingApi.pushBulk({ provider: syncProvider, limit: ACCOUNTING_PUSH_BATCH_SIZE }),
    onSuccess: (res) => toast.success(t('invoices.sync_success', { count: res.data.synced, provider: syncProvider })),
    onError: (e: unknown) => toast.error(extractErr(e, t('invoices.sync_error'))),
  })
  const [crear, abrirAlta, cerrarAlta] = useFichaEnUrl('create')
  const showCreate = !!crear
  const [cobro, setCobro] = useState<FiltroDeCobro | null>(null)
  const filtrarPorCobro = (c: FiltroDeCobro | null) => { setCobro(v => (v === c ? null : c)); setStatusFilter('') }
  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const [selectedProject, setSelectedProject] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [previewData, setPreviewData] = useState<PreviewData | null>(null)
  const [pdfLoadingId, setPdfLoadingId] = useState<string | number | null>(null)
  // 18-11-2026: el IVA por defecto es el de la empresa; si el usuario ya lo tocó no se pisa al cargar los ajustes.
  const { tax_rate: ivaEmpresa } = useOrgSettings()
  const [ivaTocado, setIvaTocado] = useState(false)
  useEffect(() => { if (!ivaTocado) setForm(f => ({ ...f, tax_rate: ivaEmpresa })) }, [ivaEmpresa, ivaTocado])
  const [form, setForm] = useState<InvoiceCreateForm>({ project_id:'', client_id:'', client_name:'', client_vat:'', client_email:'', issue_date:new Date().toISOString().slice(0,10), due_date:'', tax_rate:ivaEmpresa, notes:'', period_from:'', period_to:'', po_reference:'', lines:[] })

  const { data: invoices = [], isLoading } = useQuery({
    queryKey: ['invoices', selectedProject, statusFilter],
    queryFn: () => invoicesApi.list({ project_id: selectedProject || undefined, status: statusFilter || undefined }).then(r => r.data),
  })
  const { data: summary = null } = useQuery({ queryKey: ['invoice-summary'], queryFn: () => invoicesApi.summary().then(r => r.data) })
  // 23-11-2026 (04 A8): lista compartida de proyectos.
  const { data: projectsRaw = [] } = useListaDeProyectos()
  const projects = projectsRaw as ProjectItem[]
  const { data: clientsRaw = [] } = useQuery({ queryKey: ['clients'], queryFn: () => clientsApi.list().then(unwrapList) })
  const clients = clientsRaw as ClientItem[]

  const { mutate: create, isPending } = useMutation({
    mutationFn: (d: InvoiceCreateForm) => invoicesApi.create(d),
    onMutate: () => campos.limpiar(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['invoices'] })
      qc.invalidateQueries({ queryKey: ['invoice-summary'] })
      qc.invalidateQueries({ queryKey: ['clients'] })
      qc.invalidateQueries({ queryKey: ['client-detail'] })
      qc.invalidateQueries({ queryKey: ['client-invoices'] })
      cerrarAlta()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const { mutate: updateStatus } = useMutation({
    mutationFn: ({ id, status }: { id: string | number; status: InvoiceStatus }) => invoicesApi.updateStatus(id, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['invoices'] }); qc.invalidateQueries({ queryKey: ['invoice-summary'] })
      // PENDIENTE 74: «Pagada» apunta un cobro por lo pendiente: la ficha y sus cobros se recargan.
      // PENDIENTE 85: emitir una rectificativa cambia también la original, así que se recargan todas las fichas.
      qc.invalidateQueries({ queryKey: ['invoice'] }); qc.invalidateQueries({ queryKey: ['invoice-cobros'] })
    },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const downloadPdf = async (inv: Pick<Factura, 'id' | 'number'>) => {
    setPdfLoadingId(inv.id)
    toast.info(t('invoices.pdf_generating', { number: inv.number }))
    try {
      const res = await invoicesApi.pdf(inv.id)
      downloadBlob(new Blob([res.data], { type: 'application/pdf' }), `factura_${String(inv.number || 'sin_numero').replace(/\//g, '-')}.pdf`)
      toast.success(t('invoices.pdf_generated', { number: inv.number }))
    } catch (e) {
      toast.error(extractErr(e, t('invoices.error_pdf')))
    } finally {
      setPdfLoadingId(null)
    }
  }
  const { mutate: generatePreview } = useMutation({
    mutationFn: (d: { project_id: string; date_from: string; date_to: string; tax_rate: number }) => invoicesApi.fromTimesheets(d).then(r => r.data),
    onSuccess: (data: PreviewData) => {
      setPreviewData(data)
      setForm(f => ({ ...f, client_name: data.client_name || f.client_name, lines: data.lines || [] }))
    },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  // Revisión 2026-11: la columna de acciones era `auto` y cada fila es su propia
  // rejilla, así que las filas con y sin botón se desalineaban.
  const COLUMNAS = '150px 80px 1fr 110px 120px 120px 110px 190px 40px'
  const [abierta, setAbierta, cerrarFicha] = useFichaEnUrl()
  const STATUS_CFG: Record<InvoiceStatus, { label: string; color: string }> = {
    draft: { label: t('invoices.status_draft'), color: 'var(--text-2)' },
    sent: { label: t('invoices.status_sent'), color: 'var(--accent)' },
    paid: { label: t('invoices.status_paid'), color: 'var(--success)' },
    overdue: { label: t('invoices.status_overdue'), color: 'var(--danger)' },
    cancelled: { label: t('invoices.status_cancelled'), color: 'var(--text-3)' }
  }
  const { sort: invSort, setSort: setInvSort, sortedData: sortedInvoices } = useSort(cobro ? invoices.filter(CUMPLE_COBRO[cobro]) : invoices, 'number')

  const compacto = (n?: number) => fmtMoneda(n ?? 0, { moneda: summary?.currency, compacto: true })
  // PENDIENTE 90: pestaña «Facturas recurrentes» (solo con permiso de facturación; sin él ni se ve).
  const [params, setParams] = useSearchParams()
  const puedeRecurrentes = usePermiso('facturacion.gestionar')
  const pestana = puedeRecurrentes && params.get('tab') === 'recurrentes' ? 'recurrentes' : 'facturas'
  const irA = (id: string) => setParams(p => { const n = new URLSearchParams(p); if (id === 'facturas') n.delete('tab'); else n.set('tab', id); return n })

  return (
    <PageShell>
      <PageHeader icon={<CreditCard />} title={t('nav.invoices')} subtitle={t('invoices.subtitle')}
        actions={pestana === 'facturas' ? <Button icon={<Plus />} onClick={() => abrirAlta('1')}>{t('invoices.new_invoice')}</Button> : undefined}
        exportTargetSelector='[data-export-table="invoices-list"]' exportFilePrefix='invoices' />
      <div className="ds-page">
      {puedeRecurrentes && (
        <Tabs ariaLabel={t('nav.invoices')} active={pestana} onChange={irA} items={[
          { id: 'facturas', label: t('nav.invoices'), icon: <FileText size={14} /> },
          { id: 'recurrentes', label: t('facturas_recurrentes.titulo'), icon: <Repeat size={14} /> },
        ]} />
      )}
      {pestana === 'recurrentes' ? <FacturasRecurrentes /> : (<>
      {/* Summary KPIs: en la moneda de la empresa; lo que no tiene tipo de cambio no se suma y se dice. */}
      {summary && Object.keys(summary.sin_tipo_de_cambio ?? {}).length > 0 && (
        <div role="alert" className="invs-box">
          <AlertTriangle size={14} aria-hidden /> {t('invoices.sin_tipo_de_cambio', { monedas: Object.entries(summary.sin_tipo_de_cambio ?? {}).map(([m, v]) => `${v.toLocaleString(localeActivo())} ${m}`).join(', '), base: summary.currency ?? '' })}
        </div>
      )}
      {summary && (
        <div className="ds-grid-stats">
          <KpiCard icon={<FileText />} label={t('invoices.total_invoiced')} value={compacto(summary.total_invoiced)} onClick={() => filtrarPorCobro(null)} />
          <KpiCard icon={<CheckCircle2 />} label={t('invoices.total_paid')} value={compacto(summary.total_paid)} onClick={() => filtrarPorCobro('cobradas')} />
          <KpiCard icon={<Hourglass />} label={t('invoices.total_pending')} value={compacto(summary.total_pending)} warning={(summary.total_pending ?? 0) > 0} onClick={() => filtrarPorCobro('pendientes')} />
          <KpiCard icon={<AlertTriangle />} label={t('invoices.overdue')} value={compacto(summary.overdue_amount)} danger={(summary.overdue_amount ?? 0) > 0} onClick={() => filtrarPorCobro('vencidas')} />
          <KpiCard icon={<ClipboardList />} label={t('invoices.overdue_count')} value={summary.overdue_count || 0} danger={(summary.overdue_count ?? 0) > 0} onClick={() => filtrarPorCobro('vencidas')} />
        </div>
      )}

      <SelectorDeContexto>
        <Select label={t('invoices.project')} placeholder={false} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
          <option value="">{t('invoices.all_projects')}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
        </Select>
      </SelectorDeContexto>

      <Toolbar className="invoices-page-barra-sin-margen"
      >
        {/* Mismo reparto que left/right de Toolbar, pero el bloque derecho
            puede partir línea: en un móvil no cabe entero. */}
        <div className="invs-row">
            <Select suelto placeholder={false} value={statusFilter} onChange={e => { setCobro(null); setStatusFilter(e.target.value) }} className={`invoices-page-selector-estado ${statusFilter ? 'invoices-page-selector-estado-filtrado' : 'invoices-page-selector-estado-todos'}`}>
              <option value="">{t('invoices.all_statuses')}</option>
              {Object.entries(STATUS_CFG).map(([v,c]) => <option key={v} value={v}>{c.label}</option>)}
            </Select>
            {cobro && <Button size="sm" variant="ghost" icon={<X />} onClick={() => setCobro(null)}>{t(ETIQUETA_DE_COBRO[cobro])}</Button>}
        </div>
        <div className="invs-fila-filtros">
            <Select suelto placeholder={false} value={syncProvider} onChange={e => setSyncProvider(e.target.value)}
              className="invs-input">
              <option value="xero">{t('invoices.sync_provider_xero')}</option>
              <option value="quickbooks">{t('invoices.sync_provider_quickbooks')}</option>
            </Select>
            <Button size="sm" variant="secondary" icon={<RefreshCw />} onClick={() => syncBulk()} loading={syncing}>
              {syncing ? t('invoices.syncing') : t('invoices.sync_bulk')}
            </Button>
            {syncStatus && (
              <span className={`u-xs ${ultimaSync ? 'invoices-page-sync-pendiente' : 'invoices-page-sync-aviso'}`}>
                {ultimaSync
                  ? t('pagina_invs.ultima_sync', { v1: fmtDate(ultimaSync.replace(' ', 'T')) })
                  : t('pagina_invs.sin_sincronizar')}
                    {pendientesDeSync > 0 && (
                  <span className="invs-label">({pendientesDeSync}{' '}{t('pagina_invs.pendientes')}</span>
                )}
              </span>
            )}
        </div>
      </Toolbar>

      {abierta && (
        <FichaDeFactura id={abierta} onClose={cerrarFicha} onAbrir={setAbierta}
          onPdf={downloadPdf}
          onEstado={st => {
            // 23-11-2026: anular una factura es un cambio fiscal que no se deshace: pide confirmación.
            if (st === 'cancelled') {
              openConfirmGlobal({
                title: t('invoices.confirmar_anular_titulo'), message: t('invoices.confirmar_anular_msg'),
                confirmLabel: t('invoices.ficha_anular'), danger: true,
                onConfirm: () => updateStatus({ id: abierta, status: 'cancelled' }),
              })
              return
            }
            updateStatus({ id: abierta, status: st as InvoiceStatus })
          }}
          etiquetaDeEstado={st => STATUS_CFG[st as InvoiceStatus] || { label: st, color: 'var(--text-2)' }} />
      )}
      {isLoading ? <Spinner /> : invoices.length === 0 ? (
        <EmptyState icon={<FileText />} title={t('invoices.empty_title')}
          description={selectedProject || statusFilter ? t('invoices.empty_filtrado') : t('invoices.empty_description')}
          action={<Button icon={<Plus />} onClick={() => abrirAlta('1')}>{t('invoices.new_invoice')}</Button>} />
      ) : (
        <div data-export-table="invoices-list" className="ds-card ds-card--plano invoices-page-tabla-desplazable">
          <div className="invs-tabla-ancho-minimo">
          <div className="invs-rejilla-cabecera invoices-page-rejilla-dinamica" style={{ '--invoices-page-grid-template-columns': COLUMNAS } as CSSProperties}>
            <SortableTH col="number" sort={invSort} onSort={setInvSort}>{t('invoices.number')}</SortableTH>
            <SortableTH col="project_code" sort={invSort} onSort={setInvSort}>{t('invoices.project')}</SortableTH>
            <SortableTH col="client_name" sort={invSort} onSort={setInvSort}>{t('invoices.client')}</SortableTH>
            <SortableTH col="issue_date" sort={invSort} onSort={setInvSort}>{t('invoices.issue_date')}</SortableTH>
            <SortableTH col="due_date" sort={invSort} onSort={setInvSort}>{t('invoices.due_date')}</SortableTH>
            <SortableTH col="total" sort={invSort} onSort={setInvSort}>{t('invoices.total')}</SortableTH>
            <SortableTH col="status" sort={invSort} onSort={setInvSort}>{t('invoices.status')}</SortableTH>
            <CabeceraSinOrden>{t('invoices.actions')}</CabeceraSinOrden>
            <CabeceraSinOrden>{t('invoices.pdf')}</CabeceraSinOrden>
          </div>
          {sortedInvoices.map((inv) => {
            const cfg = STATUS_CFG[(inv.status as InvoiceStatus) || 'draft'] || {label:inv.status || '—',color:'var(--text-2)'}
            const isOverdue = inv.status === 'sent' && inv.due_date && new Date(inv.due_date) < new Date()
            return (
              <div key={inv.id} className="invs-rejilla-factura invoices-page-rejilla-dinamica" style={{ '--invoices-page-grid-template-columns': COLUMNAS } as CSSProperties}>
                <Pulsable type="button" onClick={() => setAbierta(String(inv.id))} title={t('invoices.ficha_abrir')} className="invs-boton-numero">
                  {inv.number}
                  {inv.rectifica_numero && <span className="u-text3-xs invs-rectifica">{t('rectificativas.rectifica_a')} {inv.rectifica_numero}</span>}
                </Pulsable>
                <span className="u-text2-xs"><EnlaceAFicha tipo="proyecto" id={inv.project_id} codigo={inv.project_code} ariaLabel={inv.project_name ?? undefined} /></span>
                <div>
                  <div className="u-base-600"><EnlaceAFicha tipo="cliente" id={inv.client_id} nombre={inv.client_name} /></div>
                  {inv.po_reference && <div className="u-text3-xs">{t('invoices.po', { ref: inv.po_reference })}</div>}
                </div>
                <span className="u-text2-sm">{fmtDate(inv.issue_date)}</span>
                <span className={`u-sm invs-vence ${isOverdue ? 'invoices-page-estado-vencida' : 'invoices-page-estado-normal'}`}>{fmtDate(inv.due_date)}{isOverdue && <AlertTriangle size={12} aria-label={t('invoices.status_overdue')} />}</span>
                <span className="invs-total-factura">{fmtMoneda(inv.total||0, { moneda: inv.currency })}</span>
                <span>
                  <StatusBadge color={cfg.color} caps={false}>{rectificadaEntera(inv) ? t('rectificativas.estado_rectificada') : inv.motivo_rectificacion && inv.status === 'paid' ? t('rectificativas.estado_saldada') : cfg.label}</StatusBadge>
                  {/* PENDIENTE 74: cobrada en parte (vencida o no): cuánto lleva cobrado. */}
                  {inv.status !== 'paid' && (inv.importe_cobrado ?? 0) > 0 && (
                    <div className="u-text3-xs">{t('cobros.cobrado_en_parte', { importe: fmtMoneda(inv.importe_cobrado ?? 0, { moneda: inv.currency }) })}</div>
                  )}
                </span>
                <div className="u-row-6">
                  {inv.status === 'draft' && <Button size="sm" variant="secondary" onClick={() => updateStatus({id:inv.id,status:'sent'})}>{t('invoices.send')}</Button>}
                  {inv.status === 'draft' && <Button size="sm" variant="ghost" onClick={() => setAbierta(String(inv.id))}>{t('invoices.ficha_editar')}</Button>}
                  {inv.status === 'sent' && <Button size="sm" variant="secondary" onClick={() => updateStatus({id:inv.id,status:'paid'})}>{t(inv.motivo_rectificacion ? 'rectificativas.marcar_devuelta' : 'invoices.paid')}</Button>}
                </div>
                <IconButton onClick={() => downloadPdf(inv)} ariaLabel={t('invoices.download_pdf')} disabled={pdfLoadingId === inv.id}>
                  {pdfLoadingId === inv.id ? <Loader2 size={14} className="invs-girando" /> : <Download size={14} />}
                </IconButton>
              </div>
            )
          })}
          </div>
        </div>
      )}

      {showCreate && (
        <Modal open title={t('invoices.new_invoice')} onClose={cerrarAlta}>
          <div className="u-stack-14">
            <div className="invs-card">
              <div className="invs-titulo-generacion">{t('invoices.generate_from_timesheets')}</div>
              <div className="ui-rejilla-campos invs-rejilla-resumen">
                <div>
                  <Select label={t('invoices.project_label')} placeholder={false} id={`${idCampo}-1`} value={form.project_id} onChange={e => {
                    campos.limpiar('project_id')
                    const proj = projects.find(p => p.id === e.target.value)
                    const client = proj?.client_id ? clients.find(c => c.id === proj.client_id) : null
                    setForm(f => ({...f, project_id: e.target.value,
                      client_id: proj?.client_id ? String(proj.client_id) : f.client_id,
                      client_name: client?.name ?? f.client_name
                    }))
                  }}>
                    <option value="">{t('invoices.select')}</option>
                    {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
                  </Select>{msg('project_id')}
                </div>
                <div><DateInput label={t('invoices.period_from')} id={`${idCampo}-2`} value={form.period_from} onChange={e => { campos.limpiar('period_from'); setForm(f=>({...f,period_from:e.target.value})) }} />{msg('period_from')}</div>
                <div><DateInput label={t('invoices.period_to')} id={`${idCampo}-3`} value={form.period_to} onChange={e => { campos.limpiar('period_to'); setForm(f=>({...f,period_to:e.target.value})) }} />{msg('period_to')}</div>
                <Button onClick={() => generatePreview({ project_id: form.project_id, date_from: form.period_from, date_to: form.period_to, tax_rate: form.tax_rate })} disabled={!form.project_id}>
                  {t('invoices.generate_lines')}
                </Button>
              </div>
              {previewData && <div className="invs-mensaje-exito">{t('invoices.preview_success', { count: previewData.imputation_count, subtotal: fmtMoneda(previewData.subtotal ?? 0, { moneda: previewData.currency }), total: fmtMoneda(previewData.total ?? 0, { moneda: previewData.currency }) })}</div>}
            </div>

            <div className="ui-rejilla-campos">
              <FormField label={t('invoices.client_label')} error={campos.de('client_id')}>
                <ClientSelect
                  value={form.client_id}
                  onChange={(id, client) => { campos.limpiar('client_id'); setForm(f => ({...f, client_id: id, client_name: client ? (client.name ?? '') : ''})) }}
                />
              </FormField>
              <Input error={campos.de('client_email')} label={t('invoices.client_email')} id={`${idCampo}-4`} value={form.client_email} onChange={e => { campos.limpiar('client_email'); setForm(f=>({...f,client_email:e.target.value})) }} />
              <Input error={campos.de('client_vat')} label={t('invoices.client_vat')} id={`${idCampo}-5`} value={form.client_vat} onChange={e => { campos.limpiar('client_vat'); setForm(f=>({...f,client_vat:e.target.value})) }} />
              <Input error={campos.de('po_reference')} label={t('invoices.po_reference')} id={`${idCampo}-6`} value={form.po_reference||''} onChange={e => { campos.limpiar('po_reference'); setForm(f=>({...f,po_reference:e.target.value})) }} />
              <DateInput error={campos.de('issue_date')} label={t('invoices.issue_date_label')} id={`${idCampo}-7`} value={form.issue_date} onChange={e => { campos.limpiar('issue_date'); setForm(f=>({...f,issue_date:e.target.value})) }} />
              <DateInput error={campos.de('due_date')} label={t('invoices.due_date_label')} id={`${idCampo}-8`} value={form.due_date} onChange={e => { campos.limpiar('due_date'); setForm(f=>({...f,due_date:e.target.value})) }} />
              <Input error={campos.de('tax_rate')} label={t('invoices.tax_rate')} id={`${idCampo}-9`} type="number" value={form.tax_rate} onChange={e => { campos.limpiar('tax_rate'); setIvaTocado(true); setForm(f=>({...f,tax_rate:+e.target.value})) }} />
              <Input error={campos.de('notes')} label={t('invoices.notes')} id={`${idCampo}-10`} value={form.notes} onChange={e => { campos.limpiar('notes'); setForm(f=>({...f,notes:e.target.value})) }} />
            </div>

            {/* Lines preview */}
            {form.lines.length > 0 && (
              <div className="invs-caja-resumen">
                <div className="invs-titulo-lineas">{t('invoices.invoice_lines')}</div>
                {form.lines.map((l,i) => (
                  <div key={i} className="invs-rejilla-linea">
                    <span>{l.description}</span>
                    <span className="invs-cantidad-linea">{l.quantity} h</span>
                    <span className="invs-cantidad-linea">{fmtMoneda(l.unit_price, { moneda: previewData?.currency||summary?.currency })}/h</span>
                    <span className="invs-importe-linea">{fmtMoneda(l.amount, { moneda: previewData?.currency||summary?.currency })}</span>
                  </div>
                ))}
              </div>
            )}

          </div>
          <PieDeModal>
            <Button variant="secondary" onClick={cerrarAlta}>{t('invoices.cancel')}</Button>
            <Button onClick={() => create(form)} loading={isPending} disabled={!form.client_id || !form.issue_date}>
              {isPending ? t('invoices.creating') : t('invoices.create_invoice')}
            </Button>
          </PieDeModal>
        </Modal>
      )}
      </>)}
      </div>
    </PageShell>
  )
}

export default function InvoicesPage(): JSX.Element {
  return <InvoicesTab />
}
