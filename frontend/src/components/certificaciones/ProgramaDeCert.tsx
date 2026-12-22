/**
 * Programa de certificación (PENDIENTE 88): alta y edición con el mismo formulario, y ficha con alcance, normas,
 * gobierno, fechas y el proyecto que generó. Borrarlo exige `certificaciones.administrar`.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ListChecks, Pencil, Trash2 } from 'lucide-react'
import { Button, Checkbox, DateInput, Input, Modal, PieDeModal, Textarea, UserSelect } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Programa } from '../../services/api/certificaciones'
import { Estado, etiquetaNivel, useNombreDeMarco } from './comun'

/** Los mismos apartados que `CLAVES_DE_ALCANCE` del servidor. */
const ALCANCE = ['entidades', 'sedes', 'paises', 'plantas_ot', 'sistemas', 'procesos', 'zonas']
const enTexto = (x: unknown) => (typeof x === 'string' ? x : String((x as { nombre?: unknown } | null)?.nombre ?? ''))
const lineas = (v: string) => v.split('\n').map(x => x.trim()).filter(Boolean)

/** Conserva los elementos con más datos (una sede o una zona con nivel) si su nombre sigue en la lista. */
function alcanceDe(previo: Record<string, unknown[]>, textos: Record<string, string>): Record<string, unknown[]> {
  return Object.fromEntries(ALCANCE.map(k => {
    const antes = new Map((previo[k] ?? []).map(x => [enTexto(x), x]))
    return [k, lineas(textos[k] ?? '').map(n => antes.get(n) ?? n)]
  }))
}

export function FormularioDePrograma({ programa: p, onHecho, onCancelar }: {
  programa?: Programa; onHecho: (id: string) => void; onCancelar: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: marcos = [] } = useQuery({ queryKey: CLAVES_CERT.marcos, queryFn: certApi.marcos })
  const [d, setD] = useState({ nombre: p?.nombre ?? '', descripcion: p?.descripcion ?? '', responsable_id: p?.responsable_id ?? '',
    patrocinador_id: p?.patrocinador_id ?? '', fecha_inicio: p?.fecha_inicio ?? '', fecha_objetivo: p?.fecha_objetivo ?? '' })
  const [elegidos, setElegidos] = useState<string[]>(() => (p?.objetivos ?? []).map(o => o.marco))
  const [alcance, setAlcance] = useState<Record<string, string>>(() =>
    Object.fromEntries(ALCANCE.map(k => [k, (p?.alcance?.[k] ?? []).map(enTexto).join('\n')])))
  const set = (k: keyof typeof d, v: string) => setD(x => ({ ...x, [k]: v }))
  const guardar = useMutation({
    mutationFn: () => {
      const previos = new Map((p?.objetivos ?? []).map(o => [o.marco, o]))
      const datos = { nombre: d.nombre.trim(), descripcion: d.descripcion || null, responsable_id: d.responsable_id || null,
        patrocinador_id: d.patrocinador_id || null, fecha_inicio: d.fecha_inicio || null, fecha_objetivo: d.fecha_objetivo || null,
        objetivos: elegidos.map(m => previos.get(m) ?? { marco: m }), alcance: alcanceDe(p?.alcance ?? {}, alcance) }
      return p ? certApi.editarPrograma(p.id, datos) : certApi.crearPrograma(datos)
    },
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: CLAVES_CERT.todo })
      toast.success(p ? t('cert.guardado') : t('cert.programa_creado', { codigo: r.codigo }))
      onHecho(r.id)
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <Input label={t('cert.nombre')} value={d.nombre} maxLength={300} onChange={e => set('nombre', e.target.value)} required />
      <Textarea label={t('cert.descripcion')} value={d.descripcion} rows={3} onChange={e => set('descripcion', e.target.value)} />
      <fieldset className="ds-grupo-opciones u-stack-6">
        <legend>{t('cert.marcos_objetivo')}</legend>
        {marcos.filter(m => m.activo || elegidos.includes(m.clave)).map(m => (
          <Checkbox key={m.clave} checked={elegidos.includes(m.clave)} label={`${m.nombre}${m.version ? ` (${m.version})` : ''}`}
            onChange={v => setElegidos(x => (v ? [...x, m.clave] : x.filter(y => y !== m.clave)))} />
        ))}
      </fieldset>
      {p && <p className="cert-apagado">{t('cert.quitar_norma_ayuda')}</p>}
      <div className="ui-rejilla-campos">
        <UserSelect label={t('cert.responsable')} value={d.responsable_id} onChange={v => set('responsable_id', v)} />
        <UserSelect label={t('cert.patrocinador')} value={d.patrocinador_id} onChange={v => set('patrocinador_id', v)} />
        <DateInput label={t('cert.fecha_inicio')} value={d.fecha_inicio} onChange={e => set('fecha_inicio', e.target.value)} />
        <DateInput label={t('cert.fecha_objetivo')} value={d.fecha_objetivo} onChange={e => set('fecha_objetivo', e.target.value)} />
      </div>
      <h4 className="cert-bloque__titulo">{t('cert.alcance')}</h4>
      <p className="cert-apagado">{t('cert.alcance_ayuda')}</p>
      <div className="ui-rejilla-campos">
        {ALCANCE.map(k => (
          <Textarea key={k} label={t(`cert.alcance_${k}`)} rows={2} value={alcance[k] ?? ''}
            onChange={e => setAlcance(x => ({ ...x, [k]: e.target.value }))} />))}
      </div>
      <PieDeModal>
        <Button disabled={!d.nombre.trim() || !elegidos.length} loading={guardar.isPending} onClick={() => guardar.mutate()}>
          {t(p ? 'cert.guardar' : 'cert.crear')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('cert.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

export default function FichaDePrograma({ programa: p, onTrabajar, onClose }: {
  programa: Programa; onTrabajar: () => void; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const nombreMarco = useNombreDeMarco()
  const [editando, setEditando] = useState(false)
  const borrar = useMutation({
    mutationFn: () => certApi.borrarPrograma(p.id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.programa_borrado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const pedirBorrado = async () => {
    if (await confirmar({ message: t('cert.confirmar_borrar_programa', { codigo: p.codigo }), danger: true })) borrar.mutate()
  }
  const alcance = ALCANCE.filter(k => p.alcance?.[k]?.length)
  return (
    <Modal open title={`${p.codigo} · ${p.nombre}`} onClose={onClose} size="lg">
      {editando
        ? <FormularioDePrograma programa={p} onHecho={() => setEditando(false)} onCancelar={() => setEditando(false)} />
        : (
          <div className="u-stack-16">
            {p.descripcion && <p className="cert-texto">{p.descripcion}</p>}
            <DatosDeFicha datos={[
              { clave: 'estado', etiqueta: t('cert.estado'), valor: <Estado valor={p.estado} /> },
              { clave: 'responsable', etiqueta: t('cert.responsable'), valor: <EnlaceAFicha tipo="persona" id={p.responsable_id} nombre={p.responsable} /> },
              { clave: 'patrocinador', etiqueta: t('cert.patrocinador'), valor: <EnlaceAFicha tipo="persona" id={p.patrocinador_id} nombre={p.patrocinador} /> },
              { clave: 'inicio', etiqueta: t('cert.fecha_inicio'), valor: fmtDate(p.fecha_inicio) },
              { clave: 'objetivo', etiqueta: t('cert.fecha_objetivo'), valor: fmtDate(p.fecha_objetivo) },
              { clave: 'proyecto', etiqueta: t('aud.proyecto'),
                valor: <EnlaceAFicha tipo="proyecto" id={p.proyecto?.id} codigo={p.proyecto?.code} nombre={p.proyecto?.name} /> },
            ]} />
            <SeccionDeFicha titulo={t('cert.marcos_objetivo')}>
              <ul className="cert-lista">
                {p.objetivos.map(o => <li key={o.marco}>{nombreMarco(o.marco)}{o.nivel ? ` · ${etiquetaNivel(t, o.nivel)}` : ''}{o.sl_objetivo ? ` · ${o.sl_objetivo}` : ''}</li>)}
              </ul>
            </SeccionDeFicha>
            {alcance.length > 0 && (
              <SeccionDeFicha titulo={t('cert.alcance')}>
                <DatosDeFicha datos={alcance.map(k => ({ clave: k, etiqueta: t(`cert.alcance_${k}`), valor: p.alcance[k].map(enTexto).join(', ') }))} />
              </SeccionDeFicha>)}
            <PieDeModal>
              {puede('certificaciones.gestionar') && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
              <Button variant="secondary" icon={<ListChecks />} onClick={onTrabajar}>{t('cert.ver_aplicabilidad')}</Button>
              {puede('certificaciones.administrar') && (
                <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={pedirBorrado}>{t('common.delete')}</Button>)}
              <Button variant="secondary" onClick={onClose}>{t('cert.cerrar')}</Button>
            </PieDeModal>
          </div>)}
    </Modal>
  )
}
