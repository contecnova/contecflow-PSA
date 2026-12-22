/**
 * Formulario de una evaluación y modal para asignar evaluaciones.
 * Troceado de PerformanceReviewsPage.tsx sin cambio de comportamiento (23-11-2026).
 * Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): el cuestionario se rellena con el ejecutor común
 * (`RellenarFormulario` + `CampoDePregunta`) y lo que falta lo dice la evaluación común.
 */
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useMemo, useState, useEffect, useId } from 'react'
import { useQuery, useQueries, useMutation, useQueryClient } from '@tanstack/react-query'
import { performanceApi, usersApi } from '../../services/api'
import { Button, Modal, Pulsable, Select, Spinner, useErroresDeCampo, PieDeModal } from '../../components/ui'
import RellenarFormulario, { useEvaluacion } from '../../components/formularios/RellenarFormulario'
import type { Respuesta } from '../../lib/formularios/evaluar'
import { answersDeDesempeno, definicionDeDesempeno, respuestasDeDesempeno } from '../../lib/formularios/modulos'
import { UserPlus, Save, Send, AlertCircle } from 'lucide-react'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { SELECTOR_LIST_SIZE } from '../../constants/pagination'
import {
  type AnswerMap,
  claveDeBloqueo,
  type Cycle,
  type EligiblePool,
  isRatingKind,
  type Question,
  type Review,
  REVIEW_TYPES,
  TYPE_BY_ID,
} from './compartido'

// ── ReviewForm: rellenar una evaluación dinámica según preguntas del ciclo ─
/** `soloLectura`: la evaluación ya enviada o de otro evaluador; se lee entera y no se toca. */
export function ReviewForm({ review, soloLectura, onClose }: { review: Review; soloLectura?: boolean; onClose: () => void }) {
  const { t, lang } = useAppLang()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()

  const { data: questions = [], isLoading: loadingQs } = useQuery<Question[]>({
    queryKey: ['perf-cycle-questions', review.cycle_id],
    queryFn: () => performanceApi.listQuestions(review.cycle_id).then(r => r.data),
  })

  const [answers, setAnswers] = useState<AnswerMap>({})
  // Hidratamos respuestas con lo que venga del review (answers + legacy).
  // Solo re-hidratamos cuando cambia la review seleccionada (review.id):
  // depender de review.answers haría que cualquier re-render del padre con
  // una nueva referencia del objeto pisara las ediciones locales del usuario.
  useEffect(() => {
    setAnswers(review.answers || {})
    // eslint-disable-next-line react-hooks/exhaustive-deps -- omisión deliberada, ver arriba
  }, [review.id])

  const cleanAnswers = () => {
    const out: AnswerMap = {}
    for (const [k, v] of Object.entries(answers)) {
      out[k] = v === '' ? null : v
    }
    return out
  }

  const { mutate: save, isPending: saving } = useMutation({
    mutationFn: () => performanceApi.updateReview(review.id, { answers: cleanAnswers() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['perf-my-reviews'] })
      qc.invalidateQueries({ queryKey: ['perf-cycle-reviews', review.cycle_id] })
      toast.success(t('pagina_perf.borrador_guardado'))
    },
    onError: e => toast.error(extractErr(e, t('pagina_perf.error_al_guardar'))),
  })
  const { mutate: submit, isPending: submitting } = useMutation({
    mutationFn: async () => {
      // Encadenado: guarda primero los cambios, luego envía
      await performanceApi.updateReview(review.id, { answers: cleanAnswers() })
      return performanceApi.submitReview(review.id)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['perf-my-reviews'] })
      qc.invalidateQueries({ queryKey: ['perf-cycle-reviews', review.cycle_id] })
      toast.success(t('pagina_perf.evaluacion_enviada'))
      onClose()
    },
    onError: e => toast.error(extractErr(e, t('pagina_perf.error_al_enviar'))),
  })

  const typeCfg = TYPE_BY_ID[review.review_type] || TYPE_BY_ID.peer
  const TypeIcon = typeCfg.Icon
  const ratingQs = questions.filter(q => isRatingKind(q.kind))
  const filledRatings = ratingQs.filter(q => answers[q.key] != null && answers[q.key] !== '').length
  const definicion = useMemo(() => definicionDeDesempeno(questions, lang), [questions, lang])
  const respuestas = useMemo(() => respuestasDeDesempeno(questions, answers), [questions, answers])
  const evaluacion = useEvaluacion(definicion, respuestas)
  const missingRequired = Object.values(evaluacion.preguntas).filter(e => e.errores.includes('falta'))

  return (
    <Modal open onClose={onClose}
      title={<span className="performance-reviews-page-etiqueta-en-linea">
        <TypeIcon size={16} />{' '}{t(soloLectura ? 'pagina_perf.evaluacion_de' : 'pagina_perf.evaluar_a')}{' '}{review.reviewee_name}
      </span>}
      subtitle={t('pagina_perf.de_puntuaciones_rellenas', { label: t(typeCfg.label), filledRatings, v3: ratingQs.length || '—' })}>
      {loadingQs ? <Spinner /> : (
        <div className="ds-stack perf-pila-separada-grande">
          {/* F7 (docs/AUDITORIAS.md §16): el cuestionario con el ejecutor común y la evaluación común. */}
          {soloLectura && (
            <p className="u-text2-sm">
              {review.reviewer_name ? <>{traducir('performancereviews.por')} <EnlaceAFicha tipo="persona" id={review.reviewer_id} nombre={review.reviewer_name} /></> : t('pagina_perf.evaluacion_anonima_detalle')}
            </p>
          )}
          <RellenarFormulario definicion={definicion} respuestas={respuestas} idioma={lang} disabled={soloLectura}
            onChange={(clave, c) => setAnswers(s => ({ ...s, ...(answersDeDesempeno(questions,
              { [clave]: { ...((respuestas[clave] as Respuesta | undefined) ?? {}), ...c } }) as AnswerMap) }))} />

          {questions.length === 0 && (
            <div className="ds-card--inset perf-tarjeta-centrada">
              <div className="ds-muted">{traducir('performancereviews.este_ciclo_aun_no_tiene_preguntas_configuradas')}</div>
            </div>
          )}

          {!soloLectura && missingRequired.length > 0 && (
            <div className="performance-reviews-page-aviso-faltan">
              <AlertCircle size={12} />{' '}{t('pagina_perf.faltan_respuestas', { n: missingRequired.length })}
            </div>
          )}

          {!soloLectura && <PieDeModal>
            <Button variant="secondary" onClick={() => save()} disabled={saving || submitting} loading={saving}>
              <Save />{' '}{t('pagina_perf.guardar_borrador')}
            </Button>
            <Button onClick={() => submit()}
              disabled={saving || submitting || missingRequired.length > 0}
              loading={submitting}>
              <Send /> {traducir('performancereviews.enviar_evaluacion')}
            </Button>
          </PieDeModal>}
        </div>
      )}
    </Modal>
  )
}

// ── AssignReviewModal: HR/Admin asigna quién evalúa a quién (smart 360°) ───
export function AssignReviewModal({ cycle, onClose }: { cycle: Cycle; onClose: () => void }) {
  const { t } = useAppLang()
  const idCampo = useId()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState({ reviewer_id: '', reviewee_id: '', review_type: 'manager' })

  const { data: users = [] } = useQuery({
    queryKey: ['users-for-review-assign'],
    // `usersApi.list` ya devuelve el array (todasLasPaginas).
    queryFn: () => usersApi.list({ page_size: SELECTOR_LIST_SIZE }).then(r => r.data),
  })

  // Cuando hay reviewee, consultamos backend para conocer la elegibilidad por
  // tipo. Mostramos en paralelo los 4 tipos para activar/desactivar chips.
  const eligibilityQueries = useQueries({
    queries: REVIEW_TYPES.map(t => ({
      queryKey: ['perf-eligible', cycle.id, form.reviewee_id, t.id],
      queryFn: (): Promise<EligiblePool> => performanceApi.eligibleReviewers(cycle.id, form.reviewee_id, t.id).then(r => r.data),
      enabled: !!form.reviewee_id,
    })),
  })

  const elByType: Record<string, EligiblePool | undefined> = Object.fromEntries(REVIEW_TYPES.map((t, i) => [t.id, eligibilityQueries[i].data]))

  const currentTypePool: EligiblePool | undefined = elByType[form.review_type]
  const eligibleUsers = currentTypePool?.users || []
  // 23-11-2026: el servidor manda el motivo en castellano suelto; el texto sale de claves por tipo.
  const blockedReason = currentTypePool?.reason_blocked ? t(claveDeBloqueo(form.review_type)) : null

  // Si cambia el reviewee, reseteamos el reviewer_id por seguridad
  useEffect(() => {
    if (!form.reviewee_id) return
    if (form.review_type === 'self') {
      setForm(f => ({ ...f, reviewer_id: f.reviewee_id }))
    } else {
      setForm(f => ({ ...f, reviewer_id: '' }))
    }
  }, [form.reviewee_id, form.review_type])

  const camposD = useErroresDeCampo()
  const msgD = (k: string) => camposD.de(k) ? <div className="u-field-error">{camposD.de(k)}</div> : null
  const { mutate: assign, isPending } = useMutation({
    onMutate: () => camposD.limpiar(),
    mutationFn: () => performanceApi.createReview(cycle.id, form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['perf-cycle-reviews', cycle.id] })
      qc.invalidateQueries({ queryKey: ['perf-cycles'] })
      toast.success(t('pagina_perf.evaluacion_asignada'))
      onClose()
    },
    onError: (e: unknown) => { if (!camposD.recoger(e)) toast.error(extractErr(e, t('pagina_perf.error_al_asignar'))) },
  })

  const isSelfType = form.review_type === 'self'
  const canSubmit = !!form.reviewee_id && !!form.reviewer_id && !!form.review_type && !blockedReason

  return (
    <Modal open onClose={onClose}
      title={traducir('performancereviews.asignar_evaluacion')}
      subtitle={t('pagina_perf.ciclo', { name: cycle.name })}>
      <div className="ds-stack perf-pila-separada-grande">
        {/* Persona evaluada (primero, para poder calcular elegibilidad) */}
        <div className="ds-field">
          <Select label={t('pagina_perf.persona_evaluada')} placeholder={false} id={`${idCampo}-1`} value={form.reviewee_id}
            onChange={e => { camposD.limpiar('reviewee_id'); setForm(f => ({ ...f, reviewee_id: e.target.value })) }}>
            <option value="">{t('pagina_perf.selecciona')}</option>
            {users.map(u => <option key={u.id} value={u.id}>{u.full_name}</option>)}
          </Select>{msgD('reviewee_id')}
        </div>

        {/* Tipo de evaluación */}
        <div className="ds-field" role="group" aria-labelledby={`${idCampo}-tipo-et`}>
          <div id={`${idCampo}-tipo-et`} className="ds-field__label">{t('pagina_perf.tipo')}</div>
          <div className="ds-row-wrap">
            {REVIEW_TYPES.map(({ id, Icon, label }) => {
              const active = form.review_type === id
              const pool = elByType[id]
              const disabled = !!form.reviewee_id && !!pool && (pool.users?.length || 0) === 0 && id !== 'self'
              const tip = disabled ? (pool?.reason_blocked ? t(claveDeBloqueo(id)) : t('pagina_perf.no_hay_evaluadores_elegibles')) : undefined
              return (
                <span key={id} title={tip} className="perf-contenedor-inline">
                  <Pulsable
                    onClick={() => !disabled && setForm(f => ({
                      ...f, review_type: id,
                      reviewer_id: id === 'self' ? f.reviewee_id : '',
                    }))}
                    disabled={disabled}
                    className={`perf-chip ${active ? 'perf-chip--activo' : ''} ${disabled ? 'perf-chip--inactivo' : ''}`}>
                    <Icon size={13} /> {t(label)}
                  </Pulsable>
                </span>
              )
            })}
          </div>
          <div className="ds-field__hint">{TYPE_BY_ID[form.review_type] && t(TYPE_BY_ID[form.review_type].help)}</div>
          {blockedReason && (
            <div className="performance-reviews-page-aviso-pendiente">
              <AlertCircle size={12} /> {blockedReason}
            </div>
          )}
        </div>

        {/* Evaluador (oculto si es 'self') — restringido al pool elegible */}
        {!isSelfType && (
          <div className="ds-field">
            <Select label={t('pagina_perf.evaluador')} placeholder={false} id={`${idCampo}-2`} value={form.reviewer_id}
              onChange={e => { camposD.limpiar('reviewer_id'); setForm(f => ({ ...f, reviewer_id: e.target.value })) }}
              disabled={!form.reviewee_id || !!blockedReason}>
              <option value="">{form.reviewee_id ? t('pagina_perf.selecciona') : t('pagina_perf.elige_primero_la_persona_evaluada')}</option>
              {eligibleUsers.map(u => (
                <option key={u.id} value={u.id}>
                  {u.full_name}{u.team ? ` · ${u.team}` : (u.department ? ` · ${u.department}` : '')}
                </option>
              ))}
            </Select>{msgD('reviewer_id')}
            {form.reviewee_id && !blockedReason && eligibleUsers.length > 0 && (
              <div className="ds-field__hint">
                {eligibleUsers.length} {traducir('performancereviews.evaluador_es_elegible_s_segun_organigrama_y')}
              </div>
            )}
          </div>
        )}

        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pagina_perf.cancelar')}</Button>
          <Button onClick={() => assign()} disabled={!canSubmit || isPending} loading={isPending}>
            <UserPlus />{' '}{t('pagina_perf.asignar')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
