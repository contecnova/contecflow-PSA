/** Configuración › Plantillas de propuesta: el texto con el que se genera la propuesta (SOW) de una oportunidad. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Plus, Trash2 } from 'lucide-react'
import { pipelineApi } from '../../services/api'
import type { PlantillaDePropuesta } from '../../services/api/tipos-personas'
import { Button, EmptyState, EstadoDeError, IconButton, Input, Modal, PieDeModal, Pulsable, Select, Spinner, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { TIPOS_DE_CONTRATO } from './CamposDeOportunidad'

const CLAVE = ['plantillas-propuesta']
/** Las que sustituye `proposal_service._build_vars`. */
const VARIABLES = ['client_name', 'opportunity_name', 'description', 'expected_revenue', 'expected_hours', 'hourly_rate', 'contract_type',
  'start_date', 'duration_weeks', 'owner_name', 'today']

export default function PlantillasDePropuesta() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [abierta, setAbierta] = useState<PlantillaDePropuesta | 'nueva' | null>(null)
  const q = useQuery({ queryKey: CLAVE, queryFn: () => pipelineApi.plantillasDePropuesta().then(r => r.data) })
  const borrar = (p: PlantillaDePropuesta) => openConfirmGlobal({
    message: t('oportunidad88.confirmar_borrar_plantilla', { nombre: p.name }), danger: true,
    onConfirm: async () => {
      try { await pipelineApi.borrarPlantillaDePropuesta(p.id); await qc.invalidateQueries({ queryKey: CLAVE }) }
      catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }
    },
  })
  const nueva = <Button icon={<Plus />} onClick={() => setAbierta('nueva')}>{t('oportunidad88.nueva_plantilla')}</Button>

  return (
    <div className="u-stack-12">
      {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => void q.refetch()} />
        : !q.data?.length ? <EmptyState icon={<FileText />} title={t('oportunidad88.sin_plantillas')} description={t('oportunidad88.sin_plantillas_d')} action={nueva} />
          : <>
            <div>{nueva}</div>
            {q.data.map(p => (
              <div key={p.id} className="ds-card ds-card--compacto ds-row-between">
                <div className="u-min0">
                  <Pulsable className="ficha-enlace" onClick={() => setAbierta(p)}>{p.name}</Pulsable>
                  <div className="u-text2-xs">{[p.contract_type && t(`pipeline.contrato_${p.contract_type}`), p.description].filter(Boolean).join(' · ')}</div>
                </div>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('oportunidad88.borrar_plantilla', { nombre: p.name })} onClick={() => borrar(p)}><Trash2 /></IconButton>
              </div>
            ))}
          </>}
      {abierta && <FormularioDePlantilla plantilla={abierta === 'nueva' ? undefined : abierta} onClose={() => setAbierta(null)} />}
    </div>
  )
}

function FormularioDePlantilla({ plantilla, onClose }: { plantilla?: PlantillaDePropuesta; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [f, setF] = useState({ name: plantilla?.name ?? '', description: plantilla?.description ?? '', contract_type: plantilla?.contract_type ?? '', content: plantilla?.content ?? '' })
  const { mutate: guardar, isPending } = useMutation({
    mutationFn: () => {
      const datos = { ...f, description: f.description || null, contract_type: f.contract_type || null }
      return plantilla ? pipelineApi.editarPlantillaDePropuesta(plantilla.id, datos) : pipelineApi.crearPlantillaDePropuesta(datos)
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVE }); onClose() },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <Modal open size="lg" onClose={onClose} title={plantilla?.name ?? t('oportunidad88.nueva_plantilla')}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Input label={t('oportunidad88.nombre')} value={f.name} onChange={e => setF(v => ({ ...v, name: e.target.value }))} />
          <Select label={t('pipeline.tipo_de_contrato')} placeholder={false} value={f.contract_type} onChange={e => setF(v => ({ ...v, contract_type: e.target.value }))}>
            <option value="">—</option>
            {TIPOS_DE_CONTRATO.map(c => <option key={c} value={c}>{t(`pipeline.contrato_${c}`)}</option>)}
          </Select>
        </div>
        <Input label={t('pipeline.descripcion')} value={f.description} onChange={e => setF(v => ({ ...v, description: e.target.value }))} />
        <Textarea label={t('oportunidad88.texto')} rows={14} value={f.content} onChange={e => setF(v => ({ ...v, content: e.target.value }))}
          hint={t('oportunidad88.variables', { lista: VARIABLES.map(v => `{{${v}}}`).join(' ') })} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={isPending} disabled={!f.name.trim() || !f.content.trim()} onClick={() => guardar()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
