/**
 * Evidencia de un control (PENDIENTE 88): documento, enlace, huella entera y validez. Las registradas a mano se corrigen
 * (título, enlace y fechas); las del sistema, las de tareas y las del GRC son medidas y no se tocan.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { Button, DateInput, Input, Modal, PieDeModal } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Evidencia } from '../../services/api/certificaciones'
import { Estado } from './comun'

function EditarEvidencia({ evidencia: e, onHecho, onCancelar }: { evidencia: Evidencia; onHecho: () => void; onCancelar: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [d, setD] = useState({ titulo: e.titulo, uri: e.uri ?? '', valida_desde: e.valida_desde ?? '', caduca_el: e.caduca_el ?? '' })
  const set = (k: keyof typeof d, v: string) => setD(x => ({ ...x, [k]: v }))
  const guardar = useMutation({
    mutationFn: () => certApi.editarEvidencia(e.id, { titulo: d.titulo.trim(), uri: d.uri || null, valida_desde: d.valida_desde || null,
      // Sin tocarla, la caducidad sigue saliendo de la regla de la empresa.
      ...(d.caduca_el !== (e.caduca_el ?? '') ? { caduca_el: d.caduca_el || null } : {}) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.guardado')); onHecho() },
    onError: err => toast.error(extractErr(err)),
  })
  return (
    <div className="u-stack-12">
      <Input label={t('cert.titulo')} value={d.titulo} maxLength={300} required onChange={x => set('titulo', x.target.value)} />
      <Input label={t('cert.enlace')} value={d.uri} maxLength={1000} onChange={x => set('uri', x.target.value)} />
      <div className="ui-rejilla-campos">
        <DateInput label={t('cert.valida_desde')} value={d.valida_desde} onChange={x => set('valida_desde', x.target.value)} />
        <DateInput label={t('cert.caduca')} value={d.caduca_el} onChange={x => set('caduca_el', x.target.value)} />
      </div>
      <PieDeModal>
        <Button disabled={!d.titulo.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('cert.guardar')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('cert.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

export default function FichaDeEvidencia({ evidencia: e, onClose }: { evidencia: Evidencia; onClose: () => void }) {
  const t = useAppT()
  const { puede } = useAuth()
  const [editando, setEditando] = useState(false)
  const manual = e.origen === 'manual'
  return (
    <Modal open title={e.titulo} subtitle={`${e.control ?? ''} · ${e.control_titulo ?? ''}`} onClose={onClose} size="lg">
      {editando
        ? <EditarEvidencia evidencia={e} onHecho={onClose} onCancelar={() => setEditando(false)} />
        : (
          <div className="u-stack-16">
            <DatosDeFicha datos={[
              { clave: 'estado', etiqueta: t('cert.estado'), valor: <Estado valor={e.estado} /> },
              { clave: 'tipo', etiqueta: t('cert.tipo'), valor: t(`cert.tipo_evidencia_${e.tipo}`) },
              { clave: 'origen', etiqueta: t('cert.origen'), valor: t(`cert.origen_${e.origen}`) },
              { clave: 'desde', etiqueta: t('cert.valida_desde'), valor: fmtDate(e.valida_desde) },
              { clave: 'caduca', etiqueta: t('cert.caduca'), valor: fmtDate(e.caduca_el) },
              ...(e.document_id ? [{ clave: 'documento', etiqueta: t('cert.documento_id'),
                valor: <EnlaceAFicha tipo="documento" id={e.document_id} nombre={e.documento} /> }] : []),
              ...(e.tarea ? [{ clave: 'tarea', etiqueta: t('cert.tarea'), valor: <EnlaceAFicha tipo="tarea" id={e.tarea.id} nombre={e.tarea.code} /> }] : []),
              ...(e.uri ? [{ clave: 'uri', etiqueta: t('cert.enlace'), valor: /^https?:\/\//i.test(e.uri)
                ? <a href={e.uri} target="_blank" rel="noopener noreferrer">{e.uri}</a> : e.uri }] : []),
              ...(e.sha256 ? [{ clave: 'sha', etiqueta: t('cert.huella_sha256'), valor: <code>{e.sha256}</code> }] : []),
            ]} />
            {e.contenido != null && (
              <SeccionDeFicha titulo={t('cert.medicion')}><pre className="cert-json">{JSON.stringify(e.contenido, null, 2)}</pre></SeccionDeFicha>)}
            {!manual && <p className="cert-apagado">{t('cert.evidencia_no_editable')}</p>}
            <PieDeModal>
              {manual && puede('certificaciones.gestionar') && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
              <Button variant="secondary" onClick={onClose}>{t('cert.cerrar')}</Button>
            </PieDeModal>
          </div>)}
    </Modal>
  )
}
