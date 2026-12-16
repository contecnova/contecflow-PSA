/**
 * ChatAdminPage — administración collaboration (mockup 6.3 del documento).
 *
 * Pestañas: Retención · Bloqueo legal · Integraciones · Webhooks · Auditoría · Exportación legal
 */
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ShieldCheck, Scale, Plug, ScrollText, Webhook, Search, Plus, RefreshCcw, X, Download, ClipboardCopy, MessagesSquare, KeyRound,
  type LucideIcon,
} from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { collabApi } from '../services/collaborationApi'
import { apiUrl } from '../services/api'
import { useAppT } from '../i18n/AppLangContext'
import { Table, Button, Chip, Select, Tabs, Input, Textarea, Spinner, EstadoDeError, Badge, UserSelect } from '../components/ui'
import DateInput from '../components/ui/DateInput'
import PageShell from '../components/layout/PageShell'
import PageHeader from '../components/layout/PageHeader'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { POLL_FREQUENT_MS } from '../constants/timings'
import { CHAT_AUDIT_LIMIT } from '../constants/pagination'
import { downloadBlob, fmtDate, fmtDateTime } from '../utils/helpers'
import { usePropuestas } from '../hooks/useOrgSettings'
import { RuntimeGroupEditor, CLAVE_RETENCION_PROPUESTA_CHAT } from './settings-sections/SettingsAdvancedSections'
import { etiquetaDeAccion, etiquetaDeTipo, humanizar } from '../lib/legible'
import './ChatAdminPage.css'

type TabId = 'retention' | 'legal_hold' | 'integrations' | 'webhooks' | 'audit' | 'ediscovery'
type ButtonVariant = 'primary' | 'secondary' | 'danger'

type RetentionScope = 'workspace' | 'team' | 'channel'
type RetentionApplyTo = 'all' | 'messages' | 'attachments' | 'calls'
type IntegrationKind = 'jira' | 'github' | 'gitlab' | 'google_calendar' | 'microsoft_365' | 'service_desk' | 'nexus_ai' | 'custom_webhook'
/** Nombre visible de una integración (30-11-2026: nunca el código `google_calendar` a la vista). Marcas tal cual; las genéricas, traducidas. */
const NOMBRE_DE_MARCA: Record<string, string> = { jira: 'Jira', github: 'GitHub', gitlab: 'GitLab', google_calendar: 'Google Calendar', microsoft_365: 'Microsoft 365', nexus_ai: 'Nexus AI' }
function etiquetaDeIntegracion(t: (k: string) => string, kind?: string | null): string {
  if (!kind) return '—'
  if (kind === 'service_desk') return t('chat_admin.integracion_service_desk')
  if (kind === 'custom_webhook') return t('chat_admin.custom_webhook')
  return NOMBRE_DE_MARCA[kind] ?? humanizar(kind)
}
type WebhookDirection = 'incoming' | 'outgoing'

type RetentionPolicy = {
  id: string | number
  name: string
  scope: RetentionScope | string
  apply_to: RetentionApplyTo | string
  retention_months: number
  is_active?: boolean
}

type LegalHoldCase = {
  id: string | number
  case_reference: string
  description?: string
  is_active?: boolean
  started_at?: string
  ended_at?: string
}

type IntegrationItem = {
  id: string | number
  kind?: string
  name?: string
  is_enabled?: boolean
  /** PENDIENTE 24: `requiere_autorizar` lo pone el servidor cuando el proveedor ya no acepta el refresco. */
  config?: { requiere_autorizar?: boolean }
}

/** Clases que se conectan por OAuth (`app/services/collaboration/_integrations.py`, `PROVIDERS`). */
const CON_OAUTH = new Set(['jira', 'github', 'gitlab', 'google_calendar', 'microsoft_365'])

/** Abre la autorización del proveedor en otra pestaña (la ruta del servidor redirige al proveedor). */
function autorizar(id: string | number) {
  window.open(apiUrl(`/collaboration/integrations/${encodeURIComponent(String(id))}/oauth/start`), '_blank', 'noopener')
}

type WebhookItem = {
  id: string | number
  direction?: WebhookDirection | string
  name?: string
  url?: string
  secret_token?: string
}

type AuditEventItem = {
  id: string | number
  created_at?: string
  action?: string
  entity_type?: string
  entity_id?: string
  actor_user_id?: string
  entity_label?: string | null
  actor_name?: string | null
}

type AuditVerifyResult = {
  is_valid?: boolean
  total?: number
  chains?: number
  breaks?: unknown[]
}

type EdiscoveryExportResult = {
  total?: number
  [key: string]: unknown
}

type RetentionFormState = {
  name: string
  scope: RetentionScope
  retention_months: number
  apply_to: RetentionApplyTo
}

type LegalHoldFormState = {
  case_reference: string
  description: string
  custodios: Elegido[]
  canales: Elegido[]
}

type IntegrationFormState = {
  kind: IntegrationKind
  name: string
}

type WebhookFormState = {
  direction: WebhookDirection
  name: string
  url: string
  target_channel_id: string
}

type EdiscoveryFormState = {
  case_reference: string
  personas: Elegido[]
  keywords: string
  date_from: string
  date_to: string
}

type Elegido = { id: string; nombre: string }

/** Varios elegidos por su nombre: el selector añade y cada uno se quita con su aspa (16-12-2026: antes se pegaban identificadores). */
function Elegidos({ valor, onChange, children }: { valor: Elegido[]; onChange: (v: Elegido[]) => void; children: ReactNode }) {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  return (
    <div className="u-stack-6">
      {children}
      {valor.length > 0 && (
        <div className="u-wrap-8">
          {valor.map(x => <Chip key={x.id} onQuitar={() => onChange(valor.filter(y => y.id !== x.id))} etiquetaQuitar={t('chat_admin.quitar_de_la_lista', { nombre: x.nombre })}>{x.nombre}</Chip>)}
        </div>
      )}
    </div>
  )
}
const conUnoMas = (valor: Elegido[], id: string, nombre: string) => (id && !valor.some(x => x.id === id) ? [...valor, { id, nombre }] : valor)

function VariasPersonas({ label, valor, onChange }: { label: string; valor: Elegido[]; onChange: (v: Elegido[]) => void }) {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  return (
    <Elegidos valor={valor} onChange={onChange}>
      <UserSelect label={label} value="" placeholder={t('chat_admin.anadir_persona')} onChange={(id, u) => onChange(conUnoMas(valor, id, u?.full_name ?? ''))} />
    </Elegidos>
  )
}

/** Los canales del chat, con su nombre. */
function useCanales(): Elegido[] {
  const { data = [] } = useQuery<{ id: string; name: string }[]>({ queryKey: ['chat-admin', 'canales'], queryFn: () => collabApi.listChannels() as Promise<{ id: string; name: string }[]> })
  return data.map(c => ({ id: c.id, nombre: c.name }))
}

export default function ChatAdminPage(): JSX.Element {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const [tab, setTab] = useState<TabId>('retention')

  const TABS: Array<{ id: TabId; label: string; icon: LucideIcon }> = [
    { id: 'retention', label: t('chat_admin.tab_retention'), icon: ShieldCheck },
    { id: 'legal_hold', label: t('chat_admin.tab_legal_hold'), icon: Scale },
    { id: 'integrations', label: t('chat_admin.tab_integrations'), icon: Plug },
    { id: 'webhooks', label: t('chat_admin.tab_webhooks'), icon: Webhook },
    { id: 'audit', label: t('chat_admin.tab_audit'), icon: ScrollText },
    { id: 'ediscovery', label: t('chat_admin.tab_ediscovery'), icon: Search },
  ]

  return (
    // 24-11-2026 (paso 1): PageShell + PageHeader como todas (antes h1 a mano); en Configuración
    // la cabecera toma el título de la sección (GUIA §7.1).
    <PageShell>
      <PageHeader icon={<MessagesSquare />} title={t('chat_admin.title')} subtitle={t('chat_admin.subtitle')} showListExport={false} />

      <Tabs ariaLabel={t('chat_admin.title')} active={tab} onChange={id => setTab(id as TabId)}
        items={TABS.map(x => { const Icon = x.icon; return { id: x.id, label: x.label, icon: <Icon size={13} aria-hidden="true" /> } })} />

      {tab === 'retention' && <RetentionTab />}
      {tab === 'legal_hold' && <LegalHoldTab />}
      {tab === 'integrations' && <IntegrationsTab />}
      {tab === 'webhooks' && <WebhooksTab />}
      {tab === 'audit' && <AuditTab />}
      {tab === 'ediscovery' && <EdiscoveryTab />}
    </PageShell>
  )
}

function Card({ children }: { children: ReactNode }) {
  return <div className="ds-card cadm-card">{children}</div>
}

function Btn({
  children,
  onClick,
  variant = 'primary',
  icon: Icon,
  disabled,
}: {
  children: ReactNode
  onClick?: () => void
  variant?: ButtonVariant
  icon?: LucideIcon
  disabled?: boolean
}) {
  return (
    // Paso 4 (24-11-2026): el botón del kit (antes cadm-btn, que imitaba sus variantes).
    <Button variant={variant} icon={Icon ? <Icon aria-hidden="true" /> : undefined} onClick={onClick} disabled={disabled}>
      {children}
    </Button>
  )
}

const SCOPE_KEYS: Record<string, string> = {
  workspace: 'chat_admin.scope_workspace', team: 'chat_admin.scope_team', channel: 'chat_admin.scope_channel',
}
const APPLY_KEYS: Record<string, string> = {
  all: 'chat_admin.apply_all', messages: 'chat_admin.apply_messages',
  attachments: 'chat_admin.apply_attachments', calls: 'chat_admin.apply_calls',
}

function RetentionTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery<RetentionPolicy[]>({ queryKey: ['retention'], queryFn: () => collabApi.listRetention() as Promise<RetentionPolicy[]> })
  const data = q.data ?? []
  // 19-11-2026: los meses propuestos son el ajuste de la empresa (CHAT_RETENTION_PROPOSED_MONTHS,
  // antes 24 fijos), que el servidor ya deja dentro del mínimo de retención y del tope del chat.
  const propuestos = usePropuestas().chat_retention_proposed_months
  const vacio = (): RetentionFormState => ({ name: '', scope: 'workspace', retention_months: propuestos, apply_to: 'all' })
  const [form, setForm] = useState<RetentionFormState>(vacio)
  const [tocado, setTocado] = useState(false)
  // El ajuste llega después del primer pintado: se aplica mientras no se haya tocado el campo.
  useEffect(() => { if (!tocado) setForm(f => ({ ...f, retention_months: propuestos })) }, [propuestos, tocado])

  const create = useMutation({
    mutationFn: () => collabApi.createRetention(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['retention'] })
      toast.success(t('chat_admin.policy_created'))
      setForm(vacio())
      setTocado(false)
    },
  })
  const run = useMutation({
    mutationFn: () => collabApi.runRetention(),
    onSuccess: (d: { deleted?: number }) => toast.success(t('chat_admin.executed_purged', { deleted: d.deleted || 0 })),
  })

  return (
    <div className="cadm-split">
      <Card>
        <div className="cadm-card-head">
          <h3 className="cadm-h3">{t('chat_admin.retention_policies')}</h3>
          {/* 23-11-2026: la purga borra mensajes de forma irreversible: pide confirmación. */}
          <Btn variant="secondary" icon={RefreshCcw} onClick={() => openConfirmGlobal({
            title: t('chat_admin.confirm_purge_title'), message: t('chat_admin.confirm_purge_msg'),
            confirmLabel: t('chat_admin.run_sweep'), danger: true, onConfirm: () => run.mutate(),
          })}>{t('chat_admin.run_sweep')}</Btn>
        </div>
        {q.isLoading || q.isError ? <EstadoDeConsulta q={q} /> : data.length === 0 ? <Empty text={t('chat_admin.no_policies_hint')} /> : (
          <Table
            data={data}
            columns={[
              { key: 'name', label: t('chat_admin.col_name') },
              { key: 'scope', label: t('chat_admin.col_scope'), render: (_v, r) => SCOPE_KEYS[r.scope] ? t(SCOPE_KEYS[r.scope]) : r.scope },
              { key: 'apply_to', label: t('chat_admin.col_apply_to'), render: (_v, r) => APPLY_KEYS[r.apply_to] ? t(APPLY_KEYS[r.apply_to]) : r.apply_to },
              { key: 'retention_months', label: t('chat_admin.col_months') },
              { key: 'is_active', label: t('chat_admin.col_active'), render: (_v, r) => (r.is_active ? '✓' : '—') },
            ]}
          />
        )}
      </Card>
      <Card>
        <h4 className="cadm-h4">{t('chat_admin.new_policy')}</h4>
        <div className="u-stack-10">
          <div className="ui-rejilla-campos">
            <Input label={t('chat_admin.col_name')} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <Select label={t('chat_admin.col_scope')} placeholder={false} value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value as RetentionScope })}>
              <option value="workspace">{t('chat_admin.scope_workspace')}</option>
              <option value="team">{t('chat_admin.scope_team')}</option>
              <option value="channel">{t('chat_admin.scope_channel')}</option>
            </Select>
            <Select label={t('chat_admin.col_apply_to')} placeholder={false} value={form.apply_to} onChange={(e) => setForm({ ...form, apply_to: e.target.value as RetentionApplyTo })}>
              <option value="all">{t('chat_admin.apply_all')}</option>
              <option value="messages">{t('chat_admin.apply_messages')}</option>
              <option value="attachments">{t('chat_admin.apply_attachments')}</option>
              <option value="calls">{t('chat_admin.apply_calls')}</option>
            </Select>
            <Input label={t('chat_admin.retention_months_label')} type="number" min={1} max={120} value={form.retention_months} onChange={(e) => { setTocado(true); setForm({ ...form, retention_months: parseInt(e.target.value, 10) || propuestos }) }} />
          </div>
          <div className="u-actions-8"><Btn icon={Plus} onClick={() => create.mutate()} disabled={!form.name}>{t('chat_admin.create_policy')}</Btn></div>
        </div>
        <RuntimeGroupEditor groupId="audit" solo={[CLAVE_RETENCION_PROPUESTA_CHAT]} />
      </Card>
    </div>
  )
}

function LegalHoldTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery<LegalHoldCase[]>({ queryKey: ['legal-holds'], queryFn: () => collabApi.listLegalHolds() as Promise<LegalHoldCase[]> })
  const data = q.data ?? []
  const [form, setForm] = useState<LegalHoldFormState>({ case_reference: '', description: '', custodios: [], canales: [] })
  const canales = useCanales()
  const create = useMutation({
    mutationFn: () => collabApi.createLegalHold({
      case_reference: form.case_reference,
      description: form.description,
      custodian_user_ids: form.custodios.map(x => x.id),
      channel_ids: form.canales.map(x => x.id),
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['legal-holds'] })
      toast.success(t('chat_admin.hold_created'))
      setForm({ case_reference: '', description: '', custodios: [], canales: [] })
    },
  })
  const release = useMutation({
    mutationFn: (id: string | number) => collabApi.releaseLegalHold(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['legal-holds'] })
      toast.success(t('chat_admin.hold_released'))
    },
  })
  return (
    <div className="cadm-split">
      <Card>
        <h3 className="cadm-h3">{t('chat_admin.legal_hold_cases')} ({data.length})</h3>
        {q.isLoading || q.isError ? <EstadoDeConsulta q={q} /> : data.length === 0 ? <Empty text={t('chat_admin.no_holds')} /> : (
          <div className="u-stack-10">
            {data.map((h) => (
              <div key={h.id} className="ds-card ds-card--inset cadm-item">
                <div className="u-row-between">
                  <div>
                    <div className="cadm-item__name">{h.case_reference}</div>
                    <div className="u-text3-xs">{h.description}</div>
                  </div>
                  {h.is_active && <Btn variant="danger" icon={X} onClick={() => openConfirmGlobal({
                    title: t('chat_admin.confirm_release_title'), message: t('chat_admin.confirm_release_msg', { case: h.case_reference }),
                    confirmLabel: t('chat_admin.release'), danger: true, onConfirm: () => release.mutate(h.id),
                  })}>{t('chat_admin.release')}</Btn>}
                </div>
                <div className="cadm-item__meta">
                  {t('chat_admin.started_label')}: {fmtDate(h.started_at)} {h.ended_at && `· ${t('chat_admin.closed_label')}: ${fmtDate(h.ended_at)}`}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      <Card>
        <h4 className="cadm-h4">{t('chat_admin.new_case')}</h4>
        <div className="u-stack-10">
          <div className="ui-rejilla-campos">
            <Input label={t('chat_admin.case_reference_label')} value={form.case_reference} onChange={(e) => setForm({ ...form, case_reference: e.target.value })} placeholder={t('chat_admin.case_reference_placeholder')} />
            <Textarea label={t('chat_admin.description_label')} className="ui-rejilla-campos__ancho" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            <VariasPersonas label={t('chat_admin.custodians_label')} valor={form.custodios} onChange={v => setForm({ ...form, custodios: v })} />
            <Elegidos valor={form.canales} onChange={v => setForm({ ...form, canales: v })}>
              <Select label={t('chat_admin.channels_label')} value="" placeholder={t('chat_admin.anadir_canal')} options={canales.map(c => ({ value: c.id, label: c.nombre }))}
                onChange={e => setForm({ ...form, canales: conUnoMas(form.canales, e.target.value, canales.find(c => c.id === e.target.value)?.nombre ?? '') })} />
            </Elegidos>
          </div>
          <div className="u-actions-8"><Btn icon={Plus} onClick={() => create.mutate()} disabled={!form.case_reference}>{t('chat_admin.create_hold')}</Btn></div>
        </div>
      </Card>
    </div>
  )
}

function IntegrationsTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const qc = useQueryClient()
  const toast = useToast()
  // 23-11-2026 (04 A8): clave propia; `['integrations']` la compartía con otras pantallas con otra forma de datos.
  const q = useQuery<IntegrationItem[]>({ queryKey: ['chat-admin', 'integraciones'], queryFn: () => collabApi.listIntegrations() as Promise<IntegrationItem[]> })
  const data = q.data ?? []
  const [form, setForm] = useState<IntegrationFormState>({ kind: 'jira', name: '' })
  const create = useMutation({
    mutationFn: () => collabApi.createIntegration({ kind: form.kind, name: form.name, config: {} }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['chat-admin', 'integraciones'] })
      toast.success(t('chat_admin.integration_created'))
    },
  })
  const remove = useMutation({
    mutationFn: (id: string | number) => collabApi.deleteIntegration(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['chat-admin', 'integraciones'] })
      toast.success(t('chat_admin.deleted'))
    },
  })
  return (
    <div className="cadm-split">
      <Card>
        <h3 className="cadm-h3">{t('chat_admin.integrations')} ({data.length})</h3>
        {q.isLoading || q.isError ? <EstadoDeConsulta q={q} /> : data.length === 0 ? <Empty text={t('chat_admin.no_integrations')} /> : (
          <div className="u-stack-10">
            {data.map((it) => (
              <div key={it.id} className="ds-card ds-card--inset cadm-item cadm-item--row">
                <div>
                  <div className="cadm-item__name">{it.name}</div>
                  <div className="u-text3-xs">{etiquetaDeIntegracion(t, it.kind)}{!it.is_enabled && ` · ${t('chat_admin.disabled')}`}</div>
                  {it.config?.requiere_autorizar && <Badge tono="warning">{t('chat_admin.requiere_autorizar')}</Badge>}
                </div>
                {CON_OAUTH.has(String(it.kind)) && (
                  <Btn variant="secondary" icon={KeyRound} onClick={() => autorizar(it.id)}>{t('chat_admin.autorizar')}</Btn>
                )}
                <Btn variant="danger" icon={X} onClick={() => openConfirmGlobal({
                  title: t('chat_admin.confirm_delete_integration_title'), message: t('chat_admin.confirm_delete_integration_msg', { name: it.name ?? '' }),
                  confirmLabel: t('chat_admin.delete'), danger: true, onConfirm: () => remove.mutate(it.id),
                })}>{t('chat_admin.delete')}</Btn>
              </div>
            ))}
          </div>
        )}
      </Card>
      <Card>
        <h4 className="cadm-h4">{t('chat_admin.connect_integration')}</h4>
        <div className="u-stack-10">
          <div className="ui-rejilla-campos">
            <Select label={t('chat_admin.kind_label')} placeholder={false} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as IntegrationKind })}>
              <option value="jira">Jira</option>
              <option value="github">GitHub</option>
              <option value="gitlab">GitLab</option>
              <option value="google_calendar">Google Calendar</option>
              <option value="microsoft_365">Microsoft 365</option>
              <option value="service_desk">{t('chat_admin.integracion_service_desk')}</option>
              <option value="nexus_ai">Nexus AI</option>
              <option value="custom_webhook">{t('chat_admin.custom_webhook')}</option>
            </Select>
            <Input label={t('chat_admin.col_name')} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="u-actions-8"><Btn icon={Plus} onClick={() => create.mutate()} disabled={!form.name}>{t('chat_admin.create')}</Btn></div>
        </div>
      </Card>
    </div>
  )
}

function WebhooksTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const qc = useQueryClient()
  const toast = useToast()
  // 23-11-2026: clave con prefijo de módulo (antes ['webhooks'], genérica; medido: sin colisión real).
  const q = useQuery<WebhookItem[]>({ queryKey: ['chat-admin', 'webhooks'], queryFn: () => collabApi.listWebhooks() as Promise<WebhookItem[]> })
  const data = q.data ?? []
  // El secreto solo llega entero en la respuesta del alta: se enseña una vez y no se guarda.
  const [recienCreado, setRecienCreado] = useState<WebhookItem | null>(null)
  const copiar = (texto: string) => navigator.clipboard.writeText(texto)
    .then(() => toast.success(t('chat_admin.webhook_copiado')), () => toast.error(t('chat_admin.webhook_error_copiar')))
  const [form, setForm] = useState<WebhookFormState>({ direction: 'incoming', name: '', url: '', target_channel_id: '' })
  const canales = useCanales()
  const create = useMutation({
    mutationFn: () => collabApi.createWebhook({
      direction: form.direction,
      name: form.name,
      url: form.url || null,
      target_channel_id: form.target_channel_id || null,
      events: [],
    }),
    onSuccess: (creado) => {
      setRecienCreado(creado as WebhookItem)
      qc.invalidateQueries({ queryKey: ['chat-admin', 'webhooks'] })
      toast.success(t('chat_admin.webhook_created'))
    },
  })
  return (
    <div className="cadm-split">
      <Card>
        <h3 className="cadm-h3">{t('chat_admin.tab_webhooks')} ({data.length})</h3>
        {recienCreado?.secret_token && (
          <div className="cadm-secreto" role="status">
            <div className="cadm-item__name">{t('chat_admin.webhook_secreto_una_vez', { nombre: recienCreado.name ?? '' })}</div>
            <code className="cadm-item__url">{`POST ${apiUrl(`/collaboration/webhooks/incoming/${recienCreado.secret_token}`)}`}</code>
            <div className="u-row-center-6">
              <Btn icon={ClipboardCopy} onClick={() => copiar(apiUrl(`/collaboration/webhooks/incoming/${recienCreado.secret_token}`))}>{t('chat_admin.webhook_copiar_url')}</Btn>
              <Btn variant="secondary" icon={X} onClick={() => setRecienCreado(null)}>{t('chat_admin.webhook_ya_lo_guarde')}</Btn>
            </div>
          </div>
        )}
        {q.isLoading || q.isError ? <EstadoDeConsulta q={q} /> : data.length === 0 ? <Empty text={t('chat_admin.no_webhooks')} /> : (
          <div className="u-stack-10">
            {data.map((w) => (
              <div key={w.id} className="ds-card ds-card--inset cadm-item">
                <div className="cadm-item__name">{w.name} <span className="u-text3-xs">({w.direction === 'incoming' ? t('chat_admin.direction_in_short') : w.direction === 'outgoing' ? t('chat_admin.direction_out_short') : w.direction})</span></div>
                <div className="cadm-item__url">
                  {w.direction === 'incoming'
                    ? `POST ${apiUrl('/collaboration/webhooks/incoming/')}${w.secret_token ?? '••••'} · ${t('chat_admin.webhook_secreto_oculto')}`
                    : (w.url || '—')}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      <Card>
        <h4 className="cadm-h4">{t('chat_admin.new_webhook')}</h4>
        <div className="u-stack-10">
          <div className="ui-rejilla-campos">
            <Select label={t('chat_admin.direction_label')} placeholder={false} value={form.direction} onChange={(e) => setForm({ ...form, direction: e.target.value as WebhookDirection })}>
              <option value="incoming">{t('chat_admin.direction_incoming')}</option>
              {/* Auditoría 22-11-2026: los salientes del chat no se entregaban; se retiran
                  (los avisos a URL externa: Integraciones → Webhooks de la empresa). */}
            </Select>
            <Input label={t('chat_admin.col_name')} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            {form.direction === 'outgoing' && <Input label={t('chat_admin.target_url_label')} value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />}
            <Select label={t('chat_admin.target_channel_label')} value={form.target_channel_id} placeholder={t('chat_admin.elige_canal')} options={canales.map(c => ({ value: c.id, label: c.nombre }))} onChange={(e) => setForm({ ...form, target_channel_id: e.target.value })} />
          </div>
          <div className="u-actions-8"><Btn icon={Plus} onClick={() => create.mutate()} disabled={!form.name}>{t('chat_admin.create')}</Btn></div>
        </div>
      </Card>
    </div>
  )
}

function AuditTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const q = useQuery<AuditEventItem[]>({ queryKey: ['chat-admin', 'auditoria'], queryFn: () => collabApi.listAudit(CHAT_AUDIT_LIMIT) as Promise<AuditEventItem[]>, refetchInterval: POLL_FREQUENT_MS })
  const data = q.data ?? []
  const verify = useMutation<AuditVerifyResult>({
    mutationFn: () => collabApi.verifyAudit() as Promise<AuditVerifyResult>,
  })
  return (
    <Card>
      <div className="cadm-card-head">
        <h3 className="cadm-h3">{t('chat_admin.audit_events')} ({data.length})</h3>
        <Btn variant="secondary" icon={ShieldCheck} onClick={() => verify.mutate()}>{t('chat_admin.verify_chain')}</Btn>
      </div>
      {verify.data && (
        <div role="status" className={`cadm-verify ${verify.data.is_valid ? 'cadm-verify--ok' : 'cadm-verify--broken'}`}>
          {verify.data.is_valid
            ? t('chat_admin.chain_ok', { total: verify.data.total || 0, chains: verify.data.chains || 0 })
            : t('chat_admin.chain_broken', { breaks: verify.data.breaks?.length || 0 })}
        </div>
      )}
      {q.isLoading || q.isError ? <EstadoDeConsulta q={q} /> : <Table
        data={data}
        columns={[
          { key: 'created_at', label: t('chat_admin.col_date'), render: (_v, e) => <span className="cadm-mono-xs">{fmtDateTime(e.created_at)}</span> },
          // Sin ids a la vista (30-11-2026): acción y tipo traducidos; entidad y persona por su nombre.
          { key: 'action', label: t('chat_admin.col_action'), render: (_v, e) => etiquetaDeAccion(t, e.action) },
          { key: 'entity_type', label: t('chat_admin.col_type'), render: (_v, e) => etiquetaDeTipo(t, e.entity_type) },
          { key: 'entity_label', label: t('chat_admin.col_entity'), render: (_v, e) => <span className="u-xs">{e.entity_label || (e.entity_id ? t('legible.elemento_no_disponible') : '—')}</span> },
          { key: 'actor_name', label: t('chat_admin.col_actor'), render: (_v, e) => <span className="u-xs">{e.actor_name || (e.actor_user_id ? t('legible.persona_no_disponible') : '—')}</span> },
        ]}
      />}
    </Card>
  )
}

function EdiscoveryTab() {
  const t = useAppT() as (key: string, params?: Record<string, unknown>) => string
  const toast = useToast()
  const [form, setForm] = useState<EdiscoveryFormState>({ case_reference: '', personas: [], keywords: '', date_from: '', date_to: '' })
  const exp = useMutation<EdiscoveryExportResult>({
    mutationFn: () => collabApi.ediscoveryExport({
      case_reference: form.case_reference || null,
      user_ids: form.personas.map(x => x.id),
      keywords: form.keywords.split(',').map((s) => s.trim()).filter(Boolean),
      date_from: form.date_from || null,
      date_to: form.date_to || null,
      include_attachments: true,
    }) as Promise<EdiscoveryExportResult>,
    onSuccess: (data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      downloadBlob(blob, `ediscovery_${form.case_reference || 'export'}_${Date.now()}.json`)
      toast.success(t('chat_admin.exported_messages', { total: data.total || 0 }))
    },
  })
  return (
    <Card>
      <h3 className="cadm-h3">{t('chat_admin.ediscovery_title')}</h3>
      <div className="ui-rejilla-campos">
        <Input label={t('chat_admin.case_short_label')} value={form.case_reference} onChange={(e) => setForm({ ...form, case_reference: e.target.value })} />
        <VariasPersonas label={t('chat_admin.personas_export_label')} valor={form.personas} onChange={v => setForm({ ...form, personas: v })} />
        <Input label={t('chat_admin.keywords_label')} value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} />
        <DateInput label={t('chat_admin.from_label')} withTime value={form.date_from} onChange={(e) => setForm({ ...form, date_from: e.target.value })} />
        <DateInput label={t('chat_admin.to_label')} withTime value={form.date_to} onChange={(e) => setForm({ ...form, date_to: e.target.value })} />
      </div>
      <Btn icon={Download} onClick={() => exp.mutate()} disabled={exp.isPending}>{exp.isPending ? t('chat_admin.exporting') : t('chat_admin.export_json')}</Btn>
    </Card>
  )
}


function Empty({ text }: { text: string }) {
  return <div className="cadm-empty">{text}</div>
}

/** Carga / error de una consulta (auditoría 23-11-2026, 04 A5: las 6 consultas no tenían ninguno de los dos). */
function EstadoDeConsulta({ q }: { q: { isLoading: boolean; isError: boolean; error: unknown; refetch: () => unknown } }) {
  if (q.isError) return <EstadoDeError error={q.error} onReintentar={() => { void q.refetch() }} />
  if (q.isLoading) return <Spinner />
  return null
}
