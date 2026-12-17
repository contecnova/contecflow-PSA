/** Estado de la propuesta (SOW) de una oportunidad. */
import { useAppT } from '../../i18n/AppLangContext'
import StatusBadge from '../ui/StatusBadge'

const PROPOSAL_STATUS_COLORS: Record<string, { bg: string; color: string; label: string }> = {
  none:      { bg: 'var(--surface-3)', color: 'var(--text-3)', label: 'pagina_pipe.sin_propuesta' },
  generated: { bg: 'var(--warning-bg)', color: 'var(--warning)', label: 'pagina_pipe.propuesta_generada' },
  sent:      { bg: 'var(--success-bg)', color: 'var(--success)', label: 'pagina_pipe.propuesta_enviada' },
}

export default function InsigniaDePropuesta({ status }: { status: string }) {
  const t = useAppT()
  const cfg = PROPOSAL_STATUS_COLORS[status] || PROPOSAL_STATUS_COLORS.none
  return (
    <StatusBadge color={cfg.color} caps={false}>{t(cfg.label)}</StatusBadge>
  )
}
