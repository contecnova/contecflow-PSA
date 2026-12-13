/**
 * Ficha de presupuesto → «IA y herramientas» (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md).
 *
 * La IA y las herramientas como coste, mes a mes: plan frente a real, semáforo (umbral «presupuesto»: lo
 * consumido sobre el plan) y previsión al cierre (la IA, al ritmo de su consumo real). Detalle del consumo de
 * IA por agente y modelo y por tarea, y las licencias de ALM del proyecto con la partida en la que cuentan.
 * Nada de identificadores: tareas por código y título, agentes por su nombre.
 */
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Bot, Wrench } from 'lucide-react'
import { EmptyState, KpiCard, Section, StatusBadge, Tabla, type ColumnaTabla } from '../ui'
import type { FichaPresupuesto } from '../../services/api'
import type { IaYHerramientas as Datos, MesPlanReal } from '../../services/api/presupuestos'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtMonth, localeActivo } from '../../utils/helpers'
import { TOOLTIP_SUPERFICIE_2 } from '../../constants/estilosGrafico'
import './IaYHerramientas.css'

type Dinero = (n?: number | null) => string
type Agente = Datos['ia']['por_agente'][number]
type Tarea = Datos['ia']['por_tarea'][number]
type Recurso = Datos['herramientas']['recursos'][number]

/** Nombre legible de un agente: su texto traducido o, si no lo hay, la clave sin guiones bajos. */
function nombreDeAgente(t: (k: string, d?: string) => string, clave: string): string {
  const legible = clave.replace(/[_-]+/g, ' ').trim()
  return t(`pres.agente_${clave}`, legible.charAt(0).toUpperCase() + legible.slice(1))
}

function Grafico({ meses, etiqueta, dinero }: { meses: MesPlanReal[]; etiqueta: string; dinero: Dinero }) {
  const t = useAppT()
  const datos = meses.map(m => ({ ...m, nombre: fmtMonth(`${m.mes}-01`) }))
  return (
    <div className="iayh-grafico" role="img" aria-label={etiqueta}>
      <ResponsiveContainer>
        <BarChart data={datos}>
          <CartesianGrid stroke="var(--surface-3)" vertical={false} />
          <XAxis dataKey="nombre" tick={{ fill: 'var(--text-3)', fontSize: 'var(--text-xs)' }} />
          <YAxis tick={{ fill: 'var(--text-3)', fontSize: 'var(--text-xs)' }} />
          <Tooltip contentStyle={TOOLTIP_SUPERFICIE_2} itemStyle={{ color: 'var(--text-1)' }} formatter={(v: number) => dinero(v)} />
          <Legend formatter={(v: string) => <span className="iayh-leyenda">{v}</span>} />
          <Bar dataKey="plan" name={t('pres.plan')} fill="var(--surface-4)" radius={[3, 3, 0, 0]} />
          <Bar dataKey="real" name={t('pres.real')} fill="var(--accent)" radius={[3, 3, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function Resumen({ p, tipo, dinero }: { p: FichaPresupuesto; tipo: string; dinero: Dinero }) {
  const t = useAppT()
  const x = p.informe.por_tipo.find(f => f.tipo === tipo)
  if (!x) return null
  return (
    <div className="ds-grid-stats">
      <KpiCard label={t('pres.plan')} value={dinero(x.plan)} />
      <KpiCard label={t('pres.real')} value={dinero(x.real)} danger={x.semaforo === 'danger'} warning={x.semaforo === 'warning'}
        sub={x.semaforo ? <StatusBadge kind={x.semaforo} dot caps={false}>{x.consumo_pct == null ? t('pres.sin_plan')
          : t('pres.consumido_pct', { pct: x.consumo_pct.toLocaleString(localeActivo()) })}</StatusBadge> : undefined} />
      <KpiCard label={t('pres.prevision')} value={dinero(x.prevision ?? x.plan)} danger={(x.prevision ?? 0) > x.plan && x.plan > 0} />
      <KpiCard label={t('pres.desviacion')} value={dinero(x.desviacion)} danger={x.desviacion > 0} />
    </div>
  )
}

export default function IaYHerramientas({ p, datos, dinero }: { p: FichaPresupuesto; datos: Datos; dinero: Dinero }) {
  const t = useAppT()
  const colAgentes: ColumnaTabla<Agente>[] = [
    { key: 'agente', label: t('pres.ia_agente'), cabeceraDeFila: true, render: (_: never, a) => nombreDeAgente(t, a.agente) },
    { key: 'modelo', label: t('pres.ia_modelo'), render: (_: never, a) => a.modelo || '—' },
    { key: 'peticiones', label: t('pres.ia_peticiones'), alinear: 'derecha', render: (_: never, a) => a.peticiones.toLocaleString(localeActivo()) },
    { key: 'coste', label: t('pres.real'), alinear: 'derecha', render: (_: never, a) => dinero(a.coste) },
  ]
  const colTareas: ColumnaTabla<Tarea>[] = [
    { key: 'tarea', label: t('pres.ia_tarea'), cabeceraDeFila: true },
    { key: 'coste', label: t('pres.real'), alinear: 'derecha', render: (_: never, x) => dinero(x.coste) },
  ]
  const colRecursos: ColumnaTabla<Recurso>[] = [
    { key: 'nombre', label: t('pres.herr_recurso'), cabeceraDeFila: true },
    { key: 'partida', label: t('pres.tipo'), render: (_: never, r) => t(`pres.tipo_${r.partida}`, r.partida) },
    { key: 'coste_anual', label: t('pres.herr_coste_anual'), alinear: 'derecha', render: (_: never, r) =>
      r.coste_anual == null ? '—' : `${r.coste_anual.toLocaleString(localeActivo())} ${r.moneda}` },
  ]
  return (
    <div className="iayh-pila">
      <Section title={t('pres.tipo_ia', 'IA')} subtitle={t('pres.ia_explicacion')}>
        <div className="iayh-pila">
          <Resumen p={p} tipo={datos.tipo_ia} dinero={dinero} />
          <Grafico meses={datos.ia.meses} etiqueta={t('pres.ia_mes_a_mes')} dinero={dinero} />
          {datos.ia.por_agente.length === 0
            ? <EmptyState compacto icon={<Bot size={28} />} title={t('pres.ia_sin_uso')} />
            : <div className="iayh-dos">
                <Tabla etiqueta={t('pres.ia_por_agente')} columnas={colAgentes} filas={datos.ia.por_agente}
                  claveDeFila={a => `${a.agente}·${a.modelo}`} densidad="compacta" />
                {datos.ia.por_tarea.length > 0 && <Tabla etiqueta={t('pres.ia_por_tarea')} columnas={colTareas}
                  filas={datos.ia.por_tarea} claveDeFila={x => x.tarea} densidad="compacta" />}
              </div>}
        </div>
      </Section>
      <Section title={t('pres.tipo_herramientas', 'Herramientas')} subtitle={t('pres.herr_explicacion')}>
        <div className="iayh-pila">
          <Resumen p={p} tipo={datos.tipo_herramientas} dinero={dinero} />
          <Grafico meses={datos.herramientas.meses} etiqueta={t('pres.herr_mes_a_mes')} dinero={dinero} />
          {datos.herramientas.recursos.length === 0
            ? <EmptyState compacto icon={<Wrench size={28} />} title={t('pres.herr_sin_recursos')} />
            : <Tabla etiqueta={t('pres.herr_recursos')} columnas={colRecursos} filas={datos.herramientas.recursos}
                claveDeFila={r => `${r.nombre}·${r.partida}`} densidad="compacta" />}
        </div>
      </Section>
    </div>
  )
}
