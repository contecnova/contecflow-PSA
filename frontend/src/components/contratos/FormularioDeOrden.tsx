/** Orden de trabajo de un contrato: alta y edición con el mismo formulario (PENDIENTE 88: antes solo cambiaba de estado). */
import { useMemo, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { z } from 'zod'
import { contractsApi } from '../../services/api'
import type { OrdenDeTrabajo } from '../../services/api/tipos-finanzas'
import { Button, Input, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormValidation } from '../../hooks/useFormValidation'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { extractErr } from '../../utils/helpers'
import { numeroOpcional } from './comun'

type Traductor = ReturnType<typeof useAppT>

function crearEsquemaOT(t: Traductor) {
  return z.object({
    name: z.string().trim().min(1, t('contractspage.err_nombre_ot')),
    amount: numeroOpcional(t('contractspage.err_importe_negativo')),
    hours: numeroOpcional(t('contractspage.err_horas_negativas')),
    description: z.string().optional(),
    start_date: z.string().optional(),
    end_date: z.string().optional(),
  }).superRefine((values, ctx) => {
    if (values.start_date && values.end_date && values.end_date < values.start_date) {
      ctx.addIssue({ code: 'custom', path: ['end_date'], message: t('contractspage.err_fin_antes_inicio_ot') })
    }
  })
}

export default function FormularioDeOrden({ contratoId, orden, onClose }: { contratoId: string; orden?: OrdenDeTrabajo; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState<Record<string, string>>({
    name: orden?.name ?? '', amount: String(orden?.amount ?? ''), hours: String(orden?.hours ?? ''),
    start_date: orden?.start_date ?? '', end_date: orden?.end_date ?? '', description: orden?.description ?? '',
  })
  const validacion = useFormValidation(useMemo(() => crearEsquemaOT(t), [t]))
  const campos = useErroresDeCampo()
  const errores = validacion.errors as Record<string, string | undefined>
  const campo = (k: string) => ({
    value: form[k], error: campos.de(k) ?? errores[k],
    onChange: (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      const valor = e.target.value
      setForm(f => ({ ...f, [k]: valor })); validacion.clearFieldError(k); campos.limpiar(k)
    },
  })
  const guardar = useMutation<unknown, unknown, Record<string, unknown>>({
    mutationFn: datos => orden ? contractsApi.updateWorkOrder(contratoId, orden.id, datos) : contractsApi.createWorkOrder(contratoId, datos),
    onMutate: () => campos.limpiar(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['contracts'] })
      void qc.invalidateQueries({ queryKey: ['contract', contratoId] })
      toast.success(t('contratos.ot_guardada'))
      onClose()
    },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const enviar = () => {
    const r = validacion.validateForm(form)
    if (r.success) guardar.mutate(Object.fromEntries(Object.entries(r.data).map(([k, v]) => [k, v === '' || v === undefined ? null : v])))
  }
  return (
    <div className="ctr-wo-form">
      <div className="ui-rejilla-campos">
        <Input {...campo('name')} label={t('contracts.nombre_de_la_orden')} />
        <Input {...campo('amount')} type="number" min={0} label={t('contractspage.dato_importe')} />
        <Input {...campo('hours')} type="number" min={0} label={t('contractspage.horas')} />
        <DateInput {...campo('start_date')} label={t('contractspage.fecha_inicio')} />
        <DateInput {...campo('end_date')} label={t('contractspage.fecha_fin')} />
        <Textarea {...campo('description')} className="ui-rejilla-campos__ancho" rows={3} label={t('common.description')} />
      </div>
      <div className="u-row-8">
        <Button size="sm" onClick={enviar} loading={guardar.isPending}>{t(orden ? 'common.save' : 'contractspage.crear_ot')}</Button>
        <Button size="sm" variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
      </div>
    </div>
  )
}
