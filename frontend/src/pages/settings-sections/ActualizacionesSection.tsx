/**
 * Configuración → Sistema → Actualizaciones (PENDIENTE 53, docs/DECISIONES.md §4, docs/DESPLIEGUE.md).
 *
 * Solo el superadministrador de plataforma (`plataforma.actualizaciones`): la versión es de la instalación.
 * - Versión instalada, versiones publicadas con sus mejoras y la política N-1 (no se salta ninguna mayor).
 * - Proponer (motivo; referencia del CAB si la instalación la exige), aprobar o rechazar: quien propone no
 *   aprueba (lo impide el servidor, `act_sod`).
 * - Pasos del ejecutor (descarga, firma, copia, instalación, migraciones, reinicio, salud y vuelta atrás) e
 *   historial de versiones. Todo queda en la cadena de auditoría de la plataforma.
 * Solicitudes por su código (ACT-0001) y personas por su nombre: nunca identificadores.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
import {
  Aviso, Button, EmptyState, Section, Spinner, StatusBadge, Tabla, type ColumnaTabla, type StatusBadgeKind,
} from '../../components/ui'
import MarkdownText from '../../components/ui/MarkdownText'
import { pedirTexto, confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDate, fmtDateTime } from '../../utils/helpers'
import {
  actualizacionesApi, type EstadoDeSolicitud, type SolicitudDeActualizacion, type VersionPublicada,
} from '../../services/api/actualizaciones'
import './ActualizacionesSection.css'

const TONO: Record<EstadoDeSolicitud, StatusBadgeKind> = {
  propuesta: 'info', aprobada: 'accent', en_curso: 'warning', completada: 'success', revertida: 'orange',
  fallida: 'danger', fallida_sin_revertir: 'danger', rechazada: 'neutral',
}
const ACTIVAS: EstadoDeSolicitud[] = ['propuesta', 'aprobada', 'en_curso']
const CLAVE = ['plataforma-actualizaciones']

export default function ActualizacionesSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [notas, setNotas] = useState<VersionPublicada | null>(null)
  const q = useQuery({ queryKey: CLAVE, queryFn: () => actualizacionesApi.estado() })
  const refrescar = useMutation({
    mutationFn: () => actualizacionesApi.estado(true),
    onSuccess: d => qc.setQueryData(CLAVE, d),
    onError: e => toast.error(extractErr(e, t('actualizaciones.err'))),
  })
  const recargar = () => {
    qc.invalidateQueries({ queryKey: CLAVE })
    qc.invalidateQueries({ queryKey: ['plataforma-actualizaciones-aviso'] })
  }
  const accion = async (hacer: () => Promise<unknown>) => {
    try { await hacer(); toast.success(t('actualizaciones.hecho')); recargar() }
    catch (e) { toast.error(extractErr(e, t('actualizaciones.err'))) }
  }

  if (q.isLoading) return <Spinner label={t('actualizaciones.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('actualizaciones.err'))}</Aviso>
  const hayActiva = d.solicitudes.some(s => ACTIVAS.includes(s.estado))

  const proponer = async (v: VersionPublicada) => {
    const motivo = await pedirTexto({
      title: t('actualizaciones.proponer_titulo', { version: v.version }), message: t('actualizaciones.motivo_d'),
      label: t('actualizaciones.motivo'), required: true, multiline: true,
    })
    if (motivo === null) return
    let cab: string | null = null
    if (d.exigir_cab) {
      cab = await pedirTexto({ title: t('actualizaciones.referencia_cab'), message: t('actualizaciones.referencia_cab_d'),
        label: t('actualizaciones.referencia_cab'), required: true })
      if (cab === null) return
    }
    await accion(() => actualizacionesApi.proponer(v.version, motivo, cab))
  }
  const aprobar = async (s: SolicitudDeActualizacion) => {
    const comentario = await pedirTexto({
      title: t('actualizaciones.aprobar_titulo', { codigo: s.codigo }),
      message: t(d.ejecutor === 'proceso' ? 'actualizaciones.aprobar_mensaje_proceso' : 'actualizaciones.aprobar_mensaje_anfitrion',
        { desde: s.desde, hasta: s.hasta }),
      label: t('actualizaciones.comentario'), multiline: true,
    })
    if (comentario === null) return
    await accion(() => actualizacionesApi.aprobar(s.codigo, comentario))
  }
  const rechazar = async (s: SolicitudDeActualizacion) => {
    const motivo = await pedirTexto({ title: t('actualizaciones.rechazar_titulo', { codigo: s.codigo }),
      message: t('actualizaciones.rechazar_d'), label: t('actualizaciones.motivo'), required: true, multiline: true })
    if (motivo === null) return
    if (!await confirmar({ title: t('actualizaciones.rechazar_titulo', { codigo: s.codigo }), message: motivo,
      confirmLabel: t('actualizaciones.rechazar'), danger: true })) return
    await accion(() => actualizacionesApi.rechazar(s.codigo, motivo))
  }

  const estadoDeVersion = (v: VersionPublicada) => v.instalada
    ? <StatusBadge kind="success">{t('actualizaciones.v_instalada')}</StatusBadge>
    : v.permitida ? <StatusBadge kind="info">{t('actualizaciones.v_permitida')}</StatusBadge>
      : <StatusBadge kind="neutral">{t('actualizaciones.v_no_permitida')}</StatusBadge>

  const colVersiones: ColumnaTabla<VersionPublicada>[] = [
    { key: 'version', label: t('actualizaciones.col_version'), render: (_: never, v) =>
      <span>{v.version}{v.version === d.plan?.recomendada && <> <StatusBadge kind="accent">{t('actualizaciones.recomendada')}</StatusBadge></>}</span> },
    { key: 'fecha', label: t('actualizaciones.col_fecha'), render: (_: never, v) => fmtDate(v.fecha || null) },
    { key: 'estado', label: t('actualizaciones.col_estado'), render: (_: never, v) => estadoDeVersion(v) },
    { key: 'acciones', label: t('actualizaciones.col_acciones'), render: (_: never, v) => (
      <div className="actu-acciones">
        <Button size="sm" variant="ghost" disabled={!v.notas} onClick={() => setNotas(v)}>{t('actualizaciones.notas_ver')}</Button>
        {v.permitida && <Button size="sm" disabled={hayActiva} title={hayActiva ? t('actualizaciones.hay_activa') : undefined}
          onClick={() => { void proponer(v) }}>{t('actualizaciones.proponer')}</Button>}
      </div>
    ) },
  ]

  const colSolicitudes: ColumnaTabla<SolicitudDeActualizacion>[] = [
    { key: 'codigo', label: t('actualizaciones.col_solicitud') },
    { key: 'cambio', label: t('actualizaciones.col_cambio'), render: (_: never, s) =>
      <span>{`${s.desde} → ${s.hasta}`}<br /><span className="actu-tenue">{s.motivo}</span>
        {s.referencia_cab && <><br /><span className="actu-tenue">{t('actualizaciones.referencia_cab')}: {s.referencia_cab}</span></>}</span> },
    { key: 'estado', label: t('actualizaciones.col_estado'), render: (_: never, s) => (
      <span><StatusBadge kind={TONO[s.estado] ?? 'neutral'}>{t(`actualizaciones.estado_${s.estado}`)}</StatusBadge>
        {s.resultado?.motivo && <><br /><span className="actu-tenue">{t('actualizaciones.motivo_resultado', { motivo: s.resultado.motivo })}</span></>}
      </span>) },
    { key: 'propuesta', label: t('actualizaciones.col_propuesta'), render: (_: never, s) =>
      <span>{s.propuesta_por_nombre}<br /><span className="actu-tenue">{fmtDateTime(s.propuesta_el)}</span></span> },
    { key: 'decision', label: t('actualizaciones.col_decision'), render: (_: never, s) => s.aprobada_por_nombre
      ? <span>{s.aprobada_por_nombre}<br /><span className="actu-tenue">{fmtDateTime(s.aprobada_el)}</span></span>
      : s.rechazada_por_nombre ?? '—' },
    { key: 'pasos', label: t('actualizaciones.col_pasos'), render: (_: never, s) => s.pasos.length === 0 ? '—' : (
      <ol className="actu-pasos">
        {s.pasos.filter(p => p.estado !== 'inicio').map(p => (
          <li key={p.n}>
            <StatusBadge kind={p.estado === 'ok' ? 'success' : 'danger'}>{t(`actualizaciones.paso_${p.paso}`)}</StatusBadge>
            {p.estado === 'fallo' && p.detalle && <span className="actu-tenue"> {p.detalle}</span>}
          </li>
        ))}
      </ol>) },
    { key: 'acciones', label: t('actualizaciones.col_acciones'), render: (_: never, s) => s.estado !== 'propuesta' ? null : (
      <div className="actu-acciones">
        <Button size="sm" onClick={() => { void aprobar(s) }}>{t('actualizaciones.aprobar')}</Button>
        <Button size="sm" variant="secondary" onClick={() => { void rechazar(s) }}>{t('actualizaciones.rechazar')}</Button>
      </div>) },
  ]

  return (
    <div className="actu-panel">
      {d.error_origen && <Aviso tono="aviso" titulo={t('actualizaciones.error_origen')}>{d.error_origen}</Aviso>}
      {d.plan?.fuera_de_n1 && (
        <Aviso tono="peligro">{t('actualizaciones.aviso_obligatoria', { ultima: d.plan.ultima ?? '—', recomendada: d.plan.recomendada ?? '—' })}</Aviso>
      )}
      {d.sin_publicadas && <Aviso tono="aviso">{t('actualizaciones.aviso_sin_publicadas')}</Aviso>}
      {d.plan && !d.plan.fuera_de_n1 && !d.sin_publicadas && (
        <Aviso tono={d.plan.hay_nueva ? 'info' : 'exito'}>
          {d.plan.hay_nueva ? t('actualizaciones.aviso_nueva', { ultima: d.plan.ultima ?? '—' }) : t('actualizaciones.aviso_al_dia')}
        </Aviso>
      )}
      {(d.avisos ?? []).map(a => (
        <Aviso key={a.clave} tono="aviso" titulo={t(`actualizaciones.falta_${a.clave}`)}>
          {t(`actualizaciones.falta_${a.clave}_d`, { ultimo: a.ultimo ? fmtDateTime(a.ultimo) : '—' })}
        </Aviso>
      ))}

      <Section title={t('actualizaciones.instalada', { version: d.instalada })}
        subtitle={t('actualizaciones.consultado', { fecha: d.consultado_el ? fmtDateTime(d.consultado_el) : '—',
          origen: t(`actualizaciones.origen_${d.origen}`) })}
        actions={<Button size="sm" variant="secondary" icon={<RefreshCw />} loading={refrescar.isPending}
          onClick={() => refrescar.mutate()}>{t('actualizaciones.consultar')}</Button>}>
        <Aviso tono="info">{t(d.ejecutor === 'proceso' ? 'actualizaciones.ejecutor_proceso' : 'actualizaciones.ejecutor_anfitrion')}</Aviso>
      </Section>

      <Section title={t('actualizaciones.publicadas')} subtitle={t('actualizaciones.publicadas_d')}>
        <Tabla etiqueta={t('actualizaciones.publicadas')} columnas={colVersiones} filas={d.publicadas}
          vacio={{ titulo: t('actualizaciones.sin_publicadas') }} />
        {notas && (
          <Section title={t('actualizaciones.notas_de', { version: notas.version })}
            actions={<Button size="sm" variant="ghost" onClick={() => setNotas(null)}>{t('actualizaciones.cerrar')}</Button>}>
            <MarkdownText text={notas.notas} />
          </Section>
        )}
      </Section>

      <Section title={t('actualizaciones.solicitudes')} subtitle={t('actualizaciones.solicitudes_d')}>
        {d.solicitudes.length === 0
          ? <EmptyState compacto title={t('actualizaciones.sin_solicitudes')} />
          : <Tabla etiqueta={t('actualizaciones.solicitudes')} columnas={colSolicitudes} filas={d.solicitudes} />}
      </Section>

      <Section title={t('actualizaciones.historial')}>
        {d.historial.length === 0
          ? <EmptyState compacto title={t('actualizaciones.sin_historial')} />
          : (
            <ul className="actu-historial">
              {d.historial.map(h => (
                <li key={`${h.codigo}-${h.fecha}`}>{`${h.codigo}: ${h.desde} → ${h.hasta} · ${fmtDateTime(h.fecha)}`}</li>
              ))}
            </ul>
          )}
      </Section>
    </div>
  )
}
