/** Obligaciones de desempeño de un contrato de ingresos: ver, crear, editar, dar por cumplida y borrar. */
import { useId, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ListChecks, Pencil, Plus, Trash2 } from 'lucide-react'
import { revenueRecognitionApi } from '../../services/api'
import type { ObligacionAsc606 as Obligation } from '../../services/api/tipos-finanzas'
import { Button, Checkbox, EmptyState, IconButton, Input, Modal, Select, Spinner, Textarea, useErroresDeCampo } from '../ui'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { ASC_METHODS, fmtEur, metodo } from './metodos'

type ObligationPayload = { name: string; method: string; standalone_price: number; notes: string; is_satisfied: boolean }
const VACIA = { name: '', method: 'over_time', standalone_price: '', notes: '', is_satisfied: false }

export default function ObligacionesDeIngresos({ contractId, onClose, currency }: { contractId: string; onClose: () => void; currency: string }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Obligation | null>(null)
  const [form, setForm] = useState(VACIA)
  const gestiona = useAuth().puede('finanzas.responsables')

  const { data: obs = [], isLoading } = useQuery<Obligation[]>({
    queryKey: ['asc606-obligations', contractId],
    queryFn: () => revenueRecognitionApi.obligations(contractId).then(r => r.data),
  })

  const reset = () => { setForm(VACIA); setEditing(null); setShowForm(false) }

  const camposB = useErroresDeCampo()
  const msgB = (k: string) => camposB.de(k) ? <div className="u-field-error">{camposB.de(k)}</div> : null
  const { mutate: save, isPending: saving } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: (d: ObligationPayload) => editing
      ? revenueRecognitionApi.updateObligation(editing.id, d).then(r => r.data)
      : revenueRecognitionApi.createObligation(contractId, d).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['asc606-obligations', contractId] }); reset() },
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, t('revenue_page.error_guardar_obligacion'))) },
  })

  const { mutate: del } = useMutation({
    mutationFn: (id: string) => revenueRecognitionApi.deleteObligation(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['asc606-obligations', contractId] }),
    onError: e => toast.error(extractErr(e, t('revenue_page.error_generico'))),
  })

  return (
    <Modal open onClose={onClose} title={t('revenue.obligaciones_de_desempeno')}>
      <div className="u-stack-12">
        {isLoading ? <Spinner /> : obs.length === 0 && !showForm ? (
          <EmptyState icon={<ListChecks />} title={t('revenue.sin_obligaciones')} description={t('revenue_page.sin_obligaciones_desc')} />
        ) : (
          <div className="u-stack-8">
            {obs.map(ob => {
              const mCfg = metodo(t, ob.method)
              return (
                <div key={ob.id} className="ds-card ds-card--compacto rev-ob">
                  <div className="u-flex1-min0">
                    <div className="rev-ob__name">{ob.name}</div>
                    <div className="u-text2-xs-mt2 rev-metodo">
                      {mCfg.icon} {mCfg.label}
                      {(ob.standalone_price ?? 0) > 0 && <span className="rev-ob__extra">{fmtEur(ob.standalone_price ?? 0, currency)}</span>}
                      {ob.is_satisfied && <span className="rev-ob__done"><CheckCircle2 size={12} aria-hidden /> {t('revenue_page.completada')}{ob.satisfied_date && ` · ${fmtDate(ob.satisfied_date)}`}</span>}
                    </div>
                    {ob.notes && <p className="u-text2-sm u-prewrap">{ob.notes}</p>}
                  </div>
                  {gestiona && <div className="rev-ob__actions">
                    <IconButton variante="caja" type="button"
                      ariaLabel={t('revenue_page.editar_obligacion', { nombre: ob.name })} title={t('revenue_page.editar')}
                      onClick={() => { setEditing(ob); setForm({ name:ob.name, method:ob.method||'over_time', standalone_price:String(ob.standalone_price||''), notes:ob.notes||'', is_satisfied:ob.is_satisfied }); setShowForm(true) }}>
                      <Pencil aria-hidden />
                    </IconButton>
                    <IconButton variante="caja" tono="peligro" type="button"
                      ariaLabel={t('revenue_page.borrar_obligacion', { nombre: ob.name })} title={t('revenue_page.borrar')}
                      onClick={() => openConfirmGlobal({ message: t('revenue_page.confirmar_borrar_obligacion', { nombre: ob.name }), danger: true, onConfirm: () => del(ob.id) })}>
                      <Trash2 aria-hidden />
                    </IconButton>
                  </div>}
                </div>
              )
            })}
          </div>
        )}

        {showForm ? (
          <div className="rev-ob-form">
            <div className="ui-rejilla-campos">
              <Input error={camposB.de('name')} label={t('revenue_page.nombre')} id={`${idCampo}-1`} value={form.name} onChange={e=>setForm(f=>({...f,name:e.target.value}))} placeholder={t('revenue.ej_fase_1_analisis')} />
              <Select error={camposB.de('method')} label={t('revenue.metodo')} placeholder={false} id={`${idCampo}-2`} value={form.method} onChange={e=>setForm(f=>({...f,method:e.target.value}))}>
                {ASC_METHODS.map(k => { const v = metodo(t, k); return <option key={k} value={k}>{v.label}</option> })}
              </Select>
            </div>
            <div>
              <Input label={t('revenue_page.precio_independiente')} id={`${idCampo}-3`} type="number" value={form.standalone_price} onChange={e=>setForm(f=>({...f,standalone_price:e.target.value}))} placeholder="0" />{msgB('standalone_price')}
            </div>
            <div>
              <Textarea label={t('revenue_page.notas')} id={`${idCampo}-4`} value={form.notes} onChange={e=>setForm(f=>({...f,notes:e.target.value}))} rows={2} />{msgB('notes')}
            </div>
            <Checkbox checked={form.is_satisfied} onChange={is_satisfied => setForm(f => ({ ...f, is_satisfied }))} label={t('ingresos88.obligacion_cumplida')} />
            <div className="u-actions-8">
              <Button variant="secondary" onClick={reset}>{t('revenue_page.cancelar')}</Button>
              <Button onClick={() => save({ ...form, standalone_price: parseFloat(form.standalone_price)||0 })} disabled={!form.name.trim()} loading={saving}>
                {editing ? t('revenue_page.guardar') : t('revenue_page.anadir')}
              </Button>
            </div>
          </div>
        ) : gestiona && (
          <div>
            <Button variant="secondary" icon={<Plus />} onClick={() => setShowForm(true)}>{t('revenue.anadir_obligacion')}</Button>
          </div>
        )}
      </div>
    </Modal>
  )
}

