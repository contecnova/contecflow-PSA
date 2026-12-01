/**
 * Consultar una métrica (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §4 y §12): el formulario que arma la
 * intención (`MetricQuery`: dimensiones, filtros con operadores cerrados, periodo y grano) y la ejecuta
 * gobernada (`POST /analitica/metricas/{clave}/consultar`): enrutada, auditada y con recibo. Nunca SQL:
 * el compilador del servidor lo compone. Sustituye a los constructores visuales de consultas.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Play, Plus, X } from 'lucide-react'
import { Button, Checkbox, IconButton, Input, Select, SelectorDePeriodo, Switch } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { usePeriodo } from '../../hooks/usePeriodo'
import { SIN_HORA } from '../../utils/periodo'
import { OPERADORES, analiticaApi, etiquetaDeDimension } from '../../services/api/analitica'
import type { ConsultaMetrica, FiltroDeConsulta, Metrica, Operador, Preferencia } from '../../services/api/analitica'
import RespuestaAnalitica from './RespuestaAnalitica'

interface FilaDeFiltro { column: string; op: Operador; valor: string }

/** Valores del filtro: listas separadas por comas para `in`, `not_in` y `between`; nada para `is_null`. */
export function valoresDeFiltro(op: Operador, valor: string): unknown[] {
  if (op === 'is_null') return []
  const partes = op === 'in' || op === 'not_in' || op === 'between'
    ? valor.split(',').map(v => v.trim()).filter(Boolean) : [valor.trim()]
  return partes.map(v => (v !== '' && Number.isFinite(Number(v)) ? Number(v) : v))
}

/** La intención que se manda (pura: la prueban los tests). */
export function armarConsulta(m: Pick<Metrica, 'clave'>, dimensiones: string[], filtros: FilaDeFiltro[],
  periodo: { desde: string; hasta: string } | null, granularidad: 'day' | 'week' | 'month' | null): ConsultaMetrica {
  const filters: FiltroDeConsulta[] = filtros
    .filter(f => f.column && (f.op === 'is_null' || f.valor.trim()))
    .map(f => ({ column: f.column, op: f.op, values: valoresDeFiltro(f.op, f.valor) }))
  return {
    metric: m.clave, dimensions: dimensiones, filters,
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
  const cambiarFiltro = (i: number, cambio: Partial<FilaDeFiltro>) => setFiltros(fs => fs.map((f, j) => (j === i ? { ...f, ...cambio } : f)))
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
      <div className="u-stack-8">
        <div className="u-row-between">
          <span className="u-text2-sm">{t('analitica.filtros')}</span>
          <Button variant="ghost" icon={<Plus />} disabled={!columnas.length}
            onClick={() => setFiltros(fs => [...fs, { column: columnas[0] ?? '', op: 'eq', valor: '' }])}>
            {t('analitica.anadir_filtro')}
          </Button>
        </div>
        {filtros.map((f, i) => (
          <div key={i} className="u-row-8">
            <Select label={t('analitica.filtro_columna')} value={f.column} onChange={e => cambiarFiltro(i, { column: e.target.value })}
              options={columnas.map(c => ({ value: c, label: etiquetaDeDimension(metrica, c) }))} />
            <Select label={t('analitica.filtro_operador')} value={f.op} onChange={e => cambiarFiltro(i, { op: e.target.value as Operador })}
              options={OPERADORES.map(o => ({ value: o, label: t(`analitica.op_${o}`) }))} />
            <Input label={t('analitica.filtro_valor')} value={f.valor} disabled={f.op === 'is_null'}
              hint={f.op === 'in' || f.op === 'not_in' || f.op === 'between' ? t('analitica.filtro_valor_lista') : undefined}
              onChange={e => cambiarFiltro(i, { valor: e.target.value })} />
            <IconButton variante="caja" ariaLabel={t('analitica.quitar_filtro')} onClick={() => setFiltros(fs => fs.filter((_x, j) => j !== i))}>
              <X />
            </IconButton>
          </div>
        ))}
      </div>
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
