/** Ficha de un incidente mayor (PENDIENTE 88): lo que se sabe, sus tickets y, a quien administra, editarlo y resolverlo. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Pencil, Undo2 } from 'lucide-react'
import { sdRoutingApi } from '../../services/api'
import type { SdFichaDeIncidenteMayor } from '../../services/api/tipos-sd'
import { Button, Input, Select, StatusBadge, Textarea, UserSelect } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { etiquetaDeCodigo } from '../../lib/legible'
import { etiquetaSd, fmtDate } from '../../pages/service-desk/sdUtils'
import { ListaDeTickets } from './EnlacesDeTicket'

type Modo = 'ver' | 'editar' | 'resolver'

export default function FichaDeIncidenteMayor({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const administra = puede('sd.administrar')
  const [modo, setModo] = useState<Modo>('ver')
  const consulta = useQuery({ queryKey: ['sd-major-incidents', id], queryFn: () => sdRoutingApi.majorIncident(id).then(r => r.data), retry: false })
  const guardar = useMutation({
    mutationFn: (datos: Record<string, unknown>) => sdRoutingApi.updateMajorIncident(id, datos),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['sd-major-incidents'] }); setModo('ver'); toast.success(t('soporte88.mi_guardado')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const formulario = (mi: SdFichaDeIncidenteMayor) => ({
    mi, ocupado: guardar.isPending, onCancelar: () => setModo('ver'), onGuardar: (d: Record<string, unknown>) => guardar.mutate(d),
  })
  return (
    <FichaLateral titulo={t('soporte88.mi_titulo')} cerrar={t('common.close')} tituloDeError={t('soporte88.mi_error')} onClose={onClose} consulta={consulta}>
      {mi => (
        <>
          <h3 className="ds-ficha__resumen">{mi.number} · {mi.title}</h3>
          {modo === 'editar' && <Edicion {...formulario(mi)} />}
          {modo === 'resolver' && <Resolver {...formulario(mi)} />}
          {modo === 'ver' && <>
            <Datos mi={mi} />
            {administra ? (
              <div className="u-wrap-8">
                <Button variant="secondary" icon={<Pencil />} onClick={() => setModo('editar')}>{t('common.edit')}</Button>
                {mi.status === 'active'
                  ? <Button icon={<CheckCircle2 />} onClick={() => setModo('resolver')}>{t('soporte88.mi_resolver')}</Button>
                  : <Button variant="secondary" icon={<Undo2 />} disabled={guardar.isPending} onClick={() => guardar.mutate({ status: 'active' })}>{t('soporte88.mi_reabrir')}</Button>}
                {mi.status === 'resolved' && <Button variant="secondary" disabled={guardar.isPending} onClick={() => guardar.mutate({ status: 'closed' })}>{t('soporte88.mi_cerrar')}</Button>}
              </div>
            ) : <p className="u-text3-xs">{t('soporte88.mi_solo_admin')}</p>}
          </>}
        </>
      )}
    </FichaLateral>
  )
}

function Datos({ mi }: { mi: SdFichaDeIncidenteMayor }) {
  const t = useAppT()
  return <>
    <DatosDeFicha datos={[
      { clave: 'estado', etiqueta: t('service_desk.ticket_status'), valor: <StatusBadge kind={mi.status === 'active' ? 'danger' : 'success'} caps={false}>{etiquetaSd('mi_st', mi.status)}</StatusBadge> },
      { clave: 'severidad', etiqueta: t('service_desk.mi_severity'), valor: etiquetaDeCodigo(t, 'legible.severidad', mi.severity) },
      { clave: 'responsable', etiqueta: t('service_desk.mi_commander'), valor: <EnlaceAFicha tipo="persona" id={mi.commander_id} nombre={mi.commander} /> },
      { clave: 'comunicacion', etiqueta: t('soporte88.mi_comunicacion'), valor: <EnlaceAFicha tipo="persona" id={mi.comm_lead_id} nombre={mi.comm_lead} /> },
      { clave: 'declarado', etiqueta: t('service_desk.mi_declared_at'), valor: fmtDate(mi.declared_at) },
      { clave: 'resuelto', etiqueta: t('service_desk.mi_resolved_at'), valor: mi.resolved_at ? fmtDate(mi.resolved_at) : '—' },
    ]} />
    <SeccionDeFicha titulo={t('service_desk.mi_impact_lbl')}><p className="sdm-pre">{mi.impact_statement || '—'}</p></SeccionDeFicha>
    {mi.resolution_summary && <SeccionDeFicha titulo={t('soporte88.mi_resolucion')}><p className="sdm-pre">{mi.resolution_summary}</p></SeccionDeFicha>}
    <SeccionDeFicha titulo={t('soporte88.mi_tickets', { n: mi.tickets.length })}>
      {mi.tickets.length ? <ListaDeTickets tickets={mi.tickets} /> : <p className="u-text2-sm">{t('soporte88.mi_sin_tickets')}</p>}
    </SeccionDeFicha>
  </>
}

interface Formulario { mi: SdFichaDeIncidenteMayor; ocupado: boolean; onCancelar: () => void; onGuardar: (d: Record<string, unknown>) => void }

function Edicion({ mi, ocupado, onCancelar, onGuardar }: Formulario) {
  const t = useAppT()
  const [f, setF] = useState({
    title: mi.title, severity: mi.severity, impact_statement: mi.impact_statement ?? '', resolution_summary: mi.resolution_summary ?? '',
    commander_id: mi.commander_id ?? '', comm_lead_id: mi.comm_lead_id ?? '',
  })
  const poner = (k: keyof typeof f, v: string) => setF(x => ({ ...x, [k]: v }))
  const enviar = () => onGuardar({ ...f, title: f.title.trim(), commander_id: f.commander_id || null, comm_lead_id: f.comm_lead_id || null })
  return (
    <form className="u-stack-12" onSubmit={e => { e.preventDefault(); enviar() }}>
      <Input label={t('service_desk.mi_title_lbl')} value={f.title} onChange={e => poner('title', e.target.value)} required />
      <Select label={t('service_desk.mi_severity_lbl')} placeholder={false} value={f.severity} onChange={e => poner('severity', e.target.value)}>
        <option value="P1">{t('service_desk.priority_p1')}</option>
        <option value="P2">{t('service_desk.priority_p2')}</option>
      </Select>
      <UserSelect label={t('service_desk.mi_commander')} value={f.commander_id} onChange={v => poner('commander_id', v)} />
      <UserSelect label={t('soporte88.mi_comunicacion')} value={f.comm_lead_id} onChange={v => poner('comm_lead_id', v)} />
      <Textarea label={t('service_desk.mi_impact_lbl')} rows={4} value={f.impact_statement} onChange={e => poner('impact_statement', e.target.value)} />
      {mi.status !== 'active' && <Textarea label={t('soporte88.mi_resolucion')} rows={4} value={f.resolution_summary} onChange={e => poner('resolution_summary', e.target.value)} />}
      <div className="u-actions-10">
        <Button type="button" variant="secondary" onClick={onCancelar}>{t('common.cancel')}</Button>
        <Button type="submit" loading={ocupado} disabled={!f.title.trim()}>{t('common.save')}</Button>
      </div>
    </form>
  )
}

function Resolver({ mi, ocupado, onCancelar, onGuardar }: Formulario) {
  const t = useAppT()
  const [texto, setTexto] = useState(mi.resolution_summary ?? '')
  return (
    <form className="u-stack-12" onSubmit={e => { e.preventDefault(); onGuardar({ status: 'resolved', resolution_summary: texto.trim() }) }}>
      <Textarea label={t('soporte88.mi_resolucion')} rows={5} value={texto} onChange={e => setTexto(e.target.value)} hint={t('soporte88.mi_resolver_ayuda')} autoFocus />
      <div className="u-actions-10">
        <Button type="button" variant="secondary" onClick={onCancelar}>{t('common.cancel')}</Button>
        <Button type="submit" icon={<CheckCircle2 />} loading={ocupado} disabled={!texto.trim()}>{t('soporte88.mi_resolver')}</Button>
      </div>
    </form>
  )
}
