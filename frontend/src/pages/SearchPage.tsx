/**
 * SearchPage v23 — Búsqueda unificada (NQL + Full-text)
 * Fusiona SearchPage (NQL avanzado) y FullTextSearchPage
 *
 * F4 del gestor documental (30-11-2026): con 3 letras o más, grupo «Documentos» con el índice de
 * conocimiento (`GET /conocimiento/buscar`, `documentos.ver`): documentos, artículos de la KB, páginas de la
 * wiki, lecciones y páginas del cuaderno, con su sitio y extracto; pulsar lleva a su `enlace`. Si falla o
 * no hay permiso, el grupo no sale y el resto sigue.
 */
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { extractErr } from '../utils/helpers'
import { useQuery, useMutation } from '@tanstack/react-query'
import { epicsApi, projectsApi, tasksApi, clientsApi, ticketsApi, contractsApi } from '../services/api'
import { conocimientoApi } from '../services/api/documentosGestor'
import { etiquetaFuente, sitioDeCita, type Traductor } from '../components/documentos/comun'
import { useAuth } from '../context/AuthContext'
import type { BusquedaNql } from '../services/api/tipos-proyectos'
import { Buscador, Button, EmptyState, DataTable, Pulsable, Select, Textarea, Cargando } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { FileText, Loader2, Search } from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useAppT } from '../i18n/AppLangContext'
import { STALE_VERY_SHORT_MS } from '../constants/timings'
import { SEARCH_RESULTS_PER_ENTITY } from '../constants/pagination'
import './SearchPage.css'

type EntityTypeId = 'project' | 'task' | 'client' | 'ticket' | 'contract' | 'invoice'

interface SearchEntityType {
  id: EntityTypeId
  label: string
  icon: string
  color: string
}

interface SearchItem {
  id: string | number
  name?: string
  title?: string
  code?: string
  number?: string
  status?: string
  client_name?: string
  project_name?: string
}

type GroupedResults = Partial<Record<EntityTypeId, SearchItem[]>>

/** Entidades y campos que acepta POST /epics/nql/search (epics_service._ENTIDADES_NQL). */
const NQL_ENTIDADES: Array<{ id: BusquedaNql['entity_type']; label: string; campos: string; ejemplo: string }> = [
  { id: 'task',    label: 'tareas',    campos: 'status, priority, project, title', ejemplo: 'priority = critical status = in_progress' },
  { id: 'project', label: 'proyectos', campos: 'status, name',                     ejemplo: 'status = active' },
  { id: 'epic',    label: 'epicas',    campos: 'status, priority, title',          ejemplo: 'status = open priority = high' },
]

const ENTITY_TYPES = [
  { id: 'project', label: 'proyectos',   icon: '⬡',  color: 'var(--accent)' },
  { id: 'task',    label: 'tareas',      icon: '▦',  color: 'var(--success)' },
  { id: 'client',  label: 'clientes',    icon: '🏢', color: 'var(--warning)' },
  { id: 'ticket',  label: 'tickets',     icon: '🎫', color: 'var(--purple)' },
  { id: 'contract',label: 'contratos',   icon: '📄', color: 'var(--warning)' },
  { id: 'invoice', label: 'facturas',    icon: '🧾', color: 'var(--accent)' },
] as const satisfies readonly SearchEntityType[]

/** Color de la entidad para las clases `.srch-*` (variable CSS). */
const colorVar = (color: string) => ({ '--srch-color': color }) as CSSProperties

// ── Full-text search ──────────────────────────────────────────────────────────
function FTSMode() {
  const t = useAppT()
  const [searchParams, setSearchParams] = useSearchParams()
  const q = searchParams.get('q') || ''
  const entity = (searchParams.get('entity') || 'all') as EntityTypeId | 'all'
  const setQ = (v: string) => setSearchParams(p => { const n = new URLSearchParams(p); v ? n.set('q', v) : n.delete('q'); return n }, { replace: true })
  const setEntity = (v: EntityTypeId | 'all') => setSearchParams(p => { const n = new URLSearchParams(p); v && v !== 'all' ? n.set('entity', v) : n.delete('entity'); return n }, { replace: true })
  const _toast = useToast()
  const nav = useNavigate()

  const { data: resultsRaw = {}, isFetching } = useQuery({
    queryKey: ['fts-unified', q, entity],
    queryFn: async () => {
      if (q.trim().length < 2) return {}
      const ents = entity === 'all' ? ENTITY_TYPES.map(e => e.id) : [entity]
      // Auditoría 2026-11: `/projects` no admite `limit`, y sin `page` el listado recorre todas
      // las páginas (`todasLasPaginas`): se pide una sola página de 8.
      const calls = await Promise.allSettled([
        ents.includes('project')  ? projectsApi.list({ search: q, page: 1, page_size: SEARCH_RESULTS_PER_ENTITY }).then(r => ({ type: 'project', items: r.data })) : null,
        ents.includes('task')     ? tasksApi.list({ search: q, page: 1, page_size: SEARCH_RESULTS_PER_ENTITY }).then(r => ({ type: 'task',    items: r.data })) : null,
        ents.includes('client')   ? clientsApi.list({ q, limit: SEARCH_RESULTS_PER_ENTITY }).then(r => ({ type: 'client',  items: r.data ?? [] })) : null,
        ents.includes('ticket')   ? ticketsApi.list({ search: q, page_size: SEARCH_RESULTS_PER_ENTITY }).then(r => ({ type: 'ticket',  items: r.data ?? [] })) : null,
        ents.includes('contract') ? contractsApi.list({ q, limit: SEARCH_RESULTS_PER_ENTITY }).then(r => ({ type: 'contract', items: r.data ?? [] })) : null,
      ].filter(Boolean))
      const grouped: GroupedResults = {}
      calls.forEach(c => {
        if (c.status === 'fulfilled' && c.value) {
          grouped[c.value.type as EntityTypeId] = c.value.items as SearchItem[]
        }
      })
      return grouped
    },
    enabled: q.trim().length >= 2,
    staleTime: STALE_VERY_SHORT_MS,
  })
  const results = resultsRaw as GroupedResults

  // Grupo «Documentos» (índice de conocimiento): aparte, para que su fallo no tape lo demás.
  const { puede } = useAuth()
  const qDocs = q.trim()
  const enDocumentos = useQuery({
    queryKey: ['fts-documentos', qDocs],
    queryFn: () => conocimientoApi.buscarEnTodo(qDocs, 10),
    enabled: entity === 'all' && qDocs.length >= 3 && puede('documentos.ver'),
    retry: false,
    staleTime: STALE_VERY_SHORT_MS,
  })
  const documentos = entity === 'all' && qDocs.length >= 3 && !enDocumentos.isError ? (enDocumentos.data?.items ?? []) : []

  const totalResults = Object.values(results).flat().length + documentos.length

  return (
    <div>
      {/* Barra de búsqueda */}
      <div className="ds-card ds-card--plano srch-panel--bar">
        <div className="srch-bar">
          <Buscador className="srch-bar__field" value={q} onChange={setQ} placeholder={t('search_page.placeholder')} aria-label={t('search_page.busqueda_rapida')} autoFocus
            iconoFinal={isFetching ? <Loader2 className="ui-girando" aria-hidden /> : undefined} />
        </div>
        {/* Filtros por tipo */}
        <div className="u-wrap-6" role="group" aria-label={t('search_page.filtrar_por_tipo')}>
          <Pulsable type="button" onClick={() => setEntity('all')} aria-pressed={entity === 'all'}
            className={`srch-chip srch-chip--all${entity === 'all' ? ' srch-chip--active' : ''}`}>
            {t('search_page.todo')}
          </Pulsable>
          {ENTITY_TYPES.map(e => (
            <Pulsable key={e.id} type="button" onClick={() => setEntity(e.id)} aria-pressed={entity === e.id}
              className={`srch-chip${entity === e.id ? ' srch-chip--active' : ''}`} style={colorVar(e.color)}>
              <span aria-hidden="true">{e.icon}</span> {t(`search_page.${e.label}`)}
            </Pulsable>
          ))}
        </div>
      </div>

      {/* Resultados */}
      {q.trim().length < 2 ? (
        <EmptyState icon="🔍" title={t('search_page.empieza_titulo')} description={t('search_page.empieza_desc')} />
      ) : isFetching || (totalResults === 0 && enDocumentos.isFetching) ? (
        <Cargando />
      ) : totalResults === 0 ? (
        <EmptyState icon="🔭" title={t('search_page.sin_resultados_para', { q })} description={t('search_page.sin_resultados_desc')} />
      ) : (
        <div>
          <div className="srch-count" role="status">
            {t('search_page.n_resultados_para', { n: totalResults, q })}
          </div>
          {ENTITY_TYPES.filter(e => (results[e.id]?.length ?? 0) > 0).map(etype => (
            <div key={etype.id} className="srch-group" style={colorVar(etype.color)}>
              <div className="srch-group__head">
                <span className="srch-group__icon" aria-hidden="true">{etype.icon}</span>
                <span className="srch-group__label">{t(`search_page.${etype.label}`)}</span>
                <span className="srch-group__badge">
                  {results[etype.id]!.length}
                </span>
              </div>
              {results[etype.id]!.map(item => (
                <Pulsable key={item.id} type="button" className="ds-card ds-card--compacto srch-item"
                  onClick={() => {
                    const paths: Record<EntityTypeId, string> = { project: '/projects', task: '/tasks', client: '/clients', ticket: '/service-desk', contract: '/contracts', invoice: '/invoices' }
                    nav(paths[etype.id])
                  }}>
                  <div className="srch-item__title">
                    {item.name || item.title || item.code || item.number || '—'}
                  </div>
                  <div className="u-text2-xs">
                    {item.code && item.code !== (item.name || item.title) && `${item.code} · `}
                    {item.status && `${item.status} · `}
                    {item.client_name || item.project_name || ''}
                  </div>
                </Pulsable>
              ))}
            </div>
          ))}
          {documentos.length > 0 && (
            <div className="srch-group" style={colorVar('var(--accent)')}>
              <div className="srch-group__head">
                <span className="srch-group__icon" aria-hidden="true"><FileText size={14} /></span>
                <span className="srch-group__label">{t('documentos.documentos')}</span>
                <span className="srch-group__badge">{documentos.length}</span>
              </div>
              {documentos.map(c => {
                const sitio = sitioDeCita(t as Traductor, c)
                return (
                  <Pulsable key={`${c.fuente}-${c.fuente_id}-${c.fragmento_id ?? c.n}`} type="button" className="ds-card ds-card--compacto srch-item"
                    disabled={!c.enlace?.startsWith('/')} onClick={() => { if (c.enlace?.startsWith('/')) nav(c.enlace) }}>
                    <div className="srch-item__title">{c.titulo || '—'}</div>
                    <div className="u-text2-xs">
                      {etiquetaFuente(t as Traductor, c.fuente)}{sitio ? ` · ${sitio}` : ''}
                    </div>
                    <div className="u-text2-xs">{c.extracto_retenido ? t('documentos.extracto_retenido') : (c.extracto || '')}</div>
                  </Pulsable>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── NQL / Advanced search ─────────────────────────────────────────────────────
function NQLMode() {
  const t = useAppT()
  const [query, setQuery] = useState('')
  const [entidad, setEntidad] = useState<BusquedaNql['entity_type']>('task')
  const [results, setResults] = useState<BusquedaNql | null>(null)
  const toast = useToast()
  const elegida = NQL_ENTIDADES.find(e => e.id === entidad) ?? NQL_ENTIDADES[0]
  const entidadResultados = results ? NQL_ENTIDADES.find(e => e.id === results.entity_type) : undefined

  // NQLIn exige `entity_type` (antes no se mandaba: 422 siempre).
  const { mutate: runSearch, isPending } = useMutation({
    mutationFn: (d: { entity_type: BusquedaNql['entity_type']; query: string }) => epicsApi.nqlSearch(d).then(r => r.data),
    onSuccess: (data) => setResults(data),
    onError: (e: unknown) => toast.error(extractErr(e, t('search_page.error_nql'))),
  })

  return (
    <div>
      <div className="ds-card ds-card--plano srch-panel--bar">
        <div className="srch-title">{t('search_page.consulta_nql')}</div>
        <div className="u-wrap-6 srch-nql-entity">
          <Select suelto placeholder={false} value={entidad} onChange={e => { setEntidad(e.target.value as BusquedaNql['entity_type']); setResults(null) }}
            aria-label={t('search_page.entidad')} className="srch-input srch-input--auto">
            {NQL_ENTIDADES.map(e => <option key={e.id} value={e.id}>{t(`search_page.${e.label}`)}</option>)}
          </Select>
          <span className="srch-hint">{t('search_page.campos', { campos: elegida.campos })}</span>
        </div>
        <Textarea value={query} onChange={e => setQuery(e.target.value)} placeholder={t('search_page.ejemplo_ph', { ejemplo: elegida.ejemplo })} aria-label={t('search_page.consulta_nql')} inputClassName="srch-input srch-input--nql" />
        <div className="srch-actions">
          <Button variant="secondary" onClick={() => setQuery(elegida.ejemplo)}>
            {t('search_page.ejemplo')}
          </Button>
          <Button onClick={() => runSearch({ entity_type: entidad, query })} loading={isPending} disabled={!query.trim()}>
            {t('search.ejecutar_busqueda')}
          </Button>
        </div>
      </div>

      {results && (
        <div className="ds-card ds-card--plano srch-panel--results">
          <div className="srch-title srch-title--results">
            {t('search_page.resultados')} <span className="srch-title__count">({results.count})</span>
          </div>
          <div className="srch-hint srch-hint--block">
            {t('search_page.entidad_valor', { entidad: entidadResultados ? t(`search_page.${entidadResultados.label}`) : results?.entity_type })}
          </div>
          {results.results.length > 0 ? (
            <DataTable
              columns={Object.keys(results.results[0]).slice(0, 6).map(k => ({
                key: k, label: k.replace(/_/g, ' ').toUpperCase(),
                sortable: true,
              }))}
              data={results.results}
              pageSize={20}
            />
          ) : (
            <EmptyState icon="📭" title={t('search.sin_resultados_nql')} description={t('search_page.nql_sin_registros')} />
          )}
        </div>
      )}
    </div>
  )
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function SearchPage() {
  const _t = useAppT()
  const [mode, setMode] = useState<'fts' | 'nql'>('fts')

  return (
    <PageShell>
      <PageHeader
        icon={<Search />}
        title={_t('search.title')}
        subtitle={_t('search.subtitle')}
        actions={
          <div className="srch-modes" role="group" aria-label={_t('search_page.modo')}>
            {([['fts', '🔍', 'search_page.modo_rapida'], ['nql', '⚡', 'search_page.modo_nql']] as const).map(([id, icono, clave]) => (
              <Pulsable key={id} type="button" onClick={() => setMode(id)} aria-pressed={mode === id}
                className={`srch-mode${mode === id ? ' srch-mode--active' : ''}`}>
                <span aria-hidden="true">{icono}</span> {_t(clave)}
              </Pulsable>
            ))}
          </div>
        }
      showListExport={false}
      />
      {mode === 'fts' ? <FTSMode /> : <NQLMode />}
    </PageShell>
  )
}
