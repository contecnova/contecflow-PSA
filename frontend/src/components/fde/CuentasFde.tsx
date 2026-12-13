/**
 * Pestaña «Cuentas» de `/fde` (PENDIENTE 75, docs/FDE.md §1.1 y §1.3): una tarjeta por cuenta asignada (con
 * gestión, conmutador «todas»). Cada dato enlaza a su pantalla de siempre (`ruta` del servidor). «Salud» abre el
 * detalle de componentes (valor, peso efectivo y lo medido) y la tendencia mensual.
 */
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Activity, Briefcase } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Button, Card, EmptyState, Modal, Spinner, StatusBadge, Switch, TablaSimple } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { fmtDate, fmtHours, fmtMonth, fmtNumber, fmtPct } from '../../utils/helpers'
import { useChartTheme } from '../../charts/useChartTheme'
import { tooltipDelTemaConBorde } from '../../constants/estilosGrafico'
import { CLAVES_FDE, COMPONENTES_DE_SALUD, fdeApi } from '../../services/api/fde'
import type { Cuenta, MedidaDeSalud } from '../../services/api/fde'
import { EstadoFde, SemaforoDeSalud, useEtiquetaFde } from './comun'

/** Detalle de un componente de salud que se pinta (números con etiqueta `fde.detalle_<clave>`). */
const DETALLES = ['abiertas', 'abiertos', 'sesiones', 'aceptadas', 'activos', 'vencidos', 'portal_users', 'sessions',
  'resolved', 'within_sla', 'responses', 'raw_nps', 'resultados'] as const

function Dato({ etiqueta, children }: { etiqueta: string; children: ReactNode }) {
  return (<><dt>{etiqueta}</dt><dd>{children}</dd></>)
}

function TarjetaDeCuenta({ c, onSalud }: { c: Cuenta; onSalud: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const v = c.valor
  return (
    <Card>
      <div className="ds-row-between">
        <Link to={c.rutas.cliente} className="u-base-700 fde-titulo-enlace">{c.cliente}</Link>
        {c.papel && <EstadoFde catalogo="papel" valor={c.papel} />}
      </div>
      <div className="u-row-center-8">
        <SemaforoDeSalud salud={c.salud} />
        <Button size="sm" variant="link" onClick={onSalud} aria-label={t('fde.ver_salud_de', { cliente: c.cliente })}>{t('fde.ver_salud')}</Button>
      </div>
      <dl className="fde-datos">
        <Dato etiqueta={t('fde.valor_entregado')}>
          {v.pct_objetivos_cumplidos == null ? t('fde.sin_resultados')
            : t('fde.valor_resumen', { pct: fmtPct(v.pct_objetivos_cumplidos), conseguidos: v.conseguidos, total: v.resultados })}
          {v.roi_estimado_pct != null && <span className="u-text3-sm"> · {t('fde.roi', { pct: fmtPct(v.roi_estimado_pct) })}</span>}
        </Dato>
        <Dato etiqueta={t('fde.despliegues')}>
          {c.despliegues.length === 0 ? '—' : (
            <ul className="fde-lista-datos">
              {c.despliegues.map(d => (
                <li key={d.codigo}>
                  <Link to={`/fde?pestana=despliegues&cuenta=${c.client_id}`}>{d.codigo} · {d.nombre}</Link>
                  <span className="u-text3-sm"> · {e('entorno', d.entorno)} </span>
                  <EstadoFde catalogo="estado_despliegue" valor={d.estado} />
                </li>
              ))}
            </ul>
          )}
        </Dato>
        <Dato etiqueta={t('fde.uat_pendiente')}><Link to={c.rutas.uat}>{fmtNumber(c.uat_pendiente, 0)}</Link></Dato>
        <Dato etiqueta={t('fde.incidencias')}>
          <Link to={c.rutas.incidencias}>{t('fde.incidencias_resumen', { abiertas: c.incidencias.abiertas, riesgo: c.incidencias.sla_en_riesgo })}</Link>
        </Dato>
        <Dato etiqueta={t('fde.siguiente_hito')}>
          {c.siguiente_hito ? (
            <>
              <Link to={c.siguiente_hito.ruta}>{c.siguiente_hito.nombre} · {fmtDate(c.siguiente_hito.fecha)}</Link>
              <span className="u-text3-sm"> · {c.siguiente_hito.proyecto} · {c.siguiente_hito.proyecto_nombre} </span>
              {c.siguiente_hito.vencido && <StatusBadge kind="danger" caps={false}>{t('fde.vencido')}</StatusBadge>}
            </>
          ) : '—'}
        </Dato>
        <Dato etiqueta={t('fde.horas_mes')}>
          <Link to={c.rutas.horas}>{t('fde.horas_resumen', { total: fmtHours(c.horas_mes), mias: fmtHours(c.mis_horas_mes) })}</Link>
        </Dato>
        <Dato etiqueta={t('fde.peticiones')}>
          <Link to={c.rutas.peticiones}>{t('fde.peticiones_resumen', { abiertas: c.peticiones.abiertas, campo: c.peticiones.de_campo })}</Link>
        </Dato>
        <Dato etiqueta={t('fde.datos_del_cliente')}>
          <Link to={`/fde?pestana=datos&cuenta=${c.client_id}`}>
            {c.incorporacion.fuentes === 0 ? t('fde.sin_fuentes')
              : t('fde.datos_resumen', { avance: fmtPct(c.incorporacion.avance ?? 0), validadas: c.incorporacion.validadas, fuentes: c.incorporacion.fuentes })}
          </Link>
        </Dato>
        {c.proyectos.length > 0 && (
          <Dato etiqueta={t('fde.proyectos')}>
            <ul className="fde-lista-datos">{c.proyectos.map(p => <li key={p.codigo}><Link to={p.ruta}>{p.codigo} · {p.nombre}</Link></li>)}</ul>
          </Dato>
        )}
        {c.equipo.length > 0 && (
          <Dato etiqueta={t('fde.equipo')}>{c.equipo.map(m => `${m.usuario} (${e('papel', m.papel)})`).join(' · ')}</Dato>
        )}
      </dl>
    </Card>
  )
}

/** Detalle de salud de una cuenta: componentes con su peso efectivo y tendencia mensual. */
export function DetalleDeSalud({ cuenta, onClose }: { cuenta: Pick<Cuenta, 'client_id' | 'cliente'>; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const { tokens } = useChartTheme()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FDE.salud(cuenta.client_id), queryFn: () => fdeApi.salud(cuenta.client_id) })
  const puntos = (data?.tendencia ?? []).map(p => ({ mes: fmtMonth(`${p.mes}-01T00:00:00`), puntuacion: p.puntuacion }))
  const detalle = (m: MedidaDeSalud) => DETALLES.filter(k => typeof m[k] === 'number')
    .map(k => `${t(`fde.detalle_${k}`)}: ${fmtNumber(m[k] as number, 1)}`).join(' · ')
  return (
    <Modal open onClose={onClose} size="lg" title={t('fde.salud_de', { cliente: cuenta.cliente })} subtitle={t('fde.salud_ayuda')}>
      {isLoading || !data ? <Spinner /> : (
        <div className="u-stack-16">
          <div className="u-row-center-8">
            <SemaforoDeSalud salud={data} />
            <span className="u-text3-sm">{t('fde.cobertura', { pct: fmtPct(data.cobertura * 100) })}</span>
          </div>
          <TablaSimple>
            <caption className="u-sr-only">{t('fde.componentes')}</caption>
            <thead>
              <tr><th scope="col">{t('fde.componente')}</th><th scope="col">{t('fde.puntos')}</th><th scope="col">{t('fde.peso_efectivo')}</th><th scope="col">{t('fde.medido')}</th></tr>
            </thead>
            <tbody>
              {COMPONENTES_DE_SALUD.map(k => {
                const m = data.componentes[k]
                if (!m) return null
                return (
                  <tr key={k}>
                    <th scope="row">{e('componente', k)}</th>
                    <td>{m.value == null ? t('fde.color_sin_datos') : fmtNumber(m.value, 1)}</td>
                    <td>{fmtPct(m.peso_efectivo * 100)}</td>
                    <td className="u-text3-sm">{detalle(m) || '—'}</td>
                  </tr>
                )
              })}
            </tbody>
          </TablaSimple>
          <section aria-label={t('fde.tendencia')} className="u-stack-8">
            <h3 className="ds-eyebrow">{t('fde.tendencia')}</h3>
            {puntos.length === 0 ? <EmptyState compacto icon={<Activity />} title={t('fde.sin_tendencia')} /> : (
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={puntos} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                  <CartesianGrid stroke={tokens.surface3} strokeDasharray="3 3" />
                  <XAxis dataKey="mes" tick={{ fill: tokens.text3, fontSize: 'var(--text-xs)' }} minTickGap={24} />
                  <YAxis domain={[0, 100]} width={36} tick={{ fill: tokens.text3, fontSize: 'var(--text-xs)' }} />
                  <Tooltip contentStyle={tooltipDelTemaConBorde(tokens)} />
                  <Line type="monotone" dataKey="puntuacion" name={t('fde.puntos')} stroke={tokens.accent} strokeWidth={2} connectNulls />
                </LineChart>
              </ResponsiveContainer>
            )}
          </section>
        </div>
      )}
    </Modal>
  )
}

export default function CuentasFde() {
  const t = useAppT()
  const gestiona = useAuth().puede('fde.gestionar')
  const [todas, setTodas] = useState(false)
  const [salud, setSalud] = useState<Cuenta | null>(null)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FDE.cuentas(todas), queryFn: () => fdeApi.cuentas(todas) })
  const cuentas = data?.cuentas ?? []
  return (
    <div className="u-stack-16">
      {(gestiona || data?.puede_gestionar) && (
        <Switch checked={todas} onChange={setTodas} label={t('fde.ver_todas')} ayuda={t('fde.ver_todas_ayuda')} />
      )}
      {isLoading ? <Spinner /> : cuentas.length === 0 ? (
        <EmptyState icon={<Briefcase />} title={t('fde.sin_cuentas')} description={t('fde.sin_cuentas_desc')} />
      ) : (
        <div className="ds-grid-cards">
          {cuentas.map(c => <TarjetaDeCuenta key={c.client_id} c={c} onSalud={() => setSalud(c)} />)}
        </div>
      )}
      {salud && <DetalleDeSalud cuenta={salud} onClose={() => setSalud(null)} />}
    </div>
  )
}
