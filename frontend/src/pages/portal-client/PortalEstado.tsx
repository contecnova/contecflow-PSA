/**
 * Página de estado privada del cliente (PENDIENTE 76, bloque 3; docs/portal/PORTAL_DE_VALOR.md §6): semáforo de
 * cada despliegue del cliente (el del FDE, tal cual), disponibilidad de los últimos días, incidencias en curso con su
 * tiempo estimado de resolución y los mantenimientos (próximos, en curso e historial).
 */
import { useQuery } from '@tanstack/react-query'
import { Activity, CalendarClock, LifeBuoy, Server } from 'lucide-react'
import { Pulsable, StatusBadge, Spinner, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { fmtDateTime, fmtNumber } from '../../utils/helpers'
import { CLIENT_API, useLang } from './portalClientContext'
import { PortalCard, PortalKpi, PortalPageHeader, PortalSection } from './PortalUI'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { EstadoDelServicio, Mantenimiento } from './portalValorApi'
import { TONO_DE_SEMAFORO } from './PortalValor'

type Incidencia = EstadoDelServicio['incidencias'][number]
const TONO_DE_PRIORIDAD: Record<string, StatusBadgeKind> = { p1_critical: 'danger', p2_high: 'warning', p3_medium: 'info', p4_low: 'neutral' }
const TONO_DE_IMPACTO: Record<string, StatusBadgeKind> = { sin_corte: 'success', degradado: 'warning', corte: 'danger' }

function TablaDeMantenimientos({ filas, etiqueta, vacio }: { filas: Mantenimiento[]; etiqueta: string; vacio: string }) {
  const t = useLang()
  return (
    <Tabla<Mantenimiento> etiqueta={etiqueta} filas={filas} claveDeFila={(m, i) => `${m.inicio}-${i}`}
      vacio={{ icono: <CalendarClock />, titulo: vacio }}
      columnas={[
        { key: 'nombre', label: t('pv.mantenimiento'), cabeceraDeFila: true, render: (_v, m) => (
          <span className="u-stack-6"><span>{m.nombre}</span>{m.nota && <span className="u-text3-xs">{m.nota}</span>}</span>) },
        { key: 'inicio', label: t('pv.inicio'), render: (_v, m) => fmtDateTime(m.inicio) },
        { key: 'fin', label: t('pv.fin'), render: (_v, m) => fmtDateTime(m.fin) },
        { key: 'despliegue', label: t('pv.afecta_a'), render: (_v, m) => (m.general ? t('pv.todos_los_servicios') : m.despliegue ?? t('pv.toda_la_cuenta')) },
        { key: 'impacto', label: t('pv.impacto'), render: (_v, m) => (
          <span className="u-wrap-6">
            {m.impacto ? <StatusBadge kind={TONO_DE_IMPACTO[m.impacto] ?? 'neutral'} caps={false}>{t(`pv.impacto_${m.impacto}`)}</StatusBadge> : '—'}
            {m.en_curso && <StatusBadge kind="info" caps={false} dot>{t('pv.en_curso')}</StatusBadge>}
          </span>) },
      ]} />
  )
}

export function PortalEstado({ onNavigate }: { onNavigate?: (seccion: string) => void } = {}) {
  const t = useLang()
  const { data: tickets = [] } = useQuery<{ id: string; number?: string | null }[]>({
    queryKey: ['portal-sd-tickets'], queryFn: () => CLIENT_API.get('/sd/tickets/client/my').then(r => r.data),
  })
  const abrirTicket = (numero: string) => {
    const mio = tickets.find(x => x.number === numero)
    if (!mio || !onNavigate) return undefined
    return () => {
      const url = new URL(window.location.href)
      url.searchParams.set('ticket', mio.id)
      window.history.replaceState(window.history.state, '', url)
      onNavigate('support')
    }
  }
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PV.estado, queryFn: portalValorApi.estado, refetchInterval: 60_000 })
  if (isLoading || !data) return <div className="u-stack-16"><PortalPageHeader title={t('pv.estado_titulo')} /><Spinner /></div>
  const d = data.disponibilidad
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.estado_titulo')} subtitle={t('pv.estado_subtitulo')} icon={Activity} />
      <div className="ds-grid-stats">
        <PortalCard>
          <div className="u-stack-8">
            <span className="ds-eyebrow">{t('pv.estado_general')}</span>
            {data.semaforo
              ? <StatusBadge kind={TONO_DE_SEMAFORO[data.semaforo]} caps={false} dot>{t(`pv.semaforo_${data.semaforo}`)}</StatusBadge>
              : <span className="u-text3-xs">{t('pv.sin_despliegues')}</span>}
          </div>
        </PortalCard>
        <PortalKpi icon={Activity} tone={d.pct >= 99.5 ? 'success' : d.pct >= 98 ? 'warning' : 'danger'} label={t('pv.disponibilidad', { dias: d.dias })}
          value={`${fmtNumber(d.pct, 2)}%`} sub={t('pv.minutos_sin_servicio', { n: d.minutos_sin_servicio })} />
        <PortalKpi icon={LifeBuoy} tone={data.incidencias.length ? 'warning' : 'success'} label={t('pv.incidencias_en_curso')} value={data.incidencias.length} />
        <PortalKpi icon={CalendarClock} label={t('pv.mantenimientos_proximos')} value={data.mantenimientos.proximos.length} />
      </div>
      <PortalSection title={t('pv.servicios')}>
        <Tabla etiqueta={t('pv.servicios')} filas={data.despliegues} claveDeFila={x => x.codigo}
          vacio={{ icono: <Server />, titulo: t('pv.sin_despliegues') }}
          columnas={[
            { key: 'nombre', label: t('pv.servicio'), cabeceraDeFila: true, render: (_v, x) => `${x.codigo} · ${x.nombre}` },
            { key: 'entorno', label: t('pv.entorno'), render: (_v, x) => t(`pv.entorno_${x.entorno}`) },
            { key: 'version', label: t('pv.version'), render: (_v, x) => x.version ?? '—' },
            { key: 'semaforo', label: t('pv.estado'), render: (_v, x) => <StatusBadge kind={TONO_DE_SEMAFORO[x.semaforo]} caps={false} dot>{t(`pv.semaforo_${x.semaforo}`)}</StatusBadge> },
            { key: 'actualizado', label: t('pv.actualizado'), render: (_v, x) => fmtDateTime(x.actualizado) },
          ]} />
      </PortalSection>
      <PortalSection title={t('pv.incidencias_en_curso')}>
        <Tabla<Incidencia> etiqueta={t('pv.incidencias_en_curso')} filas={data.incidencias} claveDeFila={x => x.numero}
          vacio={{ icono: <LifeBuoy />, titulo: t('pv.sin_incidencias') }}
          columnas={[
            { key: 'titulo', label: t('pv.incidencia'), cabeceraDeFila: true, render: (_v, x) => {
              const abrir = abrirTicket(x.numero)
              const texto = `${x.numero} · ${x.titulo}`
              return abrir ? <Pulsable className="ficha-enlace" onClick={abrir}>{texto}</Pulsable> : texto
            } },
            { key: 'prioridad', label: t('pv.prioridad'), render: (_v, x) => <StatusBadge kind={TONO_DE_PRIORIDAD[x.prioridad] ?? 'neutral'} caps={false}>{t(`pv.prioridad_${x.prioridad}`)}</StatusBadge> },
            { key: 'estado', label: t('pv.estado'), render: (_v, x) => t(`pv.ticket_${x.estado}`) },
            { key: 'abierta', label: t('pv.abierta'), render: (_v, x) => fmtDateTime(x.abierta) },
            { key: 'estimada', label: t('pv.resolucion_estimada'), render: (_v, x) => fmtDateTime(x.estimada) },
          ]} />
      </PortalSection>
      <PortalSection title={t('pv.mantenimientos_proximos')}>
        <TablaDeMantenimientos filas={data.mantenimientos.proximos} etiqueta={t('pv.mantenimientos_proximos')} vacio={t('pv.sin_mantenimientos')} />
      </PortalSection>
      <PortalSection title={t('pv.historial_de_mantenimientos')}>
        <TablaDeMantenimientos filas={data.mantenimientos.historial} etiqueta={t('pv.historial_de_mantenimientos')} vacio={t('pv.sin_mantenimientos')} />
      </PortalSection>
    </div>
  )
}
