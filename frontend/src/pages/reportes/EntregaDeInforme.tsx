/**
 * Canales, formato y webhooks de un programa de entrega de BI (PENDIENTE 90, 18-12-2026).
 *
 * Los programas de `/bi/delivery/schedules` son informes programados con `report_type = informe`: se ven y se
 * editan en la lista de programados; esto añade al formulario lo que solo tiene la entrega de BI. Las URL de
 * Slack/Teams llevan el secreto del webhook: el servidor solo dice si están puestas y vacío = se conserva.
 */
import { useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Cargando, Checkbox, GrupoDeOpciones, Input, Select } from '../../components/ui'
import { useAppT } from '../../i18n/AppLangContext'
import { biDeliveryApi } from '../../services/api'
import type { CambioDeEntregaDeBi } from '../../services/api/tipos-bi'
import { CANALES_DE_ENTREGA_BI, FORMATOS_DE_ENTREGA_BI } from '../../constants/catalogos'

export type FormDeEntrega = Required<Pick<CambioDeEntregaDeBi, 'channels' | 'export_format' | 'send_only_on_change'>>
  & { slack_webhook_url: string; teams_webhook_url: string }

/** Lo que se manda al guardar: una URL vacía no se manda (se conserva la guardada). */
export const cambioDeEntrega = (f: FormDeEntrega): CambioDeEntregaDeBi => ({
  channels: f.channels, export_format: f.export_format, send_only_on_change: f.send_only_on_change,
  ...(f.slack_webhook_url.trim() ? { slack_webhook_url: f.slack_webhook_url.trim() } : {}),
  ...(f.teams_webhook_url.trim() ? { teams_webhook_url: f.teams_webhook_url.trim() } : {}),
})

export function EntregaDeInforme({ id, valor, onCambio }: { id: string; valor: FormDeEntrega | null; onCambio: (f: FormDeEntrega) => void }) {
  const t = useAppT()
  const { data: entrega, isLoading } = useQuery({ queryKey: ['bi-delivery', id], queryFn: () => biDeliveryApi.get(id).then(r => r.data) })

  useEffect(() => {
    if (entrega && !valor) {
      onCambio({ channels: entrega.channels, export_format: entrega.export_format, send_only_on_change: entrega.send_only_on_change,
        slack_webhook_url: '', teams_webhook_url: '' })
    }
  }, [entrega, valor, onCambio])

  if (isLoading || !valor || !entrega) return <Cargando compacto />
  const poner = (cambio: Partial<FormDeEntrega>) => onCambio({ ...valor, ...cambio })
  const secreto = (puesto: boolean) => (puesto ? t('reportes_ui.entrega_webhook_puesto') : '')
  return (
    <div className="u-stack-14">
      <div className="ds-eyebrow">{t('reportes_ui.entrega_titulo')}</div>
      <GrupoDeOpciones tipo="checkbox" forma="chips" leyenda={t('reportes_ui.entrega_canales')} valor={valor.channels}
        onChange={channels => poner({ channels })}
        opciones={CANALES_DE_ENTREGA_BI.map(c => ({ valor: c, titulo: t(`reportes_ui.canal_${c}`) }))} />
      <div className="ui-rejilla-campos">
        <Select label={t('reportes_ui.entrega_formato')} placeholder={false} value={valor.export_format}
          onChange={e => poner({ export_format: e.target.value })}
          options={FORMATOS_DE_ENTREGA_BI.map(f => ({ value: f, label: t(`reportes_ui.formato_${f}`) }))} />
        {valor.channels.includes('slack') && (
          <Input label={t('reportes_ui.entrega_webhook_slack')} type="password" autoComplete="off" value={valor.slack_webhook_url}
            onChange={e => poner({ slack_webhook_url: e.target.value })} placeholder={secreto(entrega.slack_webhook_puesto)}
            hint={t('reportes_ui.entrega_webhook_ayuda')} />
        )}
        {valor.channels.includes('teams') && (
          <Input label={t('reportes_ui.entrega_webhook_teams')} type="password" autoComplete="off" value={valor.teams_webhook_url}
            onChange={e => poner({ teams_webhook_url: e.target.value })} placeholder={secreto(entrega.teams_webhook_puesto)}
            hint={t('reportes_ui.entrega_webhook_ayuda')} />
        )}
      </div>
      <Checkbox checked={valor.send_only_on_change} onChange={v => poner({ send_only_on_change: v })} label={t('reportes_ui.entrega_solo_si_cambia')} />
    </div>
  )
}
