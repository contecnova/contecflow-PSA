/**
 * GitPage — bidirectional Git integration dashboard
 * Shows all PRs and deployments across repositories, with task linkage.
 *
 * 16-11-2026 (pasada de diseño): <Page>, KpiCard, Tabs y StatusBadge comunes;
 * iconos lucide en lugar de emojis; fechas con el formateador de la app.
 *
 * 19-11-2026: la pestaña «Configuración» (webhooks de GitHub/GitLab, secreto,
 * eventos y pasos) vive en Configuración → Integraciones → Git
 * (`/settings/git`, components/git/ConfigGit.tsx) y `?tab=config` redirige.
 * 19-11-2026: sin botón «Configurar» en la cabecera (conectar repositorios se
 * hace una vez, no en el día a día); si aún no ha llegado nada por webhook, el
 * estado vacío lo explica y, a quien puede (`proyectos.gobierno`), le lleva a configurarlo.
 * 17-12-2026 (PENDIENTE 88): cada fila abre su ficha, las tarjetas filtran, el total es el real y hay páginas.
 */

import { useState } from 'react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { gitApi } from '../services/api'
import type { Despliegue, EstadoDeDespliegue, EstadoDePullRequest, PullRequest } from '../services/api/tipos-proyectos'
import { CheckCircle2, GitBranch, GitMerge, GitPullRequest, Rocket, XCircle } from 'lucide-react'
import { AvisoDeConfiguracion, BarraDeFiltros, EmptyState, KpiCard, Page, Select, Spinner, StatusBadge, Table, Tabs, usePuedeConfigurar } from '../components/ui'
import Pagination from '../components/ui/Pagination'
import EstadoDeError from '../components/ui/EstadoDeError'
import FichaDeGit from '../components/git/FichaDeGit'
import { ESTADOS_DE_DESPLIEGUE, ESTADOS_DE_PR, EstadoDeDespliegueGit, EstadoDePr } from '../components/git/EstadosDeGit'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { useAppT } from '../i18n/AppLangContext'
import { fmtDateTime } from '../utils/helpers'
import { DEFAULT_PAGE_SIZE } from '../constants/pagination'
import './GitPage.css'

type Pestana = 'prs' | 'deps'

export default function GitPage(): JSX.Element {
  const t = useAppT()
  const [tab, setTab] = useState<Pestana>('prs')
  const [estado, setEstado] = useState('')
  const [pagina, setPagina] = useState(1)
  const [prAbierto, setPrAbierto] = useState<PullRequest | null>(null)
  const [despliegueAbierto, setDespliegueAbierto] = useState<Despliegue | null>(null)
  const [searchParams] = useSearchParams()
  const configura = usePuedeConfigurar('git')

  // PENDIENTE 88: las tarjetas y las pestañas cuentan TODO lo recibido (antes, solo la primera página).
  const resumen = useQuery({ queryKey: ['git', 'resumen'], queryFn: () => gitApi.resumen().then(r => r.data) })
  const filtro = { page: pagina, page_size: DEFAULT_PAGE_SIZE, ...(estado ? { status: estado } : {}) }
  const prs = useQuery({
    queryKey: ['git', 'prs', filtro], queryFn: () => gitApi.pullRequests(filtro).then(r => r.data), enabled: tab === 'prs', placeholderData: keepPreviousData,
  })
  const despliegues = useQuery({
    queryKey: ['git', 'despliegues', filtro], queryFn: () => gitApi.deployments(filtro).then(r => r.data), enabled: tab === 'deps', placeholderData: keepPreviousData,
  })
  const porPr: Partial<Record<string, number>> = resumen.data?.pull_requests ?? {}
  const porDespliegue: Partial<Record<string, number>> = resumen.data?.deployments ?? {}
  const suma = (c: Partial<Record<string, number>>) => Object.values(c).reduce<number>((a, n) => a + (n ?? 0), 0)
  const totalPr = suma(porPr)
  const totalDespliegues = suma(porDespliegue)

  const ver = (p: Pestana, e = '') => { setTab(p); setEstado(e); setPagina(1) }
  const tarjeta = (p: Pestana, e: EstadoDePullRequest | EstadoDeDespliegue, icon: JSX.Element, clave: string, n = 0) => {
    const etiqueta = t(`git_integration.${clave}`)
    return (
      <KpiCard icon={icon} label={etiqueta} value={n} danger={e === 'failure' && n > 0} onClick={() => ver(p, e)}
        ariaLabel={t('git_integration.filtrar_por', { etiqueta, n })} />
    )
  }

  // Nada recibido todavía por webhook: lo normal es que falte conectar los repositorios.
  const sinNada = !!resumen.data && totalPr + totalDespliegues === 0
  const vacio = (p: Pestana) => (
    <EmptyState icon={p === 'prs' ? <GitPullRequest /> : <Rocket />} title={t(p === 'prs' ? 'git_integration.empty_prs_title' : 'git_integration.empty_deploys_title')}
      description={sinNada ? t(configura ? 'git_integration.sin_conectar_desc' : 'git_integration.sin_conectar_pide')
        : t(p === 'prs' ? 'git_integration.empty_prs_desc' : 'git_integration.empty_deploys_desc')}
      action={sinNada ? <AvisoDeConfiguracion seccion="git" variante="boton" texto={t('git_integration.conectar_repositorios')} /> : undefined} />
  )
  const tarea = (_v: unknown, f: PullRequest | Despliegue) => (
    <EnlaceAFicha tipo="tarea" id={f.task_id} codigo={f.task_id ? f.task_code || t('legible.tarea_no_disponible') : null} />
  )
  const activa = tab === 'prs' ? prs : despliegues
  const total = estado ? (tab === 'prs' ? porPr : porDespliegue)[estado] ?? 0 : tab === 'prs' ? totalPr : totalDespliegues

  // La configuración vive en Configuración (19-11-2026): los enlaces antiguos redirigen.
  if (searchParams.get('tab') === 'config') return <Navigate to="/settings/git" replace />
  return (
    <Page icon={<GitBranch size={18} />} title={t('nav.git')} subtitle={t('git_integration.subtitle')}>
      <div className="ds-grid-stats">
        {tarjeta('prs', 'open', <GitPullRequest />, 'kpi_prs_open', porPr.open)}
        {tarjeta('prs', 'merged', <GitMerge />, 'kpi_prs_merged', porPr.merged)}
        {tarjeta('deps', 'success', <CheckCircle2 />, 'kpi_deploys_ok', porDespliegue.success)}
        {tarjeta('deps', 'failure', <XCircle />, 'kpi_deploys_ko', porDespliegue.failure)}
      </div>

      <Tabs active={tab} onChange={p => ver(p as Pestana)} ariaLabel={t('git_integration.title')} items={[
        { id: 'prs', label: t('git_integration.tab_prs', { count: totalPr }), icon: <GitPullRequest size={14} /> },
        { id: 'deps', label: t('git_integration.tab_deploys', { count: totalDespliegues }), icon: <Rocket size={14} /> },
      ]} />

      <BarraDeFiltros>
        <Select suelto aria-label={t('git_integration.col_status')} placeholder={t('git_integration.todos_los_estados')} value={estado}
          onChange={e => { setEstado(e.target.value); setPagina(1) }}>
          {(tab === 'prs' ? ESTADOS_DE_PR : ESTADOS_DE_DESPLIEGUE).map(e => <option key={e} value={e}>{t(`git_integration.status_${e}`)}</option>)}
        </Select>
      </BarraDeFiltros>

      {activa.isLoading ? <Spinner /> : activa.isError
        ? <EstadoDeError error={activa.error} titulo={t('git_integration.error_de_lectura')} onReintentar={() => { void activa.refetch() }} />
        : !activa.data?.length ? vacio(tab) : (
        <div className="ds-card ds-card--plano gitp-tarjeta-plana">
          {tab === 'prs' ? (
            <Table data={prs.data} onRowClick={setPrAbierto} columns={[
              { key: 'repo_full_name', label: t('git_integration.col_repo_pr'), render: (_v, pr) => (
                <><span className="u-text2-xs">{pr.repo_full_name}</span><span className="gitp-numero-pr">#{pr.pr_number}</span></>
              ) },
              { key: 'pr_title', label: t('git_integration.col_title'), render: (_v, pr) => <span className="gitp-titulo-pr">{pr.pr_title || t('git_integration.dash')}</span> },
              { key: 'source_branch', label: t('git_integration.col_branch'), render: (_v, pr) => <span className="ds-codigo gitp-rama-origen">{pr.source_branch || t('git_integration.dash')}</span> },
              { key: 'author_login', label: t('git_integration.col_author'), render: (_v, pr) => pr.author_login || t('git_integration.dash') },
              { key: 'status', label: t('git_integration.col_status'), render: (_v, pr) => <EstadoDePr status={pr.status} /> },
              { key: 'task_id', label: t('git_integration.col_task'), render: tarea },
              { key: 'merged_at', label: t('git_integration.col_date'), render: (_v, pr) => <span className="u-text2-xs">{fmtDateTime(pr.merged_at || pr.created_at)}</span> },
            ]} />
          ) : (
            <Table data={despliegues.data} onRowClick={setDespliegueAbierto} columns={[
              { key: 'repo_full_name', label: t('git_integration.col_repo'), render: (_v, d) => <span className="u-text2-sm">{d.repo_full_name}</span> },
              { key: 'sha', label: t('git_integration.version_desplegada'), render: (_v, d) => <span className="ds-codigo gitp-rama-origen">{d.sha ? d.sha.slice(0, 8) : t('git_integration.dash')}</span> },
              { key: 'environment', label: t('git_integration.col_env'), render: (_v, d) => (
                <StatusBadge kind="neutral" caps={false}>{d.environment || t('git_integration.env_production')}</StatusBadge>
              ) },
              { key: 'status', label: t('git_integration.col_status'), render: (_v, d) => <EstadoDeDespliegueGit status={d.status} /> },
              { key: 'task_id', label: t('git_integration.col_task'), render: tarea },
              { key: 'deployed_at', label: t('git_integration.col_deployed'), render: (_v, d) => <span className="u-text2-xs">{fmtDateTime(d.deployed_at || d.created_at)}</span> },
            ]} />
          )}
        </div>
      )}
      <Pagination page={pagina} totalPages={Math.ceil(total / DEFAULT_PAGE_SIZE)} onChange={setPagina} total={total} pageSize={DEFAULT_PAGE_SIZE} />

      {prAbierto && <FichaDeGit tipo="pr" fila={prAbierto} onClose={() => setPrAbierto(null)} />}
      {despliegueAbierto && <FichaDeGit tipo="despliegue" fila={despliegueAbierto} onClose={() => setDespliegueAbierto(null)} />}
    </Page>
  )
}
