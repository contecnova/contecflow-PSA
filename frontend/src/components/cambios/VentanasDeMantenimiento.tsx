/** Ventanas de mantenimiento: las próximas o todas; quien administra el comité las crea, corrige y borra. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Plus } from 'lucide-react'
import { cabApi } from '../../services/api'
import type { VentanaDeMantenimiento } from '../../services/api/tipos-cambios'
import { Button, EmptyState, EstadoDeError, Input, Modal, Select, Spinner, Textarea, Pulsable, useErroresDeCampo } from '../ui'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useAuth } from '../../context/AuthContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { aInputFechaHora, isoConDesfase } from '../../utils/periodo'

const ENTORNOS = ['production', 'staging', 'all']
const aCampo = (iso?: string) => (iso ? aInputFechaHora(new Date(iso)) : '')

function FormularioDeVentana({ ventana, onClose }: { ventana?: VentanaDeMantenimiento; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const [f, setF] = useState({
    name: ventana?.name ?? '', description: ventana?.description ?? '', environment: ventana?.environment ?? 'production',
    start_dt: aCampo(ventana?.start_dt), end_dt: aCampo(ventana?.end_dt),
  })
  const poner = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(a => ({ ...a, [k]: e.target.value })) }
  const alAcabar = {
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['maintenance-windows'] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  }
  const guardar = useMutation({
    mutationFn: async () => {
      const datos = { ...f, name: f.name.trim(), description: f.description.trim() || null,
        start_dt: isoConDesfase(new Date(f.start_dt)), end_dt: isoConDesfase(new Date(f.end_dt)) }
      await (ventana ? cabApi.updateWindow(ventana.id, datos) : cabApi.createWindow(datos))
    },
    ...alAcabar,
  })
  const borrar = useMutation({ mutationFn: async () => { if (ventana) await cabApi.deleteWindow(ventana.id) }, ...alAcabar })
  const alReves = !!f.start_dt && !!f.end_dt && f.end_dt <= f.start_dt
  return (
    <Modal open onClose={onClose} title={t(ventana ? 'changes.editar_ventana' : 'changes.nueva_ventana')} footer={<>
      {ventana && <Button variant="danger" loading={borrar.isPending}
        onClick={() => openConfirmGlobal({ message: t('changes.borrar_ventana_msg', { nombre: ventana.name }), danger: true, onConfirm: () => borrar.mutate() })}>{t('common.delete')}</Button>}
      <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
      <Button loading={guardar.isPending} disabled={!f.name.trim() || !f.start_dt || !f.end_dt || alReves} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
    </>}>
      <div className="ui-rejilla-campos">
        <Input className="ui-rejilla-campos__ancho" label={t('changes.ventana_nombre')} error={campos.de('name')} value={f.name} onChange={poner('name')} />
        <Input type="datetime-local" label={t('changes.ventana_inicio')} error={campos.de('start_dt')} value={f.start_dt} onChange={poner('start_dt')} />
        <Input type="datetime-local" label={t('changes.ventana_fin')} error={campos.de('end_dt') ?? (alReves ? t('changes.ventana_fin_antes') : undefined)} value={f.end_dt} onChange={poner('end_dt')} />
        <Select label={t('changes.ventana_entorno')} placeholder={false} error={campos.de('environment')} value={f.environment} onChange={poner('environment')}>
          {ENTORNOS.map(e => <option key={e} value={e}>{etiquetaCodigo(t, 'changes.env', e)}</option>)}
        </Select>
        <Textarea className="ui-rejilla-campos__ancho" rows={3} label={t('common.description')} error={campos.de('description')} value={f.description} onChange={poner('description')} />
      </div>
    </Modal>
  )
}

export default function VentanasDeMantenimiento() {
  const t = useAppT()
  const administra = useAuth().puede('cab.administrar')
  const [todas, setTodas] = useState(false)
  const [editando, setEditando] = useState<VentanaDeMantenimiento | 'nueva' | null>(null)
  const consulta = useQuery({ queryKey: ['maintenance-windows', { todas }], queryFn: () => cabApi.windows({ upcoming_only: !todas, page_size: 50 }).then(r => r.data) })
  const ventanas = consulta.data ?? []
  return (
    <div>
      <div className="ds-row-between">
        <div className="chg-section-title">{t('changes.ventanas_de_mantenimiento')}</div>
        {administra && <Button size="sm" icon={<Plus />} onClick={() => setEditando('nueva')}>{t('changes.nueva_ventana')}</Button>}
      </div>
      {consulta.isLoading && <Spinner />}
      {consulta.isError && <EstadoDeError error={consulta.error} onReintentar={() => { void consulta.refetch() }} />}
      {consulta.data && ventanas.length === 0 && <EmptyState icon={<CalendarClock />} title={t('changes.sin_ventanas_programadas')} />}
      {ventanas.map(w => (
        <div key={w.id} className="ds-card ds-card--compacto chg-card--window">
          {administra
            ? <Pulsable className="chg-window-name ficha-enlace" onClick={() => setEditando(w)}>{w.name}</Pulsable>
            : <div className="chg-window-name">{w.name}</div>}
          <div className="chg-meta">{fmtDateTime(w.start_dt)} → {fmtDateTime(w.end_dt)}</div>
          {w.environment && <div className="chg-env">{etiquetaCodigo(t, 'changes.env', w.environment)}</div>}
          {w.description && <p className="ds-ficha__texto u-text2-xs">{w.description}</p>}
        </div>
      ))}
      <Button size="sm" variant="ghost" onClick={() => setTodas(v => !v)}>{t(todas ? 'changes.solo_proximas' : 'changes.ver_pasadas')}</Button>
      {editando && <FormularioDeVentana ventana={editando === 'nueva' ? undefined : editando} onClose={() => setEditando(null)} />}
    </div>
  )
}
