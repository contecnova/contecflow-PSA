/**
 * Autoservicio del portal (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.4): los usuarios de mi empresa
 * con sus papeles (el administrador los da y los quita) y si entran con SSO; las peticiones (alta y baja de usuarios,
 * un servicio del catálogo con precio y plazo, horas o una bolsa de horas, formación) con su estado, la aprobación
 * interna (otro administrador, nunca quien la pidió) y la cancelación de las mías; y la adopción del portal en mi
 * empresa con la comparativa anónima del sector.
 */
import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BarChart3, Check, ClipboardList, KeyRound, Send, UserCog, Users, X } from 'lucide-react'
import { AccionesDeFila, Button, Checkbox, Input, Pulsable, Select, Spinner, StatusBadge, Tabla, Textarea } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime, fmtHours, fmtNumber, fmtPct } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalBanner, PortalEmpty, PortalKpi, PortalModal, PortalPageHeader, PortalSection, PortalTabs, formatMoney } from './PortalUI'
import { CLAVES_PS, portalServicioApi } from './portalServicioApi'
import type { Peticion, PeticionNueva, ServicioDelCatalogo, UsuarioDeMiEmpresa } from './portalServicioApi'

type Traductor = ReturnType<typeof useLang>

export const TONO_DE_PETICION: Record<string, StatusBadgeKind> = {
  pendiente_cliente: 'warning', pendiente: 'info', en_curso: 'accent', hecha: 'success', rechazada: 'danger', cancelada: 'neutral',
}

/** Papel del portal en el idioma del cliente; un papel propio de la empresa (ajuste `PORTAL_PAPELES`) sale legible. */
export function papelDe(t: Traductor, papel: string): string {
  const clave = `ps.srv.papel_${papel}`
  const texto = t(clave)
  return texto === clave ? papel.replace(/_/g, ' ') : texto
}

const persona = (u: { nombre: string | null; correo: string | null } | null | undefined) => (u ? u.nombre || u.correo || '—' : '—')

function Usuarios() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.usuarios, queryFn: portalServicioApi.usuarios })
  const papel = useMutation({
    mutationFn: (v: { u: UsuarioDeMiEmpresa; papel: string; quitar: boolean }) => portalServicioApi.cambiarPapel(v.u.clave, v.papel, v.quitar),
    onSuccess: r => { qc.setQueryData(CLAVES_PS.usuarios, r); toast.success(t('ps.srv.papel_guardado')) },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const usuarios = data?.usuarios ?? []
  const papeles = data?.papeles ?? []
  return (
    <div className="u-stack-12">
      {data?.sso && <PortalBanner tone="info" icon={<KeyRound size={16} />} title={t('ps.srv.empresa_con_sso')} body={t('ps.srv.empresa_con_sso_ayuda')} />}
      {data && !data.soy_admin && <p className="u-text3-xs">{t('ps.srv.solo_admin_papeles')}</p>}
      <Tabla<UsuarioDeMiEmpresa> etiqueta={t('ps.srv.usuarios')} filas={usuarios} cargando={isLoading} claveDeFila={u => u.correo} ordenable
        vacio={{ icono: <Users />, titulo: t('ps.srv.sin_usuarios') }}
        columnas={[
          { key: 'nombre', label: t('ps.srv.nombre'), cabeceraDeFila: true, valorOrden: u => u.nombre ?? u.correo, render: (_v, u) => (
            <span className="u-stack-6"><span>{u.nombre || u.correo}{u.soy_yo ? ` · ${t('ps.srv.yo')}` : ''}</span>
              <span className="u-text3-xs">{u.correo}{u.cargo ? ` · ${u.cargo}` : ''}</span></span>) },
          { key: 'papeles', label: t('ps.srv.papeles'), sortable: false, render: (_v, u) => (data?.soy_admin
            ? <span className="u-wrap-6">{papeles.map(p => (
                <Checkbox key={p} chip label={papelDe(t, p)} checked={u.papeles.includes(p)}
                  disabled={papel.isPending || (u.soy_yo && p === 'administrador' && u.papeles.includes(p))}
                  onChange={marcado => papel.mutate({ u, papel: p, quitar: !marcado })} />))}</span>
            : <span className="u-wrap-6">{u.papeles.length ? u.papeles.map(p => <StatusBadge key={p} kind="accent" caps={false}>{papelDe(t, p)}</StatusBadge>) : '—'}</span>) },
          { key: 'con_sso', label: t('ps.srv.acceso'), render: (_v, u) => <StatusBadge kind={u.con_sso ? 'success' : 'neutral'} caps={false}>{t(u.con_sso ? 'ps.srv.con_sso' : 'ps.srv.con_contrasena')}</StatusBadge> },
          { key: 'ultimo_acceso', label: t('ps.srv.ultimo_acceso'), valorOrden: u => u.ultimo_acceso ?? '', render: (_v, u) => fmtDateTime(u.ultimo_acceso) },
        ]} />
    </div>
  )
}

const TIPOS_NUEVOS: PeticionNueva['tipo'][] = ['alta_usuario', 'baja_usuario', 'servicio', 'horas', 'bolsa', 'formacion']

function etiquetaDeServicio(t: Traductor, s: ServicioDelCatalogo): string {
  const partes = [s.nombre]
  if (s.precio != null) partes.push(formatMoney(s.precio))
  if (s.plazo_dias != null) partes.push(t('ps.srv.plazo_dias', { n: fmtNumber(s.plazo_dias, 1) }))
  return partes.join(' · ')
}

function NuevaPeticion({ usuarios, papeles, puedeFormacion }: { usuarios: UsuarioDeMiEmpresa[]; papeles: string[]; puedeFormacion: boolean }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const vacio = { nombre: '', correo: '', papel: '', usuario: '', servicio: '', horas: '', importe: '', tema: '', nota: '' }
  const [tipo, setTipo] = useState<PeticionNueva['tipo']>('servicio')
  const [f, setF] = useState(vacio)
  const campo = (k: keyof typeof vacio) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const { data: catalogo = [] } = useQuery({ queryKey: CLAVES_PS.catalogo, queryFn: portalServicioApi.catalogo })
  const elegido = catalogo.find(s => s.clave === f.servicio)
  const tipos = TIPOS_NUEVOS.filter(x => x !== 'formacion' || puedeFormacion)
  const valido = {
    alta_usuario: !!f.nombre.trim() && /^\S+@\S+\.\S+$/.test(f.correo.trim()),
    baja_usuario: !!f.usuario,
    servicio: !!f.servicio,
    horas: Number(f.horas) > 0,
    bolsa: Number(f.horas) > 0,
    formacion: !!f.tema.trim(),
  }[tipo]
  const pedir = useMutation({
    mutationFn: () => {
      const p: PeticionNueva = { tipo, nota: f.nota.trim() || undefined }
      if (tipo === 'alta_usuario') Object.assign(p, { nombre: f.nombre.trim(), correo: f.correo.trim(), papel: f.papel || undefined })
      if (tipo === 'baja_usuario') p.usuario = f.usuario
      if (tipo === 'servicio') p.servicio = f.servicio
      if (tipo === 'horas' || tipo === 'bolsa') Object.assign(p, { horas: Number(f.horas), importe: f.importe ? Number(f.importe) : undefined })
      if (tipo === 'formacion') p.tema = f.tema.trim()
      return portalServicioApi.pedir(p)
    },
    onSuccess: r => {
      toast.success(t(r.estado === 'pendiente_cliente' ? 'ps.srv.pedida_con_aprobacion' : 'ps.srv.pedida', { codigo: r.codigo }))
      setF(vacio)
      qc.invalidateQueries({ queryKey: CLAVES_PS.peticiones })
    },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  return (
    <PortalSection title={t('ps.srv.nueva_peticion')} hint={t('ps.srv.nueva_peticion_ayuda')}>
      <div className="ui-rejilla-campos">
        <Select label={t('ps.srv.tipo')} value={tipo} placeholder={false} onChange={e => setTipo(e.target.value as PeticionNueva['tipo'])}
          options={tipos.map(x => ({ value: x, label: t(`ps.srv.tipo_${x}`) }))} />
        {tipo === 'alta_usuario' && <>
          <Input label={t('ps.srv.nombre')} required maxLength={200} value={f.nombre} onChange={campo('nombre')} />
          <Input label={t('ps.srv.correo')} type="email" required maxLength={255} value={f.correo} onChange={campo('correo')} />
          <Select label={t('ps.srv.papel')} value={f.papel} placeholder={t('ps.srv.sin_papel')} onChange={campo('papel')}
            options={papeles.map(p => ({ value: p, label: papelDe(t, p) }))} />
        </>}
        {tipo === 'baja_usuario' && (
          <Select label={t('ps.srv.usuario')} required value={f.usuario} placeholder={t('ps.srv.elige_usuario')} onChange={campo('usuario')}
            options={usuarios.filter(u => !u.soy_yo).map(u => ({ value: u.clave, label: u.nombre ? `${u.nombre} · ${u.correo}` : u.correo }))} />
        )}
        {tipo === 'servicio' && (
          <Select label={t('ps.srv.servicio')} required value={f.servicio} placeholder={t('ps.srv.elige_servicio')} onChange={campo('servicio')}
            hint={elegido?.descripcion || (catalogo.length ? undefined : t('ps.srv.catalogo_vacio'))}
            options={catalogo.map(s => ({ value: s.clave, label: etiquetaDeServicio(t, s) }))} />
        )}
        {(tipo === 'horas' || tipo === 'bolsa') && <>
          <Input label={t('ps.srv.horas')} type="number" required min={0} step={0.5} value={f.horas} onChange={campo('horas')} />
          <Input label={t('ps.srv.importe_previsto')} type="number" min={0} step={0.01} value={f.importe} onChange={campo('importe')} />
        </>}
        {tipo === 'formacion' && <Input label={t('ps.srv.tema')} required maxLength={200} value={f.tema} onChange={campo('tema')} />}
        <Textarea label={t('ps.srv.nota')} maxLength={2000} rows={2} value={f.nota} onChange={campo('nota')} />
        <div className="ui-rejilla-campos__accion">
          <Button icon={<Send />} loading={pedir.isPending} disabled={!valido} onClick={() => pedir.mutate()}>{t('ps.srv.pedir')}</Button>
        </div>
      </div>
    </PortalSection>
  )
}

function DetalleDePeticion({ p, acciones, onClose }: { p: Peticion; acciones: ReactNode; onClose: () => void }) {
  const t = useLang()
  const dato = (clave: string, valor: ReactNode) => <div className="u-stack-6"><span className="u-text3-xs">{t(clave)}</span><span>{valor}</span></div>
  const texto = (k: string) => (typeof p.datos[k] === 'string' ? p.datos[k] as string : '')
  return (
    <PortalModal open onClose={onClose} size="lg" avisarSinGuardar={false} title={`${p.codigo} · ${p.titulo}`} subtitle={t(`ps.srv.tipo_${p.tipo}`)}
      footer={<><Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>{acciones}</>}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          {dato('ps.srv.estado', <StatusBadge kind={TONO_DE_PETICION[p.estado] ?? 'neutral'} caps={false}>{t(`ps.srv.estado_${p.estado}`)}</StatusBadge>)}
          {p.solicitante && dato('ps.srv.pedida_por', persona(p.solicitante))}
          {dato('ps.srv.creada', fmtDate(p.creada))}
          {p.aprobador && dato('ps.srv.aprobada_por', `${persona(p.aprobador)} · ${fmtDate(p.aprobada_cliente)}`)}
          {p.tipo === 'alta_usuario' && texto('correo') && dato('ps.srv.correo', texto('correo'))}
          {p.tipo === 'alta_usuario' && texto('papel') && dato('ps.srv.papel', papelDe(t, texto('papel')))}
          {p.horas != null && dato('ps.srv.horas', fmtHours(p.horas))}
          {p.importe != null && dato('ps.srv.importe', formatMoney(p.importe, p.moneda ?? undefined))}
          {p.resuelta && dato('st_resolved', fmtDate(p.resuelta))}
        </div>
        {p.plazo_dias != null && <p className="u-text2-sm">{t('ps.srv.plazo_dias', { n: p.plazo_dias })}</p>}
        {p.nota_cliente && dato('ps.srv.nota', <span className="u-prewrap">{p.nota_cliente}</span>)}
        {p.nota_equipo && dato('portaladvanced.respuesta_del_pm', <span className="u-prewrap">{p.nota_equipo}</span>)}
      </div>
    </PortalModal>
  )
}

function ListaDePeticiones() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.peticiones, queryFn: portalServicioApi.peticiones })
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_PS.peticiones })
  const decidir = useMutation({
    mutationFn: (v: { p: Peticion; aprobar: boolean }) => portalServicioApi.decidir(v.p.codigo, v.aprobar),
    onSuccess: (_r, v) => { toast.success(t(v.aprobar ? 'ps.srv.aprobada' : 'ps.srv.rechazada', { codigo: v.p.codigo })); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const cancelar = useMutation({
    mutationFn: (p: Peticion) => portalServicioApi.cancelar(p.codigo),
    onSuccess: (_r, p) => { toast.success(t('ps.srv.cancelada', { codigo: p.codigo })); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const soyAdmin = !!data?.soy_admin
  const [codigo, setCodigo] = useState<string | null>(null)
  const abierta = data?.peticiones.find(p => p.codigo === codigo)
  const ocupado = (p: Peticion) => (decidir.isPending && decidir.variables?.p.codigo === p.codigo) || (cancelar.isPending && cancelar.variables?.codigo === p.codigo)
  const acciones = (p: Peticion) => <>
    {p.puedo_aprobar && <>
      <Button variant="secondary" icon={<Check />} disabled={ocupado(p)} onClick={() => decidir.mutate({ p, aprobar: true })}>{t('ps.srv.aprobar')}</Button>
      <Button variant="ghost" icon={<X />} disabled={ocupado(p)} onClick={() => decidir.mutate({ p, aprobar: false })}>{t('ps.srv.rechazar')}</Button>
    </>}
    {(p.mia || soyAdmin) && (p.estado === 'pendiente_cliente' || p.estado === 'pendiente') && (
      <Button variant="ghost" disabled={ocupado(p)} onClick={() => cancelar.mutate(p)}>{t('ps.srv.cancelar')}</Button>
    )}
  </>
  return (<>
    <Tabla<Peticion> etiqueta={t('ps.srv.peticiones')} filas={data?.peticiones ?? []} cargando={isLoading} claveDeFila={p => p.codigo} ordenable
      vacio={{ icono: <ClipboardList />, titulo: t('ps.srv.sin_peticiones'), descripcion: t('ps.srv.sin_peticiones_ayuda') }}
      columnas={[
        { key: 'titulo', label: t('ps.srv.peticion'), cabeceraDeFila: true, valorOrden: p => p.codigo, render: (_v, p) => (
          <span className="u-stack-6"><Pulsable className="ficha-enlace" onClick={() => setCodigo(p.codigo)}>{p.codigo} · {p.titulo}</Pulsable>
            <span className="u-text3-xs">{t(`ps.srv.tipo_${p.tipo}`)}{p.solicitante ? ` · ${persona(p.solicitante)}` : ''}</span></span>) },
        { key: 'estado', label: t('ps.srv.estado'), valorOrden: p => p.estado, render: (_v, p) => (
          <StatusBadge kind={TONO_DE_PETICION[p.estado] ?? 'neutral'} caps={false}>{t(`ps.srv.estado_${p.estado}`)}</StatusBadge>) },
        { key: 'importe', label: t('ps.srv.importe'), alinear: 'derecha', valorOrden: p => p.importe ?? 0, render: (_v, p) => (
          <span className="u-stack-6"><span>{p.importe != null ? formatMoney(p.importe, p.moneda ?? undefined) : p.horas != null ? fmtHours(p.horas) : '—'}</span>
            {p.plazo_dias != null && <span className="u-text3-xs">{t('ps.srv.plazo_dias', { n: p.plazo_dias })}</span>}</span>) },
        { key: 'creada', label: t('ps.srv.creada'), valorOrden: p => p.creada ?? '', render: (_v, p) => fmtDate(p.creada) },
        { key: 'acciones', label: <span className="u-sr-only">{t('ps.srv.acciones')}</span>, alinear: 'derecha', sortable: false, render: (_v, p) => (
          <AccionesDeFila>{acciones(p)}</AccionesDeFila>) },
      ]} />
    {abierta && <DetalleDePeticion p={abierta} acciones={acciones(abierta)} onClose={() => setCodigo(null)} />}
  </>)
}

function Peticiones() {
  const { data } = useQuery({ queryKey: CLAVES_PS.usuarios, queryFn: portalServicioApi.usuarios })
  const yo = data?.usuarios.find(u => u.soy_yo)
  return (
    <div className="u-stack-20">
      <NuevaPeticion usuarios={data?.usuarios ?? []} papeles={data?.papeles ?? []}
        puedeFormacion={!!yo?.papeles.includes('responsable_formacion')} />
      <ListaDePeticiones />
    </div>
  )
}

const METRICAS = ['sla_pct', 'adopcion_pct', 'formacion_pct', 'alertas_leidas_pct']

function Adopcion() {
  const t = useLang()
  const { data: ad, isLoading } = useQuery({ queryKey: CLAVES_PS.adopcion, queryFn: portalServicioApi.adopcion })
  const { data: comp } = useQuery({ queryKey: CLAVES_PS.comparativa, queryFn: portalServicioApi.comparativa })
  const metricas = useMemo(() => (comp?.metricas ?? []).filter(m => METRICAS.includes(m.metrica)), [comp])
  if (isLoading || !ad) return <Spinner />
  return (
    <div className="u-stack-20">
      <div className="ds-grid-stats">
        <PortalKpi icon={Users} label={t('ps.srv.usuarios_activos')} value={ad.pct == null ? '—' : fmtPct(ad.pct)}
          sub={t('ps.srv.activos_de', { activos: ad.activos, usuarios: ad.usuarios, dias: ad.dias })} />
        <PortalKpi icon={BarChart3} label={t('ps.srv.formacion_completada')} value={ad.formacion == null ? '—' : fmtPct(ad.formacion)} />
      </div>
      <PortalSection title={t('ps.srv.comparativa')} hint={t('ps.srv.comparativa_ayuda')}>
        {!comp || !comp.disponible || metricas.length === 0
          ? <PortalEmpty icon={BarChart3} title={t('ps.srv.comparativa_no_disponible')} description={t('ps.srv.comparativa_minimo', { minimo: comp?.minimo ?? '—' })} />
          : (
            <Tabla etiqueta={t('ps.srv.comparativa')} filas={metricas} claveDeFila={m => m.metrica}
              columnas={[
                { key: 'metrica', label: t('ps.srv.indicador'), cabeceraDeFila: true, render: (_v, m) => t(`ps.srv.metrica_${m.metrica}`) },
                { key: 'mio', label: t('ps.srv.mi_empresa'), alinear: 'derecha', render: (_v, m) => (m.mio == null ? '—' : fmtPct(m.mio)) },
                { key: 'mediana', label: t('ps.srv.mediana'), alinear: 'derecha', render: (_v, m) => fmtPct(m.mediana) },
                { key: 'p25', label: t('ps.srv.rango_central'), alinear: 'derecha', render: (_v, m) => `${fmtPct(m.p25)} – ${fmtPct(m.p75)}` },
              ]} />
          )}
        {comp?.disponible && <p className="u-text3-xs">{t('ps.srv.comparables', { n: comp.comparables ?? 0 })}</p>}
      </PortalSection>
    </div>
  )
}

export function PortalAutoservicio() {
  const t = useLang()
  const [pestana, setPestana] = useState('peticiones')
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('ps.srv.autoservicio_titulo')} subtitle={t('ps.srv.autoservicio_subtitulo')} icon={UserCog} />
      <PortalTabs ariaLabel={t('ps.srv.autoservicio_titulo')} value={pestana} onChange={setPestana}
        tabs={[{ id: 'peticiones', label: t('ps.srv.peticiones') }, { id: 'usuarios', label: t('ps.srv.usuarios') }, { id: 'adopcion', label: t('ps.srv.adopcion') }]} />
      {pestana === 'peticiones' && <Peticiones />}
      {pestana === 'usuarios' && <Usuarios />}
      {pestana === 'adopcion' && <Adopcion />}
    </div>
  )
}
