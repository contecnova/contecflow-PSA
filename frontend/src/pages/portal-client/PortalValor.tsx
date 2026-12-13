/**
 * «Lo que hemos conseguido juntos» (PENDIENTE 76, bloque 1; docs/portal/PORTAL_DE_VALOR.md §3-4): la portada de valor
 * del portal y los informes ejecutivos mensuales.
 *
 * - Portada: indicadores (objetivos cumplidos, tiempo hasta el primer valor, ahorro anual y ROI solo con permiso de
 *   presupuesto), lo pendiente (aprobaciones, facturas, estado del servicio, último informe) y cada resultado que el
 *   equipo PUBLICA (partida, objetivo, real y su serie). Nada que el equipo no haya publicado.
 * - Informes: los publicados de la empresa, en PDF; y a quién se envía cada mes (añadir o dar de baja, con el permiso
 *   de aprobar entregables).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Clock, Download, FileBarChart, Mail, PenLine, Receipt, Target, Trash2, TrendingUp, Wallet } from 'lucide-react'
import { AccionesDeFila, Button, IconButton, Input, Spinner, StatusBadge, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtDate, fmtDateTime, fmtNumber, fmtPct } from '../../utils/helpers'
import { useClientAuth, useErrorDelPortal, useLang } from './portalClientContext'
import { PortalCard, PortalEmpty, PortalKpi, PortalPageHeader, PortalProgress, PortalSection, PortalSpark, PortalTabs, formatMoney } from './PortalUI'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { Destinatario, Informe, ResultadoDeValor, Semaforo } from './portalValorApi'

export const TONO_DE_SEMAFORO: Record<Semaforo, StatusBadgeKind> = { verde: 'success', ambar: 'warning', rojo: 'danger', mantenimiento: 'info' }
const TONO_DE_RESULTADO: Record<string, StatusBadgeKind> = { conseguido: 'success', en_curso: 'accent', propuesto: 'neutral', no_conseguido: 'danger', cancelado: 'neutral' }

interface PermisosDelCliente { can_view_budget?: boolean; can_approve_deliverables?: boolean }
export function usePermisosDelCliente(): PermisosDelCliente {
  const sesion = useClientAuth() as { client?: PermisosDelCliente | null } | null
  return sesion?.client ?? {}
}

/** «2026-11» → «11/2026» (el periodo del informe se pinta con el mes, nunca con la clave). */
export const mesDe = (periodo: string) => { const [a, m] = periodo.split('-'); return m && a ? `${m}/${a}` : periodo }

function TarjetaDeResultado({ r }: { r: ResultadoDeValor }) {
  const t = useLang()
  const cifra = (v: number | null) => (v == null ? '—' : `${fmtNumber(v, 2)}${r.unidad ? ` ${r.unidad}` : ''}`)
  return (
    <PortalCard>
      <div className="u-stack-10">
        <div className="u-row-between">
          <strong>{r.indicador}</strong>
          <StatusBadge kind={TONO_DE_RESULTADO[r.estado] ?? 'neutral'} caps={false}>{t(`pv.resultado_${r.estado}`)}</StatusBadge>
        </div>
        <div className="u-wrap-10 u-text2-sm">
          <span>{t('pv.partida')}: {cifra(r.valor_partida)}</span>
          <span>{t('pv.objetivo')}: {cifra(r.objetivo)}</span>
          <span>{t('pv.real')}: {cifra(r.real)}</span>
        </div>
        {r.progreso != null && <PortalProgress value={r.progreso} color="var(--accent)" showLabel />}
        {r.serie.length > 1 && <PortalSpark values={r.serie.map(x => x.valor)} width={220} height={40} />}
        <div className="u-text3-xs">
          {r.fecha_real ? t('pv.medido_el', { fecha: fmtDate(r.fecha_real) }) : t('pv.sin_medicion')}
          {r.fecha_comprometida ? ` · ${t('pv.comprometido_para', { fecha: fmtDate(r.fecha_comprometida) })}` : ''}
        </div>
      </div>
    </PortalCard>
  )
}

function Portada({ onNavigate }: { onNavigate: (s: string) => void }) {
  const t = useLang()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PV.portada, queryFn: portalValorApi.portada })
  if (isLoading || !data) return <Spinner />
  const ind = data.indicadores
  const pend = data.pendiente
  return (
    <div className="u-stack-16">
      <div className="ds-grid-stats">
        <PortalKpi icon={Target} tone={ind.conseguidos > 0 ? 'success' : 'default'} label={t('pv.kpi_objetivos')}
          value={ind.pct_objetivos_cumplidos == null ? '—' : fmtPct(ind.pct_objetivos_cumplidos)}
          sub={t('pv.conseguidos_de', { conseguidos: ind.conseguidos, total: ind.resultados })} />
        <PortalKpi icon={Clock} label={t('pv.kpi_primer_valor')}
          value={ind.dias_hasta_primer_valor == null ? '—' : t('pv.dias', { n: ind.dias_hasta_primer_valor })}
          sub={ind.fecha_primer_valor ? fmtDate(ind.fecha_primer_valor) : undefined} />
        {ind.ahorro_anual != null && (
          <PortalKpi icon={Wallet} tone="accent" label={t('pv.kpi_ahorro')} value={formatMoney(ind.ahorro_anual, ind.moneda)}
            sub={ind.roi_pct == null ? undefined : t('pv.roi', { pct: fmtPct(ind.roi_pct) })} />
        )}
      </div>
      <PortalSection title={t('pv.pendiente')}>
        <div className="ds-grid-cards">
          <PortalCard tamano="compacto" onClick={() => onNavigate('aprobaciones')}>
            <div className="u-row-between"><span className="u-wrap-8"><PenLine size={16} aria-hidden="true" />{t('pv.aprobaciones_pendientes')}</span><strong>{pend.aprobaciones}</strong></div>
          </PortalCard>
          {pend.facturas != null && (
            <PortalCard tamano="compacto" onClick={() => onNavigate('invoices')}>
              <div className="u-row-between"><span className="u-wrap-8"><Receipt size={16} aria-hidden="true" />{t('pv.facturas_pendientes')}</span><strong>{pend.facturas}</strong></div>
            </PortalCard>
          )}
          <PortalCard tamano="compacto" onClick={() => onNavigate('estado')}>
            <div className="u-row-between"><span className="u-wrap-8"><TrendingUp size={16} aria-hidden="true" />{t('pv.estado_del_servicio')}</span>
              {pend.semaforo
                ? <StatusBadge kind={TONO_DE_SEMAFORO[pend.semaforo]} caps={false} dot>{t(`pv.semaforo_${pend.semaforo}`)}</StatusBadge>
                : <span className="u-text3-xs">{t('pv.sin_despliegues')}</span>}
            </div>
          </PortalCard>
          <PortalCard tamano="compacto">
            <div className="u-row-between"><span className="u-wrap-8"><FileBarChart size={16} aria-hidden="true" />{t('pv.ultimo_informe')}</span>
              <span>{pend.ultimo_informe ? mesDe(pend.ultimo_informe.periodo) : '—'}</span></div>
          </PortalCard>
        </div>
      </PortalSection>
      <PortalSection title={t('pv.resultados')} hint={t('pv.resultados_ayuda')}>
        {data.resultados.length === 0
          ? <PortalEmpty icon={Target} title={t('pv.sin_resultados')} description={t('pv.sin_resultados_ayuda')} />
          : <div className="ds-grid-cards">{data.resultados.map(r => <TarjetaDeResultado key={r.codigo} r={r} />)}</div>}
      </PortalSection>
    </div>
  )
}

function Destinatarios() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const puede = !!usePermisosDelCliente().can_approve_deliverables
  const [email, setEmail] = useState('')
  const [nombre, setNombre] = useState('')
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PV.destinatarios, queryFn: portalValorApi.destinatarios })
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_PV.destinatarios })
  const anadir = useMutation({
    mutationFn: () => portalValorApi.anadirDestinatario({ email: email.trim(), nombre: nombre.trim() || null }),
    onSuccess: () => { toast.success(t('pv.destinatario_anadido')); setEmail(''); setNombre(''); refrescar() },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const quitar = useMutation({
    mutationFn: (d: Destinatario) => portalValorApi.quitarDestinatario(d.email),
    onSuccess: () => { toast.success(t('pv.destinatario_quitado')); refrescar() },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  return (
    <PortalSection title={t('pv.destinatarios')} hint={t('pv.destinatarios_ayuda')}>
      <div className="u-stack-12">
        <Tabla<Destinatario> etiqueta={t('pv.destinatarios')} filas={data} cargando={isLoading} claveDeFila={d => d.email}
          vacio={{ icono: <Mail />, titulo: t('pv.sin_destinatarios') }}
          columnas={[
            { key: 'nombre', label: t('pv.nombre'), cabeceraDeFila: true, render: (_v, d) => d.nombre || '—' },
            { key: 'email', label: t('pv.correo') },
            ...(puede ? [{ key: 'acciones', label: <span className="u-sr-only">{t('pv.acciones')}</span>, alinear: 'derecha' as const, render: (_v: never, d: Destinatario) => (
              <AccionesDeFila><IconButton variante="caja" tono="peligro" ariaLabel={t('pv.dar_de_baja', { correo: d.email })} onClick={() => quitar.mutate(d)}><Trash2 /></IconButton></AccionesDeFila>
            ) }] : []),
          ]} />
        {puede && (
          <div className="ui-rejilla-campos">
            <Input label={t('pv.correo')} type="email" required maxLength={255} value={email} onChange={e => setEmail(e.target.value)} />
            <Input label={t('pv.nombre')} maxLength={255} value={nombre} onChange={e => setNombre(e.target.value)} />
            <div className="ui-rejilla-campos__accion">
              <Button variant="secondary" icon={<Mail />} loading={anadir.isPending} disabled={!/^\S+@\S+\.\S+$/.test(email.trim())} onClick={() => anadir.mutate()}>{t('pv.anadir_destinatario')}</Button>
            </div>
          </div>
        )}
      </div>
    </PortalSection>
  )
}

function Informes() {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PV.informes, queryFn: portalValorApi.informes })
  const bajar = async (i: Informe) => {
    try { downloadBlob(await portalValorApi.pdfDeInforme(i.codigo), `${i.codigo}.pdf`) } catch (e) { toast.error(error(e, t('pv.error'))) }
  }
  return (
    <div className="u-stack-20">
      <Tabla<Informe> etiqueta={t('pv.informes')} filas={data} cargando={isLoading} claveDeFila={i => i.codigo}
        vacio={{ icono: <FileBarChart />, titulo: t('pv.sin_informes'), descripcion: t('pv.sin_informes_ayuda') }}
        columnas={[
          { key: 'periodo', label: t('pv.mes'), cabeceraDeFila: true, render: (_v, i) => `${i.codigo} · ${mesDe(i.periodo)}` },
          { key: 'publicado_at', label: t('pv.publicado'), render: (_v, i) => fmtDateTime(i.publicado_at) },
          { key: 'acciones', label: <span className="u-sr-only">{t('pv.acciones')}</span>, alinear: 'derecha', render: (_v, i) => (
            <AccionesDeFila><Button variant="secondary" icon={<Download />} onClick={() => bajar(i)}>{t('pv.descargar_pdf')}</Button></AccionesDeFila>
          ) },
        ]} />
      <Destinatarios />
    </div>
  )
}

export function PortalValor({ onNavigate }: { onNavigate: (s: string) => void }) {
  const t = useLang()
  const [pestana, setPestana] = useState('portada')
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.titulo')} subtitle={t('pv.subtitulo')} />
      <PortalTabs ariaLabel={t('pv.titulo')} value={pestana} onChange={setPestana}
        tabs={[{ id: 'portada', label: t('pv.pestana_portada') }, { id: 'informes', label: t('pv.pestana_informes') }]} />
      {pestana === 'portada' ? <Portada onNavigate={onNavigate} /> : <Informes />}
    </div>
  )
}
