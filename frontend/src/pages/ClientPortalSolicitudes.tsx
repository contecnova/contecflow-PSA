// Pestañas de peticiones, mensajes, documentos, wiki y estadisticas del portal de cliente. 23-11-2026: troceado de ClientPortalPage sin cambio de comportamiento.
import React, { useState } from 'react'
import type { CSSProperties } from 'react'
import { useToast } from '../context/ToastContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { portalApi, wikiApi } from '../services/api'
import type { VisibilidadDeWiki } from '../services/api/tipos-alm'
import { Button, Pulsable, Select, Spinner, EmptyState, KpiCard } from '../components/ui'
import { Users, FlaskConical, Lightbulb, FileText, BookOpen, CheckCircle2, XCircle, Zap, ClipboardList, User, Wallet, CalendarDays, MessageSquare, Pencil, Rocket, Info, MessageCircle, Star, Gauge } from 'lucide-react'
import { fmtDate, extractErr } from '../utils/helpers'
import { FR_STATUS_CFG } from '../constants/sharedStatus'
import { useAppT } from '../i18n/AppLangContext'
import { NOTIFICATIONS_POLL_MS } from '../constants/timings'
import { ConversationPoliciesPanel, TeamGovernedConversationInbox } from '../components/portal/GovernedConversations'
import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
import FichaDePeticionDelPortal from '../components/portal/FichaDePeticionDelPortal'
import RespuestaDePeticion, { seCorrige, seResponde } from '../components/portal/RespuestaDePeticion'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { type PeticionDeCambio, StatusBadge, aplanarPaginas, colorVar } from './ClientPortalComun'

// ── Feature Requests Tab ──────────────────────────────────────────────────────
export function FeatureRequestsTab({ projectId }: { projectId: string }) {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [abierta, setAbierta] = useState<PeticionDeCambio | null>(null)
  const [respondiendo, setRespondiendo] = useState<PeticionDeCambio | null>(null)

  const { data: frs = [], isLoading } = useQuery({
    queryKey: ['portal-frs', projectId],
    queryFn: () => portalApi.featureRequests({ project_id: projectId }).then(r => r.data),
    enabled: !!projectId,
  })

  const { mutate: updateStatus } = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => portalApi.respondFeatureRequest(id, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['portal-frs', projectId] }),
    onError: e => toast.error(extractErr(e, t('ai.generic_error'))),
  })

  return (
    <div>
      {isLoading ? <Spinner /> : frs.length === 0 ? (
        <EmptyState svgIcon={<Lightbulb />} title={t('client_portal.fr_empty_title')} description={t('client_portal.fr_empty_desc')} />
      ) : (
        <div className="u-stack-10">
          {frs.map(fr => (
            <div key={fr.id} className="ds-card cpp-fr" style={colorVar(fr.priority_color)}>
              <div className="cpp-row-top cpp-row-top--mb">
                <div className="u-flex1">
                  <div className="cpp-title-row cpp-title-row--sm">
                    <span className="u-text2-mono-xs">{fr.code}</span>
                    <Pulsable className="ficha-enlace u-md-700" onClick={() => setAbierta(fr)}>{fr.title}</Pulsable>
                  </div>
                  <p className="cpp-fr__desc">{fr.description}</p>
                  <div className="cpp-fr__meta">
                    <span className="cpp-fr__prio cpp-con-icono"><Zap size={12} aria-hidden="true" />{fr.priority_label}</span>
                    {fr.affected_area && <span className="u-text2 cpp-con-icono"><ClipboardList size={12} aria-hidden="true" />{fr.affected_area}</span>}
                    {fr.client_name && <span className="u-text2 cpp-con-icono"><User size={12} aria-hidden="true" />{fr.client_name}</span>}
                    <span className="u-text2">{fmtDate(fr.submitted_at)}</span>
                  </div>
                  {fr.pm_response && (
                    <div className="cpp-fr__response">
                      <span className="u-text2">{`${t('client_portal.fr_pm_response')}: `}</span>{fr.pm_response}
                      {fr.estimated_cost && <span className="cpp-fr__cost cpp-con-icono"><Wallet size={12} aria-hidden="true" />{fmtMoneda(fr.estimated_cost, { decimales: 0 })}</span>}
                      {fr.estimated_delivery_weeks && <span className="cpp-fr__weeks cpp-con-icono"><CalendarDays size={12} aria-hidden="true" />{t('clientportalpage.n_semanas', { count: fr.estimated_delivery_weeks })}</span>}
                    </div>
                  )}
                  {fr.client_approved === true && <div className="cpp-fr__approved cpp-con-icono"><CheckCircle2 size={14} aria-hidden="true" />{`${t('client_portal.fr_client_approved')} ${fmtDate(fr.client_approved_at)}`}</div>}
                  {fr.client_approved === false && <div className="cpp-fr__rejected cpp-con-icono"><XCircle size={14} aria-hidden="true" />{t('client_portal.fr_client_rejected')}</div>}
                </div>
                <div className="cpp-fr__side">
                  <StatusBadge status={fr.status} cfg={FR_STATUS_CFG} />
                  {seResponde(fr) && <Button size="sm" icon={<MessageSquare />} onClick={() => setRespondiendo(fr)}>{t('client_portal.fr_respond')}</Button>}
                  {seCorrige(fr) && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => setRespondiendo(fr)}>{t('portaleq.corregir_respuesta')}</Button>}
                  {fr.status === 'approved' && (
                    <Button size="sm" variant="secondary" icon={<Rocket />} onClick={() => updateStatus({ id: fr.id, status: 'in_development' })}>
                      {t('client_portal.fr_start_dev')}
                    </Button>
                  )}
                  {fr.status === 'in_development' && (
                    <Button size="sm" variant="secondary" icon={<CheckCircle2 />} onClick={() => updateStatus({ id: fr.id, status: 'done' })}>
                      {t('client_portal.fr_completed')}
                    </Button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {abierta && !respondiendo && <FichaDePeticionDelPortal peticion={abierta} onClose={() => setAbierta(null)} onResponder={() => setRespondiendo(abierta)} />}
      {respondiendo && <RespuestaDePeticion peticion={respondiendo} onClose={() => { setRespondiendo(null); setAbierta(null) }} />}
    </div>
  )
}

// ── Messages Tab ──────────────────────────────────────────────────────────────
export function MessagesTab({ projectId, codigo, nombre }: { projectId: string; codigo: string; nombre: string }) {
  const traducir = useAppT()
  return (
    <div className="u-stack-16">
      <TeamGovernedConversationInbox
        title={traducir('clientportal.conversaciones_del_portal')}
        emptyTitle={traducir('clientportalpage.sin_conversaciones')}
        emptyDescription={traducir('clientportalpage.sin_conversaciones_desc')}
        projectOptions={projectId ? [{ id: projectId, name: nombre, code: codigo }] : []}
        initialProjectId={projectId || ''}
      />
      <ConversationPoliciesPanel />
    </div>
  )
}

// ── Wiki Portal Tab (operador: controla qué páginas wiki ve el cliente) ───────
export function WikiPortalTab({ projectId }: { projectId: string }) {
  const t = useAppT()
  const { data: spaces = [] } = useQuery({
    queryKey: ['wiki-spaces-portal', projectId],
    queryFn: () => wikiApi.portalSpaces().then(r => r.data.filter(s => !projectId || s.project_id === projectId || !s.project_id)),
  })
  const [selectedSpace, setSelectedSpace] = React.useState('')
  const { data: pages = [], isLoading } = useQuery({
    queryKey: ['wiki-pages-portal-op', selectedSpace],
    // Antes solo salían las páginas raíz: las subpáginas no se podían publicar.
    queryFn: () => wikiApi.portalPages(selectedSpace).then(r => aplanarPaginas(r.data)),
    enabled: !!selectedSpace,
  })
  const toast = useToast()
  const qc = useQueryClient()
  const { mutate: setVis } = useMutation({
    mutationFn: ({ id, visibility }: { id: string; visibility: VisibilidadDeWiki }) => wikiApi.portalUpdatePage(id, { visibility }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['wiki-pages-portal-op', selectedSpace] }),
    onError: e => toast.error(extractErr(e, t('ai.generic_error'))),
  })

  const VIS: Record<VisibilidadDeWiki, { label: string; color: string }> = {
    team:   { label: `${t('client_portal.wiki_vis_team')}`, color: 'var(--text-2)' },
    portal: { label: `${t('client_portal.wiki_vis_portal')}`, color: 'var(--accent)' },
    public: { label: `${t('client_portal.wiki_vis_public')}`, color: 'var(--success)' },
  }

  return (
    <div>
      <div className="cpp-info">
        <strong className="u-accent cpp-con-icono"><Info size={14} aria-hidden="true" />{t('client_portal.wiki_info_title')}</strong>
        {' '}— {t('client_portal.wiki_info_desc')}
      </div>
      <div className="cpp-wiki-filter">
        <Select suelto value={selectedSpace} onChange={e => setSelectedSpace(e.target.value)}
          aria-label={t('client_portal.wiki_select_space')} placeholder={t('client_portal.wiki_select_space')}
          className="cpp-input cpp-input--roomy u-flex1">
          {spaces.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
        </Select>
      </div>
      {isLoading && <Spinner />}
      {selectedSpace && !isLoading && pages.length === 0 && (
        <EmptyState svgIcon={<BookOpen />} title={t('client_portal.wiki_empty_title')} description={t('client_portal.wiki_empty_desc')} />
      )}
      {pages.length > 0 && (
        <div className="ds-card ds-card--plano">
          {pages.map(page => (
            <div key={page.id} className="cpp-row cpp-row--wiki">
              <span className="cpp-wiki-icon" aria-hidden="true" style={{ '--cpp-nivel': page.nivel } as CSSProperties}><FileText size={14} /></span>
              <div className="u-flex1">
                <EnlaceAFicha tipo="wiki" id={page.id} nombre={page.title} className="u-base-600" />
                <div className="u-text2-xs">{page.slug}</div>
              </div>
              <div className="u-row-6" role="group" aria-label={t('clientportalpage.visibilidad_de', { title: page.title })}>
                {(Object.entries(VIS) as Array<[VisibilidadDeWiki, { label: string; color: string }]>).map(([val, cfg]) => (
                  <Pulsable key={val} onClick={() => setVis({ id: page.id, visibility: val })}
                    aria-pressed={page.visibility === val}
                    className="cpp-vis" style={colorVar(cfg.color)}>
                    {cfg.label}
                  </Pulsable>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Stats panel ───────────────────────────────────────────────────────────────
export function StatsPanel({ projectId, onIr }: { projectId: string; onIr: (pestana: string) => void }) {
  const t = useAppT()
  const { data: stats } = useQuery({
    queryKey: ['portal-stats', projectId],
    queryFn: () => portalApi.stats(projectId).then(r => r.data),
    enabled: !!projectId,
    refetchInterval: NOTIFICATIONS_POLL_MS,
  })
  if (!stats) return null
  return (
    <div className="ds-grid-stats cpp-stats-kpi">
      <KpiCard icon={<Users />} label={t('client_portal.stat_contacts')} onClick={() => onIr('clients')} value={stats.client_count} />
      <KpiCard icon={<MessageCircle />} label={t('client_portal.stat_unread_messages')} onClick={() => onIr('messages')} value={stats.unread_messages} warning={stats.unread_messages > 0} />
      <KpiCard icon={<Lightbulb />} label={t('client_portal.stat_pending_requests')} onClick={() => onIr('requests')} value={stats.fr_pending_review} danger={stats.fr_pending_review > 0} />
      <KpiCard icon={<FlaskConical />} label={t('client_portal.stat_pending_uat')} onClick={() => onIr('uat')} value={stats.uat_pending} accent={stats.uat_pending > 0} />
      <KpiCard icon={<Star />} label={t('client_portal.stat_avg_satisfaction')} value={stats.avg_satisfaction ? `${stats.avg_satisfaction}/5` : '—'} />
      <KpiCard icon={<Gauge />} label={t('client_portal.stat_avg_nps')} value={stats.avg_nps ?? '—'}
        danger={stats.avg_nps != null && stats.avg_nps < 6} warning={stats.avg_nps != null && stats.avg_nps >= 6 && stats.avg_nps < 8} />
    </div>
  )
}
