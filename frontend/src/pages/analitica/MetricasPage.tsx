/**
 * «Métricas» (`/metricas`; F3 del motor analítico, 29-11-2026; docs/MOTOR_ANALITICO.md §4 y §12).
 *
 * Catálogo de métricas de la empresa: lista con estado, tipo, versión (huella) y categoría; ficha con la
 * definición y la consulta gobernada (dimensiones, filtros y periodo con `SelectorDePeriodo`); crear y
 * editar (`analitica.catalogo`), ensayar, certificar y retirar (`analitica.certificar`; D9: nunca quien la
 * creó). Quien solo tiene `analitica.metricas` ve y consulta las certificadas. Pestaña «Auditoría» con las
 * preguntas y consultas de la empresa (`analitica.auditar`). `?metrica=` abre una ficha; `?tab=` la pestaña.
 */
import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { BookOpen, Gauge, History, ListChecks, MessagesSquare, Plus } from 'lucide-react'
import PageShell from '../../components/layout/PageShell'
import PageHeader from '../../components/layout/PageHeader'
import { Button, DatosDeFicha, Modal, Select, SelectorDeContexto, StatusBadge, Tabla, Tabs } from '../../components/ui'
import Pagination from '../../components/ui/Pagination'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { fmtDateTime } from '../../utils/helpers'
import { humanizar } from '../../lib/legible'
import { CLAVES_ANALITICA, analiticaApi } from '../../services/api/analitica'
import type { Metrica, PreguntaAuditada } from '../../services/api/analitica'
import { EstadoDeMetrica, TONO_ESTADO_PREGUNTA, useTextoDelMotor } from '../../components/analitica/comun'
import FichaDeMetrica from '../../components/analitica/FichaDeMetrica'
import EditorDeMetrica from '../../components/analitica/EditorDeMetrica'
import ReciboAnalitico from '../../components/analitica/ReciboAnalitico'
import { etiquetaCategoriaMetrica } from '../../i18n/catalogoMetricas'

type Pestana = 'catalogo' | 'auditoria'
const TAMANO_DE_PAGINA = 50

export default function MetricasPage(): JSX.Element {
  const t = useAppT()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { puede } = useAuth()
  const catalogo = puede('analitica.catalogo')
  const auditar = puede('analitica.auditar')
  const [params, setParams] = useSearchParams()
  const pedida = params.get('tab') as Pestana | null
  const tab: Pestana = pedida === 'auditoria' && auditar ? 'auditoria' : 'catalogo'
  const abierta = params.get('metrica')
  const [estado, setEstado] = useState('')
  const [categoria, setCategoria] = useState('')
  const [nueva, setNueva] = useState(false)
  const poner = (clave: string, valor: string | null) => {
    const sig = new URLSearchParams(params)
    if (valor) sig.set(clave, valor)
    else sig.delete(clave)
    setParams(sig, { replace: true })
  }
  const { data: metricas = [], isLoading } = useQuery({
    queryKey: CLAVES_ANALITICA.metricas(estado, categoria), queryFn: () => analiticaApi.metricas(estado, categoria),
  })
  const { data: todas = [] } = useQuery({ queryKey: CLAVES_ANALITICA.metricas(), queryFn: () => analiticaApi.metricas() })
  const categorias = useMemo(() => [...new Set(todas.map(m => m.categoria).filter(Boolean) as string[])].sort(), [todas])

  return (
    <PageShell>
      <PageHeader
        icon={<Gauge />}
        title={t('nav.metricas')}
        subtitle={t('analitica.metricas_subtitulo')}
        showListExport={tab === 'catalogo'}
        actions={(
          <>
            {puede('analitica.preguntar') && (
              <Button variant="secondary" icon={<MessagesSquare />} onClick={() => navigate('/preguntar')}>{t('nav.preguntar')}</Button>
            )}
            {catalogo && (
              <Button variant="secondary" icon={<BookOpen />} onClick={() => navigate('/metricas/catalogo')}>{t('nav.metricas_catalogo')}</Button>
            )}
            {catalogo && <Button icon={<Plus />} onClick={() => setNueva(true)}>{t('analitica.metrica_nueva')}</Button>}
          </>
        )}
      />
      <div className="u-stack-12">
        {auditar && (
          <Tabs ariaLabel={t('nav.metricas')} active={tab} onChange={id => poner('tab', id === 'catalogo' ? null : id)}
            items={[{ id: 'catalogo', label: t('analitica.tab_catalogo'), icon: <ListChecks size={14} /> },
              { id: 'auditoria', label: t('analitica.tab_auditoria'), icon: <History size={14} /> }]} />
        )}
        {tab === 'catalogo' && (
          <>
            <SelectorDeContexto>
              {catalogo && (
                <Select label={t('analitica.estado')} value={estado} onChange={e => setEstado(e.target.value)}
                  options={[{ value: '', label: t('analitica.todos_los_estados') },
                    ...(['borrador', 'certificada', 'retirada'] as const).map(s => ({ value: s, label: t(`analitica.estado_${s}`) }))]} />
              )}
              <Select label={t('analitica.categoria')} value={categoria} onChange={e => setCategoria(e.target.value)}
                options={[{ value: '', label: t('analitica.todas_las_categorias') }, ...categorias.map(c => ({ value: c, label: etiquetaCategoriaMetrica(t, c) }))]} />
            </SelectorDeContexto>
            <Tabla<Metrica> etiqueta={t('analitica.tabla_metricas')} filas={metricas} cargando={isLoading} ordenable
              onFila={m => poner('metrica', m.clave)} filaActiva={abierta}
              claveDeFila={m => m.clave}
              vacio={{ icono: <Gauge />, titulo: t('analitica.sin_metricas'),
                descripcion: catalogo ? t('analitica.sin_metricas_desc_catalogo') : t('analitica.sin_metricas_desc') }}
              columnas={[
                { key: 'etiqueta', label: t('analitica.metrica'), cabeceraDeFila: true, render: (_v, m) => (
                  <span className="u-stack-6"><span>{m.etiqueta || m.clave}</span><span className="u-text3-mono-xs">{m.clave}</span></span>) },
                { key: 'categoria', label: t('analitica.categoria'), render: (_v, m) => (m.categoria ? etiquetaCategoriaMetrica(t, m.categoria) : '—') },
                { key: 'tipo', label: t('analitica.tipo'), render: (_v, m) => t(`analitica.tipo_${m.tipo}`) },
                { key: 'entidad_base', label: t('analitica.entidad_base'), render: (_v, m) => m.entidad_base || '—' },
                { key: 'estado', label: t('analitica.estado'), render: (_v, m) => <EstadoDeMetrica estado={m.estado} /> },
                { key: 'version', label: t('analitica.version'), render: (_v, m) => <span className="u-mono">{m.version || '—'}</span> },
              ]} />
          </>
        )}
        {tab === 'auditoria' && <AuditoriaDePreguntas />}
      </div>
      {abierta && <FichaDeMetrica clave={abierta} onClose={() => poner('metrica', null)} />}
      {nueva && (
        <EditorDeMetrica onClose={() => setNueva(false)}
          onGuardada={m => { setNueva(false); qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.todo }); poner('metrica', m.clave) }} />
      )}
    </PageShell>
  )
}

/** Preguntas y consultas de la empresa con su motor, estado y recibo (`analitica.auditar`). */
function AuditoriaDePreguntas() {
  const t = useAppT()
  const textoDelMotor = useTextoDelMotor()
  const [estado, setEstado] = useState('')
  const [page, setPage] = useState(1)
  const [recibo, setRecibo] = useState<string | null>(null)
  const [sinRecibo, setSinRecibo] = useState<PreguntaAuditada | null>(null)
  const { data: catalogo = [] } = useQuery({ queryKey: CLAVES_ANALITICA.metricas(), queryFn: () => analiticaApi.metricas() })
  const nombreDeMetrica = (clave?: string | null) => (clave ? catalogo.find(m => m.clave === clave)?.etiqueta || humanizar(clave) : '—')
  const filtro = { estado: estado || undefined, page, page_size: TAMANO_DE_PAGINA }
  const { data, isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.auditoria(filtro), queryFn: () => analiticaApi.auditoria(filtro) })
  const total = data?.total ?? 0
  return (
    <div className="u-stack-12">
      <SelectorDeContexto>
        <Select label={t('analitica.estado')} value={estado} onChange={e => { setEstado(e.target.value); setPage(1) }}
          options={[{ value: '', label: t('analitica.todos_los_estados') },
            ...(['ok', 'vacio', 'aclarar', 'error', 'rechazada'] as const).map(s => ({ value: s, label: t(`analitica.estado_pregunta_${s}`) }))]} />
      </SelectorDeContexto>
      <Tabla<PreguntaAuditada> etiqueta={t('analitica.tab_auditoria')} filas={data?.items ?? []} cargando={isLoading}
        vacio={{ icono: <History />, titulo: t('analitica.sin_auditoria') }}
        onFila={p => (p.recibo_id ? setRecibo(p.recibo_id) : setSinRecibo(p))}
        columnas={[
          { key: 'created_at', label: t('analitica.fecha'), render: (_v, p) => fmtDateTime(p.created_at) },
          { key: 'pregunta', label: t('analitica.pregunta'), cabeceraDeFila: true },
          { key: 'canal', label: t('analitica.canal'), render: (_v, p) => t(`analitica.canal_${p.canal}`, p.canal) },
          { key: 'metrica', label: t('analitica.metrica'), render: (_v, p) => nombreDeMetrica(p.metrica) },
          { key: 'motor', label: t('analitica.como_motor'), render: (_v, p) => (p.motor ? textoDelMotor({ motor: p.motor, motivo: p.motivo_motor ?? '',
            frescura: p.frescura, en_directo: p.motor !== 'duckdb' }).motor : '—') },
          { key: 'estado', label: t('analitica.estado'), render: (_v, p) => (
            <StatusBadge kind={TONO_ESTADO_PREGUNTA[p.estado] ?? 'neutral'} caps={false} title={p.motivo_rechazo ?? undefined}>
              {t(`analitica.estado_pregunta_${p.estado}`, p.estado)}
            </StatusBadge>) },
          { key: 'filas', label: t('analitica.filas'), alinear: 'derecha', render: (_v, p) => p.filas ?? '—' },
          { key: 'ms', label: t('analitica.como_tiempo'), alinear: 'derecha', render: (_v, p) => (p.ms == null ? '—' : t('analitica.ms', { n: p.ms })) },
        ]} />
      <Pagination page={page} totalPages={Math.max(1, Math.ceil(total / TAMANO_DE_PAGINA))} onChange={setPage} total={total} pageSize={TAMANO_DE_PAGINA} />
      {sinRecibo && (
        <Modal open title={sinRecibo.pregunta} onClose={() => setSinRecibo(null)}>
          <DatosDeFicha datos={[
            { clave: 'fecha', etiqueta: t('analitica.fecha'), valor: fmtDateTime(sinRecibo.created_at) },
            { clave: 'canal', etiqueta: t('analitica.canal'), valor: t(`analitica.canal_${sinRecibo.canal}`, sinRecibo.canal) },
            { clave: 'metrica', etiqueta: t('analitica.metrica'), valor: nombreDeMetrica(sinRecibo.metrica) },
            { clave: 'estado', etiqueta: t('analitica.estado'), valor: t(`analitica.estado_pregunta_${sinRecibo.estado}`, sinRecibo.estado) },
            { clave: 'motivo', etiqueta: t('analitica.motivo_sin_recibo'), valor: <span className="u-prewrap">{sinRecibo.motivo_rechazo || t('analitica.pregunta_sin_recibo')}</span> },
          ]} />
        </Modal>
      )}
      {recibo && <ReciboAnalitico id={recibo} onClose={() => setRecibo(null)} />}
    </div>
  )
}
