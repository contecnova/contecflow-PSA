/**
 * Campañas y plantillas de presupuestos (revisión 2026-11).
 *
 * Campaña: el ejercicio que se presupuesta, con su fecha límite de envío; la
 * lista enseña cuántos presupuestos hay en cada estado y los días que quedan.
 * A los responsables de los que siguen sin enviar se les avisa cuando falta
 * `BUDGET_CAMPAIGN_REMINDER_DAYS` o menos.
 *
 * Plantilla: partidas para empezar un presupuesto. Se crea desde un presupuesto
 * («guardar como plantilla») y se usa al dar de alta otro.
 */
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { presupuestosApi } from '../../services/api'
import type { PlantillaDePresupuesto as Plantilla } from '../../services/api'
import { Button, EmptyState, Pulsable, Spinner, Select } from '../ui'
import { confirmar } from '../../context/ConfirmContext'
import FichaDePlantilla from './FichaDePlantilla'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CalendarRange, LayoutTemplate, Pencil } from 'lucide-react'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import DateInput from '../ui/DateInput'
import './CampanasYPlantillas.css'
import { Input } from '../ui'
import { Textarea } from '../ui'


export function CampanasDePresupuesto() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['presupuestos', 'campanas'], queryFn: () => presupuestosApi.campanas() })
  const anio = new Date().getFullYear() + 1
  const [f, setF] = useState({ nombre: '', year: String(anio), fecha_limite: '', instrucciones: '' })
  const [ocupado, setOcupado] = useState(false)
  const [editando, setEditando] = useState<string | null>(null)
  const vaciar = () => { setEditando(null); setF({ nombre: '', year: String(anio), fecha_limite: '', instrucciones: '' }) }
  const guardar = async (cuerpo: Record<string, unknown>, id?: string) => {
    setOcupado(true)
    try {
      await presupuestosApi.guardarCampana(cuerpo, id)
      qc.invalidateQueries({ queryKey: ['presupuestos', 'campanas'] })
      if (!id || id === editando) vaciar()
    } catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) } finally { setOcupado(false) }
  }
  return (
    <div className="campypla-envoltorio">
      <div className="campanas-yplantillas-tarjeta">
        <div className="ui-rejilla-campos">
        <Input label={t('pres.campana_nombre')} aria-label={t('pres.campana_nombre')} value={f.nombre} onChange={e => setF(v => ({ ...v, nombre: e.target.value }))} />
        <Input label={t('pres.ejercicio')} aria-label={t('pres.ejercicio')} type="number" value={f.year} onChange={e => setF(v => ({ ...v, year: e.target.value }))} />
        <DateInput label={t('pres.fecha_limite')} aria-label={t('pres.fecha_limite')} value={f.fecha_limite} onChange={e => setF(v => ({ ...v, fecha_limite: e.target.value }))} />
        <Textarea label={t('pres.instrucciones')} aria-label={t('pres.instrucciones')} rows={2} value={f.instrucciones} onChange={e => setF(v => ({ ...v, instrucciones: e.target.value }))} />
        </div>
        <div className="u-actions-8"><Button loading={ocupado} disabled={!f.nombre.trim() || !f.fecha_limite || !f.year}
          onClick={() => guardar({ nombre: f.nombre, year: Number(f.year), fecha_limite: f.fecha_limite, instrucciones: f.instrucciones || null }, editando ?? undefined)}>{t(editando ? 'pres.guardar' : 'pres.abrir_campana')}</Button>
          {editando && <Button variant="secondary" onClick={vaciar}>{t('pres.cancelar')}</Button>}</div>
      </div>
      {q.isLoading ? <Spinner /> : q.isError ? <div role="alert" className="u-danger">{extractErr(q.error, GENERIC_ERROR_FALLBACK)}</div>
        : (q.data ?? []).length === 0 ? <EmptyState icon={<CalendarRange />} title={t('pres.sin_campanas')} description={t('pres.campanas_ayuda')} />
        : (q.data ?? []).map(c => (
          <div key={c.id} className="campypla-caja">
            <div className="campypla-columna-flexible">
              <strong>{c.nombre}</strong> · {c.year}
              <div className={`campypla-plazo-campana ${c.abierta && c.dias_restantes < 0 ? 'campanas-yplantillas-plazo-vencido' : 'campanas-yplantillas-plazo-vigente'}`}>
                {t('pres.fecha_limite')}: {fmtDate(c.fecha_limite)}{c.abierta ? ` · ${c.dias_restantes >= 0 ? t('pres.quedan_dias', { n: c.dias_restantes }) : t('pres.vencida')}` : ` · ${t('pres.cerrada')}`}
              </div>
              {c.instrucciones && <div className="campypla-nota-campana u-prewrap">{c.instrucciones}</div>}
            </div>
            <div className="campypla-fila-metadatos">
              <span>{t('pres.presupuestos')}: <strong>{c.presupuestos}</strong></span>
              {Object.entries(c.por_estado).map(([e, n]) => <span key={e}>{t(`pres.estado_${e}`)}: <strong>{n}</strong></span>)}
            </div>
            <Button size="sm" variant="ghost" icon={<Pencil />} onClick={() => { setEditando(c.id); setF({ nombre: c.nombre, year: String(c.year), fecha_limite: c.fecha_limite, instrucciones: c.instrucciones ?? '' }) }}>{t('presup88.editar_campana')}</Button>
            <Button size="sm" variant="secondary" loading={ocupado} onClick={() => guardar({ abierta: !c.abierta }, c.id)}>{c.abierta ? t('pres.cerrar_campana') : t('pres.reabrir_campana')}</Button>
          </div>
        ))}
    </div>
  )
}

export function PlantillasDePresupuesto() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['presupuestos', 'plantillas'], queryFn: () => presupuestosApi.plantillas() })
  const lista = useQuery({ queryKey: ['presupuestos', 'nombres'], queryFn: () => presupuestosApi.nombres() })
  const [nombre, setNombre] = useState('')
  const [desde, setDesde] = useState('')
  const [abierta, setAbierta] = useState<Plantilla | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const crear = async () => {
    setOcupado(true)
    try {
      await presupuestosApi.guardarPlantilla({ nombre, desde_presupuesto: desde })
      qc.invalidateQueries({ queryKey: ['presupuestos', 'plantillas'] }); setNombre(''); setDesde('')
    } catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) } finally { setOcupado(false) }
  }
  const borrar = async (id: string) => {
    if (!(await confirmar({ message: t('presup88.confirmar_borrar_plantilla'), danger: true, confirmLabel: t('pres.quitar') }))) return
    try { await presupuestosApi.borrarPlantilla(id); qc.invalidateQueries({ queryKey: ['presupuestos', 'plantillas'] }) }
    catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }
  }
  return (
    <div className="campypla-envoltorio">
      <div className="campanas-yplantillas-tarjeta">
        <div className="ui-rejilla-campos">
        <Input label={t('pres.plantilla_nombre')} aria-label={t('pres.plantilla_nombre')} value={nombre} onChange={e => setNombre(e.target.value)} />
        <Select label={t('pres.desde_presupuesto')} aria-label={t('pres.desde_presupuesto')} value={desde} onChange={e => setDesde(e.target.value)} placeholder={t('pres.elige_presupuesto')}>
            {(lista.data ?? []).map(b => <option key={b.id} value={b.id}>{b.name} · {b.year} · v{b.version}</option>)}
          </Select>
        </div>
        <div className="u-actions-8"><Button loading={ocupado} disabled={!nombre.trim() || !desde} onClick={crear}>{t('pres.guardar_como_plantilla')}</Button></div>
      </div>
      {q.isLoading ? <Spinner /> : (q.data ?? []).length === 0 ? <EmptyState icon={<LayoutTemplate />} title={t('pres.sin_plantillas')} description={t('pres.plantillas_ayuda')} />
        : (q.data ?? []).map(pl => (
          <div key={pl.id} className="campypla-caja">
            <div className="campypla-columna-flexible">
              <Pulsable className="ficha-enlace" onClick={() => setAbierta(pl)}><strong>{pl.nombre}</strong></Pulsable>
              <div className="campypla-detalle-truncado">
                {pl.partidas.map(x => x.descripcion).filter(Boolean).join(' · ')}
              </div>
            </div>
            <span className="u-xs">{pl.partidas.length} {t('pres.partidas')}</span>
            <Button size="sm" variant="ghost" onClick={() => borrar(pl.id)}>{t('pres.quitar')}</Button>
          </div>
        ))}
      {abierta && <FichaDePlantilla plantilla={abierta} onClose={() => setAbierta(null)} />}
    </div>
  )
}
