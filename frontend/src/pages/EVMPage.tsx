/**
 * EVMPage — Earned Value Management
 * Vista de cartera con CPI, SPI, EAC, VAC, TCPI para todos los proyectos activos.
 * Drill-down por proyecto con métricas completas y gauge visual.
 */
import React, { type CSSProperties, useState } from 'react';
import type { ComponentType } from 'react';
import { useQuery } from '@tanstack/react-query';
import { projectsApi } from '../services/api';
import { TrendingUp, TrendingDown, AlertTriangle, CheckCircle, Clock, DollarSign, Target, BarChart2, ChevronRight, X } from 'lucide-react';
import PageHeader from '../components/layout/PageHeader';
import PageShell from '../components/layout/PageShell'
import { KpiCard, EmptyState, Spinner, Button, Modal, TablaSimple } from '../components/ui';
import { useAppT } from '../i18n/AppLangContext';
import { localeActivo, fmtDate } from '../utils/helpers';

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { STALE_DEFAULT_MS } from '../constants/timings'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import './EVMPage.css'
type IdType = string | number
type HealthKey = 'green' | 'yellow' | 'red' | 'grey'

interface EvmData {
  project_id?: IdType
  project_name?: string
  project_code?: string
  start_date?: string
  planned_end?: string
  done_tasks?: number
  total_tasks?: number
  health?: HealthKey
  pct_complete?: number
  pct_time_elapsed?: number
  bac?: number
  pv?: number
  ev?: number
  ac?: number
  cpi?: number
  spi?: number
  tcpi?: number
  // Semáforo calculado en el servidor con los umbrales de Admin (EVM_INDEX_*).
  cpi_status?: HealthKey
  spi_status?: HealthKey
  tcpi_status?: HealthKey
  cv?: number
  sv?: number
  eac?: number
  etc?: number
  vac?: number
}

// ── helpers ─────────────────────────────────────────────────────────────────
const fmt = (n: number | null | undefined, dec = 2) => n == null ? '—' : Number(n).toLocaleString(localeActivo(), { minimumFractionDigits: dec, maximumFractionDigits: dec });
const fmtPct = (n: number | null | undefined) => n == null ? '—' : `${fmt(n, 1)} %`;
const fmtIdx = (n: number | null | undefined) => n == null ? '—' : fmt(n, 3);

const HEALTH_COLOR: Record<HealthKey, string> = { green: 'var(--success)', yellow: 'var(--warning)', red: 'var(--danger)', grey: 'var(--text-3)' };
const HEALTH_LABEL: Record<HealthKey, string> = { green: 'pagina_evm.en_control', yellow: 'pagina_evm.atencion', red: 'pagina_evm.en_riesgo_2', grey: 'pagina_evm.sin_datos' };
const HEALTH_ICON: Record<HealthKey, ComponentType<{ size?: number; color?: string }>>  = {
  green: CheckCircle as unknown as ComponentType<{ size?: number; color?: string }>,
  yellow: AlertTriangle as unknown as ComponentType<{ size?: number; color?: string }>,
  red: AlertTriangle as unknown as ComponentType<{ size?: number; color?: string }>,
  grey: Clock as unknown as ComponentType<{ size?: number; color?: string }>,
};

const COLOR_DE_ESTADO: Record<string, string> = { green: 'var(--success)', yellow: 'var(--warning)', red: 'var(--danger)', grey: 'var(--text-3)' };

// Revisión 2026-11: el color sale del estado que da el servidor; antes cada
// pantalla tenía sus umbrales y el de TCPI estaba al revés (más alto es peor).
function IndexBadge({ label, value, status, format = fmtIdx }: { label: string; value?: number | null; status?: string; format?: (n: number | null | undefined) => string }) {
  const color = value == null ? 'var(--text-3)' : status ? (COLOR_DE_ESTADO[status] ?? 'var(--text-1)') : 'var(--text-1)';
  return (
    <div className="evm-card">
      <div className="evm-box">{label}</div>
      <div className="evm-box-2 evm-page-valor-coloreado" style={{ '--evmpage-color': color } as CSSProperties}>{format(value)}</div>
    </div>
  );
}

function VarianceBadge({ label, value }: { label: string; value?: number | null }) {
  const fmtMoneda = useFormatoMoneda()
  const pos = value == null ? null : value >= 0;
  const color = pos == null ? 'var(--text-3)' : pos ? 'var(--success)' : 'var(--danger)';
  const Icon  = pos == null ? null : pos ? TrendingUp : TrendingDown;
  return (
    <div className="evm-card">
      <div className="evm-box">{label}</div>
      <div className="u-row-center-6 evm-page-valor-coloreado" style={{ '--evmpage-color': color } as CSSProperties}>
        {Icon && <Icon size={14} />}
        <span className="evm-label">{fmtMoneda(value, { decimales: 0 })}</span>
      </div>
    </div>
  );
}

function ProgressBar({ pct, color = 'var(--accent)', label }: { pct?: number | null; color?: string; label?: string }) {
  return (
    <div>
      {label && <div className="evm-box">{label}</div>}
      <div className="evm-card-2">
        <div className="evm-box-3 evm-page-barra-dinamica" style={{ '--evmpage-width': `${Math.min(pct ?? 0, 100)}%`, '--evmpage-background': color } as CSSProperties} />
      </div>
      <div className="u-text2-xs-mt2">{fmtPct(pct)}</div>
    </div>
  );
}

// ── Detail panel ─────────────────────────────────────────────────────────────
function EVMDetail({ projectId, onClose }: { projectId: IdType | null; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const fmtEurDetalle = (n: number | null | undefined) => fmtMoneda(n, { decimales: 0 })
  const t = useAppT()
  const { data: dataRaw, isLoading, isError } = useQuery({
    queryKey: ['evm', projectId],
    queryFn: () => projectsApi.evm(String(projectId)).then(r => r.data),
    enabled: !!projectId,
  });
  const data = (dataRaw ?? null) as EvmData | null

  // D-36 (duplicados, 30-11-2026): `Modal` del kit (título, subtítulo y pie); antes un
  // `role="dialog"` propio con su capa.
  return (
    <Modal open={Boolean(projectId)} onClose={onClose} size="lg" avisarSinGuardar={false}
      title={data?.project_name || 'EVM'}
      subtitle={data ? <>
        <EnlaceAFicha tipo="proyecto" id={String(projectId)}>{t('common.abrir_proyecto')}</EnlaceAFicha>{' · '}
        {fmtDate(data.start_date)} – {data.planned_end ? fmtDate(data.planned_end) : t('pagina_evm.sin_fecha_fin')}
        {' · '}{data.done_tasks}/{data.total_tasks}{' '}{t('pagina_evm.tareas_completadas')}
      </> : undefined}
      footer={<Button variant="secondary" onClick={onClose}>{t('pagina_evm.cerrar')}</Button>}>
        {isLoading && <div className="u-text3">{t('evm.calculando_metricas_evm')}</div>}
        {isError  && <div className="u-danger">{t('evm.error_al_cargar_metricas')}</div>}
        {data && <>
          {/* Salud */}
          <div className="evm-row-2">
            <div className="evm-row-3 evm-page-valor-coloreado" style={{ '--evmpage-color': HEALTH_COLOR[data.health ?? 'grey'] } as CSSProperties}>
              {React.createElement(HEALTH_ICON[data.health || 'grey'], { size: 16 })}
              {t(HEALTH_LABEL[data.health || 'grey'])}
            </div>
          </div>

          {/* Progress */}
          <div className="evm-grid">
            <ProgressBar pct={data.pct_complete} label={t('pagina_evm.avance_real')} color={HEALTH_COLOR[data.health ?? 'grey']} />
            <ProgressBar pct={data.pct_time_elapsed} label={t('pagina_evm.tiempo_transcurrido')} color="var(--accent)" />
          </div>

          {/* Core values */}
          <div className="u-mb-16">
            <div className="evm-box-6">{t('pagina_evm.valores_base')}</div>
            <div className="evm-row-4">
              <IndexBadge label="BAC" value={data.bac} format={fmtEurDetalle} />
              <IndexBadge label="PV" value={data.pv} format={fmtEurDetalle} />
              <IndexBadge label="EV" value={data.ev} format={fmtEurDetalle} />
              <IndexBadge label="AC" value={data.ac} format={fmtEurDetalle} />
            </div>
          </div>

          {/* Indices */}
          <div className="u-mb-16">
            <div className="evm-box-6">{t('evm.indices_de_rendimiento')}</div>
            <div className="evm-row-4">
              <IndexBadge label="CPI" value={data.cpi} status={data.cpi_status} />
              <IndexBadge label="SPI" value={data.spi} status={data.spi_status} />
              <IndexBadge label="TCPI" value={data.tcpi} status={data.tcpi_status} />
            </div>
          </div>

          {/* Variances */}
          <div className="u-mb-16">
            <div className="evm-box-6">{t('pagina_evm.varianzas')}</div>
            <div className="evm-row-4">
              <VarianceBadge label="CV" value={data.cv} />
              <VarianceBadge label="SV" value={data.sv} />
            </div>
          </div>

          {/* Forecast */}
          <div>
            <div className="evm-box-6">{t('evm.prevision_final')}</div>
            <div className="evm-row-4">
              <IndexBadge label="EAC" value={data.eac} format={fmtEurDetalle} />
              <IndexBadge label="ETC" value={data.etc} format={fmtEurDetalle} />
              <VarianceBadge label="VAC" value={data.vac} />
            </div>
          </div>

          {/* Legend */}
          <div className="evm-card-4">
            <strong>{t('evm.guia_rapida')}</strong> {t('evm.cpi_1_bajo_presupuesto_cpi_1_sobre')}
          </div>
        </>}
    </Modal>
  );
}

// ── Portfolio table ───────────────────────────────────────────────────────────
export default function EVMPage(): JSX.Element {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT();
  const [selected, setSelected] = useState<IdType | null>(null);
  const [filtro, setFiltro] = useState<'health' | 'cpi_status' | 'spi_status' | null>(null);
  const alternar = (f: NonNullable<typeof filtro>) => setFiltro(x => (x === f ? null : f));

  const { data: portfolioRaw = [], isLoading } = useQuery({
    queryKey: ['evm-portfolio'],
    queryFn: () => projectsApi.evmPortfolio().then(r => r.data),
    staleTime: STALE_DEFAULT_MS,
  });
  const portfolio = portfolioRaw as EvmData[]

  return (
    <PageShell>
      <PageHeader
        icon={<BarChart2 />}
        title={t('nav.evm')}
        subtitle={t('evm.subtitle')}
      />

      {/* Summary KPIs */}
      {portfolio.length > 0 && (() => {
        // `flatMap` filtra y estrecha el tipo a la vez: un `filter(x => x != null)`
        // deja el array con el tipo de antes y TypeScript sigue viendo nulos.
        // Índices de la cartera: suma de EV entre suma de AC (o de PV), no la media de índices.
        const conAc = portfolio.filter(p => (p.ac || 0) > 0);
        const sumAc = conAc.reduce((s, p) => s + (p.ac || 0), 0);
        const avgCpi = sumAc > 0 ? conAc.reduce((s, p) => s + (p.ev || 0), 0) / sumAc : null;
        const conPv = portfolio.filter(p => (p.pv || 0) > 0);
        const sumPv = conPv.reduce((s, p) => s + (p.pv || 0), 0);
        const avgSpi = sumPv > 0 ? conPv.reduce((s, p) => s + (p.ev || 0), 0) / sumPv : null;
        const cpiRojos = portfolio.filter(p => p.cpi_status === 'red').length;
        const spiRojos = portfolio.filter(p => p.spi_status === 'red').length;
        const totalBac = portfolio.reduce((s, p) => s + (p.bac || 0), 0);
        const totalAc  = portfolio.reduce((s, p) => s + (p.ac || 0), 0);
        const reds     = portfolio.filter((p) => p.health === 'red').length;
        return (
          <div className="ds-grid-stats evm-kpis">
            <KpiCard icon={<Target />} label={t('pagina_evm.proyectos_activos')} value={portfolio.length} sub={t('pagina_evm.en_riesgo', { reds })} danger={reds > 0} onClick={reds > 0 ? () => alternar('health') : undefined} />
            <KpiCard icon={<DollarSign />} label={t('pagina_evm.cpi_de_la_cartera')} value={fmtIdx(avgCpi)} sub={t(cpiRojos === 1 ? 'pagina_evm.proyectos_cpi_rojo_uno' : 'pagina_evm.proyectos_cpi_rojo_otros', { n: cpiRojos })} danger={cpiRojos > 0} onClick={cpiRojos > 0 ? () => alternar('cpi_status') : undefined} />
            <KpiCard icon={<Clock />} label={t('pagina_evm.spi_de_la_cartera')} value={fmtIdx(avgSpi)} sub={t(spiRojos === 1 ? 'pagina_evm.proyectos_spi_rojo_uno' : 'pagina_evm.proyectos_spi_rojo_otros', { n: spiRojos })} danger={spiRojos > 0} onClick={spiRojos > 0 ? () => alternar('spi_status') : undefined} />
            <KpiCard icon={<BarChart2 />} label={t('pagina_evm.presupuesto_total')} value={fmtMoneda(totalBac, { decimales: 0 })} sub={t('pagina_evm.gastado', { v1: fmtMoneda(totalAc, { decimales: 0 }) })} />
          </div>
        );
      })()}

      {filtro && <div className="u-mb-16"><Button size="sm" variant="ghost" icon={<X />} onClick={() => setFiltro(null)}>
        {t(filtro === 'health' ? 'pagina_evm.filtro_en_riesgo' : filtro === 'cpi_status' ? 'pagina_evm.filtro_cpi' : 'pagina_evm.filtro_spi')}</Button></div>}

      {/* Portfolio table */}
      {isLoading ? (
        <Spinner label={t('evm.calculando_metricas_evm')} />
      ) : portfolio.length === 0 ? (
        <EmptyState icon={<BarChart2 />} title={t('evm.sin_proyectos_activos_con_datos_suficientes')} />
      ) : (
        <div className="evm-card-6">
          <TablaSimple claseTabla="evm-table">
            <thead>
              <tr className="evm-row-6">
                {[t('pagina_evm.estado'), t('pagina_evm.proyecto'), t('pagina_evm.hecho'), 'BAC', 'EV', 'AC', 'CPI', 'SPI', 'EAC', ''].map((h, i) => (
                  <th key={i} className={`evm-th ${h === '' ? 'evm-page-cabecera-centrada' : 'evm-page-cabecera-izquierda'}`}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {portfolio.filter(p => !filtro || p[filtro] === 'red').map((p, i) => {
                const health = p.health || 'grey'
                const hc = HEALTH_COLOR[health];
                const HIcon = HEALTH_ICON[health];
                return (
                  <tr key={p.project_id}
                    onClick={() => p.project_id != null && setSelected(p.project_id)}
                    tabIndex={0}
                    onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ') && p.project_id != null) { e.preventDefault(); setSelected(p.project_id) } }}
                    className={`evm-row-7 evm-fila ${i > 0 ? 'evm-page-fila-con-borde' : 'evm-page-fila-sin-borde'}`}
                  >
                    <td className="evm-td" title={t(HEALTH_LABEL[health])}>
                      <HIcon size={14} color={hc} />
                    </td>
                    <td className="evm-td-2"><EnlaceAFicha tipo="proyecto" id={p.project_id == null ? null : String(p.project_id)} codigo={p.project_code} nombre={p.project_name} /></td>
                    <td className="evm-td" aria-label={`${p.pct_complete ?? 0}%`}>
                      <div className="u-row-center-8">
                        <div className="evm-card-7">
                          <div className="evm-box-9 evm-page-barra-dinamica" style={{ '--evmpage-width': `${p.pct_complete ?? 0}%`, '--evmpage-background': hc } as CSSProperties} />
                        </div>
                        <span className="u-text2-xs">{p.pct_complete ?? 0}%</span>
                      </div>
                    </td>
                    <td className="evm-td-3">{fmtMoneda(p.bac, { decimales: 0 })}</td>
                    <td className="evm-td-3">{fmtMoneda(p.ev, { decimales: 0 })}</td>
                    <td className="evm-td-3">{fmtMoneda(p.ac, { decimales: 0 })}</td>
                    <td className="evm-td-2 evm-page-valor-coloreado" style={{ '--evmpage-color': COLOR_DE_ESTADO[p.cpi_status ?? 'grey'] } as CSSProperties}>
                      {fmtIdx(p.cpi)}
                    </td>
                    <td className="evm-td-2 evm-page-valor-coloreado" style={{ '--evmpage-color': COLOR_DE_ESTADO[p.spi_status ?? 'grey'] } as CSSProperties}>
                      {fmtIdx(p.spi)}
                    </td>
                    <td className="evm-td-3">{fmtMoneda(p.eac, { decimales: 0 })}</td>
                    <td className="evm-td-4">
                      <ChevronRight size={14} color="var(--text-3)" />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </TablaSimple>
        </div>
      )}

      {/* Detail modal */}
      <EVMDetail projectId={selected} onClose={() => setSelected(null)} />
    </PageShell>
  );
}
