import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { contractsApi } from '../services/api'
import type { ContratoDeServicio as Contract } from '../services/api/tipos-finanzas'
import { Button, Spinner, EmptyState, KpiCard, useSort, SortableTH, CabeceraSinOrden, Pulsable, Select } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Building2, CalendarClock, ClipboardList, Coins, LayoutGrid, List, Plus, ScrollText, Wrench } from 'lucide-react'
import { fmtDate, fmtNumber } from '../utils/helpers'
import { useAppT } from '../i18n/AppLangContext'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { useTono, useUmbrales } from '../hooks/useOrgSettings'
import FichaDeContrato from '../components/contratos/FichaDeContrato'
import FormularioDeContrato from '../components/contratos/FormularioDeContrato'
import { STATUS_COLOR, colorVar } from '../components/contratos/comun'
import './ContractsPage.css'

export default function ContractsPage(): JSX.Element {
  const t = useAppT()
  const tono = useTono()
  const horizonteDeVencimiento = useUmbrales().sueltos.UMBRAL_VENCIMIENTO_HORIZONTE_DIAS
  const fmtMoneda = useFormatoMoneda()
  const [alta, abrirAlta, cerrarAlta] = useFichaEnUrl('create')   // `/contracts?create=1` (menú «Crear»)
  const [abierto, abrir, cerrar] = useFichaEnUrl()
  const [statusFilter, setStatusFilter] = useState('')
  const [view, setView] = useState('list')

  const { data: contracts = [], isLoading } = useQuery<Contract[]>({
    queryKey: ['contracts', statusFilter],
    queryFn: () => contractsApi.list(statusFilter ? { status: statusFilter } : {}).then(r => r.data),
  })

  const dinero = (n: number | null | undefined) => fmtMoneda(n, { decimales: 0 })
  const importeCorto = (c: Contract) => c.total_amount ? dinero(c.total_amount)
    : c.monthly_retainer ? t('contractspage.por_mes_corto', { importe: dinero(c.monthly_retainer) })
    : c.hours_bag ? `${fmtNumber(c.hours_bag, 0)}h` : '—'
  const estadoDe = (c: Contract) => (STATUS_COLOR[c.status || ''] ? c.status! : 'draft')

  // Contratos que vencen en el horizonte de la empresa (UMBRAL_VENCIMIENTO_HORIZONTE_DIAS, 90 por defecto; 19-11-2026)
  const today = new Date()
  const expiring = contracts.filter(c => {
    if (!c.end_date || c.status === 'cancelled' || c.status === 'expired') return false
    const end = new Date(c.end_date)
    const daysLeft = Math.ceil((end.getTime() - today.getTime()) / (1000 * 60 * 60 * 24))
    return daysLeft >= 0 && daysLeft <= horizonteDeVencimiento
  }).map(c => {
    const daysLeft = Math.ceil((new Date(c.end_date!).getTime() - today.getTime()) / (1000 * 60 * 60 * 24))
    return { ...c, daysLeft }
  }).sort((a, b) => a.daysLeft - b.daysLeft)

  const totalValue = contracts.reduce((s, c) => {
    const totalAmount = Number(c.total_amount) || 0
    const retainer = Number(c.monthly_retainer) || 0
    return s + (totalAmount > 0 ? totalAmount : retainer * 12)
  }, 0)
  const active = contracts.filter(c => c.status === 'active').length
  const { sort: contractSort, setSort: setContractSort, sortedData: sortedContracts } = useSort<Contract>(contracts, 'name')

  const otsAbiertas = contracts.reduce((s, c) => s + (c.work_orders?.filter(w => w.status === 'open').length || 0), 0)
  const newContractButton = (
    <Button onClick={() => abrirAlta('1')} icon={<Plus />}>{t('contracts.new_contract')}</Button>
  )

  return (
    <PageShell>
      <PageHeader
        icon={<ScrollText />}
        title={t('nav.contracts')}
        subtitle={t('contracts.subtitle')}
        actions={newContractButton}
      />
      <div className="ds-page">

      <div className="ds-toolbar">
        <Select suelto placeholder={false} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
          aria-label={t('contractspage.filtrar_estado')} className="ctr-input ctr-input--auto">
          <option value="">{t('contracts.todos_los_estados')}</option>
          {Object.keys(STATUS_COLOR).map(v => <option key={v} value={v}>{t(`contractspage.estado_${v}`)}</option>)}
        </Select>
        <div className="ds-toolbar__spacer" />
        <div className="ds-segmented" role="group" aria-label={t('proyectos_ui.vista')}>
          {[
            { v: 'list', label: t('proyectos_ui.vista_lista'), Icon: List },
            { v: 'grid', label: t('proyectos_ui.vista_tarjetas'), Icon: LayoutGrid },
          ].map(({ v, label, Icon }) => (
            <Pulsable aria-label={label} key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)} title={label}>
              <Icon size={12} />
            </Pulsable>
          ))}
        </div>
      </div>

      {/* Banner de contratos próximos a vencer */}
      {expiring.length > 0 && (
        <div>
          {expiring.map(c => {
            const tonoVencimiento = tono('vencimiento', c.daysLeft)
            const nivel = tonoVencimiento === 'success' ? 'accent' : tonoVencimiento
            return (
              <Pulsable key={c.id} type="button" className={`ctr-expiring ctr-expiring--${nivel}`}
                onClick={() => abrir(c.id)}>
                <span className="ctr-expiring__icon" aria-hidden="true"><CalendarClock size={16} /></span>
                <div className="u-flex1-min0">
                  <span className="ctr-expiring__name">
                    {c.code} — {c.name}
                  </span>
                  <span className="ctr-expiring__client">
                    {c.client_name}
                  </span>
                </div>
                <div className="ctr-expiring__days">
                  {c.daysLeft === 0 ? t('contractspage.vence_hoy') : t(c.daysLeft === 1 ? 'contractspage.vence_en_uno' : 'contractspage.vence_en', { count: c.daysLeft })}
                </div>
              </Pulsable>
            )
          })}
        </div>
      )}

      {/* Stats */}
      <div className="ds-grid-stats">
        <KpiCard label={t('contractspage.kpi_total')} value={contracts.length} icon={<ScrollText />} onClick={() => setStatusFilter('')} />
        <KpiCard label={t('contractspage.kpi_activos')} value={active} accent icon={<ClipboardList />} onClick={() => setStatusFilter('active')} />
        <KpiCard label={t('contractspage.kpi_valor')} value={dinero(totalValue)} icon={<Coins />} />
        <KpiCard label={t('contractspage.kpi_ots_abiertas')} value={otsAbiertas} warning={otsAbiertas > 0} icon={<Wrench />} />
      </div>

      {isLoading ? <Spinner /> : contracts.length === 0 ? (
        <EmptyState icon={<ScrollText />} title={t('contracts.no_contracts')} description={t('contractspage.crea_primer_contrato')} action={newContractButton} />
      ) : view === 'list' ? (
        <div className="ctr-table">
          <div className="ctr-table__inner">
          <div className="ctr-table__head">
            <SortableTH col="name" sort={contractSort} onSort={setContractSort}>{t('contractspage.col_contrato')}</SortableTH>
            <SortableTH col="contract_type_label" sort={contractSort} onSort={setContractSort}>{t('contractspage.col_tipo')}</SortableTH>
            <SortableTH col="total_amount" sort={contractSort} onSort={setContractSort}>{t('contractspage.dato_importe')}</SortableTH>
            <SortableTH col="start_date" sort={contractSort} onSort={setContractSort}>{t('contractspage.dato_inicio')}</SortableTH>
            <SortableTH col="end_date" sort={contractSort} onSort={setContractSort}>{t('contractspage.dato_fin')}</SortableTH>
            <CabeceraSinOrden>{t('contractspage.campo_estado_corto')}</CabeceraSinOrden><CabeceraSinOrden>{t('contractspage.col_ots')}</CabeceraSinOrden>
          </div>
          {sortedContracts.map(c => {
            const estado = estadoDe(c)
            const vencido = !!c.end_date && new Date(c.end_date) < new Date()
            return (
              <Pulsable key={c.id} type="button" className="ctr-table__row"
                onClick={() => abrir(c.id)}>
                <div className="u-min0">
                  <div className="u-base-600">{c.name}</div>
                  <div className="u-text2-xs">{c.code} · {c.client_name}</div>
                </div>
                <span className="u-text2-sm">{c.contract_type_label}</span>
                <span className="ctr-amount">{importeCorto(c)}</span>
                <span className="u-text2-sm">{c.start_date ? fmtDate(c.start_date) : '—'}</span>
                <span className={vencido ? 'ctr-date is-overdue' : 'ctr-date'}>{c.end_date ? fmtDate(c.end_date) : '—'}</span>
                <span className="ctr-status-text" style={colorVar(STATUS_COLOR[estado])}>{t(`contractspage.estado_${estado}`)}</span>
                <span className="u-text2-sm">{c.work_orders?.length || 0}</span>
              </Pulsable>
            )
          })}
          </div>
        </div>
      ) : (
        <div className="ctr-grid">
          {sortedContracts.map(c => {
            const estado = estadoDe(c)
            const nOts = c.work_orders?.length ?? 0
            return (
              <Pulsable key={c.id} type="button" onClick={() => abrir(c.id)}
                className="ds-card ctr-card" style={colorVar(STATUS_COLOR[estado])}>
                <div className="ctr-card__head">
                  <div className="u-min0">
                    <div className="ctr-card__code">{c.code}</div>
                    <div className="u-md-700">{c.name}</div>
                    {c.client_name && <div className="u-text2-xs-mt2 ctr-ico"><Building2 size={12} aria-hidden="true" />{c.client_name}</div>}
                  </div>
                  <span className="ctr-card__badge">{t(`contractspage.estado_${estado}`)}</span>
                </div>
                <div className="u-mb-10">
                  <span className="ctr-card__amount">{importeCorto(c)}</span>
                </div>
                <div className="ctr-card__meta">
                  {c.contract_type_label && <span className="ctr-ico"><ClipboardList size={12} aria-hidden="true" />{c.contract_type_label}</span>}
                  {nOts > 0 && <span className="ctr-ico"><Wrench size={12} aria-hidden="true" />{t(nOts === 1 ? 'contractspage.n_ot_uno' : 'contractspage.n_ots', { count: nOts })}</span>}
                </div>
                <div className="ctr-card__dates">
                  {c.start_date ? fmtDate(c.start_date) : '—'} – {c.end_date ? <span className={new Date(c.end_date) < new Date() ? 'is-overdue' : undefined}>{fmtDate(c.end_date)}</span> : '—'}
                </div>
              </Pulsable>
            )
          })}
        </div>
      )}

      {alta && <FormularioDeContrato onClose={cerrarAlta} />}
      {abierto && <FichaDeContrato key={abierto} id={abierto} onClose={cerrar} />}
      </div>
    </PageShell>
  )
}
