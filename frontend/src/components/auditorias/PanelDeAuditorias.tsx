/**
 * Panel de gestión de auditorías (docs/AUDITORIAS.md §11.5; `auditorias.gestionar`): estados, semáforos, nota
 * media de las cerradas, vencidas, hallazgos abiertos por clasificación, acciones abiertas y vencidas y eficacia
 * de las acciones verificadas. De los dos orígenes o del elegido. Los paneles analíticos certificados son de F6.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, CalendarX, ClipboardCheck, Gauge, ListChecks, ShieldCheck } from 'lucide-react'
import { BarraDeFiltros, Card, Cargando, KpiCard, Segmentado, Tabla } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import { ClasificacionAud, EstadoAud, SemaforoAud, textoEn } from './comun'

export default function PanelDeAuditorias() {
  const t = useAppT()
  const { lang } = useAppLang()
  const navegar = useNavigate()
  const [origen, setOrigen] = useState('')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_AUD.panel(origen), queryFn: () => audApi.panel(origen || undefined) })
  if (isLoading || !data) return <Cargando />
  const abiertos = Object.values(data.hallazgos_abiertos).reduce((a, b) => a + b, 0)
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Segmentado aria-label={t('aud.origen')} valor={origen} onChange={setOrigen} opciones={[
          { valor: '', etiqueta: t('aud.origen_todos') }, { valor: 'auditorias', etiqueta: t('aud.origen_auditorias') },
          { valor: 'certificacion', etiqueta: t('aud.origen_certificacion') }]} />
      </BarraDeFiltros>
      <div className="ds-grid-stats">
        <KpiCard icon={<ClipboardCheck />} label={t('aud.auditorias')} value={data.auditorias} />
        <KpiCard icon={<Gauge />} label={t('aud.nota_media')} value={data.nota_media ?? '—'} />
        <KpiCard icon={<CalendarX />} label={t('aud.vencidas')} value={data.vencidas} warning={data.vencidas > 0} />
        <KpiCard icon={<AlertTriangle />} label={t('aud.hallazgos_abiertos')} value={abiertos}
          danger={(data.hallazgos_abiertos.nc_mayor ?? 0) > 0} />
        <KpiCard icon={<ListChecks />} label={t('aud.acciones_abiertas')} value={data.acciones_abiertas}
          sub={data.acciones_vencidas ? t('aud.n_vencidas', { n: data.acciones_vencidas }) : undefined}
          warning={data.acciones_vencidas > 0} />
        <KpiCard icon={<ShieldCheck />} label={t('aud.eficacia')} value={data.eficacia === null ? '—' : `${data.eficacia} %`} />
      </div>
      <div className="aud-rejilla">
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.por_estado')}</strong>
            <div className="frm-fila">
              {Object.entries(data.estados).map(([k, n]) => <span key={k} className="frm-fila"><EstadoAud valor={k} />{n}</span>)}
            </div>
          </div>
        </Card>
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.por_semaforo')}</strong>
            <div className="frm-fila">
              {Object.entries(data.semaforos).map(([k, n]) => <span key={k} className="frm-fila"><SemaforoAud valor={k} />{n}</span>)}
            </div>
          </div>
        </Card>
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.hallazgos_abiertos')}</strong>
            <div className="frm-fila">
              {Object.entries(data.hallazgos_abiertos).map(([k, n]) => <span key={k} className="frm-fila"><ClasificacionAud valor={k} />{n}</span>)}
            </div>
          </div>
        </Card>
      </div>
      <Tabla<ResumenAud> etiqueta={t('aud.recientes')} filas={data.recientes} claveDeFila={a => a.id}
        onFila={a => navegar(a.origen === 'auditorias' ? `/auditorias/${a.id}` : '/certificaciones?tab=auditorias')}
        vacio={{ icono: <ClipboardCheck />, titulo: t('aud.sin_auditorias') }}
        columnas={[
          { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true },
          { key: 'tipo', label: t('aud.tipo'), render: (_v, a) => textoEn(a.tipo_nombres, lang) || a.tipo },
          { key: 'fecha_prevista', label: t('aud.fecha_prevista'), render: (_v, a) => fmtDate(a.fecha_prevista) },
          { key: 'estado', label: t('aud.estado'), render: (_v, a) => <EstadoAud valor={a.estado} /> },
          { key: 'nota', label: t('frm.nota'), alinear: 'derecha', render: (_v, a) => <SemaforoAud valor={a.semaforo} nota={a.nota} /> },
        ]} />
    </div>
  )
}
