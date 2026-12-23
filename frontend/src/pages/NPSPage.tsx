/**
 * NPSPage — Customer NPS & Health trend dashboard
 *
 * ─ Leaderboard sidebar (all clients by health score)
 * ─ Right panel for selected client:
 *     NPS summary + trend line chart
 *     Health history area chart
 *     Submit NPS form
 *
 * 16-11-2026: a todo el ancho (tenía un ancho máximo centrado); título = el
 * del menú con su icono; tarjetas con Card/Section; vacíos con EmptyState e
 * icono lucide (antes texto gris muy pálido, con un token de fondo
 * `--surface-5` como color de texto); botones e Input del kit (antes botones
 * propios y emojis); series de los gráficos en --accent (antes --info);
 * fechas del gráfico con el formateador de la app; "Salud" traducido.
 */

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ResponsiveContainer, LineChart, Line, AreaChart, Area,
  XAxis, YAxis, Tooltip, CartesianGrid, ReferenceLine,
} from 'recharts'
import { npsApi, clientsApi } from '../services/api'
import type { FotoDeSalud, RespuestaNps, ResumenNps } from '../services/api/tipos-personas'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { Activity, Calculator, LineChart as IconoLinea, MousePointerClick, Send, ThumbsUp, Users } from 'lucide-react'
import { Button, Card, EmptyState, EstadoDeError, FormField, Input, Pulsable, Section, SelectorDePeriodo, Spinner, StatusBadge, Textarea } from '../components/ui'
import { usePeriodo } from '../hooks/usePeriodo'
import { CON_HORA, codigoDeErrorDePeriodo, formatearTramo, type Granularidad } from '../utils/periodo'
import { useAppT } from '../i18n/AppLangContext'
import useMediaQuery from '../hooks/useMediaQuery'
import { hasta } from '../components/ui/puntosDeCorte'
import type { CSSProperties } from 'react'
import { extractErr, fmtDateTime, formateadorDeFecha } from '../utils/helpers'
import { useToast } from '../context/ToastContext'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { useTono } from '../hooks/useOrgSettings'
import { POLL_DEFAULT_MS } from '../constants/timings'
import './NPSPage.css'
import { ETIQUETA_TEXTO_1, TOOLTIP_SUPERFICIE_2_BORDE_5 } from '../constants/estilosGrafico'

interface ClientItem {
  id: string | number
  name?: string
  /** Email general de la empresa. */
  email?: string | null
  /** Email del contacto principal (persona), reflejado en el cliente. */
  contact_email?: string
}

type NpsTrendPoint = ResumenNps['trend'][number]
type NpsSummary = ResumenNps
type HealthSnapshot = FotoDeSalud


/** 19-11-2026: salud de cliente con HEALTH_THRESHOLD_GOOD/AT_RISK de la empresa (antes 75/50 aquí). */
const COLOR_DE_TONO = { success: 'var(--success)', warning: 'var(--orange)', danger: 'var(--danger)' } as const
const useColorDeSalud = () => {
  const tono = useTono()
  return (score: number) => COLOR_DE_TONO[tono('salud_cliente', score) ?? 'danger']
}

function HealthBadge({ score }: { score: number }) {
  const c = useColorDeSalud()(score)
  return (
    <span className="nps-salud" style={{ '--nps-color': c } as CSSProperties}>{Math.round(score)}</span>
  )
}

function NpsTrendChart({ trend, granularidad, error }: { trend?: NpsTrendPoint[]; granularidad: Granularidad; error?: string | null }) {
  const t = useAppT()
  if (error) return <EmptyState icon={<IconoLinea />} title={error} />
  // La serie trae todos los tramos del periodo: vacía = ningún tramo con respuestas.
  if (!trend || !trend.some(p => p.count > 0)) {
    return <EmptyState icon={<IconoLinea />} title={t('nps.no_trend')} />
  }
  return (
    <ResponsiveContainer width="100%" height={180}>
      <LineChart data={trend} margin={{ top: 8, right: 12, bottom: 0, left: -10 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--surface-4)" />
        <XAxis dataKey="t" tick={{ fill: 'var(--text-2)', fontSize: 'var(--text-2xs)' }} tickFormatter={v => formatearTramo(String(v), granularidad)} />
        <YAxis domain={[-100, 100]} tick={{ fill: 'var(--text-2)', fontSize: 'var(--text-2xs)' }} />
        <Tooltip contentStyle={TOOLTIP_SUPERFICIE_2_BORDE_5} labelStyle={ETIQUETA_TEXTO_1} labelFormatter={v => formatearTramo(String(v), granularidad, true)} />
        <ReferenceLine y={0} stroke="var(--surface-5)" />
        <ReferenceLine y={50} stroke="var(--success)" strokeDasharray="4 2" opacity={0.5} />
        <Line type="monotone" dataKey="nps" connectNulls stroke="var(--accent)" strokeWidth={2} dot={{ r: 3, fill: 'var(--accent)' }} name="NPS" />
      </LineChart>
    </ResponsiveContainer>
  )
}

function HealthChart({ data }: { data?: HealthSnapshot[] }) {
  const t = useAppT()
  if (!data || data.length === 0) {
    return <EmptyState icon={<Activity />} title={t('nps.no_health_snapshots')} />
  }
  const fmt = formateadorDeFecha({ day: '2-digit', month: 'short' })
  // Una foto sin fecha no tiene sitio en la línea de tiempo (antes salía como «01 ene» de 1970).
  const chartData = [...data].reverse().filter(d => d.snapshot_at).map(d => ({
    date: fmt.format(new Date(d.snapshot_at as string)),
    health: d.health_score,
  }))
  return (
    <ResponsiveContainer width="100%" height={160}>
      <AreaChart data={chartData} margin={{ top: 8, right: 12, bottom: 0, left: -10 }}>
        <defs>
          <linearGradient id="healthGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="var(--accent)" stopOpacity={0.25} />
            <stop offset="95%" stopColor="var(--accent)" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--surface-4)" />
        <XAxis dataKey="date" tick={{ fill: 'var(--text-2)', fontSize: 'var(--text-2xs)' }} />
        <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-2)', fontSize: 'var(--text-2xs)' }} />
        <Tooltip contentStyle={TOOLTIP_SUPERFICIE_2_BORDE_5} labelStyle={ETIQUETA_TEXTO_1} />
        <Area type="monotone" dataKey="health" stroke="var(--accent)" fill="url(#healthGrad)" strokeWidth={2} name={t('nps.salud')} dot={false} />
        <ReferenceLine y={75} stroke="var(--success)" strokeDasharray="4 2" opacity={0.5} />
        <ReferenceLine y={50} stroke="var(--orange)" strokeDasharray="4 2" opacity={0.5} />
      </AreaChart>
    </ResponsiveContainer>
  )
}

function NPSGauge({ nps }: { nps?: number | null }) {
  const t = useAppT()
  const tono = useTono()
  if (nps === null || nps === undefined) return <div className="nps-gauge nps-gauge--vacio">{t('nps.no_data')}</div>
  // 19-11-2026: UMBRAL_NPS_* de la empresa (antes 50/0 aquí).
  const color = COLOR_DE_TONO[tono('nps', nps) ?? 'danger']
  return (
    <div className="nps-gauge">
      <div className="nps-gauge__valor" style={{ '--nps-color': color } as CSSProperties}>{nps > 0 ? `+${nps}` : nps}</div>
      <div className="nps-gauge__etiqueta">NPS</div>
    </div>
  )
}

const CATEGORIA = { promoters: 'promoter', passives: 'passive', detractors: 'detractor' } as const
const TONO_DE_CATEGORIA = { promoter: 'success', passive: 'warning', detractor: 'danger' } as const

/** Lo que ha contestado el cliente, una a una y con su comentario. */
function Respuestas({ clienteId, categoria, onCategoria }: {
  clienteId: string; categoria: RespuestaNps['category'] | null; onCategoria: (c: RespuestaNps['category'] | null) => void
}) {
  const t = useAppT()
  const q = useQuery({ queryKey: ['nps-respuestas', clienteId], queryFn: () => npsApi.responses(clienteId).then(r => r.data) })
  const visibles = (q.data ?? []).filter(r => !categoria || r.category === categoria)
  return (
    <Section title={t('nps88.respuestas')} actions={categoria && <Button size="sm" variant="ghost" onClick={() => onCategoria(null)}>{t('nps88.todas')}</Button>}>
      {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => void q.refetch()} />
        : visibles.length === 0 ? <EmptyState compacto title={t('nps88.sin_respuestas')} /> : (
          <div className="u-stack-8">
            {visibles.map(r => (
              <div key={r.id} className="ds-card ds-card--compacto">
                <div className="u-row-center-8">
                  <StatusBadge kind={TONO_DE_CATEGORIA[r.category]} caps={false}>{r.score}</StatusBadge>
                  <span className="u-sm">{r.respondent || t('nps88.anonimo')}</span>
                  <span className="u-text3-xs">{fmtDateTime(r.created_at)}</span>
                </div>
                <p className="u-text2-sm u-prewrap">{r.comment || t('nps88.sin_comentario')}</p>
              </div>
            ))}
          </div>
        )}
    </Section>
  )
}

export default function NPSPage() {
  const t = useAppT()
  const colorDeSalud = useColorDeSalud()
  const narrow = useMediaQuery(hasta('tabletaAncha'))
  const [clientId, setClientId] = useFichaEnUrl()
  const toast = useToast()
  const [categoria, setCategoria] = useState<RespuestaNps['category'] | null>(null)
  // Periodo libre (16-11-2026): antes 30/60/90/180/365 días propios y tendencia mensual fija.
  const periodo = usePeriodo({ defecto: '90d', granularidades: CON_HORA })
  const [scoreInput,  setScoreInput]  = useState(9)
  const [comment,     setComment]     = useState('')
  const [respondent,  setRespondent]  = useState('')
  const [submitting,  setSubmitting]  = useState(false)
  const qc = useQueryClient()

  const { data: leaderboard = [] } = useQuery({
    queryKey: ['health-leaderboard'],
    queryFn: () => npsApi.leaderboard().then(r => r.data),
    refetchInterval: POLL_DEFAULT_MS,
  })

  const { data: clientsRaw = [] } = useQuery({
    queryKey: ['clients-list-nps'],
    queryFn: () => clientsApi.list().then(r => r.data ?? []),
  })
  const clients = clientsRaw as ClientItem[]

  const { data: summary = null, error: errorResumen } = useQuery<NpsSummary | null>({
    queryKey: ['nps-summary', clientId, periodo.params],
    queryFn: () => npsApi.summary(clientId ?? '', { ...periodo.params }).then(r => r.data),
    enabled: !!clientId,
  })
  const errorDePeriodo = codigoDeErrorDePeriodo(errorResumen)

  const { data: health = [] } = useQuery({
    queryKey: ['health-history', clientId],
    queryFn: () => npsApi.health(clientId ?? '', 30).then(r => r.data),
    enabled: !!clientId,
  })

  const { mutate: computeHealth, isPending: computing } = useMutation({
    mutationFn: () => npsApi.healthCompute(clientId ?? ''),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['health-history', clientId] })
      qc.invalidateQueries({ queryKey: ['health-leaderboard'] })
    },
  })

  const submitNPS = async () => {
    if (!clientId) return
    setSubmitting(true)
    try {
      await npsApi.respond(clientId, {
        score: Number(scoreInput), comment, respondent, source: 'manual',
      })
      setComment(''); setRespondent(''); setScoreInput(9)
      qc.invalidateQueries({ queryKey: ['nps-summary', clientId] })
      qc.invalidateQueries({ queryKey: ['nps-respuestas', clientId] })
    } catch (e) {
      toast.error(extractErr(e, t('nps88.error')))
    } finally {
      setSubmitting(false)
    }
  }

  const conSalud = new Set(leaderboard.map(l => String(l.client_id)))
  const sinSalud = clients.filter(c => !conSalud.has(String(c.id)))
  const selectedClient = clients.find((c) => String(c.id) === clientId)
  const latestHealth = health[0]?.health_score
  const tramo = (n: number) => (n >= 9 ? 'promotor' : n >= 7 ? 'pasivo' : 'detractor')

  return (
    <PageShell>
      <PageHeader
        icon={<ThumbsUp />}
        title={t('nav.nps')}
        subtitle={t('nps.subtitle')}
        showListExport={false}
      />
      <div className={`nps-layout${narrow ? ' nps-layout--estrecho' : ''}`}>
        {/* Ranking */}
        <Card>
          <Section title={t('nps.ranking')}>
            {leaderboard.length === 0 && clients.length === 0 ? (
              <EmptyState icon={<Users />} title={t('nps.no_clients')} />
            ) : (
              <ul className="nps-ranking">
                {/* 24-11-2026: antes los clientes sin salud calculada solo salían si NINGUNO
                    la tenía; al calcular la de uno, los demás desaparecían de la lista.
                    Ahora: primero el ranking y, debajo, el resto de clientes con «—». */}
                {leaderboard.map((l, i) => (
                  <li key={l.client_id}>
                    <Pulsable onClick={() => setClientId(String(l.client_id))} aria-pressed={clientId === l.client_id}
                      className={`nps-fila${clientId === l.client_id ? ' nps-fila--activa' : ''}`}>
                      <span className="nps-fila__pos">{i + 1}</span>
                      <span className="nps-fila__nombre">{l.client_name}</span>
                      <HealthBadge score={l.health_score} />
                    </Pulsable>
                  </li>
                ))}
                {sinSalud.map(c => (
                  <li key={c.id}>
                    <Pulsable onClick={() => setClientId(String(c.id))} aria-pressed={clientId === String(c.id)}
                      className={`nps-fila${clientId === String(c.id) ? ' nps-fila--activa' : ''}`}>
                      <span className="nps-fila__nombre">{c.name}</span>
                      <span className="nps-fila__vacio">—</span>
                    </Pulsable>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </Card>

        {/* Panel del cliente */}
        {!clientId ? (
          <Card>
            <EmptyState icon={<MousePointerClick />} title={t('nps.select_client')} />
          </Card>
        ) : (
          <div className="u-stack-16 u-min0">
            {/* Cabecera del cliente */}
            <Card>
              <div className="nps-cliente">
                <div className="u-flex1-min0">
                  <div className="nps-cliente__nombre"><EnlaceAFicha tipo="cliente" id={clientId} nombre={selectedClient?.name ?? t('legible.elemento_no_disponible')} /></div>
                  {selectedClient?.email
                    ? <div className="nps-cliente__email" title={t('clicontactos.email_empresa')}>{selectedClient.email}</div>
                    : selectedClient?.contact_email && <div className="nps-cliente__email">{t('clicontactos.email_del_contacto_principal', { email: selectedClient.contact_email })}</div>}
                </div>
                {latestHealth !== undefined && (
                  <div className="nps-cliente__salud">
                    <div className="nps-cliente__salud-valor" style={{ '--nps-color': colorDeSalud(latestHealth) } as CSSProperties}>{Math.round(latestHealth)}</div>
                    <div className="nps-cliente__salud-etiqueta">{t('nps.current_health')}</div>
                  </div>
                )}
                <Button variant="secondary" icon={<Calculator />} onClick={() => computeHealth()} loading={computing}>
                  {computing ? t('nps.calculating') : t('nps.calc_health')}
                </Button>
              </div>
              {/* 24-11-2026: componentes de la última foto; «—» = sin datos (su peso se reparte). */}
              {health[0] && (
                <dl className="nps-componentes" aria-label={t('nps.componentes')}>
                  {([
                    ['comp_nps', health[0].nps_component],
                    ['comp_entrega', health[0].delivery_component],
                    ['comp_presupuesto', health[0].budget_component],
                    ['comp_actividad', health[0].activity_component],
                  ] as const).map(([clave, valor]) => (
                    <div key={clave} className="nps-componentes__item">
                      <dt>{t(`nps.${clave}`)}</dt>
                      <dd title={valor === null ? t('nps.comp_sin_datos') : undefined}
                        style={valor === null ? undefined : { '--nps-color': colorDeSalud(valor) } as CSSProperties}>
                        {valor === null ? '—' : Math.round(valor)}
                      </dd>
                    </div>
                  ))}
                </dl>
              )}
            </Card>

            {/* Resumen NPS */}
            <Card>
              <Section title={t('nps.nps')}
                actions={<SelectorDePeriodo {...periodo.selector} />}>
                <div className={`nps-resumen${narrow ? ' nps-resumen--estrecho' : ''}`}>
                  <div>
                    <NPSGauge nps={summary?.nps} />
                    <dl className="nps-reparto">
                      {([
                        { label: t('nps.promoters'), key: 'promoters', color: 'var(--success)' },
                        { label: t('nps.passives'),  key: 'passives',  color: 'var(--orange)' },
                        { label: t('nps.detractors'), key: 'detractors', color: 'var(--danger)' },
                      ] as Array<{ label: string; key: 'promoters' | 'passives' | 'detractors'; color: string }>)
                        .map(({ label, key, color }) => (
                          <div key={key} className="nps-reparto__fila">
                            <dt>{summary?.[key] ? <Pulsable className="ficha-enlace" onClick={() => setCategoria(CATEGORIA[key])}>{label}</Pulsable> : label}</dt>
                            <dd style={{ '--nps-color': color } as CSSProperties}>{summary?.[key] ?? 0}</dd>
                          </div>
                        ))}
                    </dl>
                  </div>
                  <NpsTrendChart trend={summary?.trend} granularidad={periodo.granularidad}
                    error={errorDePeriodo ? t(`periodo_err.${errorDePeriodo.motivo}`, errorDePeriodo.params) : null} />
                </div>
              </Section>
            </Card>

            <Card>
              <Respuestas clienteId={clientId} categoria={categoria} onCategoria={setCategoria} />
            </Card>

            {/* Tendencia de salud */}
            <Card>
              <Section title={t('nps.health_trend')}>
                <HealthChart data={health} />
              </Section>
            </Card>

            {/* Registrar NPS */}
            <Card>
              <Section title={t('nps.register_nps')}>
                <div className="u-stack-12">
                  <div>
                    <div className="nps-etiqueta" id="nps-puntuacion">{t('nps.score_label')}</div>
                    <div className="nps-puntos" role="group" aria-labelledby="nps-puntuacion">
                      {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => (
                        <Pulsable key={n} aria-pressed={scoreInput === n} onClick={() => setScoreInput(n)}
                          className={`nps-punto${scoreInput === n ? ` nps-punto--activo nps-punto--${tramo(n)}` : ''}`}>{n}</Pulsable>
                      ))}
                    </div>
                  </div>
                  <Input label={t('nps.respondent')} value={respondent} onChange={e => setRespondent(e.target.value)} placeholder={t('nps.respondent')} />
                  <FormField label={t('nps.comment')}>
                    <Textarea value={comment} onChange={e => setComment(e.target.value)} rows={2} placeholder={t('nps.comment')} inputClassName="nps-textarea" />
                  </FormField>
                  <div>
                    <Button icon={<Send />} onClick={submitNPS} loading={submitting}>
                      {submitting ? t('nps.sending') : t('nps.submit_nps')}
                    </Button>
                  </div>
                </div>
              </Section>
            </Card>
          </div>
        )}
      </div>
    </PageShell>
  )
}
