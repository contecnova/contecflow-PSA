/**
 * ServiceDeskPage — ITIL/ITSM completo
 * Módulos: Queue · Tickets · Problems/KEDB · Changes · Major Incidents ·
 *          KB · Metrics · Routing · Templates · Config
 * CMDB: sección independiente en /cmdb
 *
 * 16-11-2026 (pasada de diseño): la acción de la cabecera es «Nuevo ticket»
 * (antes «+ Crear Ticket»); pestañas con icono lucide y sin abreviaturas
 * («Incidentes mayores», «Errores conocidos», «Base de conocimiento»); las
 * herramientas y el conmutador lista/detalle del móvil usan `Tabs` (eran
 * botones propios) y «Por aprobar» lleva el número en `count`. El vacío de
 * aprobaciones es un `EmptyState` (era texto gris suelto).
 *
 * 18-11-2026: la configuración sale del módulo y vive en Configuración
 * (`/settings/sd`). Aquí no hay botón «Configurar» y
 * `?tab=config[&sub=…]` redirige allí.
 */
import { useState, useEffect, lazy, Suspense } from 'react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { sdApprovalsApi } from '../services/api'
import type { SdAprobacionPendiente } from '../services/api/tipos-sd'
import { useAppT } from '../i18n/AppLangContext'
import { useAuth } from '../context/AuthContext'
import {
  AlertOctagon, ArrowLeft, BookOpen, Bug, ClipboardCheck, GitPullRequestArrow, Inbox, LayoutDashboard,
  List, ListTodo, MessageSquare, MessagesSquare, PanelRight, Plus, TriangleAlert, Wrench,
} from 'lucide-react'
import { Button, EmptyState, Tabs, Pulsable, ViewToggle, Cargando } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { TicketList, MajorIncidents } from './service-desk/QueueAndRoutingSections'
import { useWindowWidth } from './service-desk/sdUtils'
import TicketDetail from './service-desk/TicketDetail'
import CreateTicketModal from './service-desk/CreateTicketModal'
import KanbanTicketsTab from './service-desk/KanbanTicketsTab'
import VoiceAgentPanel from '../components/servicedesk/VoiceAgentPanel'
import IncidentAssignmentPanel from '../components/servicedesk/IncidentAssignmentPanel'
import ChangeRolloutPanel from '../components/servicedesk/ChangeRolloutPanel'
import AutoResolutionPanel from '../components/servicedesk/AutoResolutionPanel'
import AlertCorrelationPanel from '../components/servicedesk/AlertCorrelationPanel'
import ColaPorRiesgo from '../components/servicedesk/ColaPorRiesgo'
import AgenteAutonomoPanel from '../components/servicedesk/AgenteAutonomoPanel'
import MiPanel from '../components/servicedesk/MiPanel'
import BandejaDeCanales from '../components/servicedesk/BandejaDeCanales'
import { fmtDate } from '../utils/helpers'
import { POLL_DEFAULT_MS } from '../constants/timings'
import './ServiceDeskPage.css'

const LazyChangeManagementTab = lazy(() => import('./service-desk/ChangeManagementTab'))
const LazyITSMKnowledgeTab    = lazy(() => import('./service-desk/ITSMKnowledgeTab'))
const Loading = () => <Cargando />
const IC = 14
/** Pestañas del externo (subcontractor): solo trabajo con sus tickets; nada de
 *  gestión ITSM (cambios, problemas, incidentes mayores, herramientas, configuración). */
const PESTANAS_EXTERNO = new Set(['queue', 'all', 'approvals'])
/** Las que enseñan el ticket al lado de la lista; desde las demás se abre en «Todos». */
const PESTANAS_CON_DETALLE = new Set(['queue', 'all', 'approvals', 'mypanel', 'inbox'])
/** Vista de «Todos» (19-11-2026): lista o tablero en la misma pestaña, como en el
 *  resto de la aplicación; antes «Kanban» era otra pestaña con los mismos tickets. */
type VistaDeTodos = 'list' | 'kanban'
const CLAVE_VISTA_TODOS = 'sd.vista_todos'
function vistaGuardada(): VistaDeTodos {
  try { return localStorage.getItem(CLAVE_VISTA_TODOS) === 'kanban' ? 'kanban' : 'list' } catch { /* accesorio: sin almacenamiento se usa la vista por defecto */ return 'list' }
}

export default function ServiceDeskPage() {
  const t = useAppT()
  const { puede } = useAuth()
  const esExterno = !puede('sd.completo')
  // `?ticket=<id>` abre ese ticket: es a donde llevan los avisos (campana y
  // correo). Se abre en «Todos» porque «Mi cola» solo muestra los asignados a
  // quien mira (ticket_read_service.my_queue_payload).
  // PENDIENTE 88: la pestaña y el ticket abierto viven en la dirección; se enlazan y se cierran con «atrás».
  const [searchParams, setSearchParams] = useSearchParams()
  const selId = searchParams.get('ticket')
  // `?tab=<id>` abre esa pestaña (p. ej. los avisos y las citas de la base de
  // conocimiento llevan a `?tab=kb`).
  // `?tab=kanban` (enlaces antiguos) abre «Todos» en vista tablero.
  // `?kb=<id>` abre ese artículo en la base de conocimiento (citas del índice, F4 del gestor documental).
  const kbEnlazado = searchParams.get('kb')
  const pestanaCruda = searchParams.get('tab') || (kbEnlazado ? 'kb' : selId ? 'all' : 'queue')
  const pestanaPedida = pestanaCruda === 'kanban' ? 'all' : pestanaCruda
  const [vistaTodos, setVistaTodos] = useState<VistaDeTodos>(() => (pestanaCruda === 'kanban' ? 'kanban' : vistaGuardada()))
  const cambiarVistaTodos = (v: string) => {
    const vista: VistaDeTodos = v === 'kanban' ? 'kanban' : 'list'
    setVistaTodos(vista)
    try { localStorage.setItem(CLAVE_VISTA_TODOS, vista) } catch { /* sin almacenamiento: solo esta sesión */ }
  }
  const herramienta = searchParams.get('herramienta') ?? 'assign'
  const conDetalle = PESTANAS_CON_DETALLE.has(pestanaPedida) || (pestanaPedida === 'tools' && herramienta === 'riskqueue')
  const tab = esExterno && !PESTANAS_EXTERNO.has(pestanaPedida) ? (selId ? 'all' : 'queue')
    : selId && !conDetalle ? 'all' : pestanaPedida
  const [showCreate, setShowCreate] = useState(false)
  const [mobileView, setMobileView] = useState('list') // 'list' | 'detail'
  const windowWidth = useWindowWidth()
  const isMobile = windowWidth < 768
  const splitMode = !!selId
  const irA = (pestana: string, filtros: Record<string, string> = {}) => { setMobileView('list'); setSearchParams({ tab: pestana, ...filtros }) }
  const setSelId = (id: string | null) => setSearchParams(previos => {
    const p = new URLSearchParams(previos)
    if (id) { p.set('ticket', id); p.set('tab', tab) } else p.delete('ticket')
    return p
  }, { replace: !id })
  const claveDeFiltros = ['status', 'priority', 'type', 'abiertos'].map(k => searchParams.get(k) ?? '').join('|')
  const { data: porAprobar = [] } = useQuery({
    queryKey: ['sd-approvals-mine'],
    queryFn: () => sdApprovalsApi.mine().then(r => r.data),
    refetchInterval: POLL_DEFAULT_MS,
  })

  useEffect(() => {
    if (isMobile && selId) setMobileView('detail')
  }, [selId, isMobile])

  const TODAS = [
    { id: 'queue',    label: t('service_desk.tab_queue'),    icon: <ListTodo size={IC} /> },
    { id: 'all',      label: t('service_desk.tab_all'),      icon: <List size={IC} /> },
    { id: 'mypanel',  label: t('sd_mercado.tab_mi_panel'),   icon: <LayoutDashboard size={IC} /> },
    { id: 'inbox',    label: t('sd_mercado.tab_conversaciones'), icon: <MessagesSquare size={IC} /> },
    // Solo si hay algo que aprobar: para el resto seria una pestaña siempre vacia.
    ...(porAprobar.length > 0 || tab === 'approvals'
      ? [{ id: 'approvals', label: t('sd_cfg.apr_tab'), icon: <ClipboardCheck size={IC} />, count: porAprobar.length }] : []),
    { id: 'changes',  label: t('service_desk.tab_changes'),  icon: <GitPullRequestArrow size={IC} /> },
    { id: 'mi',       label: t('service_desk.tab_mi'),       icon: <AlertOctagon size={IC} /> },
    { id: 'problems', label: t('service_desk.tab_problems'), icon: <Bug size={IC} /> },
    { id: 'kedb',     label: t('service_desk.tab_kedb'),     icon: <TriangleAlert size={IC} /> },
    { id: 'kb',       label: t('service_desk.tab_kb'),       icon: <BookOpen size={IC} /> },
    // Las herramientas avanzadas van juntas: eran cinco pestañas de primer
    // nivel al lado del trabajo diario, y los anuncios viven en Configuración.
    { id: 'tools',    label: t('sd_cfg.tab_tools'),          icon: <Wrench size={IC} /> },
  ]
  const TABS = esExterno ? TODAS.filter(x => PESTANAS_EXTERNO.has(x.id)) : TODAS
  const HERRAMIENTAS = [
    { id: 'assign',      label: t('service_desk.tab_assign') },
    { id: 'autoresolve', label: t('service_desk.tab_autoresolve') },
    { id: 'alertcorr',   label: t('service_desk.tab_alertcorr') },
    { id: 'rollout',     label: t('service_desk.tab_rollout') },
    // PENDIENTE 59 (09-12-2026): las sesiones de llamada (huella y transcripción) piden `sd.administrar`.
    ...(puede('sd.administrar') ? [{ id: 'voice', label: t('service_desk.tab_voice') }] : []),
    { id: 'riskqueue',   label: t('sd_mercado.tool_cola_riesgo') },
    { id: 'agent',       label: t('sd_mercado.tool_agente') },
  ]
  const etiquetaDePanel = (id: string) => [...TABS, ...HERRAMIENTAS].find(x => x.id === id)?.label ?? id

  // La configuración vive en Configuración (18-11-2026): los enlaces antiguos redirigen.
  if (pestanaPedida === 'config') {
    const subPedida = searchParams.get('sub')
    return <Navigate to={'/settings/sd' + (subPedida ? '?sub=' + encodeURIComponent(subPedida) : '')} replace />
  }

  return (
    <PageShell>
      <PageHeader
        icon={<MessageSquare />}
        title={t('service_desk.title')}
        subtitle={t('service_desk.subtitle')}
        exportTargetSelector='[data-export-table="service-desk-export"]'
        exportFilePrefix='service_desk'
        actions={<Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('service_desk.new_ticket')}</Button>}/>

      <Tabs
        items={TABS}
        active={tab}
        onChange={id => irA(id)}
        ariaLabel={t('service_desk.secciones')}
      />

      {/* Móvil: lista o detalle cuando hay un ticket abierto */}
      {isMobile && splitMode && (
        <Tabs
          items={[
            { id: 'list', label: t('service_desk.vista_lista'), icon: <List size={IC} /> },
            { id: 'detail', label: t('service_desk.vista_detalle'), icon: <PanelRight size={IC} /> },
          ]}
          active={mobileView}
          onChange={setMobileView}
          ariaLabel={t('service_desk.secciones')}
        />
      )}

      {/* Content */}
      <div className={`sdp-main${!isMobile && splitMode ? ' sdp-split' : ''}`}>
        {/* List panel — hidden on mobile when viewing detail */}
        {(!isMobile || !splitMode || mobileView === 'list') && (
          <div className="sdp-col">
            {tab === 'queue'    && <div id="sd-panel-queue" role="tabpanel" aria-label={etiquetaDePanel('queue')}><TicketList queueOnly={true}  onSelect={tk => setSelId(String(tk.id))} /></div>}
            {tab === 'all'      && (
              <div id="sd-panel-all" role="tabpanel" aria-label={etiquetaDePanel('all')} className="u-stack-10">
                <div className="u-row-end"><ViewToggle view={vistaTodos} onChange={cambiarVistaTodos} views={['list', 'kanban']} /></div>
                {vistaTodos === 'kanban'
                  ? <KanbanTicketsTab onSelect={tk => setSelId(String(tk.id))} />
                  : <TicketList key={claveDeFiltros} queueOnly={false} onSelect={tk => setSelId(String(tk.id))} />}
              </div>
            )}
            {tab === 'mypanel'  && <div id="sd-panel-mypanel" role="tabpanel" aria-label={etiquetaDePanel('mypanel')}><MiPanel onAbrir={id => setSelId(id)} onIrA={irA} /></div>}
            {tab === 'inbox'    && <div id="sd-panel-inbox" role="tabpanel" aria-label={etiquetaDePanel('inbox')}><BandejaDeCanales onAbrirTicket={id => setSelId(id)} /></div>}
            {tab === 'approvals' && (
              <div id="sd-panel-approvals" role="tabpanel" aria-label={etiquetaDePanel('approvals')}>
                <ListaPorAprobar items={porAprobar} seleccionado={selId} onSelect={setSelId} />
              </div>
            )}
            {tab === 'changes'  && (
              <div id="sd-panel-changes" role="tabpanel" aria-label={etiquetaDePanel('changes')}><Suspense fallback={<Loading />}>
                <LazyChangeManagementTab />
              </Suspense></div>
            )}
            {tab === 'mi'       && <div id="sd-panel-mi" role="tabpanel" aria-label={etiquetaDePanel('mi')}><MajorIncidents /></div>}
            {tab === 'problems' && (
              <div id="sd-panel-problems" role="tabpanel" aria-label={etiquetaDePanel('problems')}><Suspense fallback={<Loading />}>
                <LazyITSMKnowledgeTab mode="problems" />
              </Suspense></div>
            )}
            {tab === 'kedb'     && (
              <div id="sd-panel-kedb" role="tabpanel" aria-label={etiquetaDePanel('kedb')}><Suspense fallback={<Loading />}>
                <LazyITSMKnowledgeTab mode="kedb" />
              </Suspense></div>
            )}
            {tab === 'kb'       && (
              <div id="sd-panel-kb" role="tabpanel" aria-label={etiquetaDePanel('kb')}><Suspense fallback={<Loading />}>
                <LazyITSMKnowledgeTab mode="kb" />
              </Suspense></div>
            )}
            {tab === 'tools' && (
              <Tabs items={HERRAMIENTAS} active={herramienta} onChange={id => irA('tools', { herramienta: id })} ariaLabel={t('sd_cfg.tab_tools')} />
            )}
            {tab === 'tools' && herramienta === 'voice' && puede('sd.administrar') && <div id="sd-panel-voice" role="tabpanel" aria-label={etiquetaDePanel('voice')}><VoiceAgentPanel /></div>}
            {tab === 'tools' && herramienta === 'assign'   && <div id="sd-panel-assign" role="tabpanel" aria-label={etiquetaDePanel('assign')}><IncidentAssignmentPanel /></div>}
            {tab === 'tools' && herramienta === 'rollout'     && <div id="sd-panel-rollout" role="tabpanel" aria-label={etiquetaDePanel('rollout')}><ChangeRolloutPanel /></div>}
            {tab === 'tools' && herramienta === 'autoresolve' && <div id="sd-panel-autoresolve" role="tabpanel" aria-label={etiquetaDePanel('autoresolve')}><AutoResolutionPanel /></div>}
            {tab === 'tools' && herramienta === 'alertcorr'   && <div id="sd-panel-alertcorr" role="tabpanel" aria-label={etiquetaDePanel('alertcorr')}><AlertCorrelationPanel /></div>}
            {tab === 'tools' && herramienta === 'riskqueue'   && <div id="sd-panel-riskqueue" role="tabpanel" aria-label={etiquetaDePanel('riskqueue')}><ColaPorRiesgo onSelect={id => setSelId(id)} /></div>}
            {tab === 'tools' && herramienta === 'agent'       && <div id="sd-panel-agent" role="tabpanel" aria-label={etiquetaDePanel('agent')}><AgenteAutonomoPanel /></div>}
          </div>
        )}
        {/* Detail panel — inline on desktop split, full-width on mobile */}
        {splitMode && (!isMobile || mobileView === 'detail') && (
          <div className="sdp-col">
            {isMobile && (
              <div className="sdp-back">
                <Button variant="ghost" size="sm" icon={<ArrowLeft />} onClick={() => setMobileView('list')}>
                  {t('servicedesk.volver_a_la_lista')}
                </Button>
              </div>
            )}
            <TicketDetail ticketId={selId} onClose={() => { setSelId(null); setMobileView('list') }} embedded={true} />
          </div>
        )}
      </div>

      {/* Create ticket modal */}
      {showCreate && (
        <CreateTicketModal
          onClose={() => setShowCreate(false)}
          onCreated={tk => setSelId(tk.id)}
        />
      )}
    </PageShell>
  )
}


type PorAprobar = SdAprobacionPendiente

function ListaPorAprobar({ items, seleccionado, onSelect }: { items: PorAprobar[]; seleccionado: string | null; onSelect: (id: string) => void }) {
  const t = useAppT()
  if (items.length === 0) {
    return <EmptyState icon={<Inbox />} title={t('sd_cfg.apr_tab')} description={t('sd_cfg.apr_empty')} />
  }
  return (
    <div className="ds-card sdp-apr-list">
      {items.map((a) => (
        <Pulsable key={a.approval_id} type="button" onClick={() => onSelect(a.ticket_id)}
          aria-pressed={seleccionado === a.ticket_id} className="sdp-apr-item">
          <span className="sdp-apr-number">{a.number}</span>
          <span className="u-flex1-min0">
            <span className="sdp-apr-title">{a.title}</span>
            <span className="sdp-apr-meta">
              {[a.requester_name, a.service_item_name].filter(Boolean).join(' · ')}
            </span>
          </span>
          <span className="sdp-apr-date">
            {a.created_at ? fmtDate(a.created_at) : ''}
          </span>
        </Pulsable>
      ))}
    </div>
  )
}
