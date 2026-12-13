/**
 * Reuniones (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.2): la agenda del cliente (próximas y
 * pasadas, con el resumen, las decisiones y las tareas del acta, nunca la transcripción), «Convertir en petición»
 * para una tarea del acta, reservar una reunión con su equipo en un hueco libre, y sus reservas (cancelables).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, CalendarPlus, CalendarX, ListTodo, Video } from 'lucide-react'
import { AccionesDeFila, Button, EnlaceBoton, Input, Select, Spinner, StatusBadge, Tabla } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalCard, PortalEmpty, PortalPageHeader, PortalSection, PortalTabs } from './PortalUI'
import { CLAVES_PSA, portalServicioAlertasApi } from './portalServicioAlertasApi'
import type { Reserva, Reunion, TareaDelActa } from './portalServicioAlertasApi'

const TONO_DE_RESERVA: Record<string, StatusBadgeKind> = { solicitada: 'warning', confirmada: 'success', cancelada: 'neutral', hecha: 'info' }

function useAvisos() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  return {
    ok: (texto: string) => { toast.success(texto); qc.invalidateQueries({ queryKey: CLAVES_PSA.agenda }) },
    ko: (e: unknown) => toast.error(error(e, t('ps.ag.error'))),
  }
}

function Tareas({ r }: { r: Reunion }) {
  const t = useLang()
  const avisos = useAvisos()
  const pasar = useMutation({
    mutationFn: (a: TareaDelActa) => portalServicioAlertasApi.aPeticion(r.clave, a.clave),
    onSuccess: p => avisos.ok(t('ps.ag.peticion_creada', { codigo: p?.codigo ?? '' })),
    onError: avisos.ko,
  })
  return (
    <Tabla<TareaDelActa> etiqueta={t('ps.ag.tareas')} filas={r.tareas} claveDeFila={a => a.clave}
      vacio={{ icono: <ListTodo />, titulo: t('ps.ag.sin_tareas') }}
      columnas={[
        { key: 'texto', label: t('ps.ag.tarea'), cabeceraDeFila: true },
        { key: 'responsable', label: t('ps.ag.responsable'), render: (_v, a) => a.responsable || '—' },
        { key: 'fecha', label: t('ps.ag.fecha_limite'), render: (_v, a) => (a.fecha && /^\d{4}-\d{2}-\d{2}/.test(a.fecha) ? fmtDate(a.fecha) : a.fecha || '—') },
        { key: 'acciones', label: <span className="u-sr-only">{t('ps.ag.acciones')}</span>, alinear: 'derecha', render: (_v, a) => (
          a.hecha ? <StatusBadge kind="success" caps={false}>{t('ps.ag.tarea_en_marcha')}</StatusBadge>
            : a.pedida ? <StatusBadge kind="info" caps={false}>{t('ps.ag.tarea_pedida')}</StatusBadge>
              : <AccionesDeFila><Button variant="secondary" loading={pasar.isPending && pasar.variables?.clave === a.clave}
                onClick={() => pasar.mutate(a)}>{t('ps.ag.convertir_en_peticion')}</Button></AccionesDeFila>) },
      ]} />
  )
}

function TarjetaDeReunion({ r }: { r: Reunion }) {
  const t = useLang()
  return (
    <PortalCard>
      <div className="u-stack-10">
        <div className="u-row-between">
          <strong>{r.titulo}</strong>
          <span className="u-wrap-8">
            <span className="u-text3-xs">{fmtDateTime(r.fecha)}</span>
            {r.con_acta && <StatusBadge kind="accent" caps={false}>{t('ps.ag.con_acta')}</StatusBadge>}
          </span>
        </div>
        {r.enlace && (
          <AccionesDeFila><EnlaceBoton href={r.enlace} externo size="sm" icon={<Video />}>{t('ps.ag.unirse')}</EnlaceBoton></AccionesDeFila>
        )}
        {r.resumen && <p className="u-text2-sm">{r.resumen}</p>}
        {r.decisiones.length > 0 && (
          <PortalSection title={t('ps.ag.decisiones')}>
            <ul className="u-stack-6">{r.decisiones.map((d, i) => <li key={`${i}-${d}`} className="u-text2-sm">{d}</li>)}</ul>
          </PortalSection>
        )}
        {r.tareas.length > 0 && <Tareas r={r} />}
      </div>
    </PortalCard>
  )
}

function ListaDeReuniones({ filas, vacio }: { filas: Reunion[]; vacio: string }) {
  const t = useLang()
  if (filas.length === 0) return <PortalEmpty icon={CalendarClock} title={vacio} description={t('ps.ag.sin_reuniones_ayuda')} />
  return <div className="u-stack-12">{filas.map(r => <TarjetaDeReunion key={r.clave} r={r} />)}</div>
}

function Reservar() {
  const t = useLang()
  const avisos = useAvisos()
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PSA.huecos, queryFn: portalServicioAlertasApi.huecos })
  const [con, setCon] = useState('')
  const [inicio, setInicio] = useState('')
  const [motivo, setMotivo] = useState('')
  const persona = data.find(p => p.clave === con) ?? data[0]
  const reservar = useMutation({
    mutationFn: () => portalServicioAlertasApi.reservar({ con: persona?.clave ?? '', inicio, motivo: motivo.trim() }),
    onSuccess: () => { avisos.ok(t('ps.ag.reserva_ok')); setInicio(''); setMotivo('') },
    onError: avisos.ko,
  })
  if (isLoading) return <Spinner />
  if (data.length === 0) return <PortalEmpty icon={CalendarPlus} title={t('ps.ag.sin_equipo')} description={t('ps.ag.sin_equipo_ayuda')} />
  const huecos = persona?.huecos ?? []
  return (
    <PortalSection title={t('ps.ag.reservar_titulo')} hint={t('ps.ag.reservar_ayuda', { minutos: persona?.minutos ?? 0 })}>
      <div className="ui-rejilla-campos">
        <Select label={t('ps.ag.con_quien')} required value={persona?.clave ?? ''} onChange={e => { setCon(e.target.value); setInicio('') }}
          options={data.map(p => ({ value: p.clave, label: p.cargo ? `${p.nombre} · ${p.cargo}` : p.nombre }))} />
        <Select label={t('ps.ag.cuando')} required value={inicio} onChange={e => setInicio(e.target.value)} disabled={huecos.length === 0}
          hint={huecos.length === 0 ? t('ps.ag.sin_huecos') : undefined}
          options={[{ value: '', label: t('ps.ag.elige_hueco') }, ...huecos.map(h => ({ value: h, label: fmtDateTime(h) }))]} />
        <Input className="ui-rejilla-campos__ancho" label={t('ps.ag.motivo')} required minLength={2} maxLength={300}
          value={motivo} onChange={e => setMotivo(e.target.value)} />
        <div className="ui-rejilla-campos__accion">
          <Button icon={<CalendarPlus />} disabled={!persona || !inicio || motivo.trim().length < 2} loading={reservar.isPending}
            onClick={() => reservar.mutate()}>{t('ps.ag.reservar')}</Button>
        </div>
      </div>
    </PortalSection>
  )
}

function MisReservas({ filas }: { filas: Reserva[] }) {
  const t = useLang()
  const avisos = useAvisos()
  const cancelar = useMutation({
    mutationFn: (r: Reserva) => portalServicioAlertasApi.cancelarReserva(r.clave),
    onSuccess: () => avisos.ok(t('ps.ag.cancelada_ok')),
    onError: avisos.ko,
  })
  return (
    <PortalSection title={t('ps.ag.mis_reservas')}>
      <Tabla<Reserva> etiqueta={t('ps.ag.mis_reservas')} filas={filas} claveDeFila={r => r.clave}
        vacio={{ icono: <CalendarClock />, titulo: t('ps.ag.sin_reservas'), descripcion: t('ps.ag.sin_reservas_ayuda') }}
        columnas={[
          { key: 'motivo', label: t('ps.ag.motivo'), cabeceraDeFila: true, render: (_v, r) => (
            <span className="u-stack-6"><span>{r.motivo}</span>{r.nota && <span className="u-text3-xs">{r.nota}</span>}</span>) },
          { key: 'con', label: t('ps.ag.con_quien'), render: (_v, r) => r.con || '—' },
          { key: 'inicio', label: t('ps.ag.cuando'), render: (_v, r) => fmtDateTime(r.inicio) },
          { key: 'estado', label: t('ps.ag.estado'), render: (_v, r) => <StatusBadge kind={TONO_DE_RESERVA[r.estado] ?? 'neutral'} caps={false}>{t(`ps.ag.reserva_${r.estado}`)}</StatusBadge> },
          { key: 'acciones', label: <span className="u-sr-only">{t('ps.ag.acciones')}</span>, alinear: 'derecha', render: (_v, r) => (
            r.estado === 'solicitada' || r.estado === 'confirmada'
              ? <AccionesDeFila><Button variant="danger" icon={<CalendarX />} loading={cancelar.isPending && cancelar.variables?.clave === r.clave}
                onClick={() => cancelar.mutate(r)}>{t('ps.ag.cancelar')}</Button></AccionesDeFila>
              : null) },
        ]} />
    </PortalSection>
  )
}

export function PortalReuniones() {
  const t = useLang()
  const [pestana, setPestana] = useState('proximas')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PSA.agenda, queryFn: portalServicioAlertasApi.agenda })
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('ps.ag.titulo')} subtitle={t('ps.ag.subtitulo')} icon={CalendarClock}
        actions={<Button icon={<CalendarPlus />} onClick={() => setPestana('reservar')}>{t('ps.ag.reservar')}</Button>} />
      <PortalTabs ariaLabel={t('ps.ag.titulo')} value={pestana} onChange={setPestana}
        tabs={[
          { id: 'proximas', label: t('ps.ag.pestana_proximas'), badge: data?.proximas.length ?? null },
          { id: 'pasadas', label: t('ps.ag.pestana_pasadas') },
          { id: 'reservar', label: t('ps.ag.pestana_reservar'), badge: data?.reservas.filter(r => r.estado === 'solicitada').length ?? null },
        ]} />
      {isLoading || !data ? <Spinner /> : (
        <>
          {pestana === 'proximas' && <ListaDeReuniones filas={data.proximas} vacio={t('ps.ag.sin_proximas')} />}
          {pestana === 'pasadas' && <ListaDeReuniones filas={data.pasadas} vacio={t('ps.ag.sin_pasadas')} />}
          {pestana === 'reservar' && (
            <div className="u-stack-20">
              <Reservar />
              <MisReservas filas={data.reservas} />
            </div>
          )}
        </>
      )}
    </div>
  )
}
