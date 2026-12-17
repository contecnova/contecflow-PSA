// Pestaña de sesiones UAT del portal de cliente (lista, alta y detalle). 23-11-2026: troceado de ClientPortalPage sin cambio de comportamiento.
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { portalApi, deliverablesApi } from '../services/api'
import { Button, Pulsable, Spinner, EmptyState } from '../components/ui'
import { FlaskConical, Plus, AlertTriangle, CheckCircle2, XCircle, Bug } from 'lucide-react'
import { fmtDate } from '../utils/helpers'
import { STATUS_CFG } from '../constants/sharedStatus'
import { useAppT } from '../i18n/AppLangContext'
import DetalleDeUat from '../components/portal/DetalleDeUat'
import FormularioDeUat from '../components/portal/FormularioDeUat'
import { StatusBadge, colorVar } from './ClientPortalComun'

export function UATTab({ projectId }: { projectId: string }) {
  const t = useAppT()
  const [showCreate, setShowCreate] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const { data: sessions = [], isLoading } = useQuery({
    queryKey: ['uat-team', projectId],
    queryFn: () => portalApi.uat({ project_id: projectId }).then(r => r.data),
    enabled: !!projectId,
  })
  const { data: deliverables = [] } = useQuery({
    queryKey: ['deliverables-uat', projectId],
    queryFn: () => deliverablesApi.listByProject(projectId).then(r => r.data.deliverables || []),
    enabled: !!projectId,
  })
  const selectedSession = selectedId ? (sessions.find(s => s.id === selectedId) ?? null) : null

  return (
    <div>
      <div className="cpp-tab-head">
        <div className="u-text2-base">{sessions.length} {t('client_portal.uat_sessions_count')}</div>
        {projectId && <Button onClick={() => setShowCreate(true)} icon={<Plus />}>{t('client_portal.uat_new_session')}</Button>}
      </div>
      {isLoading ? <Spinner /> : sessions.length === 0 ? (
        <EmptyState svgIcon={<FlaskConical />} title={t('client_portal.uat_empty_title')} description={t('client_portal.uat_empty_desc')} />
      ) : (
        <div className="u-stack-10">
          {sessions.map(s => (
            <Pulsable key={s.id}
              className={STATUS_CFG[s.status] ? 'ds-card cpp-uat has-color' : 'ds-card cpp-uat'}
              style={STATUS_CFG[s.status] ? colorVar(STATUS_CFG[s.status].color) : undefined}
              onClick={() => setSelectedId(s.id)}>
              <div className="cpp-row-top cpp-row-top--mb">
                <div>
                  <div className="cpp-title-row">
                    <span className="u-text2-mono-xs">{s.code}</span>
                    <span className="u-md-700">{s.title}</span>
                    {s.overdue && <span className="cpp-overdue cpp-con-icono"><AlertTriangle size={12} aria-hidden="true" />{t('client_portal.uat_overdue')}</span>}
                  </div>
                  <div className="u-text2-sm cpp-con-icono">
                    {s.deadline && `${t('client_portal.uat_deadline')}: ${fmtDate(s.deadline)} · `}
                    {s.stats.total} {t('client_portal.uat_cases')} ·
                    <CheckCircle2 size={12} className="u-success" aria-label={t('clientportalpage.estado_passed')} />{s.stats.passed} ·
                    <XCircle size={12} className="u-danger" aria-label={t('clientportalpage.estado_failed')} />{s.stats.failed}
                  </div>
                </div>
                <StatusBadge status={s.status} cfg={STATUS_CFG} />
              </div>
              {s.stats.total > 0 && (
                <div className="cpp-progress" aria-hidden="true">
                  <div className="cpp-progress__bar" style={{ '--cpp-pct': `${(s.stats.passed / s.stats.total) * 100}%` } as CSSProperties} />
                </div>
              )}
              {s.issues.length > 0 && (
                <div className="cpp-uat__issues cpp-con-icono">
                  <Bug size={12} aria-hidden="true" />{`${s.issues.filter(i => i.status === 'open').length} ${t('client_portal.uat_open_issues')}`}
                </div>
              )}
            </Pulsable>
          ))}
        </div>
      )}
      {showCreate && projectId && <FormularioDeUat projectId={projectId} entregables={deliverables} onClose={() => setShowCreate(false)} />}
      {selectedSession && <DetalleDeUat session={selectedSession} onClose={() => setSelectedId(null)} />}
    </div>
  )
}
