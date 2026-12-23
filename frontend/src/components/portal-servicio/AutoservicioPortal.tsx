/**
 * Pestañas de `/portal-autoservicio` (PENDIENTE 76, bloque 7; docs/portal/PORTAL_SERVICIO.md §3-§5):
 *
 * - Peticiones del portal (altas y bajas de usuarios, servicios, horas, bolsa, formación): pasar a en curso, hecha
 *   (el servidor la aplica) o rechazada, con nota.
 * - Reservas de agenda pedidas por los clientes: las mías o todas; confirmar (crea la reunión) o cancelar las mías.
 * - Comentarios de los clientes en la documentación compartida: responder.
 * - Modo demostración: entrar en el portal como un cliente de demostración (solo si la empresa lo tiene activo).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarRange, ExternalLink, FileText, Inbox, MessageSquare } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Button, Cargando, Modal, PieDeModal, Section, Segmentado, Select, SelectorDeContexto, StatusBadge, Tabla, Textarea,
} from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_PS, ESTADOS_DE_PETICION, RESOLUCIONES, autoservicioApi } from '../../services/api/portalServicio'
import type { Comentario, Peticion, Reserva, Resolucion } from '../../services/api/portalServicio'
import { EstadoPS, textoCliente, textoPersona, useAvisoDeErrorPS, useEtiquetaPS, useOpcionesPS } from './comun'
import { CLAVE_PISTA_DEL_PORTAL, pistaDelPortal } from '../../pages/portal-client/portalClientContext'

const ABIERTAS = ['pendiente', 'en_curso']

function ResolverPeticion({ peticion, onClose }: { peticion: Peticion; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const op = useOpcionesPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const abierta = ABIERTAS.includes(peticion.estado)
  const [estado, setEstado] = useState<Resolucion>(peticion.estado === 'en_curso' ? 'hecha' : 'en_curso')
  const [nota, setNota] = useState('')
  const resolver = useMutation({
    mutationFn: () => autoservicioApi.resolver(peticion.codigo, estado, nota.trim() || null),
    onSuccess: () => { toast.success(t('portalServicio.peticion_resuelta')); qc.invalidateQueries({ queryKey: [...CLAVES_PS.autoservicio, 'peticiones'] }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={`${peticion.codigo} · ${peticion.titulo ?? e('tipo_pet', peticion.tipo)}`} subtitle={textoCliente(peticion.cliente)}>
      <div className="u-stack-16">
        <dl className="ps-datos">
          <dt>{t('portalServicio.tipo')}</dt><dd>{e('tipo_pet', peticion.tipo)}</dd>
          <dt>{t('portalServicio.estado')}</dt><dd><EstadoPS catalogo="est_pet" valor={peticion.estado} /></dd>
          <dt>{t('portalServicio.solicitante')}</dt><dd>{textoPersona(peticion.solicitante)}</dd>
          {peticion.aprobador && <><dt>{t('portalServicio.aprobada_cliente')}</dt><dd>{`${textoPersona(peticion.aprobador)} · ${fmtDateTime(peticion.aprobada_cliente)}`}</dd></>}
          {peticion.horas != null && <><dt>{t('portalServicio.horas')}</dt><dd>{peticion.horas}</dd></>}
          {peticion.importe != null && <><dt>{t('portalServicio.importe')}</dt><dd>{`${peticion.importe} ${peticion.moneda ?? ''}`.trim()}</dd></>}
          <dt>{t('portalServicio.creada')}</dt><dd>{fmtDateTime(peticion.creada)}</dd>
          {peticion.nota_cliente && <><dt>{t('portalServicio.nota_cliente')}</dt><dd>{peticion.nota_cliente}</dd></>}
          {peticion.nota_equipo && <><dt>{t('portalServicio.nota_equipo')}</dt><dd>{peticion.nota_equipo}</dd></>}
        </dl>
        {abierta && (
          <div className="ui-rejilla-campos">
            <Select label={t('portalServicio.resolver_como')} placeholder={false} value={estado}
              options={op('est_pet', RESOLUCIONES.filter(r => r !== peticion.estado))} onChange={ev => setEstado(ev.target.value as Resolucion)} />
            <Textarea label={t('portalServicio.nota_opcional')} rows={3} maxLength={2000} value={nota} onChange={ev => setNota(ev.target.value)} />
          </div>
        )}
        {abierta && estado === 'hecha' && <Aviso tono="info">{t('portalServicio.hecha_aplica')}</Aviso>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{abierta ? t('common.cancel') : t('portalServicio.cerrar')}</Button>
          {abierta && <Button variant={estado === 'rechazada' ? 'danger' : 'primary'} loading={resolver.isPending} onClick={() => resolver.mutate()}>{t('portalServicio.resolver')}</Button>}
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function PeticionesPortal({ abierta, onAbrir }: { abierta: string | null; onAbrir: (codigo: string | null) => void }) {
  const t = useAppT()
  const e = useEtiquetaPS()
  const op = useOpcionesPS()
  const [estado, setEstado] = useState('')
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.autoservicio, 'peticiones', estado], queryFn: () => autoservicioApi.peticiones({ estado }) })
  const elegida = abierta ? data.find(p => p.codigo === abierta) : undefined
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Select suelto aria-label={t('portalServicio.estado')} placeholder={t('portalServicio.abiertas_y_cerradas')} value={estado}
          options={op('est_pet', ESTADOS_DE_PETICION)} onChange={ev => setEstado(ev.target.value)} />
      </BarraDeFiltros>
      {abierta && !isLoading && !elegida && <Aviso tono="info">{t('portalServicio.peticion_no_esta', { codigo: abierta })}</Aviso>}
      <Tabla<Peticion> etiqueta={t('portalServicio.pestana_peticiones')} filas={data} cargando={isLoading} claveDeFila={p => p.codigo} ordenable
        onFila={p => onAbrir(p.codigo)} vacio={{ icono: <Inbox />, titulo: t('portalServicio.sin_peticiones') }}
        columnas={[
          { key: 'codigo', label: t('portalServicio.codigo'), cabeceraDeFila: true },
          { key: 'tipo', label: t('portalServicio.tipo'), render: (_, p) => e('tipo_pet', p.tipo), valorOrden: p => e('tipo_pet', p.tipo) },
          { key: 'titulo', label: t('portalServicio.titulo'), render: (_, p) => p.titulo ?? '—' },
          { key: 'cliente', label: t('portalServicio.cliente'), render: (_, p) => textoCliente(p.cliente), valorOrden: p => p.cliente?.nombre },
          { key: 'solicitante', label: t('portalServicio.solicitante'), render: (_, p) => textoPersona(p.solicitante), valorOrden: p => p.solicitante?.nombre },
          { key: 'estado', label: t('portalServicio.estado'), render: (_, p) => <EstadoPS catalogo="est_pet" valor={p.estado} /> },
          { key: 'creada', label: t('portalServicio.creada'), render: (_, p) => fmtDateTime(p.creada) },
        ]} />
      {elegida && <ResolverPeticion peticion={elegida} onClose={() => onAbrir(null)} />}
    </div>
  )
}

function DecidirReserva({ reserva, confirmar, onClose }: { reserva: Reserva; confirmar: boolean; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const [nota, setNota] = useState('')
  const decidir = useMutation({
    mutationFn: () => autoservicioApi.decidirReserva(reserva.clave, confirmar, nota.trim() || null),
    onSuccess: () => { toast.success(t(confirmar ? 'portalServicio.reserva_confirmada' : 'portalServicio.reserva_cancelada')); qc.invalidateQueries({ queryKey: [...CLAVES_PS.autoservicio, 'reservas'] }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="sm" title={t(confirmar ? 'portalServicio.confirmar_reserva' : 'portalServicio.cancelar_reserva')}
      subtitle={`${reserva.motivo} · ${fmtDateTime(reserva.inicio)}`}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Textarea label={t('portalServicio.nota_opcional')} rows={3} maxLength={1000} value={nota} onChange={ev => setNota(ev.target.value)} />
        </div>
        {confirmar && <p className="u-hint">{t('portalServicio.confirmar_crea_reunion')}</p>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button variant={confirmar ? 'primary' : 'danger'} loading={decidir.isPending} onClick={() => decidir.mutate()}>
            {t(confirmar ? 'portalServicio.confirmar' : 'portalServicio.cancelar_cita')}
          </Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Todo lo de una reserva (PENDIENTE 88). */
function DetalleDeReserva({ reserva: r, onClose }: { reserva: Reserva; onClose: () => void }) {
  const t = useAppT()
  return (
    <Modal open onClose={onClose} title={r.motivo}>
      <DatosDeFicha datos={[
        { clave: 'inicio', etiqueta: t('alm88.empieza'), valor: fmtDateTime(r.inicio) },
        { clave: 'fin', etiqueta: t('alm88.termina'), valor: r.fin ? fmtDateTime(r.fin) : '—' },
        { clave: 'estado', etiqueta: t('portalServicio.estado'), valor: <EstadoPS catalogo="est_res" valor={r.estado} /> },
        { clave: 'cliente', etiqueta: t('portalServicio.cliente'), valor: textoCliente(r.cliente) },
        { clave: 'solicitante', etiqueta: t('portalServicio.solicitante'), valor: textoPersona(r.solicitante) },
        { clave: 'con', etiqueta: t('portalServicio.con_quien'), valor: r.con ?? '—' },
        { clave: 'nota', etiqueta: t('portalServicio.nota'), valor: r.nota || '—' },
        ...(r.con_reunion ? [{ clave: 'reunion', etiqueta: t('portalServicio.con_reunion'), valor: t('alm.contracts_yes') }] : []),
      ]} />
    </Modal>
  )
}

export function ReservasPortal() {
  const t = useAppT()
  const [todas, setTodas] = useState(false)
  const [detalle, setDetalle] = useState<Reserva | null>(null)
  const [decision, setDecision] = useState<{ reserva: Reserva; confirmar: boolean } | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.autoservicio, 'reservas', todas], queryFn: () => autoservicioApi.reservas(todas) })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <Segmentado aria-label={t('portalServicio.pestana_agenda')} valor={todas ? 'todas' : 'mias'} onChange={v => setTodas(v === 'todas')}
          opciones={[{ valor: 'mias', etiqueta: t('portalServicio.mis_reservas') }, { valor: 'todas', etiqueta: t('portalServicio.todas_las_reservas') }]} />
      </BarraDeFiltros>
      <Tabla<Reserva> etiqueta={t('portalServicio.pestana_agenda')} filas={data} cargando={isLoading} claveDeFila={r => r.clave} ordenable onFila={setDetalle}
        vacio={{ icono: <CalendarRange />, titulo: t('portalServicio.sin_reservas') }}
        columnas={[
          { key: 'inicio', label: t('portalServicio.cuando'), cabeceraDeFila: true, render: (_, r) => fmtDateTime(r.inicio) },
          { key: 'motivo', label: t('portalServicio.motivo') },
          { key: 'cliente', label: t('portalServicio.cliente'), render: (_, r) => textoCliente(r.cliente), valorOrden: r => r.cliente?.nombre },
          { key: 'solicitante', label: t('portalServicio.solicitante'), render: (_, r) => textoPersona(r.solicitante), valorOrden: r => r.solicitante?.nombre },
          ...(todas ? [{ key: 'con', label: t('portalServicio.con_quien'), render: (_: never, r: Reserva) => r.con ?? '—' }] : []),
          { key: 'estado', label: t('portalServicio.estado'), render: (_, r) => <EstadoPS catalogo="est_res" valor={r.estado} /> },
          { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('portalServicio.acciones')}</span>, render: (_, r) => (r.estado === 'solicitada' && r.mia
            ? <div className="u-wrap-6">
                <Button size="sm" onClick={() => setDecision({ reserva: r, confirmar: true })}>{t('portalServicio.confirmar')}</Button>
                <Button size="sm" variant="ghost" onClick={() => setDecision({ reserva: r, confirmar: false })}>{t('portalServicio.cancelar_cita')}</Button>
              </div>
            : r.con_reunion ? <StatusBadge kind="success" caps={false}>{t('portalServicio.con_reunion')}</StatusBadge> : null) },
        ]} />
      {detalle && <DetalleDeReserva reserva={detalle} onClose={() => setDetalle(null)} />}
      {decision && <DecidirReserva reserva={decision.reserva} confirmar={decision.confirmar} onClose={() => setDecision(null)} />}
    </div>
  )
}

function Responder({ comentario, onClose }: { comentario: Comentario; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const [texto, setTexto] = useState('')
  const responder = useMutation({
    mutationFn: () => autoservicioApi.responder(comentario.documento_clave, texto.trim()),
    onSuccess: () => { toast.success(t('portalServicio.respuesta_enviada')); qc.invalidateQueries({ queryKey: [...CLAVES_PS.autoservicio, 'comentarios'] }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('portalServicio.responder_en', { documento: comentario.documento ?? t('portalServicio.documento') })}
      subtitle={textoCliente(comentario.cliente)}>
      <div className="u-stack-16">
        <blockquote className="ps-texto">{comentario.texto}</blockquote>
        <div className="ui-rejilla-campos">
          <Textarea label={t('portalServicio.respuesta')} required rows={4} maxLength={4000} value={texto} onChange={ev => setTexto(ev.target.value)} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={responder.isPending} disabled={!texto.trim()} onClick={() => responder.mutate()}>{t('portalServicio.responder')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function ComentariosPortal() {
  const t = useAppT()
  const [responder, setResponder] = useState<Comentario | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.autoservicio, 'comentarios'], queryFn: autoservicioApi.comentarios })
  return (
    <>
      <Tabla<Comentario> etiqueta={t('portalServicio.pestana_comentarios')} filas={data} cargando={isLoading} claveDeFila={c => c.clave} ordenable
        vacio={{ icono: <MessageSquare />, titulo: t('portalServicio.sin_comentarios') }}
        columnas={[
          { key: 'fecha', label: t('portalServicio.cuando'), render: (_, c) => fmtDateTime(c.fecha) },
          { key: 'documento', label: t('portalServicio.documento'), cabeceraDeFila: true, render: (_, c) => c.documento ?? '—' },
          { key: 'cliente', label: t('portalServicio.cliente'), render: (_, c) => textoCliente(c.cliente), valorOrden: c => c.cliente?.nombre },
          { key: 'autor', label: t('portalServicio.autor'), render: (_, c) => (
            <span className="u-wrap-center-8">{c.autor ?? '—'}{c.del_equipo && <StatusBadge kind="accent" caps={false}>{t('portalServicio.del_equipo')}</StatusBadge>}</span>) },
          { key: 'texto', label: t('portalServicio.comentario'), sortable: false },
          { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('portalServicio.acciones')}</span>, render: (_, c) => (!c.del_equipo
            ? <Button size="sm" variant="secondary" icon={<FileText />} onClick={() => setResponder(c)}>{t('portalServicio.responder')}</Button> : null) },
        ]} />
      {responder && <Responder comentario={responder} onClose={() => setResponder(null)} />}
    </>
  )
}

/** Pista que el portal lee al abrir para saber que hay sesión (la sesión es la cookie que pone el servidor). */
function guardarPistaDelPortal(cliente: Record<string, unknown>) {
  try {
    localStorage.setItem(CLAVE_PISTA_DEL_PORTAL, pistaDelPortal(cliente))
    if (typeof cliente.language === 'string' && cliente.language) localStorage.setItem('portal_lang', cliente.language)
  } catch { /* accesorio: sin almacenamiento, el portal pide entrar de nuevo */ }
}

export function DemoPortal() {
  const t = useAppT()
  const toast = useToast()
  const [cliente, setCliente] = useState('')
  const { data, isLoading } = useQuery({ queryKey: [...CLAVES_PS.autoservicio, 'demo'], queryFn: autoservicioApi.demo })
  const entrar = useMutation({
    mutationFn: () => autoservicioApi.entrarEnDemo(cliente),
    onSuccess: r => {
      guardarPistaDelPortal(r.client)
      window.open('/portal', '_blank', 'noopener')
      toast.success(t('portalServicio.demo_abierta'))
    },
    onError: err => toast.error(extractErr(err, t('portalServicio.error'))),
  })
  if (isLoading || !data) return <Cargando />
  return (
    <Section title={t('portalServicio.pestana_demo')} subtitle={t('portalServicio.demo_ayuda')}>
      {!data.activo
        ? <Aviso tono="info">{t('portalServicio.demo_apagado')}</Aviso>
        : (
          <div className="u-stack-16">
            <SelectorDeContexto>
              <Select label={t('portalServicio.cliente')} required placeholder={t('portalServicio.elige_cliente')} value={cliente}
                options={data.clientes.map(c => ({ value: c.valor, label: c.codigo ? `${c.codigo} · ${c.nombre}` : c.nombre }))}
                onChange={ev => setCliente(ev.target.value)} />
            </SelectorDeContexto>
            <p className="u-hint">{t('portalServicio.demo_aviso')}</p>
            <div>
              <Button icon={<ExternalLink />} loading={entrar.isPending} disabled={!cliente} onClick={() => entrar.mutate()}>{t('portalServicio.entrar_como_cliente')}</Button>
            </div>
          </div>
        )}
    </Section>
  )
}
