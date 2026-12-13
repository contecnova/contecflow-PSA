/**
 * «¿Por qué ha cambiado?» (30-11-2026; docs/MOTOR_ANALITICO.md §11.10 y §12): compara dos periodos de una
 * métrica certificada (`POST /analitica/metricas/{clave}/explicar`, capacidad `analitica.metricas`) y reparte el
 * cambio entre los valores de una dimensión. Cada periodo se consulta por el camino gobernado (auditado y con
 * recibo). Pantalla solo con el kit: `Modal`, `DateInput`, `Select`, `KpiCard`, `Tabla`, `Aviso`; el gráfico
 * es `GraficoAnalitico` (Recharts con `CHART_COLORS`). En métricas no aditivas el servidor avisa
 * (`analitica_cambio_no_aditivo`) y no manda aporte.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Aviso, Button, Cargando, DateInput, KpiCard, Modal, PieDeModal, Select, Tabla } from '../ui'
import type { ColumnaTabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_ANALITICA, analiticaApi, etiquetaDeDimension } from '../../services/api/analitica'
import type { ExplicacionDeCambio, GraficoDeRespuesta, PeriodoDeCambio } from '../../services/api/analitica'
import GraficoAnalitico from './GraficoAnalitico'
import { formatearCelda } from './comun'

const DIA_MS = 86_400_000
const iso = (d: Date) => d.toISOString().slice(0, 10)

/**
 * Los dos periodos de partida: los últimos 30 días (hasta `hoy`) y los 30 anteriores. Pura.
 * `hoy` en `YYYY-MM-DD`.
 */
export function periodosPorDefecto(hoy: string): { a: PeriodoDeCambio; b: PeriodoDeCambio } {
  const fin = new Date(`${hoy}T00:00:00Z`)
  const inicioB = new Date(fin.getTime() - 29 * DIA_MS)
  const finA = new Date(inicioB.getTime() - DIA_MS)
  const inicioA = new Date(finA.getTime() - 29 * DIA_MS)
  return { a: { start: iso(inicioA), end: iso(finA) }, b: { start: iso(inicioB), end: iso(fin) } }
}

/** ¿Están completas las dos fechas del periodo y en orden? Pura. */
export function periodoValido(p: PeriodoDeCambio): boolean {
  return !!p.start && !!p.end && p.start <= p.end
}

/** Barras con la diferencia de cada valor (lista blanca de `GraficoAnalitico`). Pura; `null` si no hay desglose. */
export function graficoDeExplicacion(ex: ExplicacionDeCambio, etiquetas: { titulo: string; serie: string }): GraficoDeRespuesta | null {
  if (!ex.dimension || !ex.filas.length) return null
  return {
    type: 'bar_chart', title: etiquetas.titulo, xAxis: { key: 'valor', label: ex.dimension_etiqueta ?? ex.dimension },
    series: [{ key: 'diferencia', label: etiquetas.serie }],
    data: ex.filas.map(f => ({ valor: f[0], diferencia: f[3] })),
  }
}

/** Los avisos del servidor son códigos: el conocido se traduce y el resto sale tal cual. */
export function textoDeAviso(aviso: string, t: ReturnType<typeof useAppT>): string {
  return aviso === 'analitica_cambio_no_aditivo' ? t('analitica.cambio_no_aditivo') : aviso
}

type Fila = Record<string, unknown>

export default function ExplicarCambio({ clave, etiqueta, onClose }: { clave: string; etiqueta?: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const inicial = useMemo(() => periodosPorDefecto(iso(new Date())), [])
  const [a, setA] = useState(inicial.a)
  const [b, setB] = useState(inicial.b)
  const [dimension, setDimension] = useState('')
  const { data: m, isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.metrica(clave), queryFn: () => analiticaApi.metrica(clave) })
  const explicar = useMutation({
    mutationFn: () => analiticaApi.explicar(clave, a, b, dimension || undefined),
    onError: e => toast.error(extractErr(e)),
  })
  const valido = periodoValido(a) && periodoValido(b)
  const ex = explicar.data
  const campo = (p: PeriodoDeCambio, poner: (v: PeriodoDeCambio) => void, k: 'start' | 'end', etiquetaDelCampo: string) => (
    <DateInput label={etiquetaDelCampo} value={p[k]} onChange={e => { poner({ ...p, [k]: e.target.value }); explicar.reset() }} />
  )
  return (
    <Modal open size="lg" title={t('analitica.explicar_titulo', { metrica: etiqueta || clave })}
      subtitle={t('analitica.explicar_subtitulo')} onClose={onClose}>
      <div className="u-stack-12">
        {isLoading && <Cargando compacto texto={t('analitica.cargando_metrica')} />}
        <div className="ui-rejilla-campos">
          <fieldset className="ds-grupo-opciones u-stack-6">
            <legend>{t('analitica.explicar_periodo_a')}</legend>
            <div className="ui-rejilla-campos">{campo(a, setA, 'start', t('analitica.explicar_desde'))}{campo(a, setA, 'end', t('analitica.explicar_hasta'))}</div>
          </fieldset>
          <fieldset className="ds-grupo-opciones u-stack-6">
            <legend>{t('analitica.explicar_periodo_b')}</legend>
            <div className="ui-rejilla-campos">{campo(b, setB, 'start', t('analitica.explicar_desde'))}{campo(b, setB, 'end', t('analitica.explicar_hasta'))}</div>
          </fieldset>
        </div>
        <Select label={t('analitica.explicar_dimension')} value={dimension} onChange={e => { setDimension(e.target.value); explicar.reset() }}
          options={[{ value: '', label: t('analitica.explicar_sin_dimension') },
            ...(m?.dimensiones ?? []).map(d => ({ value: d, label: etiquetaDeDimension(m, d) }))]} />
        {!valido && <Aviso tono="info">{t('analitica.explicar_periodo_invalido')}</Aviso>}
        {ex && <Resultado ex={ex} />}
        <PieDeModal>
          <Button disabled={!valido} loading={explicar.isPending} onClick={() => explicar.mutate()}>{t('analitica.explicar_calcular')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Resultado({ ex }: { ex: ExplicacionDeCambio }) {
  const t = useAppT()
  const r = ex.resumen
  const grafico = graficoDeExplicacion(ex, { titulo: t('analitica.explicar_grafico'), serie: t('analitica.explicar_diferencia') })
  const datos = useMemo(() => ex.filas.map((f, i): Fila => ({
    id: i, valor: f[0], a: f[1], b: f[2], diferencia: f[3], aporte: f[4],
  })), [ex.filas])
  const columnas: ColumnaTabla<Fila>[] = [
    { key: 'valor', label: ex.dimension_etiqueta ?? (ex.dimension ? etiquetaDeDimension(null, ex.dimension) : t('analitica.explicar_total')), sortable: true, render: (_v, f) => formatearCelda(f.valor === 'total' ? t('analitica.explicar_total') : f.valor) },
    { key: 'a', label: t('analitica.explicar_periodo_a'), sortable: true, alinear: 'derecha', render: (_v, f) => formatearCelda(f.a) },
    { key: 'b', label: t('analitica.explicar_periodo_b'), sortable: true, alinear: 'derecha', render: (_v, f) => formatearCelda(f.b) },
    { key: 'diferencia', label: t('analitica.explicar_diferencia'), sortable: true, alinear: 'derecha', render: (_v, f) => formatearCelda(f.diferencia) },
    ...(r.aditiva ? [{ key: 'aporte', label: t('analitica.explicar_aporte'), sortable: true, alinear: 'derecha' as const,
      render: (_v: unknown, f: Fila) => (f.aporte == null ? '—' : `${formatearCelda(f.aporte)} %`) }] : []),
  ]
  return (
    <div className="u-stack-12">
      <div className="u-wrap-8">
        <KpiCard label={t('analitica.explicar_total_a')} value={formatearCelda(r.total_a)} />
        <KpiCard label={t('analitica.explicar_total_b')} value={formatearCelda(r.total_b)} />
        <KpiCard label={t('analitica.explicar_diferencia')} value={formatearCelda(r.diferencia)}
          sub={r.variacion_pct == null ? t('analitica.explicar_variacion_nula') : `${t('analitica.explicar_variacion')}: ${formatearCelda(r.variacion_pct)} %`} />
      </div>
      {ex.avisos.map((a, i) => <Aviso key={i} tono="aviso">{textoDeAviso(a, t)}</Aviso>)}
      {grafico && <GraficoAnalitico grafico={grafico} />}
      {datos.length > 0 && (
        <Tabla<Fila> etiqueta={t('analitica.explicar_tabla')} filas={datos} columnas={columnas} densidad="compacta" ordenable />
      )}
      {ex.truncado && <Aviso tono="info">{t('analitica.explicar_recortado')}</Aviso>}
    </div>
  )
}
