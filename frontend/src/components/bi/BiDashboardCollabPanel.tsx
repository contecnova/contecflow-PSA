/**
 * BiDashboardCollabPanel.jsx — Colaboración en dashboards BI.
 *
 * Endpoints (todos bajo /api/v1):
 *   GET   /bi/collaboration/comments?dashboard_key=&widget_id=&include_resolved=  -> { items, count }
 *   POST  /bi/collaboration/comments                                              { dashboard_key, widget_id, message }
 *   PATCH /bi/collaboration/comments/{id}/resolve
 *   GET   /bi/collaboration/shared-views                                          -> { items }
 *   POST  /bi/collaboration/shared-views                                          { name, dashboard_key, filters }
 *   PATCH /bi/collaboration/shared-views/{id}                                     { active }
 *   GET   /bi/collaboration/dashboards/{key}/shares                               -> lista
 *   POST  /bi/collaboration/dashboards/{key}/shares                               { target_user_id, target_user_name, permission }
 *   DEL   /bi/collaboration/dashboards/{key}/shares/{shareId}
 *   GET   /bi/collaboration/dashboards/{key}/versions                             -> lista
 *   POST  /bi/collaboration/dashboards/{key}/versions/{versionId}/restore
 *   GET   /bi/collaboration/notifications?include_read=false                      -> lista
 *   PATCH /bi/collaboration/notifications/{id}                                    { is_read }
 *   POST  /bi/collaboration/reactions                                             { target_id, target_type, emoji }
 *
 * 30-11-2026 (D4): es la ÚNICA colaboración de paneles; la duplicada `/bi/collab/*` se retiró y sus
 * reacciones viven aquí (cada comentario del listado trae `reactions`).
 */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { biCollaborationApi } from '../../services/api'
import type { ComentarioBi } from '../../services/api/tipos-grc'
import type { VersionDePanelBi } from '../../services/api/tipos-bi'
import { BLOQUES_DEL_PANEL, bloqueDe, rutaDelPanel } from './gobierno/bloques'
import { useAppT } from '../../i18n/AppLangContext'
import { MessageCircle, Eye, Share2, Plus, Trash2, Lock, CheckCircle, Clock, Bell, History, Pencil, ThumbsUp } from 'lucide-react'
import { Card, Button, Tabs, EmptyState, IconButton, Modal, Select, Cargando } from '../ui'
import { UserSelect } from '../ui/EntitySelect'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import { POLL_LIVE_MS } from '../../constants/timings'
import './BiDashboardCollabPanel.css'
import { chipColor } from '../../utils/estilos'
import { Input } from '../ui'

type ApiError = { response?: { data?: { detail?: string } } }

// La etiqueta de cada permiso es `bidashboardcollab.permiso_<valor>`.
const SHARE_PERMISSIONS = [
  { value: 'view',  color: 'var(--text-3)' },
  { value: 'edit',  color: 'var(--warning)' },
  { value: 'admin', color: 'var(--danger)' },
]
const PERMISSION_COLOR: Record<string, string> = Object.fromEntries(SHARE_PERMISSIONS.map(p => [p.value, p.color]))
/** Clave guardada de la reacción «me gusta» (se pinta con el icono ThumbsUp; sin emojis en la interfaz). */
const REACCION_ME_GUSTA = 'like'

interface BiDashboardCollabPanelProps {
  dashboardKey?: string
}


export default function BiDashboardCollabPanel({ dashboardKey = 'main' }: BiDashboardCollabPanelProps) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar, pedirTexto } = useConfirm()
  const navigate = useNavigate()
  const [versionAbierta, setVersionAbierta] = useState<VersionDePanelBi | null>(null)
  const [tab, setTab] = useState<string>('comments')
  const [newComment, setNewComment] = useState<string>('')
  const [viewName, setViewName] = useState<string>('')
  const [shareUserId, setShareUserId] = useState<string>('')
  const [shareUserName, setShareUserName] = useState<string>('')
  const [sharePermission, setSharePermission] = useState<string>('view')

  const { data: commentsData, isLoading: commentsLoading } = useQuery({
    queryKey: ['bi-collab-comments', dashboardKey],
    queryFn: () => biCollaborationApi.listComments({ dashboard_key: dashboardKey, include_resolved: false }).then(r => r.data),
  })

  const { data: viewsData, isLoading: viewsLoading } = useQuery({
    queryKey: ['bi-collab-views', dashboardKey],
    queryFn: () => biCollaborationApi.listSharedViews({}).then(r => r.data),
    enabled: tab === 'views',
  })

  const { data: sharesData, isLoading: sharesLoading } = useQuery({
    queryKey: ['bi-collab-shares', dashboardKey],
    queryFn: () => biCollaborationApi.listDashboardShares(dashboardKey).then(r => r.data),
    enabled: tab === 'shares',
  })

  const { data: versionsData, isLoading: versionsLoading } = useQuery({
    queryKey: ['bi-collab-versions', dashboardKey],
    queryFn: () => biCollaborationApi.listDashboardVersions(dashboardKey).then(r => r.data),
    enabled: tab === 'versions',
  })

  const { data: notificationsData, isLoading: notificationsLoading } = useQuery({
    queryKey: ['bi-collab-notifications', dashboardKey],
    queryFn: () => biCollaborationApi.listNotifications({ dashboard_key: dashboardKey, include_read: false }).then(r => r.data),
    enabled: tab === 'notifications',
    refetchInterval: POLL_LIVE_MS,
  })

  const addCommentMutation = useMutation<unknown, ApiError, { dashboard_key: string; widget_id: string; message: string }>({
    mutationFn: (data) => biCollaborationApi.createComment(data).then(r => r.data),
    onSuccess: () => {
      setNewComment('')
      qc.invalidateQueries({ queryKey: ['bi-collab-comments', dashboardKey] })
      qc.invalidateQueries({ queryKey: ['bi-collab-notifications', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_anadir_comentario'))),
  })

  const resolveCommentMutation = useMutation<unknown, ApiError, string>({
    mutationFn: (id) => biCollaborationApi.resolveComment(id).then(r => r.data),
    onSuccess: () => {
      toast.success(t('bidashboardcollab.comentario_resuelto'))
      qc.invalidateQueries({ queryKey: ['bi-collab-comments', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_resolver'))),
  })

  const reactMutation = useMutation<unknown, ApiError, string>({
    mutationFn: (commentId) =>
      biCollaborationApi.toggleReaction({ target_id: commentId, target_type: 'comment', emoji: REACCION_ME_GUSTA }).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['bi-collab-comments', dashboardKey] }),
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_reaccionar'))),
  })

  const saveViewMutation = useMutation<unknown, ApiError, { name: string; dashboard_key: string; filters: Record<string, unknown> }>({
    mutationFn: (data) => biCollaborationApi.createSharedView(data).then(r => r.data),
    onSuccess: () => {
      setViewName('')
      toast.success(t('bidashboardcollab.vista_compartida_guardada'))
      qc.invalidateQueries({ queryKey: ['bi-collab-views', dashboardKey] })
      qc.invalidateQueries({ queryKey: ['bi-collab-notifications', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_guardar_vista'))),
  })

  const toggleViewMutation = useMutation<unknown, ApiError, { id: string; active?: boolean; name?: string }>({
    mutationFn: ({ id, ...cambio }) => biCollaborationApi.patchSharedView(id, cambio).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['bi-collab-views', dashboardKey] })
      qc.invalidateQueries({ queryKey: ['data-gov-shared-views'] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_actualizar_vista'))),
  })

  const shareDashboardMutation = useMutation<unknown, ApiError, { target_user_id: string; target_user_name: string; permission: string }>({
    mutationFn: (data) => biCollaborationApi.shareDashboard(dashboardKey, data).then(r => r.data),
    onSuccess: () => {
      setShareUserId('')
      setShareUserName('')
      toast.success(t('bidashboardcollab.acceso_compartido'))
      qc.invalidateQueries({ queryKey: ['bi-collab-shares', dashboardKey] })
      qc.invalidateQueries({ queryKey: ['bi-collab-notifications', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_compartir'))),
  })

  const revokeShareMutation = useMutation<unknown, ApiError, string>({
    mutationFn: (shareId) =>
      biCollaborationApi.revokeShare(dashboardKey, shareId).then(r => r.data),
    onSuccess: () => {
      toast.success(t('bidashboardcollab.acceso_revocado'))
      qc.invalidateQueries({ queryKey: ['bi-collab-shares', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_revocar'))),
  })

  const restoreVersionMutation = useMutation<unknown, ApiError, string>({
    mutationFn: (versionId) =>
      biCollaborationApi.restoreDashboardVersion(dashboardKey, versionId).then(r => r.data),
    onSuccess: () => {
      toast.success(t('bidashboardcollab.version_restaurada'))
      qc.invalidateQueries({ queryKey: ['bi-collab-versions', dashboardKey] })
      qc.invalidateQueries({ queryKey: ['bi-collab-notifications', dashboardKey] })
    },
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_restaurar'))),
  })

  const markNotificationReadMutation = useMutation<unknown, ApiError, string>({
    mutationFn: (notificationId) =>
      biCollaborationApi.patchNotification(notificationId, { is_read: true }).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['bi-collab-notifications', dashboardKey] }),
    onError: (e) => toast.error(extractErr(e, t('bidashboardcollab.error_marcar_leida'))),
  })

  // Todas son APIListResponse: llegan como lista (tipos-grc, tipos-bi).
  const comments: ComentarioBi[] = commentsData ?? []
  const views = viewsData ?? []
  const shares = sharesData ?? []
  const versions = versionsData ?? []
  const notifications = notificationsData ?? []

  /** Un aviso lleva a lo que cuenta: los comentarios, las versiones o, si es de acceso, el propio panel. */
  function abrirAviso(tipo: string) {
    if (tipo.startsWith('comment')) setTab('comments')
    else if (tipo.startsWith('version')) setTab('versions')
    else navigate('/executive')
  }

  async function renombrarVista(v: { id: string; name: string }) {
    const name = await pedirTexto({ title: t('datagovernance.renombrar'), message: '', label: t('common.name'), required: true, defaultValue: v.name })
    if (name?.trim() && name.trim() !== v.name) toggleViewMutation.mutate({ id: v.id, name: name.trim() })
  }

  function submitComment() {
    const msg = newComment.trim()
    if (!msg) return
    addCommentMutation.mutate({ dashboard_key: dashboardKey, widget_id: 'main', message: msg })
  }

  return (
    <Card className="bi-dashboard-collab-panel-tarjeta">
      <div className="bidacopa-envoltorio">
        <div className="u-row-center-8">
          <MessageCircle size={18} className="bi-dashboard-collab-panel-icono-titulo" />
          <h2 className="bidacopa-titulo-panel">
            {t('bidashboardcollab.titulo')}
          </h2>
        </div>
      </div>

      <Tabs
        items={[
          { id: 'comments',      label: t('bidashboardcollab.comentarios'), icon: <MessageCircle size={14} /> },
          { id: 'views',         label: t('bidashboardcollab.vistas_compartidas'), icon: <Eye size={14} /> },
          { id: 'shares',        label: t('bidashboardcollab.accesos'), icon: <Share2 size={14} /> },
          { id: 'versions',      label: t('bidashboardcollab.versiones'), icon: <History size={14} /> },
          { id: 'notifications', label: t('bidashboardcollab.notificaciones'), icon: <Bell size={14} /> },
        ]}
        active={tab}
        onChange={setTab}
        ariaLabel={t('bidashboardcollab.titulo')}
      />

      {/* Comments */}
      {tab === 'comments' && (
        <div>
          <div className="bidacopa-fieldlabel">{t('bidashboardcollab.anadir_comentario')}</div>
          <div className="bidacopa-fila-formulario">
            <Input aria-label={t('bidashboardcollab.escribe_un_comentario_para_este_dashboard')} type="text" placeholder={t('bidashboardcollab.escribe_un_comentario_para_este_dashboard')} value={newComment} onChange={e => setNewComment(e.target.value)} onKeyDown={e => e.key === 'Enter' && submitComment()} />
            <Button
              onClick={submitComment}
              disabled={!newComment.trim() || addCommentMutation.isPending}
              loading={addCommentMutation.isPending}
              icon={<Plus />}
            >{t('bidashboardcollab.comentar')}</Button>
          </div>

          {commentsLoading ? (
            <Cargando compacto />
          ) : comments.length === 0 ? (
            <EmptyState icon={<MessageCircle />} title={t('bidashboardcollab.sin_comentarios')} />
          ) : (
            <div className="bidacopa-pila-compacta">
              {comments.map(c => (
                <div className={`ds-card ds-card--inset ${c.resolved ? 'bi-dashboard-collab-panel-comentario-resuelto' : 'bi-dashboard-collab-panel-comentario-abierto'}`} key={c.id}>
                  <div className="bidacopa-fila-elemento">
                    <div className="u-flex1-min0">
                      <div className="bidacopa-texto-comentario">
                        {c.message}
                      </div>
                      <div className="bidacopa-nota-elemento">
                        <span>{c.author_name ?? t('bidashboardcollab.usuario')}</span>
                        {BLOQUES_DEL_PANEL[c.widget_id ?? ''] && <span>· {t(BLOQUES_DEL_PANEL[c.widget_id ?? ''])}</span>}
                        {c.created_at && <span>· {fmtDateTime(c.created_at)}</span>}
                        {c.resolved && <span className="chip-dato" style={chipColor('var(--success)')}>{t('bidashboardcollab.resuelto')}</span>}
                      </div>
                    </div>
                    {(() => {
                      const meGusta = (c.reactions ?? []).find(r => r.emoji === REACCION_ME_GUSTA)
                      return (
                        <Button
                          size="sm"
                          variant={meGusta?.mine ? 'secondary' : 'ghost'}
                          aria-label={t('bidashboardcollab.me_gusta')}
                          aria-pressed={!!meGusta?.mine}
                          title={t('bidashboardcollab.me_gusta')}
                          onClick={() => reactMutation.mutate(c.id)}
                          loading={reactMutation.isPending && reactMutation.variables === c.id}
                          icon={<ThumbsUp />}
                        >{meGusta?.count ? String(meGusta.count) : null}</Button>
                      )
                    })()}
                    {!c.resolved && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => resolveCommentMutation.mutate(c.id)}
                        loading={resolveCommentMutation.isPending && resolveCommentMutation.variables === c.id}
                        icon={<CheckCircle />}
                      >{t('alerts.resolve')}</Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Shared views */}
      {tab === 'views' && (
        <div>
          <div className="bidacopa-fieldlabel">{t('bidashboardcollab.guardar_vista_actual')}</div>
          <div className="bidacopa-fila-formulario">
            <Input aria-label={t('bidashboardcollab.nombre_de_la_vista_compartida')} type="text" placeholder={t('bidashboardcollab.nombre_de_la_vista_compartida')} value={viewName} onChange={e => setViewName(e.target.value)} onKeyDown={e => e.key === 'Enter' && viewName.trim() && saveViewMutation.mutate({ name: viewName.trim(), dashboard_key: dashboardKey, filters: {} })} />
            <Button
              onClick={() => viewName.trim() && saveViewMutation.mutate({ name: viewName.trim(), dashboard_key: dashboardKey, filters: {} })}
              disabled={!viewName.trim() || saveViewMutation.isPending}
              loading={saveViewMutation.isPending}
              icon={<Eye />}
            >{t('datagovernance.guardar_vista')}</Button>
          </div>

          {viewsLoading ? (
            <Cargando compacto />
          ) : views.length === 0 ? (
            <EmptyState icon={<Eye />} title={t('bidashboardcollab.sin_vistas')} />
          ) : (
            <div className="u-stack-6">
              {views.map(v => (
                <div key={v.id} className="ds-card ds-card--inset bidacopa-tarjeta-fila-ajustable">
                  <div className="u-flex1-min0">
                    <div className="u-text1-sm-600">{v.name}</div>
                    <div className="u-text3-xs-mt2">
                      {v.created_at && fmtDate(v.created_at)}
                      {v.created_by_name && ` · ${v.created_by_name}`}
                    </div>
                  </div>
                  <div className="u-row-center-8">
                    <span className="chip-dato" style={chipColor(v.active === false ? 'var(--text-3)' : 'var(--accent)')}>
                      {v.active === false ? t('bidashboardcollab.inactiva') : t('bidashboardcollab.activa')}
                    </span>
                    <Button size="sm" variant="secondary" icon={<Eye />} onClick={() => navigate(rutaDelPanel(bloqueDe(v.filters)))}>{t('common.open')}</Button>
                    <IconButton variante="caja" ariaLabel={t('settings_sections.editar_x', { nombre: v.name })} onClick={() => void renombrarVista(v)}><Pencil aria-hidden /></IconButton>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => toggleViewMutation.mutate({ id: v.id, active: !(v.active === false ? false : true) })}
                    >{v.active === false ? t('bidashboardcollab.activar') : t('bidashboardcollab.desactivar')}</Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Shares */}
      {tab === 'shares' && (
        <div>
          <div className="bidacopa-fieldlabel">{t('bidashboardcollab.compartir_con_un_usuario')}</div>
          <div className="bidacopa-fila-formulario-comentario">
            <UserSelect
              value={shareUserId}
              onChange={(id, user) => { setShareUserId(id); setShareUserName(user?.full_name || '') }}
              placeholder={t('bidashboardcollab.usuario')}
              className="bidacopa-inputbase2"
            />
            <Select suelto
              aria-label={t('bidashboardcollab.compartir_con_un_usuario')}
              value={sharePermission}
              onChange={e => setSharePermission(e.target.value)}
              className="bidacopa-inputbase4" placeholder={false}>
              {SHARE_PERMISSIONS.map(p => <option key={p.value} value={p.value}>{t(`bidashboardcollab.permiso_${p.value}`)}</option>)}
            </Select>
            <Button
              onClick={() => shareUserId.trim() && shareUserName.trim() && shareDashboardMutation.mutate({
                target_user_id: shareUserId.trim(),
                target_user_name: shareUserName.trim(),
                permission: sharePermission,
              })}
              disabled={!shareUserId.trim() || !shareUserName.trim() || shareDashboardMutation.isPending}
              loading={shareDashboardMutation.isPending}
              icon={<Share2 />}
            >{t('pagina_docs.compartir')}</Button>
          </div>

          {sharesLoading ? (
            <Cargando compacto />
          ) : shares.length === 0 ? (
            <EmptyState icon={<Share2 />} title={t('bidashboardcollab.sin_accesos_compartidos')} />
          ) : (
            <div className="u-stack-6">
              {shares.map(s => (
                <div key={s.id} className="ds-card ds-card--inset bidacopa-tarjeta-fila-ajustable">
                  <div className="u-flex1-min0">
                    <div className="u-text1-sm-600">
                      {s.user_name || t('legible.persona_no_disponible')}
                    </div>
                  </div>
                  <div className="u-row-center-8">
                    {s.permission === 'view' && <Lock size={12} className="bi-dashboard-collab-panel-icono-solo-lectura" />}
                    <span className="chip-dato" style={chipColor(PERMISSION_COLOR[s.permission] || 'var(--text-3)')}>
                      {t(`bidashboardcollab.permiso_${s.permission}`, s.permission)}
                    </span>
                    <IconButton variante="caja" tono="peligro" ariaLabel={t('bidashboardcollab.revocar_acceso')}
                      onClick={async () => {
                        if (await confirmar({ message: t('bidashboardcollab.revocar_acceso_de', { nombre: s.user_name || t('legible.persona_no_disponible') }), danger: true, confirmLabel: t('bidashboardcollab.revocar') })) {
                          revokeShareMutation.mutate(s.id)
                        }
                      }}
                    >
                      <Trash2 aria-hidden />
                    </IconButton>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Versions */}
      {tab === 'versions' && (
        <div>
          <div className="bidacopa-fieldlabel">{t('bidashboardcollab.historial_de_versiones_del_dashboard')}</div>
          {versionsLoading ? (
            <Cargando compacto />
          ) : versions.length === 0 ? (
            <EmptyState icon={<History />} title={t('bidashboardcollab.sin_versiones_guardadas')} description={t('bidashboardcollab.las_ediciones_del_dashboard_se_guardan_automaticamente')} />
          ) : (
            <div className="bidacopa-pila-compacta">
              {versions.map(v => (
                <div key={v.id} className="ds-card ds-card--inset bidacopa-tarjeta-extremos">
                  <div className="u-flex1-min0">
                    <div className="bidacopa-titulo-comentario">
                      <History size={12} className="bi-dashboard-collab-panel-icono-version" />
                      {t('bidashboardcollab.version')} {v.version}
                    </div>
                    {v.change_log && (
                      <div className="bidacopa-descripcion-panel">
                        {v.change_log}
                      </div>
                    )}
                    <div className="bidacopa-nota-comentario">
                      <Clock size={12} />
                      {v.created_at ? fmtDateTime(v.created_at) : ''}
                      {v.created_by_name && ` · ${v.created_by_name}`}
                    </div>
                  </div>
                  <Button size="sm" variant="ghost" icon={<Eye />} onClick={() => setVersionAbierta(v)}>{t('bidashboardcollab.ver_contenido')}</Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      if (await confirmar({ message: t('bidashboardcollab.restaurar_version_confirmar', { v: v.version }), confirmLabel: t('wiki.restaurar') })) {
                        restoreVersionMutation.mutate(v.id)
                      }
                    }}
                    loading={restoreVersionMutation.isPending && restoreVersionMutation.variables === v.id}
                  >{t('wiki.restaurar')}</Button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Notifications */}
      {tab === 'notifications' && (
        <div>
          <div className="bidacopa-cabecera-comentario">
            <div className="bidacopa-fieldlabel">{t('bidashboardcollab.notificaciones_de_colaboracion_no_leidas')}</div>
            <span className="chip-dato" style={chipColor('var(--accent)')}>{notifications.length}</span>
          </div>
          {notificationsLoading ? (
            <Cargando compacto />
          ) : notifications.length === 0 ? (
            <EmptyState icon={<Bell />} title={t('bidashboardcollab.sin_notificaciones_pendientes')} />
          ) : (
            <div className="bidacopa-pila-compacta">
              {notifications.map(n => (
                <div key={n.id} className="ds-card ds-card--inset bidacopa-tarjeta-comentario">
                  <div className="u-flex1-min0">
                    <div className="u-row-center-6">
                      <Bell size={12} className="bi-dashboard-collab-panel-icono-aviso" />
                      <span className="u-text1-sm-600">
                        {t(`bidashboardcollab.evento_${n.event_type}`, String(n.event_type || '').replace(/_/g, ' '))}
                      </span>
                    </div>
                    <div className="u-hint">
                      {n.created_at && fmtDateTime(n.created_at)}
                    </div>
                  </div>
                  <Button size="sm" variant="secondary" icon={<Eye />} onClick={() => abrirAviso(n.event_type)}>{t('common.open')}</Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => markNotificationReadMutation.mutate(n.id)}
                    loading={markNotificationReadMutation.isPending && markNotificationReadMutation.variables === n.id}
                    icon={<CheckCircle />}
                  >{t('bidashboardcollab.marcar_leida')}</Button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
      {versionAbierta && (
        <Modal open size="lg" title={`${t('bidashboardcollab.version')} ${versionAbierta.version}`} subtitle={versionAbierta.change_log} onClose={() => setVersionAbierta(null)}>
          <pre className="ds-codigo ds-codigo--bloque">{JSON.stringify(versionAbierta.config, null, 2)}</pre>
        </Modal>
      )}
    </Card>
  )
}
