// Pestañas del portal del cliente en la ficha de cliente (configuracion, UAT, solicitudes, mensajes, documentos). 23-11-2026: troceado de ClientsPageTabs sin cambio de comportamiento.
import { type CSSProperties, useState, useEffect, useId } from 'react'
import { Check, FlaskConical, FolderOpen, Lightbulb, MessageSquare, Pencil, Rocket, TriangleAlert } from 'lucide-react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { portalApi, wsApi, apiWsUrl } from '../../services/api'
import { AccionesDeFila, Button, Spinner, EmptyState, Pulsable, Tabs, Select, SelectorDeContexto, Aviso } from '../../components/ui'
import { BadgeWithTooltip } from '../../components/ui/BadgeWithTooltip'
import { IconFR, IconCR } from '../../components/ui/FRCRIcons'
import { fmtDate, fmtDateTime, extractErr } from '../../utils/helpers'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { PortalUsersTab } from './PortalUsersTab'
import { ConversationPoliciesPanel, TeamGovernedConversationInbox } from '../../components/portal/GovernedConversations'
import { useAppLang } from '../../i18n/AppLangContext'
import { alpha } from '../../constants/theme'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { WS_RECONNECT_DELAY_MS } from '../../constants/timings'
import { isSafeUrl, sanitizeUrl } from '../../utils/security'
import { type ClientDetail, type ClientProjectRef, type TeamFeatureRequest, type TeamUatSession } from './ClientsTabsComun'
import { PortalSettingsTab } from './ClientsTabsAjustesYFacturas'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import DetalleDeUat from '../../components/portal/DetalleDeUat'
import DocumentosDelPortal from '../../components/portal/DocumentosDelPortal'
import FichaDePeticionDelPortal from '../../components/portal/FichaDePeticionDelPortal'
import RespuestaDePeticion, { seCorrige, seResponde } from '../../components/portal/RespuestaDePeticion'

export function PortalConfigTab({ cid, clientDetail }: { cid: string; clientDetail?: ClientDetail | null }) {
  const { t: traducir } = useAppLang()
  const [sub, setSub] = useState('accesos')
  // Proyectos del detalle del cliente: aquí solo se usan id, código y nombre.
  const proyectos = (clientDetail?.projects || []) as ClientProjectRef[]

  const subTabs = [
    { id: 'accesos', label: traducir('clientstabs.sub_accesos') },
    { id: 'uat', label: traducir('clientstabs.sub_uat') },
    { id: 'solicitudes', label: traducir('clientstabs.sub_solicitudes') },
    { id: 'mensajes', label: traducir('clientstabs.sub_mensajes') },
    { id: 'documentos', label: traducir('clientstabs.sub_documentos') },
    { id: 'config', label: traducir('clientstabs.sub_config') },
  ]

  return (
    <div>
      <Tabs items={subTabs} active={sub} onChange={setSub} ariaLabel={traducir('clientstabs.secciones_portal')} className="clpata-subtabs" />

      {sub === 'accesos' && <PortalUsersTab cid={cid} clientName={clientDetail?.name} />}
      {sub === 'uat' && <PortalUATTab _cid={cid} projects={proyectos} />}
      {sub === 'solicitudes' && <PortalSolicitudesTab cid={cid} projects={proyectos} />}
      {sub === 'mensajes' && <PortalMensajesTab cid={cid} projects={proyectos} />}
      {sub === 'documentos' && <PortalDocumentosTab projects={proyectos} />}
      {sub === 'config' && <PortalSettingsTab cid={cid} />}
    </div>
  )
}

export function PortalUATTab({ _cid, projects }: { _cid?: string; projects: ClientProjectRef[] }) {
  const idCampo = useId()
  const { t: traducir } = useAppLang()
  const [selectedProject, setSelectedProject] = useState(projects[0]?.id || '')

  const { data: sessions = [], isLoading } = useQuery<TeamUatSession[]>({
    queryKey: ['uat-team-client', selectedProject],
    queryFn: () => portalApi.uat({ project_id: selectedProject }).then(r => r.data),
    enabled: !!selectedProject,
  })

  const [abierta, setAbierta] = useState<string | null>(null)
  const sesion = sessions.find(s => s.id === abierta)

  const statusColor: Record<string, string> = {
    pending: 'var(--text-2)', in_progress: 'var(--accent)', passed: 'var(--success)',
    failed: 'var(--danger)', conditional: 'var(--warning)',
  }
  const statusLabel: Record<string, string> = {
    pending: traducir('clientstabs.uat_pendiente'), in_progress: traducir('clientstabs.uat_en_progreso'), passed: traducir('clientstabs.uat_aprobado'),
    failed: traducir('clientstabs.uat_rechazado'), conditional: traducir('clientstabs.uat_con_reservas'),
  }

  return (
    <div>
      {projects.length === 0 ? (
        <EmptyState icon={<FlaskConical />} title={traducir('clients.sin_proyectos_para_uat')} description={traducir('clientstabs.asocia_proyecto_uat')} />
      ) : (
        <>
          {projects.length > 1 && (
            <SelectorDeContexto>
              <Select label={traducir('clientstabs.proyecto')} placeholder={false} id={`${idCampo}-1`} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
                {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
              </Select>
            </SelectorDeContexto>
          )}

          {!selectedProject ? (
            <EmptyState icon={<FolderOpen />} title={traducir('clients.selecciona_un_proyecto')} description={traducir('clientstabs.elige_proyecto_uat')} />
          ) : isLoading ? <Spinner /> : sessions.length === 0 ? (
            <EmptyState icon={<FlaskConical />} title={traducir('clients.sin_sesiones_uat')} description={traducir('clientstabs.sin_sesiones_uat_proyecto')} />
          ) : (
            sessions.map(s => (
              <div key={s.id} className="ds-card ds-card--compacto clpata-panel2">
                <div className="clpata-cabecera-solicitud">
                  <div>
                    <div className="clpata-fila-datos">
                      <span className="u-text2-mono-xs">{s.code}</span>
                      <Pulsable className="ficha-enlace u-md-700" onClick={() => setAbierta(s.id)}>{s.title}</Pulsable>
                    </div>
                    {s.description && <p className="u-text2-sm u-prewrap">{s.description}</p>}
                    <div className="u-hint">
                      {s.available_from && traducir('clientstabs.disponible_desde', { fecha: fmtDate(s.available_from) })}
                      {s.deadline && ` · ${traducir('clientstabs.limite', { fecha: fmtDate(s.deadline) })}`}
                    </div>
                  </div>
                  <span className="clpata-etiqueta-estado-ancha clients-page-tabs-etiqueta-dinamica" style={{ '--clients-page-tabs-background': alpha((statusColor[s.status] || 'var(--text-2)'), '20'), '--clients-page-tabs-color': statusColor[s.status] || 'var(--text-2)' } as CSSProperties}>
                    {statusLabel[s.status] || s.status}
                  </span>
                </div>
                {s.test_environment && (
                  <div className="clpata-nota-proyecto">
                    {/* 23-11-2026 (A3 del 04b): enlace solo si es http(s); si no, el texto tal cual. */}
                    {isSafeUrl(s.test_environment) && /^https?:/i.test(s.test_environment.trim())
                      ? <a href={sanitizeUrl(s.test_environment)} target="_blank" rel="noopener noreferrer" className="clpata-enlace-acento">{traducir('clients.entorno_de_pruebas')}</a>
                      : <span className="clpata-enlace-acento">{s.test_environment}</span>}
                  </div>
                )}
                {s.issues_count > 0 && (
                  <Pulsable className="clpata-aviso-error-carpeta clpata-ico" onClick={() => setAbierta(s.id)}>
                    <TriangleAlert size={14} aria-hidden="true" />{traducir('clientstabs.n_incidencias', { n: s.issues_count })}
                  </Pulsable>
                )}
              </div>
            ))
          )}
        </>
      )}
      {sesion && <DetalleDeUat session={sesion} onClose={() => setAbierta(null)} />}
    </div>
  )
}

export function PortalSolicitudesTab({ cid }: { cid: string; projects?: ClientProjectRef[] }) {
  const fmtMoneda = useFormatoMoneda()
  const { t: traducir } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { user, loading } = useAuth()

  useEffect(() => {
    if (loading || !user) return undefined

    // Auditoría 22-11-2026 (A2 del 04b): el cierre de la limpieza disparaba `onclose`
    // y programaba otra reconexión; si el ticket llegaba tras desmontar se abría un socket
    // huérfano. Con `cerrado` nada se reconecta ni se abre después de desmontar, y los
    // fallos del ticket se reintentan con un límite.
    let ws: WebSocket | undefined
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined
    let cerrado = false
    let intentos = 0
    const MAX_INTENTOS_SIN_TICKET = 5
    function programar() {
      if (cerrado) return
      reconnectTimer = setTimeout(connectWS, WS_RECONNECT_DELAY_MS)
    }
    function connectWS() {
      if (cerrado) return
      wsApi.ticket().then((res) => {
        if (cerrado) return
        intentos = 0
        const ticket = res.data.ticket
        ws = new window.WebSocket(apiWsUrl(`/ws/notifications?ticket=${ticket}`))
        ws.onclose = () => { programar() }
        ws.onerror = () => { ws?.close() }
        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data)
            if (msg.type === 'cr_state_changed' && msg.feature_request_id) {
              toast.info(traducir('clientstabs.cr_cambio_estado', { titulo: msg.title, estado: msg.cr_status }))
              qc.invalidateQueries({ queryKey: ['portal-frs-client', cid] })
            }
          } catch {
            /* accesorio: un mensaje que no es JSON no es para esta pantalla */
          }
        }
      }).catch(() => {
        intentos += 1
        if (intentos < MAX_INTENTOS_SIN_TICKET) programar()
      })
    }
    connectWS()
    return () => {
      cerrado = true
      clearTimeout(reconnectTimer)
      if (ws) { ws.onclose = null; ws.close() }
    }
  }, [cid, loading, qc, toast, user, traducir])

  const [abierta, setAbierta] = useState<TeamFeatureRequest | null>(null)
  const [respondiendo, setRespondiendo] = useState<TeamFeatureRequest | null>(null)
  const [crFilter, setCrFilter] = useState('all')

  const { data: frs = [], isLoading } = useQuery<TeamFeatureRequest[]>({
    queryKey: ['portal-frs-client', cid],
    queryFn: () => portalApi.featureRequests({ client_org_id: cid }).then(r => r.data),
    enabled: !!cid,
  })

  const { mutate: updateStatus } = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => portalApi.respondFeatureRequest(id, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['portal-frs-client', cid] }),
    onError: e => toast.error(extractErr(e, traducir('clientstabs.error_actualizar_estado'))),
  })

  const statusColor: Record<string, string> = { new: 'var(--text-2)', reviewing: 'var(--accent)', estimated: 'var(--warning)', approved: 'var(--success)', rejected: 'var(--danger)', in_development: 'var(--purple)', done: 'var(--success)' }
  const statusLabel: Record<string, string> = { new: traducir('clientstabs.fr_nueva'), reviewing: traducir('clientstabs.fr_en_revision'), estimated: traducir('clientstabs.fr_presupuestada'), approved: traducir('clientstabs.fr_aprobada'), rejected: traducir('clientstabs.fr_rechazada'), in_development: traducir('clientstabs.fr_en_desarrollo'), done: traducir('clientstabs.fr_completada') }
  const prioColor: Record<string, string> = { low: 'var(--text-2)', medium: 'var(--warning)', high: 'var(--warning)', critical: 'var(--danger)' }

  if (isLoading) return <Spinner />

  const crStates = [
    { value: 'all', label: traducir('clientstabs.cr_todas') },
    { value: 'none', label: traducir('clientstabs.sin_cr') },
    { value: 'submitted', label: traducir('clientstabs.cr_enviada') },
    { value: 'under_review', label: traducir('clientstabs.cr_en_revision') },
    { value: 'approved', label: traducir('clientstabs.cr_aprobada') },
    { value: 'rejected', label: traducir('clientstabs.cr_rechazada') },
    { value: 'implemented', label: traducir('clientstabs.cr_implementada') },
  ]
  const filteredFrs = frs.filter(fr => {
    if (crFilter === 'all') return true
    if (crFilter === 'none') return !fr.cr_status
    return fr.cr_status === crFilter
  })

  return (
    <div>
      <div className="clpata-fila-ancha">
        <span className="u-text2-base">{filteredFrs.length} {traducir('clients.solicitud_es_del_cliente')}</span>
        <Select suelto placeholder={false} aria-label={traducir('clientstabs.filtrar_por_cr')} value={crFilter} onChange={e => setCrFilter(e.target.value)} className="clpata-inp2">
          {crStates.map(opt => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
        </Select>
      </div>
      {filteredFrs.length === 0 ? (
        <EmptyState icon={<Lightbulb />} title={traducir('clients.sin_solicitudes')} description={traducir('clientstabs.sin_solicitudes_cliente')} />
      ) : filteredFrs.map(fr => (
        <div className={`ds-card ds-card--compacto clpata-panel4 clients-page-tabs-tarjeta-borde-dinamico ${fr.cr_status ? 'clients-page-tabs-tarjeta-elevada' : ''}`} key={fr.id} style={{ '--clients-page-tabs-border-left': fr.cr_status_color ? `6px solid ${fr.cr_status_color}` : '6px solid var(--text-3)' } as CSSProperties}>
          <div className="clpata-cabecera-solicitud">
            <div className="u-flex1">
              <div className="clpata-fila-datos">
                <IconFR />
                <span className="u-text2-mono-xs">{fr.code}</span>
                <Pulsable className="ficha-enlace u-md-700" onClick={() => setAbierta(fr)}>{fr.title}</Pulsable>
              </div>
              {fr.project_name && <div className="clpata-ruta-carpeta clpata-ico"><FolderOpen size={14} aria-hidden="true" /><EnlaceAFicha tipo="proyecto" id={fr.project_id} nombre={fr.project_name} /></div>}
            </div>
            <div className="clpata-acciones-fijas">
              <span className="clpata-etiqueta-estado-pequena clients-page-tabs-etiqueta-dinamica" style={{ '--clients-page-tabs-background': alpha((prioColor[fr.priority] || 'var(--text-2)'), '20'), '--clients-page-tabs-color': prioColor[fr.priority] || 'var(--text-2)' } as CSSProperties}>{etiquetaCodigo(traducir, 'estado', fr.priority)}</span>
              <span className="clpata-etiqueta-estado-pequena clients-page-tabs-etiqueta-dinamica" style={{ '--clients-page-tabs-background': alpha((statusColor[fr.status] || 'var(--text-2)'), '20'), '--clients-page-tabs-color': statusColor[fr.status] || 'var(--text-2)' } as CSSProperties}>{statusLabel[fr.status] || fr.status}</span>
              {fr.cr_status ? (
                <BadgeWithTooltip
                  label={`${traducir('clientstabs.peticion_de_cambio')}: ${fr.cr_status_label || fr.cr_status}`}
                  color={fr.cr_status_color || 'var(--text-3)'}
                  tooltip={traducir('clientstabs.tooltip_cr')}
                  icon={<IconCR />}
                  onClick={() => setAbierta(fr)}
                />
              ) : (
                <BadgeWithTooltip
                  label={traducir('clientstabs.sin_cr')}
                  color="var(--text-3)"
                  tooltip={traducir('clientstabs.tooltip_sin_cr')}
                  icon={<IconCR />}
                  onClick={() => setAbierta(fr)}
                />
              )}
            </div>
          </div>
          <p className="clpata-descripcion-solicitud u-prewrap">{fr.description}</p>
          {fr.pm_response && (
            <Aviso tono="exito" titulo={traducir('clients.respuesta_del_equipo')}>
              {fr.pm_response}
              {fr.estimated_cost && <span className="clpata-importe-estimado">· {fmtMoneda(fr.estimated_cost)}</span>}
              {fr.estimated_delivery_weeks && <span className="clpata-etiqueta-nueva">· {traducir('clientstabs.n_semanas', { n: fr.estimated_delivery_weeks })}</span>}
            </Aviso>
          )}
          {fr.client_approved === true && <div className="clpata-mensaje-aprobada">{traducir('clients.cliente_aprobo_el')} {fmtDate(fr.client_approved_at)}</div>}
          {fr.client_approved === false && <div className="clpata-mensaje-rechazada">{traducir('clients.cliente_rechazo')}</div>}
          <AccionesDeFila>
            {seResponde(fr) && <Button icon={<MessageSquare />} onClick={() => setRespondiendo(fr)}>{traducir('clientstabs.responder')}</Button>}
            {seCorrige(fr) && <Button variant="secondary" icon={<Pencil />} onClick={() => setRespondiendo(fr)}>{traducir('portaleq.corregir_respuesta')}</Button>}
            {fr.status === 'approved' && (
              <Button variant="secondary" icon={<Rocket />} onClick={() => updateStatus({ id: fr.id, status: 'in_development' })}>
                {traducir('clientstabs.iniciar_desarrollo')}
              </Button>
            )}
            {fr.status === 'in_development' && (
              <Button variant="secondary" icon={<Check />} onClick={() => updateStatus({ id: fr.id, status: 'done' })}>
                {traducir('clientstabs.marcar_completada')}
              </Button>
            )}
          </AccionesDeFila>
          <div className="clpata-fecha-solicitud">{fmtDateTime(fr.submitted_at)}</div>
        </div>
      ))}

      {abierta && !respondiendo && <FichaDePeticionDelPortal peticion={abierta} onClose={() => setAbierta(null)} onResponder={() => setRespondiendo(abierta)} />}
      {respondiendo && <RespuestaDePeticion peticion={respondiendo} onClose={() => { setRespondiendo(null); setAbierta(null) }} />}
    </div>
  )
}

export function PortalMensajesTab({ cid, projects }: { cid: string; projects: ClientProjectRef[] }) {
  const { t: traducir } = useAppLang()
  return (
    <div className="u-stack-16">
      <TeamGovernedConversationInbox
        title={traducir('clients.conversaciones_del_cliente')}
        emptyTitle={traducir('clientstabs.sin_conversaciones')}
        emptyDescription={traducir('clientstabs.sin_conversaciones_desc')}
        projectOptions={projects.map(project => ({ id: project.id, name: project.name || project.code || '—', code: project.code || '' }))}
        initialProjectId={projects[0]?.id || ''}
        clientOrgId={cid}
      />
      <ConversationPoliciesPanel />
    </div>
  )
}

export function PortalDocumentosTab({ projects }: { projects: ClientProjectRef[] }) {
  const idCampo = useId()
  const { t: traducir } = useAppLang()
  const [selectedProject, setSelectedProject] = useState(projects[0]?.id || '')
  return (
    <div>
      {projects.length > 1 && (
        <SelectorDeContexto>
          <Select label={traducir('clientstabs.proyecto')} placeholder={false} id={`${idCampo}-1`} value={selectedProject} onChange={e => setSelectedProject(e.target.value)}>
            {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
          </Select>
        </SelectorDeContexto>
      )}
      {!selectedProject && <EmptyState icon={<FolderOpen />} title={traducir('clients.selecciona_un_proyecto')} description={traducir('clientstabs.elige_proyecto_docs')} />}
      {selectedProject && <DocumentosDelPortal projectId={selectedProject} />}
    </div>
  )
}
