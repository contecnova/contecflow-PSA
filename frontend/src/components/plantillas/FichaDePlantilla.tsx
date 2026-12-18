/**
 * Una plantilla de proyecto entera (fases, tareas, dependencias, riesgos, entregables, documentos y roles), con
 * editar y borrar para quien dirige proyectos. La usan `/projects` y Configuración → Plantillas de proyecto.
 */
import { useState, type ReactNode } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil, Trash2 } from 'lucide-react'
import { Button, Modal, PieDeModal } from '../ui'
import { SeccionDeFicha } from '../ui/FichaLateral'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { plantillasApi } from '../../services/api/planificacion'
import type { PlantillaDeProyecto } from '../../services/api/tipos-proyectos'
import { extractErr } from '../../utils/helpers'
import FormularioDePlantilla from './FormularioDePlantilla'
import './plantillas.css'

function Lista({ titulo, filas }: { titulo: string; filas: Array<{ id: string; texto: ReactNode; detalle?: string | null }> }) {
  if (!filas.length) return null
  return (
    <SeccionDeFicha titulo={titulo}>
      <ul className="ptpl-detalle__tareas">
        {filas.map(f => <li key={f.id}>{f.texto}{f.detalle && <p className="u-text3-sm ds-ficha__texto">{f.detalle}</p>}</li>)}
      </ul>
    </SeccionDeFicha>
  )
}

export default function FichaDePlantilla({ plantilla: p, onClose, onUsar }: { plantilla: PlantillaDeProyecto; onClose: () => void; onUsar: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const puedeEditar = puede('proyectos.dirigir')
  const [editando, setEditando] = useState(false)
  const borrar = useMutation({
    mutationFn: () => plantillasApi.borrar(p.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['project-templates'] }); toast.success(t('plantillas_ui.borrada')); onClose() },
    onError: e => toast.error(extractErr(e, t('plantillas_ui.error_guardar'))),
  })
  const pedirBorrar = async () => { if (await confirmar({ message: t('plantillas_ui.confirmar_borrar', { nombre: p.name }), danger: true })) borrar.mutate() }
  if (editando) return <FormularioDePlantilla plantilla={p} onClose={onClose} />
  const tareas = new Map(p.phases.flatMap(f => f.tasks).map(k => [k.id, k.title]))
  const con = (...partes: Array<string | false | null | undefined>) => partes.filter(Boolean).join(' · ')
  return (
    <Modal open onClose={onClose} size="lg" title={p.name} subtitle={con(!!p.estimated_weeks && `${p.estimated_weeks} ${t('project_templates.weeks_abbr')}`, !!p.estimated_hours && `${p.estimated_hours} h`) || undefined}>
      <div className="u-stack-16">
        {p.description && <p className="ds-ficha__texto">{p.description}</p>}
        {p.phases.map((f, i) => (
          <SeccionDeFicha key={f.id} titulo={con(`${i + 1}. ${f.name}`, f.estimated_weeks != null && `${f.estimated_weeks} ${t('project_templates.weeks_abbr')}`)}>
            {f.description && <p className="ds-ficha__texto">{f.description}</p>}
            <ul className="ptpl-detalle__tareas">
              {f.tasks.map(k => (
                <li key={k.id}>{k.title}<span className="u-text3"> {con(k.estimated_hours != null && `${k.estimated_hours} h`, k.skill_required, k.role_name)}</span>
                  {k.description && <p className="u-text3-sm ds-ficha__texto">{k.description}</p>}</li>
              ))}
            </ul>
          </SeccionDeFicha>
        ))}
        <Lista titulo={t('plantillas_ui.dependencias')} filas={(p.dependencies ?? []).map(d => ({ id: d.id, texto: `${tareas.get(d.predecessor_id) ?? '—'} → ${tareas.get(d.successor_id) ?? '—'}` }))} />
        <Lista titulo={t('plantillas_ui.riesgos_n', { n: p.risk_count })} filas={(p.risks ?? []).map(r => ({
          id: r.id, texto: con(r.title, t(`plantillas_ui.prob_${r.probability}`), t(`plantillas_ui.imp_${r.impact}`)), detalle: r.mitigation_plan }))} />
        <Lista titulo={t('plantillas_ui.entregables_n', { n: p.deliverable_count })} filas={(p.deliverables ?? []).map(d => ({
          id: d.id, texto: con(d.name, d.format, d.week_offset != null && `${t('plantillas_ui.semana')} ${d.week_offset}`, d.billing_pct != null && `${d.billing_pct} %`), detalle: d.acceptance_criteria }))} />
        <Lista titulo={t('plantillas_ui.documentos')} filas={(p.documents ?? []).map(d => ({ id: d.id, texto: d.name, detalle: d.description }))} />
        <Lista titulo={t('plantillas_ui.roles')} filas={(p.roles ?? []).map(r => ({ id: r.id, texto: con(r.role_name, r.skill_required, r.estimated_hours != null && `${r.estimated_hours} h`), detalle: r.notes }))} />
        <PieDeModal>
          {puedeEditar && <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={pedirBorrar}>{t('common.delete')}</Button>}
          {puedeEditar && <Button variant="secondary" icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
          {puede('proyectos.responsables') && <Button onClick={() => { onClose(); onUsar() }}>{t('project_templates.create_from_template')}</Button>}
        </PieDeModal>
      </div>
    </Modal>
  )
}
