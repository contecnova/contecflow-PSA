/**
 * GraficoAnalitico — el gráfico de una respuesta del motor (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §12).
 *
 * Pinta la lista blanca del motor sobre Recharts 2 con la paleta de gráficas de contecflow
 * (`CHART_COLORS`) y los tokens del tema (`useChartTheme`): barras, líneas, línea temporal, áreas,
 * tarta, dispersión, embudo (barras horizontales), combinado y cifra (`KpiCard` del kit). Mapa de calor,
 * mapa de puntos y tabla no se dibujan aquí: la respuesta ya enseña la tabla («si no se sabe dibujar, tabla»).
 */
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from 'recharts'
import { KpiCard } from '../ui'
import { CHART_COLORS } from '../../constants/theme'
import { useChartTheme } from '../../charts/useChartTheme'
import { useAppT } from '../../i18n/AppLangContext'
import type { GraficoDeRespuesta } from '../../services/api/analitica'
import { formatearCelda } from './comun'

/** Tipos que este componente dibuja (el resto queda en la tabla). */
export const DIBUJABLES = ['bar_chart', 'line_chart', 'timeseries_line', 'area_chart', 'pie_chart', 'scatter_chart',
  'funnel_chart', 'combo_chart', 'kpi_card'] as const

export function seDibuja(g: GraficoDeRespuesta | null | undefined): g is GraficoDeRespuesta {
  if (!g || !(DIBUJABLES as readonly string[]).includes(g.type) || !g.data.length) return false
  if (g.type === 'kpi_card') return g.data.length === 1
  return !!g.xAxis?.key && g.series.length > 0
}

const ALTO = 260
const color = (i: number) => CHART_COLORS[i % CHART_COLORS.length]

export default function GraficoAnalitico({ grafico }: { grafico: GraficoDeRespuesta }) {
  const t = useAppT()
  const { tokens } = useChartTheme()
  if (!seDibuja(grafico)) return null
  const g = grafico
  if (g.type === 'kpi_card') {
    const clave = g.series[0]?.key ?? Object.keys(g.data[0])[0]
    const valor = g.data[0][clave]
    return <KpiCard label={g.title || g.series[0]?.label || clave} value={formatearCelda(valor)}
      sub={g.unit ?? undefined} />
  }
  const x = g.xAxis?.key as string
  const ejes = {
    stroke: tokens.text3, tick: { fill: tokens.text2, fontSize: 'var(--text-sm)' }, tickLine: false,
  }
  const rejilla = <CartesianGrid stroke={tokens.surface4} strokeDasharray="3 3" />
  const consejo = <Tooltip formatter={(v: unknown) => formatearCelda(v)}
    contentStyle={{ background: tokens.surface2, border: `1px solid ${tokens.surface4}`, color: tokens.text1 }} />
  const leyenda = g.series.length > 1 ? <Legend wrapperStyle={{ color: tokens.text2 }} /> : null
  const etiqueta = g.title || t('analitica.grafico')

  let cuerpo: JSX.Element
  if (g.type === 'pie_chart') {
    const s = g.series[0]
    cuerpo = (
      <PieChart>
        <Pie data={g.data} dataKey={s.key} nameKey={x} outerRadius="80%" isAnimationActive={false}>
          {g.data.map((_d, i) => <Cell key={i} fill={color(i)} />)}
        </Pie>
        {consejo}
        <Legend wrapperStyle={{ color: tokens.text2 }} />
      </PieChart>
    )
  } else if (g.type === 'scatter_chart') {
    const s = g.series[0]
    cuerpo = (
      <ScatterChart>
        {rejilla}
        <XAxis dataKey={x} name={g.xAxis?.label} {...ejes} />
        <YAxis dataKey={s.key} name={s.label} {...ejes} />
        {consejo}
        <Scatter data={g.data} fill={color(0)} isAnimationActive={false} />
      </ScatterChart>
    )
  } else if (g.type === 'line_chart' || g.type === 'timeseries_line') {
    cuerpo = (
      <LineChart data={g.data}>
        {rejilla}
        <XAxis dataKey={x} {...ejes} tickFormatter={v => formatearCelda(v)} />
        <YAxis {...ejes} tickFormatter={v => formatearCelda(v)} />
        {consejo}{leyenda}
        {g.series.map((s, i) => <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={color(i)}
          dot={false} strokeWidth={2} isAnimationActive={false} />)}
      </LineChart>
    )
  } else if (g.type === 'area_chart') {
    cuerpo = (
      <AreaChart data={g.data}>
        {rejilla}
        <XAxis dataKey={x} {...ejes} tickFormatter={v => formatearCelda(v)} />
        <YAxis {...ejes} tickFormatter={v => formatearCelda(v)} />
        {consejo}{leyenda}
        {g.series.map((s, i) => <Area key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={color(i)}
          fill={color(i)} fillOpacity={0.25} isAnimationActive={false} />)}
      </AreaChart>
    )
  } else if (g.type === 'combo_chart') {
    cuerpo = (
      <ComposedChart data={g.data}>
        {rejilla}
        <XAxis dataKey={x} {...ejes} tickFormatter={v => formatearCelda(v)} />
        <YAxis {...ejes} tickFormatter={v => formatearCelda(v)} />
        {consejo}{leyenda}
        {g.series.map((s, i) => (s.render === 'line'
          ? <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={color(i)} dot={false} isAnimationActive={false} />
          : s.render === 'area'
            ? <Area key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={color(i)} fill={color(i)} fillOpacity={0.25} isAnimationActive={false} />
            : <Bar key={s.key} dataKey={s.key} name={s.label} fill={color(i)} isAnimationActive={false} />))}
      </ComposedChart>
    )
  } else {
    // Barras y embudo (barras horizontales ordenadas).
    const horizontal = g.type === 'funnel_chart'
    cuerpo = (
      <BarChart data={g.data} layout={horizontal ? 'vertical' : 'horizontal'}>
        {rejilla}
        {horizontal
          ? <><XAxis type="number" {...ejes} tickFormatter={v => formatearCelda(v)} /><YAxis type="category" dataKey={x} width={120} {...ejes} /></>
          : <><XAxis dataKey={x} {...ejes} tickFormatter={v => formatearCelda(v)} /><YAxis {...ejes} tickFormatter={v => formatearCelda(v)} /></>}
        {consejo}{leyenda}
        {g.series.map((s, i) => <Bar key={s.key} dataKey={s.key} name={s.label} fill={color(i)} isAnimationActive={false} />)}
      </BarChart>
    )
  }
  return (
    <div role="img" aria-label={etiqueta}>
      <ResponsiveContainer width="100%" height={ALTO}>{cuerpo}</ResponsiveContainer>
    </div>
  )
}
