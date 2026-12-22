import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { alertsApi } from '../../services/api'
import type { Alerta } from '../../services/api/tipos-documentos'
import { X, Bell, Check, ExternalLink } from 'lucide-react'
import { fmtRelative } from '../../utils/helpers'
import { useAuth } from '../../context/AuthContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { Drawer, IconButton, EnlaceBoton, StatusBadge, Button } from '../ui'
import { POLL_FREQUENT_MS } from '../../constants/timings'
import { queryKeys } from '../../constants/queryKeys'
import './AlertsDrawer.css'
import type { CSSProperties } from 'react'

interface SeverityCfg {
  dot: string
  bg: string
  border: string
  /** Clave del texto (`alerts.severity_<x>`); 24-11-2026: antes un literal en castellano. */
  labelKey: string
}

const SEVERITY_CFG: Record<string, SeverityCfg> = {
  critical: { dot: 'var(--danger)',  bg: 'var(--danger-bg)',  border: 'var(--danger-border)', labelKey: 'alerts.severity_critical' },
  warning:  { dot: 'var(--warning)', bg: 'var(--warning-bg)', border: 'var(--warning-border)', labelKey: 'alerts.severity_warning' },
  info:     { dot: 'var(--accent)',  bg: 'var(--accent-muted)', border: 'var(--accent-glow)',   labelKey: 'alerts.severity_info' },
}

const TYPE_ICONS: Record<string, string> = {
  overload: '🔥', burnout_risk: '⚠️', budget_exceeded: '💰', budget_critical: '🚨', automation: '⚙️',
  deadline_risk: '📅', task_blocked: '🔒', hours_deviation: '⏱️', no_imputation: '📋', project_risk: '🚦',
}

type AlertItem = Alerta

interface Props {
  onClose: () => void
}

export default function AlertsDrawer({ onClose }: Props) {
  const { t } = useAppLang()
  const { puede } = useAuth()
  const qc = useQueryClient()

  const { data: alerts = [], isLoading } = useQuery({
    queryKey: ['alerts-drawer'],
    queryFn: () => alertsApi.list({ resolved: false }).then(r => r.data),
    refetchInterval: POLL_FREQUENT_MS,
  })

  const { mutate: resolve } = useMutation({
    mutationFn: (id: AlertItem['id']) => alertsApi.resolve(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['alerts-drawer'] })
      qc.invalidateQueries({ queryKey: ['alerts-page'] })
      qc.invalidateQueries({ queryKey: queryKeys.alerts.count() })
    },
  })

  const { mutate: markRead } = useMutation({
    mutationFn: (id: AlertItem['id']) => alertsApi.read(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['alerts-drawer'] })
      qc.invalidateQueries({ queryKey: queryKeys.alerts.count() })
    },
  })

  const critical = alerts.filter(a => a.severity === 'critical')
  const warning  = alerts.filter(a => a.severity === 'warning')
  const info     = alerts.filter(a => a.severity === 'info')

  return (
    // Fondo, Esc, trampa de foco y devolucion del foco: los pone <Drawer>.
    <Drawer onClose={onClose} ariaLabel={t('layoutshell.alertas_activas')} variant="borde" zIndex={200}>
        {/* Header */}
        <div className="alerdraw-envoltorio">
          <div className="u-row-center-10">
            <Bell size={16} color="var(--text-1)" />
            <span className="alerdraw-titulo-panel">{t('layoutshell.alertas_activas')}</span>
            {alerts.length > 0 && (
              <StatusBadge kind="danger">{alerts.length}</StatusBadge>
            )}
          </div>
          <IconButton variante="caja" onClick={onClose} ariaLabel={t('common.close')} data-cierra-dialogo="">
            <X />
          </IconButton>
        </div>

        {/* Severity summary */}
        {alerts.length > 0 && (
          <div className="alerdraw-fila-pestanas">
            {[
              { label: t('alerts.critical_count'), count: critical.length, color: 'var(--danger)' },
              { label: t('alerts.warning_count'),  count: warning.length,  color: 'var(--warning)' },
              { label: t('alerts.info_count'),     count: info.length,     color: 'var(--accent)' },
            ].map(({ label, count, color }) => count > 0 && (
              <div key={label} className="alerdraw-pestana">
                <div className="alerdraw-cifra-resumen alerts-drawer-texto-coloreado" style={{ '--alerts-drawer-color': color } as CSSProperties}>{count}</div>
                <div className="alerdraw-rotulo-pestana">{label}</div>
              </div>
            ))}
          </div>
        )}

        {/* Alert list */}
        <div className="alerdraw-lista-alertas">
          {isLoading ? (
            <div className="alerdraw-carga-centrada">
              <div className="alerdraw-rueda-carga" />
            </div>
          ) : alerts.length === 0 ? (
            <div className="alerdraw-estado-vacio">
              <div className="alerdraw-icono-vacio">✅</div>
              <div className="alerdraw-titulo-vacio">{t('alertsdrawer.sin_alertas_activas')}</div>
              <div className="alerdraw-texto-vacio">{t('alertsdrawer.todo_esta_en_orden')}</div>
            </div>
          ) : (
            alerts.slice(0, 20).map(alert => {
              const cfg = SEVERITY_CFG[alert.severity] || SEVERITY_CFG.info
              return (
                <div className="alerdraw-tarjeta-resumen alerts-drawer-tarjeta-redondeada alerts-drawer-tarjeta-severidad"
                  key={alert.id}
                  style={{ '--alerts-drawer-background': alert.is_read ? 'var(--surface-2)' : cfg.bg, '--alerts-drawer-border': `1px solid ${alert.is_read ? 'var(--surface-4)' : cfg.border}` } as CSSProperties}
                >
                  <div className="alerdraw-fila-alerta">
                    <div className="alerdraw-punto-severidad alerts-drawer-insignia-dinamica" style={{ '--alerts-drawer-background': cfg.dot } as CSSProperties} />
                    <div className="u-flex1-min0">
                      <div className="alerdraw-fila-titulo-alerta">
                        <span className="alerdraw-icono-tipo">{(alert.alert_type && TYPE_ICONS[alert.alert_type]) || '🔔'}</span>
                        <span className="alerdraw-titulo-alerta">{alert.title}</span>
                      </div>
                      {alert.description && (
                        <p className="alerdraw-descripcion-alerta">
                          {alert.description}
                        </p>
                      )}
                      <div className="alerdraw-cabecera-alerta">
                        <span className="alerdraw-rotulo-metadato">
                          {fmtRelative(alert.created_at)}
                        </span>
                        <div className="alerdraw-acciones-alerta">
                          {!alert.is_read && (
                            <Button variant="secondary" size="sm" onClick={() => markRead(alert.id)}>
                              {t('alertsdrawer.leida')}
                            </Button>
                          )}
                          {puede('alertas.ver') && (
                            <Button variant="secondary" size="sm" icon={<Check />} onClick={() => resolve(alert.id)}>
                              {t('layoutshell.resolver')}
                            </Button>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            })
          )}
        </div>

        {/* Footer */}
        <div className="alerdraw-pie-panel">
          {/* Paso 4 (24-11-2026): enlace del kit con aspecto de botón secundario (antes una tarjeta a mano). */}
          <EnlaceBoton to="/alerts" onClick={onClose} icon={<ExternalLink />} className="alertsdr-ver-todas">
            {t('alertsdrawer.ver_todas_las_alertas')}
          </EnlaceBoton>
        </div>
    </Drawer>
  )
}
