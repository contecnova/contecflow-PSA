/**
 * Presupuestos (revisión 2026-11): de proyecto (existente o previsto), de
 * departamento o de área, con partidas, real calculado, versiones y aprobación.
 * El detalle está en `components/presupuestos/FichaDePresupuesto.tsx`; campañas
 * y plantillas, en `components/presupuestos/CampanasYPlantillas.tsx`; el cuadro
 * de control (semáforo de cada presupuesto), en `SeguirPresupuesto.tsx`.
 */
import { useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PieChart, Plus, Target, CalendarCheck, Wallet, TrendingUp } from 'lucide-react'
import { presupuestosApi } from '../services/api'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import { Button, CalculadoEn, EmptyState, KpiCard, Spinner, Tabs, Pulsable, Select } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { useAppT } from '../i18n/AppLangContext'
import useMediaQuery from '../hooks/useMediaQuery'
import { hasta } from '../components/ui/puntosDeCorte'
import { extractErr, fmtMonth } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import FichaDePresupuesto, { colorDeEstado } from '../components/presupuestos/FichaDePresupuesto'
import FormularioDePresupuesto, { AMBITOS } from '../components/presupuestos/FormularioDePresupuesto'
import { CampanasDePresupuesto, PlantillasDePresupuesto } from '../components/presupuestos/CampanasYPlantillas'
import { CuadroDeControl } from '../components/presupuestos/SeguirPresupuesto'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import './BudgetsPage.css'
import { TOOLTIP_SUPERFICIE_2 } from '../constants/estilosGrafico'

const estadoVar = (e: string) => ({ '--bud-estado': colorDeEstado(e) }) as CSSProperties

export default function BudgetsPage() {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const qc = useQueryClient()
  const anioActual = new Date().getFullYear()
  const [year, setYear] = useState<number>(anioActual)
  const [ambito, setAmbito] = useState('')
  const [abierto, setAbierto, cerrarFicha] = useFichaEnUrl()
  const [nuevo, setNuevo] = useState(false)
  const [vista, setVista] = useState('presupuestos')
  // En estrecho, una fila compacta: ocho columnas escondían el plan y el real tras un desplazamiento.
  const estrecho = useMediaQuery(hasta('movilGrande'))
  const lista = useQuery({ queryKey: ['presupuestos', 'lista', year, ambito], queryFn: () => presupuestosApi.listar({ year, ambito: ambito || undefined }) })
  const resumen = useQuery({ queryKey: ['presupuestos', 'resumen', year], queryFn: () => presupuestosApi.resumen(year) })
  const todos = useQuery({ queryKey: ['presupuestos', 'nombres'], queryFn: () => presupuestosApi.nombres() })
  // Los años que ofrece el selector salen de los datos (y el actual), no de una lista escrita.
  const anios = useMemo(() => Array.from(new Set([anioActual, ...(todos.data ?? []).map(b => b.year)])).sort(), [todos.data, anioActual])
  const moneda = lista.data?.[0]?.currency
  const dinero = (n?: number) => fmtMoneda(n ?? 0, { moneda, decimales: 0 })
  const r = resumen.data?.datos
  return (
    <PageShell>
      <PageHeader icon={<PieChart />} title={t('nav.budgets')} subtitle={t('pres.subtitulo')}
        actions={<Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('pres.nuevo')}</Button>} />
      <Tabs active={vista} onChange={setVista} items={[
        { id: 'presupuestos', label: t('pres.tab_presupuestos') }, { id: 'cuadro', label: t('pres.tab_cuadro') },
        { id: 'campanas', label: t('pres.tab_campanas') },
        { id: 'plantillas', label: t('pres.tab_plantillas') },
      ]} />
      {vista === 'cuadro' && <>
        <div className="bud-filtros">
          <Select suelto placeholder={false} aria-label={t('pres.ejercicio')} value={year} onChange={e => setYear(Number(e.target.value))} className="bud-campo bud-campo--year">
            {anios.map(a => <option key={a} value={a}>{a}</option>)}
          </Select>
        </div>
        <CuadroDeControl year={year} onAbrir={setAbierto} />
      </>}
      {vista === 'campanas' && <CampanasDePresupuesto />}
      {vista === 'plantillas' && <PlantillasDePresupuesto />}
      {vista === 'presupuestos' && <>
      <div className="bud-filtros">
        <Select suelto placeholder={false} aria-label={t('pres.ejercicio')} value={year} onChange={e => setYear(Number(e.target.value))} className="bud-campo bud-campo--year">
          {anios.map(a => <option key={a} value={a}>{a}</option>)}
        </Select>
        <Select suelto placeholder={false} aria-label={t('pres.ambito')} value={ambito} onChange={e => setAmbito(e.target.value)} className="bud-campo bud-campo--ambito">
          <option value="">{t('pres.todos_los_ambitos')}</option>
          {AMBITOS.map(a => <option key={a} value={a}>{t(`pres.ambito_${a}`)}</option>)}
        </Select>
        {/* PENDIENTE 159: cuándo se calculó el resumen (nada si es de ahora mismo). */}
        <CalculadoEn fecha={resumen.data?.calculadoEn} />
      </div>
      {r && (
        <div className="ds-grid-stats bud-kpis">
          <KpiCard icon={<Target />} label={t('pres.kpi_plan')} value={dinero(r.total_plan)} sub={t('pres.kpi_presupuestos', { n: r.presupuestos, a: r.aprobados })} />
          <KpiCard icon={<CalendarCheck />} label={t('pres.kpi_plan_hoy')} value={dinero(r.plan_hasta_hoy)} />
          <KpiCard icon={<Wallet />} label={t('pres.kpi_real')} value={dinero(r.total_real)} danger={r.total_real > r.plan_hasta_hoy} />
          <KpiCard icon={<TrendingUp />} label={t('pres.kpi_prevision')} value={dinero(r.prevision_cierre)} warning={r.prevision_cierre > r.total_plan} />
        </div>
      )}
      {r && r.por_mes.length > 0 && (
        <div className="bud-chart" role="img" aria-label={t('pres.plan_contra_real')}>
          <ResponsiveContainer>
            <BarChart data={r.por_mes}>
              <CartesianGrid stroke="var(--surface-3)" vertical={false} />
              <XAxis dataKey="mes" tick={{ fill: 'var(--text-3)', fontSize: 'var(--text-xs)' }} />
              <YAxis tick={{ fill: 'var(--text-3)', fontSize: 'var(--text-xs)' }} />
              <Tooltip contentStyle={TOOLTIP_SUPERFICIE_2} formatter={(v: number) => dinero(v)} />
              <Legend />
              <Bar dataKey="plan" name={t('pres.plan')} fill="var(--surface-4)" radius={[3, 3, 0, 0]} />
              <Bar dataKey="real" name={t('pres.real')} fill="var(--accent)" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {lista.isLoading ? <Spinner /> : lista.isError ? <div role="alert" className="u-danger">{extractErr(lista.error, GENERIC_ERROR_FALLBACK)}</div>
        : (lista.data ?? []).length === 0 ? (
          <div className="ds-card">
            <EmptyState icon={<PieChart />} title={t('pres.vacio')} description={t('pres.vacio_texto')}
              action={<Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('pres.nuevo')}</Button>} />
          </div>
        )
        : (
          <div className="bud-tabla">
            {!estrecho && <div className="bud-fila bud-fila--head" aria-hidden="true">
              <span>{t('pres.nombre')}</span><span>{t('pres.ambito')}</span><span>{t('pres.version')}</span><span>{t('pres.estado')}</span>
              <span className="bud-num">{t('pres.plan')}</span><span className="bud-num">{t('pres.real')}</span>
              <span className="bud-num">{t('pres.desv_hoy')}</span><span className="bud-num">{t('pres.prevision')}</span>
            </div>}
            {lista.data!.map(b => estrecho ? (
              <Pulsable key={b.id} type="button" onClick={() => setAbierto(b.id)} aria-label={`${b.name} · ${dinero(b.total_plan)} · ${t(`pres.estado_${b.estado}`)}`} className="bud-tarjeta">
                <span className="bud-tarjeta__top">
                  <strong className="bud-trunc">{b.name}</strong>
                  <span>{dinero(b.total_plan)}</span>
                </span>
                <span className="bud-tarjeta__meta">
                  <span>{t(`pres.ambito_${b.ambito}`)} · v{b.version}</span>
                  <span className="bud-estado" style={estadoVar(b.estado)}>{t(`pres.estado_${b.estado}`)}</span>
                  <span className="bud-tarjeta__fin">{t('pres.real')} {dinero(b.total_real)} · {t('pres.prevision')} <span className={(b.prevision_cierre ?? 0) > b.total_plan ? 'bud-warning' : undefined}>{dinero(b.prevision_cierre)}</span></span>
                </span>
              </Pulsable>
            ) : (
              <Pulsable key={b.id} type="button" onClick={() => setAbierto(b.id)} className="bud-fila bud-fila-btn">
                <span className="u-min0"><strong className="bud-trunc">{b.name}</strong>
                  <span className="u-text3-xs">{b.project_name || b.department || b.area_name || b.area || ''}{b.escenario !== 'base' ? ` · ${b.escenario}` : ''} · {fmtMonth(b.periodo_desde)} – {fmtMonth(b.periodo_hasta)}</span></span>
                <span className="u-text2">{t(`pres.ambito_${b.ambito}`)}</span>
                <span>v{b.version}</span>
                <span className="bud-estado" style={estadoVar(b.estado)}>{t(`pres.estado_${b.estado}`)}</span>
                <span className="bud-num">{dinero(b.total_plan)}</span>
                <span className="bud-num">{dinero(b.total_real)}</span>
                <span className={`bud-num ${(b.desviacion_hasta_hoy ?? 0) > 0 ? 'bud-danger' : 'bud-success'}`}>{dinero(b.desviacion_hasta_hoy)}</span>
                <span className={`bud-num${(b.prevision_cierre ?? 0) > b.total_plan ? ' bud-warning' : ''}`}>{dinero(b.prevision_cierre)}</span>
              </Pulsable>
            ))}
          </div>
        )}
      </>}
      {nuevo && <FormularioDePresupuesto onClose={() => setNuevo(false)} onGuardado={d => { setNuevo(false); qc.invalidateQueries({ queryKey: ['presupuestos'] }); setAbierto(d.id) }} />}
      {abierto && <FichaDePresupuesto id={abierto} onClose={cerrarFicha} onAbrir={setAbierto} />}
    </PageShell>
  )
}
