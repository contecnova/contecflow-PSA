/**
 * DeveloperPortalPage — Manage OAuth2 applications
 */
import { useState, useId } from 'react'
import type { ChangeEvent } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { developerAppsApi, apiUrl, apiUrlAbsoluta } from '../services/api'
import type { AplicacionOAuth, SecretoRotado } from '../services/api/tipos-plataforma'
import { Button, Modal, EmptyState, Spinner, StatusBadge, Pulsable, useErroresDeCampo, Input, Textarea } from '../components/ui'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertTriangle, AppWindow, Code2, Copy, Plus, RotateCw } from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { useAppT } from '../i18n/AppLangContext'
import { extractErr } from '../utils/helpers'
import { openConfirmGlobal } from '../context/ConfirmContext'
import './DeveloperPortalPage.css'

interface AppFormState {
  name: string
  description: string
  homepage_url: string
  redirect_uris: string
  scopes: string[]
}


// Los de app/core/credenciales_delegadas.py (ALCANCES_VALIDOS); faltaba `expenses`.
const AVAILABLE_SCOPES = ['read', 'write', 'projects', 'tasks', 'timesheets', 'billing', 'expenses', 'admin']

function AppModal({ app, onClose }: { app?: AplicacionOAuth | null; onClose: () => void }) {
  const idCampo = useId()
  const qc = useQueryClient()
  const toast = useToast()
  const t = useAppT()
  const isEdit = !!app

  const [f, setF] = useState<AppFormState>({
    name: app?.name || '',
    description: app?.description || '',
    homepage_url: app?.homepage_url || '',
    redirect_uris: app?.redirect_uris?.join('\n') || '',
    scopes: app?.scopes || ['read'],
  })
  const [newSecret, setNewSecret] = useState<SecretoRotado | null>(null)

  const set = (k: keyof AppFormState) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF((p) => ({ ...p, [k]: e.target.value }))
  const toggleScope = (s: string) => setF(p => ({
    ...p,
    scopes: p.scopes.includes(s) ? p.scopes.filter(x => x !== s) : [...p.scopes, s],
  }))

  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (data: AppFormState) => {
      const payload = { ...data, redirect_uris: data.redirect_uris.split('\n').map(u => u.trim()).filter(Boolean) }
      return isEdit
        ? developerAppsApi.update(app.id, payload).then(r => r.data)
        : developerAppsApi.create(payload).then(r => r.data)
    },
    onSuccess: (saved: AplicacionOAuth) => {
      qc.invalidateQueries({ queryKey: ['developer-apps'] })
      toast.success(isEdit ? t('developer.app_updated') : t('developer.app_created'))
      if (saved.client_secret) {
        setNewSecret({ client_id: saved.client_id, client_secret: saved.client_secret })
      } else {
        onClose()
      }
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('developer.app_saved_error'))) },
  })

  if (newSecret) return (
    <Modal open title={t('developer.app_created')} onClose={onClose}>
      <div className="u-stack-16">
        <div className="devp-card">
          <p className="devp-text">
            <AlertTriangle size={14} aria-hidden /> {t('developer.secret_warning')}
          </p>
          <div className="u-mb-10">
            <label className="developer-portal-page-etiqueta-credencial">{t('developer.client_id')}</label>
            <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-secreto">{newSecret.client_id}</code>
          </div>
          <div>
            <label className="developer-portal-page-etiqueta-credencial">{t('developer.client_secret')}</label>
            <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-secreto">{newSecret.client_secret}</code>
          </div>
        </div>
        <Button onClick={onClose}>{t('developer.got_it')}</Button>
      </div>
    </Modal>
  )

  return (
    <Modal open title={isEdit ? t('developer.edit_app', { name: app.name }) : t('developer.new_oauth_app')} onClose={onClose}>
      <div className="u-stack-14">
        <div>
          <Input label={t('developer.app_name_label')} id={`${idCampo}-1`} value={f.name} onChange={set('name')} placeholder={t('developer.app_name_placeholder')} />{msg('name')}
        </div>
        <div>
          <Textarea label={t('developer.app_description_label')} id={`${idCampo}-2`} value={f.description} onChange={set('description')} rows={2} />{msg('description')}
        </div>
        <div>
          <Input label={t('developer.app_homepage_label')} id={`${idCampo}-3`} value={f.homepage_url} onChange={set('homepage_url')} placeholder={t('developer.app_homepage_placeholder')} />{msg('homepage_url')}
        </div>
        <div>
          <Textarea label={t('developer.app_redirect_label')} id={`${idCampo}-4`} value={f.redirect_uris} onChange={set('redirect_uris')} rows={3} placeholder={t('developer.app_redirect_placeholder')} inputClassName="ds-codigo" />{msg('redirect_uris')}
        </div>
        <div>
          <label className="developer-portal-page-etiqueta-campo">{t('developer.app_scopes_label')}</label>
          <div className="u-wrap-8">
            {AVAILABLE_SCOPES.map(s => (
              <Pulsable type="button" key={s} aria-pressed={f.scopes.includes(s)} onClick={() => toggleScope(s)} className={`devp-btn developer-portal-page-boton-redondeado developer-portal-page-ambito${f.scopes.includes(s) ? ' developer-portal-page-ambito--activo' : ''}`}>{t(`developer.scope_${s}`)}</Pulsable>
            ))}
          </div>
        </div>
        <div className="devp-row">
          <Button variant="secondary" onClick={onClose}>{t('developer.cancel_btn')}</Button>
          <Button onClick={() => mutate(f)} disabled={isPending || !f.name || f.scopes.length === 0} loading={isPending}>
            {isEdit ? t('developer.save_btn') : t('developer.create_btn')}
          </Button>
        </div>
      </div>
    </Modal>
  )
}

function AppDetail({ app, onClose, onRotated }: { app: AplicacionOAuth; onClose: () => void; onRotated: (data: SecretoRotado) => void }) {
  const toast = useToast()
  const t = useAppT()
  const { mutate: rotate, isPending: rotating } = useMutation({
    mutationFn: () => developerAppsApi.rotateSecret(app.id).then(r => r.data),
    onSuccess: (data: SecretoRotado) => onRotated(data),
    onError: (e: unknown) => toast.error(extractErr(e, t('developer.secret_rotated_error'))),
  })

  const copy = (text?: string) => {
    if (!text) return
    // 23-11-2026: el aviso de éxito solo si de verdad copió (antes se avisaba aunque el navegador lo denegara).
    navigator.clipboard.writeText(text).then(
      () => toast.success(t('developer.copied')),
      () => toast.error(t('developer.copy_failed')),
    )
  }

  return (
    <Modal open title={t('developer.credentials_modal_title', { name: app.name })} onClose={onClose}>
      <div className="u-stack-16">
        <div>
          <label className="developer-portal-page-etiqueta-campo">{t('developer.client_id')}</label>
          <div className="u-row-center-8">
            <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-clave">{app.client_id}</code>
            <Button variant="secondary" icon={<Copy />} onClick={() => copy(app.client_id)} className="developer-portal-page-icono-copiar">{t('developer.copy_btn')}</Button>
          </div>
        </div>
        <div>
          <label className="developer-portal-page-etiqueta-campo">{t('developer.client_secret')}</label>
          <p className="devp-text-2">{t('developer.secret_not_shown')}</p>
          <Button variant="secondary" icon={<RotateCw />} onClick={() => openConfirmGlobal({
            title: t('developer.rotate_confirm_title'),
            message: t('developer.rotate_confirm_message'),
            onConfirm: () => rotate(),
          })} loading={rotating}>
            {t('developer.rotate_secret_btn')}
          </Button>
        </div>
        <div>
          <label className="developer-portal-page-etiqueta-campo">{t('developer.token_endpoint')}</label>
          <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-secreto">{apiUrlAbsoluta('/developer/token')}</code>
        </div>
        <div>
          <label className="developer-portal-page-etiqueta-campo">{t('developer.userinfo_endpoint')}</label>
          <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-secreto">{apiUrlAbsoluta('/developer/userinfo')}</code>
        </div>
        <div className="devp-card-2">
          <strong>{t('developer.client_credentials_example')}</strong>
          <pre className="ds-codigo ds-codigo--bloque devp-box">{`POST ${apiUrl('/developer/token')}
Content-Type: application/json

{
  "grant_type": "client_credentials",
  "client_id": "${app.client_id}",
  "client_secret": "<tu_secreto>",
  "scope": "${app.scopes?.join(' ') || 'read'}"
}`}</pre>
        </div>
      </div>
    </Modal>
  )
}

export default function DeveloperPortalPage(): JSX.Element {
  const toast = useToast()
  const t = useAppT()
  const qc = useQueryClient()
  const [showCreate, setShowCreate] = useState(false)
  const [editing, setEditing] = useState<AplicacionOAuth | null>(null)
  const [viewCreds, setViewCreds] = useState<AplicacionOAuth | null>(null)
  const [rotatedSecret, setRotatedSecret] = useState<SecretoRotado | null>(null)

  const { data: apps = [], isLoading } = useQuery({
    queryKey: ['developer-apps'],
    queryFn: () => developerAppsApi.list().then(r => r.data),
  })

  const { mutate: deleteApp } = useMutation({
    mutationFn: (id: string | number) => developerAppsApi.delete(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['developer-apps'] }); toast.success(t('developer.app_deleted')) },
    onError: (e: unknown) => toast.error(extractErr(e, t('developer.app_delete_error'))),
  })

  return (
    <PageShell>
      <PageHeader
        icon={<Code2 />}
        title={t('nav.developer_portal')}
        subtitle={t('developer.portal_subtitle')}
        actions={<Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('developer.new_app_btn')}</Button>}
        showListExport={apps.length > 0}
        exportTargetSelector='[data-export-table="developer-apps-list"]'
        exportFilePrefix='developer_apps'
      />

      {isLoading ? <Spinner /> : apps.length === 0 ? (
        <EmptyState
          icon={<AppWindow />}
          title={t('developer.no_apps')}
          description={t('developer.no_apps_subtitle')}
          action={<Button icon={<Plus />} onClick={() => setShowCreate(true)}>{t('developer.new_app_btn')}</Button>}
        />
      ) : (
        <div data-export-table="developer-apps-list" className="devp-grid">
          {apps.map(app => (
            <div key={app.id} className="ds-card">
              <div className="devp-row-2">
                <div className="devp-box-2">{app.name}</div>
                <StatusBadge kind={app.is_active ? 'success' : 'neutral'}>{app.is_active ? t('developer.app_card_active') : t('developer.app_card_inactive')}</StatusBadge>
              </div>
              {app.description && <p className="devp-text-3">{app.description}</p>}
              <div className="u-mb-10">
                <div className="devp-box-3">{t('developer.client_id')}</div>
                <code className="ds-codigo u-text2-mono-xs">{app.client_id}</code>
              </div>
              <div className="devp-row-3">
                {app.scopes?.map(s => (
                  <span key={s} className="devp-card-4">{AVAILABLE_SCOPES.includes(s) ? t(`developer.scope_${s}`) : s}</span>
                ))}
              </div>
              <div className="u-wrap-8">
                <Button variant="secondary" size="sm" onClick={() => setViewCreds(app)} className="developer-portal-page-boton-texto">{t('developer.credentials_btn')}</Button>
                <Button variant="secondary" size="sm" onClick={() => setEditing(app)} className="developer-portal-page-boton-texto">{t('developer.edit_btn')}</Button>
                <Button variant="danger" size="sm" className="developer-portal-page-boton-texto" onClick={() =>
                  openConfirmGlobal({ title: t('developer.delete_app_title'), message: t('developer.delete_app_confirm', { name: app.name }), onConfirm: () => deleteApp(app.id) })
                }>{t('developer.delete_btn')}</Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && <AppModal onClose={() => setShowCreate(false)} />}
      {editing   && <AppModal app={editing} onClose={() => setEditing(null)} />}
      {viewCreds && !rotatedSecret && (
        <AppDetail app={viewCreds} onClose={() => setViewCreds(null)} onRotated={(d) => setRotatedSecret(d)} />
      )}
      {rotatedSecret && (
        <Modal open title={t('developer.new_secret_generated')} onClose={() => { setRotatedSecret(null); setViewCreds(null) }} size="sm">
          <div className="u-stack-12">
            <div className="devp-card-5">
              <p className="devp-text-4">
                <AlertTriangle size={14} aria-hidden /> {t('developer.save_new_secret')}
              </p>
              <label className="developer-portal-page-etiqueta-credencial">{t('developer.client_secret')}</label>
              <code className="ds-codigo ds-card ds-card--inset developer-portal-page-valor-secreto">{rotatedSecret.client_secret}</code>
            </div>
            <Button onClick={() => { setRotatedSecret(null); setViewCreds(null) }}>{t('developer.understood_btn')}</Button>
          </div>
        </Modal>
      )}
    </PageShell>
  )
}
