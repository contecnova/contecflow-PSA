/**
 * Plan, agenda y muestras de una auditoría de Certificaciones (PENDIENTE 39, 09-12-2026).
 *
 * Antes la API los admitía (`agenda`, `muestras`) y la pantalla solo enseñaba el plan. Ahora se
 * ven siempre y, con `certificaciones.auditar` y la auditoría sin cerrar, se editan aquí: puntos de
 * agenda (fecha, horas, tema, lugar, participantes) y muestras pedidas (control, descripción,
 * referencia y estado). El servidor valida cada fila, rechaza cambios en una auditoría cerrada
 * (409 `cert_auditoria_cerrada`) y deja el antes y el después en la cadena de auditoría.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, DateInput, IconButton, Input, Modal, PieDeModal, SelectRico, Tabla, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Auditoria, MuestraDeAuditoria, PuntoDeAgenda } from '../../services/api/certificaciones'
import { Estado } from './comun'

/** Estados de una muestra (los mismos que `ESTADOS_MUESTRA` del servidor). */
export const ESTADOS_MUESTRA = ['pedida', 'entregada', 'revisada'] as const

type ConClave<T> = T & { _k: number }

let siguiente = 0
const conClave = <T,>(x: T): ConClave<T> => ({ ...x, _k: ++siguiente })
const sinClave = <T,>({ _k, ...x }: ConClave<T>): T => { void _k; return x as T }

export default function PlanDeAuditoriaCert({ auditoria, editable, onClose }: {
  auditoria: Auditoria
  editable: boolean
  onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const puedeEditar = editable && auditoria.estado !== 'cerrada'
  const [plan, setPlan] = useState(auditoria.plan ?? '')
  const [agenda, setAgenda] = useState<ConClave<PuntoDeAgenda>[]>(() => (auditoria.agenda ?? []).map(conClave))
  const [muestras, setMuestras] = useState<ConClave<MuestraDeAuditoria>[]>(() => (auditoria.muestras ?? []).map(conClave))
  const [sucio, setSucio] = useState(false)
  const cambiarPunto = (k: number, d: Partial<PuntoDeAgenda>) => {
    setAgenda(xs => xs.map(x => (x._k === k ? { ...x, ...d } : x))); setSucio(true)
  }
  const cambiarMuestra = (k: number, d: Partial<MuestraDeAuditoria>) => {
    setMuestras(xs => xs.map(x => (x._k === k ? { ...x, ...d } : x))); setSucio(true)
  }
  const guardar = useMutation({
    mutationFn: () => certApi.editarAuditoria(auditoria.id, {
      plan, agenda: agenda.map(sinClave), muestras: muestras.map(sinClave) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  const completo = agenda.every(p => p.tema?.trim()) && muestras.every(m => m.descripcion?.trim())
  const quitar = (etiqueta: string, alQuitar: () => void) => (
    <IconButton variante="caja" tono="peligro" ariaLabel={etiqueta} onClick={() => { alQuitar(); setSucio(true) }}><Trash2 /></IconButton>
  )
  return (
    <Modal open title={t('cert.plan_agenda_muestras_de', { codigo: auditoria.codigo })} onClose={onClose} size="xl"
      cambiosSinGuardar={sucio}>
      <div className="u-stack-16">
        {puedeEditar
          ? <Textarea label={t('cert.plan_de_auditoria')} value={plan} rows={4} onChange={e => { setPlan(e.target.value); setSucio(true) }} />
          : <div className="u-stack-8"><h3 className="cert-bloque__titulo">{t('cert.plan_de_auditoria')}</h3>
              <p className="cert-texto">{auditoria.plan || '—'}</p></div>}
        {puedeEditar && <p className="cert-apagado">{t('cert.participantes_ayuda')}</p>}
        <Tabla<ConClave<PuntoDeAgenda>> etiqueta={t('cert.agenda')} filas={agenda} densidad="compacta"
          claveDeFila={p => String(p._k)} vacio={{ titulo: t('cert.sin_agenda') }}
          columnas={puedeEditar ? [
            { key: 'fecha', label: t('cert.fecha'), render: (_v, p) => (
              <DateInput aria-label={t('cert.fecha')} value={p.fecha ?? ''} onChange={e => cambiarPunto(p._k, { fecha: e.target.value })} />) },
            { key: 'hora_inicio', label: t('cert.hora_inicio'), render: (_v, p) => (
              <Input type="time" aria-label={t('cert.hora_inicio')} value={p.hora_inicio ?? ''} onChange={e => cambiarPunto(p._k, { hora_inicio: e.target.value })} />) },
            { key: 'hora_fin', label: t('cert.hora_fin'), render: (_v, p) => (
              <Input type="time" aria-label={t('cert.hora_fin')} value={p.hora_fin ?? ''} onChange={e => cambiarPunto(p._k, { hora_fin: e.target.value })} />) },
            { key: 'tema', label: t('cert.tema'), render: (_v, p) => (
              <Input aria-label={t('cert.tema')} value={p.tema ?? ''} maxLength={300} required onChange={e => cambiarPunto(p._k, { tema: e.target.value })} />) },
            { key: 'lugar', label: t('cert.lugar'), render: (_v, p) => (
              <Input aria-label={t('cert.lugar')} value={p.lugar ?? ''} maxLength={200} onChange={e => cambiarPunto(p._k, { lugar: e.target.value })} />) },
            { key: 'participantes', label: t('cert.participantes'), render: (_v, p) => (
              <Input aria-label={t('cert.participantes')} value={p.participantes ?? ''} maxLength={500} onChange={e => cambiarPunto(p._k, { participantes: e.target.value })} />) },
            { key: 'quitar', label: <span className="u-sr-only">{t('cert.acciones')}</span>, sortable: false, render: (_v, p) => (
              quitar(t('cert.quitar_punto_de_agenda'), () => setAgenda(xs => xs.filter(x => x._k !== p._k)))) },
          ] : [
            { key: 'fecha', label: t('cert.fecha'), render: (_v, p) => fmtDate(p.fecha ?? null) },
            { key: 'hora_inicio', label: t('cert.horario'), render: (_v, p) => [p.hora_inicio, p.hora_fin].filter(Boolean).join(' – ') || '—' },
            { key: 'tema', label: t('cert.tema'), cabeceraDeFila: true },
            { key: 'lugar', label: t('cert.lugar'), render: (_v, p) => p.lugar || '—' },
            { key: 'participantes', label: t('cert.participantes'), render: (_v, p) => p.participantes || '—' },
          ]} />
        {puedeEditar && (
          <div><Button size="sm" variant="secondary" icon={<Plus />}
            onClick={() => { setAgenda(xs => [...xs, conClave<PuntoDeAgenda>({ tema: '' })]); setSucio(true) }}>
            {t('cert.anadir_punto_de_agenda')}</Button></div>)}
        <Tabla<ConClave<MuestraDeAuditoria>> etiqueta={t('cert.muestras')} filas={muestras} densidad="compacta"
          claveDeFila={m => String(m._k)} vacio={{ titulo: t('cert.sin_muestras') }}
          columnas={puedeEditar ? [
            { key: 'control', label: t('cert.control'), render: (_v, m) => (
              <Input aria-label={t('cert.control')} value={m.control ?? ''} maxLength={60} onChange={e => cambiarMuestra(m._k, { control: e.target.value })} />) },
            { key: 'descripcion', label: t('cert.descripcion'), render: (_v, m) => (
              <Input aria-label={t('cert.descripcion')} value={m.descripcion ?? ''} maxLength={500} required onChange={e => cambiarMuestra(m._k, { descripcion: e.target.value })} />) },
            { key: 'referencia', label: t('cert.referencia'), render: (_v, m) => (
              <Input aria-label={t('cert.referencia')} value={m.referencia ?? ''} maxLength={200} onChange={e => cambiarMuestra(m._k, { referencia: e.target.value })} />) },
            { key: 'estado', label: t('cert.estado'), render: (_v, m) => (
              <SelectRico aria-label={t('cert.estado')} valor={m.estado ?? ESTADOS_MUESTRA[0]}
                onChange={v => cambiarMuestra(m._k, { estado: v })}
                opciones={ESTADOS_MUESTRA.map(e => ({ valor: e, etiqueta: t(`cert.estado_muestra_${e}`) }))} />) },
            { key: 'quitar', label: <span className="u-sr-only">{t('cert.acciones')}</span>, sortable: false, render: (_v, m) => (
              quitar(t('cert.quitar_muestra'), () => setMuestras(xs => xs.filter(x => x._k !== m._k)))) },
          ] : [
            { key: 'control', label: t('cert.control'), render: (_v, m) => m.control || '—' },
            { key: 'descripcion', label: t('cert.descripcion'), cabeceraDeFila: true },
            { key: 'referencia', label: t('cert.referencia'), render: (_v, m) => m.referencia || '—' },
            { key: 'estado', label: t('cert.estado'), render: (_v, m) => <Estado valor={`muestra_${m.estado ?? ESTADOS_MUESTRA[0]}`} /> },
          ]} />
        {puedeEditar && (
          <div><Button size="sm" variant="secondary" icon={<Plus />}
            onClick={() => { setMuestras(xs => [...xs, conClave<MuestraDeAuditoria>({ descripcion: '', estado: ESTADOS_MUESTRA[0] })]); setSucio(true) }}>
            {t('cert.anadir_muestra')}</Button></div>)}
        <PieDeModal>
          {puedeEditar && (
            <Button disabled={!sucio || !completo} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('cert.guardar')}</Button>)}
          <Button variant="secondary" onClick={onClose}>{puedeEditar ? t('cert.cancelar') : t('cert.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
