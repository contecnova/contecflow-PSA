/**
 * Simulador: la política (tal como está en el editor, aunque no esté guardada)
 * contra las últimas N entidades del dominio o un rango de fechas. Sin efectos.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { politicasApi } from '../../services/api'
import type { DocumentoDePolitica, ExplicacionDePolitica, Huella, Simulacion } from '../../services/api/tipos-politicas'
import { Button, EmptyState, KpiCard, Spinner, Checkbox, Radio, StatusBadge, Aviso } from '../ui'
import DateInput from '../ui/DateInput'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import type { TipoDeFicha } from '../fichas/rutas'
import { extractErr } from '../../utils/helpers'
import { textoDeValor, useTextos, tonoDePolitica } from './comun'
import { Input } from '../ui'

export default function Simulador({ documento }: { documento: DocumentoDePolitica & { id?: string; familia_id?: string } }) {
  const { t } = useTextos()
  const [modo, setModo] = useState<'ultimos' | 'rango'>('ultimos')
  const [ultimos, setUltimos] = useState<number | ''>('')
  const [desde, setDesde] = useState('')
  const [hasta, setHasta] = useState('')
  const [soloCambios, setSoloCambios] = useState(true)
  const sim = useMutation({
    mutationFn: () => politicasApi.simular({
      documento, ...(modo === 'ultimos' ? (ultimos ? { ultimos: Number(ultimos) } : {}) : { desde: desde || undefined, hasta: hasta || undefined }),
    }),
  })
  return (
    <div className="u-stack-14">
      <p className="pol-ayuda">{t('pol.simulador_ayuda')}</p>
      <div className="pol-fila" role="group" aria-label={t('pol.que_simular')}>
        <Radio chip name="modo-sim" label={t('pol.ultimos')} checked={modo === 'ultimos'} onChange={() => setModo('ultimos')} />
        {modo === 'ultimos' && <Input type="number" min={1} aria-label={t('pol.cuantos')} placeholder={t('pol.por_defecto')} value={ultimos} onChange={e => setUltimos(e.target.value ? Number(e.target.value) : '')} className="pol-campo--corto" />}
        <Radio chip name="modo-sim" label={t('pol.rango')} checked={modo === 'rango'} onChange={() => setModo('rango')} />
        {modo === 'rango' && <>
          <DateInput className="pol-campo" aria-label={t('pol.desde')} value={desde} onChange={e => setDesde(e.target.value)} />
          <DateInput className="pol-campo" aria-label={t('pol.hasta')} value={hasta} onChange={e => setHasta(e.target.value)} />
        </>}
        <Button icon={<Play />} onClick={() => sim.mutate()} loading={sim.isPending}>{t('pol.simular')}</Button>
      </div>
      {sim.isPending && <Spinner label={t('pol.simulando')} />}
      {sim.isError && <Aviso tono="peligro">{extractErr(sim.error, t('pol.error_simular'))}</Aviso>}
      {sim.data && <Resultados s={sim.data} soloCambios={soloCambios} setSoloCambios={setSoloCambios} />}
    </div>
  )
}

/** Los mismos grupos que cuenta el servidor (`politicas/simulador.py`). */
type Grupo = 'mas_aprobacion' | 'menos_aprobacion' | 'nuevos_bloqueos' | 'auto_aprobadas'
const niveles = (h: Huella) => h.niveles + h.pasos
const EN_GRUPO: Record<Grupo, (antes: Huella, despues: Huella) => boolean> = {
  mas_aprobacion: (a, d) => niveles(d) > niveles(a),
  menos_aprobacion: (a, d) => niveles(d) < niveles(a),
  nuevos_bloqueos: (a, d) => d.decision === 'block' && a.decision !== 'block',
  auto_aprobadas: (a, d) => d.decision === 'auto_approve' && a.decision !== 'auto_approve',
}
/** Dónde se abre lo simulado, según el dominio; los que no tienen ficha propia se quedan en texto. */
const FICHA_DEL_DOMINIO: Record<string, TipoDeFicha> = { gastos: 'gasto', demanda: 'demanda', catalogo: 'ticket' }

function Resultados({ s, soloCambios, setSoloCambios }: { s: Simulacion; soloCambios: boolean; setSoloCambios: (v: boolean) => void }) {
  const { t } = useTextos()
  const c = s.resumen_de_cambios
  const [grupo, setGrupo] = useState<Grupo | null>(null)
  const items = s.items.filter(i => (grupo ? i.cambia && EN_GRUPO[grupo](i.antes, i.despues) : !soloCambios || i.cambia))
  const ver = (cambios: boolean) => { setGrupo(null); setSoloCambios(cambios) }
  const filtrar = (g: Grupo) => ({ accent: grupo === g, onClick: () => setGrupo(v => (v === g ? null : g)) })
  const ficha = FICHA_DEL_DOMINIO[s.dominio]
  return (
    <div aria-live="polite">
      <div className="pol-kpis">
        <KpiCard label={t('pol.evaluadas')} value={s.evaluadas} sub={s.evaluadas >= s.tope ? t('pol.tope_alcanzado', { n: s.tope }) : undefined} onClick={() => ver(false)} />
        <KpiCard label={t('pol.cambian')} value={s.cambian} accent={!grupo && soloCambios} onClick={() => ver(true)} />
        <KpiCard label={t('pol.mas_aprobacion')} value={c.mas_aprobacion} warning={c.mas_aprobacion > 0} {...filtrar('mas_aprobacion')} />
        <KpiCard label={t('pol.menos_aprobacion')} value={c.menos_aprobacion} {...filtrar('menos_aprobacion')} />
        <KpiCard label={t('pol.nuevos_bloqueos')} value={c.nuevos_bloqueos} danger={c.nuevos_bloqueos > 0} {...filtrar('nuevos_bloqueos')} />
        <KpiCard label={t('pol.auto_aprobadas')} value={c.auto_aprobadas} {...filtrar('auto_aprobadas')} />
      </div>
      <Checkbox chip label={t('pol.solo_cambios')} checked={soloCambios} onChange={ver} />
      {items.length === 0 ? <EmptyState title={s.evaluadas ? t('pol.nada_cambia') : t('pol.sin_historicos')} /> : (
        <div role="table" aria-label={t('pol.resultados_simulacion')} className="pol-mt">
          <div role="row" className="pol-diff pol-ayuda">
            <span role="columnheader">{t('pol.entidad')}</span><span role="columnheader">{t('pol.hoy')}</span><span role="columnheader">{t('pol.con_esta_politica')}</span>
          </div>
          {items.map(i => (
            <div key={i.entidad_id} role="row" className={`pol-diff${i.cambia ? ' pol-diff--cambia' : ''}`}>
              <span role="cell">{ficha ? <EnlaceAFicha tipo={ficha} id={i.entidad_id} nombre={i.resumen} /> : i.resumen} <span className="pol-ayuda">{i.fecha}</span>
                {i.explicacion && <Explicacion politicas={i.explicacion} />}</span>
              <span role="cell"><HuellaVisible h={i.antes} /></span>
              <span role="cell"><HuellaVisible h={i.despues} /></span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function HuellaVisible({ h }: { h: Huella }) {
  const { t } = useTextos()
  return (
    <span className="pol-fila">
      <StatusBadge kind={tonoDePolitica(h.decision)} caps={false}>{t(`pol.decision_${h.decision}`)}</StatusBadge>
      {(h.niveles + h.pasos) > 0 && <StatusBadge caps={false}>{t('pol.n_niveles', { n: h.niveles + h.pasos })}</StatusBadge>}
      {h.avisos > 0 && <StatusBadge caps={false}>{t('pol.n_avisos', { n: h.avisos })}</StatusBadge>}
      {h.requisitos.map(r => <StatusBadge key={r} caps={false}>{t(`pol.res_${r}`)}</StatusBadge>)}
      {h.etiquetas.map(e => <StatusBadge key={e} caps={false}>#{e}</StatusBadge>)}
    </span>
  )
}

/** Por qué: cada política que aplicó, sus reglas y la traza de cada condición. */
export function Explicacion({ politicas }: { politicas: ExplicacionDePolitica[] }) {
  const { t, pais } = useTextos()
  const aplicadas = politicas.filter(p => p.aplica && p.reglas.some(r => r.cumple !== false))
  if (!aplicadas.length) return null
  return (
    <details>
      <summary className="pol-ayuda">{t('pol.por_que')}</summary>
      {aplicadas.map(p => (
        <div key={p.politica_id}>
          <strong>{p.politica}</strong> <span className="pol-ayuda">v{p.version}</span>
          {p.reglas.filter(r => r.cumple !== false).map(r => (
            <ul key={r.regla_id} className="pol-traza" aria-label={r.regla}>
              <li><em>{r.regla}</em>{r.exceso?.exceso_pct !== undefined && ` · ${t('pol.exceso_pct', { pct: r.exceso.exceso_pct })}`}</li>
              {r.traza.map((x, k) => (
                <li key={k} data-cumple={String(x.cumple)}>
                  {x.etiqueta} {t(`pol.op_${x.operador}`)} {textoDeValor(x.esperado, pais)} → {textoDeValor(x.convertido ?? x.real, pais)}
                  {x.nota && ` (${x.nota})`}
                </li>
              ))}
            </ul>
          ))}
        </div>
      ))}
    </details>
  )
}
