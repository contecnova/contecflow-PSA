/**
 * Del campo al producto: la petición entera (su descripción no cabe en la tabla) y la edición de una necesidad.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Input, Modal, PieDeModal, Select, Textarea } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_FDE, URGENCIAS, fdeApi } from '../../services/api/fde'
import type { Necesidad, Peticion, Urgencia } from '../../services/api/fde'
import { EstadoFde, useAvisoDeError, useOpcionesFde } from './comun'

export interface DatosDeNecesidad { titulo: string; descripcion: string; urgencia: Urgencia }

/** Los campos de una necesidad, los mismos al crearla y al editarla. */
export function CamposDeNecesidad({ valor, onChange }: { valor: DatosDeNecesidad; onChange: (v: DatosDeNecesidad) => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  return (
    <>
      <Input className="ui-rejilla-campos__ancho" label={t('fde.titulo')} required maxLength={255} value={valor.titulo} onChange={ev => onChange({ ...valor, titulo: ev.target.value })} />
      <Textarea className="ui-rejilla-campos__ancho" label={t('fde.descripcion')} rows={3} maxLength={10000} value={valor.descripcion} onChange={ev => onChange({ ...valor, descripcion: ev.target.value })} />
      <Select label={t('fde.urgencia')} placeholder={false} value={valor.urgencia} options={op('urgencia', URGENCIAS)} onChange={ev => onChange({ ...valor, urgencia: ev.target.value as Urgencia })} />
    </>
  )
}

export function EditarNecesidad({ necesidad, onClose }: { necesidad: Necesidad; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [n, setN] = useState<DatosDeNecesidad>({ titulo: necesidad.titulo, descripcion: necesidad.descripcion ?? '', urgencia: necesidad.urgencia })
  const guardar = useMutation({
    mutationFn: () => fdeApi.cambiarNecesidad(necesidad.codigo, { titulo: n.titulo.trim(), descripcion: n.descripcion.trim() || null, urgencia: n.urgencia }),
    onSuccess: r => { toast.success(t('fde.necesidad_guardada', { codigo: r.codigo })); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={`${necesidad.codigo} · ${necesidad.titulo}`} subtitle={t('fde.editar_necesidad')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos"><CamposDeNecesidad valor={n} onChange={setN} /></div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!n.titulo.trim()} onClick={() => guardar.mutate()}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function FichaDePeticion({ peticion: p, onClose }: { peticion: Peticion; onClose: () => void }) {
  const t = useAppT()
  return (
    <Modal open onClose={onClose} size="md" title={`${p.codigo} · ${p.titulo}`}>
      <div className="u-stack-16">
        <DatosDeFicha datos={[
          { clave: 'cliente', etiqueta: t('fde.cuenta'), valor: <EnlaceAFicha tipo="cliente" id={p.client_id} nombre={p.cliente} /> },
          { clave: 'proyecto', etiqueta: t('fde.proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={p.project_id} codigo={p.proyecto} nombre={p.proyecto_nombre} /> },
          { clave: 'estado', etiqueta: t('fde.estado'), valor: <EstadoFde catalogo="estado_peticion" valor={p.estado} /> },
          { clave: 'prioridad', etiqueta: t('fde.prioridad'), valor: <EstadoFde catalogo="prioridad" valor={p.prioridad} /> },
          { clave: 'origen', etiqueta: t('fde.origen'), valor: p.origen ? t(`fde.origen_${p.origen}`) : '—' },
          { clave: 'creada', etiqueta: t('fde.creada'), valor: fmtDate(p.creada) },
          ...(p.area ? [{ clave: 'area', etiqueta: t('fde.area'), valor: p.area }] : []),
        ]} />
        <SeccionDeFicha titulo={t('fde.descripcion')}><p className="ds-ficha__texto">{p.descripcion || '—'}</p></SeccionDeFicha>
        {p.justificacion && <SeccionDeFicha titulo={t('fde.justificacion')}><p className="ds-ficha__texto">{p.justificacion}</p></SeccionDeFicha>}
      </div>
    </Modal>
  )
}
