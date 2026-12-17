/** Alta y edición de una solicitud de cambio de proyecto (borrador o enviada). */
import { useId, useMemo, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { projectChangesApi } from '../../services/api'
import type { SolicitudDeCambio } from '../../services/api/tipos-proyectos'
import { Button, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useFormValidation } from '../../hooks/useFormValidation'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { IMPACT_CFG } from './comun'

type TFn = (key: string, params?: Record<string, unknown>) => string

const crearCrSchema = (t: TFn) => z.object({
  title: z.string().trim().min(1, t('changes.err_title_required')),
  description: z.string().trim().min(1, t('changes.err_description_required')),
  justification: z.string().optional(),
  impact: z.enum(['low', 'medium', 'high', 'critical']),
  cost_impact: z.preprocess(
    (v) => (v === '' || v === null || typeof v === 'undefined' ? undefined : v),
    z.coerce.number().min(0, t('changes.err_cost_negative')).optional(),
  ),
  schedule_impact_days: z.preprocess(
    (v) => (v === '' || v === null || typeof v === 'undefined' ? undefined : v),
    z.coerce.number().int(t('changes.err_integer')).min(0, t('changes.err_negative')).optional(),
  ),
  scope_impact: z.string().optional(),
})

export default function FormularioDeCambio({ cr, projectId, onClose }: { cr?: SolicitudDeCambio | null; projectId: string | number; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const idPrefix = useId()
  const qc = useQueryClient()
  const toast = useToast()
  const isEdit = !!cr?.id
  const [form, setForm] = useState({
    title: cr?.title || '',
    description: cr?.description || '',
    justification: cr?.justification || '',
    impact: cr?.impact || 'medium',
    cost_impact: cr?.cost_impact || '',
    schedule_impact_days: cr?.schedule_impact_days || '',
    scope_impact: cr?.scope_impact || '',
  })
  const crSchema = useMemo(() => crearCrSchema(t), [t])
  const validation = useFormValidation(crSchema)
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    setForm(f => ({ ...f, [k]: e.target.value }))
    validation.clearFieldError(k)
  }
  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (data: Record<string, unknown>) => isEdit && cr
      ? projectChangesApi.update(projectId, cr.id, data)
      : projectChangesApi.create(projectId, data),
    onSuccess: () => { validation.setErrors({}); qc.invalidateQueries({ queryKey: ['changes'] }); qc.invalidateQueries({ queryKey: ['all-pending-crs'] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  const submit = () => {
    const result = validation.validateForm(form)
    if (!result.success) return
    mutate(result.data)
  }

  return (
    <Modal open title={isEdit ? t('changes.edit_cr_title', { code: cr.code }) : t('changes.new_cr_title')} onClose={onClose}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" error={campos.de('title') ?? validation.errors.title} label={t('changes.titulo')} id={`${idPrefix}-title`} value={form.title} onChange={set('title')} placeholder={t('changes.titulo_de_la_solicitud')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('description') ?? validation.errors.description} label={t('changes.descripcion')} id={`${idPrefix}-description`} value={form.description} onChange={set('description')} rows={3} placeholder={t('changes.describe_el_cambio_solicitado')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('justification') ?? validation.errors.justification} label={t('changes.justificacion')} id={`${idPrefix}-justification`} value={form.justification} onChange={set('justification')} rows={2} placeholder={t('changes.justificacion_del_cambio')} />
        <Select error={campos.de('impact') ?? validation.errors.impact} label={t('changes.impact')} placeholder={false} id={`${idPrefix}-impact`} value={form.impact} onChange={set('impact')}>
          {Object.entries(IMPACT_CFG).map(([v, c]) => <option key={v} value={v}>{t(c.labelKey)}</option>)}
        </Select>
        <Input error={campos.de('cost_impact') ?? validation.errors.cost_impact} label={t('changes.cost_impact_label', { symbol: fmtMoneda.simbolo })} id={`${idPrefix}-cost-impact`} type="number" value={form.cost_impact} onChange={set('cost_impact')} placeholder={t('changes.cost_impact_ph')} />
        <Input error={campos.de('schedule_impact_days') ?? validation.errors.schedule_impact_days} label={t('changes.impacto_en_plazo_dias')} id={`${idPrefix}-schedule-impact`} type="number" value={form.schedule_impact_days} onChange={set('schedule_impact_days')} placeholder={t('changes.extra_days_ph')} />
        <Input error={campos.de('scope_impact') ?? validation.errors.scope_impact} label={t('changes.scope_impact_label')} id={`${idPrefix}-scope-impact`} value={form.scope_impact} onChange={set('scope_impact')} placeholder={t('changes.impacto_en_el_alcance')} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={submit} disabled={isPending} loading={isPending}>
          {isPending ? t('common.saving') : isEdit ? t('common.save') : t('changes.create_cr')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}
