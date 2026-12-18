import { Input, Select, Textarea, UserSelect } from '../ui'
import type { ErroresDeCampo } from '../ui'
import { ClientSelect } from '../ui/EntitySelect'
import { useAppT } from '../../i18n/AppLangContext'
import type { Oportunidad } from '../../services/api/tipos-personas'

export type OppForm = {
  name: string; client_name: string; stage: string; probability: number | string;
  expected_revenue: number | string; expected_close_date: string; description: string
  // Revisión 2026-11: lo que la conversión lleva al proyecto (cliente, tarifa) y al contrato de ingresos (tipo).
  client_id: string; contract_type: string; hourly_rate: number | string
  expected_start_date: string; expected_duration_weeks: number | string
  owner_id: string; contact_name: string; notes: string; lost_reason: string
}
export const TIPOS_DE_CONTRATO = ['time_material', 'fixed_price', 'retainer', 'hourly_bag'] as const
export function emptyForm(): OppForm {
  return {
    name: '',
    client_name: '',
    stage: 'lead',
    probability: 50,
    expected_revenue: '',
    expected_close_date: '',
    description: '',
    client_id: '', contract_type: '', hourly_rate: '', expected_start_date: '', expected_duration_weeks: '',
    owner_id: '', contact_name: '', notes: '', lost_reason: '',
  }
}
export function formDe(o: Oportunidad): OppForm {
  return {
    name: o.name || '', client_name: o.client_name || '', stage: o.stage || 'lead', probability: o.probability ?? 50,
    expected_revenue: o.expected_revenue ?? '', expected_close_date: o.expected_close_date || '', description: o.description || '',
    client_id: o.client_id || '', contract_type: o.contract_type || '', hourly_rate: o.hourly_rate ?? '',
    expected_start_date: o.expected_start_date || '', expected_duration_weeks: o.expected_duration_weeks ?? '',
    owner_id: o.owner_id || '', contact_name: o.contact_name || '', notes: o.notes || '', lost_reason: o.lost_reason || '',
  }
}
const numOrNull = (v: number | string) => (v === '' || v === null ? null : Number(v))
export function cuerpoDe(f: OppForm) {
  return {
    name: f.name.trim(), client_name: f.client_name.trim(), probability: Number(f.probability) || 0,
    expected_revenue: numOrNull(f.expected_revenue), expected_close_date: f.expected_close_date || null,
    description: f.description.trim() || null, client_id: f.client_id || null, contract_type: f.contract_type || null,
    hourly_rate: numOrNull(f.hourly_rate), expected_start_date: f.expected_start_date || null,
    expected_duration_weeks: numOrNull(f.expected_duration_weeks), contact_name: f.contact_name.trim() || null, notes: f.notes.trim() || null,
    // Sin elegir, la lleva quien la crea.
    ...(f.owner_id ? { owner_id: f.owner_id } : {}), ...(f.lost_reason.trim() ? { lost_reason: f.lost_reason.trim() } : {}),
  }
}

/** Los campos de una oportunidad: en el alta y al editarla. */
export default function CamposDeOportunidad({ form, setForm, campos }: { form: OppForm; setForm: (f: (c: OppForm) => OppForm) => void; campos: ErroresDeCampo }) {
  const t = useAppT()
  const campo = (k: keyof OppForm) => (event: { target: { value: string } }) => { campos.limpiar(k); setForm(c => ({ ...c, [k]: event.target.value })) }
  return (
    <div className="ui-rejilla-campos">
      <Input label={t('pipeline.opportunity_name')} value={form.name} onChange={campo('name')} required placeholder={undefined} hint={undefined} error={campos.de('name')} />
      <div>
        <ClientSelect label={t('pipeline.cliente_existente')} value={form.client_id} placeholder={t('pipeline.cliente_nuevo')}
          onChange={(id, cliente) => { campos.limpiar('client_id'); setForm(c => ({ ...c, client_id: id, client_name: cliente ? (cliente.name ?? '') : c.client_name })) }} />
        {campos.de('client_id') && <div className="u-field-error">{campos.de('client_id')}</div>}
      </div>
      {!form.client_id && <Input label={t('pipeline.client_name')} value={form.client_name} onChange={campo('client_name')} required placeholder={undefined} hint={undefined} error={campos.de('client_name')} />}
      <Input label={t('pipeline.value')} type="number" value={form.expected_revenue} onChange={campo('expected_revenue')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('expected_revenue')} />
      <Input label={t('pipeline.probability')} type="number" value={form.probability} onChange={campo('probability')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('probability')} />
      <Select label={t('pipeline.tipo_de_contrato')} value={form.contract_type} onChange={campo('contract_type')} error={campos.de('contract_type')}
        options={[{ value: '', label: '—' }, ...TIPOS_DE_CONTRATO.map(c => ({ value: c, label: t(`pipeline.contrato_${c}`) }))]} />
      <Input label={t('pipeline.tarifa_hora')} type="number" value={form.hourly_rate} onChange={campo('hourly_rate')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('hourly_rate')} />
      <Input label={t('pipeline.inicio_previsto')} type="date" value={form.expected_start_date} onChange={campo('expected_start_date')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('expected_start_date')} />
      <Input label={t('pipeline.duracion_semanas')} type="number" value={form.expected_duration_weeks} onChange={campo('expected_duration_weeks')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('expected_duration_weeks')} />
      <Input label={t('pipeline.expected_close')} type="date" value={form.expected_close_date} onChange={campo('expected_close_date')} placeholder={undefined} required={undefined} hint={undefined} error={campos.de('expected_close_date')} />
      <UserSelect label={t('pagina_pipe.responsable')} value={form.owner_id} onChange={(id: string) => { campos.limpiar('owner_id'); setForm(c => ({ ...c, owner_id: id })) }} />
      <Input label={t('oportunidad88.contacto')} value={form.contact_name} onChange={campo('contact_name')} error={campos.de('contact_name')} />
      {form.stage === 'lost' && <Input label={t('oportunidad88.motivo_perdida')} value={form.lost_reason} onChange={campo('lost_reason')} error={campos.de('lost_reason')} />}
      <Textarea className="ui-rejilla-campos__ancho" label={t('pipeline.descripcion')} value={form.description} onChange={campo('description')} rows={3} error={campos.de('description')} />
      <Textarea className="ui-rejilla-campos__ancho" label={t('oportunidad88.notas')} value={form.notes} onChange={campo('notes')} rows={2} error={campos.de('notes')} />
    </div>
  )
}
