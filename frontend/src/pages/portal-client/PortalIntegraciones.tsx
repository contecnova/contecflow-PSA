/**
 * Integraciones del portal (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.5): Teams, Slack o un webhook
 * que reciben los avisos de mi empresa (alertas, formación, peticiones, informes), con prueba y baja; las claves de API
 * (el secreto se enseña UNA vez; luego solo su prefijo y su nombre) y la exportación de los datos en JSON o CSV.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, Download, KeyRound, Plug, Plus, Send, Trash2 } from 'lucide-react'
import { AccionesDeFila, Button, GrupoDeOpciones, IconButton, Input, Select, StatusBadge, Tabla } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { downloadBlob, fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalBanner, PortalModal, PortalPageHeader, PortalSection } from './PortalUI'
import { CLAVES_PS, FICHEROS_PS, RUTA_API_EXPORTAR, portalServicioApi } from './portalServicioApi'
import type { ClaveDeApi, EventoDeIntegracion, Integracion, IntegracionNueva, TipoDeIntegracion } from './portalServicioApi'

type Traductor = ReturnType<typeof useLang>

/** Nombres de producto (marcas): no se traducen. */
const NOMBRE_DE_INTEGRACION: Record<TipoDeIntegracion, string> = { teams: 'Microsoft Teams', slack: 'Slack', webhook: 'Webhook' }

function estadoDeEnvio(t: Traductor, estado: string | null) {
  if (!estado) return <span className="u-text3-xs">{t('ps.srv.sin_envios')}</span>
  if (estado === 'ok') return <StatusBadge kind="success" caps={false}>{t('ps.srv.envio_ok')}</StatusBadge>
  const http = /^http_(\d+)$/.exec(estado)
  return <StatusBadge kind="danger" caps={false}>{http ? t('ps.srv.envio_http', { codigo: http[1] }) : t('ps.srv.envio_error')}</StatusBadge>
}

function NuevaIntegracion({ tipos, eventos }: { tipos: TipoDeIntegracion[]; eventos: EventoDeIntegracion[] }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const vacio: IntegracionNueva = { tipo: tipos[0] ?? 'teams', nombre: '', url: '', eventos: [...eventos], secreto: '' }
  const [f, setF] = useState<IntegracionNueva>(vacio)
  const crear = useMutation({
    mutationFn: () => portalServicioApi.crearIntegracion({ ...f, nombre: f.nombre.trim(), url: f.url.trim(), secreto: f.tipo === 'webhook' && f.secreto?.trim() ? f.secreto.trim() : null }),
    onSuccess: () => { toast.success(t('ps.srv.integracion_creada')); setF(vacio); qc.invalidateQueries({ queryKey: CLAVES_PS.integraciones }) },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const valido = f.nombre.trim().length >= 2 && /^https?:\/\/\S{4,}$/.test(f.url.trim()) && f.eventos.length > 0
  return (
    <PortalSection title={t('ps.srv.conectar')} hint={t('ps.srv.conectar_ayuda')}>
      <div className="ui-rejilla-campos">
        <Select label={t('ps.srv.tipo')} value={f.tipo} placeholder={false} onChange={e => setF(x => ({ ...x, tipo: e.target.value as TipoDeIntegracion }))}
          options={tipos.map(x => ({ value: x, label: NOMBRE_DE_INTEGRACION[x] }))} />
        <Input label={t('ps.srv.nombre')} required maxLength={120} value={f.nombre} onChange={e => setF(x => ({ ...x, nombre: e.target.value }))} />
        <Input label={t('ps.srv.url')} type="url" required maxLength={1000} value={f.url} hint={t('ps.srv.url_ayuda')}
          onChange={e => setF(x => ({ ...x, url: e.target.value }))} />
        {f.tipo === 'webhook' && (
          <Input label={t('ps.srv.secreto')} type="password" autoComplete="new-password" maxLength={200} value={f.secreto ?? ''}
            hint={t('ps.srv.secreto_ayuda')} onChange={e => setF(x => ({ ...x, secreto: e.target.value }))} />
        )}
        <GrupoDeOpciones tipo="checkbox" forma="chips" leyenda={t('ps.srv.eventos')} valor={f.eventos}
          onChange={v => setF(x => ({ ...x, eventos: v as EventoDeIntegracion[] }))}
          opciones={eventos.map(ev => ({ valor: ev, titulo: t(`ps.srv.evento_${ev}`) }))} />
        <div className="ui-rejilla-campos__accion">
          <Button icon={<Plus />} loading={crear.isPending} disabled={!valido} onClick={() => crear.mutate()}>{t('ps.srv.conectar_boton')}</Button>
        </div>
      </div>
    </PortalSection>
  )
}

function Conexiones() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.integraciones, queryFn: portalServicioApi.integraciones })
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_PS.integraciones })
  const probar = useMutation({
    mutationFn: (i: Integracion) => portalServicioApi.probarIntegracion(i.clave),
    onSuccess: (r, i) => { (r.ok ? toast.success : toast.error)(t(r.ok ? 'ps.srv.prueba_ok' : 'ps.srv.prueba_fallida', { nombre: i.nombre })); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const borrar = useMutation({
    mutationFn: (i: Integracion) => portalServicioApi.borrarIntegracion(i.clave),
    onSuccess: (_r, i) => { toast.success(t('ps.srv.integracion_quitada', { nombre: i.nombre })); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const puede = !!data?.puede_gestionar
  return (
    <div className="u-stack-16">
      <PortalSection title={t('ps.srv.integraciones')}>
        <Tabla<Integracion> etiqueta={t('ps.srv.integraciones')} filas={data?.integraciones ?? []} cargando={isLoading} claveDeFila={i => i.clave}
          vacio={{ icono: <Plug />, titulo: t('ps.srv.sin_integraciones'), descripcion: t(puede ? 'ps.srv.sin_integraciones_ayuda' : 'ps.srv.solo_admin_integraciones') }}
          columnas={[
            { key: 'nombre', label: t('ps.srv.nombre'), cabeceraDeFila: true, render: (_v, i) => (
              <span className="u-stack-6"><span>{i.nombre}</span><span className="u-text3-xs">{NOMBRE_DE_INTEGRACION[i.tipo]}{i.con_secreto ? ` · ${t('ps.srv.firmado')}` : ''}</span></span>) },
            { key: 'eventos', label: t('ps.srv.eventos'), render: (_v, i) => i.eventos.map(ev => t(`ps.srv.evento_${ev}`)).join(', ') },
            { key: 'ultimo_estado', label: t('ps.srv.ultimo_envio'), render: (_v, i) => (
              <span className="u-stack-6">{estadoDeEnvio(t, i.ultimo_estado)}{i.ultimo_envio && <span className="u-text3-xs">{fmtDateTime(i.ultimo_envio)}</span>}</span>) },
            ...(puede ? [{ key: 'acciones', label: <span className="u-sr-only">{t('ps.srv.acciones')}</span>, alinear: 'derecha' as const, render: (_v: never, i: Integracion) => (
              <AccionesDeFila>
                <Button variant="secondary" icon={<Send />} loading={probar.isPending && probar.variables?.clave === i.clave} onClick={() => probar.mutate(i)}>{t('ps.srv.probar')}</Button>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('ps.srv.quitar_integracion', { nombre: i.nombre })} onClick={() => borrar.mutate(i)}><Trash2 /></IconButton>
              </AccionesDeFila>) }] : []),
          ]} />
      </PortalSection>
      {puede && data && <NuevaIntegracion tipos={data.tipos} eventos={data.eventos} />}
    </div>
  )
}

function SecretoNuevo({ clave, onClose }: { clave: (ClaveDeApi & { secreto: string }) | null; onClose: () => void }) {
  const t = useLang()
  const toast = useToast()
  const copiar = () => {
    if (!clave) return
    navigator.clipboard.writeText(clave.secreto).then(() => toast.success(t('ps.srv.copiado')), () => toast.error(t('ps.srv.no_se_pudo_copiar')))
  }
  return (
    <PortalModal open={!!clave} onClose={onClose} title={t('ps.srv.clave_creada', { nombre: clave?.nombre ?? '' })} avisarSinGuardar={false}
      footer={<Button onClick={onClose}>{t('ps.srv.ya_la_guarde')}</Button>}>
      <div className="u-stack-12">
        <PortalBanner tone="warning" icon={<KeyRound size={16} />} title={t('ps.srv.secreto_una_vez')} body={t('ps.srv.secreto_una_vez_ayuda')} />
        <div className="ui-rejilla-campos">
          <Input label={t('ps.srv.secreto')} readOnly value={clave?.secreto ?? ''} onFocus={e => e.target.select()} />
          <div className="ui-rejilla-campos__accion">
            <Button variant="secondary" icon={<Copy />} onClick={copiar}>{t('ps.srv.copiar')}</Button>
          </div>
        </div>
      </div>
    </PortalModal>
  )
}

function ClavesDeApi() {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const [nombre, setNombre] = useState('')
  const [nueva, setNueva] = useState<(ClaveDeApi & { secreto: string }) | null>(null)
  const { data, isLoading } = useQuery({ queryKey: CLAVES_PS.integraciones, queryFn: portalServicioApi.integraciones })
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_PS.integraciones })
  const crear = useMutation({
    mutationFn: () => portalServicioApi.crearClave(nombre.trim()),
    onSuccess: r => { setNueva(r); setNombre(''); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const revocar = useMutation({
    mutationFn: (k: ClaveDeApi) => portalServicioApi.revocarClave(k.clave),
    onSuccess: (_r, k) => { toast.success(t('ps.srv.clave_revocada', { nombre: k.nombre })); refrescar() },
    onError: e => toast.error(error(e, t('ps.srv.error'))),
  })
  const puede = !!data?.puede_gestionar
  return (
    <PortalSection title={t('ps.srv.claves_api')} hint={t('ps.srv.claves_api_ayuda')}>
      <div className="u-stack-12">
        <Tabla<ClaveDeApi> etiqueta={t('ps.srv.claves_api')} filas={data?.claves ?? []} cargando={isLoading} claveDeFila={k => k.clave}
          vacio={{ icono: <KeyRound />, titulo: t('ps.srv.sin_claves') }}
          columnas={[
            { key: 'nombre', label: t('ps.srv.nombre'), cabeceraDeFila: true, render: (_v, k) => `${k.prefijo}… · ${k.nombre}` },
            { key: 'creada', label: t('ps.srv.creada'), render: (_v, k) => fmtDateTime(k.creada) },
            { key: 'ultimo_uso', label: t('ps.srv.ultimo_uso'), render: (_v, k) => (k.ultimo_uso ? fmtDateTime(k.ultimo_uso) : t('ps.srv.nunca')) },
            ...(puede ? [{ key: 'acciones', label: <span className="u-sr-only">{t('ps.srv.acciones')}</span>, alinear: 'derecha' as const, render: (_v: never, k: ClaveDeApi) => (
              <AccionesDeFila><IconButton variante="caja" tono="peligro" ariaLabel={t('ps.srv.revocar_clave', { nombre: k.nombre })} onClick={() => revocar.mutate(k)}><Trash2 /></IconButton></AccionesDeFila>) }] : []),
          ]} />
        {puede && (
          <div className="ui-rejilla-campos">
            <Input label={t('ps.srv.nombre_de_la_clave')} required maxLength={120} value={nombre} onChange={e => setNombre(e.target.value)} />
            <div className="ui-rejilla-campos__accion">
              <Button variant="secondary" icon={<KeyRound />} loading={crear.isPending} disabled={nombre.trim().length < 2} onClick={() => crear.mutate()}>{t('ps.srv.crear_clave')}</Button>
            </div>
          </div>
        )}
        <p className="u-text3-xs">{t('ps.srv.uso_api', { ruta: RUTA_API_EXPORTAR, cabecera: 'X-Api-Key' })}</p>
      </div>
      <SecretoNuevo clave={nueva} onClose={() => setNueva(null)} />
    </PortalSection>
  )
}

function Exportar() {
  const t = useLang()
  const toast = useToast()
  const error = useErrorDelPortal()
  const [bajando, setBajando] = useState<'json' | 'csv' | null>(null)
  const bajar = async (formato: 'json' | 'csv') => {
    setBajando(formato)
    try { downloadBlob(await portalServicioApi.exportar(formato), FICHEROS_PS.exportar(formato)) } catch (e) { toast.error(error(e, t('ps.srv.error'))) } finally { setBajando(null) }
  }
  return (
    <PortalSection title={t('ps.srv.exportar')} hint={t('ps.srv.exportar_ayuda')}>
      <div className="u-wrap-8">
        <Button variant="secondary" icon={<Download />} loading={bajando === 'json'} onClick={() => bajar('json')}>{t('ps.srv.exportar_json')}</Button>
        <Button variant="secondary" icon={<Download />} loading={bajando === 'csv'} onClick={() => bajar('csv')}>{t('ps.srv.exportar_csv')}</Button>
      </div>
    </PortalSection>
  )
}

export function PortalIntegraciones() {
  const t = useLang()
  return (
    <div className="u-stack-20">
      <PortalPageHeader title={t('ps.srv.integraciones_titulo')} subtitle={t('ps.srv.integraciones_subtitulo')} icon={Plug} />
      <Conexiones />
      <ClavesDeApi />
      <Exportar />
    </div>
  )
}
