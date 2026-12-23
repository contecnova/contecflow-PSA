/**
 * DashKit — componentes visuales compartidos para todos los dashboards de sección.
 * Mismo sistema de diseño que MetricsDashboardTab y BIPage.
 *
 * 16-11-2026 (pasada de diseño): KpiCard y DashEmpty delegan en el kit
 * (components/ui); el periodo de DashPageShell va bajo la cabecera (SelectorDePeriodo)
 * y "últimos N días" se traduce (es/en/zh, módulo `dashkit`).
 */
import { ArrowRight } from 'lucide-react'
import React, { useContext, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { COLOR } from '../../constants/theme'
import { AuthContext } from '../../context/AuthContext'
import { KpiCard as UiKpiCard, BarraDeProgreso, StatusBadge } from '../ui'
import {
  useCifraDelCatalogo, MOTIVO_NO_DISPONIBLE, MOTIVO_SIN_CAPACIDAD, MOTIVO_SIN_DATOS, MOTIVO_SIN_VENTANA, MOTIVOS_DE_GOBIERNO,
} from '../../hooks/useCifraDelCatalogo'
import type { CifraDelCatalogo, PeticionDeCifra } from '../../hooks/useCifraDelCatalogo'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime, localeActivo } from '../../utils/helpers'
import './DashKit.css'
import { medidasDeEsqueleto } from '../../utils/estilos'

export { COLOR }

/* ── KPI card ──────────────────────────────────────────────────────────────
 * 16-11-2026: delega en el KpiCard del kit (components/ui): misma tarjeta que
 * /projects, sin barra superior de color ni icono en recuadro tintado. Se
 * mantiene la API (color, accentBar, action) para no tocar a quien la usa:
 * `color` solo colorea la cifra si es uno de los semánticos del kit (peligro,
 * aviso, acento); `accentBar` se ignora; `action` sale como enlace bajo la cifra.
 */
interface KpiCardProps {
  label: string
  value?: number | string | null
  sub?: React.ReactNode
  color?: string
  icon?: React.ReactNode
  /** @deprecated Se ignora (16-11-2026): las KPI ya no llevan barra de color. */
  accentBar?: string
  action?: { to: string; label?: string }
}

export function KpiCard({ label, value, sub, color, icon, action }: KpiCardProps) {
  const t = useAppT()
  const detalle = action?.to ? (
    <>
      {sub && <span className="dashkit-kpi-sub">{sub}</span>}
      <Link to={action.to} className="dashkit-kpi-enlace">
        {action.label ?? t('dashkit.ver')}
        <ArrowRight size={12} aria-hidden />
      </Link>
    </>
  ) : sub
  return (
    <UiKpiCard
      icon={icon}
      label={label}
      value={value ?? '—'}
      sub={detalle}
      danger={color === COLOR.danger}
      warning={color === COLOR.warning}
      accent={color === COLOR.accent}
    />
  )
}

/* ── Cifra del catálogo (D4, docs/MOTOR_ANALITICO.md §14) ──────────────────────
 * La única forma de decir de dónde sale la cifra de una tesela: del catálogo (métrica y versión, motor
 * y frescura, como la respuesta compacta del motor) o del panel, con el motivo. Va en la línea de origen
 * del KpiCard del kit (`origen`, `ui-kpi__origen`), sin estilos propios. */
const MOTIVOS_PROPIOS: Record<string, string> = {
  [MOTIVO_SIN_CAPACIDAD]: 'dashkit.motivo_sin_capacidad',
  [MOTIVO_SIN_VENTANA]: 'dashkit.motivo_sin_ventana',
  [MOTIVO_NO_DISPONIBLE]: 'dashkit.motivo_no_disponible',
  [MOTIVO_SIN_DATOS]: 'dashkit.motivo_sin_datos',
}

/** PENDIENTE 102: la métrica del catálogo está sin certificar o retirada. Quien no gestiona el catálogo no ve
 *  jerga de gobierno de datos: solo que la cifra es la del panel. Quien sí lo gestiona ve el motivo y el enlace
 *  a la ficha de la métrica para certificarla (la clave va en la URL, nunca en el texto). */
function MotivoDeGobierno({ cifra }: { cifra: CifraDelCatalogo }) {
  const t = useAppT()
  const gestiona = !!useContext(AuthContext)?.puede?.('analitica.catalogo')
  if (!gestiona) {
    return <span data-origen="operativo" data-motivo={cifra.motivo ?? undefined}>{t('dashkit.cifra_del_panel')}</span>
  }
  const motivo = cifra.textoMotivo ?? t(`err_srv.${cifra.motivo}`, cifra.motivo ?? '')
  return (
    <span data-origen="operativo" data-motivo={cifra.motivo ?? undefined}>
      {t('dashkit.cifra_operativa', { motivo })}
      {cifra.clave && (
        <> · <Link to={`/metricas?metrica=${encodeURIComponent(cifra.clave)}`}>{t('dashkit.ver_en_el_catalogo')}</Link></>
      )}
    </span>
  )
}

export function OrigenDeLaCifra({ cifra }: { cifra: CifraDelCatalogo }) {
  const t = useAppT()
  if (cifra.origen === 'cargando') {
    return <span role="status">{t('dashkit.cifra_consultando')}</span>
  }
  if (cifra.origen === 'operativo' && cifra.motivo && MOTIVOS_DE_GOBIERNO.has(cifra.motivo)) {
    return <MotivoDeGobierno cifra={cifra} />
  }
  if (cifra.origen === 'operativo') {
    const motivo = cifra.textoMotivo
      ?? (cifra.motivo && MOTIVOS_PROPIOS[cifra.motivo] ? t(MOTIVOS_PROPIOS[cifra.motivo]) : null)
      ?? (cifra.motivo ? t(`err_srv.${cifra.motivo}`, cifra.motivo) : t('dashkit.motivo_no_disponible'))
    return (
      <span data-origen="operativo" data-motivo={cifra.motivo ?? undefined}>
        {t('dashkit.cifra_operativa', { motivo })}
      </span>
    )
  }
  // 02-12-2026: nunca identificadores ante personas. Antes: «Catálogo: personas_activas v6c8906fd · PostgreSQL en
  // directo · …». La clave, la versión y el motor quedan en atributos `data-` (auditoría, pruebas); se ve el texto legible.
  const partes = [
    t('dashkit.cifra_catalogo'),
    cifra.motor?.frescura ? t('analitica.frescura', { fecha: fmtDateTime(cifra.motor.frescura) })
      : cifra.motor && !cifra.motor.en_directo ? t('analitica.frescura_desconocida') : '',
  ].filter(Boolean)
  return (
    <span data-origen="catalogo" data-metrica={cifra.metrica?.clave ?? undefined}
      data-version={cifra.metrica?.version ?? undefined} data-motor={cifra.motor?.motor ?? undefined}
      title={cifra.recibo ? t('dashkit.cifra_recibo') : undefined}>
      {partes.join(' · ')}
    </span>
  )
}

interface KpiDelCatalogoProps {
  label: string
  icon?: React.ReactNode
  /** Métrica del catálogo que da la cifra (clave, ventana, filtros y tesela que la pide). */
  metrica: PeticionDeCifra
  /** El dato del panel: se usa si el catálogo no sirve la métrica. */
  respaldo: number | null | undefined
  /** Formato del número (por defecto, el del idioma). */
  formato?: (v: number) => React.ReactNode
  /** Línea de detalle propia de la tesela (va encima del origen). */
  sub?: React.ReactNode
  /** Tono según la cifra que se muestra (la del catálogo o la del panel). */
  tono?: (v: number | null) => { danger?: boolean; warning?: boolean; accent?: boolean } | undefined
  onClick?: () => void
}

/** Tesela de métrica del catálogo: el KpiCard del kit con la cifra del motor y su origen. */
export function KpiDelCatalogo({ label, icon, metrica, respaldo, formato, sub, tono, onClick }: KpiDelCatalogoProps) {
  const cifra = useCifraDelCatalogo(metrica, respaldo)
  const valor = cifra.valor == null ? '—'
    : formato ? formato(cifra.valor) : new Intl.NumberFormat(localeActivo(), { maximumFractionDigits: 2 }).format(cifra.valor)
  const colores = tono?.(cifra.valor) ?? {}
  return (
    <UiKpiCard icon={icon} label={label} value={valor} onClick={onClick} ariaLabel={onClick ? label : undefined}
      danger={colores.danger} warning={colores.warning} accent={colores.accent}
      sub={sub} origen={<OrigenDeLaCifra cifra={cifra} />} />
  )
}

/* ── Gauge (ring SVG + number) ─────────────────────────────────────────────── */
function RingGauge({ value, color, size = 68 }: { value?: number | null; color: string; size?: number }) {
  const r = (size - 8) / 2
  const circ = 2 * Math.PI * r
  const progress = Math.min(Math.max(value ?? 0, 0), 100) / 100
  return (
    <svg width={size} height={size} className="dashkit-anillo-girado">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--surface-4)" strokeWidth={7} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={7}
        strokeDasharray={circ} strokeDashoffset={circ * (1 - progress)} strokeLinecap="round" />
    </svg>
  )
}

interface GaugeCardProps {
  label: string
  value?: number | null
  color: string
  suffix?: string
  sub?: React.ReactNode
}

export function GaugeCard({ label, value, color, suffix = '%', sub }: GaugeCardProps) {
  return (
    <div className="ds-card dash-kit-cabecera-fila">
      <div className="dashkit-contenedor-anillo">
        <RingGauge value={typeof value === 'number' ? value : 0} color={color} />
        <div className="dashkit-valor-centrado dash-kit-valor-coloreado" style={{ '--dash-kit-color': color } as CSSProperties}>
          {value != null ? `${value}` : '—'}
        </div>
      </div>
      <div>
        <div className="dashkit-rotulo">{label}</div>
        <div className="dashkit-cifra-grande dash-kit-valor-coloreado" style={{ '--dash-kit-color': color } as CSSProperties}>{value != null ? `${value}${suffix}` : '—'}</div>
        {sub && (
          <div className="u-hint">{sub}</div>
        )}
      </div>
    </div>
  )
}

/** Indicador circular del catálogo (F5b, 30-11-2026): `GaugeCard` con la cifra del motor y su origen. Color y
 *  línea de detalle se calculan sobre la cifra que se muestra (la del catálogo o la del panel). */
export function GaugeDelCatalogo({ label, metrica, respaldo, color, sub, suffix }: {
  label: string
  metrica: PeticionDeCifra
  respaldo: number | null | undefined
  color: (v: number | null) => string
  sub?: (v: number | null) => React.ReactNode
  suffix?: string
}) {
  const cifra = useCifraDelCatalogo(metrica, respaldo)
  const valor = cifra.valor == null ? null : Math.round(cifra.valor * 10) / 10
  return (
    <GaugeCard label={label} value={valor} color={color(valor)} suffix={suffix}
      sub={<span className="u-stack-6">{sub && <span>{sub(valor)}</span>}<OrigenDeLaCifra cifra={cifra} /></span>} />
  )
}

/* ── Bar row ───────────────────────────────────────────────────────────────── */
interface BarRowProps {
  /** Texto, o un enlace a lo que mide la barra. */
  label: React.ReactNode
  count: number
  total: number
  color: string
  displayValue?: React.ReactNode
}

export function BarRow({ label, count, total, color, displayValue }: BarRowProps) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0
  return (
    <div className="u-mb-14">
      <div className="dashkit-cabecera-barra">
        <span className="dashkit-texto-en-linea">
          {typeof label === 'string' ? label.replace(/_/g, ' ') : label}
        </span>
        <div className="u-row-center-8">
          <span className="dashkit-valor-principal">{displayValue ?? count}</span>
          <span className="dashkit-valor-lateral">
            {pct}%
          </span>
        </div>
      </div>
      <BarraDeProgreso alto="grueso" valor={count} max={total || 1} color={color} etiqueta={typeof label === 'string' ? label.replace(/_/g, ' ') : undefined} />
    </div>
  )
}

/* ── Section card wrapper ──────────────────────────────────────────────────── */
export function SectionCard({ title, children, badge }: { title: string; children?: React.ReactNode; badge?: React.ReactNode }) {
  return (
    <div className="ds-card ds-card--plano dash-kit-contenedor-recortado">
      <div className="dashkit-cardpad2">
        <span className="dash-kit-etiqueta-seccion">{title}</span>
        {badge != null && (
          <StatusBadge className="dashkit-insignia" caps={false}>{badge}</StatusBadge>
        )}
      </div>
      <div className="dash-kit-relleno-cuerpo">{children}</div>
    </div>
  )
}

/* ── Skeleton loaders ──────────────────────────────────────────────────────── */
const skeletonPulse = `
  @keyframes skeletonPulse {
    0%,100% { opacity: 0.45; }
    50%      { opacity: 0.9; }
  }
`
if (typeof document !== 'undefined' && !document.getElementById('skeleton-pulse-style')) {
  const style = document.createElement('style')
  style.id = 'skeleton-pulse-style'
  style.textContent = skeletonPulse
  document.head.appendChild(style)
}
export function KpiCardSkeleton() {
  // Misma caja que el KpiCard del kit (sin la antigua barra superior).
  return (
    <div className="ds-card ui-kpi" aria-hidden>
      <div className="dashkit-sk" style={medidasDeEsqueleto(60, 28, 6)} />
      <div className="dashkit-sk" style={medidasDeEsqueleto(90, 10, 4)} />
      <div className="dashkit-sk" style={medidasDeEsqueleto(120, 9, 4)} />
    </div>
  )
}

export function GaugeCardSkeleton() {
  return (
    <div className="ds-card dash-kit-cabecera-fila">
      <div className="dashkit-sk u-shrink0" style={medidasDeEsqueleto(68, 68, '50%')} />
      <div className="u-stack-8">
        <div className="dashkit-sk" style={medidasDeEsqueleto(80, 10, 4)} />
        <div className="dashkit-sk" style={medidasDeEsqueleto(50, 26, 6)} />
        <div className="dashkit-sk" style={medidasDeEsqueleto(100, 9, 4)} />
      </div>
    </div>
  )
}
/* ── helpers ───────────────────────────────────────────────────────────────── */
export function dateRange(days: number): { date_from: string; date_to: string } {
  const d_to = new Date().toISOString().slice(0, 10)
  const d_from = new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10)
  return { date_from: d_from, date_to: d_to }
}

export const typePalette = [COLOR.accent, COLOR.success, COLOR.warning, COLOR.purple, 'var(--chart-teal)', 'var(--orange)']
