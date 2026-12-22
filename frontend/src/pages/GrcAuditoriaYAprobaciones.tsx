// Pestañas de registro de auditoria y aprobaciones de GRC. 23-11-2026: troceado de GrcPage sin cambio de comportamiento.
import { useAppLang, useAppT } from '../i18n/AppLangContext'
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { grcApi, approvalsApi } from '../services/api'
import { Link } from 'react-router-dom'
import type { EventoDeAuditoriaGrc as AuditEvent } from '../services/api/tipos-grc'
import { AlertTriangle, CheckCircle2, ClipboardList, GitPullRequestArrow, KeyRound, Pencil, RefreshCw, RotateCcw, ScrollText, ShieldAlert, Trash2, Zap } from 'lucide-react'
import { Button, Chip, DatosDeFicha, Spinner, EmptyState, IconButton, Modal, Pulsable, rutaDeConfiguracion, usePuedeConfigurar, StatusBadge } from '../components/ui'
import { fmtDateTime } from '../utils/helpers'
import { alpha } from '../constants/theme'
import { SEV_COLOR } from './GrcComun'
import { type Workflow } from './GrcSod'
import { etiquetaDeTipo } from '../lib/legible'
import CambiosDeRegistro from '../components/auditoria/CambiosDeRegistro'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'

// ═══════════════════════════════════════════════════════════════════════════════
// 4. AUDIT LOG GRC
// ═══════════════════════════════════════════════════════════════════════════════
export function AuditLogTab() {
  const { t } = useAppLang()
  const traducir = useAppT()
  const [severity, setSeverity] = useState('')
  const [abierto, setAbierto] = useState<AuditEvent | null>(null)

  const { data: log = [], isLoading, refetch } = useQuery<AuditEvent[]>({
    queryKey: ['grc-audit-log', severity],
    queryFn: () => grcApi.auditLog(severity ? { severity } : {}).then(r => r.data),
  })

  const ACTION_ICONS: Record<string, JSX.Element> = {
    permission_changed: <KeyRound size={14} />, permission_matrix_reset: <RotateCcw size={14} />,
    sod_rule_created: <AlertTriangle size={14} />, sod_rule_updated: <Pencil size={14} />, sod_rule_deleted: <Trash2 size={14} />,
    sod_violation_detected: <ShieldAlert size={14} />, sod_violation_resolved: <CheckCircle2 size={14} />, approval_override: <Zap size={14} />,
  }

  return (
    <div>
      <div className="grc-panel-gris">
        <strong className="u-text1">{t('pagina_grc.audit_log_inmutable_grc')}</strong> {traducir('grc.todos_los_eventos_de_seguridad_cambios_de')}
      </div>

      <div className="grc-barra-pestanas-centrada">
        <span className="u-text2-sm">{t('pagina_grc.severidad')}</span>
        {[['', t('pagina_grc.todas')], ['info', t('pagina_grc.info')], ['warning', t('pagina_grc.aviso')], ['critical', t('pagina_grc.critico')]].map(([val, label]) => (
          <Button key={val} size="sm" variant={severity === val ? 'primary' : 'secondary'} onClick={() => setSeverity(val)}>
            {label}
          </Button>
        ))}
        <IconButton onClick={() => refetch()} ariaLabel={t('pagina_grc.refrescar_audit_log')}><RefreshCw size={14} /></IconButton>
      </div>

      {isLoading ? <Spinner /> : log.length === 0 ? (
        <EmptyState icon={<ScrollText />} title={traducir('grc.sin_eventos_de_auditoria')} description={t('pagina_grc.los_eventos_de_seguridad_apareceran_aqui')} />
      ) : (
        <div className="grc-stack">
          {log.map((e: AuditEvent) => {
            const sc = SEV_COLOR[e.severity || ''] || 'var(--text-2)'
            return (
              <div key={e.id} className="ds-card ds-card--compacto grc-page-fila-borde-dinamico" style={{ '--grc-page-border-left': `3px solid ${sc}` } as CSSProperties}>
                <div className="grc-cabecera-flujo">
                  <div className="u-row-center-8">
                    <span className="grc-icono-accion" aria-hidden>{ACTION_ICONS[e.action_type || ''] || <ClipboardList size={14} />}</span>
                    <span className="u-text1-sm-600">{t(`grc.evento_${e.action_type}`)}</span>
                    {e.resource_type && <StatusBadge caps={false}>{etiquetaDeTipo(traducir, e.resource_type)}</StatusBadge>}
                    <span className="grc-etiqueta-dinamica grc-page-etiqueta-dinamica" style={{ '--grc-page-color': sc, '--grc-page-background': alpha(sc, '15') } as CSSProperties}>{t(`grc.severidad_${e.severity}`)}</span>
                  </div>
                  <span className="grc-fecha-registro">{fmtDateTime(e.timestamp)}</span>
                </div>
                <div className="u-text2-xs">
                  {e.user_name && <span>{t('pagina_grc.actor')}{' '}<strong>{e.user_name}</strong>{e.ip_address ? t('pagina_grc.ip', { ip_address: e.ip_address }) : ''}</span>}
                  <Pulsable className="ficha-enlace" onClick={() => setAbierto(e)}>{t('grc.ver_detalle')}</Pulsable>
                </div>
              </div>
            )
          })}
        </div>
      )}
      {abierto && (
        <Modal open size="lg" title={t(`grc.evento_${abierto.action_type}`)} onClose={() => setAbierto(null)}>
          <div className="u-stack-12">
            <DatosDeFicha datos={[
              { clave: 'cuando', etiqueta: t('grc.ficha_fecha'), valor: fmtDateTime(abierto.timestamp) },
              { clave: 'quien', etiqueta: t('grc.ficha_quien'), valor: <EnlaceAFicha tipo="persona" id={abierto.user_id} nombre={abierto.user_name} /> },
              { clave: 'que', etiqueta: t('grc.ficha_sobre_que'), valor: abierto.resource_type ? etiquetaDeTipo(traducir, abierto.resource_type) : '—' },
              { clave: 'ip', etiqueta: t('grc.ficha_ip'), valor: abierto.ip_address || '—' },
              { clave: 'gravedad', etiqueta: t('grc.ficha_gravedad'), valor: t(`grc.severidad_${abierto.severity}`) },
            ]} />
            <CambiosDeRegistro despues={abierto.detail && typeof abierto.detail === 'object' ? abierto.detail as Record<string, unknown> : null} />
          </div>
        </Modal>
      )}
    </div>
  )
}

export function ApprovalsTab() {
  const { t } = useAppLang()
  const traducir = useAppT()
  const puedeFlujos = usePuedeConfigurar('approval-workflows')
  const { data: workflows = [], isLoading } = useQuery<Workflow[]>({
    queryKey: ['approval-workflows-grc'],
    queryFn: () => approvalsApi.listWorkflows(undefined).then(r => r.data),
  })

  return (
    <div>
      <div className="grc-panel-resumen">
        {traducir('grc.los')} <strong className="u-text1">{traducir('grc.flujos_de_aprobacion')}</strong> {traducir('grc.mitigan_los_riesgos_sod_anadiendo_revision_obligatoria')}{' '}
        <Link to="/approvals" className="u-accent">{t('pagina_grc.aprobaciones')}</Link>.
      </div>

      {isLoading ? <Spinner /> : workflows.length === 0 ? (
        <EmptyState icon={<GitPullRequestArrow />} title={traducir('grc.sin_flujos_de_aprobacion')}
          description={t('pagina_grc.configura_flujos_de_aprobacion_para_mitigar')} />
      ) : (
        <div className="u-stack-10">
          {workflows.map(wf => (
            <div key={wf.id} className="ds-card ds-card--compacto">
              <div className="grc-cabecera-aprobaciones">
                <div>
                  {puedeFlujos
                    ? <Link className="grc-nombre-flujo" to={`${rutaDeConfiguracion('approval-workflows')}?flujo=${encodeURIComponent(wf.id)}`}>{wf.name}</Link>
                    : <span className="grc-nombre-flujo">{wf.name}</span>}
                  <StatusBadge caps={false}>{etiquetaDeTipo(traducir, wf.entity_type)}</StatusBadge>
                </div>
                <span className={`grc-estado-flujo ${wf.is_active ? 'grc-page-estado-correcto' : 'grc-page-estado-inactivo'}`}>
                  {wf.is_active ? t('pagina_grc.activo') : t('pagina_grc.inactivo')}
                </span>
              </div>
              <div className="u-wrap-6">
                {(wf.steps || []).map((step, i) => (
                  <div key={step.id} className="grc-paso-flujo">
                    {i > 0 && <span className="grc-flecha-paso">→</span>}
                    <Chip>
                      {step.name || step.approver_role || step.approver_user_name || t('pagina_grc.paso') + (i+1)}
                    </Chip>
                  </div>
                ))}
                {(!wf.steps || wf.steps.length === 0) && (
                  <span className="u-text3-sm">{traducir('grc.sin_pasos_configurados')}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
