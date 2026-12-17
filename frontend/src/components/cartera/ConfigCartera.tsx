/**
 * Sección «Entrada a la cartera» de Configuración (`/settings/cartera`, 19-11-2026).
 *
 * Antes era la pestaña «Configuración» de /portfolio/intake. Criterios de
 * puntuación (peso, inverso, activo) y fases stage-gate (orden, puntuación
 * mínima, flujo de aprobación, activa).
 *
 * Escrituras: POST/PATCH /portfolio-intake/criteria y /gates, `require_admin_or_pm`;
 * la sección pide `cartera.gestionar` (admin, pm). Cada guardado queda en la
 * auditoría (`portfolio_criterion` / `portfolio_gate`, cartera_service).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus } from 'lucide-react'
import { Button, Checkbox, IconButton, Select, TablaSimple, Input, Modal, PieDeModal, Textarea } from '../ui'
import { approvalsApi, carteraApi, type Criterio, type Fase } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import '../planificador/planificador.css'
import '../../pages/CarteraIntakePage.css'

/** Nombre, descripción y orden de un criterio o una fase: lo que no se toca desde la propia tabla. */
function EditarFila({ fila, titulo, guardando, onGuardar, onClose }: {
  fila: Criterio | Fase; titulo: string; guardando: boolean; onGuardar: (b: { name: string; description: string | null; sort_order: number }) => void; onClose: () => void
}) {
  const t = useAppT()
  const [d, setD] = useState({ name: fila.name, description: fila.description ?? '', sort_order: fila.sort_order })
  return (
    <Modal open title={titulo} subtitle={fila.name} onClose={onClose} size="sm">
      <div className="u-stack-14">
        <Input label={t('cartera.col_nombre')} value={d.name} maxLength={120} onChange={e => setD({ ...d, name: e.target.value })} />
        <Textarea label={t('cartera.campo_descripcion')} value={d.description} maxLength={2000} rows={3} onChange={e => setD({ ...d, description: e.target.value })} />
        <Input label={t('cartera.col_orden')} type="number" min={0} value={d.sort_order} onChange={e => setD({ ...d, sort_order: Number(e.target.value) })} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardando} disabled={!d.name.trim()} onClick={() => onGuardar({ name: d.name.trim(), description: d.description.trim() || null, sort_order: d.sort_order })}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function ConfigCartera() {
  const t = useAppT()
  const toast = useToast()
  const { pedirTexto } = useConfirm()
  const qc = useQueryClient()
  const { data: criterios = [] } = useQuery({ queryKey: ['cartera-criterios'], queryFn: carteraApi.criterios })
  const { data: fases = [] } = useQuery({ queryKey: ['cartera-fases'], queryFn: carteraApi.fases })
  const { data: flujos = [] } = useQuery({
    queryKey: ['approval-workflows', 'portfolio_gate'],
    queryFn: () => approvalsApi.listWorkflows({ entity_type: 'portfolio_gate' }).then(r => r.data),
  })
  const onError = (e: unknown) => toast.error(extractErr(e, t('cartera.error')))
  const guardarCriterio = useMutation({
    mutationFn: ({ id, b }: { id?: string; b: Partial<Criterio> }) => id ? carteraApi.editarCriterio(id, b) : carteraApi.crearCriterio(b),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['cartera-criterios'] }), onError,
  })
  const guardarFase = useMutation({
    mutationFn: ({ id, b }: { id?: string; b: Partial<Fase> }) => id ? carteraApi.editarFase(id, b) : carteraApi.crearFase(b),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['cartera-fases'] }), onError,
  })
  const [criterio, setCriterio] = useState<Criterio | null>(null)
  const [fase, setFase] = useState<Fase | null>(null)
  const nuevo = async (clave: string) => (await pedirTexto({ message: t(clave), required: true }))?.trim()
  return (
    <div className="u-stack-16">
      <div className="ds-card plan-stack">
        <div className="plan-row plan-row--between">
          <h3 className="plan-card__titulo">{t('cartera.criterios')}</h3>
          <Button size="sm" icon={<Plus />} onClick={async () => { const n = await nuevo('cartera.nombre_criterio'); if (n) guardarCriterio.mutate({ b: { name: n, weight: 1 } }) }}>{t('cartera.anadir_criterio')}</Button>
        </div>
        <TablaSimple claseTabla="plan-tabla">
          <thead><tr><th>{t('cartera.col_nombre')}</th><th className="plan-num">{t('cartera.col_peso')}</th><th>{t('cartera.inverso')}</th><th>{t('cartera.activo')}</th><th><span className="u-sr-only">{t('common.col_acciones')}</span></th></tr></thead>
          <tbody>
            {criterios.map(c => (
              <tr key={c.id}>
                <td>{c.name}{c.description && <div className="plan-muted">{c.description}</div>}</td>
                <td className="plan-num"><Input type="number" min={0} step={0.5} aria-label={t('cartera.col_peso')} defaultValue={c.weight} onBlur={e => Number(e.target.value) !== c.weight && guardarCriterio.mutate({ id: c.id, b: { weight: Number(e.target.value) } })} inputClassName="cit-num" /></td>
                <td><Checkbox aria-label={t('cartera.inverso')} checked={c.inverse} onChange={(_, e) => guardarCriterio.mutate({ id: c.id, b: { inverse: e.target.checked } })} /></td>
                <td><Checkbox aria-label={t('cartera.activo')} checked={c.is_active} onChange={(_, e) => guardarCriterio.mutate({ id: c.id, b: { is_active: e.target.checked } })} /></td>
                <td><IconButton variante="caja" ariaLabel={t('settings_sections.editar_x', { nombre: c.name })} onClick={() => setCriterio(c)}><Pencil /></IconButton></td>
              </tr>
            ))}
          </tbody>
        </TablaSimple>
      </div>
      <div className="ds-card plan-stack">
        <div className="plan-row plan-row--between">
          <h3 className="plan-card__titulo">{t('cartera.fases')}</h3>
          <Button size="sm" icon={<Plus />} onClick={async () => { const n = await nuevo('cartera.nombre_fase'); if (n) guardarFase.mutate({ b: { name: n, sort_order: fases.length + 1 } }) }}>{t('cartera.anadir_fase')}</Button>
        </div>
        <p className="plan-muted">{t('cartera.fases_ayuda')}</p>
        <TablaSimple claseTabla="plan-tabla">
          <thead><tr><th>{t('cartera.col_orden')}</th><th>{t('cartera.col_nombre')}</th><th className="plan-num">{t('cartera.col_minimo')}</th><th>{t('cartera.col_flujo')}</th><th>{t('cartera.activo')}</th><th><span className="u-sr-only">{t('common.col_acciones')}</span></th></tr></thead>
          <tbody>
            {fases.map(g => (
              <tr key={g.id}>
                <td className="plan-num">{g.sort_order}</td>
                <td>{g.name}{g.description && <div className="plan-muted">{g.description}</div>}</td>
                <td className="plan-num"><Input type="number" min={0} max={100} aria-label={t('cartera.col_minimo')} defaultValue={g.min_score ?? ''} onBlur={e => guardarFase.mutate({ id: g.id, b: { min_score: e.target.value === '' ? null : Number(e.target.value) } })} inputClassName="cit-num" /></td>
                <td>
                  <Select suelto placeholder={false} className="ds-input cit-flujo" aria-label={t('cartera.col_flujo')} value={g.workflow_id ?? ''}
                    onChange={e => guardarFase.mutate({ id: g.id, b: { workflow_id: e.target.value || null } })}>
                    <option value="">{t('cartera.flujo_por_defecto')}</option>
                    {flujos.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
                  </Select>
                </td>
                <td><Checkbox aria-label={t('cartera.activo')} checked={g.is_active} onChange={(_, e) => guardarFase.mutate({ id: g.id, b: { is_active: e.target.checked } })} /></td>
                <td><IconButton variante="caja" ariaLabel={t('settings_sections.editar_x', { nombre: g.name })} onClick={() => setFase(g)}><Pencil /></IconButton></td>
              </tr>
            ))}
          </tbody>
        </TablaSimple>
      </div>
      {criterio && <EditarFila fila={criterio} titulo={t('cartera.editar_criterio')} guardando={guardarCriterio.isPending} onClose={() => setCriterio(null)}
        onGuardar={b => guardarCriterio.mutate({ id: criterio.id, b }, { onSuccess: () => setCriterio(null) })} />}
      {fase && <EditarFila fila={fase} titulo={t('cartera.editar_fase')} guardando={guardarFase.isPending} onClose={() => setFase(null)}
        onGuardar={b => guardarFase.mutate({ id: fase.id, b }, { onSuccess: () => setFase(null) })} />}
    </div>
  )
}
