/**
 * Pestaña «Portal del cliente» de `/fde` (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md §10): lo que el equipo hace para
 * el portal de valor de la cuenta.
 *
 * - Informes ejecutivos: el borrador de cada mes (lo prepara la tarea mensual o a mano), su texto (IA del catálogo o
 *   plantilla) que el FDE corrige, la vista previa en PDF, publicar (portal ya; correo a la hora programada) y retirar.
 * - Aprobaciones: pedir al cliente que apruebe con firma (motor de aprobaciones común, paso del cliente) y retirar.
 * - Lo que ve el cliente: mantenimientos anunciados, riesgos visibles con su texto de negocio y demos de entregas.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, Download, Eye, FileBarChart, PenLine, Plus, Send, ShieldAlert, Undo2, Video } from 'lucide-react'
import {
  AccionesDeFila, BarraDeFiltros, Button, CampoFecha, EmptyState, Input, Modal, PieDeModal, ProjectSelect, Segmentado,
  Select, Spinner, StatusBadge, Switch, Tabla, Textarea,
} from '../ui'
import type { StatusBadgeKind } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtDate, fmtDateTime } from '../../utils/helpers'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { CLAVES_PVE, IMPACTOS, TIPOS_DE_APROBACION, portalValorEquipoApi } from '../../services/api/portalValorEquipo'
import type { AprobacionDelEquipo, InformeDelEquipo, MantenimientoDelEquipo, MantenimientoIn, VistaDeCuenta } from '../../services/api/portalValorEquipo'
import { SelectorDeCuenta, useAvisoDeError } from './comun'

const TONO: Record<string, StatusBadgeKind> = {
  borrador: 'neutral', publicado: 'success', retirado: 'neutral', pendiente: 'warning', aprobada: 'success', rechazada: 'danger', retirada: 'neutral',
}
/** Los mantenimientos son instantes: se editan en la zona del navegador. */
const ZONA = Intl.DateTimeFormat().resolvedOptions().timeZone
const mesDe = (periodo: string) => { const [a, m] = periodo.split('-'); return m && a ? `${m}/${a}` : periodo }
function ultimosMeses(n: number): string[] {
  const hoy = new Date()
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(hoy.getFullYear(), hoy.getMonth() - 1 - i, 1)
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
  })
}

function Estado({ valor }: { valor: string }) {
  const t = useAppT()
  return <StatusBadge kind={TONO[valor] ?? 'neutral'} caps={false}>{t(`pve.estado_${valor}`)}</StatusBadge>
}

// ── Informes ─────────────────────────────────────────────────────────────────
function DetalleDeInforme({ codigo, onClose }: { codigo: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: CLAVES_PVE.informe(codigo), queryFn: () => portalValorEquipoApi.informe(codigo) })
  const [texto, setTexto] = useState<string | null>(null)
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['portal-valor-equipo'] }) }
  const guardar = useMutation({ mutationFn: () => portalValorEquipoApi.texto(codigo, texto ?? ''), onSuccess: () => { toast.success(t('pve.guardado')); refrescar() }, onError: aviso })
  const publicar = useMutation({ mutationFn: () => portalValorEquipoApi.publicar(codigo), onSuccess: () => { toast.success(t('pve.publicado_ok')); refrescar(); onClose() }, onError: aviso })
  const retirar = useMutation({ mutationFn: () => portalValorEquipoApi.retirar(codigo), onSuccess: () => { toast.success(t('pve.retirado_ok')); refrescar(); onClose() }, onError: aviso })
  const previa = async () => { try { downloadBlob(await portalValorEquipoApi.pdf(codigo), `${codigo}.pdf`) } catch (e) { aviso(e) } }
  const actual = texto ?? data?.texto ?? ''
  const borrador = data?.estado === 'borrador'
  return (
    <Modal open onClose={onClose} size="lg" title={data ? `${data.codigo} · ${mesDe(data.periodo)}` : codigo}
      subtitle={data ? t('pve.redactado_con', { motor: t(`pve.motor_${data.motor ?? 'plantilla'}`) }) : undefined} cambiosSinGuardar={texto !== null && texto !== data?.texto}>
      {!data ? <Spinner /> : (
        <div className="u-stack-16">
          <div className="u-wrap-8"><Estado valor={data.estado} />
            {data.publicado_at && <span className="u-text3-xs">{t('pve.publicado_el', { fecha: fmtDateTime(data.publicado_at) })}</span>}
            {data.enviado_at && <span className="u-text3-xs">{t('pve.enviado_a', { n: data.enviados, fecha: fmtDateTime(data.enviado_at) })}</span>}
          </div>
          <div className="ui-rejilla-campos">
            <Textarea className="ui-rejilla-campos__ancho" label={t('pve.texto_del_informe')} rows={12} maxLength={20000} readOnly={!borrador}
              value={actual} onChange={e => setTexto(e.target.value)} hint={borrador ? t('pve.texto_ayuda') : t('pve.texto_solo_borrador')} />
          </div>
          <PieDeModal>
            <Button variant="secondary" icon={<Eye />} onClick={previa}>{t('pve.vista_previa')}</Button>
            {borrador && <Button variant="secondary" loading={guardar.isPending} disabled={texto === null || !actual.trim()} onClick={() => guardar.mutate()}>{t('pve.guardar')}</Button>}
            {borrador && <Button icon={<Send />} loading={publicar.isPending} disabled={texto !== null && texto !== data.texto} onClick={() => publicar.mutate()}>{t('pve.publicar')}</Button>}
            {data.estado === 'publicado' && <Button variant="danger" icon={<Undo2 />} loading={retirar.isPending} onClick={() => retirar.mutate()}>{t('pve.retirar')}</Button>}
          </PieDeModal>
        </div>
      )}
    </Modal>
  )
}

function Informes({ cuenta }: { cuenta: string }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const meses = ultimosMeses(12)
  const [periodo, setPeriodo] = useState(meses[0])
  const [abierto, setAbierto] = useState<string | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PVE.informes(cuenta), queryFn: () => portalValorEquipoApi.informes(cuenta) })
  const preparar = useMutation({
    mutationFn: () => portalValorEquipoApi.generar(cuenta, periodo),
    onSuccess: r => { toast.success(t('pve.borrador_preparado')); qc.invalidateQueries({ queryKey: ['portal-valor-equipo'] }); setAbierto(r.codigo) },
    onError: aviso,
  })
  return (
    <div className="u-stack-12">
      <div className="ui-rejilla-campos ui-rejilla-campos--con-accion">
        <Select label={t('pve.mes')} placeholder={false} value={periodo} onChange={e => setPeriodo(e.target.value)} options={meses.map(m => ({ value: m, label: mesDe(m) }))} />
        <div className="ui-rejilla-campos__accion">
          <Button icon={<FileBarChart />} loading={preparar.isPending} onClick={() => preparar.mutate()}>{t('pve.preparar_borrador')}</Button>
        </div>
      </div>
      <Tabla<InformeDelEquipo> etiqueta={t('pve.informes')} filas={data} cargando={isLoading} claveDeFila={i => i.codigo} onFila={i => setAbierto(i.codigo)}
        vacio={{ icono: <FileBarChart />, titulo: t('pve.sin_informes') }}
        columnas={[
          { key: 'periodo', label: t('pve.informe'), cabeceraDeFila: true, render: (_v, i) => `${i.codigo} · ${mesDe(i.periodo)}` },
          { key: 'estado', label: t('pve.estado'), render: (_v, i) => <Estado valor={i.estado} /> },
          { key: 'motor', label: t('pve.redaccion'), render: (_v, i) => t(`pve.motor_${i.motor ?? 'plantilla'}`) },
          { key: 'publicado_at', label: t('pve.publicado'), render: (_v, i) => fmtDateTime(i.publicado_at) },
          { key: 'enviados', label: t('pve.enviados'), alinear: 'derecha', render: (_v, i) => (i.enviado_at ? i.enviados : '—') },
        ]} />
      {abierto && <DetalleDeInforme key={abierto} codigo={abierto} onClose={() => setAbierto(null)} />}
    </div>
  )
}

// ── Aprobaciones ─────────────────────────────────────────────────────────────
function PedirAprobacion({ cuenta, onClose }: { cuenta: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const [proyectoId, setProyectoId] = useState('')
  const [f, setF] = useState({ proyecto: '', tipo: 'presupuesto', titulo: '', descripcion: '', importe: '', fecha_limite: '' })
  const poner = (p: Partial<typeof f>) => setF(x => ({ ...x, ...p }))
  const pedir = useMutation({
    mutationFn: () => portalValorEquipoApi.pedir({
      client_id: cuenta, proyecto: f.proyecto || null, tipo: f.tipo, titulo: f.titulo.trim(), descripcion: f.descripcion.trim() || null,
      importe: f.importe.trim() ? Number(f.importe) : null, moneda: f.importe.trim() ? moneda.moneda : null, fecha_limite: f.fecha_limite || null,
    }),
    onSuccess: () => { toast.success(t('pve.aprobacion_pedida')); qc.invalidateQueries({ queryKey: ['portal-valor-equipo'] }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="lg" title={t('pve.pedir_aprobacion')} subtitle={t('pve.pedir_aprobacion_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Select label={t('pve.tipo')} placeholder={false} value={f.tipo} onChange={e => poner({ tipo: e.target.value })}
            options={TIPOS_DE_APROBACION.map(x => ({ value: x, label: t(`pve.tipo_${x}`) }))} />
          <ProjectSelect label={t('pve.proyecto')} value={proyectoId} onChange={(id, p) => { setProyectoId(id); poner({ proyecto: p?.code ?? '' }) }} />
          <Input className="ui-rejilla-campos__ancho" label={t('pve.titulo')} required minLength={3} maxLength={255} value={f.titulo} onChange={e => poner({ titulo: e.target.value })} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('pve.descripcion')} rows={4} maxLength={10000} value={f.descripcion} onChange={e => poner({ descripcion: e.target.value })} />
          <Input label={t('pve.importe', { moneda: moneda.simbolo })} type="number" min={0} value={f.importe} onChange={e => poner({ importe: e.target.value })} />
          <CampoFecha label={t('pve.fecha_limite')} value={f.fecha_limite} onChange={v => poner({ fecha_limite: v })} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pve.cancelar')}</Button>
          <Button icon={<Send />} loading={pedir.isPending} disabled={f.titulo.trim().length < 3} onClick={() => pedir.mutate()}>{t('pve.enviar_al_cliente')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** La solicitud entera, tal y como se le mandó al cliente, con su respuesta. */
function FichaDeAprobacion({ a, onClose }: { a: AprobacionDelEquipo; onClose: () => void }) {
  const t = useAppT()
  const moneda = useFormatoMoneda()
  return (
    <Modal open onClose={onClose} size="md" title={`${a.codigo} · ${a.titulo}`}>
      <div className="u-stack-16">
        <DatosDeFicha datos={[
          { clave: 'estado', etiqueta: t('pve.estado'), valor: <Estado valor={a.estado} /> },
          { clave: 'tipo', etiqueta: t('pve.tipo'), valor: t(`pve.tipo_${a.tipo}`) },
          { clave: 'proyecto', etiqueta: t('pve.proyecto'), valor: a.proyecto ? `${a.proyecto.codigo} · ${a.proyecto.nombre}` : '—' },
          { clave: 'importe', etiqueta: t('pve.importe_col'), valor: a.importe == null ? '—' : moneda(a.importe, { moneda: a.moneda }) },
          { clave: 'limite', etiqueta: t('pve.fecha_limite'), valor: fmtDate(a.fecha_limite) },
          { clave: 'firma', etiqueta: t('pve.firma'), valor: a.firma?.nombre ? `${a.firma.nombre} · ${fmtDateTime(a.decidida)}` : '—' },
        ]} />
        <SeccionDeFicha titulo={t('pve.descripcion')}><p className="ds-ficha__texto">{a.descripcion || '—'}</p></SeccionDeFicha>
        {a.nota && <SeccionDeFicha titulo={t('pve.nota')}><p className="ds-ficha__texto">{a.nota}</p></SeccionDeFicha>}
      </div>
    </Modal>
  )
}

function Aprobaciones({ cuenta }: { cuenta: string }) {
  const t = useAppT()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const moneda = useFormatoMoneda()
  const [nueva, setNueva] = useState(false)
  const [idAbierta, abrir, cerrar] = useFichaEnUrl('aprobacion')
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PVE.aprobaciones(cuenta), queryFn: () => portalValorEquipoApi.aprobaciones(cuenta) })
  const abierta = data.find(a => a.id === idAbierta)
  const retirar = useMutation({ mutationFn: (codigo: string) => portalValorEquipoApi.retirarAprobacion(codigo), onSuccess: () => qc.invalidateQueries({ queryKey: ['portal-valor-equipo'] }), onError: aviso })
  return (
    <div className="u-stack-12">
      <div className="u-row-end"><Button icon={<Plus />} onClick={() => setNueva(true)}>{t('pve.pedir_aprobacion')}</Button></div>
      <Tabla<AprobacionDelEquipo> etiqueta={t('pve.aprobaciones')} filas={data} cargando={isLoading} claveDeFila={a => a.codigo} onFila={a => abrir(a.id)}
        vacio={{ icono: <PenLine />, titulo: t('pve.sin_aprobaciones') }}
        columnas={[
          { key: 'titulo', label: t('pve.solicitud'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo} · ${a.titulo}` },
          { key: 'tipo', label: t('pve.tipo'), render: (_v, a) => t(`pve.tipo_${a.tipo}`) },
          { key: 'proyecto', label: t('pve.proyecto'), render: (_v, a) => (a.proyecto ? `${a.proyecto.codigo} · ${a.proyecto.nombre}` : '—') },
          { key: 'importe', label: t('pve.importe_col'), alinear: 'derecha', render: (_v, a) => (a.importe == null ? '—' : moneda(a.importe, { moneda: a.moneda })) },
          { key: 'estado', label: t('pve.estado'), render: (_v, a) => <Estado valor={a.estado} /> },
          { key: 'firma', label: t('pve.firma'), render: (_v, a) => (a.firma?.nombre ? `${a.firma.nombre}${a.firma.cargo ? ` · ${a.firma.cargo}` : ''} · ${fmtDateTime(a.decidida)}` : '—') },
          { key: 'acciones', label: <span className="u-sr-only">{t('pve.acciones')}</span>, alinear: 'derecha', render: (_v, a) => (a.estado === 'pendiente' ? (
            <AccionesDeFila><Button variant="secondary" icon={<Undo2 />} loading={retirar.isPending && retirar.variables === a.codigo} onClick={() => retirar.mutate(a.codigo)}>{t('pve.retirar')}</Button></AccionesDeFila>
          ) : null) },
        ]} />
      {nueva && <PedirAprobacion cuenta={cuenta} onClose={() => setNueva(false)} />}
      {abierta && <FichaDeAprobacion a={abierta} onClose={cerrar} />}
    </div>
  )
}

// ── Lo que ve el cliente ─────────────────────────────────────────────────────
function FormularioDeMantenimiento({ cuenta, vista, m, onClose }: { cuenta: string; vista: VistaDeCuenta; m: MantenimientoDelEquipo | null; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [f, setF] = useState<MantenimientoIn>({
    nombre: m?.nombre ?? '', inicio: m?.inicio ?? '', fin: m?.fin ?? '', despliegue: m?.despliegue_codigo ?? '',
    impacto: m?.impacto ?? 'sin_corte', nota: m?.nota ?? '', visible: m?.visible ?? true,
  })
  const poner = (p: Partial<MantenimientoIn>) => setF(x => ({ ...x, ...p }))
  const guardar = useMutation({
    mutationFn: () => {
      const d = { ...f, nombre: f.nombre.trim(), despliegue: f.despliegue || null, nota: f.nota?.trim() || null }
      return m ? portalValorEquipoApi.cambiarMantenimiento(cuenta, m.id, d) : portalValorEquipoApi.crearMantenimiento(cuenta, d)
    },
    onSuccess: () => { toast.success(t('pve.guardado')); qc.invalidateQueries({ queryKey: CLAVES_PVE.cuenta(cuenta) }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="lg" title={m ? m.nombre : t('pve.anunciar_mantenimiento')} subtitle={t('pve.mantenimiento_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input className="ui-rejilla-campos__ancho" label={t('pve.nombre')} required minLength={3} maxLength={255} value={f.nombre} onChange={e => poner({ nombre: e.target.value })} />
          <CampoFecha modo="fechaHora" zona={ZONA} label={t('pve.inicio')} required value={f.inicio} onChange={v => poner({ inicio: v })} />
          <CampoFecha modo="fechaHora" zona={ZONA} label={t('pve.fin')} required value={f.fin} onChange={v => poner({ fin: v })} />
          <Select label={t('pve.despliegue')} placeholder={t('pve.toda_la_cuenta')} value={f.despliegue ?? ''} onChange={e => poner({ despliegue: e.target.value })}
            options={vista.despliegues.map(d => ({ value: d.codigo, label: `${d.codigo} · ${d.nombre}` }))} />
          <Select label={t('pve.impacto')} placeholder={false} value={f.impacto ?? 'sin_corte'} onChange={e => poner({ impacto: e.target.value })}
            options={IMPACTOS.map(x => ({ value: x, label: t(`pve.impacto_${x}`) }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('pve.nota_para_el_cliente')} rows={3} maxLength={4000} value={f.nota ?? ''} onChange={e => poner({ nota: e.target.value })} />
          <Switch checked={f.visible} onChange={v => poner({ visible: v })} label={t('pve.visible_en_portal')} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pve.cancelar')}</Button>
          <Button loading={guardar.isPending} disabled={f.nombre.trim().length < 3 || !f.inicio || !f.fin} onClick={() => guardar.mutate()}>{t('pve.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

type Riesgo = VistaDeCuenta['riesgos'][number]
type Entrega = VistaDeCuenta['entregas'][number]

function TextoParaElCliente({ titulo, etiqueta, inicial, tipo, onGuardar, onClose, cargando }: {
  titulo: string; etiqueta: string; inicial: string; tipo: 'texto' | 'url'; onGuardar: (v: string) => void; onClose: () => void; cargando: boolean
}) {
  const t = useAppT()
  const [v, setV] = useState(inicial)
  return (
    <Modal open onClose={onClose} size="md" title={titulo}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          {tipo === 'texto'
            ? <Textarea className="ui-rejilla-campos__ancho" label={etiqueta} rows={4} maxLength={4000} value={v} onChange={e => setV(e.target.value)} hint={t('pve.riesgo_texto_ayuda')} />
            : <Input className="ui-rejilla-campos__ancho" label={etiqueta} type="url" maxLength={500} value={v} onChange={e => setV(e.target.value)} hint={t('pve.demo_ayuda')} />}
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('pve.cancelar')}</Button>
          <Button loading={cargando} onClick={() => onGuardar(v.trim())}>{t('pve.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function LoQueVeElCliente({ cuenta }: { cuenta: string }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PVE.cuenta(cuenta), queryFn: () => portalValorEquipoApi.cuenta(cuenta) })
  const [mant, setMant] = useState<MantenimientoDelEquipo | 'nuevo' | null>(null)
  const [riesgo, setRiesgo] = useState<Riesgo | null>(null)
  const [entrega, setEntrega] = useState<Entrega | null>(null)
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_PVE.cuenta(cuenta) })
  const cambiarRiesgo = useMutation({
    mutationFn: (d: { r: Riesgo; visible: boolean; texto?: string | null }) => portalValorEquipoApi.riesgo(cuenta, {
      proyecto: d.r.proyecto?.codigo ?? '', codigo: d.r.codigo, visible: d.visible, descripcion_cliente: d.texto ?? d.r.descripcion_cliente }),
    onSuccess: () => { toast.success(t('pve.guardado')); refrescar(); setRiesgo(null) },
    onError: aviso,
  })
  const cambiarDemo = useMutation({
    mutationFn: (d: { e: Entrega; url: string }) => portalValorEquipoApi.demo(cuenta, { proyecto: d.e.proyecto?.codigo ?? '', codigo: d.e.codigo, demo_url: d.url || null }),
    onSuccess: () => { toast.success(t('pve.guardado')); refrescar(); setEntrega(null) },
    onError: aviso,
  })
  if (isLoading || !data) return <Spinner />
  return (
    <div className="u-stack-20">
      <section className="u-stack-12" aria-label={t('pve.mantenimientos')}>
        <div className="u-row-between"><h3 className="ds-eyebrow">{t('pve.mantenimientos')}</h3>
          <Button icon={<Plus />} onClick={() => setMant('nuevo')}>{t('pve.anunciar_mantenimiento')}</Button></div>
        <Tabla<MantenimientoDelEquipo> etiqueta={t('pve.mantenimientos')} filas={data.mantenimientos} claveDeFila={m => m.id} onFila={m => setMant(m)}
          vacio={{ icono: <CalendarClock />, titulo: t('pve.sin_mantenimientos') }}
          columnas={[
            { key: 'nombre', label: t('pve.nombre'), cabeceraDeFila: true },
            { key: 'inicio', label: t('pve.inicio'), render: (_v, m) => fmtDateTime(m.inicio) },
            { key: 'fin', label: t('pve.fin'), render: (_v, m) => fmtDateTime(m.fin) },
            { key: 'despliegue', label: t('pve.despliegue'), render: (_v, m) => m.despliegue ?? t('pve.toda_la_cuenta') },
            { key: 'impacto', label: t('pve.impacto'), render: (_v, m) => (m.impacto ? t(`pve.impacto_${m.impacto}`) : '—') },
            { key: 'visible', label: t('pve.en_portal'), render: (_v, m) => t(m.visible ? 'pve.si' : 'pve.no') },
          ]} />
      </section>
      <section className="u-stack-12" aria-label={t('pve.riesgos')}>
        <h3 className="ds-eyebrow">{t('pve.riesgos')}</h3>
        <Tabla<Riesgo> etiqueta={t('pve.riesgos')} filas={data.riesgos} claveDeFila={r => `${r.proyecto?.codigo}-${r.codigo}`}
          vacio={{ icono: <ShieldAlert />, titulo: t('pve.sin_riesgos') }}
          columnas={[
            { key: 'titulo', label: t('pve.riesgo'), cabeceraDeFila: true, render: (_v, r) => `${r.codigo} · ${r.titulo}` },
            { key: 'proyecto', label: t('pve.proyecto'), render: (_v, r) => (r.proyecto ? `${r.proyecto.codigo} · ${r.proyecto.nombre}` : '—') },
            { key: 'nivel', label: t('pve.nivel'), render: (_v, r) => t(`pve.nivel_${r.nivel}`) },
            { key: 'descripcion_cliente', label: t('pve.texto_para_el_cliente'), render: (_v, r) => r.descripcion_cliente || <span className="u-text3">{t('pve.sin_texto')}</span> },
            { key: 'visible', label: t('pve.en_portal'), render: (_v, r) => (
              <Switch checked={r.visible} aria-label={t('pve.ensenar_riesgo', { codigo: r.codigo })}
                onChange={v => (v && !r.descripcion_cliente ? setRiesgo(r) : cambiarRiesgo.mutate({ r, visible: v }))} />) },
            { key: 'acciones', label: <span className="u-sr-only">{t('pve.acciones')}</span>, alinear: 'derecha', render: (_v, r) => (
              <AccionesDeFila><Button variant="secondary" icon={<PenLine />} onClick={() => setRiesgo(r)}>{t('pve.editar_texto')}</Button></AccionesDeFila>) },
          ]} />
      </section>
      <section className="u-stack-12" aria-label={t('pve.demos')}>
        <h3 className="ds-eyebrow">{t('pve.demos')}</h3>
        <Tabla<Entrega> etiqueta={t('pve.demos')} filas={data.entregas} claveDeFila={e => `${e.proyecto?.codigo}-${e.codigo}`}
          vacio={{ icono: <Video />, titulo: t('pve.sin_entregas') }}
          columnas={[
            { key: 'nombre', label: t('pve.entrega'), cabeceraDeFila: true, render: (_v, e) => `${e.codigo} · ${e.nombre}` },
            { key: 'proyecto', label: t('pve.proyecto'), render: (_v, e) => (e.proyecto ? `${e.proyecto.codigo} · ${e.proyecto.nombre}` : '—') },
            { key: 'fecha', label: t('pve.fecha'), render: (_v, e) => fmtDate(e.fecha) },
            { key: 'demo_url', label: t('pve.demo'), render: (_v, e) => e.demo_url ?? '—' },
            { key: 'acciones', label: <span className="u-sr-only">{t('pve.acciones')}</span>, alinear: 'derecha', render: (_v, e) => (
              <AccionesDeFila><Button variant="secondary" icon={<Video />} onClick={() => setEntrega(e)}>{t('pve.poner_demo')}</Button></AccionesDeFila>) },
          ]} />
      </section>
      {mant && <FormularioDeMantenimiento cuenta={cuenta} vista={data} m={mant === 'nuevo' ? null : mant} onClose={() => setMant(null)} />}
      {riesgo && <TextoParaElCliente titulo={`${riesgo.codigo} · ${riesgo.titulo}`} etiqueta={t('pve.texto_para_el_cliente')} tipo="texto"
        inicial={riesgo.descripcion_cliente ?? ''} cargando={cambiarRiesgo.isPending} onClose={() => setRiesgo(null)}
        onGuardar={v => cambiarRiesgo.mutate({ r: riesgo, visible: !!v, texto: v || null })} />}
      {entrega && <TextoParaElCliente titulo={`${entrega.codigo} · ${entrega.nombre}`} etiqueta={t('pve.demo')} tipo="url"
        inicial={entrega.demo_url ?? ''} cargando={cambiarDemo.isPending} onClose={() => setEntrega(null)}
        onGuardar={v => cambiarDemo.mutate({ e: entrega, url: v })} />}
    </div>
  )
}

const VISTAS = ['informes', 'aprobaciones', 'cliente'] as const

export default function PortalFde({ cuenta, onCuenta }: { cuenta: string; onCuenta: (clientId: string) => void }) {
  const t = useAppT()
  const [aprobacion] = useFichaEnUrl('aprobacion')
  const [vista, setVista] = useState<typeof VISTAS[number]>(aprobacion ? 'aprobaciones' : 'informes')
  return (
    <div className="u-stack-16">
      <BarraDeFiltros>
        <SelectorDeCuenta suelto valor={cuenta} onChange={onCuenta} />
        <Segmentado aria-label={t('fde.pestana_portal')} valor={vista} onChange={v => setVista(v as typeof VISTAS[number])}
          opciones={VISTAS.map(v => ({ valor: v, etiqueta: t(`pve.vista_${v}`) }))} />
      </BarraDeFiltros>
      {!cuenta && !(aprobacion && vista === 'aprobaciones') ? <EmptyState icon={<Download />} title={t('fde.elige_cuenta')} description={t('pve.elige_cuenta')} />
        : vista === 'informes' ? <Informes cuenta={cuenta} />
          : vista === 'aprobaciones' ? <Aprobaciones cuenta={cuenta} /> : <LoQueVeElCliente cuenta={cuenta} />}
    </div>
  )
}
