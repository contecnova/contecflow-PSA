/**
 * ESignPage — Electronic signature management dashboard
 * Lists all envelopes, allows creating signature requests on documents.
 */

import { useAppLang } from '../i18n/AppLangContext'
import { ChangeEvent, useState, useId } from 'react'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useAuth } from '../context/AuthContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { documentsApi, solicitudesDeFirmaApi } from '../services/api'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, FileSignature, PenLine, Plus, X, XCircle } from 'lucide-react'
import { AvisoDeConfiguracion, Button, Spinner, EmptyState, Modal, PieDeModal, KpiCard, IconButton, Select, TablaSimple, Input, Textarea, EstadoDeError } from '../components/ui'
import { useAppT } from '../i18n/AppLangContext'
import { extractErr, fmtDate } from '../utils/helpers'
import { sanitizeUrl } from '../utils/security'
import StatusBadge from '../components/ui/StatusBadge'
import type { StatusBadgeKind } from '../components/ui/StatusBadge'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'
import { DatosDeFicha } from '../components/ui/FichaLateral'
import { useToast } from '../context/ToastContext'
import './ESignPage.css'

type EnvelopeStatus = 'draft' | 'sent' | 'delivered' | 'completed' | 'declined' | 'voided' | 'error'

type StatusColor = {
  kind: StatusBadgeKind
  key: string
}

// 23-11-2026 (C1 del 04): los ids son UUID (texto), no números.
type Signer = {
  id: string
  name: string
  email: string
  routing_order: number
  signed?: boolean
  signed_at?: string | null
}

type Envelope = {
  id: string
  document_id?: string
  document_title?: string | null
  completed_at?: string | null
  created_at?: string | null
  subject?: string
  message?: string
  provider: 'manual' | 'docusign' | 'adobe_sign' | string
  status: EnvelopeStatus | string
  signers?: Signer[]
  sent_at?: string | null
  expires_at?: string | null
  signing_url?: string | null
}

type ESignStats = {
  total: number
  completed: number
  pending: number
  declined: number
  providers?: {
    docusign_configured?: boolean
    adobe_configured?: boolean
  }
}

type CreateSigner = {
  name: string
  email: string
  routing_order: number
}

type CreateEnvelopeForm = {
  document_id: string
  subject: string
  message: string
  provider: 'manual' | 'docusign' | 'adobe_sign'
  expires_days: number
}


const STATUS_COLORS: Record<EnvelopeStatus, StatusColor> = {
  draft:     { kind: 'neutral', key: 'esign.status_draft' },
  sent:      { kind: 'accent',  key: 'esign.status_sent' },
  delivered: { kind: 'accent',  key: 'esign.status_delivered' },
  completed: { kind: 'success', key: 'esign.status_completed' },
  declined:  { kind: 'danger',  key: 'esign.status_declined' },
  voided:    { kind: 'neutral', key: 'esign.status_voided' },
  error:     { kind: 'warning', key: 'esign.status_error' },
}

function isEnvelopeStatus(value: string): value is EnvelopeStatus {
  return value in STATUS_COLORS
}

function StatusPill({ status }: { status: string }) {
  const t = useAppT()
  const s = isEnvelopeStatus(status) ? STATUS_COLORS[status] : STATUS_COLORS.draft
  return (
    <StatusBadge kind={s.kind}>{t(s.key)}</StatusBadge>
  )
}


function CreateEnvelopeModal({ onClose, onCreated }: { onClose: () => void; onCreated: (envelope: Envelope) => void }) {
  const idCampo = useId()
  const t = useAppT()
  const [form, setForm] = useState<CreateEnvelopeForm>({
    document_id: '',
    subject: '',
    message: '',
    provider: 'manual',
    expires_days: 7,
  })
  const [signers, setSigners] = useState<CreateSigner[]>([{ name: '', email: '', routing_order: 1 }])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const setField = <K extends keyof CreateEnvelopeForm>(k: K) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const value = k === 'expires_days' ? Number(e.target.value) : e.target.value
    setForm(f => ({ ...f, [k]: value as CreateEnvelopeForm[K] }))
  }
  const setSigner = <K extends keyof CreateSigner>(i: number, k: K, v: CreateSigner[K]) => setSigners(s => s.map((x, idx) => idx === i ? { ...x, [k]: v } : x))
  const addSigner = () => setSigners(s => [...s, { name: '', email: '', routing_order: s.length + 1 }])
  const removeSigner = (i: number) => setSigners(s => s.filter((_, idx) => idx !== i))

  const { data: documents = [] } = useQuery({
    queryKey: ['documents-list'],
    queryFn: () => documentsApi.list({}).then(r => r.data),
  })

  const submit = async () => {
    if (!form.document_id || !form.subject || signers.some(s => !s.name || !s.email)) {
      setError(t('esign.error_required_fields'))
      return
    }
    setSaving(true)
    setError('')
    try {
      const res = await solicitudesDeFirmaApi.crear<Envelope>({ ...form, expires_days: Number(form.expires_days), signers })
      onCreated(res.data)
      onClose()
    } catch (e: unknown) {
      setError(extractErr(e, t('esign.error_create')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal open title={t('esign.create_title')} onClose={onClose}>
      <div className="u-stack-14">
        <Select label={t('esign.document')} placeholder={false} id={`${idCampo}-1`} value={form.document_id} onChange={setField('document_id')}>
            <option value="">{t('esign.select_document')}</option>
            {documents.map(d => <option key={d.id} value={d.id}>{d.title}</option>)}
          </Select>
        <Input label={t('esign.subject')} id={`${idCampo}-2`} value={form.subject} onChange={setField('subject')} placeholder={t('esign.subject_ph')} />
        <Textarea label={t('esign.message')} id={`${idCampo}-3`} value={form.message} onChange={setField('message')} rows={2} placeholder={t('esign.message_ph')} />
        <div className="u-wrap-10">
          <div className="esign-box">
            <Select label={t('esign.provider')} placeholder={false} id={`${idCampo}-4`} value={form.provider} onChange={setField('provider')}>
              <option value="manual">{t('esign.provider_manual')}</option>
              <option value="docusign">DocuSign</option>
              <option value="adobe_sign">Adobe Sign</option>
            </Select>
          </div>
          <div className="esign-imagen-firma">
            <Input label={t('esign.valid_days')} id={`${idCampo}-5`} type="number" value={form.expires_days} onChange={setField('expires_days')} min={1} max={30} />
          </div>
        </div>

        <div>
          <div className="esign-row">
            <label className="esign-page-etiqueta-firmantes">{t('esign.signers')}</label>
            <Button size="sm" variant="ghost" icon={<Plus />} onClick={addSigner}>{t('esign.add_signer')}</Button>
          </div>
          {signers.map((s, i: number) => (
            <div key={i} className="esign-fila-firmante">
              <Input aria-label={t('esign.signer_name_ph')} value={s.name} onChange={e => setSigner(i, 'name', e.target.value)}
                placeholder={t('esign.signer_name_ph')} className="esign-page-campo-firmante" />
              <Input aria-label={t('esign.signer_email_ph')} value={s.email} onChange={e => setSigner(i, 'email', e.target.value)}
                placeholder={t('esign.signer_email_ph')} type="email" className="esign-page-campo-firmante" />
              <Input aria-label={t('esign.signer_order_ph')} value={s.routing_order} onChange={e => setSigner(i, 'routing_order', Number(e.target.value))}
                type="number" min={1} className="esign-page-campo-orden" title={t('esign.signer_order_ph')} />
              {signers.length > 1 && (
                <IconButton className="esign-quitar" ariaLabel={t('esign.cancel')} onClick={() => removeSigner(i)}><X size={14} aria-hidden /></IconButton>
              )}
            </div>
          ))}
        </div>

        {error && <div className="esign-aviso-error esign-aviso"><AlertTriangle size={14} aria-hidden /> {error}</div>}

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('esign.cancel')}</Button>
          <Button onClick={submit} loading={saving}>{saving ? t('esign.creating') : t('esign.request_signature')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}


export default function ESignPage(): JSX.Element {
  const t = useAppT()
  const [creating, setCreating]   = useState(false)
  // 15-12-2026: lo que la API reserva no se ofrece (antes el botón salía para todos y acababa en 403).
  const administra = useAuth().puede('firma.administrar')
  const [detail, setDetail]       = useState<Envelope | null>(null)
  const qc = useQueryClient()
  const toast = useToast()
  const [filtro, setFiltro] = useState<'' | 'completed' | 'pending' | 'declined'>('')
  const filtrar = (f: typeof filtro) => setFiltro(x => (x === f ? '' : f))

  const { data: stats } = useQuery<ESignStats>({
    queryKey: ['esign-stats'],
    queryFn: () => solicitudesDeFirmaApi.estadisticas<ESignStats>().then(r => r.data),
  })

  const { data: envelopes = [], isLoading, isError, error, refetch } = useQuery<Envelope[]>({
    queryKey: ['esign-envelopes', filtro],
    queryFn: () => solicitudesDeFirmaApi.listar<Envelope[] | { items?: Envelope[] }>(filtro ? { status: filtro } : undefined).then(r => (Array.isArray(r.data) ? r.data : r.data?.items) ?? []),
  })

  const { mutate: voidEnv } = useMutation({
    mutationFn: (id: string) => solicitudesDeFirmaApi.anular(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['esign-envelopes'] })
      qc.invalidateQueries({ queryKey: ['esign-stats'] })
    },
    onError: e => toast.error(extractErr(e)),
  })

  const { mutate: markSigned } = useMutation({
    mutationFn: ({ envelopeId, signerId }: { envelopeId: string; signerId: string }) => solicitudesDeFirmaApi.marcarFirmado(envelopeId, signerId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['esign-envelopes'] })
      qc.invalidateQueries({ queryKey: ['esign-stats'] })
      setDetail(null)
    },
    onError: e => toast.error(extractErr(e)),
  })

  const docusignOk = stats?.providers?.docusign_configured
  const adobeOk    = stats?.providers?.adobe_configured

  return (
    <PageShell>
      <PageHeader
        icon={<PenLine />}
        title={t('nav.esign')}
        subtitle={t('esign.subtitle')}
        actions={administra ? <Button icon={<Plus />} onClick={() => setCreating(true)}>{t('esign.nueva_solicitud')}</Button> : undefined}
      />

      {/* Provider status */}
      <div className="esign-fila-etiquetas">
        <ProviderBadge label="DocuSign" ok={!!docusignOk} />
        <ProviderBadge label="Adobe Sign" ok={!!adobeOk} />
      </div>
      {/* 24-11-2026: aviso del kit; el enlace a Configuración solo a quien puede abrir la sección. */}
      {!docusignOk && !adobeOk && (
        <AvisoDeConfiguracion seccion="esign">{t('esign.sin_proveedor_configurado')}</AvisoDeConfiguracion>
      )}

      {/* KPI row */}
      {stats && (
        <div className="ds-grid-stats esign-kpis">
          <KpiCard icon={<FileSignature />} label={t('pagina_esign.total')} value={stats.total} onClick={() => setFiltro('')} />
          <KpiCard icon={<CheckCircle2 />} label={t('pagina_esign.completadas')} value={stats.completed} accent={filtro === 'completed'} onClick={() => filtrar('completed')} />
          <KpiCard icon={<Clock />} label={t('pagina_esign.pendientes')} value={stats.pending} warning={stats.pending > 0} onClick={() => filtrar('pending')} />
          <KpiCard icon={<XCircle />} label={t('pagina_esign.rechazadas')} value={stats.declined} danger={stats.declined > 0} onClick={() => filtrar('declined')} />
        </div>
      )}

      {isLoading ? <Spinner /> : isError ? <EstadoDeError error={error} onReintentar={() => refetch()} /> : envelopes.length === 0 && filtro ? (
        <EmptyState icon={<PenLine />} title={t('esign.nada_con_filtro')}
          action={<Button variant="secondary" onClick={() => setFiltro('')}>{t('esign.ver_todas')}</Button>} />
      ) : envelopes.length === 0 ? (
        <EmptyState icon={<PenLine />} title={t('esign.empty_title')}
          description={t('esign.empty_desc')}
          action={administra ? <Button icon={<Plus />} onClick={() => setCreating(true)}>{t('esign.nueva_solicitud')}</Button> : undefined} />
      ) : (
        <div className="ds-card ds-card--plano esign-tarjeta-desplazable">
          <TablaSimple claseTabla="u-table">
            <thead>
              <tr>
                {[t('pagina_esign.asunto'), t('pagina_esign.proveedor'), t('pagina_esign.firmantes'), t('pagina_esign.estado'), t('pagina_esign.enviado'), t('pagina_esign.vence'), ''].map((h, i) => (
                  <th key={i} className="esign-page-cabecera-columna">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {envelopes.map(env => (
                <tr key={env.id} className="esign-fila">
                  <td className="esign-page-celda-texto">
                    <Button variant="link" onClick={() => setDetail(env)}>
                      {env.subject || t('pagina_esign.sin_asunto')}
                    </Button>
                    {env.document_title && <div className="u-text2-sm"><EnlaceAFicha tipo="documento" id={env.document_id} nombre={env.document_title} /></div>}
                  </td>
                  <td className="esign-page-celda-texto">
                    <span className="u-text2-sm">
                      {env.provider === 'docusign' ? t('pagina_esign.docusign') : env.provider === 'adobe_sign' ? t('pagina_esign.adobe') : t('pagina_esign.manual')}
                    </span>
                  </td>
                  <td className="esign-page-celda-texto">
                    <span className="u-sm">
                      {t('pagina_esign.firmados_de', { firmados: env.signers?.filter((s: Signer) => s.signed).length || 0, total: env.signers?.length || 0 })}
                    </span>
                  </td>
                  <td className="esign-page-celda-texto"><StatusPill status={env.status} /></td>
                  <td className="esign-page-celda-secundaria">{fmtDate(env.sent_at)}</td>
                  <td className={`esign-page-celda-asunto ${env.expires_at && new Date(env.expires_at) < new Date() ? 'esign-page-anular-activo' : 'esign-page-anular-inactivo'}`}>
                    {fmtDate(env.expires_at)}
                  </td>
                  <td className="esign-page-celda-texto">
                    {administra && ['draft','sent','delivered'].includes(env.status) && (
                      <Button size="sm" variant="danger"
                        onClick={() => { openConfirmGlobal({ message: t('pagina_esign.anular_esta_solicitud'), onConfirm: () => voidEnv(env.id), danger: true }) }}>
                        {t('pagina_esign.anular')}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </TablaSimple>
        </div>
      )}

      {/* Create modal */}
      {creating && (
        <CreateEnvelopeModal
          onClose={() => setCreating(false)}
          onCreated={() => {
            qc.invalidateQueries({ queryKey: ['esign-envelopes'] })
            qc.invalidateQueries({ queryKey: ['esign-stats'] })
          }}
        />
      )}

      {/* Detail modal */}
      {detail && (
        <Modal open title={detail.subject || t('pagina_esign.detalles_de_firma')} onClose={() => setDetail(null)} size="sm">
          <div className="u-stack-14">
            <div className="u-row-center-10">
              <StatusPill status={detail.status} />
              <span className="u-text2-sm">
                {detail.provider === 'docusign' ? t('pagina_esign.docusign') : detail.provider === 'adobe_sign' ? t('pagina_esign.adobe_sign') : t('pagina_esign.manual')}
              </span>
            </div>
            <DatosDeFicha datos={[
              { clave: 'documento', etiqueta: t('esign.document'), valor: <EnlaceAFicha tipo="documento" id={detail.document_id} nombre={detail.document_title} /> },
              { clave: 'enviado', etiqueta: t('pagina_esign.enviado'), valor: fmtDate(detail.sent_at) },
              { clave: 'vence', etiqueta: t('pagina_esign.vence'), valor: fmtDate(detail.expires_at) },
              ...(detail.completed_at ? [{ clave: 'completado', etiqueta: t('esign.completado_el'), valor: fmtDate(detail.completed_at) }] : []),
            ]} />
            {detail.message && <p className="esign-text">{detail.message}</p>}

            <div>
              <div className="esign-titulo-firmantes">{t('pagina_esign.firmantes_2')}</div>
              {(detail.signers || []).map(s => (
                <div key={s.id} className="esign-fila-sobre">
                  <span className={`esign-punto-estado ${s.signed ? 'esign-page-punto-firmado' : 'esign-page-punto-pendiente'}`} />
                  <div className="u-flex1">
                    <div className="esign-nombre-firmante">{s.name}</div>
                    <div className="u-text2-xs">{s.email}{' '}{t('pagina_esign.orden')}{' '}{s.routing_order}</div>
                  </div>
                  {s.signed ? (
                    <span className="esign-texto-firmado">{t('pagina_esign.firmado')}{' '}{fmtDate(s.signed_at)}</span>
                  ) : administra && detail.provider === 'manual' ? (
                    <Button size="sm" variant="secondary" icon={<CheckCircle2 />}
                      onClick={() => markSigned({ envelopeId: detail.id, signerId: s.id })}>
                      {t('pagina_esign.marcar_firmado')}
                    </Button>
                  ) : (
                    <span className="u-text2-xs">{t('pagina_esign.pendiente')}</span>
                  )}
                </div>
              ))}
            </div>

            {detail.signing_url && (
              <a href={sanitizeUrl(detail.signing_url)} target="_blank" rel="noreferrer"
                className="esign-enlace-acento">
                <ExternalLink size={14} aria-hidden /> {t('esign.abrir_portal_de_firma')}
              </a>
            )}
          </div>
        </Modal>
      )}
    </PageShell>
  )
}

function ProviderBadge({ label, ok }: { label: string; ok: boolean }) {
  const { t } = useAppLang()
  return (
    <StatusBadge kind={ok ? 'success' : 'neutral'} dot caps={false}>
      {label} {ok ? t('pagina_esign.conectado') : t('pagina_esign.no_configurado')}
    </StatusBadge>
  )
}
