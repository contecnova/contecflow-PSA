/*
 * RisksPage — registro y matriz de riesgos.
 *
 * 16-11-2026: pasada de diseño. Título como el menú ("Riesgos"); selector de
 * proyecto fuera de la cabecera, en la barra de filtros; "Nuevo riesgo" con
 * icono lucide (deshabilitado con explicación si no hay proyecto); KPIs con
 * KpiCard (antes cifra monoespaciada propia); pestañas del tamaño estándar
 * con icono (antes pequeñas y con emojis); emojis de niveles, editar,
 * borrar, mitigación, proyecto y responsable cambiados por iconos lucide;
 * campos con .ds-input.
 */
import { useState } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { projectsApi, risksApi } from '../services/api'
import type { RiesgosDelProyecto } from '../services/api/tipos'
import type { RiesgoSerializado } from '../services/api/tipos-proyectos'
import { Aviso, Button, KpiCard, Pulsable, Spinner, EmptyState, useSort, ViewToggle, Tabs, Select, IconButton, TablaSimple, SelectorDeContexto } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertOctagon, AlertTriangle, CircleDot, Folder, Grid3x3, List, Pencil, Plus, ShieldCheck, Trash2, User } from 'lucide-react'
import { extractErr } from '../utils/helpers'
import { useAppT } from '../i18n/AppLangContext'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import { useAuth } from '../context/AuthContext'
import { useFichaEnUrl } from '../hooks/useFichaEnUrl'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import FormularioDeRiesgo from '../components/riesgos/FormularioDeRiesgo'
import FichaDeRiesgo from '../components/riesgos/FichaDeRiesgo'
import { IMPACT_OPTIONS, nivel, PROB_OPTIONS, type RiskItem } from '../components/riesgos/comun'
import './RisksPage.css'

type ProjectItem = { id: string | number; code?: string; name: string }

type RiskSummary = Partial<RiesgosDelProyecto['summary']>
type RisksResponse = { risks: RiskItem[]; summary: RiskSummary }

type Celda = { probability: string; impact: string }
type SortKey = 'risk_level' | 'title' | 'status' | 'project_name'

function RiskMatrix({ risks, onCelda }: { risks: RiskItem[]; onCelda: (celda: Celda) => void }) {
  const t = useAppT()

  // 15-12-2026: el color de la celda sale de la escala del servidor, la misma que da el nivel a cada riesgo (antes
  // había otra fórmula aquí y la matriz y la lista podían contradecirse). No cambia en la sesión.
  const { data: escala } = useQuery({
    queryKey: ['risk-scale'], queryFn: () => risksApi.scale().then(r => r.data), staleTime: Infinity,
  })
  const claseDeCelda = (p: string, i: string) => escala ? ` rsk-lvl--${nivel(escala[p]?.[i])}` : ''

  const cellRisks = (p: string, i: string) => risks.filter((r) => r.probability === p && r.impact === i)

  return (
    <div className="u-scroll-x">
      <TablaSimple claseTabla="rsk-matrix">
        <thead>
          <tr>
            <th scope="col" className="rsk-matrix__axis">{t('risks.matrix.axis')}</th>
            {PROB_OPTIONS.map(p => <th key={p} scope="col">{t(`risks.options.prob_${p}_short`)}</th>)}
          </tr>
        </thead>
        <tbody>
          {[...IMPACT_OPTIONS].reverse().map(imp => (
            <tr key={imp}>
              <th scope="row" className="rsk-matrix__row">{t(`risks.options.impact_${imp}_short`)}</th>
              {PROB_OPTIONS.map(prob => {
                const cr = cellRisks(prob, imp)
                return (
                  <td key={prob}>
                    {cr.length === 0 ? <div className={`rsk-cell${claseDeCelda(prob, imp)}`} /> : (
                      <Pulsable className={`rsk-cell${claseDeCelda(prob, imp)}`} onClick={() => onCelda({ probability: prob, impact: imp })}
                        title={cr.map(r => `${r.code} ${r.title}`).join('\n')}
                        aria-label={t('risks_page.ver_celda', { n: cr.length, prob: t(`risks.options.prob_${prob}`), impacto: t(`risks.options.impact_${imp}`) })}>
                        <span className="rsk-cell__count">{cr.length}</span>
                        <span className="rsk-cell__codes">{cr[0].code}{cr.length > 1 ? ` +${cr.length - 1}` : ''}</span>
                      </Pulsable>
                    )}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </TablaSimple>
    </div>
  )
}

export default function RisksPage() {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const toast = useToast()
  const [selectedProject, setSelectedProject] = useState('')
  const [crear, abrirAlta, cerrarAlta] = useFichaEnUrl('create')   // `/risks?create=1` (menú «Crear»)
  const [editing, setEditing] = useState<RiskItem | null>(null)
  const [tab, setTab] = useState<'register' | 'matrix'>('register')
  const [riskLevelFilter, setRiskLevelFilter] = useState('')
  const [riskSortBy, setRiskSortBy] = useState<SortKey>('risk_level')
  const [view, setView] = useState<'list' | 'cards'>('list')
  const [soloAbiertos, setSoloAbiertos] = useState(false)
  const [celda, setCelda] = useState<Celda | null>(null)
  const [idDeFicha, abrirFicha, cerrarFicha] = useFichaEnUrl()
  const dirige = useAuth().puede('proyectos.dirigir')
  const qc = useQueryClient()
  const limpiarFiltros = () => { setRiskLevelFilter(''); setSoloAbiertos(false); setCelda(null) }
  const verNivel = (n: string) => { limpiarFiltros(); setRiskLevelFilter(n); setTab('register') }

  // Cualquier proyecto vivo, no sólo los activos: un riesgo se anota también en
  // planificación o en pausa (revisión 2026-11).
  const { data: projects = [] } = useQuery<ProjectItem[]>({ queryKey: ['projects', 'vivos'], queryFn: () => projectsApi.list().then(r => ((r.data ?? []) as ProjectItem[]).filter(p => !['completed', 'closed', 'cancelled', 'archived'].includes(String((p as { status?: string }).status ?? '')))) })

  const { data: risksData, isLoading } = useQuery<RisksResponse>({
    queryKey: ['risks', selectedProject],
    queryFn: () => selectedProject
      ? risksApi.list<RiesgoSerializado>(selectedProject, {}).then(r => r.data)
      : risksApi.portfolioAll().then(r => ({ risks: r.data, summary: { total: r.data.length } })),
  })

  const { mutate: deleteRisk } = useMutation({
    mutationFn: ({ projectId, riskId }: { projectId: string | number; riskId: string | number }) => risksApi.delete(projectId, riskId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['risks'] }),
    onError: e => toast.error(extractErr(e, t('risks_page.error_generico'))),
  })

  const risks: RiskItem[] = risksData?.risks || []
  const summary: RiskSummary = risksData?.summary || {}
  const abierto = (r: RiskItem) => !['closed', 'materialized'].includes(r.status)
  const filteredRisks: RiskItem[] = risks.filter(r => (!riskLevelFilter || r.risk_level === riskLevelFilter)
    && (!soloAbiertos || abierto(r)) && (!celda || (r.probability === celda.probability && r.impact === celda.impact)))
  const { sortedData: sortedRisks } = useSort(filteredRisks, riskSortBy)

  const confirmarBorrado = (r: RiskItem) => openConfirmGlobal({
    message: t('risks.delete_confirm'),
    onConfirm: () => deleteRisk({ projectId: r.project_id, riskId: r.id }),
    danger: true,
  })

  const botones = (r: RiskItem) => dirige && (
    <>
      <IconButton variante="caja" type="button" onClick={() => setEditing(r)}
        ariaLabel={t('risks_page.editar_riesgo', { titulo: r.title })} title={t('risks_page.editar')}>
        <Pencil aria-hidden />
      </IconButton>
      <IconButton variante="caja" tono="peligro" type="button" onClick={() => confirmarBorrado(r)}
        ariaLabel={t('risks_page.eliminar_riesgo', { titulo: r.title })} title={t('risks_page.eliminar')}>
        <Trash2 aria-hidden />
      </IconButton>
    </>
  )

  const total = summary.total || risks.length
  const abiertos = summary.open || risks.filter(abierto).length
  const criticos = summary.critical_count || risks.filter(r => r.risk_level === 'critical').length
  const altos = summary.high_count || risks.filter(r => r.risk_level === 'high').length

  return (
    <PageShell>
      <PageHeader
        icon={<AlertTriangle />}
        title={t('risks.title')}
        subtitle={t('risks.subtitle')}
        actions={dirige && selectedProject ? <Button icon={<Plus />} onClick={() => abrirAlta('1')}>{t('risks.new_risk')}</Button> : undefined}
      />
      {crear && dirige && !selectedProject && <Aviso tono="info">{t('risks_page.elige_proyecto_para_crear')}</Aviso>}

      {/* Proyecto: filtro de toda la pantalla, bajo la cabecera */}
      <SelectorDeContexto>
        <Select label={t('uikit.etiqueta_proyecto')} placeholder={false} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
          <option value="">{t('risks.all_projects')}</option>
          {projects.map(p => <option key={p.id} value={String(p.id)}>{p.code} — {p.name}</option>)}
        </Select>
      </SelectorDeContexto>

      {dirige && !selectedProject && <p className="u-text2-sm">{t('risks_page.elige_proyecto_crear')}</p>}

      {/* Summary */}
      <div className="ds-grid-stats rsk-summary">
        <KpiCard icon={<ShieldCheck />} label={t('risks.summary.total')} value={total} onClick={() => verNivel('')} />
        <KpiCard icon={<CircleDot />} label={t('risks.summary.open')} value={abiertos} warning={abiertos > 0} onClick={() => { verNivel(''); setSoloAbiertos(true) }} />
        <KpiCard icon={<AlertOctagon />} label={t('risks.summary.critical')} value={criticos} danger={criticos > 0} onClick={() => verNivel('critical')} />
        <KpiCard icon={<AlertTriangle />} label={t('risks.summary.high')} value={altos} warning={altos > 0} onClick={() => verNivel('high')} />
      </div>

      <Tabs
        items={[
          { id: 'register', label: t('risks.tabs.register'), icon: <List size={14} /> },
          { id: 'matrix',   label: t('risks.tabs.matrix'), icon: <Grid3x3 size={14} /> },
        ]}
        active={tab}
        onChange={(id: string) => setTab(id as 'register' | 'matrix')}
        ariaLabel={t('risks.title')}
        className="rsk-tabs"
      />

      {isLoading ? <Spinner /> : risks.length === 0 ? (
        <EmptyState icon={<ShieldCheck />} title={t('risks.empty.title')} description={selectedProject ? t('risks.empty.no_risks_project') : t('risks.empty.no_risks_portfolio')}
          action={dirige && selectedProject ? <Button icon={<Plus />} onClick={() => abrirAlta('1')}>{t('risks.new_risk')}</Button> : undefined} />
      ) : tab === 'matrix' ? (
        <div className="ds-card">
          <h3 className="rsk-matrix-title">{t('risks.matrix.title')}</h3>
          <RiskMatrix risks={risks} onCelda={c => { limpiarFiltros(); setCelda(c); setTab('register') }} />
        </div>
      ) : (
        <div>
          <div className="rsk-filters">
            <Select suelto placeholder={false} value={riskLevelFilter} onChange={e => setRiskLevelFilter(e.target.value)}
              aria-label={t('risks_page.filtrar_nivel')}
              className="rsk-input--auto">
              <option value="">{t('risks.filters.all_levels')}</option>
              <option value="critical">{t('risks.options.level_critical')}</option>
              <option value="high">{t('risks.options.level_high')}</option>
              <option value="medium">{t('risks.options.level_medium')}</option>
              <option value="low">{t('risks.options.level_low')}</option>
            </Select>
            <Select suelto placeholder={false} value={riskSortBy} onChange={e => setRiskSortBy(e.target.value as SortKey)}
              aria-label={t('risks_page.ordenar')} className="rsk-input--auto">
              <option value="risk_level">{t('risks.sort.level')}</option>
              <option value="title">{t('risks.sort.title')}</option>
              <option value="status">{t('risks.sort.status')}</option>
              <option value="project_name">{t('risks.sort.project')}</option>
            </Select>
            <div className="rsk-filters__end">
              <ViewToggle view={view} onChange={(v: string) => setView(v as 'list' | 'cards')} />
            </div>
          </div>
          {(soloAbiertos || celda) && (
            <Aviso tono="info" accion={<Button variant="secondary" onClick={limpiarFiltros}>{t('risks_page.quitar_filtro')}</Button>}>
              {celda
                ? t('risks_page.filtro_celda', { prob: t(`risks.options.prob_${celda.probability}`), impacto: t(`risks.options.impact_${celda.impact}`) })
                : t('risks_page.filtro_abiertos')}
            </Aviso>
          )}
          {sortedRisks.length === 0 ? <EmptyState compacto icon={<ShieldCheck />} title={t('risks_page.sin_coincidencias')} /> : view === 'list' ? (
          <div className="u-stack-10">
          {sortedRisks.map((r: RiskItem) => {
            const lvl = nivel(r.risk_level)
            return (
              <div key={r.id} className={`ds-card rsk-item rsk-lvl--${lvl}`}>
                <div className="rsk-item__row">
                  <div className="rsk-dot" aria-hidden="true" />
                  <div className="u-flex1">
                    <div className="rsk-item__head">
                      <div>
                        <Pulsable className="u-md-700 ficha-enlace" onClick={() => abrirFicha(r.id)}>{r.title}</Pulsable>
                        <span className="rsk-meta rsk-meta--mono">{r.code}</span>
                        {r.project_name && <span className="rsk-meta">· <EnlaceAFicha tipo="proyecto" id={r.project_id} codigo={r.project_code} nombre={r.project_name} /></span>}
                      </div>
                      <div className="u-row-center-6">
                        <span className="rsk-badge">{t(`risks.options.level_${lvl}`)}</span>
                        <span className="u-text2-xs">{r.status_label}</span>
                        {botones(r)}
                      </div>
                    </div>
                    <div className="rsk-facts">
                      <span>{t('risks_page.prob')} <span className="u-text1">{r.probability_label}</span></span>
                      <span>{t('risks_page.impacto')} <span className="u-text1">{r.impact_label}</span></span>
                      {r.category_label && <span>{t('risks_page.tipo')} <span className="u-text1">{r.category_label}</span></span>}
                      {r.owner_name && <span>{t('risks_page.responsable')} <EnlaceAFicha tipo="persona" id={r.owner_id} nombre={r.owner_name} /></span>}
                      {r.cost_impact_max && <span>{t('risks_page.impacto')} <span className="u-warning">{t('risks_page.hasta', { importe: fmtMoneda(Number(r.cost_impact_max), { decimales: 0 }) })}</span></span>}
                      {r.schedule_impact_days && <span>{t('risks_page.plazo')} <span className="u-warning">{t('risks_page.dias_mas', { n: r.schedule_impact_days })}</span></span>}
                    </div>
                    {r.mitigation_plan && (
                      <div className="rsk-mitigation">
                        <ShieldCheck size={14} aria-hidden /> <span className="u-text1">{r.mitigation_plan}</span>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
          </div>
          ) : (
          <div className="rsk-grid">
            {sortedRisks.map((r: RiskItem) => {
              const lvl = nivel(r.risk_level)
              return (
                <div key={r.id} className={`ds-card ds-card--compacto rsk-card rsk-lvl--${lvl}`}>
                  <div className="rsk-card__head">
                    <div className="u-row-center-8">
                      <div className="rsk-dot" aria-hidden="true" />
                      <span className="rsk-badge">{t(`risks.options.level_${lvl}`)}</span>
                    </div>
                    <div className="rsk-card__actions">{botones(r)}</div>
                  </div>
                  <Pulsable className="rsk-card__title ficha-enlace" onClick={() => abrirFicha(r.id)}>{r.title}</Pulsable>
                  {r.project_name && <div className="rsk-card__project"><Folder size={12} aria-hidden /> <EnlaceAFicha tipo="proyecto" id={r.project_id} nombre={r.project_name} /></div>}
                  <div className="rsk-card__tags">
                    <span className="rsk-tag">{t('risks_page.prob_corta')} {r.probability_label}</span>
                    <span className="rsk-tag">{t('risks_page.impacto_corto')} {r.impact_label}</span>
                    {r.owner_name && <span className="rsk-tag"><User size={12} aria-hidden /> {r.owner_name}</span>}
                  </div>
                  {r.mitigation_plan && (
                    <div className="rsk-card__mitigation">
                      <ShieldCheck size={12} aria-hidden /> {r.mitigation_plan}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          )}
        </div>
      )}

      {crear && dirige && selectedProject && <FormularioDeRiesgo projectId={selectedProject} onClose={cerrarAlta} />}
      {editing && <FormularioDeRiesgo risk={editing} projectId={editing.project_id} onClose={() => setEditing(null)} />}
      {idDeFicha && <FichaDeRiesgo id={idDeFicha} onClose={cerrarFicha} />}
    </PageShell>
  )
}
