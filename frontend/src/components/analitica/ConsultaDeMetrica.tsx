/**
 * Consultar una métrica (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §4 y §12): el formulario que arma la
 * intención (`MetricQuery`: dimensiones, filtros con operadores cerrados, periodo y grano) y la ejecuta
 * gobernada (`POST /analitica/metricas/{clave}/consultar`): enrutada, auditada y con recibo. Nunca SQL:
 * el compilador del servidor lo compone. Sustituye a los constructores visuales de consultas.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { Button, Checkbox, Select, SelectorDePeriodo, Switch } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { usePeriodo } from '../../hooks/usePeriodo'
import { SIN_HORA } from '../../utils/periodo'
import { analiticaApi, etiquetaDeDimension } from '../../services/api/analitica'
import type { ConsultaMetrica, Metrica, Preferencia } from '../../services/api/analitica'
import FiltrosDeMetrica from './FiltrosDeMetrica'
import RespuestaAnalitica from './RespuestaAnalitica'
import { filtrosDeFilas } from './filtros'
import type { FilaDeFiltro } from './filtros'

export { valoresDeFiltro } from './filtros'

/** La intención que se manda (pura: la prueban los tests). */
export function armarConsulta(m: Pick<Metrica, 'clave'>, dimensiones: string[], filtros: FilaDeFiltro[],
  periodo: { desde: string; hasta: string } | null, granularidad: 'day' | 'week' | 'month' | null): ConsultaMetrica {
  return {
    metric: m.clave, dimensions: dimensiones, filters: filtrosDeFilas(filtros),
    ...(periodo ? { time: { start: periodo.desde, end: periodo.hasta, ...(granularidad ? { granularity: granularidad } : {}) } } : {}),
  }
}

export default function ConsultaDeMetrica({ metrica, verSql = false }: { metrica: Metrica; verSql?: boolean }) {
  const t = useAppT()
  const toast = useToast()
  const periodo = usePeriodo({ defecto: '90d', granularidades: SIN_HORA, prefijo: 'm' })
  const [dimensiones, setDimensiones] = useState<string[]>([])
  const [filtros, setFiltros] = useState<FilaDeFiltro[]>([])
  const [conPeriodo, setConPeriodo] = useState(!!metrica.grano)
  const [serie, setSerie] = useState(false)
  const [preferencia, setPreferencia] = useState<Preferencia>('auto')
  const consultar = useMutation({
    mutationFn: () => analiticaApi.consultar(metrica.clave, armarConsulta(metrica, dimensiones, filtros,
      conPeriodo ? periodo.fechas : null, conPeriodo && serie ? periodo.granularidad as 'day' | 'week' | 'month' : null), preferencia),
    onError: e => toast.error(extractErr(e)),
  })
  const columnas = metrica.dimensiones
  return (
    <div className="u-stack-12">
      {columnas.length > 0 && (
        <fieldset className="ds-grupo-opciones u-stack-6">
          <legend>{t('analitica.dimensiones')}</legend>
          <div className="u-wrap-10">
            {columnas.map(d => (
              <Checkbox key={d} label={etiquetaDeDimension(metrica, d)} checked={dimensiones.includes(d)}
                onChange={v => setDimensiones(x => (v ? [...x, d] : x.filter(y => y !== d)))} />
            ))}
          </div>
        </fieldset>
      )}
      <FiltrosDeMetrica metrica={metrica} filas={filtros} onCambiar={setFiltros} />
      <Switch label={t('analitica.con_periodo')} checked={conPeriodo} onChange={setConPeriodo} />
      {conPeriodo && (
        <>
          <SelectorDePeriodo {...periodo.selector} />
          <Switch label={t('analitica.serie_temporal', { grano: t(`analitica.grano_${periodo.granularidad}`) })} checked={serie} onChange={setSerie} />
        </>
      )}
      <div className="u-row-between">
        <Select label={t('analitica.preferencia_motor')} value={preferencia} onChange={e => setPreferencia(e.target.value as Preferencia)}
          options={(['auto', 'postgres', 'duckdb'] as const).map(p => ({ value: p, label: t(`analitica.preferencia_${p}`) }))} />
        <Button icon={<Play />} loading={consultar.isPending} onClick={() => consultar.mutate()}>{t('analitica.consultar')}</Button>
      </div>
      {consultar.data && <RespuestaAnalitica respuesta={consultar.data} verSql={verSql} />}
    </div>
  )
}
