/**
 * Panel de gestión de auditorías (docs/AUDITORIAS.md §11.5; `auditorias.gestionar`): estados, semáforos, nota
 * media de las cerradas, vencidas, hallazgos abiertos por clasificación, acciones abiertas y vencidas y eficacia
 * de las acciones verificadas. De los dos orígenes o del elegido.
 * F6 (§15.1): las cifras son teselas del CATÁLOGO del motor analítico (`KpiDelCatalogo`, métricas `auditorias_*`,
 * `hallazgos_auditoria_*`, `acciones_auditoria_*`, `escalados_auditoria_abiertos`), con el dato del panel de respaldo
 * mientras la métrica no esté certificada; las mismas cifras que BI, «Preguntar a los datos» y Nexus.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle, CalendarCheck, CalendarX, ClipboardCheck, Gauge, ListChecks, Megaphone, Repeat, ShieldCheck, TrafficCone,
} from 'lucide-react'
import { BarraDeFiltros, Card, Cargando, Pulsable, Segmentado, Tabla } from '../ui'
import { KpiDelCatalogo } from '../dashboard/DashKit'
import type { FiltroDeConsulta } from '../../services/api/analitica'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { ResumenAud } from '../../services/api/auditorias'
import { ClasificacionAud, EstadoAud, SemaforoAud, rutaDeAuditoria, textoEn } from './comun'

export default function PanelDeAuditorias() {
  const t = useAppT()
  const { lang } = useAppLang()
  const navegar = useNavigate()
  const [origen, setOrigen] = useState('')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_AUD.panel(origen), queryFn: () => audApi.panel(origen || undefined) })
  if (isLoading || !data) return <Cargando />
  const abiertos = Object.values(data.hallazgos_abiertos).reduce((a, b) => a + b, 0)
  // El segmento de origen se pasa a la métrica como filtro; el año en curso, a las que miden el plan.
  const filtros: FiltroDeConsulta[] = origen ? [{ column: 'origen', op: 'eq', values: [origen] }] : []
  const anio = new Date().getFullYear()
  const delAnio = { desde: `${anio}-01-01`, hasta: `${anio}-12-31` }
  const abrir = (tab: string, d: Record<string, string> = {}) =>
    navegar(`/auditorias?${new URLSearchParams({ tab, ...(origen ? { origen } : {}), ...d })}`)
  const pct = (v: number) => `${new Intl.NumberFormat(lang, { maximumFractionDigits: 1 }).format(v)} %`
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Segmentado aria-label={t('aud.origen')} valor={origen} onChange={setOrigen} opciones={[
          { valor: '', etiqueta: t('aud.origen_todos') }, { valor: 'auditorias', etiqueta: t('aud.origen_auditorias') },
          { valor: 'certificacion', etiqueta: t('aud.origen_certificacion') }]} />
      </BarraDeFiltros>
      <div className="ds-grid-stats">
        <KpiDelCatalogo icon={<ClipboardCheck />} label={t('aud.auditorias')} respaldo={data.auditorias}
          metrica={{ clave: 'auditorias_total', origen: 'auditorias/total', filtros }} onClick={() => abrir('lista')} />
        <KpiDelCatalogo icon={<Gauge />} label={t('aud.nota_media')} respaldo={data.nota_media}
          metrica={{ clave: 'auditorias_nota_media', origen: 'auditorias/nota_media', filtros }} onClick={() => abrir('lista', { estado: 'cerrada' })} />
        <KpiDelCatalogo icon={<TrafficCone />} label={t('aud.semaforo_rojo_pct')} respaldo={data.semaforo_rojo_pct}
          metrica={{ clave: 'auditorias_semaforo_rojo_pct', origen: 'auditorias/semaforo_rojo', filtros }}
          formato={pct} tono={v => ({ danger: v != null && v > 0 })} onClick={() => abrir('lista', { semaforo: 'rojo' })} />
        <KpiDelCatalogo icon={<CalendarX />} label={t('aud.vencidas')} respaldo={data.vencidas}
          metrica={{ clave: 'auditorias_vencidas', origen: 'auditorias/vencidas', filtros }}
          tono={v => ({ warning: v != null && v > 0 })} />
        <KpiDelCatalogo icon={<CalendarCheck />} label={t('aud.cumplimiento_plan')} respaldo={data.cumplimiento_plan}
          metrica={{ clave: 'auditorias_cumplimiento_plan', origen: 'auditorias/cumplimiento_plan', ...delAnio }}
          formato={pct} sub={t('aud.del_anio', { anio })} onClick={() => abrir('planificacion')} />
        <KpiDelCatalogo icon={<Repeat />} label={t('aud.nc_repetidas')} respaldo={data.nc_repetidas}
          metrica={{ clave: 'auditorias_nc_repetidas', origen: 'auditorias/nc_repetidas', ...delAnio }}
          sub={t('aud.del_anio', { anio })} tono={v => ({ warning: v != null && v > 0 })} />
        <KpiDelCatalogo icon={<AlertTriangle />} label={t('aud.hallazgos_abiertos')} respaldo={abiertos}
          metrica={{ clave: 'hallazgos_auditoria_abiertos', origen: 'auditorias/hallazgos_abiertos', filtros }}
          tono={() => ({ danger: (data.hallazgos_abiertos.nc_mayor ?? 0) > 0 })} onClick={() => abrir('hallazgos')} />
        <KpiDelCatalogo icon={<ListChecks />} label={t('aud.acciones_abiertas')} respaldo={data.acciones_abiertas}
          metrica={{ clave: 'acciones_auditoria_abiertas', origen: 'auditorias/acciones_abiertas', filtros }} onClick={() => abrir('hallazgos')} />
        <KpiDelCatalogo icon={<CalendarX />} label={t('aud.acciones_vencidas')} respaldo={data.acciones_vencidas}
          metrica={{ clave: 'acciones_auditoria_vencidas', origen: 'auditorias/acciones_vencidas', filtros }}
          tono={v => ({ warning: v != null && v > 0 })} />
        <KpiDelCatalogo icon={<ShieldCheck />} label={t('aud.eficacia')} respaldo={data.eficacia}
          metrica={{ clave: 'acciones_auditoria_eficacia', origen: 'auditorias/eficacia', filtros }} formato={pct} />
        <KpiDelCatalogo icon={<Megaphone />} label={t('aud.escalados_abiertos')} respaldo={data.escalados_abiertos}
          metrica={{ clave: 'escalados_auditoria_abiertos', origen: 'auditorias/escalados_abiertos' }}
          tono={v => ({ warning: v != null && v > 0 })} onClick={() => abrir('escalado')} />
      </div>
      <div className="ds-grid-cards">
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.por_estado')}</strong>
            <div className="frm-fila">
              {Object.entries(data.estados).map(([k, n]) => <Pulsable key={k} className="frm-fila" onClick={() => abrir('lista', { estado: k })}><EstadoAud valor={k} />{n}</Pulsable>)}
            </div>
          </div>
        </Card>
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.por_semaforo')}</strong>
            <div className="frm-fila">
              {Object.entries(data.semaforos).map(([k, n]) => <Pulsable key={k} className="frm-fila" onClick={() => abrir('lista', { semaforo: k })}><SemaforoAud valor={k} />{n}</Pulsable>)}
            </div>
          </div>
        </Card>
        <Card>
          <div className="u-stack-8">
            <strong>{t('aud.hallazgos_abiertos')}</strong>
            <div className="frm-fila">
              {Object.entries(data.hallazgos_abiertos).map(([k, n]) => <Pulsable key={k} className="frm-fila" onClick={() => abrir('hallazgos', { clasificacion: k })}><ClasificacionAud valor={k} />{n}</Pulsable>)}
            </div>
          </div>
        </Card>
      </div>
      <Tabla<ResumenAud> etiqueta={t('aud.recientes')} filas={data.recientes} claveDeFila={a => a.id}
        onFila={a => navegar(rutaDeAuditoria(a))}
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
