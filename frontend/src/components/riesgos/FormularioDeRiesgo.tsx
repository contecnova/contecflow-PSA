/** Alta y edición de un riesgo: el mismo formulario en el registro y en la ficha del proyecto. */
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { risksApi } from '../../services/api'
import { Button, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useListaDeUsuarios } from '../../hooks/useListas'
import { extractErr } from '../../utils/helpers'
import { CATEGORIES, IMPACT_OPTIONS, PROB_OPTIONS, RESPONSE_TYPES, STATUS_OPTIONS, type RiskItem } from './comun'

type UserItem = { id: string | number; full_name?: string }

type RiskFormState = {
  title: string
  description: string
  category: string
  probability: RiskItem['probability']
  impact: RiskItem['impact']
  status: RiskItem['status']
  mitigation_plan: string
  contingency_plan: string
  response_type: string
  owner_id: string
  review_date: string
  cost_impact_min: number | string
  cost_impact_max: number | string
  schedule_impact_days: number | string
  notes: string
}

/** Lo que se vacía se manda como nulo: se puede quitar un responsable, una fecha o un importe. */
const cuerpo = (f: RiskFormState) => Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v === '' ? null : v]))

export default function FormularioDeRiesgo({ risk, projectId, onClose }: { risk?: RiskItem | null; projectId: string | number; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const isEdit = !!risk?.id
  const { data: usersRaw = [] } = useListaDeUsuarios()
  const users = usersRaw as unknown as UserItem[]
  const [form, setForm] = useState<RiskFormState>({
    title: risk?.title || '',
    description: risk?.description || '',
    category: risk?.category || 'technical',
    probability: risk?.probability || 'medium',
    impact: risk?.impact || 'moderate',
    status: risk?.status || 'identified',
    mitigation_plan: risk?.mitigation_plan || '',
    contingency_plan: risk?.contingency_plan || '',
    response_type: risk?.response_type || 'mitigate',
    owner_id: risk?.owner_id != null ? String(risk.owner_id) : '',
    review_date: risk?.review_date || '',
    cost_impact_min: risk?.cost_impact_min || '',
    cost_impact_max: risk?.cost_impact_max || '',
    schedule_impact_days: risk?.schedule_impact_days || '',
    notes: risk?.notes || '',
  })
  const set = <K extends keyof RiskFormState>(k: K) => (e: { target: { value: string } }) => { campos.limpiar(k); setForm(f => ({ ...f, [k]: e.target.value as RiskFormState[K] })) }

  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (data: RiskFormState) => isEdit && risk
      ? risksApi.update(projectId, risk.id, cuerpo(data))
      : risksApi.create(projectId, cuerpo(data)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['risks'] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('risks_page.error_generico'))) },
  })

  return (
    <Modal open title={isEdit ? t('risks.edit_title') : t('risks.new_title')} onClose={onClose}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" error={campos.de('title')} label={t('risks.form.title')} id={`${idCampo}-1`} value={form.title} onChange={set('title')} placeholder={t('risks.form.title_ph')} required aria-required="true" />
        <Select error={campos.de('category')} label={t('risks.form.category')} placeholder={false} id={`${idCampo}-2`} value={form.category} onChange={set('category')}>
          {CATEGORIES.map(c => <option key={c} value={c}>{t(`risks.options.cat_${c}`)}</option>)}
        </Select>
        <Select error={campos.de('status')} label={t('risks.form.status')} placeholder={false} id={`${idCampo}-3`} value={form.status} onChange={set('status')}>
          {STATUS_OPTIONS.map(s => <option key={s} value={s}>{t(`risks.options.status_${s}`)}</option>)}
        </Select>
        <Select error={campos.de('probability')} label={t('risks.form.prob')} placeholder={false} id={`${idCampo}-4`} value={form.probability} onChange={set('probability')}>
          {PROB_OPTIONS.map(p => <option key={p} value={p}>{t(`risks.options.prob_${p}`)}</option>)}
        </Select>
        <Select error={campos.de('impact')} label={t('risks.form.impact')} placeholder={false} id={`${idCampo}-5`} value={form.impact} onChange={set('impact')}>
          {IMPACT_OPTIONS.map(i => <option key={i} value={i}>{t(`risks.options.impact_${i}`)}</option>)}
        </Select>
        <Select error={campos.de('response_type')} label={t('risks.form.response_type')} placeholder={false} id={`${idCampo}-6`} value={form.response_type} onChange={set('response_type')}>
          {RESPONSE_TYPES.map(r => <option key={r} value={r}>{t(`risks.options.resp_${r}`)}</option>)}
        </Select>
        <Select error={campos.de('owner_id')} label={t('risks.form.owner')} placeholder={false} id={`${idCampo}-7`} value={form.owner_id} onChange={set('owner_id')}>
          <option value="">{t('risks.form.unassigned')}</option>
          {users.map(u => <option key={u.id} value={String(u.id)}>{u.full_name}</option>)}
        </Select>
        <Input error={campos.de('cost_impact_min')} label={t('risks_page.coste_min')} id={`${idCampo}-8`} type="number" value={form.cost_impact_min} onChange={set('cost_impact_min')} placeholder={t('risks.form.cost_min_ph')} />
        <Input error={campos.de('cost_impact_max')} label={t('risks_page.coste_max')} id={`${idCampo}-9`} type="number" value={form.cost_impact_max} onChange={set('cost_impact_max')} placeholder={t('risks.form.cost_max_ph')} />
        <Input error={campos.de('schedule_impact_days')} label={t('risks.form.days_impact')} id={`${idCampo}-10`} type="number" value={form.schedule_impact_days} onChange={set('schedule_impact_days')} placeholder={t('risks.form.days_impact_ph')} />
        <DateInput error={campos.de('review_date')} label={t('risks.form.review_date')} id={`${idCampo}-11`} value={form.review_date} onChange={set('review_date')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('description')} label={t('risks.form.description')} id={`${idCampo}-12`} value={form.description} onChange={set('description')} rows={2} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('mitigation_plan')} label={t('risks.form.mitigation_plan')} id={`${idCampo}-13`} value={form.mitigation_plan} onChange={set('mitigation_plan')} rows={2} placeholder={t('risks.form.mitigation_plan_ph')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('contingency_plan')} label={t('risks.form.contingency_plan')} id={`${idCampo}-14`} value={form.contingency_plan} onChange={set('contingency_plan')} rows={2} placeholder={t('risks.form.contingency_plan_ph')} />
        <Textarea className="ui-rejilla-campos__ancho" error={campos.de('notes')} label={t('risks_page.notas')} id={`${idCampo}-15`} value={form.notes} onChange={set('notes')} rows={2} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('risks.form.cancel')}</Button>
        <Button onClick={() => mutate(form)} disabled={isPending || !form.title} loading={isPending}>
          {isPending ? t('risks.form.saving') : isEdit ? t('risks.form.save') : t('risks.form.create')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}
