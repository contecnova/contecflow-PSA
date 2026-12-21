/**
 * Pestaña «Asignaciones» de `/fde` (PENDIENTE 75, docs/FDE.md §1.1), solo con `fde.gestionar`: qué FDE lleva cada
 * cuenta (papel líder, FDE o apoyo, con fechas). Dar y terminar una asignación queda en la cadena de auditoría.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, UserCheck } from 'lucide-react'
import { BarraDeFiltros, Button, CampoFecha, Checkbox, ClientSelect, Modal, PieDeModal, Select, SelectorDeContexto, StatusBadge, Tabla, UserSelect } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_FDE, PAPELES, fdeApi } from '../../services/api/fde'
import type { Asignacion, Papel } from '../../services/api/fde'
import { EstadoFde, useAvisoDeError, useOpcionesFde } from './comun'

function NuevaAsignacion({ onClose }: { onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [f, setF] = useState<{ user_id: string; client_id: string; papel: Papel; desde: string; hasta: string }>({ user_id: '', client_id: '', papel: 'fde', desde: '', hasta: '' })
  const crear = useMutation({
    mutationFn: () => fdeApi.asignar({ user_id: f.user_id, client_id: f.client_id, papel: f.papel, desde: f.desde || null, hasta: f.hasta || null }),
    onSuccess: () => { toast.success(t('fde.asignacion_creada')); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('fde.nueva_asignacion')} subtitle={t('fde.nueva_asignacion_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <UserSelect label={t('fde.persona')} required value={f.user_id} onChange={id => setF(x => ({ ...x, user_id: id }))} />
          <ClientSelect label={t('fde.cuenta')} required value={f.client_id} onChange={id => setF(x => ({ ...x, client_id: id }))} />
          <Select label={t('fde.papel')} placeholder={false} value={f.papel} options={op('papel', PAPELES)} onChange={ev => setF(x => ({ ...x, papel: ev.target.value as Papel }))} />
          <CampoFecha label={t('fde.desde')} value={f.desde} onChange={v => setF(x => ({ ...x, desde: v }))} />
          <CampoFecha label={t('fde.hasta')} value={f.hasta} min={f.desde || undefined} onChange={v => setF(x => ({ ...x, hasta: v }))} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={crear.isPending} disabled={!f.user_id || !f.client_id} onClick={() => crear.mutate()}>{t('fde.asignar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Terminar({ asignacion, onClose }: { asignacion: Asignacion; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [hasta, setHasta] = useState('')
  const terminar = useMutation({
    mutationFn: () => fdeApi.terminar(asignacion.id, hasta || null),
    onSuccess: () => { toast.success(t('fde.asignacion_terminada')); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="sm" title={t('fde.terminar_asignacion')} subtitle={`${asignacion.usuario ?? ''} · ${asignacion.cliente ?? ''}`}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <CampoFecha label={t('fde.hasta')} value={hasta} min={asignacion.desde} onChange={setHasta} />
        </div>
        <p className="u-hint">{t('fde.terminar_ayuda')}</p>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button variant="danger" loading={terminar.isPending} onClick={() => terminar.mutate()}>{t('fde.terminar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function AsignacionesFde() {
  const t = useAppT()
  const [cliente, setCliente] = useState('')
  const [vigentes, setVigentes] = useState(true)
  const [nueva, setNueva] = useState(false)
  const [terminar, setTerminar] = useState<Asignacion | null>(null)
  const { data = [], isLoading } = useQuery({
    queryKey: [...CLAVES_FDE.asignaciones, cliente, vigentes],
    queryFn: () => fdeApi.asignaciones({ client_id: cliente || undefined, vigentes }),
  })
  return (
    <div className="u-stack-16">
      <SelectorDeContexto>
        <ClientSelect label={t('fde.cuenta')} value={cliente} placeholder={t('fde.todas_las_cuentas')} onChange={id => setCliente(id)} />
      </SelectorDeContexto>
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNueva(true)}>{t('fde.nueva_asignacion')}</Button>}>
        <Checkbox label={t('fde.solo_vigentes')} checked={vigentes} onChange={setVigentes} />
      </BarraDeFiltros>
      <Tabla<Asignacion> etiqueta={t('fde.asignaciones')} filas={data} claveDeFila={a => a.id} cargando={isLoading} ordenable
        vacio={{ icono: <UserCheck />, titulo: t('fde.sin_asignaciones') }}
        columnas={[
          { key: 'usuario', label: t('fde.persona'), cabeceraDeFila: true, render: (_, a) => a.usuario ?? '—' },
          { key: 'cliente', label: t('fde.cuenta'), render: (_, a) => a.cliente ?? '—' },
          { key: 'papel', label: t('fde.papel'), render: (_, a) => <EstadoFde catalogo="papel" valor={a.papel} /> },
          { key: 'desde', label: t('fde.desde'), render: (_, a) => fmtDate(a.desde) },
          { key: 'hasta', label: t('fde.hasta'), render: (_, a) => fmtDate(a.hasta) },
          { key: 'vigente', label: t('fde.vigente'), render: (_, a) => <StatusBadge kind={a.vigente ? 'success' : 'neutral'} caps={false}>{a.vigente ? t('common.yes') : t('common.no')}</StatusBadge> },
          { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('fde.acciones')}</span>, render: (_, a) => (a.vigente
            ? <Button size="sm" variant="secondary" onClick={() => setTerminar(a)}>{t('fde.terminar')}</Button> : null) },
        ]} />
      {nueva && <NuevaAsignacion onClose={() => setNueva(false)} />}
      {terminar && <Terminar asignacion={terminar} onClose={() => setTerminar(null)} />}
    </div>
  )
}
