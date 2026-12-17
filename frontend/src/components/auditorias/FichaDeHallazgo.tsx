/**
 * Hallazgo de una auditoría (PENDIENTE 88): alta, lectura completa y corrección con el mismo formulario. Sirve a
 * Auditorías y a Certificaciones (misma ruta del servidor). Cerrado ya no se edita: es el registro.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { Button, Checkbox, DateInput, Input, Modal, PieDeModal, Pulsable, Select, Textarea } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import { CLAVES_CERT } from '../../services/api/certificaciones'
import type { AccionDeFicha } from './FichaDeAccion'
import { ClasificacionAud, EstadoAud } from './comun'

export interface HallazgoDeFicha {
  id: string; codigo: string; tipo: string; titulo: string; descripcion: string | null; estado: string
  fecha_limite: string | null; corregido: string | null; cerrado: string | null
  critica?: boolean; destino?: string; riesgo_id?: string | null; leccion_id?: string | null; control?: string | null
  auditoria_id?: string; auditoria?: string | null; acciones?: AccionDeFicha[]
}

export function FormularioDeHallazgo({ hallazgo, tipos, conCritica = false, onHecho, onCancelar, crear }: {
  hallazgo?: HallazgoDeFicha; tipos: string[]; conCritica?: boolean
  onHecho: () => void; onCancelar: () => void
  /** Alta: la ruta depende de la auditoría. */
  crear?: (datos: Record<string, unknown>) => Promise<unknown>
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [d, setD] = useState({ tipo: hallazgo?.tipo ?? '', titulo: hallazgo?.titulo ?? '', descripcion: hallazgo?.descripcion ?? '',
    fecha_limite: hallazgo?.fecha_limite ?? '', critica: hallazgo?.critica ?? false })
  const set = (c: Partial<typeof d>) => setD(x => ({ ...x, ...c }))
  const guardar = useMutation({
    mutationFn: () => {
      const datos = { tipo: d.tipo, titulo: d.titulo.trim(), descripcion: d.descripcion, fecha_limite: d.fecha_limite || null,
        ...(conCritica ? { critica: d.critica } : {}) }
      return hallazgo ? audApi.editarHallazgo(hallazgo.id, datos) : crear!(datos)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CLAVES_AUD.todo })
      qc.invalidateQueries({ queryKey: CLAVES_CERT.todo })
      toast.success(t('aud.guardado'))
      onHecho()
    },
    onError: e => toast.error(extractErr(e)),
  })
  // La clasificación que ya tenía se ofrece siempre, aunque el tipo ya no la use.
  const opciones = d.tipo && !tipos.includes(d.tipo) ? [d.tipo, ...tipos] : tipos
  return (
    <div className="u-stack-12">
      <Select label={t('aud.clasificacion')} value={d.tipo} required placeholder={t('aud.elige_clasificacion')}
        onChange={e => set({ tipo: e.target.value })} options={opciones.map(c => ({ value: c, label: t(`frm.clasif_${c}`) }))} />
      {d.tipo && <ClasificacionAud valor={d.tipo} />}
      <Input label={t('aud.titulo_col')} value={d.titulo} required maxLength={300} onChange={e => set({ titulo: e.target.value })} />
      <Textarea label={t('aud.descripcion')} rows={4} maxLength={8000} value={d.descripcion} onChange={e => set({ descripcion: e.target.value })} />
      {conCritica && <Checkbox label={t('frm.critica')} checked={d.critica} onChange={v => set({ critica: v })} />}
      <DateInput label={t('aud.fecha_limite')} value={d.fecha_limite} onChange={e => set({ fecha_limite: e.target.value })} />
      <PieDeModal>
        <Button disabled={!d.tipo || !d.titulo.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>
          {t(hallazgo ? 'aud.guardar' : 'aud.crear')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('aud.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

export default function FichaDeHallazgo({ hallazgo: h, tipos, conCritica, editable, onAbrirAccion, onClose }: {
  hallazgo: HallazgoDeFicha; tipos: string[]; conCritica?: boolean; editable: boolean
  onAbrirAccion: (a: AccionDeFicha) => void; onClose: () => void
}) {
  const t = useAppT()
  const [editando, setEditando] = useState(false)
  return (
    <Modal open title={`${h.codigo} · ${h.titulo}`} onClose={onClose} size="lg">
      {editando
        ? <FormularioDeHallazgo hallazgo={h} tipos={tipos} conCritica={conCritica} onHecho={onClose} onCancelar={() => setEditando(false)} />
        : (
          <div className="u-stack-16">
            <p className="aud-texto">{h.descripcion || t('aud.sin_descripcion')}</p>
            <DatosDeFicha datos={[
              { clave: 'tipo', etiqueta: t('aud.clasificacion'), valor: <ClasificacionAud valor={h.tipo} /> },
              { clave: 'estado', etiqueta: t('aud.estado'), valor: <EstadoAud valor={h.estado} /> },
              { clave: 'fecha', etiqueta: t('aud.fecha_limite'), valor: fmtDate(h.fecha_limite) },
              ...(h.critica ? [{ clave: 'critica', etiqueta: t('frm.critica'), valor: t('common.yes') }] : []),
              ...(h.auditoria ? [{ clave: 'auditoria', etiqueta: t('aud.auditoria'),
                valor: <EnlaceAFicha tipo="auditoria" id={h.auditoria_id} nombre={h.auditoria} /> }] : []),
              ...(h.control ? [{ clave: 'control', etiqueta: t('cert.control'), valor: h.control }] : []),
              ...(h.destino ? [{ clave: 'destino', etiqueta: t('aud.destino'), valor: h.riesgo_id
                ? <EnlaceAFicha tipo="riesgo" id={h.riesgo_id} nombre={t('aud.destino_riesgo')} />
                : h.leccion_id ? <EnlaceAFicha tipo="leccion" id={h.leccion_id} nombre={t('aud.destino_mejora')} />
                  : t(`aud.destino_${h.destino}`) }] : []),
              ...(h.corregido ? [{ clave: 'corregido', etiqueta: t('aud.estado_corregido'), valor: h.corregido }] : []),
              ...(h.cerrado ? [{ clave: 'cerrado', etiqueta: t('aud.estado_cerrado'), valor: h.cerrado }] : []),
            ]} />
            {!!h.acciones?.length && (
              <SeccionDeFicha titulo={t('aud.acciones')}>
                <ul className="u-stack-8 aud-lista">
                  {h.acciones.map(a => (
                    <li key={a.id} className="frm-fila"><EstadoAud valor={a.estado} />
                      <Pulsable className="ficha-enlace" onClick={() => onAbrirAccion(a)}>{a.plan}</Pulsable></li>))}
                </ul>
              </SeccionDeFicha>)}
            {h.estado === 'cerrado' && <p className="frm-apagado">{t('aud.hallazgo_cerrado_no_se_edita')}</p>}
            <PieDeModal>
              {editable && h.estado !== 'cerrado' && (
                <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>)}
              <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
            </PieDeModal>
          </div>)}
    </Modal>
  )
}
