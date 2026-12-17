/** Ficha de una solicitud de cambio (PENDIENTE 88): todo lo que se vota o se aprueba, y en qué ventana se hace. */
import { useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock } from 'lucide-react'
import { cabApi, projectChangesApi } from '../../services/api'
import type { FichaDeSolicitudDeCambio } from '../../services/api/tipos-proyectos'
import { Button, Modal, Select, Textarea } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtCurrency, fmtDate, fmtDateTime } from '../../utils/helpers'
import { impactoDe, StatusBadge } from './comun'

const PROGRAMABLES = ['submitted', 'under_review', 'approved']

/** Programarlo otra vez en la misma ventana corrige sus planes. */
function ProgramarEnVentana({ cambio, onClose }: { cambio: FichaDeSolicitudDeCambio; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const actual = cambio.windows[0]
  const [f, setF] = useState({ window_id: actual?.id ?? '', rollback_plan: actual?.rollback_plan ?? '', test_plan: actual?.test_plan ?? '' })
  const { data: ventanas = [] } = useQuery({ queryKey: ['maintenance-windows', { todas: false }], queryFn: () => cabApi.windows({ upcoming_only: true, page_size: 50 }).then(r => r.data) })
  const opciones = actual && !ventanas.some(v => v.id === actual.id) ? [actual, ...ventanas] : ventanas
  const { mutate, isPending } = useMutation({
    mutationFn: () => cabApi.schedule(cambio.id, { window_id: f.window_id, rollback_plan: f.rollback_plan.trim() || null, test_plan: f.test_plan.trim() || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['changes'] }); qc.invalidateQueries({ queryKey: ['cab-pending'] }); onClose() },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  return (
    <Modal open onClose={onClose} title={t('changes.programar_titulo', { codigo: cambio.code })} footer={<>
      <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
      <Button disabled={!f.window_id} loading={isPending} onClick={() => mutate()}>{t('common.save')}</Button>
    </>}>
      <div className="u-stack-12">
        <Select label={t('changes.ventana')} hint={opciones.length ? undefined : t('changes.sin_ventanas_programadas')} placeholder={false} value={f.window_id} onChange={e => setF(a => ({ ...a, window_id: e.target.value }))}>
          <option value="">{t('changes.elige_ventana')}</option>
          {opciones.map(v => <option key={v.id} value={v.id}>{v.name} · {fmtDateTime(v.start_dt)}</option>)}
        </Select>
        <Textarea label={t('changes.plan_vuelta_atras')} rows={3} value={f.rollback_plan} onChange={e => setF(a => ({ ...a, rollback_plan: e.target.value }))} />
        <Textarea label={t('changes.plan_pruebas')} rows={3} value={f.test_plan} onChange={e => setF(a => ({ ...a, test_plan: e.target.value }))} />
      </div>
    </Modal>
  )
}

export default function FichaDeCambio({ id, onClose, acciones }: { id: string; onClose: () => void; acciones: (c: FichaDeSolicitudDeCambio) => ReactNode }) {
  const t = useAppT()
  const moneda = useFormatoMoneda().moneda
  const gestionaComite = useAuth().puede('cab.gestionar')
  const [programando, setProgramando] = useState(false)
  const consulta = useQuery({ queryKey: ['changes', 'ficha', id], queryFn: () => projectChangesApi.porId(id).then(r => r.data), retry: false })
  return (
    <>
      <FichaLateral titulo={t('changes.ficha')} cerrar={t('common.close')} tituloDeError={t('changes.error_ficha')} onClose={onClose} consulta={consulta}>
        {c => (
          <>
            <div>
              <h3 className="ds-ficha__resumen">{c.code} — {c.title}</h3>
              <StatusBadge status={c.status} />
            </div>
            <div className="u-wrap-center-8">
              {acciones(c)}
              {gestionaComite && PROGRAMABLES.includes(c.status) && (
                <Button size="sm" variant="secondary" icon={<CalendarClock />} onClick={() => setProgramando(true)}>{t('changes.programar')}</Button>
              )}
            </div>
            <DatosDeFicha datos={[
              { clave: 'proyecto', etiqueta: t('uikit.etiqueta_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={c.project_id} codigo={c.project_code} nombre={c.project_name} /> },
              { clave: 'impacto', etiqueta: t('changes.impact'), valor: t(impactoDe(c.impact).labelKey) },
              { clave: 'coste', etiqueta: t('changes.extra_cost'), valor: c.cost_impact && fmtCurrency(c.cost_impact, moneda) },
              { clave: 'dias', etiqueta: t('changes.extra_days'), valor: c.schedule_impact_days },
              { clave: 'pide', etiqueta: t('changes.pedido_por'), valor: c.requester_name && <EnlaceAFicha tipo="persona" id={c.requested_by} nombre={c.requester_name} /> },
              { clave: 'creado', etiqueta: t('changes.creado'), valor: c.created_at && fmtDate(c.created_at) },
              { clave: 'enviado', etiqueta: t('changes.enviado_el'), valor: c.submitted_at && fmtDate(c.submitted_at) },
              { clave: 'aprueba', etiqueta: t('changes.aprobado_por'), valor: c.approver_name && <EnlaceAFicha tipo="persona" id={c.approved_by} nombre={c.approver_name} /> },
              { clave: 'aprobado', etiqueta: t('changes.aprobado_el'), valor: c.approved_at && fmtDate(c.approved_at) },
              { clave: 'implantado', etiqueta: t('changes.implementado_el'), valor: c.implemented_at && fmtDate(c.implemented_at) },
            ].filter(d => d.valor)} />
            {[
              { titulo: t('common.description'), texto: c.description },
              { titulo: t('changes.justificacion'), texto: c.justification },
              { titulo: t('changes.impacto_en_el_alcance'), texto: c.scope_impact },
              { titulo: t('changes.notas_de_resolucion'), texto: c.resolution_notes },
            ].filter(x => x.texto).map(x => <SeccionDeFicha key={x.titulo} titulo={x.titulo}><p className="ds-ficha__texto">{x.texto}</p></SeccionDeFicha>)}
            {c.windows.map(v => (
              <SeccionDeFicha key={v.id} titulo={`${t('changes.ventana')}: ${v.name}`}>
                <p>{fmtDateTime(v.start_dt)} → {fmtDateTime(v.end_dt)}</p>
                {v.rollback_plan && <p className="ds-ficha__texto"><strong>{t('changes.plan_vuelta_atras')}:</strong> {v.rollback_plan}</p>}
                {v.test_plan && <p className="ds-ficha__texto"><strong>{t('changes.plan_pruebas')}:</strong> {v.test_plan}</p>}
              </SeccionDeFicha>
            ))}
          </>
        )}
      </FichaLateral>
      {programando && consulta.data && <ProgramarEnVentana cambio={consulta.data} onClose={() => setProgramando(false)} />}
    </>
  )
}
