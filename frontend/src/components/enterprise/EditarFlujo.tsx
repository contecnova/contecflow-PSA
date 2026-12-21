/**
 * Editar un flujo de automatización (PENDIENTE 90, 18-12-2026): nombre, descripción, estado y la política de
 * reintentos de cada paso. Se abre desde la tarjeta del webhook entrante que lo dispara (Enterprise → Webhooks).
 *
 * Escritura: `PATCH /billing-reports/automation-workflows/{id}` y, por cada paso que cambie,
 * `PATCH …/steps/{step_id}/retries` (ambas `facturacion.gestionar`, auditadas).
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, EmptyState, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { autoWorkflowsApi } from '../../services/api'
import type { FlujoDeAutomatizacion, PasoDeFlujo, ReintentosDePaso } from '../../services/api/tipos'
import { ESPERAS_DE_REINTENTO, ESTADOS_DE_FLUJO, MAX_ESPERA_DE_REINTENTO_S, MAX_REINTENTOS_DE_PASO } from '../../constants/catalogos'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

const reintentosDe = (p: PasoDeFlujo): ReintentosDePaso => ({
  max_retries: Number(p.config?.retry?.max_retries ?? 0),
  delay_seconds: Number(p.config?.retry?.delay_seconds ?? 0),
  backoff: (p.config?.retry?.backoff as ReintentosDePaso['backoff']) ?? 'none',
})

const igual = (a: ReintentosDePaso, b: ReintentosDePaso) =>
  a.max_retries === b.max_retries && a.delay_seconds === b.delay_seconds && a.backoff === b.backoff

const fuera = (v: number, max: number) => !Number.isInteger(v) || v < 0 || v > max

export default function EditarFlujo({ flujo, onClose }: { flujo: FlujoDeAutomatizacion; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const pasos = [...(flujo.steps ?? [])].sort((a, b) => a.order - b.order)
  const [form, setForm] = useState({ name: flujo.name, description: flujo.description ?? '', status: flujo.status })
  const [reintentos, setReintentos] = useState<Record<string, ReintentosDePaso>>(
    () => Object.fromEntries(pasos.map(p => [p.id, reintentosDe(p)])))
  const cambiar = (id: string, cambio: Partial<ReintentosDePaso>) => setReintentos(r => ({ ...r, [id]: { ...r[id], ...cambio } }))

  const { mutate: guardar, isPending } = useMutation({
    mutationFn: async () => {
      await autoWorkflowsApi.update(flujo.id, { name: form.name.trim(), description: form.description.trim() || null, status: form.status })
      for (const p of pasos) {
        if (!igual(reintentos[p.id], reintentosDe(p))) await autoWorkflowsApi.updateRetries(flujo.id, p.id, reintentos[p.id])
      }
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['workflows-ent'] })
      toast.success(t('pagina_ent.flujo_guardado'))
      onClose()
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const invalido = !form.name.trim() || pasos.some(p => fuera(reintentos[p.id].max_retries, MAX_REINTENTOS_DE_PASO)
    || fuera(reintentos[p.id].delay_seconds, MAX_ESPERA_DE_REINTENTO_S))

  return (
    <Modal open title={t('pagina_ent.editar_flujo', { nombre: flujo.name })} onClose={onClose} size="md">
      <div className="u-stack-14">
        <Input label={t('pagina_ent.nombre')} value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} required />
        <Textarea label={t('pagina_ent.flujo_descripcion')} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} />
        <Select label={t('pagina_ent.flujo_estado')} placeholder={false} value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value }))}
          options={ESTADOS_DE_FLUJO.map(v => ({ value: v, label: etiquetaCodigo(t, 'estado', v) }))} />
        <div className="ds-eyebrow">{t('pagina_ent.flujo_reintentos_por_paso')}</div>
        {pasos.length === 0 ? <EmptyState compacto title={t('pagina_ent.flujo_sin_pasos')} /> : pasos.map(p => (
          <div key={p.id} className="ds-card ds-card--inset u-stack-14">
            <div className="u-text1-base-600">{p.name || t('pagina_ent.flujo_paso_n', { n: p.order + 1 })}</div>
            <div className="ui-rejilla-campos">
              <Input label={t('pagina_ent.flujo_reintentos', { max: MAX_REINTENTOS_DE_PASO })} type="number" min={0} max={MAX_REINTENTOS_DE_PASO}
                value={reintentos[p.id].max_retries} onChange={e => cambiar(p.id, { max_retries: Number(e.target.value) })}
                aria-invalid={fuera(reintentos[p.id].max_retries, MAX_REINTENTOS_DE_PASO) || undefined} />
              <Input label={t('pagina_ent.flujo_espera', { max: MAX_ESPERA_DE_REINTENTO_S })} type="number" min={0} max={MAX_ESPERA_DE_REINTENTO_S}
                value={reintentos[p.id].delay_seconds} onChange={e => cambiar(p.id, { delay_seconds: Number(e.target.value) })}
                aria-invalid={fuera(reintentos[p.id].delay_seconds, MAX_ESPERA_DE_REINTENTO_S) || undefined} />
              <Select label={t('pagina_ent.flujo_modo_espera')} placeholder={false} value={reintentos[p.id].backoff}
                onChange={e => cambiar(p.id, { backoff: e.target.value as ReintentosDePaso['backoff'] })}
                options={ESPERAS_DE_REINTENTO.map(v => ({ value: v, label: t(`pagina_ent.espera_${v}`) }))} />
            </div>
          </div>
        ))}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar()} loading={isPending} disabled={isPending || invalido}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
