/**
 * Auditoría de certificación (PENDIENTE 88): alta y edición con el mismo formulario, y ficha con todo lo que se sabe.
 * El plan, la agenda y las muestras tienen su propio editor (`PlanDeAuditoriaCert`).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Pencil } from 'lucide-react'
import { Button, DateInput, EmptyState, Modal, PieDeModal, Pulsable, SelectRico, Textarea, UserSelect } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Auditoria, Hallazgo } from '../../services/api/certificaciones'
import { Estado, useNombreDeMarco } from './comun'

const TIPOS = ['interna', 'certificacion_f1', 'certificacion_f2', 'seguimiento', 'renovacion', 'cliente', 'regulatoria']
export const ESTADOS_AUDITORIA = ['planificada', 'en_curso', 'informe', 'cerrada']
const CONCLUSIONES = ['favorable', 'con_condiciones', 'desfavorable']

export function FormularioDeAuditoriaCert({ auditoria: x, programaId, onHecho, onCancelar }: {
  auditoria?: Auditoria; programaId: string; onHecho: () => void; onCancelar: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: marcos = [] } = useQuery({ queryKey: CLAVES_CERT.marcos, queryFn: certApi.marcos })
  const { data: entidades = [] } = useQuery({ queryKey: CLAVES_CERT.entidades, queryFn: certApi.entidades })
  const { data: auditores = [] } = useQuery({ queryKey: CLAVES_CERT.auditores, queryFn: certApi.auditores })
  const [a, setA] = useState({ tipo: x?.tipo ?? 'interna', marco: x?.marco ?? '', fecha_inicio: x?.fecha_inicio ?? '',
    fecha_fin: x?.fecha_fin ?? '', entidad_id: x?.entidad_id ?? '', auditor_id: x?.auditor_id ?? '',
    responsable_id: x?.responsable_id ?? '', plan: x?.plan ?? '', estado: x?.estado ?? 'planificada',
    resultado: x?.resultado ?? '', conclusion: x?.conclusion ?? '' })
  const set = (k: keyof typeof a, v: string) => setA(p => ({ ...p, [k]: v }))
  const guardar = useMutation({
    mutationFn: () => {
      const { estado, resultado, conclusion, plan, ...base } = a
      if (!x) return certApi.crearAuditoria({ programa_id: programaId, ...Object.fromEntries(Object.entries({ ...base, plan }).filter(([, v]) => v !== '')) })
      return certApi.editarAuditoria(x.id, { ...Object.fromEntries(Object.entries({ ...base, resultado, conclusion }).map(([k, v]) => [k, v || null])), estado })
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <div className="ui-rejilla-campos">
        <SelectRico label={t('cert.tipo')} valor={a.tipo} onChange={v => set('tipo', v)}
          opciones={TIPOS.map(k => ({ valor: k, etiqueta: t(`cert.auditoria_${k}`) }))} />
        <SelectRico label={t('cert.marco')} valor={a.marco} onChange={v => set('marco', v)} opciones={[
          { valor: '', etiqueta: t('cert.todos_los_marcos') },
          ...marcos.filter(m => m.activo || m.clave === a.marco).map(m => ({ valor: m.clave, etiqueta: m.nombre }))]} />
        <DateInput label={t('cert.fecha_inicio')} value={a.fecha_inicio} onChange={e => set('fecha_inicio', e.target.value)} />
        <DateInput label={t('cert.fecha_fin')} value={a.fecha_fin} onChange={e => set('fecha_fin', e.target.value)} />
        <SelectRico label={t('cert.entidad')} valor={a.entidad_id} onChange={v => set('entidad_id', v)} opciones={[
          { valor: '', etiqueta: t('cert.ninguna') }, ...entidades.map(e => ({ valor: e.id, etiqueta: e.nombre }))]} />
        <SelectRico label={t('cert.auditor')} valor={a.auditor_id} onChange={v => set('auditor_id', v)} opciones={[
          { valor: '', etiqueta: t('cert.ninguno') },
          ...auditores.filter(y => y.activo || y.id === a.auditor_id).map(y => ({ valor: y.id, etiqueta: y.nombre }))]} />
        <UserSelect label={t('cert.responsable')} value={a.responsable_id} onChange={v => set('responsable_id', v)} />
        {x && (<>
          <SelectRico label={t('cert.estado')} valor={a.estado} onChange={v => set('estado', v)}
            opciones={ESTADOS_AUDITORIA.map(e => ({ valor: e, etiqueta: t(`cert.estado_${e}`) }))} />
          <SelectRico label={t('aud.conclusion')} valor={a.conclusion} onChange={v => set('conclusion', v)} opciones={[
            { valor: '', etiqueta: t('cert.ninguna') }, ...CONCLUSIONES.map(c => ({ valor: c, etiqueta: t(`aud.conclusion_${c}`) }))]} />
        </>)}
      </div>
      {x
        ? <Textarea label={t('cert.resultado')} value={a.resultado} onChange={e => set('resultado', e.target.value)} rows={5} />
        : <Textarea label={t('cert.plan_de_auditoria')} value={a.plan} onChange={e => set('plan', e.target.value)} rows={5} />}
      <PieDeModal>
        <Button loading={guardar.isPending} onClick={() => guardar.mutate()}>{t(x ? 'cert.guardar' : 'cert.crear')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('cert.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

export function FichaDeAuditoriaCert({ auditoria: a, hallazgos, editable, onPlan, onHallazgo, onClose }: {
  auditoria: Auditoria; hallazgos: Hallazgo[]; editable: boolean
  onPlan: () => void; onHallazgo: (h: Hallazgo) => void; onClose: () => void
}) {
  const t = useAppT()
  const nombreMarco = useNombreDeMarco()
  const [editando, setEditando] = useState(false)
  return (
    <Modal open title={`${a.codigo} · ${t(`cert.auditoria_${a.tipo}`)}`} onClose={onClose} size="lg">
      {editando
        ? <FormularioDeAuditoriaCert auditoria={a} programaId={a.programa_id} onHecho={() => setEditando(false)} onCancelar={() => setEditando(false)} />
        : (
          <div className="u-stack-16">
            <DatosDeFicha datos={[
              { clave: 'estado', etiqueta: t('cert.estado'), valor: <Estado valor={a.estado} /> },
              { clave: 'marco', etiqueta: t('cert.marco'), valor: nombreMarco(a.marco) },
              { clave: 'fechas', etiqueta: t('cert.fechas'), valor: `${fmtDate(a.fecha_inicio)} – ${fmtDate(a.fecha_fin)}` },
              { clave: 'entidad', etiqueta: t('cert.entidad'), valor: a.entidad || '—' },
              { clave: 'auditor', etiqueta: t('cert.auditor'), valor: a.auditor || '—' },
              { clave: 'responsable', etiqueta: t('cert.responsable'), valor: <EnlaceAFicha tipo="persona" id={a.responsable_id} nombre={a.responsable} /> },
              { clave: 'conclusion', etiqueta: t('aud.conclusion'), valor: a.conclusion ? t(`aud.conclusion_${a.conclusion}`) : '—' },
              { clave: 'agenda', etiqueta: t('cert.agenda'), valor: a.agenda?.length ?? 0 },
              { clave: 'muestras', etiqueta: t('cert.muestras'), valor: a.muestras?.length ?? 0 },
            ]} />
            <SeccionDeFicha titulo={t('cert.plan_de_auditoria')}><p className="cert-texto">{a.plan || '—'}</p></SeccionDeFicha>
            <SeccionDeFicha titulo={t('cert.resultado')}><p className="cert-texto">{a.resultado || '—'}</p></SeccionDeFicha>
            <SeccionDeFicha titulo={t('aud.hallazgos_y_acciones')}>
              {hallazgos.length === 0 && <EmptyState compacto title={t('cert.sin_hallazgos')} />}
              <div className="u-stack-8">
                {hallazgos.map(h => (
                  <div key={h.id} className="cert-acciones"><Estado valor={h.tipo} /><Estado valor={h.estado} />
                    <Pulsable className="ficha-enlace" onClick={() => onHallazgo(h)}>{h.codigo} · {h.titulo}</Pulsable></div>))}
              </div>
            </SeccionDeFicha>
            <PieDeModal>
              {editable && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
              <Button variant="secondary" icon={<CalendarClock />} onClick={onPlan}>{t('cert.plan_agenda_muestras')}</Button>
              <Button variant="secondary" onClick={onClose}>{t('cert.cerrar')}</Button>
            </PieDeModal>
          </div>)}
    </Modal>
  )
}
