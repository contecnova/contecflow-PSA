/** Alta de un presupuesto y edición de su cabecera (borrador o rechazado). Las partidas se editan en la ficha. */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { presupuestosApi } from '../../services/api'
import type { AmbitoDePresupuesto, FichaPresupuesto } from '../../services/api'
import { settingsApi } from '../../services/api/settings'
import { Aviso, Button, Input, Modal, PieDeModal, Radio, Select, Textarea, UserSelect } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useAuth } from '../../context/AuthContext'
import { useListaDeProyectos } from '../../hooks/useListas'
import { useOrgSettings } from '../../hooks/useOrgSettings'
import { extractErr, fmtDate } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

export const AMBITOS: AmbitoDePresupuesto[] = ['proyecto', 'proyecto_previsto', 'departamento', 'area']

export default function FormularioDePresupuesto({ inicial, onClose, onGuardado }: {
  inicial?: FichaPresupuesto; onClose: () => void; onGuardado: (d: FichaPresupuesto) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const { user } = useAuth() as { user?: { department?: string } }
  const { currency, currencies } = useOrgSettings()
  const anio = new Date().getFullYear()
  const [f, setF] = useState({ name: inicial?.name ?? '', ambito: inicial?.ambito ?? 'proyecto', project_id: inicial?.project_id ?? '',
    department: inicial?.department ?? (inicial ? '' : user?.department || ''), area_id: inicial?.area_id ?? '', tipo_proyecto: inicial?.tipo_proyecto ?? '',
    desde: inicial?.periodo_desde.slice(0, 7) ?? `${anio}-01`, hasta: inicial?.periodo_hasta.slice(0, 7) ?? `${anio}-12`, currency: inicial?.currency ?? '',
    techo: String(inicial?.techo ?? ''), campana_id: inicial?.campana_id ?? '', responsable_id: inicial?.responsable_id ?? '',
    inflacion: String(inicial?.supuestos.inflacion_pct ?? ''), notes: inicial?.notes ?? '',
    origen: 'vacio', plantilla_id: '', copiar_de: '', base: 'plan', ajuste_pct: '' })
  const [guardando, setGuardando] = useState(false)
  const proyectos = useListaDeProyectos() // 23-11-2026 (04 A8): lista compartida
  const depts = useQuery({ queryKey: ['departments-select'], queryFn: () => settingsApi.getDepartments().then(r => r.data) })
  const areas = useQuery({ queryKey: ['areas'], queryFn: () => presupuestosApi.areas() })
  const campanas = useQuery({ queryKey: ['presupuestos', 'campanas'], queryFn: () => presupuestosApi.campanas() })
  const plantillas = useQuery({ queryKey: ['presupuestos', 'plantillas'], queryFn: () => presupuestosApi.plantillas() })
  const existentes = useQuery({ queryKey: ['presupuestos', 'nombres'], queryFn: () => presupuestosApi.nombres() })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(v => ({ ...v, [k]: e.target.value }))
  // La campaña del presupuesto puede estar ya cerrada: se sigue viendo.
  const campanasElegibles = (campanas.data ?? []).filter(c => c.abierta || c.id === inicial?.campana_id)
  const conTecho = f.ambito === 'area' || f.ambito === 'departamento'
  /** Al editar se manda todo, también lo que se vacía: cambiar de ámbito no deja restos del anterior. */
  const guardarCambios = async (p: FichaPresupuesto) => {
    setGuardando(true)
    try {
      const deProyecto = f.ambito === 'proyecto' || f.ambito === 'proyecto_previsto'
      onGuardado(await presupuestosApi.editar(p.id, {
        name: f.name, ambito: f.ambito, currency: f.currency, periodo_desde: `${f.desde}-01`, periodo_hasta: `${f.hasta}-01`,
        project_id: deProyecto ? f.project_id || null : null, department: f.ambito === 'departamento' ? f.department : null,
        area_id: f.ambito === 'area' ? f.area_id : null, tipo_proyecto: f.ambito === 'proyecto_previsto' ? f.tipo_proyecto || null : null,
        techo: conTecho && f.techo !== '' ? Number(f.techo) : null, campana_id: f.campana_id || null,
        responsable_id: f.responsable_id || null, notes: f.notes || null,
        supuestos: { ...p.supuestos, inflacion_pct: Number(f.inflacion) || 0 },
      }))
    } catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) } finally { setGuardando(false) }
  }
  const crear = async () => {
    setGuardando(true)
    try {
      const d = await presupuestosApi.crear({
        name: f.name, ambito: f.ambito, currency: f.currency || currency,
        periodo_desde: `${f.desde}-01`, periodo_hasta: `${f.hasta}-01`,
        ...(f.ambito === 'proyecto' ? { project_id: f.project_id } : {}),
        ...(f.ambito === 'departamento' ? { department: f.department } : {}),
        ...(f.ambito === 'area' ? { area_id: f.area_id } : {}),
        ...(f.ambito === 'proyecto_previsto' ? { tipo_proyecto: f.tipo_proyecto || undefined } : {}),
        ...(conTecho && f.techo !== '' ? { techo: Number(f.techo) } : {}),
        ...(f.campana_id ? { campana_id: f.campana_id } : {}),
        ...(f.responsable_id ? { responsable_id: f.responsable_id } : {}),
        ...(f.notes ? { notes: f.notes } : {}),
        ...(f.inflacion !== '' ? { supuestos: { inflacion_pct: Number(f.inflacion) } } : {}),
        ...(f.origen === 'plantilla' && f.plantilla_id ? { plantilla_id: f.plantilla_id } : {}),
        ...(f.origen === 'copia' && f.copiar_de ? { copiar_de: f.copiar_de, base: f.base, ajuste_pct: f.ajuste_pct === '' ? 0 : Number(f.ajuste_pct) } : {}),
      })
      onGuardado(d)
    } catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) } finally { setGuardando(false) }
  }
  return (
    <Modal open onClose={onClose} size="lg" title={inicial ? t('presup88.editar', { nombre: inicial.name }) : t('pres.nuevo')}>
      <div className="u-stack-12">
        <Input label={t('pres.nombre')} aria-label={t('pres.nombre')} value={f.name} onChange={set('name')} />
        <div className="ui-rejilla-campos bud-rejilla">
          <Select label={t('pres.ambito')} placeholder={false} aria-label={t('pres.ambito')} value={f.ambito} onChange={set('ambito')}>
              {AMBITOS.map(a => <option key={a} value={a}>{t(`pres.ambito_${a}`)}</option>)}
            </Select>
          {f.ambito === 'proyecto' && (
            <Select label={t('pres.proyecto')} placeholder={false} aria-label={t('pres.proyecto')} value={f.project_id} onChange={set('project_id')}>
                <option value="">{t('pres.elige_proyecto')}</option>
                {(proyectos.data ?? []).map(p => <option key={p.id} value={p.id}>{p.code ? `${p.code} — ` : ''}{p.name}</option>)}
              </Select>
          )}
          {f.ambito === 'departamento' && (
            <Select label={t('pres.departamento')} placeholder={false} aria-label={t('pres.departamento')} value={f.department} onChange={set('department')}>
                <option value="">{t('pres.elige_departamento')}</option>
                {(depts.data ?? []).map(d => <option key={d.name} value={d.name}>{d.name}</option>)}
              </Select>
          )}
          {f.ambito === 'area' && (
            <Select label={t('pres.area')} placeholder={false} aria-label={t('pres.area')} value={f.area_id} onChange={set('area_id')}>
                <option value="">{t('pres.elige_area')}</option>
                {(areas.data ?? []).map(a => <option key={a.id} value={a.id}>{a.name}{a.departamentos.length ? ` (${a.departamentos.join(', ')})` : ''}</option>)}
              </Select>
          )}
          {f.ambito === 'proyecto_previsto' && (
            <Input label={t('pres.tipo_proyecto')} aria-label={t('pres.tipo_proyecto')} value={f.tipo_proyecto} onChange={set('tipo_proyecto')} />
          )}
        </div>
        <div className="u-text3-xs">{t(`pres.ambito_${f.ambito}_ayuda`)}</div>
        {f.ambito === 'area' && (areas.data ?? []).length === 0 && <Aviso tono="aviso">{t('pres.sin_areas')}</Aviso>}
        <div className="ui-rejilla-campos bud-rejilla">
          <Input label={t('pres.desde')} type="month" value={f.desde} onChange={set('desde')} />
          <Input label={t('pres.hasta')} type="month" value={f.hasta} onChange={set('hasta')} />
          <Select label={t('pres.moneda')} placeholder={false} aria-label={t('pres.moneda')} value={f.currency || currency} onChange={set('currency')}>
              {currencies.map(c => <option key={c} value={c}>{c}</option>)}
            </Select>
          <Input label={t('pres.inflacion')} aria-label={t('pres.inflacion')} type="number" step="any" value={f.inflacion} onChange={set('inflacion')} placeholder="0" />
          {conTecho && <Input label={t('pres.techo')} aria-label={t('pres.techo')} type="number" min={0} step="any" value={f.techo} onChange={set('techo')} placeholder={t('pres.techo_ayuda')} />}
          <Select label={t('pres.campana')} placeholder={false} aria-label={t('pres.campana')} value={f.campana_id} onChange={set('campana_id')}>
              <option value="">—</option>
              {campanasElegibles.map(c => <option key={c.id} value={c.id}>{c.nombre} · {fmtDate(c.fecha_limite)}</option>)}
            </Select>
          <UserSelect label={t('pres.responsable')} value={f.responsable_id} onChange={(uid: string) => setF(v => ({ ...v, responsable_id: uid }))} placeholder={t('pres.responsable_yo')} />
        </div>
        <Textarea label={t('presup88.notas')} rows={2} value={f.notes} onChange={set('notes')} />
        {!inicial && <fieldset className="ds-grupo-opciones bud-origen">
          <legend className="bud-origen__legend">{t('pres.empezar_de')}</legend>
          <div className="bud-origen__opciones">
            {(['vacio', 'plantilla', 'copia'] as const).map(o => (
              <label key={o} className="bud-origen__opcion">
                <Radio name="origen" checked={f.origen === o} aria-label={t(`pres.empezar_${o}`)} onChange={() => setF(v => ({ ...v, origen: o }))} />{t(`pres.empezar_${o}`)}
              </label>))}
          </div>
          {f.origen === 'plantilla' && (
            <Select suelto placeholder={false} aria-label={t('pres.plantilla')} value={f.plantilla_id} onChange={set('plantilla_id')} className="bud-campo">
              <option value="">{t('pres.elige_plantilla')}</option>
              {(plantillas.data ?? []).map(pl => <option key={pl.id} value={pl.id}>{pl.nombre} · {pl.partidas.length} {t('pres.partidas')}</option>)}
            </Select>
          )}
          {f.origen === 'copia' && (
            <div className="ui-rejilla-campos bud-rejilla">
              <Select suelto placeholder={false} aria-label={t('pres.copiar_de')} value={f.copiar_de} onChange={set('copiar_de')} className="bud-campo">
                <option value="">{t('pres.elige_presupuesto')}</option>
                {(existentes.data ?? []).map(b => <option key={b.id} value={b.id}>{b.name} · {b.year} · v{b.version}</option>)}
              </Select>
              <Select suelto placeholder={false} aria-label={t('pres.base')} value={f.base} onChange={set('base')} className="bud-campo">
                <option value="plan">{t('pres.base_plan')}</option><option value="real">{t('pres.base_real')}</option>
              </Select>
              <Input aria-label={t('pres.ajuste_pct')} type="number" step="any" value={f.ajuste_pct} onChange={set('ajuste_pct')} placeholder={t('pres.ajuste_pct')} inputClassName="bud-campo" />
            </div>
          )}
        </fieldset>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pres.cancelar')}</Button>
          <Button loading={guardando} disabled={!f.name.trim() || !f.desde || !f.hasta || (f.ambito === 'area' && !f.area_id)} onClick={() => void (inicial ? guardarCambios(inicial) : crear())}>{t(inicial ? 'pres.guardar' : 'pres.crear')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
