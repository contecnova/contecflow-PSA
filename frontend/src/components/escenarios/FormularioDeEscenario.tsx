/** Alta y edición de un escenario con el mismo formulario (PENDIENTE 88): proyectos que se añaden, cambian y quitan. */
import { useId, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, DateInput, IconButton, Input, Modal, PieDeModal } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { scenariosApi } from '../../services/api'
import type { EscenarioDetalle } from '../../services/api/tipos-finanzas'

interface ProyectoDelFormulario {
  id?: string
  name: string
  start_date: string
  end_date: string
  total_hours: number
}
const VACIO: ProyectoDelFormulario = { name: '', start_date: '', end_date: '', total_hours: 0 }

export default function FormularioDeEscenario({ escenario, onHecho, onClose }: {
  escenario?: EscenarioDetalle; onHecho: (id: string) => void; onClose: () => void
}) {
  const t = useAppT()
  const id = useId()
  const qc = useQueryClient()
  const toast = useToast()
  const [f, setF] = useState({ name: escenario?.name ?? '', description: escenario?.description ?? '', horizon_weeks: escenario?.horizon_weeks ?? 12 })
  const [proyectos, setProyectos] = useState<ProyectoDelFormulario[]>((escenario?.projects ?? []).map(p => ({
    id: p.id, name: p.name, start_date: p.start_date ?? '', end_date: p.end_date ?? '', total_hours: p.total_hours })))
  const cambiar = (i: number, c: Partial<ProyectoDelFormulario>) => setProyectos(ps => ps.map((p, j) => (j === i ? { ...p, ...c } : p)))
  const guardar = useMutation({
    mutationFn: async () => {
      const datos = { ...f, name: f.name.trim(), projects: proyectos.map(p => ({ ...p, name: p.name.trim(), start_date: p.start_date || null, end_date: p.end_date || null })) }
      return (escenario ? await scenariosApi.update(escenario.id, datos) : await scenariosApi.create(datos)).data.id
    },
    onSuccess: guardado => {
      qc.invalidateQueries({ queryKey: ['scenarios'] })
      qc.invalidateQueries({ queryKey: ['scenario-detail'] })
      onHecho(guardado)
    },
    onError: e => toast.error(extractErr(e)),
  })
  const fechasMal = (p: ProyectoDelFormulario) => !!p.start_date && !!p.end_date && p.end_date < p.start_date
  const valido = f.name.trim() && f.horizon_weeks >= 1 && f.horizon_weeks <= 104 && proyectos.every(p => p.name.trim() && p.total_hours >= 0 && !fechasMal(p))
  return (
    <Modal open title={t(escenario ? 'scenarios.editar_escenario' : 'scenarios.nuevo_escenario_2')} onClose={onClose}>
      <div className="u-stack-14">
        <Input label={t('common.name')} value={f.name} maxLength={255} onChange={e => setF({ ...f, name: e.target.value })} />
        <Input label={t('scenarios.descripcion')} value={f.description} onChange={e => setF({ ...f, description: e.target.value })} />
        <Input label={t('scenarios.horizonte_de_simulacion_semanas')} type="number" min={1} max={104} value={f.horizon_weeks}
          onChange={e => setF({ ...f, horizon_weeks: +e.target.value })} />
        <div className="scn-form-block">
          <div className="scn-form-title">{t('scenarios.anadir_proyectos_hipoteticos')}</div>
          {proyectos.map((p, i) => (
            <fieldset key={p.id ?? `nuevo-${i}`} className="ds-grupo-opciones" aria-label={p.name || t('scenarios.nombre_del_proyecto')}>
              <div className="ui-rejilla-campos">
                <Input label={t('scenarios.nombre_del_proyecto')} value={p.name} maxLength={255} onChange={e => cambiar(i, { name: e.target.value })} />
                <Input label={t('scenarios.total_horas')} type="number" min={0} value={p.total_hours || ''} onChange={e => cambiar(i, { total_hours: +e.target.value })} />
                <DateInput label={t('scenarios.inicio')} id={`${id}-d-${i}`} value={p.start_date} onChange={e => cambiar(i, { start_date: e.target.value })} />
                <DateInput label={t('scenarios.fin')} id={`${id}-h-${i}`} value={p.end_date} onChange={e => cambiar(i, { end_date: e.target.value })}
                  error={fechasMal(p) ? t('tarifas_ui.fin_posterior') : undefined} />
              </div>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('scenarios.quitar_proyecto', { nombre: p.name })}
                onClick={() => setProyectos(ps => ps.filter((_, j) => j !== i))}><Trash2 /></IconButton>
            </fieldset>
          ))}
          <Button variant="secondary" icon={<Plus />} onClick={() => setProyectos(ps => [...ps, VACIO])}>{t('scenarios.anadir_proyecto')}</Button>
        </div>
        {escenario?.results && <p className="u-text2-sm">{t('scenarios.editar_recalcula')}</p>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} disabled={!valido} loading={guardar.isPending}>{t(escenario ? 'common.save' : 'scenarios.crear_escenario')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
