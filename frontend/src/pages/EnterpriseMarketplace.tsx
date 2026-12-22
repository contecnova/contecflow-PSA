// Pestaña «Marketplace» de Enterprise (PENDIENTE 42, 09-12-2026): los conectores con código —SAP S/4HANA,
// NetSuite, Workday, BambooHR, Greenhouse, Azure DevOps, Google Workspace y Salesforce— se instalan,
// configuran, prueban y sincronizan aquí, con el kit de componentes. Los secretos nunca vuelven del
// servidor: un campo secreto vacío conserva el guardado. Nunca se enseñan identificadores: código y nombre.
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Database, Plug, RefreshCw, Settings2, Trash2 } from 'lucide-react'
import { useAppLang } from '../i18n/AppLangContext'
import { useToast } from '../context/ToastContext'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { extractErr, fmtDate } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { Button, EmptyState, IconButton, Input, Modal, Pulsable, Select, Spinner, StatusBadge, TablaSimple, Textarea } from '../components/ui'
import {
  conectoresMarketplaceApi as api,
  type CampoDeConector, type ConectorDelCatalogo, type InstalacionDeConector, type ResultadoDeSincronizacion,
} from '../services/api/conectoresMarketplace'

type Edicion = { conector: ConectorDelCatalogo; instalacion?: InstalacionDeConector }
const FRECUENCIAS = ['hourly', 'daily', 'manual', 'realtime']

function useTextos() {
  const { t } = useAppLang()
  return {
    t,
    campo: (c: string) => t(`pagina_ent.mk_campo_${c}`),
    entidad: (e: string) => t(`pagina_ent.mk_entidad_${e}`),
    opcion: (o: string) => t(`pagina_ent.mk_opcion_${o}`),
    error: (codigo?: string) => (codigo ? t(`pagina_ent.mk_err_${codigo}`) : t('pagina_ent.error_de_conexion')),
  }
}

export function MarketplaceTab() {
  const { t, error } = useTextos()
  const toast = useToast()
  const qc = useQueryClient()
  const [edicion, setEdicion] = useState<Edicion | null>(null)
  const [viendo, setViendo] = useState<InstalacionDeConector | null>(null)
  const { data: catalogo = [], isLoading } = useQuery({ queryKey: ['mk-catalogo'], queryFn: api.catalogo })
  const { data: instalaciones = [] } = useQuery({ queryKey: ['mk-instalaciones'], queryFn: api.instalaciones })
  const conCodigo = catalogo.filter(c => c.con_codigo)
  const conectorDe = (i: InstalacionDeConector) => catalogo.find(c => c.slug === i.connector_slug)
  const misInstalaciones = instalaciones.filter(i => conectorDe(i)?.con_codigo)
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['mk-instalaciones'] }); qc.invalidateQueries({ queryKey: ['mk-catalogo'] }) }

  const probar = useMutation({
    mutationFn: (id: string) => api.probar(id),
    onSuccess: r => (r.ok ? toast.success(t('pagina_ent.mk_prueba_ok')) : toast.error(error(r.codigo))),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const sincronizar = useMutation({
    mutationFn: (id: string) => api.sincronizar(id),
    onSuccess: (r: ResultadoDeSincronizacion) => {
      refrescar()
      if (r.status === 'queued') { toast.success(t('pagina_ent.mk_sync_en_cola')); return }
      const n = r.entidades ? Object.values(r.entidades).reduce((s, e) => s + e.nuevos + e.cambiados, 0)
        : (r.synced_inbound ?? 0) + (r.synced_outbound ?? 0)
      if (r.errores?.length) toast.error(t('pagina_ent.mk_sync_con_errores', { n, errores: r.errores.map(x => error(x.codigo)).join(', ') }))
      else toast.success(t('pagina_ent.mk_sync_ok', { n }))
      if (r.conflicts?.length) toast.info(t('pagina_ent.mk_sync_conflictos', { n: r.conflicts.length }))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const desinstalar = useMutation({
    mutationFn: (id: string) => api.desinstalar(id),
    onSuccess: () => { refrescar(); toast.success(t('pagina_ent.integracion_eliminada')) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  if (isLoading) return <Spinner label={t('pagina_ent.mk_titulo')} />
  return (
    <div>
      <div className="ent-titulo-integracion">{t('pagina_ent.mk_titulo')}</div>
      <div className="ent-descripcion-conexion">{t('pagina_ent.mk_intro')}</div>

      <div className="ent-rotulo-configurada">{t('pagina_ent.mk_instalados')}</div>
      {misInstalaciones.length === 0 && <EmptyState compacto title={t('pagina_ent.mk_ninguno')} />}
      {misInstalaciones.map(inst => {
        const con = conectorDe(inst)
        return (
          <div key={inst.id} className="ds-card ds-card--compacto ent-fila-tarjeta-ajustable">
            <div className="ent-fila-izquierda">
              <span className="ent-icono-tipo" aria-hidden><Plug size={20} /></span>
              <div>
                <div className="u-base-700">{inst.name} · {con?.name}</div>
                <div className="u-xs">
                  {t(`pagina_ent.mk_sentido_${inst.sync_direction}`)} · {t(`pagina_ent.mk_frecuencia_${inst.sync_frequency}`)}
                  {inst.last_sync_at && ` · ${t('pagina_ent.mk_ultimo', { fecha: fmtDate(inst.last_sync_at) })}`}
                  {inst.last_sync_status && <> {' '}<StatusBadge caps={false}
                    kind={inst.last_sync_status === 'ok' ? 'success' : inst.last_sync_status === 'error' ? 'danger' : 'warning'}>
                    {t(`pagina_ent.mk_estado_${inst.last_sync_status}`)}</StatusBadge></>}
                </div>
              </div>
            </div>
            <div className="u-row-6">
              <Button size="sm" variant="secondary" loading={probar.isPending && probar.variables === inst.id}
                onClick={() => probar.mutate(inst.id)}>{t('pagina_ent.mk_probar')}</Button>
              <Button size="sm" variant="secondary" icon={<RefreshCw />} loading={sincronizar.isPending && sincronizar.variables === inst.id}
                onClick={() => sincronizar.mutate(inst.id)}>{t('pagina_ent.mk_sincronizar')}</Button>
              <IconButton variante="caja" ariaLabel={t('pagina_ent.mk_configurar', { name: inst.name })}
                onClick={() => con && setEdicion({ conector: con, instalacion: inst })}><Settings2 aria-hidden /></IconButton>
              <IconButton variante="caja" ariaLabel={t('pagina_ent.mk_ver_datos', { name: inst.name })}
                onClick={() => setViendo(inst)}><Database aria-hidden /></IconButton>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('pagina_ent.eliminar', { name: inst.name })}
                onClick={() => openConfirmGlobal({ message: t('pagina_ent.mk_confirmar_desinstalar', { name: inst.name }),
                  onConfirm: () => desinstalar.mutate(inst.id), danger: true })}><Trash2 aria-hidden /></IconButton>
            </div>
          </div>
        )
      })}

      <div className="ent-rotulo-configurada">{t('pagina_ent.mk_disponibles')}</div>
      <div className="ent-rejilla-integraciones">
        {conCodigo.map(c => (
          <Pulsable key={c.slug} className="ent-boton-tarjeta enterprise-page-boton-redondeado ent-catalogo" onClick={() => setEdicion({ conector: c })}>
            <div className="ent-icono-grande" aria-hidden><Plug size={20} /></div>
            <div className="ent-titulo-categoria">{c.name}</div>
            <div className="u-text2-xs">{c.description}</div>
            <div className="u-text2-xs">
              {c.is_certified && <StatusBadge kind="success" caps={false}>{t('pagina_ent.mk_certificado')}</StatusBadge>}{' '}
              {c.entidades.map(e => t(`pagina_ent.mk_entidad_${e}`)).join(' · ')}
            </div>
          </Pulsable>
        ))}
      </div>

      {edicion && <FormularioDeConector edicion={edicion} onClose={() => setEdicion(null)} onGuardado={refrescar} />}
      {viendo && <DatosTraidos instalacion={viendo} onClose={() => setViendo(null)} />}
    </div>
  )
}

function CampoDeConfiguracion({ campo, valor, onChange }: { campo: CampoDeConector; valor: string; onChange: (v: string) => void }) {
  const { t, campo: etiqueta, opcion } = useTextos()
  const pista = campo.secreto && campo.puesto ? t('pagina_ent.mk_secreto_puesto') : undefined
  if (campo.tipo === 'opcion') {
    return <Select label={etiqueta(campo.clave)} value={valor} required={campo.obligatorio}
      onChange={e => onChange(e.target.value)} options={campo.opciones.map(o => ({ value: o, label: opcion(o) }))} />
  }
  if (campo.tipo === 'json') {
    return <Textarea label={etiqueta(campo.clave)} value={valor} required={campo.obligatorio && !campo.puesto} hint={pista}
      rows={4} onChange={e => onChange(e.target.value)} />
  }
  return <Input label={etiqueta(campo.clave)} value={valor} required={campo.obligatorio && !campo.puesto} hint={pista}
    type={campo.secreto ? 'password' : campo.tipo === 'url' ? 'url' : 'text'} onChange={e => onChange(e.target.value)} />
}

function FormularioDeConector({ edicion, onClose, onGuardado }: { edicion: Edicion; onClose: () => void; onGuardado: () => void }) {
  const { t } = useTextos()
  const toast = useToast()
  const { conector, instalacion } = edicion
  const { data: actual } = useQuery({
    queryKey: ['mk-config', instalacion?.id], enabled: !!instalacion,
    queryFn: () => api.config(instalacion!.id),
  })
  const campos = actual?.campos ?? conector.campos
  const inicial = Object.fromEntries(campos.map(c => [c.clave, c.secreto ? '' : String(c.valor ?? c.defecto ?? '')]))
  const [valores, setValores] = useState<Record<string, string> | null>(null)
  const datos = valores ?? inicial
  const [nombre, setNombre] = useState(instalacion?.name ?? conector.name)
  const [sentido, setSentido] = useState(instalacion?.sync_direction ?? conector.sentidos[0] ?? 'inbound')
  const [frecuencia, setFrecuencia] = useState(instalacion?.sync_frequency ?? 'daily')

  const guardar = useMutation({
    mutationFn: (): Promise<unknown> => instalacion
      ? api.guardarConfig(instalacion.id, datos)
      : api.instalar({ connector_slug: conector.slug, name: nombre, config: datos, sync_direction: sentido, sync_frequency: frecuencia }),
    onSuccess: () => { onGuardado(); toast.success(t('pagina_ent.integracion_guardada')); onClose() },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  if (instalacion && !actual) return <Modal open onClose={onClose} title={conector.name}><Spinner /></Modal>
  return (
    <Modal open size="md" onClose={onClose} title={t('pagina_ent.mk_configurar', { name: conector.name })}
      subtitle={conector.description ?? undefined}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('pagina_ent.cancelar')}</Button>
        <Button loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('pagina_ent.guardar_integracion')}</Button>
      </>}>
      <div className="ent-rejilla-una-columna">
        {!instalacion && <>
          <Input label={t('pagina_ent.mk_nombre')} value={nombre} required onChange={e => setNombre(e.target.value)} />
          <Select label={t('pagina_ent.mk_sentido')} value={sentido} onChange={e => setSentido(e.target.value)}
            options={conector.sentidos.map(s => ({ value: s, label: t(`pagina_ent.mk_sentido_${s}`) }))} />
          <Select label={t('pagina_ent.mk_frecuencia')} value={frecuencia} onChange={e => setFrecuencia(e.target.value)}
            options={FRECUENCIAS.map(f => ({ value: f, label: t(`pagina_ent.mk_frecuencia_${f}`) }))} />
        </>}
        {campos.map(c => (
          <CampoDeConfiguracion key={c.clave} campo={c} valor={datos[c.clave] ?? ''}
            onChange={v => setValores({ ...datos, [c.clave]: v })} />
        ))}
      </div>
    </Modal>
  )
}

function DatosTraidos({ instalacion, onClose }: { instalacion: InstalacionDeConector; onClose: () => void }) {
  const { t, entidad: nombreDeEntidad } = useTextos()
  const [entidad, setEntidad] = useState('')
  const { data: config } = useQuery({ queryKey: ['mk-config', instalacion.id], queryFn: () => api.config(instalacion.id) })
  const { data, isLoading } = useQuery({
    queryKey: ['mk-registros', instalacion.id, entidad],
    queryFn: () => api.registros(instalacion.id, { entidad: entidad || undefined, limit: 200 }),
  })
  const items = data?.items ?? []
  return (
    <Modal open size="lg" onClose={onClose} title={t('pagina_ent.mk_ver_datos', { name: instalacion.name })}
      subtitle={t('pagina_ent.mk_total', { n: data?.total ?? 0 })}>
      <Select label={t('pagina_ent.mk_entidad')} value={entidad} onChange={e => setEntidad(e.target.value)}
        options={[{ value: '', label: t('pagina_ent.mk_todas') },
          ...(config?.entidades ?? []).map(e => ({ value: e, label: nombreDeEntidad(e) }))]} />
      {isLoading ? <Spinner /> : items.length === 0 ? <EmptyState compacto title={t('pagina_ent.mk_sin_datos')} /> : (
        <TablaSimple etiqueta={t('pagina_ent.mk_ver_datos', { name: instalacion.name })} densidad="compacta">
          <thead><tr>
            <th>{t('pagina_ent.mk_entidad')}</th><th>{t('pagina_ent.mk_col_codigo')}</th><th>{t('pagina_ent.mk_col_nombre')}</th>
            <th>{t('pagina_ent.mk_col_vinculo')}</th><th>{t('pagina_ent.mk_col_fechas')}</th>
            <th>{t('pagina_ent.mk_col_importe')}</th><th>{t('pagina_ent.mk_col_estado')}</th>
          </tr></thead>
          <tbody>{items.map(r => (
            <tr key={r.id}>
              <td>{nombreDeEntidad(r.entidad)}</td><td>{r.codigo ?? '—'}</td><td>{r.nombre ?? '—'}</td>
              <td>{r.persona ?? r.cliente ?? r.correo ?? '—'}</td>
              <td>{r.inicio ? fmtDate(r.inicio) : '—'}{r.fin && r.fin !== r.inicio ? ` – ${fmtDate(r.fin)}` : ''}</td>
              <td>{r.importe != null ? `${r.importe.toLocaleString()} ${r.moneda ?? ''}` : '—'}</td>
              <td>{r.estado ?? '—'}</td>
            </tr>
          ))}</tbody>
        </TablaSimple>
      )}
    </Modal>
  )
}
