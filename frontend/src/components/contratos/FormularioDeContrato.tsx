/** Alta y edición de un contrato de servicio. */
import { useId, useMemo, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { contractsApi } from '../../services/api'
import type { ContratoDeServicio as Contract } from '../../services/api/tipos-finanzas'
import { Button, ClientSelect, FormField, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useFormValidation } from '../../hooks/useFormValidation'
import { useListaDeProyectos } from '../../hooks/useListas'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { extractErr } from '../../utils/helpers'
import { CONTRACT_TYPES, ESTADOS_SIGUIENTES, STATUS_COLOR, numeroOpcional } from './comun'

type Traductor = ReturnType<typeof useAppT>
type ApiErr = { response?: { data?: { detail?: string } } }

/** `alta`: al editar no se exige la ficha del cliente (hay contratos que solo llevan su nombre). */
function crearEsquemaContrato(t: Traductor, alta: boolean) {
  return z.object({
    name: z.string().trim().min(1, t('contractspage.err_nombre')),
    project_id: z.string().trim().min(1, t('contractspage.err_proyecto')),
    client_id: z.union([z.string(), z.number()]).refine((v) => !alta || `${v}`.trim().length > 0, t('contractspage.err_cliente')),
    client_name: z.string().optional(),
    client_contact: z.string().optional(),
    contract_type: z.enum(CONTRACT_TYPES),
    status: z.enum(['draft', 'active', 'expired', 'cancelled']),
    total_amount: numeroOpcional(t('contractspage.err_importe_negativo')),
    hourly_rate: numeroOpcional(t('contractspage.err_tarifa_negativa')),
    hours_bag: numeroOpcional(t('contractspage.err_horas_negativas')),
    monthly_retainer: numeroOpcional(t('contractspage.err_retainer_negativo')),
    start_date: z.string().optional(),
    end_date: z.string().optional(),
    signed_date: z.string().optional(),
    payment_terms: z.string().optional(),
    notes: z.string().optional(),
  }).superRefine((values, ctx) => {
    if (values.start_date && values.end_date && values.end_date < values.start_date) {
      ctx.addIssue({ code: 'custom', path: ['end_date'], message: t('contractspage.err_fin_antes_inicio') })
    }
    if (values.contract_type === 'fixed_price' && typeof values.total_amount !== 'number') {
      ctx.addIssue({ code: 'custom', path: ['total_amount'], message: t('contractspage.err_importe_obligatorio') })
    }
    if (values.contract_type === 'time_material' && typeof values.hourly_rate !== 'number') {
      ctx.addIssue({ code: 'custom', path: ['hourly_rate'], message: t('contractspage.err_tarifa_tm') })
    }
    if (values.contract_type === 'hourly_bag') {
      if (typeof values.hours_bag !== 'number') {
        ctx.addIssue({ code: 'custom', path: ['hours_bag'], message: t('contractspage.err_bolsa_obligatoria') })
      }
      if (typeof values.hourly_rate !== 'number') {
        ctx.addIssue({ code: 'custom', path: ['hourly_rate'], message: t('contractspage.err_tarifa_bolsa') })
      }
    }
    if (values.contract_type === 'retainer' && typeof values.monthly_retainer !== 'number') {
      ctx.addIssue({ code: 'custom', path: ['monthly_retainer'], message: t('contractspage.err_retainer_obligatorio') })
    }
  })
}

export default function FormularioDeContrato({ contract, onClose }: { contract?: Contract | null; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const idCampo = useId()
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const isEdit = !!contract?.id
  // Vigente, vencido o cancelado: el servidor ya no deja cambiar cliente, tipo ni inicio (el proyecto, nunca).
  const fijo = isEdit && contract.status !== 'draft'
  const clienteFijo = fijo && !!contract.client_id
  const estados = isEdit ? ESTADOS_SIGUIENTES[contract.status] : Object.keys(STATUS_COLOR)
  const { data: projects = [] } = useListaDeProyectos() // 23-11-2026 (04 A8): lista compartida
  const [form, setForm] = useState({
    name: contract?.name || '',
    project_id: contract?.project_id || '',
    client_id: contract?.client_id || '',
    client_name: contract?.client_name || '',
    client_contact: contract?.client_contact || '',
    contract_type: contract?.contract_type || 'time_material',
    status: contract?.status || 'draft',
    total_amount: contract?.total_amount || '',
    hourly_rate: contract?.hourly_rate || '',
    hours_bag: contract?.hours_bag || '',
    monthly_retainer: contract?.monthly_retainer || '',
    start_date: contract?.start_date || '',
    end_date: contract?.end_date || '',
    signed_date: contract?.signed_date || '',
    payment_terms: contract?.payment_terms || '',
    notes: contract?.notes || '',
  })
  const contractSchema = useMemo(() => crearEsquemaContrato(t, !isEdit), [t, isEdit])
  const validation = useFormValidation(contractSchema)
  const campos = useErroresDeCampo()
  const errs = { ...campos.errores, ...(validation.errors as Record<string, string | undefined>) }
  const set = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setForm(f => ({ ...f, [k]: e.target.value }))
    validation.clearFieldError(k)
    campos.limpiar(k)
  }

  const { mutate, isPending } = useMutation({
    mutationFn: (data: Record<string, unknown>) => isEdit ? contractsApi.update(contract!.id, data) : contractsApi.create(data),
    onMutate: () => campos.limpiar(),
    onSuccess: () => { validation.setErrors({}); qc.invalidateQueries({ queryKey: ['contracts'] }); qc.invalidateQueries({ queryKey: ['contract'] }); qc.invalidateQueries({ queryKey: ['client-contracts'] }); qc.invalidateQueries({ queryKey: ['client-detail'] }); qc.invalidateQueries({ queryKey: ['clients'] }); onClose() },
    onError: (e: ApiErr) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  const submit = () => {
    const result = validation.validateForm(form)
    if (!result.success) return
    const { project_id, client_id, contract_type, start_date, ...datos } = result.data
    mutate({
      ...datos, ...(isEdit ? {} : { project_id }),
      ...(clienteFijo ? {} : { client_id: client_id || null }), ...(fijo ? {} : { contract_type, start_date: start_date || null }),
    })
  }

  const tarifaHora = (
    <Input label={t('contractspage.tarifa_hora', { simbolo: fmtMoneda.simbolo })} id={`${idCampo}-tarifa`} type="number" value={form.hourly_rate} onChange={set('hourly_rate')} placeholder={t('contracts.tarifa_por_hora')} error={errs.hourly_rate} />
  )

  return (
    <Modal open title={isEdit ? t('contractspage.editar_contrato') : t('contractspage.nuevo_contrato')} onClose={onClose}>
      {fijo && <p className="u-text2-sm u-mb-16">{t('contratos.vigente_no_cambia')}</p>}
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" label={t('contractspage.campo_nombre')} id={`${idCampo}-a186`} value={form.name} onChange={set('name')} placeholder={t('contracts.nombre_del_contrato')} error={errs.name} />
        <Select error={errs.project_id} label={t('contractspage.campo_proyecto')} placeholder={false} id={`${idCampo}-1`} value={form.project_id} onChange={set('project_id')} disabled={isEdit}>
          <option value="">{t('contractspage.seleccionar')}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
        </Select>
        <FormField label={t('contractspage.campo_cliente')} error={errs.client_id}>
          {clienteFijo ? <Input aria-label={t('contractspage.campo_cliente')} value={form.client_name} disabled /> : <ClientSelect id={`${idCampo}-a199`}
            value={String(form.client_id)}
            onChange={(id, client) => {
              setForm(f => ({ ...f, client_id: id, client_name: client ? (client.name ?? '') : '' }))
              validation.clearFieldError('client_id')
              campos.limpiar('client_id')
            }}
            placeholder={t('contractspage.seleccionar_cliente')}
          />}
        </FormField>
        <Select error={errs.contract_type} label={t('contracts.tipo_de_contrato')} placeholder={false} id={`${idCampo}-2`} value={form.contract_type} onChange={set('contract_type')} disabled={fijo}>
          {CONTRACT_TYPES.map(v => <option key={v} value={v}>{t(`contractspage.tipo_${v}`)}</option>)}
        </Select>
        <Select error={errs.status} label={t('contractspage.campo_estado')} placeholder={false} id={`${idCampo}-3`} value={form.status} onChange={set('status')}>
          {estados.map(v => <option key={v} value={v}>{t(`contractspage.estado_${v}`)}</option>)}
        </Select>
        {form.contract_type === 'fixed_price' && (
          <Input label={t('contractspage.importe_total', { simbolo: fmtMoneda.simbolo })} id={`${idCampo}-importe`} type="number" value={form.total_amount} onChange={set('total_amount')} placeholder={t('contractspage.ph_importe_total')} error={errs.total_amount} />
        )}
        {form.contract_type === 'time_material' && tarifaHora}
        {form.contract_type === 'hourly_bag' && (
          <>
            <Input label={t('contracts.bolsa_de_horas')} id={`${idCampo}-bolsa`} type="number" value={form.hours_bag} onChange={set('hours_bag')} placeholder={t('contractspage.ph_horas_incluidas')} error={errs.hours_bag} />
            {tarifaHora}
          </>
        )}
        {form.contract_type === 'retainer' && (
          <Input label={t('contractspage.retainer_mensual', { simbolo: fmtMoneda.simbolo })} id={`${idCampo}-retainer`} type="number" value={form.monthly_retainer} onChange={set('monthly_retainer')} placeholder={t('contractspage.ph_importe_mensual')} error={errs.monthly_retainer} />
        )}
        <DateInput error={errs.start_date} label={t('contractspage.fecha_inicio')} id={`${idCampo}-4`} value={form.start_date} onChange={set('start_date')} disabled={fijo} />
        <Input error={errs.client_contact} label={t('contratos.contacto')} id={`${idCampo}-contacto`} value={form.client_contact} onChange={set('client_contact')} />
        <DateInput error={errs.end_date} label={t('contractspage.fecha_fin')} id={`${idCampo}-5`} value={form.end_date} onChange={set('end_date')} />
        <DateInput error={errs.signed_date} label={t('contractspage.fecha_firma')} id={`${idCampo}-6`} value={form.signed_date} onChange={set('signed_date')} />
        <Input error={errs.payment_terms} label={t('contracts.condiciones_de_pago')} id={`${idCampo}-pago`} value={form.payment_terms} onChange={set('payment_terms')} aria-label={t('contracts.condiciones_de_pago')} placeholder={t('contractspage.ph_condiciones_pago')} />
        <Textarea className="ui-rejilla-campos__ancho" error={errs.notes} label={t('contractspage.notas')} id={`${idCampo}-7`} value={form.notes} onChange={set('notes')} rows={2} />
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
        <Button onClick={submit} disabled={isPending} loading={isPending}>
          {isPending ? t('common.saving') : isEdit ? t('common.save') : t('contractspage.crear_contrato')}
        </Button>
      </PieDeModal>
    </Modal>
  )
}
