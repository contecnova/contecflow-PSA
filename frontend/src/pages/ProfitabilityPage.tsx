/**
 * ProfitabilityPage — rentabilidad por proyecto (/profitability).
 *
 * 16-11-2026: pasada de diseño. El filtro de estado sale de la cabecera a una
 * barra bajo ella; KPIs con KpiCard e icono lucide (antes emojis y cifras en
 * monoespaciada); vacíos con icono lucide (antes emojis como icono); botones y
 * campos del kit (antes «＋», papelera emoji, campos grises); EVM con KpiCard y
 * StatusBadge (antes emojis de semáforo en los textos).
 */
import { useState, type CSSProperties, useId } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { calculadoEn, profitabilityApi } from '../services/api'
import type { HitoDeRentabilidad, RentabilidadDetallada, ResumenDeRentabilidad } from '../services/api/tipos-finanzas'
import { CalculadoEn, Card, Button, Modal, PieDeModal, Spinner, EmptyState, Input, KpiCard, Checkbox, Select, IconButton } from '../components/ui'
import StatusBadge from '../components/ui/StatusBadge'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { TrendingUp, Pencil, Plus, Trash2, CalendarDays, Wallet, Receipt, PieChart, Percent, FolderOpen, Users, Flag, Coins, ArrowRight } from 'lucide-react'
import { fmtCurrency, fmtHours, fmtDate, extractErr, fmtFijo } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts'
import { useAppT } from '../i18n/AppLangContext'
import DateInput from '../components/ui/DateInput'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import EvolucionDelMargen from './profitability/EvolucionDelMargen'
import FiltroTipoDeCliente, { paramsDeTipo, type TipoDeCliente } from '../components/FiltroTipoDeCliente'
import './ProfitabilityPage.css'
import { TOOLTIP_SUPERFICIE_3_REDONDO_XS } from '../constants/estilosGrafico'
type MilestoneItem = HitoDeRentabilidad



// ─────────────────────────────────────────────────────────────────────────────
// El color de una cifra de dinero
//
// Auditoria 2026-09 (modo estricto): los 20 errores de este fichero eran todos
// la misma pregunta —«¿de que color pinto un margen que puede no venir?»— y la
// respuesta que daba el codigo era, sin querer, **verde**: en JavaScript
// `undefined < 0` es `false`, asi que un margen ausente caia en la rama buena de
// cada ternaria y se pintaba como si el proyecto fuera bien.
//
// Se corrige a proposito: sin dato el color es **neutro**. Un dato que falta no
// es un dato bueno, y en una pantalla de rentabilidad esa diferencia se lee como
// una afirmacion sobre el negocio. Es un cambio de comportamiento, y va escrito
// aqui para que se vea que es intencionado y no un efecto colateral de tipar.
// ─────────────────────────────────────────────────────────────────────────────

/** Neutro: ni bien ni mal, porque no hay dato. */
const SIN_DATO = 'var(--text-3)'

/** Verde por encima de cero, rojo por debajo, neutro sin dato. */
function colorDeSigno(valor?: number, positivo = 'var(--accent)'): string {
  if (valor == null) return SIN_DATO
  return valor >= 0 ? positivo : 'var(--danger)'
}

/** El semaforo de un margen en porcentaje, con los cortes del negocio. */
function colorDeMargen(pct?: number, cortes: number[] = [0, 15, 30]): string {
  if (pct == null) return SIN_DATO
  const [malo, flojo, medio] = cortes as [number, number, number]
  if (pct < malo) return 'var(--danger)'
  if (pct < flojo) return 'var(--warning)'
  if (pct < medio) return 'var(--accent)'
  return 'var(--success)'
}

function MarginBar({ margin_pct }: { margin_pct: number }) {
  const color = margin_pct < 0 ? 'var(--danger)' : margin_pct < 15 ? 'var(--warning)' : margin_pct < 30 ? 'var(--accent)' : 'var(--success)'
  const w = Math.min(Math.abs(margin_pct), 100)
  return (
    <div className="prof-barra">
      <div className="prof-barra__relleno" style={{ '--prof-izq': margin_pct < 0 ? `${50 - w/2}%` : '0', '--prof-ancho': `${margin_pct < 0 ? w/2 : Math.min(margin_pct, 100)}%`, '--prof-color': color } as CSSProperties} />
    </div>
  )
}

function MilestoneRow({ m, projectId, gestiona }: { m: MilestoneItem; projectId: string | number; gestiona: boolean }) {
  const [editando, setEditando] = useState(false)
  const qc = useQueryClient()
  // El importe del hito se da en la moneda de la empresa (el formulario la pide con su símbolo).
  const monedaEmpresa = useFormatoMoneda().moneda
  const toast = useToast()
  const t = useAppT()
  const { mutate: update } = useMutation({
    mutationFn: (data: Partial<MilestoneItem>) => profitabilityApi.updateMilestone(projectId, m.id, data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['profitability-detail', projectId] }) },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: del } = useMutation({
    mutationFn: () => profitabilityApi.deleteMilestone(projectId, m.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['profitability-detail', projectId] }),
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (editando) return <FormularioDeHito projectId={projectId} hito={m} onClose={() => setEditando(false)} />
  return (
    <div className={`ds-card ds-card--compacto prof-hito${m.is_completed ? ' prof-hito--hecho' : ''}`}>
      <Checkbox aria-label={m.name} disabled={!gestiona} checked={!!m.is_completed} onChange={v => update({ is_completed: v, completed_date: v ? new Date().toISOString().split('T')[0] : null })} />
      <div className="u-flex1-min0">
        <div className="prof-hito__nombre">{m.name}</div>
        {m.due_date && <div className={`prof-hito__fecha${new Date(m.due_date) < new Date() && !m.is_completed ? ' prof-hito__fecha--vencida' : ''}`}><CalendarDays size={12} aria-hidden /> {fmtDate(m.due_date)}</div>}
      </div>
      {m.billing_amount && (
        <div className="prof-text">
          <div className="prof-cifra prof-cifra--ok">{fmtCurrency(m.billing_amount, monedaEmpresa)}</div>
          {m.billing_pct && <div className="u-text2-2xs">{t('rentabilidad_ui.pct_contrato', { n: m.billing_pct })}</div>}
        </div>
      )}
      <div className="u-row-center-6">
        {/* Se factura en Facturación por hitos, que pide aprobación y genera la factura (revisión 2026-11). */}
        {m.is_completed && !m.is_billed && (
          <Link to="/milestone-billing" className="prof-enlace">{t('rentabilidad_ui.facturar_en_hitos')} <ArrowRight size={12} aria-hidden /></Link>
        )}
        {m.is_billed && <StatusBadge kind="success" caps={false}>{t('rentabilidad_ui.facturado')}</StatusBadge>}
        {gestiona && !m.is_billed && <IconButton variante="caja" ariaLabel={t('hitos.editar', { nombre: m.name })} onClick={() => setEditando(true)}><Pencil aria-hidden /></IconButton>}
        {gestiona && !m.is_billed && <IconButton variante="caja" tono="peligro" ariaLabel={t('rentabilidad_ui.eliminar_hito')} title={t('rentabilidad_ui.eliminar_hito')} onClick={() => { openConfirmGlobal({ message: t('rentabilidad_ui.eliminar_hito_confirm'), onConfirm: () => del(), danger: true }) }}><Trash2 aria-hidden /></IconButton>}
      </div>
    </div>
  )
}

/** Alta y edición de un hito; al editar solo se manda lo cambiado (con porcentaje, el importe que llega puede ser el calculado). */
function FormularioDeHito({ projectId, hito, onClose }: { projectId: string | number; hito?: MilestoneItem; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { simbolo } = useFormatoMoneda()
  const inicial = { name: hito?.name ?? '', due_date: hito?.due_date ?? '', billing_amount: String(hito?.billing_amount ?? ''), billing_pct: String(hito?.billing_pct ?? '') }
  const [form, setForm] = useState(inicial)
  const { mutate: guardar, isPending } = useMutation({
    mutationFn: async () => {
      const claves = Object.keys(form) as (keyof typeof form)[]
      const cambios = Object.fromEntries(claves.filter(k => !hito || form[k] !== inicial[k]).map(k => [k, form[k] || null]))
      if (hito) await profitabilityApi.updateMilestone(projectId, hito.id, cambios)
      else await profitabilityApi.createMilestone(projectId, { ...cambios, sort_order: 0 })
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['profitability-detail', projectId] }); onClose() },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <div className="ds-card ds-card--compacto">
      <div className="ui-rejilla-campos">
        <Input label={t('rentabilidad_ui.nombre')} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder={t('profitability.nombre_del_hito')} />
        <DateInput label={t('rentabilidad_ui.fecha')} id={`${idCampo}-1`} value={form.due_date} onChange={e => setForm(f => ({ ...f, due_date: e.target.value }))} />
        <Input label={t('rentabilidad_ui.importe_moneda', { moneda: simbolo })} type="number" value={form.billing_amount} onChange={e => setForm(f => ({ ...f, billing_amount: e.target.value }))} placeholder={t('profitability.importe_del_hito')} />
        <Input label={t('rentabilidad_ui.pct_contrato_label')} type="number" value={form.billing_pct} onChange={e => setForm(f => ({ ...f, billing_pct: e.target.value }))} placeholder={t('profitability.porcentaje_del_contrato')} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button icon={hito ? undefined : <Plus />} onClick={() => guardar()} loading={isPending} disabled={!form.name.trim()}>{t(hito ? 'common.save' : 'profitability.anadir')}</Button>
      </PieDeModal>
    </div>
  )
}

/** Personas que se ven de entrada; el resto, con «ver todas». */
const PERSONAS_VISIBLES = 6

function ProjectDetail({ projectId, onClose }: { projectId: string | number; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const [showAddMilestone, setShowAddMilestone] = useState(false)
  const [todas, setTodas] = useState(false)
  const gestiona = useAuth().puede('finanzas.gestionar')

  const { data, isLoading } = useQuery<RentabilidadDetallada>({
    queryKey: ['profitability-detail', projectId],
    queryFn: () => profitabilityApi.get(projectId).then(r => r.data),
  })
  // Las cifras vienen en la moneda de informe (la de la empresa: `reporting_currency`).
  const moneda = data?.reporting_currency || fmtMoneda.moneda

  if (isLoading) return <Modal open title={t('rentabilidad_ui.cargando')} onClose={onClose}><Spinner /></Modal>
  if (!data) return null

  const margenMalo = data.margin_pct < 0
  const margenFlojo = !margenMalo && data.margin_pct < 15
  const riesgo = data.risk_flag === 'critical' ? { kind: 'danger' as const, label: t('rentabilidad_ui.riesgo_alto') }
    : data.risk_flag === 'warning' ? { kind: 'warning' as const, label: t('rentabilidad_ui.atencion') }
    : { kind: 'success' as const, label: t('rentabilidad_ui.ok') }

  return (
    <Modal open title={`${data.project_code} — ${data.project_name}`} onClose={onClose} size="lg">
      {/* KPIs */}
      <div className="u-stack-16">
      <div className="u-text2-sm u-wrap-8">
        <EnlaceAFicha tipo="proyecto" id={data.project_id} codigo={data.project_code} nombre={data.project_name} />
        {data.client_name && <EnlaceAFicha tipo="cliente" id={data.client_id} nombre={data.client_name} />}
      </div>
      <div className="ds-grid-stats">
        <KpiCard icon={<Wallet />} label={t('rentabilidad_ui.ingresos')} value={fmtCurrency(data.billing_revenue, moneda)} />
        <KpiCard icon={<Receipt />} label={t('rentabilidad_ui.coste')} value={fmtCurrency(data.total_cost ?? data.internal_cost, moneda)} />
        <KpiCard icon={<Coins />} label={t('rentabilidad_ui.margen_bruto')} value={fmtCurrency(data.gross_margin, moneda)} danger={margenMalo} warning={margenFlojo} />
        <KpiCard icon={<Percent />} label={t('rentabilidad_ui.pct_margen')} value={`${fmtFijo(data.margin_pct, 1)}%`} danger={margenMalo} warning={margenFlojo} />
      </div>
      {/* El coste: personal (imputaciones) + gastos del proyecto (su parte del reparto) + subcontrata. */}
      <div className="prof-desglose">
        <span>{t('rentabilidad_ui.personal')} <strong>{fmtCurrency(data.internal_cost, moneda)}</strong></span>
        <span>{t('rentabilidad_ui.gastos')} <strong>{fmtCurrency(data.expenses_cost ?? 0, moneda)}</strong></span>
        <span>{t('rentabilidad_ui.subcontrata')} <strong>{fmtCurrency(data.subcontract_cost ?? 0, moneda)}</strong></span>
      </div>

      {/* Panel EVM — Earned Value Management */}
      {data.eac !== undefined && (
        <Card className="prof-seccion">
          <div className="prof-seccion__cabecera">
            <h4 className="prof-seccion__titulo">{t('rentabilidad_ui.evm')}</h4>
            <StatusBadge kind={riesgo.kind} dot caps={false}>{riesgo.label}</StatusBadge>
          </div>
          <div className="ds-grid-stats">
            <KpiCard label="EAC" value={fmtCurrency(data.eac, moneda)} sub={t('rentabilidad_ui.eac_desc')} danger={data.vac != null && data.vac < 0} />
            <KpiCard label="ETC" value={fmtCurrency(data.etc, moneda)} sub={t('rentabilidad_ui.etc_desc')} />
            <KpiCard label="VAC" value={fmtCurrency(data.vac, moneda)} sub={t('rentabilidad_ui.vac_desc')} danger={data.vac != null && data.vac < 0} />
            <KpiCard label={t('rentabilidad_ui.margen_final')} value={data.margin_at_completion == null ? '—' : `${fmtFijo(data.margin_at_completion, 1)}%`} sub={t('rentabilidad_ui.margen_final_desc')} danger={data.margin_at_completion != null && data.margin_at_completion < 10} />
            <KpiCard label="CPI" value={data.cpi == null ? '—' : fmtFijo(data.cpi, 2)} sub={t('rentabilidad_ui.cpi_desc')} danger={data.cpi != null && data.cpi < 1} />
            <KpiCard label="SPI" value={data.spi == null ? '—' : fmtFijo(data.spi, 2)} sub={t('rentabilidad_ui.spi_desc')} danger={data.spi != null && data.spi < 1} />
            <KpiCard label="CV" value={fmtCurrency(data.cv, moneda)} sub={t('rentabilidad_ui.cv_desc')} danger={data.cv != null && data.cv < 0} />
            <KpiCard label="SV" value={fmtCurrency(data.sv, moneda)} sub={t('rentabilidad_ui.sv_desc')} danger={data.sv != null && data.sv < 0} />
          </div>
          <div className="prof-nota">
            {t('profitability.cpi_1_bajo_coste_spi_1_adelantado')}
          </div>
        </Card>
      )}

      <div className="prof-dos-columnas">
        {/* Hours */}
        <Card className="prof-seccion">
          <h4 className="prof-seccion__titulo">{t('rentabilidad_ui.horas')}</h4>
          {[
            { label: t('rentabilidad_ui.totales'), value: fmtHours(data.total_hours) },
            { label: t('rentabilidad_ui.facturables'), value: fmtHours(data.billable_hours) },
            { label: t('rentabilidad_ui.presupuestadas'), value: data.budget_hours ? fmtHours(data.budget_hours) : '—' },
            { label: t('rentabilidad_ui.tarifa_media_coste'), value: `${fmtMoneda(data.avg_cost_rate)}/h` },
            { label: t('rentabilidad_ui.tarifa_cliente'), value: data.billing_rate ? `${fmtMoneda(data.billing_rate)}/h` : '—' },
          ].map(({ label, value }) => (
            <div className="prof-dato" key={label}>
              <span className="u-text2">{label}</span>
              <span className="u-600">{value}</span>
            </div>
          ))}
        </Card>

        {/* By person */}
        <Card className="prof-seccion">
          <h4 className="prof-seccion__titulo">{t('profitability.por_persona')}</h4>
          {!data.by_person?.length ? <EmptyState icon={<Users />} title={t('profitability.sin_detalle_por_persona')} description={t('rentabilidad_ui.sin_personas_desc')} /> : (
            <>{(todas ? data.by_person : data.by_person.slice(0, PERSONAS_VISIBLES)).map(p => (
              <div className="prof-dato" key={p.user_id}>
                <span className="u-min0"><EnlaceAFicha tipo="persona" id={p.user_id} nombre={p.user_name} /></span>
                <div className="u-row-center-12">
                  <span className="u-text2">{fmtHours(p.hours)}</span>
                  <span className="prof-cifra">{fmtCurrency(p.cost, moneda)}</span>
                </div>
              </div>
            ))}
            {data.by_person.length > PERSONAS_VISIBLES && (
              <Button size="sm" variant="ghost" onClick={() => setTodas(v => !v)}>
                {todas ? t('finanzas88.ver_menos') : t('finanzas88.ver_todos', { n: data.by_person.length })}
              </Button>
            )}</>
          )}
        </Card>
      </div>

      {/* Weekly evolution */}
      {(data.by_week?.length ?? 0) > 0 && (
        <Card className="prof-seccion">
          <h4 className="prof-seccion__titulo">{t('profitability.evolucion_semanal')}</h4>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={data.by_week} margin={{ top: 0, right: 0, left: -20, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--surface-4)" />
              <XAxis dataKey="week" tick={{ fontSize: "var(--text-2xs)", fill: 'var(--text-2)' }} tickFormatter={w => w.slice(5)} angle={-30} textAnchor="end" />
              <YAxis tick={{ fontSize: "var(--text-2xs)", fill: 'var(--text-2)' }} />
              <Tooltip contentStyle={TOOLTIP_SUPERFICIE_3_REDONDO_XS} formatter={v => [`${fmtFijo(v as number, 1)}h`, t('rentabilidad_ui.horas')]} />
              <Bar dataKey="hours" fill="var(--accent)" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      )}

      {/* Milestones */}
      <Card className="prof-seccion">
        <div className="prof-seccion__cabecera">
          <h4 className="prof-seccion__titulo">{t('profitability.hitos_de_facturacion')}</h4>
          {gestiona && <Button size="sm" onClick={() => setShowAddMilestone(true)} icon={<Plus />}>{t('profitability.anadir_hito')}</Button>}
        </div>
        {!data.milestones?.length ? (
          <EmptyState icon={<Flag />} title={t('profitability.sin_hitos_de_facturacion')} description={t('rentabilidad_ui.sin_hitos_desc')} />
        ) : (
          <div className="u-stack-8">
            {(data.milestones ?? []).map(m => (
              <MilestoneRow key={m.id} m={m} projectId={projectId} gestiona={gestiona} />
            ))}
            <div className="prof-total">
              <span className="u-text2">{t('rentabilidad_ui.total_facturado')}</span>
              <span className="prof-cifra prof-cifra--ok">
                {fmtCurrency((data.milestones ?? []).filter(m => m.is_billed).reduce((s, m) => s + (m.billing_amount || 0), 0), fmtMoneda.moneda)}
              </span>
            </div>
          </div>
        )}

        {showAddMilestone && <FormularioDeHito projectId={projectId} onClose={() => setShowAddMilestone(false)} />}
      </Card>
      </div>
    </Modal>
  )
}

export default function ProfitabilityPage() {
  const t = useAppT()
  const monedaEmpresa = useFormatoMoneda().moneda
  const [selectedProject, setSelectedProject] = useState<string | number | null>(null)
  const [statusFilter, setStatusFilter] = useState('active')
  // Rev. 193: proyectos de clientes externos o de unidades internas.
  const [tipoCliente, setTipoCliente] = useState<TipoDeCliente>('')

  // PENDIENTE 159: con la hora del cálculo del resumen precalculado (cabecera `X-Calculado-En`).
  const { data, isLoading } = useQuery<ResumenDeRentabilidad & { calculadoEn: string | null }>({
    queryKey: ['profitability-summary', statusFilter, tipoCliente],
    queryFn: () => profitabilityApi.summary({ status: statusFilter, ...paramsDeTipo(tipoCliente) })
      .then(r => ({ ...r.data, calculadoEn: calculadoEn(r) })),
  })

  const projects = data?.projects || []
  const portfolio: Partial<ResumenDeRentabilidad['portfolio']> = data?.portfolio ?? {}

  return (
    <PageShell>
      <PageHeader
        icon={<TrendingUp />}
        title={t('profitability.title')}
        subtitle={t('profitability.subtitle')}
        showListExport={false}
      />

      <div className="u-stack-16">
      <div className="ds-toolbar">
        <Select suelto placeholder={false} className="prof-filtro" aria-label={t('rentabilidad_ui.filtro_estado')} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          <option value="active">{t('rentabilidad_ui.proyectos_activos')}</option>
          <option value="closed">{t('rentabilidad_ui.cerrados')}</option>
        </Select>
        <FiltroTipoDeCliente className="prof-filtro" value={tipoCliente} onChange={setTipoCliente} />
        <CalculadoEn fecha={data?.calculadoEn} />
      </div>

      {/* Portfolio KPIs */}
      {(portfolio.project_count ?? 0) > 0 && (
        <div className="ds-grid-stats">
          <KpiCard icon={<Wallet />} label={t('rentabilidad_ui.ingresos_cartera')} value={fmtCurrency(portfolio.total_revenue, monedaEmpresa)} />
          <KpiCard icon={<Receipt />} label={t('rentabilidad_ui.coste_total')} value={fmtCurrency(portfolio.total_cost, monedaEmpresa)} />
          <KpiCard icon={<Coins />} label={t('rentabilidad_ui.margen_total')} value={fmtCurrency(portfolio.total_margin, monedaEmpresa)} danger={portfolio.total_margin != null && portfolio.total_margin < 0} />
          <KpiCard icon={<PieChart />} label={t('rentabilidad_ui.margen_medio')} value={portfolio.margin_pct == null ? '—' : `${fmtFijo(portfolio.margin_pct, 1)}%`}
            danger={portfolio.margin_pct != null && portfolio.margin_pct < 10} warning={portfolio.margin_pct != null && portfolio.margin_pct >= 10 && portfolio.margin_pct < 20} />
          <KpiCard icon={<FolderOpen />} label={t('rentabilidad_ui.proyectos')} value={portfolio.project_count} />
        </div>
      )}

      {/* 17-11-2026: evolución de ingreso, coste y margen con periodo libre y desglose. */}
      <EvolucionDelMargen />

      {isLoading ? <Spinner /> : projects.length === 0 ? (
        <EmptyState icon={<TrendingUp />} title={t('profitability.sin_datos_de_rentabilidad')} description={t('rentabilidad_ui.sin_datos_desc')} />
      ) : (
        <>
          {/* Chart */}
          <Card className="prof-seccion">
            <h3 className="prof-seccion__titulo">{t('profitability.margen_por_proyecto')}</h3>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={projects.slice().reverse()} margin={{ top: 0, right: 0, left: 0, bottom: 60 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--surface-4)" />
                <XAxis dataKey="project_code" tick={{ fontSize: "var(--text-xs)", fill: 'var(--text-2)' }} angle={-35} textAnchor="end" />
                <YAxis tick={{ fontSize: "var(--text-xs)", fill: 'var(--text-2)' }} tickFormatter={v => `${fmtFijo(v, 0)}%`} />
                <Tooltip contentStyle={TOOLTIP_SUPERFICIE_3_REDONDO_XS} formatter={v => [`${fmtFijo(v as number, 1)}%`, t('rentabilidad_ui.margen')]} />
                <Bar dataKey="margin_pct" radius={[3, 3, 0, 0]}>
                  {projects.slice().reverse().map((p, i) => (
                    <Cell key={i} fill={colorDeMargen(p.margin_pct)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>

          {/* Table */}
          <div className="ds-card ds-card--plano">
            <div className="prof-tabla-scroll">
            <div className="prof-fila prof-fila--cabecera">
              <span>{t('rentabilidad_ui.proyecto')}</span><span>{t('rentabilidad_ui.ingresos')}</span><span>{t('rentabilidad_ui.coste')}</span><span>{t('rentabilidad_ui.margen')}</span><span>{t('rentabilidad_ui.pct_margen')}</span><span>{t('rentabilidad_ui.horas')}</span><span></span>
            </div>
            {projects.map(p => (
              <div className="prof-fila" key={p.project_id}
                role="button" tabIndex={0}
                onKeyDown={e => { if ((e.key === 'Enter' || e.key === ' ') && p.project_id != null) { e.preventDefault(); setSelectedProject(p.project_id) } }}
                onClick={() => p.project_id != null && setSelectedProject(p.project_id)}>
                <div className="u-min0">
                  <div className="u-base-600">{p.project_name}</div>
                  <div className="u-text2-xs">{p.project_code} · {p.client_name || p.department || '—'}</div>
                </div>
                <span className="prof-cifra">{fmtCurrency(p.billing_revenue, p.reporting_currency || monedaEmpresa)}</span>
                <span className="prof-cifra">{fmtCurrency(p.total_cost ?? p.internal_cost, p.reporting_currency || monedaEmpresa)}</span>
                <span className="prof-cifra prof-cifra--fuerte prof-cifra--color" style={{ '--prof-color': colorDeSigno(p.gross_margin) } as CSSProperties}>{fmtCurrency(p.gross_margin, p.reporting_currency || monedaEmpresa)}</span>
                <div>
                  <div className="prof-cifra prof-cifra--fuerte prof-cifra--color prof-cifra--barra" style={{ '--prof-color': colorDeMargen(p.margin_pct, [0, 15, Infinity]) } as CSSProperties}>{p.margin_pct == null ? '—' : `${fmtFijo(p.margin_pct, 1)}%`}</div>
                  <MarginBar margin_pct={p.margin_pct ?? 0} />
                </div>
                <span className="u-text2-sm">{fmtHours(p.total_hours)}</span>
                <Button size="sm" variant="secondary" onClick={e => { e.stopPropagation(); if (p.project_id != null) setSelectedProject(p.project_id) }}>{t('rentabilidad_ui.detalle')}</Button>
              </div>
            ))}
            </div>
          </div>
        </>
      )}
      </div>

      {selectedProject && <ProjectDetail projectId={selectedProject} onClose={() => setSelectedProject(null)} />}
    </PageShell>
  )
}