/**
 * Configuración → Seguridad → Elevación temporal (PENDIENTE 54, docs/seguridad/elevacion_temporal.md).
 *
 * - Pedir capacidades que no da el rol, con motivo y minutos (máximo de la empresa). Una a la vez.
 * - Quien aprueba (`pam.aprobar`, por rol) ve las de toda la empresa y aprueba, rechaza o revoca; quien pide no
 *   aprueba (lo impide el servidor, `pam_sod_misma_persona`).
 * - La ventana caduca sola; cada uso de la elevación queda en la cadena de auditoría con su código.
 * Elevaciones por su código (ELV-0001), personas por su nombre y capacidades por código y nombre: nunca ids.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Aviso, Button, EmptyState, GrupoDeOpciones, Input, Section, Spinner, StatusBadge, Tabla, Textarea, type ColumnaTabla,
  type StatusBadgeKind,
} from '../../components/ui'
import { confirmar, pedirTexto } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { nombreDePermiso } from '../../lib/legible'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { pamApi, type Elevacion, type EstadoDeElevacion } from '../../services/api/certificar'

const TONO: Record<EstadoDeElevacion, StatusBadgeKind> = {
  pendiente: 'info', activa: 'success', rechazada: 'neutral', cancelada: 'neutral', revocada: 'danger', caducada: 'neutral',
}
const CLAVE = ['pam-elevaciones']

export default function ElevacionesSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE, queryFn: () => pamApi.estado(), refetchInterval: 60_000 })
  const [elegidas, setElegidas] = useState<string[]>([])
  const [motivo, setMotivo] = useState('')
  const [minutos, setMinutos] = useState<number | ''>('')
  const recargar = () => { qc.invalidateQueries({ queryKey: CLAVE }); qc.invalidateQueries({ queryKey: ['me'] }) }
  const pedir = useMutation({
    mutationFn: () => pamApi.pedir(elegidas, motivo, Number(minutos || q.data?.minutos_por_defecto || 0)),
    onSuccess: e => { toast.success(t('pam.pedida', { codigo: e.codigo })); setElegidas([]); setMotivo(''); setMinutos(''); recargar() },
    onError: e => toast.error(extractErr(e, t('pam.err'))),
  })
  const accion = async (hacer: () => Promise<unknown>) => {
    try { await hacer(); toast.success(t('pam.hecho')); recargar() }
    catch (e) { toast.error(extractErr(e, t('pam.err'))) }
  }

  if (q.isLoading) return <Spinner label={t('pam.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('pam.err'))}</Aviso>
  const pendienteMia = d.elevaciones.some(e => e.es_mia && e.estado === 'pendiente')

  const aprobar = async (e: Elevacion) => {
    const comentario = await pedirTexto({ title: t('pam.aprobar_titulo', { codigo: e.codigo }),
      message: t('pam.aprobar_d', { persona: e.solicitante ?? '—', minutos: e.minutos }), label: t('pam.comentario'), multiline: true })
    if (comentario === null) return
    await accion(() => pamApi.aprobar(e.codigo, comentario))
  }
  const rechazar = async (e: Elevacion) => {
    const comentario = await pedirTexto({ title: t('pam.rechazar_titulo', { codigo: e.codigo }), message: t('pam.rechazar_d'), label: t('pam.comentario'),
      required: true, multiline: true })
    if (comentario === null) return
    await accion(() => pamApi.rechazar(e.codigo, comentario))
  }
  const terminar = async (e: Elevacion) => {
    const clave = e.es_mia ? (e.estado === 'pendiente' ? 'cancelar' : 'terminar') : 'revocar'
    if (!await confirmar({ title: t(`pam.${clave}_titulo`, { codigo: e.codigo }), message: t(`pam.${clave}_d`),
      confirmLabel: t(`pam.${clave}`), danger: clave === 'revocar' })) return
    await accion(() => pamApi.terminar(e.codigo, null))
  }

  const columnas: ColumnaTabla<Elevacion>[] = [
    { key: 'codigo', label: t('pam.col_codigo') },
    { key: 'solicitante', label: t('pam.col_solicitante'), render: (_: never, e) => e.solicitante ?? '—' },
    { key: 'capacidades', label: t('pam.col_capacidades'), render: (_: never, e) => (
      <span>{e.capacidades.map(c => nombreDePermiso(t, c)).join(', ')}<br /><span className="u-text2-sm">{e.motivo}</span></span>) },
    { key: 'estado', label: t('pam.col_estado'), render: (_: never, e) => (
      <span><StatusBadge kind={TONO[e.estado] ?? 'neutral'}>{t(`pam.estado_${e.estado}`)}</StatusBadge>
        {e.estado === 'activa' && e.caduca_el && <><br /><span className="u-text2-sm">{t('pam.caduca', { fecha: fmtDateTime(e.caduca_el) })}</span></>}
      </span>) },
    { key: 'decision', label: t('pam.col_decision'), render: (_: never, e) => e.decidida_por
      ? <span>{e.decidida_por}<br /><span className="u-text2-sm">{fmtDateTime(e.decidida_el)}</span></span> : '—' },
    { key: 'usos', label: t('pam.col_usos'), render: (_: never, e) => String(e.usos) },
    { key: 'acciones', label: t('pam.col_acciones'), render: (_: never, e) => (
      <div className="u-row-6">
        {d.puede_aprobar && !e.es_mia && e.estado === 'pendiente' && <>
          <Button size="sm" onClick={() => { void aprobar(e) }}>{t('pam.aprobar')}</Button>
          <Button size="sm" variant="secondary" onClick={() => { void rechazar(e) }}>{t('pam.rechazar')}</Button>
        </>}
        {((e.es_mia && (e.estado === 'pendiente' || e.estado === 'activa')) || (d.puede_aprobar && !e.es_mia && e.estado === 'activa')) &&
          <Button size="sm" variant="ghost" onClick={() => { void terminar(e) }}>
            {t(e.es_mia ? (e.estado === 'pendiente' ? 'pam.cancelar' : 'pam.terminar') : 'pam.revocar')}</Button>}
      </div>) },
  ]

  return (
    <div className="u-stack-16">
      <Aviso tono="info">{t('pam.explicacion')}</Aviso>
      {!d.activa && <Aviso tono="aviso">{t('pam.desactivada')}</Aviso>}
      {d.activa && (
        <Section title={t('pam.pedir_titulo')} subtitle={t('pam.pedir_d', { horas: d.solicitud_caduca_horas })}>
          {d.elevables.length === 0
            ? <EmptyState compacto title={t('pam.sin_elevables')} />
            : (
              <div className="u-stack-10">
                <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('pam.col_capacidades')} valor={elegidas}
                  onChange={setElegidas}
                  opciones={d.elevables.map(c => ({ valor: c.capacidad, titulo: nombreDePermiso(t, c.capacidad) }))} />
                <Textarea label={t('pam.motivo')} required value={motivo} onChange={ev => setMotivo(ev.target.value)}
                  hint={t('pam.motivo_d', { minimo: d.motivo_min })} />
                <Input label={t('pam.minutos')} type="number" value={minutos} min={1} max={d.minutos_max}
                  placeholder={String(d.minutos_por_defecto)} hint={t('pam.minutos_d', { maximo: d.minutos_max })}
                  onChange={ev => setMinutos(ev.target.value === '' ? '' : Number(ev.target.value))} />
                <div>
                  <Button loading={pedir.isPending} disabled={pendienteMia || elegidas.length === 0 || motivo.trim().length < d.motivo_min}
                    title={pendienteMia ? t('pam.ya_pendiente') : undefined} onClick={() => pedir.mutate()}>{t('pam.pedir')}</Button>
                </div>
              </div>
            )}
        </Section>
      )}
      <Section title={d.puede_aprobar ? t('pam.todas') : t('pam.mias')}>
        {d.elevaciones.length === 0
          ? <EmptyState compacto title={t('pam.sin_elevaciones')} />
          : <Tabla etiqueta={t('pam.todas')} columnas={columnas} filas={d.elevaciones} />}
      </Section>
    </div>
  )
}
