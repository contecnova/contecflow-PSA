/** Política de retención del chat: el mismo formulario para crearla y para cambiarla (`colaboracion.administrar`). */
import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Input, Select, Switch } from '../ui'
import { collabApi } from '../../services/collaborationApi'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { usePropuestas } from '../../hooks/useOrgSettings'
import { extractErr } from '../../utils/helpers'
import { APPLY_KEYS, SCOPE_KEYS, useCanales, useEquipos, type PoliticaDeRetencionDelChat } from './comun'

export default function FormularioDeRetencion({ politica, onHecho }: { politica?: PoliticaDeRetencionDelChat; onHecho?: () => void }) {
  const t = useAppT()
  const qc = useQueryClient()
  const toast = useToast()
  const canales = useCanales()
  const equipos = useEquipos()
  // 19-11-2026: los meses propuestos son el ajuste de la empresa (CHAT_RETENTION_PROPOSED_MONTHS).
  const propuestos = usePropuestas().chat_retention_proposed_months
  const inicial = () => ({
    name: politica?.name ?? '', scope: politica?.scope ?? 'workspace', target_id: politica?.target_id ?? '',
    retention_months: politica?.retention_months ?? propuestos, apply_to: politica?.apply_to ?? 'all', is_active: politica?.is_active ?? true,
  })
  const [form, setForm] = useState(inicial)
  const [tocado, setTocado] = useState(!!politica)
  // El ajuste llega después del primer pintado: se aplica mientras no se haya tocado el campo.
  useEffect(() => { if (!tocado) setForm(f => ({ ...f, retention_months: propuestos })) }, [propuestos, tocado])
  const poner = (d: Partial<typeof form>) => setForm(f => ({ ...f, ...d }))

  const guardar = useMutation({
    mutationFn: () => {
      const { is_active, ...resto } = { ...form, target_id: form.scope === 'workspace' ? null : form.target_id }
      return politica ? collabApi.updateRetention(politica.id, { ...resto, is_active }) : collabApi.createRetention(resto)
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['retention'] })
      toast.success(t(politica ? 'chat_admin.politica_guardada' : 'chat_admin.policy_created'))
      if (!politica) { setForm(inicial()); setTocado(false) }
      onHecho?.()
    },
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })
  const destinos = form.scope === 'team' ? equipos : canales
  const completo = !!form.name.trim() && (form.scope === 'workspace' || !!form.target_id)

  return (
    <div className="u-stack-10">
      <div className="ui-rejilla-campos">
        <Input label={t('chat_admin.col_name')} value={form.name} maxLength={120} onChange={e => poner({ name: e.target.value })} />
        <Select label={t('chat_admin.col_scope')} placeholder={false} value={form.scope} onChange={e => poner({ scope: e.target.value, target_id: '' })}
          options={Object.keys(SCOPE_KEYS).map(k => ({ value: k, label: t(SCOPE_KEYS[k]) }))} />
        {form.scope !== 'workspace' && (
          <Select label={t(form.scope === 'team' ? 'chat_admin.que_equipo' : 'chat_admin.que_canal')} value={form.target_id} placeholder="—"
            options={destinos.map(d => ({ value: d.id, label: d.nombre }))} onChange={e => poner({ target_id: e.target.value })} />
        )}
        <Select label={t('chat_admin.col_apply_to')} placeholder={false} value={form.apply_to} onChange={e => poner({ apply_to: e.target.value })}
          options={Object.keys(APPLY_KEYS).map(k => ({ value: k, label: t(APPLY_KEYS[k]) }))} />
        <Input label={t('chat_admin.retention_months_label')} type="number" min={1} max={120} value={form.retention_months}
          onChange={e => { setTocado(true); poner({ retention_months: parseInt(e.target.value, 10) || propuestos }) }} />
      </div>
      {politica && <Switch label={t('chat_admin.col_active')} checked={form.is_active} onChange={v => poner({ is_active: v })} />}
      <div className="u-actions-8">
        <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={!completo}>{t(politica ? 'common.save' : 'chat_admin.create_policy')}</Button>
      </div>
    </div>
  )
}
