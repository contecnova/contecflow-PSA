/**
 * Lecciones aprendidas — la base de la mejora continua (revisión 2026-11).
 *
 * Cuatro pestañas: las lecciones (buscar y filtrar), lo cerrado que aún no
 * tiene lección (capturarla desde sus hechos), las acciones de mejora abiertas
 * y unos pocos indicadores que dicen si la base sirve (cuántas recomendaciones
 * resultaron útiles o aplicadas).
 */
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { CSSProperties } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpenCheck, ClipboardList, Inbox, Lightbulb, Plus, Star, Target } from 'lucide-react'
import { leccionesApi } from '../services/api'
import type { Leccion } from '../services/api'
import { Buscador, Button, EmptyState, KpiCard, Page, Spinner, Tabs, Pulsable, Select, Checkbox, BarraDeProgreso, StatusBadge } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { fmtDate, fmtNumber, extractErr } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import FormularioDeLeccion from '../components/lecciones/FormularioDeLeccion'
import FichaDeLeccion, { ColorDeEstado } from '../components/lecciones/FichaDeLeccion'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import type { TipoDeFicha } from '../components/fichas/rutas'
import { STALE_5_MIN_MS } from '../constants/timings'
import './LeccionesPage.css'


/** Los orígenes que tienen pantalla propia: su código lleva a ella. */
const FICHA_DEL_ORIGEN: Record<string, TipoDeFicha> = { project: 'proyecto', ticket: 'ticket', pir: 'pir' }

export default function LeccionesPage() {
  const t = useAppT()
  const [tab, setTab] = useState('lecciones')
  const [estadoInicial, setEstadoInicial] = useState('')
  // `?leccion=<id>` abre esa lección (citas del índice de conocimiento, F4 del gestor documental).
  const [params] = useSearchParams()
  const leccionPedida = params.get('leccion')
  const [abierta, setAbierta] = useState<string | null>(leccionPedida)
  useEffect(() => { if (leccionPedida) setAbierta(leccionPedida) }, [leccionPedida])
  const [nueva, setNueva] = useState<{ tipo: string; id: string } | 'manual' | null>(null)
  const qc = useQueryClient()
  const ind = useQuery({ queryKey: ['lecciones', 'indicadores'], queryFn: leccionesApi.indicadores })
  return (
    <Page icon={<Lightbulb size={18} />} title={t('nav.lessons')} subtitle={t('lec.modulo_sub')}
      actions={<Button icon={<Plus />} onClick={() => setNueva('manual')}>{t('lec.nueva')}</Button>}>
      <Tabs active={tab} onChange={id => { setEstadoInicial(''); setTab(id) }} items={[
        { id: 'lecciones', label: t('lec.tab_lecciones'), icon: <BookOpenCheck size={14} /> },
        { id: 'pendientes', label: t('lec.tab_pendientes'), count: ind.data?.pendientes_de_capturar, icon: <Inbox size={14} /> },
        { id: 'acciones', label: t('lec.tab_acciones'), count: ind.data?.acciones_abiertas, icon: <ClipboardList size={14} /> },
        { id: 'indicadores', label: t('lec.tab_indicadores'), icon: <Target size={14} /> },
      ]} />
      <div className="lecc-box">
        {tab === 'lecciones' && <Lista onAbrir={setAbierta} estadoInicial={estadoInicial} />}
        {tab === 'pendientes' && <Pendientes onCapturar={(tipo, id) => setNueva({ tipo, id })} />}
        {tab === 'acciones' && <Acciones onAbrir={setAbierta} />}
        {tab === 'indicadores' && <Indicadores onAbrir={setAbierta} onIr={(pestana, estado = '') => { setEstadoInicial(estado); setTab(pestana) }} />}
      </div>
      {nueva && <FormularioDeLeccion origen={nueva === 'manual' ? null : nueva} onClose={() => setNueva(null)}
        onGuardada={(l: Leccion) => { setNueva(null); qc.invalidateQueries({ queryKey: ['lecciones'] }); setAbierta(l.id) }} />}
      {abierta && <FichaDeLeccion id={abierta} onClose={() => setAbierta(null)} />}
    </Page>
  )
}

function Lista({ onAbrir, estadoInicial }: { onAbrir: (id: string) => void; estadoInicial: string }) {
  const t = useAppT()
  const [f, setF] = useState({ q: '', estado: estadoInicial, tipo: '', categoria: '' })
  const cfg = useQuery({ queryKey: ['lecciones', 'config'], queryFn: leccionesApi.config, staleTime: STALE_5_MIN_MS })
  const q = useQuery({ queryKey: ['lecciones', 'lista', f], queryFn: () => leccionesApi.listar(Object.fromEntries(Object.entries(f).filter(([, v]) => v))) })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(v => ({ ...v, [k]: e.target.value }))
  return (
    <div>
      <div className="lecc-row">
        <Buscador aria-label={t('lec.buscar')} placeholder={t('lec.buscar')} value={f.q} onChange={v => setF(prev => ({ ...prev, q: v }))} inputClassName="lecciones-page-buscador" />
        <Select suelto placeholder={false} aria-label={t('lec.estado')} value={f.estado} onChange={set('estado')} className="lecciones-page-selector-filtro">
          <option value="">{t('lec.estado_activas')}</option>
          {['borrador', 'en_revision', 'validada', 'archivada'].map(e => <option key={e} value={e}>{t(`lec.estado_${e}`)}</option>)}
        </Select>
        <Select suelto placeholder={false} aria-label={t('lec.tipo')} value={f.tipo} onChange={set('tipo')} className="lecciones-page-selector-filtro">
          <option value="">{t('lec.todos_los_tipos')}</option>
          <option value="evitar">{t('lec.tipo_evitar')}</option><option value="repetir">{t('lec.tipo_repetir')}</option>
        </Select>
        <Select suelto placeholder={false} aria-label={t('lec.categoria')} value={f.categoria} onChange={set('categoria')} className="lecciones-page-selector-filtro">
          <option value="">{t('lec.todas_las_categorias')}</option>
          {(cfg.data?.categorias ?? []).map(c => <option key={c} value={c}>{t(`lec.cat_${c}`, c)}</option>)}
        </Select>
      </div>
      {q.isLoading ? <Spinner /> : q.isError ? <div role="alert" className="u-danger">{extractErr(q.error, GENERIC_ERROR_FALLBACK)}</div>
        : (q.data?.items ?? []).length === 0 ? <EmptyState svgIcon={<BookOpenCheck />} title={t('lec.vacio')} description={t('lec.vacio_texto')} />
        : (
          <div className="lecc-card">
            <div className="lecciones-page-cabecera-lista">
              <span>{t('lec.codigo')}</span><span>{t('lec.titulo')}</span><span>{t('lec.categoria')}</span><span>{t('lec.estado')}</span><span>{t('lec.le_sirvio')}</span>
            </div>
            {q.data!.items.map(l => (
              <Pulsable key={l.id} type="button" onClick={() => onAbrir(l.id)} className="lecciones-page-fila-leccion">
                <span className="lecc-label">{l.codigo}</span>
                <span className="u-min0">
                  <span className="lecc-titulo-leccion">{l.titulo}</span>
                  <span className="u-text3-xs">{t(`lec.tipo_${l.tipo}`)}{l.origen_ref ? ` · ${l.origen_ref}` : ''}</span>
                </span>
                <span className="u-text2">{t(`lec.cat_${l.categoria}`, l.categoria)}</span>
                <span className="u-600 lecciones-page-valor-coloreado" style={{ '--lecciones-page-color': ColorDeEstado(l.estado) } as CSSProperties}>{t(`lec.estado_${l.estado}`)}</span>
                <span className="lecc-contador-usos">{l.usos.util + l.usos.aplicada} / {l.usos.util + l.usos.aplicada + l.usos.no_aplica}</span>
              </Pulsable>
            ))}
          </div>
        )}
    </div>
  )
}

function Pendientes({ onCapturar }: { onCapturar: (tipo: string, id: string) => void }) {
  const t = useAppT()
  const q = useQuery({ queryKey: ['lecciones', 'pendientes'], queryFn: leccionesApi.pendientes })
  if (q.isLoading) return <Spinner />
  if (q.isError) return <div role="alert" className="u-danger">{extractErr(q.error, GENERIC_ERROR_FALLBACK)}</div>
  const items = q.data?.items ?? []
  if (!items.length) return <EmptyState svgIcon={<Inbox />} title={t('lec.sin_pendientes')} description={t('lec.sin_pendientes_texto')} />
  return (
    <div className="lecc-card">
      <div className="lecc-aviso-pendientes">{t('lec.pendientes_texto')}</div>
      {items.map(p => (
        <div key={`${p.origen_tipo}-${p.origen_id}`} className="lecc-fila-origen">
          <StatusBadge outline caps={false}>{t(`lec.origen_${p.origen_tipo}`)}</StatusBadge>
          <span className="lecc-label">{FICHA_DEL_ORIGEN[p.origen_tipo] ? <EnlaceAFicha tipo={FICHA_DEL_ORIGEN[p.origen_tipo]} id={p.origen_id} codigo={p.ref} /> : p.ref}</span>
          <span className="lecc-titulo-pendiente">{p.titulo}</span>
          <span className="u-text3-xs">{p.cerrado ? fmtDate(p.cerrado) : '—'}</span>
          <Button size="sm" onClick={() => onCapturar(p.origen_tipo, p.origen_id)}>{t('lec.capturar')}</Button>
        </div>
      ))}
    </div>
  )
}

function Acciones({ onAbrir }: { onAbrir: (id: string) => void }) {
  const t = useAppT()
  const [mias, setMias] = useState(false)
  const q = useQuery({ queryKey: ['lecciones', 'acciones', mias], queryFn: () => leccionesApi.acciones({ solo_mias: mias }) })
  return (
    <div>
      <label className="lecc-etiqueta-casilla">
        <Checkbox aria-label={t('lec.solo_mias')} checked={mias} onChange={(_, e) => setMias(e.target.checked)} />{t('lec.solo_mias')}
      </label>
      {q.isLoading ? <Spinner /> : (q.data?.items ?? []).length === 0
        ? <EmptyState svgIcon={<ClipboardList />} title={t('lec.sin_acciones_abiertas')} description="" />
        : (
          <div className="lecc-card">
            {q.data!.items.map(a => (
              <Pulsable key={a.id} type="button" onClick={() => onAbrir(a.leccion_id)} className="lecc-btn">
                <span className="lecc-label">{a.leccion_codigo}</span>
                <span className="u-flex1">{a.descripcion}</span>
                <span className="u-text2-xs">{a.responsable_nombre ?? t('lec.sin_responsable')}</span>
                <span className="u-text2-xs">{t(`lec.accion_${a.estado}`)}</span>
                <span className={`lecc-plazo ${a.vencida ? 'lecciones-page-texto-peligro' : 'lecciones-page-texto-apagado'}`}>{a.fecha_limite ? fmtDate(a.fecha_limite) : '—'}</span>
              </Pulsable>
            ))}
          </div>
        )}
    </div>
  )
}

function Indicadores({ onAbrir, onIr }: { onAbrir: (id: string) => void; onIr: (pestana: string, estado?: string) => void }) {
  const t = useAppT()
  const q = useQuery({ queryKey: ['lecciones', 'indicadores'], queryFn: leccionesApi.indicadores })
  if (q.isLoading) return <Spinner />
  const d = q.data
  if (!d) return null
  return (
    <div className="u-stack-16">
      <div className="ds-grid-stats">
        <KpiCard label={t('lec.kpi_validadas')} value={d.por_estado.validada ?? 0} sub={t('lec.kpi_en_revision', { n: d.por_estado.en_revision ?? 0 })} onClick={() => onIr('lecciones', 'validada')} />
        <KpiCard label={t('lec.kpi_efectividad')} value={d.efectividad_pct == null ? '—' : `${fmtNumber(d.efectividad_pct, 0)} %`} sub={t('lec.kpi_valoraciones', { n: d.valoraciones_total })} />
        <KpiCard label={t('lec.kpi_pendientes')} value={d.pendientes_de_capturar} warning={d.pendientes_de_capturar > 0} onClick={() => onIr('pendientes')} />
        <KpiCard label={t('lec.kpi_acciones')} value={d.acciones_abiertas} sub={t('lec.kpi_vencidas', { n: d.acciones_vencidas })} danger={d.acciones_vencidas > 0} onClick={() => onIr('acciones')} />
      </div>
      <div className="lecc-rejilla-secciones">
        <section className="lecc-seccion-borde">
          <h3 className="lecc-title">{t('lec.por_categoria')}</h3>
          {Object.entries(d.por_categoria).map(([c, n]) => {
            const max = Math.max(...Object.values(d.por_categoria), 1)
            return (
              <div key={c} className="lecc-fila-categoria">
                <span className="u-text2">{t(`lec.cat_${c}`, c)}</span>
                <BarraDeProgreso alto="grueso" valor={n} max={max} etiqueta={t(`lec.cat_${c}`, c)} />
                <span className="lecc-numero-derecha">{n}</span>
              </div>
            )
          })}
        </section>
        <section className="lecc-seccion-borde">
          <h3 className="lecc-title">{t('lec.mas_utiles')}</h3>
          {d.mas_utiles.length === 0 ? <EmptyState icon={<Star />} title={t('lec.sin_valoraciones')} />
            : d.mas_utiles.map(l => (
              <Pulsable key={l.id} type="button" onClick={() => onAbrir(l.id)} className="lecc-boton-leccion">
                <span className="lecc-label">{l.codigo}</span><span className="u-flex1">{l.titulo}</span><span className="u-mono">{l.valoraciones_utiles}</span>
              </Pulsable>
            ))}
        </section>
      </div>
    </div>
  )
}
