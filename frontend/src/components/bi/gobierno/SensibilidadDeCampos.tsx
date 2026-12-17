/**
 * Sensibilidad de los campos: clasificar, cambiar el nivel y quitar (PENDIENTE 88). Los campos del catálogo del motor
 * (`fuente: catalogo`) cambian de nivel pero no se quitan: su clasificación vive en la capa semántica.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, RefreshCw, Tags, Trash2 } from 'lucide-react'
import { Button, EmptyState, IconButton, Input, Select } from '../../ui'
import { useAuth } from '../../../context/AuthContext'
import { useConfirm } from '../../../context/ConfirmContext'
import { useToast } from '../../../context/ToastContext'
import { useAppT } from '../../../i18n/AppLangContext'
import { biGovernanceAuditApi } from '../../../services/api'
import type { NivelDeSensibilidadBi, SensibilidadDeCampoBi } from '../../../services/api/tipos-grc'
import { STALE_NEAR_LIVE_MS } from '../../../constants/timings'
import { extractErr } from '../../../utils/helpers'
import { humanizar } from '../../../lib/legible'

const CLAVE = ['data-gov-fields']
const NIVELES: readonly NivelDeSensibilidadBi[] = ['public', 'internal', 'confidential', 'restricted']
const COLOR: Record<NivelDeSensibilidadBi, string> = { restricted: 'danger', confidential: 'warning', internal: 'success', public: 'success' }
const VACIO = { dataset_id: '', field_name: '', sensitivity_level: 'internal' as NivelDeSensibilidadBi }

export default function SensibilidadDeCampos() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const { confirmar } = useConfirm()
  const edita = puede('bi.administrar')
  const [form, setForm] = useState(VACIO)
  const [editando, setEditando] = useState<SensibilidadDeCampoBi | null>(null)
  const { data, refetch } = useQuery({
    queryKey: CLAVE, queryFn: () => biGovernanceAuditApi.listFieldSensitivity().then(r => r.data), staleTime: STALE_NEAR_LIVE_MS,
  })
  const campos = data?.items ?? []
  const cerrar = () => { setForm(VACIO); setEditando(null) }
  const onError = (e: unknown) => toast.error(extractErr(e, t('datagovernance.error_guardar')))
  const refrescar = () => { cerrar(); void qc.invalidateQueries({ queryKey: CLAVE }) }
  const guardar = useMutation({
    // El PUT guarda la ficha entera: al editar se mandan también los datos que aquí no se tocan.
    mutationFn: () => biGovernanceAuditApi.upsertFieldSensitivity({
      ...form, dataset_id: form.dataset_id.trim(), field_name: form.field_name.trim(),
      ...(editando ? { pii_fields: editando.pii_fields ?? [], requires_approval: editando.requires_approval } : {}),
    }),
    onSuccess: refrescar, onError,
  })
  const borrar = useMutation({ mutationFn: (id: string) => biGovernanceAuditApi.deleteFieldSensitivity(id), onSuccess: refrescar, onError })
  const editar = (f: SensibilidadDeCampoBi) => {
    setEditando(f)
    setForm({ dataset_id: f.dataset_id, field_name: f.field_name, sensitivity_level: f.sensitivity_level })
  }
  const pedirBorrar = async (f: SensibilidadDeCampoBi) => {
    if (await confirmar({ message: t('datagovernance.quitar_clasificacion', { campo: f.field_name }), danger: true, confirmLabel: t('common.delete') })) borrar.mutate(f.id)
  }

  return (
    <div className="ds-card ds-card--plano dg-card">
      <div className="dg-card__head">
        <h3 className="dg-card__title">{t('datagovernance.clasificacion_de_campos')}</h3>
        <Button size="sm" variant="secondary" icon={<RefreshCw />} onClick={() => void refetch()}>{t('datagovernance.refrescar')}</Button>
      </div>
      <div className="dg-card__body">
        {edita && (
          <>
            <div className="ui-rejilla-campos">
              <Input label={t('datagovernance.dataset_id')} value={form.dataset_id} disabled={!!editando} maxLength={120} onChange={e => setForm(f => ({ ...f, dataset_id: e.target.value }))} />
              <Input label={t('datagovernance.campo_ejemplo')} value={form.field_name} disabled={!!editando} maxLength={120} onChange={e => setForm(f => ({ ...f, field_name: e.target.value }))} />
              <Select label={t('datagovernance.nivel_de_sensibilidad')} placeholder={false} value={form.sensitivity_level}
                onChange={e => setForm(f => ({ ...f, sensitivity_level: e.target.value as NivelDeSensibilidadBi }))}>
                {NIVELES.map(s => <option key={s} value={s}>{t(`datagovernance.sens_${s}`)}</option>)}
              </Select>
            </div>
            <div className="u-wrap-8 u-mb-12">
              <Button size="sm" variant="secondary" icon={<Tags />} loading={guardar.isPending} disabled={!form.dataset_id.trim() || !form.field_name.trim()}
                onClick={() => guardar.mutate()}>{t(editando ? 'common.save' : 'datagovernance.clasificar')}</Button>
              {editando && <Button size="sm" variant="ghost" onClick={cerrar}>{t('common.cancel')}</Button>}
            </div>
          </>
        )}
        {campos.length === 0 ? <EmptyState icon={<Tags />} title={t('datagovernance.sin_campos_clasificados')} /> : (
          <div className="dg-list">
            {campos.map(f => (
              <div key={f.id} className="dg-item">
                <span className={`dg-tag dg-tag--upper dg-c-${COLOR[f.sensitivity_level] ?? 'success'}`}>{t(`datagovernance.sens_${f.sensitivity_level}`, f.sensitivity_level)}</span>
                <div className="u-flex1-min0">
                  <div className="dg-item__title">{f.field_name}</div>
                  <div className="u-text3-2xs">{humanizar(f.dataset_id)}{f.fuente === 'catalogo' && ` · ${t('datagovernance.del_catalogo')}`}</div>
                </div>
                {edita && <IconButton ariaLabel={t('settings_sections.editar_x', { nombre: f.field_name })} onClick={() => editar(f)}><Pencil size={14} /></IconButton>}
                {edita && f.fuente !== 'catalogo' && (
                  <IconButton tono="peligro" ariaLabel={t('settings_sections.eliminar_x', { nombre: f.field_name })} onClick={() => void pedirBorrar(f)}><Trash2 size={14} /></IconButton>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
