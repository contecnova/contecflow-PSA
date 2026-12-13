/**
 * Configuración → Finanzas → Divisas (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md).
 *
 * - Estado de los tipos del BCE: última fecha publicada y cuándo se descargó, días sin actualizar (aviso si pasan de
 *   `EXCHANGE_RATES_STALE_DAYS`), monedas, desde cuándo hay histórico y si la actualización automática está activa.
 * - «Actualizar ahora» (tipos del día) y «Cargar histórico» (eurofxref-hist.xml, gratuito; idempotente, desde una
 *   fecha opcional). Los dos dejan rastro en la cadena de auditoría y, con cola, van al worker.
 * - Tabla de tipos con buscador (moneda o fecha AAAA-MM-DD) y páginas.
 * Toda la sección es de `divisas.administrar`. Nunca ids: monedas por su código ISO.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Coins, Download, History, RefreshCw } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Buscador, Button, CampoFecha, EmptyState, KpiCard, Section, Spinner, StatusBadge,
  Tabla, type ColumnaTabla,
} from '../../components/ui'
import Pagination from '../../components/ui/Pagination'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDate, fmtDateTime, localeActivo } from '../../utils/helpers'
import { divisasApi, type FilaDeTipo, type ResultadoDeCarga } from '../../services/api/divisas'

const CLAVE = ['divisas']
const POR_PAGINA = 50

export default function DivisasSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [pagina, setPagina] = useState(1)
  const [desde, setDesde] = useState('')
  const estado = useQuery({ queryKey: [...CLAVE, 'estado'], queryFn: divisasApi.estado })
  const tabla = useQuery({ queryKey: [...CLAVE, 'tipos', q, pagina], queryFn: () => divisasApi.tipos(q, pagina, POR_PAGINA) })
  const hecho = (r: ResultadoDeCarga) => {
    toast.success(r.status === 'queued' ? t('divisas.en_cola')
      : t('divisas.cargados', { n: (r.insertados ?? r.upserted ?? 0).toLocaleString(localeActivo()) }))
    void qc.invalidateQueries({ queryKey: CLAVE })
  }
  const fallo = (e: unknown) => toast.error(extractErr(e, t('divisas.err')))
  const actualizar = useMutation({ mutationFn: divisasApi.actualizar, onSuccess: hecho, onError: fallo })
  const historico = useMutation({ mutationFn: () => divisasApi.cargarHistorico(desde || undefined), onSuccess: hecho, onError: fallo })

  if (estado.isLoading) return <Spinner label={t('divisas.cargando')} />
  const e = estado.data
  if (!e) return <Aviso tono="peligro">{extractErr(estado.error, t('divisas.err'))}</Aviso>

  const columnas: ColumnaTabla<FilaDeTipo>[] = [
    { key: 'fecha', label: t('divisas.col_fecha'), render: (_: never, f) => fmtDate(f.fecha) },
    { key: 'par', label: t('divisas.col_par'), cabeceraDeFila: true, render: (_: never, f) => `${f.de} → ${f.a}` },
    { key: 'tipo', label: t('divisas.col_tipo'), alinear: 'derecha', render: (_: never, f) =>
      f.tipo.toLocaleString(localeActivo(), { maximumFractionDigits: 6 }) },
    { key: 'origen', label: t('divisas.col_origen'), render: (_: never, f) =>
      <StatusBadge kind={f.propio ? 'accent' : 'neutral'} caps={false}>{t(f.propio ? 'divisas.origen_propio'
        : f.origen === 'ecb' ? 'divisas.origen_bce' : 'divisas.origen_otro')}</StatusBadge> },
  ]
  const datos = tabla.data
  return (
    <div className="u-stack-16">
      {e.antiguos
        ? <Aviso tono="aviso">{e.ultima_fecha ? t('divisas.aviso_antiguos', { dias: e.dias_sin_actualizar ?? 0, n: e.dias_aviso })
          : t('divisas.aviso_sin_tipos')}</Aviso>
        : <Aviso tono="info">{t('divisas.explicacion')}</Aviso>}
      <div className="ds-grid-stats">
        <KpiCard icon={<CalendarClock />} label={t('divisas.ultima')} value={e.ultima_fecha ? fmtDate(e.ultima_fecha) : '—'}
          sub={e.actualizado_en ? t('divisas.descargado', { cuando: fmtDateTime(e.actualizado_en) }) : undefined} warning={e.antiguos} />
        <KpiCard icon={<RefreshCw />} label={t('divisas.dias_sin_actualizar')} value={e.dias_sin_actualizar ?? '—'}
          sub={t('divisas.aviso_desde', { n: e.dias_aviso })} warning={e.antiguos} />
        <KpiCard icon={<Coins />} label={t('divisas.monedas')} value={e.monedas} />
        <KpiCard icon={<History />} label={t('divisas.historico_desde')} value={e.primera_fecha ? fmtDate(e.primera_fecha) : '—'}
          sub={t('divisas.filas', { n: e.filas.toLocaleString(localeActivo()) })} />
      </div>
      <Section title={t('divisas.actualizar_titulo')} subtitle={t('divisas.cargar_desde_ayuda')}
        actions={<StatusBadge kind={e.actualizacion_automatica ? 'success' : 'neutral'} dot caps={false}>
          {t(e.actualizacion_automatica ? 'divisas.auto_si' : 'divisas.auto_no')}</StatusBadge>}>
        <div className="ui-rejilla-campos">
          <CampoFecha label={t('divisas.cargar_desde')} value={desde} onChange={setDesde} />
        </div>
        <div className="u-row-10">
          <Button icon={<RefreshCw />} loading={actualizar.isPending} onClick={() => actualizar.mutate()}>{t('divisas.actualizar_ahora')}</Button>
          <Button variant="secondary" icon={<Download />} loading={historico.isPending} onClick={() => historico.mutate()}>{t('divisas.cargar_historico')}</Button>
        </div>
      </Section>
      <Section title={t('divisas.tabla_titulo')}>
        <BarraDeFiltros>
          <Buscador value={q} retardo={300} onChange={v => { setQ(v); setPagina(1) }} placeholder={t('divisas.buscar')} aria-label={t('divisas.buscar')} />
        </BarraDeFiltros>
        {datos && datos.total === 0 && !tabla.isLoading
          ? <EmptyState compacto icon={<Coins size={28} />} title={t(q ? 'divisas.sin_resultados' : 'divisas.sin_tipos')} />
          : <Tabla etiqueta={t('divisas.tabla_titulo')} columnas={columnas} filas={datos?.items ?? []} claveDeFila={f => f.clave}
              cargando={tabla.isLoading} densidad="compacta" />}
        {datos && <Pagination page={datos.pagina} totalPages={Math.ceil(datos.total / POR_PAGINA)} onChange={setPagina}
          total={datos.total} pageSize={POR_PAGINA} />}
      </Section>
    </div>
  )
}
