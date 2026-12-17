/**
 * Ficha de una sesión UAT del portal (PENDIENTE 88): descripción, acceso, guía, casos con sus pasos e incidencias.
 * Quien gestiona el portal la edita y le añade casos mientras el cliente no la firme, y reabre incidencias.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ExternalLink, Minus, Pencil, Plus, XCircle } from 'lucide-react'
import { deliverablesApi, portalApi } from '../../services/api'
import type { PortalCasoDePrueba, PortalIncidenciaUat } from '../../services/api/tipos-alm'
import { Button, Modal, PieDeModal, Select } from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { STATUS_CFG } from '../../constants/sharedStatus'
import { extractErr, fmtDate } from '../../utils/helpers'
import { isSafeUrl, sanitizeUrl } from '../../utils/security'
import { StatusBadge, colorVar, type CasoNuevo, type SesionUat } from '../../pages/ClientPortalComun'
import FormularioDeUat, { CamposDeCaso } from './FormularioDeUat'
import '../../pages/ClientPortalPage.css'

const COLOR_DE_GRAVEDAD: Record<string, string> = { low: 'var(--success)', medium: 'var(--accent)', high: 'var(--warning)', critical: 'var(--danger)', blocker: 'var(--danger)' }
const ESTADOS_DE_INCIDENCIA = ['open', 'fixed', 'deferred', 'wontfix']

function Enlace({ url }: { url: string }) {
  if (!isSafeUrl(url) || !/^https?:/i.test(url.trim())) return <>{url}</>
  return <a href={sanitizeUrl(url)} target="_blank" rel="noopener noreferrer" className="ficha-enlace">{url} <ExternalLink size={12} aria-hidden /></a>
}

function Caso({ caso }: { caso: PortalCasoDePrueba }) {
  const t = useAppT()
  const color = caso.status === 'passed' ? 'var(--success)' : caso.status === 'failed' ? 'var(--danger)' : 'var(--text-2)'
  return (
    <div className="ds-card ds-card--compacto cpp-item--case" style={colorVar(color)}>
      <div className="cpp-row-top">
        <div className="u-flex1">
          <div className="cpp-item__title">{caso.title}</div>
          {caso.steps && <p className="u-text2-sm u-prewrap">{`${t('client_portal.uat_test_case_steps_placeholder')}: ${caso.steps}`}</p>}
          {caso.expected_result && <p className="u-text2-sm u-prewrap">{`${t('client_portal.uat_expected')}: ${caso.expected_result}`}</p>}
          {caso.actual_result && <p className="cpp-item__result u-prewrap">{`${t('client_portal.uat_result')}: ${caso.actual_result}`}</p>}
          {caso.notes && <p className="u-text2-sm u-prewrap">{caso.notes}</p>}
        </div>
        <span className="cpp-chip cpp-con-icono">
          {caso.status === 'passed' ? <><CheckCircle2 size={12} aria-hidden="true" />{t('clientportalpage.estado_passed')}</>
            : caso.status === 'failed' ? <><XCircle size={12} aria-hidden="true" />{t('clientportalpage.estado_failed')}</>
            : <><Minus size={12} aria-hidden="true" />{t(caso.status === 'skipped' ? 'portaleq.caso_omitido' : 'client_portal.uat_pending')}</>}
        </span>
      </div>
    </div>
  )
}

function Incidencia({ incidencia, gestiona, onEstado }: { incidencia: PortalIncidenciaUat; gestiona: boolean; onEstado: (estado: string) => void }) {
  const t = useAppT()
  const conocida = ESTADOS_DE_INCIDENCIA.includes(incidencia.status)
  return (
    <div className={`ds-card ds-card--compacto${incidencia.status === 'open' ? ' cpp-item--issue-open' : ''}`} style={colorVar(COLOR_DE_GRAVEDAD[incidencia.severity] ?? 'var(--text-2)')}>
      <div className="cpp-row-top cpp-row-top--gap">
        <div className="u-flex1">
          <div className="cpp-title-row cpp-title-row--sm">
            <span className="cpp-sev">{t(`clientportalpage.sev_${COLOR_DE_GRAVEDAD[incidencia.severity] ? incidencia.severity : 'medium'}`)}</span>
            <span className="u-base-600">{incidencia.title}</span>
          </div>
          <p className="cpp-issue__desc u-prewrap">{incidencia.description}</p>
          {incidencia.steps_to_reproduce && <p className="u-text2-sm u-prewrap">{`${t('portaleq.pasos_para_reproducir')}: ${incidencia.steps_to_reproduce}`}</p>}
        </div>
        {gestiona ? (
          <Select suelto tamano="sm" placeholder={false} value={conocida ? incidencia.status : 'open'} onChange={e => onEstado(e.target.value)}
            aria-label={t('clientportalpage.estado_incidencia', { title: incidencia.title })} className="cpp-select-sm">
            {ESTADOS_DE_INCIDENCIA.map(e => <option key={e} value={e}>{t(`client_portal.uat_issue_${e}`)}</option>)}
          </Select>
        ) : <span className="cpp-resolved">{t(`client_portal.uat_issue_${conocida ? incidencia.status : 'open'}`)}</span>}
      </div>
    </div>
  )
}

export default function DetalleDeUat({ session: s, onClose }: { session: SesionUat; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const gestiona = puede('clientes.gestionar')
  const firmada = !!s.completed_at
  const [editando, setEditando] = useState(false)
  const [caso, setCaso] = useState<CasoNuevo | null>(null)
  const { data: entregables = [] } = useQuery({
    queryKey: ['deliverables-uat', s.project_id],
    queryFn: () => deliverablesApi.listByProject(s.project_id).then(r => r.data.deliverables || []),
  })
  const entregable = entregables.find(d => d.id === s.deliverable_id)
  const refrescar = () => {
    void qc.invalidateQueries({ queryKey: ['uat-team'] })
    void qc.invalidateQueries({ queryKey: ['uat-team-client'] })
  }
  const fallo = (e: unknown) => toast.error(extractErr(e, t('ai.generic_error')))
  const cambiarIncidencia = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => portalApi.updateUatStatus(id, { status }), onSuccess: refrescar, onError: fallo,
  })
  const anadirCaso = useMutation({
    mutationFn: (c: CasoNuevo) => portalApi.addTestCase(s.id, { ...c, order: s.test_cases.length }),
    onSuccess: () => { setCaso(null); refrescar() }, onError: fallo,
  })
  if (editando) return <FormularioDeUat projectId={s.project_id} entregables={entregables} sesion={s} onClose={() => setEditando(false)} />
  return (
    <Modal open title={`${s.code} — ${s.title}`} onClose={onClose} size="lg">
      <div className="u-stack-16">
        <DatosDeFicha datos={[
          { clave: 'estado', etiqueta: t('common.status'), valor: <StatusBadge status={s.status} cfg={STATUS_CFG} /> },
          { clave: 'entregable', etiqueta: t('client_portal.uat_label_deliverable'), valor: entregable && <EnlaceAFicha tipo="entregable" id={entregable.id} codigo={entregable.code} nombre={entregable.name} /> },
          { clave: 'desde', etiqueta: t('client_portal.uat_label_available_from'), valor: s.available_from && fmtDate(s.available_from) },
          { clave: 'limite', etiqueta: t('client_portal.uat_deadline'), valor: s.deadline && fmtDate(s.deadline) },
          { clave: 'entorno', etiqueta: t('client_portal.uat_detail_test_env'), valor: s.test_environment && <Enlace url={s.test_environment} /> },
          { clave: 'guia', etiqueta: t('portaleq.uat_guia'), valor: s.test_guide_url && <Enlace url={s.test_guide_url} /> },
          { clave: 'acceso', etiqueta: t('client_portal.uat_label_test_credentials'), valor: gestiona && s.test_credentials },
          { clave: 'firmada', etiqueta: t('portaleq.uat_firmada_el'), valor: s.completed_at && fmtDate(s.completed_at) },
        ].filter(d => d.valor)} />
        {s.description && <p className="u-prewrap">{s.description}</p>}
        {s.client_notes && (
          <div className="cpp-notes">
            <div className="cpp-notes__title">{t('client_portal.uat_detail_client_notes')}</div>
            <p className="cpp-notes__text">{s.client_notes}</p>
          </div>
        )}
        <section className="u-stack-8">
          <div className="cpp-section-title">{t('client_portal.uat_detail_cases_summary', { passed: s.stats.passed, total: s.stats.total })}</div>
          {s.test_cases.map(c => <Caso key={c.id} caso={c} />)}
          {caso ? (
            <div className="cpp-case">
              <CamposDeCaso caso={caso} indice={s.test_cases.length + 1} onCambiar={setCaso} />
              <div className="u-wrap-8">
                <Button size="sm" onClick={() => anadirCaso.mutate(caso)} loading={anadirCaso.isPending} disabled={caso.title.trim().length < 4}>{t('common.save')}</Button>
                <Button size="sm" variant="secondary" onClick={() => setCaso(null)}>{t('common.cancel')}</Button>
              </div>
            </div>
          ) : gestiona && !firmada && (
            <div><Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setCaso({ title: '', steps: '', expected_result: '' })}>{t('client_portal.uat_add_test_case')}</Button></div>
          )}
        </section>
        {s.issues.length > 0 && (
          <section className="u-stack-8">
            <div className="cpp-section-title">{t('client_portal.uat_issues_summary', { n: s.issues.filter(i => i.status === 'open').length })}</div>
            {s.issues.map(i => <Incidencia key={i.id} incidencia={i} gestiona={gestiona} onEstado={status => cambiarIncidencia.mutate({ id: i.id, status })} />)}
          </section>
        )}
        {gestiona && firmada && <p className="u-text3-sm">{t('portaleq.uat_firmada_no_se_edita')}</p>}
      </div>
      <PieDeModal>
        <Button variant="secondary" onClick={onClose}>{t('client_portal.close')}</Button>
        {gestiona && !firmada && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
      </PieDeModal>
    </Modal>
  )
}
