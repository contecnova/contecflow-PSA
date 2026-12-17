/** Alta y edición de un contrato de reconocimiento de ingresos (ASC 606). El proyecto solo se elige al crearlo. */
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { revenueRecognitionApi } from '../../services/api'
import type { ContratoAsc606 } from '../../services/api/tipos-finanzas'
import { Button, Checkbox, Input, Modal, PieDeModal, Select, Textarea, useErroresDeCampo } from '../ui'
import DateInput from '../ui/DateInput'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useListaDeProyectos } from '../../hooks/useListas'
import { useOrgSettings } from '../../hooks/useOrgSettings'
import { extractErr } from '../../utils/helpers'
import { ASC_METHODS, metodo } from './metodos'

const ERRORES = ['project_id', 'name', 'method', 'contract_value', 'currency', 'start_date', 'end_date', 'duration_months', 'notes'] as const

export default function FormularioDeContratoDeIngresos({ contrato, onClose }: { contrato?: ContratoAsc606; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const { currency, currencies } = useOrgSettings()
  const { data: projects = [] } = useListaDeProyectos()
  const [form, setForm] = useState({
    project_id: contrato?.project_id ?? '', name: contrato?.name ?? '', method: contrato?.method ?? 'over_time',
    contract_value: String(contrato?.contract_value ?? ''), currency: contrato?.currency ?? currency,
    start_date: contrato?.start_date ?? '', end_date: contrato?.end_date ?? '',
    duration_months: String(contrato?.duration_months ?? ''), notes: contrato?.notes ?? '', is_active: contrato?.is_active ?? true,
  })
  const poner = (cambio: Partial<typeof form>) => {
    setForm(f => ({ ...f, ...cambio }))
    ERRORES.filter(k => k in cambio).forEach(k => campos.limpiar(k))
  }
  const monedas = currencies.includes(form.currency) ? currencies : [form.currency, ...currencies]

  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => {
      const { project_id, is_active, ...resto } = form
      const datos = {
        ...resto, contract_value: parseFloat(form.contract_value) || 0,
        duration_months: form.duration_months ? parseInt(form.duration_months, 10) : null,
        start_date: form.start_date || null, end_date: form.end_date || null, notes: form.notes || null,
      }
      return contrato
        ? revenueRecognitionApi.updateContract(contrato.id, { ...datos, is_active })
        : revenueRecognitionApi.createContract({ ...datos, project_id })
    },
    onMutate: () => campos.limpiar(),
    onSuccess: () => {
      for (const clave of ['asc606-contracts', 'asc606-dashboard', 'asc606-entries']) void qc.invalidateQueries({ queryKey: [clave] })
      toast.success(t(contrato ? 'ingresos88.contrato_guardado' : 'revenue_page.contrato_creado'))
      onClose()
    },
    onError: e => { if (!campos.recoger(e)) toast.error(extractErr(e, t(contrato ? 'revenue_page.error_generico' : 'revenue_page.error_crear_contrato'))) },
  })

  return (
    <Modal open onClose={onClose} title={contrato ? t('ingresos88.editar_contrato', { nombre: contrato.name }) : t('revenue.nuevo_contrato_asc_606')}>
      <div className="u-stack-14">
        <Select label={t('revenue_page.proyecto')} placeholder={false} id={`${idCampo}-4`} value={form.project_id} disabled={!!contrato}
          error={campos.de('project_id')} onChange={e => poner({ project_id: e.target.value })}>
          <option value="">{t('revenue_page.seleccionar_proyecto')}</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.name} ({p.code})</option>)}
        </Select>
        <Input label={t('revenue.nombre_del_contrato')} id={`${idCampo}-5`} value={form.name} error={campos.de('name')}
          onChange={e => poner({ name: e.target.value })} placeholder={t('revenue_page.nombre_contrato_ph')} />
        <Select label={t('revenue.metodo_de_reconocimiento')} placeholder={false} id={`${idCampo}-6`} value={form.method} error={campos.de('method')}
          onChange={e => poner({ method: e.target.value as typeof form.method })}>
          {ASC_METHODS.map(k => { const v = metodo(t, k); return <option key={k} value={k}>{v.label} — {v.desc}</option> })}
        </Select>
        <div className="ui-rejilla-campos">
          <Input label={t('revenue.valor_del_contrato_2')} id={`${idCampo}-7`} type="number" value={form.contract_value} error={campos.de('contract_value')}
            onChange={e => poner({ contract_value: e.target.value })} placeholder="50000" />
          <Select label={t('revenue_page.moneda')} placeholder={false} id={`${idCampo}-8`} value={form.currency} error={campos.de('currency')}
            onChange={e => poner({ currency: e.target.value })}>
            {monedas.map(c => <option key={c} value={c}>{c}</option>)}
          </Select>
        </div>
        <div className="ui-rejilla-campos">
          <DateInput label={t('revenue_page.fecha_inicio')} id={`${idCampo}-9`} value={form.start_date} error={campos.de('start_date')} onChange={e => poner({ start_date: e.target.value })} />
          <DateInput label={t('revenue_page.fecha_fin')} id={`${idCampo}-10`} value={form.end_date} error={campos.de('end_date')} onChange={e => poner({ end_date: e.target.value })} />
        </div>
        {form.method === 'straight_line' && (
          <Input label={t('revenue.duracion_meses_alternativa_a_fecha_fin')} id={`${idCampo}-11`} type="number" value={form.duration_months} error={campos.de('duration_months')}
            onChange={e => poner({ duration_months: e.target.value })} placeholder="12" />
        )}
        <Textarea label={t('revenue_page.notas')} id={`${idCampo}-12`} value={form.notes} error={campos.de('notes')} onChange={e => poner({ notes: e.target.value })} rows={2} />
        {contrato && <Checkbox checked={form.is_active} onChange={is_active => poner({ is_active })} label={t('ingresos88.contrato_activo')} />}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('revenue_page.cancelar')}</Button>
          <Button onClick={() => guardar()} loading={isPending} disabled={!form.project_id || !form.name.trim()}>
            {t(contrato ? 'revenue_page.guardar' : 'revenue_page.crear_contrato')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
