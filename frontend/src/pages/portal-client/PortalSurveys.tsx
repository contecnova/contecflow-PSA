/**
 * PortalSurveys — encuestas de satisfacción del portal cliente.
 * El backoffice las crea con POST /portal/surveys; aquí se listan y responden.
 */
import { type CSSProperties, ChangeEvent, ReactNode, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Sparkles, Star, ArrowLeft, ThumbsUp, ThumbsDown,
  MessageCircle, Send, CheckCircle2, Clock,
} from 'lucide-react'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { CLIENT_API, useErrorDelPortal, useLang, rellenar } from './portalClientContext'
import {
  PortalPageHeader, PortalCard, PortalSection, PortalEmpty,
  PortalBadge, PortalButton, PortalField, PortalTextarea, PortalBanner,
} from './PortalUI'
import { alpha } from '../../constants/theme'
import './PortalSurveys.css'
import { Pulsable, StatusBadge, Cargando } from '../../components/ui'

type ScoreKey = 'overall_satisfaction' | 'communication_score' | 'quality_score' | 'deadline_score'

type SurveyForm = {
  overall_satisfaction: number
  communication_score: number
  quality_score: number
  deadline_score: number
  nps_score: number
  comments: string
  would_recommend: boolean
}

type SurveyItem = {
  id: string | number
  title?: string
  status?: string
  sent_at?: string
  completed_at?: string
  overall_satisfaction?: number | null
  nps_score?: number | null
  would_recommend?: boolean
  comments?: string
}

type SurveyMetaItem = {
  icon?: ReactNode
  value?: ReactNode
  label?: ReactNode
  color?: string
}

/** Claves de texto del portal (`i18n/portal/*`): etiqueta y pista de cada aspecto. */
const SCORES: Array<{ key: ScoreKey; label: string; hint: string }> = [
  { key: 'overall_satisfaction', label: 'psv_overall',  hint: 'psv_overall_hint' },
  { key: 'communication_score',  label: 'psv_comm',     hint: 'psv_comm_hint' },
  { key: 'quality_score',        label: 'psv_quality',  hint: 'psv_quality_hint' },
  { key: 'deadline_score',       label: 'psv_deadline', hint: 'psv_deadline_hint' },
]

export function PortalSurveys() {
  const t = useLang()
  const errorDe = useErrorDelPortal()
  const tp = useLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [active, setActive] = useState<SurveyItem | null>(null)
  const [form, setForm] = useState<SurveyForm>({
    overall_satisfaction: 0,
    communication_score:  0,
    quality_score:        0,
    deadline_score:       0,
    nps_score:            -1,
    comments:             '',
    would_recommend:      true,
  })
  const [error, setError] = useState('')

  const { data: surveys = [], isLoading } = useQuery<SurveyItem[]>({
    queryKey: ['portal-surveys'],
    queryFn: () => CLIENT_API.get('/portal/surveys').then(r => r.data),
  })

  const { mutate: respond, isPending } = useMutation({
    mutationFn: ({ id, payload }: { id: string | number; payload: SurveyForm }) => CLIENT_API.post(`/portal/surveys/${id}/respond`, payload).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['portal-surveys'] })
      qc.invalidateQueries({ queryKey: ['portal-dashboard'] })
      toast.success(t('portalsurveys.gracias_por_tu_feedback'))
      setActive(null); resetForm()
    },
    onError: (e: unknown) => toast.error(errorDe(e, tp('pas_err_generic'))),
  })

  const resetForm = () => {
    setForm({
      overall_satisfaction: 0, communication_score: 0,
      quality_score: 0, deadline_score: 0,
      nps_score: -1, comments: '', would_recommend: true,
    })
    setError('')
  }

  const submit = () => {
    if (!active) return
    setError('')
    const missing = SCORES.find(s => !form[s.key])
    if (missing) { setError(rellenar(tp('psv_err_missing'), { x: tp(missing.label) })); return }
    if (form.nps_score < 0) { setError(tp('psv_err_nps')); return }
    respond({ id: active.id, payload: form })
  }

  const pending = surveys.filter(s => s.status === 'pending')
  const completed = surveys.filter(s => s.status !== 'pending')

  // ── Detail / response form ─────────────────────────────────────────────────
  if (active) {
    return (
      <div>
        <PortalPageHeader
          title={active.title || tp('psv_default_title')}
          subtitle={t('portalsurveys.tu_feedback_nos_ayuda_a_mejorar_el')}
          icon={Sparkles}
          breadcrumb={[
            { label: tp('nav_surveys'), onClick: () => { setActive(null); resetForm() } },
            { label: active.title || tp('psv_default_title') },
          ]}
          actions={
            <PortalButton variant="secondary" size="sm" icon={<ArrowLeft />}
              disabled={false}
              loading={false}
              onClick={() => { setActive(null); resetForm() }}>{t('chat.back')}</PortalButton>
          }
          meta={(active.sent_at ? [{ icon: <Clock size={12} />, value: rellenar(tp('psv_sent_on'), { date: fmtDate(active.sent_at) }) }] : []) as SurveyMetaItem[]}
        />

        <PortalCard className="portal-surveys-tarjeta-separada" accent={false} onClick={undefined}>
          <PortalSection title={t('portalsurveys.puntua_cada_aspecto')} hint={tp('psv_scale_hint')} action={undefined}>
            <div className="u-stack-16">
              {SCORES.map(s => (
                <RatingRow key={s.key}
                  label={tp(s.label)} hint={tp(s.hint)}
                  value={form[s.key]}
                  onChange={(v: number) => setForm(f => ({ ...f, [s.key]: v }))}
                />
              ))}
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard className="portal-surveys-tarjeta-separada" accent={false} onClick={undefined}>
          <PortalSection title={t('portalsurveys.recomendarias_el_servicio')} hint={tp('psv_nps_hint')} action={undefined}>
            <NpsScale value={form.nps_score} onChange={(v: number) => setForm(f => ({ ...f, nps_score: v }))} />
          </PortalSection>
        </PortalCard>

        <PortalCard className="portal-surveys-tarjeta-separada" accent={false} onClick={undefined}>
          <PortalSection title={t('portalsurveys.recomendarias_el_equipo_a_otra_empresa')} hint={undefined} action={undefined}>
            <div className="u-row-10">
              {[
                { v: true,  label: tp('psv_yes_recommend'), Icon: ThumbsUp,   activo: 'primary' },
                { v: false, label: tp('psv_no_recommend'),  Icon: ThumbsDown, activo: 'danger' },
              ].map(opt => (
                <PortalButton key={String(opt.v)} icon={<opt.Icon size={15} />}
                  variant={form.would_recommend === opt.v ? opt.activo : 'secondary'}
                  onClick={() => setForm(f => ({ ...f, would_recommend: opt.v }))}>{opt.label}</PortalButton>
              ))}
            </div>
          </PortalSection>
        </PortalCard>

        <PortalCard className="portal-surveys-tarjeta-separada" accent={false} onClick={undefined}>
          <PortalSection title={t('tasks.tab_comments')} hint={tp('psv_comments_hint')} action={undefined}>
            <PortalField label="" hint={undefined} required={false}>
              <PortalTextarea rows={4} value={form.comments}
                onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setForm(f => ({ ...f, comments: e.target.value }))}
                placeholder={t('portalsurveys.cuentanos_tu_experiencia')} maxLength={2000} />
            </PortalField>
            <div className="portsurv-envoltorio">
              {form.comments.length} / 2000
            </div>
          </PortalSection>
        </PortalCard>

        {error && (
          <PortalBanner tone="warning" icon={undefined} title={error} body={undefined} action={undefined} />
        )}

        <div className="u-actions-10">
          <PortalButton variant="secondary" disabled={false} loading={false} icon={undefined} onClick={() => { setActive(null); resetForm() }}>{t('common.cancel')}</PortalButton>
          <PortalButton icon={<Send />} disabled={false} loading={isPending} onClick={submit}>
            {t('clientstabs.enviar_respuesta')}
          </PortalButton>
        </div>
      </div>
    )
  }

  // ── List view ──────────────────────────────────────────────────────────────
  return (
    <div>
      <PortalPageHeader
        title={t('portalsurveys.encuestas_de_satisfaccion')}
        subtitle={t('portalsurveys.comparte_tu_experiencia_con_el_equipo_tu')}
        icon={Sparkles}
        actions={undefined}
        meta={[
          { value: pending.length, label: tp('pas_meta_pending'), color: pending.length ? 'var(--warning)' : 'var(--text-3)' },
          { value: completed.length, label: tp('psv_meta_answered'), color: 'var(--success)' },
        ]}
        breadcrumb={undefined}
      />

      {pending.length > 0 && (
        <PortalBanner tone="info" icon={<Sparkles size={18} />}
          title={rellenar(tp(pending.length === 1 ? 'surveys_banner_title_one' : 'surveys_banner_title_other'), { n: pending.length })}
          body={tp('surveys_banner_body')}
          action={undefined}
        />
      )}

      {isLoading ? (
        <Cargando />
      ) : surveys.length === 0 ? (
        <PortalEmpty icon={Sparkles}
          title={t('portalsurveys.no_tienes_encuestas')}
          description={t('portalsurveys.cuando_el_equipo_te_envie_una_encuesta')}
          action={undefined} />
      ) : (
        <>
          {pending.length > 0 && (
            <div className="portsurv-bloque-separado">
              <div className="portsurv-rotulo-seccion">
                {t('approvals.pending')}
              </div>
              <div className="u-stack-10">
                {pending.map(s => (
                  <PortalCard key={s.id} accent onClick={() => setActive(s)}>
                    <div className="u-row-center-12">
                      <div className="portsurv-icono-encuesta"><Sparkles size={18} /></div>
                      <div className="u-flex1-min0">
                        <div className="u-sm-700">{s.title}</div>
                        <div className="u-text3-xs">
                          {t('portalsurveys.enviada_el')} {fmtDate(s.sent_at)}
                        </div>
                      </div>
                      <PortalBadge tone="warning" icon={undefined}>{t('uat.pending')}</PortalBadge>
                    </div>
                  </PortalCard>
                ))}
              </div>
            </div>
          )}

          {completed.length > 0 && (
            <div>
              <div className="portsurv-rotulo-seccion">
                {t('portalsurveys.respondidas')}
              </div>
              <div className="u-stack-10">
                {completed.map(s => (
                  <PortalCard key={s.id} accent={false} onClick={undefined}>
                    <div className="portsurv-cabecera-encuesta">
                      <div className="portsurv-icono-completada"><CheckCircle2 size={18} /></div>
                      <div className="u-flex1-min0">
                        <div className="u-sm-700">{s.title}</div>
                        <div className="u-text3-xs">
                          {t('portalsurveys.respondida_el')} {fmtDate(s.completed_at)}
                        </div>
                        <div className="portsurv-fila-etiquetas">
                          {s.overall_satisfaction != null && (
                            <Pill icon={<Star size={12} />} label={t('portalsurveys.satisfaccion')} value={`${s.overall_satisfaction}/5`} />
                          )}
                          {s.nps_score != null && (
                            <Pill icon={<MessageCircle size={12} />} label="NPS" value={`${s.nps_score}/10`} />
                          )}
                          {s.would_recommend !== undefined && (
                            <Pill
                              icon={s.would_recommend ? <ThumbsUp size={12} /> : <ThumbsDown size={12} />}
                              label={t('portalsurveys.recomendaria')}
                              value={s.would_recommend ? tp('yes') : tp('no')}
                              color={s.would_recommend ? 'var(--success)' : 'var(--danger)'}
                            />
                          )}
                        </div>
                        {s.comments && (
                          <div className="ds-card ds-card--inset portsurv-comentario">“{s.comments}”</div>
                        )}
                      </div>
                      <PortalBadge tone="success" icon={undefined}>{t('portalsurveys.respondida')}</PortalBadge>
                    </div>
                  </PortalCard>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// ── Helpers ──────────────────────────────────────────────────────────────────
function RatingRow({ label, hint, value, onChange }: { label: string; hint?: string; value: number; onChange: (value: number) => void }) {
  const tp = useLang()
  return (
    <div>
      <div className="portsurv-fila-extremos">
        <div>
          <div className="portsurv-titulo-pregunta">{label}</div>
          {hint && <div className="u-text3-xs-mt2">{hint}</div>}
        </div>
        {value > 0 && (
          <span className="u-text3-xs">{tp(`psv_rating_${value}`)}</span>
        )}
      </div>
      <div className="u-row-6">
        {[1, 2, 3, 4, 5].map(n => {
          const filled = value >= n
          return (
            <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: estrella de valoración */ className={`portsurv-opcion-valoracion portal-surveys-opcion-redondeada portal-surveys-estrella${filled ? ' portal-surveys-estrella--llena' : ''}`} key={n} onClick={() => onChange(n)} aria-label={rellenar(tp('psv_star_aria'), { n })}>
              <Star size={18} fill={filled ? 'currentColor' : 'none'} strokeWidth={1.5} />
            </Pulsable>
          )
        })}
      </div>
    </div>
  )
}

function NpsScale({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  const t = useLang()
  return (
    <div>
      <div className="portsurv-grupo-valoraciones">
        {Array.from({ length: 11 }, (_, n) => {
          const active = value === n
          const tone = n <= 6 ? 'danger' : n <= 8 ? 'warning' : 'success'
          const color = tone === 'danger' ? 'var(--danger)' : tone === 'warning' ? 'var(--warning)' : 'var(--success)'
          return (
            <Pulsable className="portsurv-boton-valoracion portal-surveys-valor-redondeado portal-surveys-opcion-dinamica" key={n} onClick={() => onChange(n)} aria-label={`NPS ${n}`}
              style={{ '--portal-surveys-border': `1px solid ${active ? color : 'var(--surface-4)'}`, '--portal-surveys-background': active ? alpha(color, '1a') : 'var(--surface-3)', '--portal-surveys-color': active ? color : 'var(--text-2)' } as CSSProperties}>{n}</Pulsable>
          )
        })}
      </div>
      <div className="portsurv-leyenda-valoracion">
        <span>{t('portalsurveys.0_no_lo_recomendaria')}</span>
        <span>{t('portalsurveys.10_lo_recomendaria_sin_dudar')}</span>
      </div>
    </div>
  )
}

function Pill({ icon, label, value, color }: { icon: ReactNode; label: string; value: string; color?: string }) {
  return (
    <StatusBadge caps={false}>
      <span className="portsurv-valor-coloreado-inline portal-surveys-valor-coloreado" style={{ '--portal-surveys-color': color || 'var(--text-3)' } as CSSProperties}>{icon}</span>
      <span className="u-text3">{label}:</span>
      <span className="portsurv-valor-resultado portal-surveys-valor-coloreado" style={{ '--portal-surveys-color': color || 'var(--text-1)' } as CSSProperties}>{value}</span>
    </StatusBadge>
  )
}

export default PortalSurveys
