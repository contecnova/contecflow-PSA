/**
 * ProjectRiskBadge — ML-powered overrun risk badge for project cards.
 *
 * Calls POST /predictions/overrun-risk for the given projectId (PENDIENTE 55: las insignias
 * pintadas a la vez viajan en una sola petición; ver services/riesgoDeProyectoEnLote.ts).
 * Shows a coloured dot + label. On hover shows a tooltip with CPI/SPI and
 * the top risk signals.
 *
 * Usage:
 *   <ProjectRiskBadge projectId={project.id} />
 */
import { type CSSProperties, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { riesgoDeProyecto } from '../../services/riesgoDeProyectoEnLote'
import { useTextoUi } from './useTextoUi'
import { alpha } from '../../constants/theme'
import { STALE_5_MIN_MS } from '../../constants/timings'
import './ProjectRiskBadge.css'
import { fmtFijo } from '../../utils/helpers'

export type RiskLevel = 'low' | 'medium' | 'high' | 'critical'

interface RiskCfg {
  color: string
  bg: string
  label: string
  dot: string
}

const RISK_CFG: Record<RiskLevel, RiskCfg> = {
  low:      { color: 'var(--success)', bg: 'var(--success-bg)',                                          label: 'uikit.riesgo_low',      dot: 'var(--success)' },
  medium:   { color: 'var(--warning)', bg: 'color-mix(in srgb, var(--warning) 15%, transparent)',        label: 'uikit.riesgo_medium',   dot: 'var(--warning)' },
  high:     { color: 'var(--danger)',  bg: 'color-mix(in srgb, var(--danger) 12%, transparent)',         label: 'uikit.riesgo_high',     dot: 'var(--danger)' },
  critical: { color: 'var(--danger)',  bg: 'color-mix(in srgb, var(--danger) 18%, transparent)',         label: 'uikit.riesgo_critical', dot: 'var(--danger)' },
}

export interface ProjectRiskBadgeProps {
  projectId: string | number | null | undefined
  hasData?: boolean
}

export default function ProjectRiskBadge({ projectId, hasData = true }: ProjectRiskBadgeProps) {
  const t = useTextoUi()
  const [showTooltip, setShowTooltip] = useState(false)

  // Skip prediction if project has insufficient data
  const { data, isError } = useQuery({
    queryKey: ['ml-risk', projectId],
    queryFn: () => riesgoDeProyecto(String(projectId)),
    staleTime: STALE_5_MIN_MS,
    // PENDIENTE 78 (13-12-2026): el cliente refresca al volver a la ventana (main.tsx); con 366 tarjetas eran 4 lotes
    // cada vez que se volvía a la pestaña pasados 5 min. El riesgo no cambia en minutos: se refresca al caducar.
    refetchOnWindowFocus: false,
    retry: false,
    enabled: !!projectId && hasData,
  })

  // Don't render badge for projects without data or errors
  if (!hasData || isError || !data) return null
  if ('can_predict' in data) return null  // sin datos para predecir (200 con `can_predict: false`)

  const level: RiskLevel = data.risk_level
  const cfg   = RISK_CFG[level] || RISK_CFG.low

  return (
    <div className="uiprriba-envoltorio"
      role="button"
      tabIndex={0}
      onMouseEnter={() => setShowTooltip(true)}
      onMouseLeave={() => setShowTooltip(false)}
      onFocus={() => setShowTooltip(true)}
      onBlur={() => setShowTooltip(false)}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          setShowTooltip(false)
        }
      }}
    >
      {/* Badge pill */}
      <div className="uiprriba-insignia-fila project-risk-badge-redondeado project-risk-badge-insignia-dinamica" style={{ '--project-risk-badge-background': cfg.bg, '--project-risk-badge-color': cfg.color, '--project-risk-badge-border': `1px solid ${alpha(cfg.color, '33')}` } as CSSProperties}>
        <span className="uiprriba-punto-nivel project-risk-badge-punto-dinamico" style={{ '--project-risk-badge-background': cfg.dot } as CSSProperties} />
        {t(cfg.label)}
        {data.used_heuristic && (
          <span className="uiprriba-simbolo-aproximado">~</span>
        )}
      </div>

      {/* Tooltip */}
      {showTooltip && (
        <div className="project-risk-badge-globo-detalle">
          {/* Arrow */}
          <div className="uiprriba-flecha-globo" />

          <div className="uiprriba-nivel-riesgo project-risk-badge-valor-coloreado" style={{ '--project-risk-badge-color': cfg.color } as CSSProperties}>{t(cfg.label)}</div>

          <div className="uiprriba-rejilla-senales">
            {([
              ['CPI', data.cpi],
              ['SPI', data.spi],
              [t('uikit.presupuesto'), `${fmtFijo(data.budget_used_pct, 0)}%`],
              [t('uikit.avance'), `${fmtFijo(data.elapsed_pct, 0)}%`],
            ] as Array<[string, number | string | undefined]>).map(([k, v]) => (
              <div key={k}>
                <span className="u-text3">{k}: </span>
                <span className="uiprriba-valor-senal">{typeof v === 'number' ? fmtFijo(v, 2) : v}</span>
              </div>
            ))}
          </div>

          {data.signals && data.signals.length > 0 && (
            <div>
              <div className="uiprriba-titulo-senales">{t('projectriskbadge.senales')}</div>
              {data.signals.slice(0, 3).map((s, i) => (
                <div key={i} className="uiprriba-senal">
                  · {s.signal}
                </div>
              ))}
            </div>
          )}

          {data.recommendation && (
            <div className="uiprriba-pie-detalle">
              {data.recommendation}
            </div>
          )}

          {data.used_heuristic && (
            <div className="uiprriba-nota-pie">
              {t('projectriskbadge.basado_en_heuristica_sin_modelo_ml_entrenado')}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
