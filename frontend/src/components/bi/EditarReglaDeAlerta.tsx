/**
 * Corregir una regla de alerta de analítica (PENDIENTE 88); la usan /alerts y Configuración → Alertas. La métrica y la
 * condición no cambian: el servidor no lo admite, porque el historial de disparos dejaría de cuadrar con la regla.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Checkbox, Input, Modal, PieDeModal, Select } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { biSmartAlertsApi } from '../../services/api'
import type { ReglaDeAlertaBi } from '../../services/api/tipos-bi'

export default function EditarReglaDeAlerta({ regla, metrica, condicion, onHecho, onClose }: {
  regla: ReglaDeAlertaBi; metrica: string; condicion: string; onHecho?: () => void; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const conUmbral = regla.condition.startsWith('threshold_')
  const [d, setD] = useState({ name: regla.name, threshold: String(regla.threshold ?? ''), severity: regla.severity as string,
    cooldown_minutes: regla.cooldown_minutes, enabled: regla.enabled })
  const guardar = useMutation({
    mutationFn: () => biSmartAlertsApi.updateRule(regla.id, { name: d.name.trim(), severity: d.severity, cooldown_minutes: d.cooldown_minutes, enabled: d.enabled,
      ...(conUmbral ? { threshold: Number(d.threshold) } : {}) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['bi-alert-rules'] }); onHecho?.(); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const valido = d.name.trim().length >= 2 && d.cooldown_minutes >= 5 && d.cooldown_minutes <= 10080
    && (!conUmbral || (d.threshold.trim() !== '' && Number.isFinite(Number(d.threshold))))
  return (
    <Modal open title={t('smartalerts.editar_regla')} subtitle={`${metrica} · ${condicion}`} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={t('common.name')} value={d.name} maxLength={200} onChange={e => setD({ ...d, name: e.target.value })} />
        {conUmbral && <Input label={t('smartalerts.umbral')} type="number" step="any" value={d.threshold} onChange={e => setD({ ...d, threshold: e.target.value })} />}
        <Select label={t('smartalerts.severidad')} placeholder={false} value={d.severity} onChange={e => setD({ ...d, severity: e.target.value })}
          options={['info', 'warning', 'critical'].map(s => ({ value: s, label: t(`alerts.severity_${s}`) }))} />
        <Input label={t('settings_sections.cooldown_minutos')} type="number" min={5} max={10080} value={d.cooldown_minutes} onChange={e => setD({ ...d, cooldown_minutes: +e.target.value })} />
        <Checkbox label={t('smartalerts.activa')} checked={d.enabled} onChange={v => setD({ ...d, enabled: v })} />
        <p className="u-text2-sm">{t('smartalerts.metrica_fija')}</p>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!valido} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
