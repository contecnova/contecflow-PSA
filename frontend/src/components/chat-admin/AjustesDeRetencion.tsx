/**
 * PENDIENTE 90: los dos ajustes de retención del chat de la empresa (`/collaboration/retention/settings`):
 * los meses que se guardan los mensajes sin política propia y el tope que puede pedir una política.
 * El servidor exige el mínimo legal de la empresa (`RETENTION_MIN_DAYS`) y que el primero no supere el tope.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, EstadoDeError, Input, Spinner } from '../ui'
import { collabApi, type AjustesDeRetencionDelChat } from '../../services/collaborationApi'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'

const CLAVE = ['chat-admin', 'retencion-ajustes'] as const

export default function AjustesDeRetencion() {
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const q = useQuery<AjustesDeRetencionDelChat>({ queryKey: CLAVE, queryFn: () => collabApi.getRetentionSettings() })
  const [f, setF] = useState({ default_months: '', max_months: '' })
  useEffect(() => {
    if (q.data) setF({ default_months: String(q.data.default_months), max_months: String(q.data.max_months) })
  }, [q.data])
  const guardar = useMutation({
    mutationFn: () => collabApi.saveRetentionSettings({ default_months: Number(f.default_months), max_months: Number(f.max_months) }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: CLAVE })
      void qc.invalidateQueries({ queryKey: ['retention'] })
      toast.success(t('chat_admin.ajustes_retencion_guardados'))
    },
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })
  if (q.isLoading) return <Spinner />
  if (q.isError) return <EstadoDeError error={q.error} onReintentar={() => { void q.refetch() }} />
  const cambiado = !!q.data && (Number(f.default_months) !== q.data.default_months || Number(f.max_months) !== q.data.max_months)
  const valido = Number(f.default_months) >= 1 && Number(f.max_months) >= 1
  return (
    <div className="u-stack-10">
      <h4 className="cadm-h4">{t('chat_admin.ajustes_retencion')}</h4>
      <div className="ui-rejilla-campos">
        <Input type="number" min={1} label={t('chat_admin.meses_por_defecto')} hint={t('chat_admin.meses_por_defecto_ayuda')}
          value={f.default_months} onChange={e => setF(x => ({ ...x, default_months: e.target.value }))} />
        <Input type="number" min={1} label={t('chat_admin.meses_maximos')} hint={t('chat_admin.meses_maximos_ayuda')}
          value={f.max_months} onChange={e => setF(x => ({ ...x, max_months: e.target.value }))} />
      </div>
      <div className="u-actions-8">
        <Button disabled={!cambiado || !valido} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </div>
    </div>
  )
}
