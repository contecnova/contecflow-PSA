/**
 * DataPlatformPage — Plataforma de datos: ETL, conectores,
 * streaming en tiempo real, snapshots versionados y linaje de plataforma.
 * Antes vivía en /bi tab "data".
 */
import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import { BarChart2, Database, Radio } from 'lucide-react'
import { Button, Select, EstadoDeError, EmptyState } from '../components/ui'
import { useToast } from '../context/ToastContext'
import { useAppLang } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import { biEtlApi, biIntelligenceApi, biPlatformApi, wsApi, apiWsUrl } from '../services/api'
import { CLAVES_ANALITICA, informesApi } from '../services/api/analitica'
import { RUTAS_DEL_MOTOR } from './analitica/rutas'
import BiEtlPanel from '../components/bi/BiEtlPanel'
import BiO365Panel from '../components/bi/BiO365Panel'
import VersionesDeDatos from '../components/bi/VersionesDeDatos'
import { extractErr, formateadorDeFecha } from '../utils/helpers'
import { STALE_DEFAULT_MS, STALE_PREVIEW_MS, WS_STREAM_RECONNECT_MS } from '../constants/timings'
import './DataPlatformPage.css'

// 30-11-2026 (D4): las versiones son instantáneas de lo que sincronizó un conector ETL (`/bi/versioning/*`,
// el único versionado de datasets); el conjunto se elige entre los conectores, ya no se escribe a mano.

interface StreamFrame {
  type?: string
  timestamp?: string
  anomaly_count?: number
}

export default function DataPlatformPage(): JSX.Element {
  const { t } = useAppLang()

  const toast = useToast()
  const navigate = useNavigate()
  const { puede } = useAuth()
  // 30-11-2026 (D4): los presets de `/bi/intelligence/reports/*` se retiraron; los informes salen del generador
  // único (`/analitica/informes`) y se abren en su pantalla (`/informes`). Sin las capacidades, no se piden.
  const veInformes = puede('informes.usar') && puede('analitica.metricas')
  const [informeId, setInformeId] = useState('')
  const [streamLive, setStreamLive] = useState(false)
  const [streamSnapshot, setStreamSnapshot] = useState<StreamFrame | null>(null)

  const [datasetKey, setDatasetKey] = useState('')

  // 23-11-2026 (04 M6): las consultas ya no se tragan el error con `.catch`; avisa el onError global
  // y la pantalla pinta el estado de error de la que alimenta cada tarjeta.
  const { data: informes = [], isError: informesError, error: informesErr, refetch: refetchInformes } = useQuery({
    queryKey: CLAVES_ANALITICA.informes,
    queryFn: informesApi.listar,
    enabled: veInformes,
    staleTime: STALE_DEFAULT_MS,
  })
  const informeEfectivo = informeId || informes[0]?.clave || ''
  const { data: deliveryOverview } = useQuery({
    queryKey: ['data-platform-delivery'],
    queryFn: () => biIntelligenceApi.deliveryOverview().then(r => r.data),
    staleTime: STALE_PREVIEW_MS,
  })
  const { data: linaje, isError: lineageError, error: lineageErr, refetch: refetchLinaje } = useQuery({
    queryKey: ['data-platform-lineage'],
    queryFn: () => biPlatformApi.lineage().then(r => r.data),
    staleTime: STALE_PREVIEW_MS,
  })
  const { data: conectoresEtl } = useQuery({
    queryKey: ['bi-etl-connectors'],
    queryFn: () => biEtlApi.listConnectors().then(r => r.data),
    staleTime: STALE_PREVIEW_MS,
  })
  const conectores = conectoresEtl?.connectors ?? []
  const datasetEfectivo = datasetKey || conectores[0]?.connector_id || ''
  // WebSocket realtime stream
  useEffect(() => {
    if (!streamLive) return undefined
    let ws: WebSocket | null = null
    let closed = false
    async function connect() {
      try {
        // Ticket de un solo uso, como el resto de WebSockets: el token en la
        // URL se rechaza en producción y la pantalla reconectaba sin fin.
        const ticket = (await wsApi.ticket())?.data?.ticket
        if (!ticket || closed) return
        ws = new WebSocket(apiWsUrl(`/bi/intelligence/realtime/stream?ticket=${encodeURIComponent(ticket)}`))
        ws.onmessage = (ev) => {
          try {
            const data = JSON.parse(ev.data) as StreamFrame
            if (data?.type === 'bi_intelligence_snapshot') setStreamSnapshot(data)
          } catch (_e) { /* accesorio: un fotograma mal formado del flujo en vivo se descarta; el siguiente llega solo */ }
        }
        ws.onclose = () => { if (!closed && streamLive) setTimeout(connect, WS_STREAM_RECONNECT_MS) }
      } catch (e) {
        // 23-11-2026: si no se consigue ni el ticket, se avisa y se apaga el flujo en vez de quedarse mudo.
        if (!closed) { toast.error(extractErr(e, t('dataplatform.error_streaming'))); setStreamLive(false) }
      }
    }
    connect()
    return () => { closed = true; if (ws) ws.close() }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- toast y t son estables en la práctica; reconectar por ellos reabriría el flujo
  }, [streamLive])

  return (
    <PageShell className="dpl-page">
      <PageHeader
        icon={<Database />}
        title={t('nav.data_platform')}
        subtitle={t('dataplatform.subtitulo')}
        showListExport={false}
      />

      <div className="u-stack-20">
        <BiEtlPanel />
        <BiO365Panel />

        <div className="dpl-grid">
          <div className="ds-card ds-card--plano dpl-card">
            <div className="dpl-card-head"><div className="dpl-section-title">{t('dataplatform.informes')}</div></div>
            <div className="dpl-card-body">
              {informesError && <EstadoDeError error={informesErr} onReintentar={() => { void refetchInformes() }} />}
              {veInformes ? (
                <>
                  <Select suelto placeholder={false} aria-label={t('dataplatform.informes')} value={informeEfectivo} onChange={e => setInformeId(e.target.value)} className="dpl-input" disabled={informes.length === 0}>
                    {informes.map(i => <option key={i.id ?? i.clave} value={i.clave}>{i.nombre}</option>)}
                  </Select>
                  <div>
                    <Button size="sm" variant="secondary" icon={<BarChart2 />} disabled={!informeEfectivo}
                      onClick={() => navigate(`${RUTAS_DEL_MOTOR.informes}?informe=${encodeURIComponent(informeEfectivo)}`)}>
                      {t('dataplatform.abrir_informe')}
                    </Button>
                  </div>
                </>
              ) : <div className="u-text3-xs">{t('dataplatform.sin_informes')}</div>}
              <div className="u-text3-xs">
                {puede('informes.programar')
                  ? <Link to="/reports?modo=scheduled">{t('dataplatform.envios', { activos: deliveryOverview?.active ?? 0, errores: deliveryOverview?.errored ?? 0 })}</Link>
                  : t('dataplatform.envios', { activos: deliveryOverview?.active ?? 0, errores: deliveryOverview?.errored ?? 0 })}
              </div>
            </div>
          </div>
          <div className="ds-card ds-card--plano dpl-card">
            <div className="dpl-card-head"><div className="dpl-section-title">{t('dataplatform.streaming')}</div></div>
            <div className="dpl-card-body">
              <div>
                <Button size="sm" variant={streamLive ? 'primary' : 'secondary'} icon={<Radio />} onClick={() => setStreamLive(v => !v)}>
                  {t(streamLive ? 'dataplatform.streaming_activo' : 'dataplatform.activar_streaming')}
                </Button>
              </div>
              <div className="u-text3-xs">
                {streamSnapshot?.timestamp
                  ? t('dataplatform.instantanea', { hora: formateadorDeFecha({ hour: '2-digit', minute: '2-digit', second: '2-digit' }).format(new Date(streamSnapshot.timestamp)), n: streamSnapshot.anomaly_count ?? 0 })
                  : t('dataplatform.sin_instantanea')}
              </div>
            </div>
          </div>
          <div className="ds-card ds-card--plano dpl-card">
            <div className="dpl-card-head"><div className="dpl-section-title">{t('dataplatform.linaje')}</div>
              <span className="u-text3-xs">{t('dataplatform.relaciones', { n: linaje?.edges?.length ?? 0 })}</span></div>
            <div className="dpl-card-body dpl-card-body--tight">
              {lineageError && <EstadoDeError error={lineageErr} onReintentar={() => { void refetchLinaje() }} />}
              <Select suelto placeholder={false} aria-label={t('dataplatform.dataset')} value={datasetEfectivo} onChange={e => setDatasetKey(e.target.value)} className="dpl-input" disabled={conectores.length === 0}>
                {conectores.map(c => <option key={c.connector_id} value={c.connector_id}>{c.nombre || t('legible.sin_nombre')}</option>)}
              </Select>
              {conectores.length === 0 && <EmptyState compacto icon={<Database />} title={t('dataplatform.sin_conectores')} />}
              <VersionesDeDatos key={datasetEfectivo} conjunto={datasetEfectivo} />
            </div>
          </div>
        </div>
      </div>
    </PageShell>
  )
}
