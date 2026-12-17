/**
 * Ficha de una propuesta de cartera (PENDIENTE 88): todo lo que se pidió, su puntuación por criterio, la decisión y la
 * capacidad que necesita. Antes, una vez enviada, solo quedaban a la vista el título y la puntuación total.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FolderPlus, Pencil } from 'lucide-react'
import { Aviso, Button, DatosDeFicha, FichaLateral, Input, Modal, PieDeModal, SeccionDeFicha, Spinner, StatusBadge, TablaSimple, UserSelect } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtDate, fmtHours } from '../../utils/helpers'
import { carteraApi, type Propuesta } from '../../services/api'

export const KIND: Record<string, 'neutral' | 'warning' | 'info' | 'success' | 'danger' | 'accent'> = {
  draft: 'neutral', in_review: 'warning', in_progress: 'info', approved: 'success', rejected: 'danger', converted: 'accent',
}
export const sePuedeEditar = (p: Propuesta) => ['draft', 'in_progress', 'rejected'].includes(p.status)

/** Convertir en proyecto eligiendo su nombre y quién lo dirige. */
export function ConvertirPropuesta({ propuesta, onClose }: { propuesta: Propuesta; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [nombre, setNombre] = useState(propuesta.title)
  const [pm, setPm] = useState('')
  const convertir = useMutation({
    mutationFn: () => carteraApi.convertir(propuesta.id, { name: nombre.trim(), pm_id: pm || undefined }),
    onSuccess: () => { toast.success(t('cartera.convertida')); qc.invalidateQueries({ queryKey: ['propuestas'] }); qc.invalidateQueries({ queryKey: ['propuesta'] }); onClose() },
    onError: e => toast.error(extractErr(e, t('cartera.error'))),
  })
  return (
    <Modal open title={t('cartera.convertir')} subtitle={propuesta.title} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={t('cartera.nombre_del_proyecto')} value={nombre} maxLength={255} onChange={e => setNombre(e.target.value)} />
        <UserSelect label={t('cartera.jefe_de_proyecto')} value={pm} onChange={id => setPm(id)} placeholder={t('cartera.jefe_por_defecto')} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button icon={<FolderPlus />} loading={convertir.isPending} disabled={!nombre.trim()} onClick={() => convertir.mutate()}>{t('cartera.convertir')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function CapacidadDePropuesta({ id }: { id: string }) {
  const t = useAppT()
  const { data, isLoading } = useQuery({ queryKey: ['propuesta-capacidad', id], queryFn: () => carteraApi.capacidad(id) })
  if (isLoading) return <Spinner />
  if (!data || data.roles.length === 0) return <p className="plan-muted">{t('cartera.sin_roles')}</p>
  return (
    <div className="plan-stack">
      <Aviso tono={data.fits ? 'exito' : 'peligro'}>
        {data.fits ? t('cartera.cabe', { desde: fmtDate(data.from), hasta: fmtDate(data.to) }) : t('cartera.no_cabe', { desde: fmtDate(data.from), hasta: fmtDate(data.to) })}
      </Aviso>
      <TablaSimple claseTabla="plan-tabla">
        <thead><tr><th>{t('cartera.col_rol')}</th><th className="plan-num">{t('cartera.col_pedidas')}</th><th className="plan-num">{t('cartera.col_personas')}</th><th className="plan-num">{t('cartera.col_libres')}</th><th className="plan-num">{t('cartera.col_hueco')}</th></tr></thead>
        <tbody>
          {data.roles.map(r => (
            <tr key={r.role}><td>{r.role}</td><td className="plan-num">{r.needed_hours}</td><td className="plan-num">{r.people}</td>
              <td className="plan-num">{r.free_hours}</td><td className={`plan-num ${r.gap_hours > 0 ? 'plan-critica' : 'plan-ok'}`}>{r.gap_hours}</td></tr>
          ))}
        </tbody>
      </TablaSimple>
    </div>
  )
}

function Contenido({ p, onEditar }: { p: Propuesta; onEditar: (p: Propuesta) => void }) {
  const t = useAppT()
  const { puede } = useAuth()
  const dinero = useFormatoMoneda()
  const [convirtiendo, setConvirtiendo] = useState(false)
  const { data: criterios = [] } = useQuery({ queryKey: ['cartera-criterios'], queryFn: carteraApi.criterios })
  const puntuados = criterios.filter(c => p.scores[c.id] != null)
  const dato = (clave: string, etiqueta: string, valor: React.ReactNode) => ({ clave, etiqueta, valor: valor ?? '—' })
  return (
    <>
      <div className="u-row-center-8">
        <StatusBadge kind={KIND[p.status]}>{t(`cartera.estado_${p.status}`)}</StatusBadge>
        {p.current_gate && <span className="u-text2-sm">{p.gate_index + 1}/{p.gates_total} · {p.current_gate.name}</span>}
        {puede('cartera.usar') && sePuedeEditar(p) && <Button size="sm" variant="secondary" icon={<Pencil />} onClick={() => onEditar(p)}>{t('common.edit')}</Button>}
        {puede('cartera.gestionar') && p.status === 'approved' && <Button size="sm" icon={<FolderPlus />} onClick={() => setConvirtiendo(true)}>{t('cartera.convertir')}</Button>}
      </div>
      {!sePuedeEditar(p) && <p className="u-text2-sm">{t('cartera.no_se_edita_ya')}</p>}
      {p.decision_note && <Aviso tono={p.status === 'rejected' ? 'peligro' : 'info'}>{t('cartera.motivo_de_la_decision')}: {p.decision_note}</Aviso>}
      <p className="u-prewrap">{p.description || t('cartera.sin_descripcion')}</p>
      <DatosDeFicha datos={[
        dato('cliente', t('cartera.cliente'), <EnlaceAFicha tipo="cliente" id={p.client_id} nombre={p.client_name} />),
        dato('pide', t('cartera.la_pide'), <EnlaceAFicha tipo="persona" id={p.requested_by} nombre={p.requested_by_name} />),
        dato('patrocina', t('cartera.patrocinador'), <EnlaceAFicha tipo="persona" id={p.sponsor_id} nombre={p.sponsor_name} />),
        dato('cartera', t('cartera.cartera'), p.portfolio_name),
        dato('plantilla', t('cartera.plantilla'), p.template_name),
        dato('presupuesto', t('cartera.col_presupuesto'), p.estimated_budget == null ? null : dinero(p.estimated_budget)),
        dato('horas', t('cartera.campo_horas'), p.estimated_hours == null ? null : fmtHours(p.estimated_hours)),
        dato('ventana', t('cartera.col_ventana'), p.wanted_start ? `${fmtDate(p.wanted_start)} – ${fmtDate(p.wanted_end)}` : null),
        ...(p.project_id ? [dato('proyecto', t('tarifas_ui.un_proyecto'), <EnlaceAFicha tipo="proyecto" id={p.project_id}>{t('cartera.ver_proyecto')}</EnlaceAFicha>)] : []),
      ]} />
      <SeccionDeFicha titulo={`${t('cartera.puntuacion')}${p.score == null ? '' : ` · ${p.score}`}`}>
        {puntuados.length ? <DatosDeFicha datos={puntuados.map(c => dato(c.id, c.name, `${p.scores[c.id]}/10`))} /> : <p className="ds-muted">{t('cartera.sin_puntuar')}</p>}
      </SeccionDeFicha>
      <SeccionDeFicha titulo={t('cartera.roles_que_pide')}><CapacidadDePropuesta id={p.id} /></SeccionDeFicha>
      {convirtiendo && <ConvertirPropuesta propuesta={p} onClose={() => setConvirtiendo(false)} />}
    </>
  )
}

export default function FichaDePropuesta({ id, onEditar, onClose }: { id: string; onEditar: (p: Propuesta) => void; onClose: () => void }) {
  const t = useAppT()
  const consulta = useQuery({ queryKey: ['propuesta', id], queryFn: () => carteraApi.propuesta(id) })
  return (
    <FichaLateral titulo={consulta.data?.title ?? t('cartera.col_propuesta')} cerrar={t('common.close')} tituloDeError={t('cartera.error')} consulta={consulta} onClose={onClose}>
      {p => <Contenido p={p} onEditar={onEditar} />}
    </FichaLateral>
  )
}
