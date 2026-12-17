/**
 * Pestaña «Despliegues» de `/fde` (PENDIENTE 75, docs/FDE.md §1.2): lista por cuenta y ficha del despliegue.
 *
 * La ficha se abre por la URL (`?pestana=despliegues&despliegue={id}`, la ruta de la ficha enlazable
 * `fde_despliegue`): se busca el id en la lista y se pide por su código; el id nunca se pinta. Las credenciales son
 * solo una REFERENCIA al gestor de accesos privilegiados (el servidor rechaza un secreto); las integraciones se
 * eligen entre las conexiones del hub, por su nombre. El documento de arquitectura se enlaza desde el gestor
 * documental (la ficha es enlazable como «Despliegue»).
 */
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, Plus, Server } from 'lucide-react'
import { BarraDeFiltros, Button, Checkbox, EmptyState, GrupoDeOpciones, Input, Modal, PieDeModal, Select, Spinner, Tabla, TablaSimple, Textarea, UserSelect } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { conectoresMarketplaceApi } from '../../services/api/conectoresMarketplace'
import { ALOJAMIENTOS, CLAVES_FDE, ENTORNOS, ESTADOS_DE_DESPLIEGUE, fdeApi } from '../../services/api/fde'
import type { Despliegue, DespliegueIn, FichaDespliegue } from '../../services/api/fde'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'

type Formulario = {
  client_id: string; nombre: string; entorno: string; alojamiento: string; region: string; version: string; url: string
  estado: string; responsable_user_id: string; repositorio: string; entorno_git: string; credenciales_ref: string
  integraciones: string[]; configuracion: string; runbook: string
}

function formularioDe(f: FichaDespliegue | null, clientId: string): Formulario {
  return {
    client_id: f?.client_id ?? clientId, nombre: f?.nombre ?? '', entorno: f?.entorno ?? 'pro', alojamiento: f?.alojamiento ?? 'nube_propia',
    region: f?.region ?? '', version: f?.version ?? '', url: f?.url ?? '', estado: f?.estado ?? 'activo',
    responsable_user_id: f?.responsable_user_id ?? '', repositorio: f?.repositorio ?? '', entorno_git: f?.entorno_git ?? '',
    credenciales_ref: f?.credenciales_ref ?? '', integraciones: (f?.integraciones ?? []).map(i => i.id),
    configuracion: f?.configuracion && Object.keys(f.configuracion).length ? JSON.stringify(f.configuracion, null, 2) : '',
    runbook: f?.runbook ?? '',
  }
}

/** Ficha (alta o edición) del despliegue. `codigo` null = alta. */
function FichaDeDespliegue({ codigo, clientId, onClose }: { codigo: string | null; clientId: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const ficha = useQuery({ queryKey: CLAVES_FDE.despliegue(codigo ?? ''), queryFn: () => fdeApi.despliegue(codigo as string), enabled: !!codigo })
  // Conexiones del hub de integraciones (solo nombres). Sin permiso para listarlas, se ven las ya enlazadas.
  const hub = useQuery({ queryKey: ['integrations', 'instances'], queryFn: conectoresMarketplaceApi.instalaciones, retry: false })
  const [f, setF] = useState<Formulario | null>(null)
  const [errorJson, setErrorJson] = useState(false)
  const datos = f ?? (codigo ? (ficha.data ? formularioDe(ficha.data, clientId) : null) : formularioDe(null, clientId))
  const poner = (parche: Partial<Formulario>) => setF({ ...(datos as Formulario), ...parche })
  const conexiones = useMemo(() => {
    const mapa = new Map<string, string>((ficha.data?.integraciones ?? []).map(i => [i.id, i.nombre]))
    for (const i of hub.data ?? []) mapa.set(i.id, i.name)
    return [...mapa.entries()].map(([id, nombre]) => ({ id, nombre }))
  }, [ficha.data, hub.data])
  const guardar = useMutation({
    mutationFn: (d: DespliegueIn) => (codigo ? fdeApi.cambiarDespliegue(codigo, d) : fdeApi.crearDespliegue(d)),
    onSuccess: () => { toast.success(t('fde.guardado')); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  const enviar = () => {
    if (!datos) return
    let configuracion: Record<string, unknown> | null = null
    if (datos.configuracion.trim()) {
      try {
        const v: unknown = JSON.parse(datos.configuracion)
        if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('objeto')
        configuracion = v as Record<string, unknown>
      } catch { setErrorJson(true); return }
    }
    setErrorJson(false)
    guardar.mutate({
      ...(codigo ? {} : { client_id: datos.client_id }), nombre: datos.nombre.trim(), entorno: datos.entorno as DespliegueIn['entorno'],
      alojamiento: datos.alojamiento as DespliegueIn['alojamiento'], region: datos.region || null, version: datos.version || null,
      url: datos.url || null, estado: datos.estado as DespliegueIn['estado'], responsable_user_id: datos.responsable_user_id || null,
      repositorio: datos.repositorio || null, entorno_git: datos.entorno_git || null, credenciales_ref: datos.credenciales_ref || null,
      integraciones: datos.integraciones, configuracion, runbook: datos.runbook || null,
    })
  }
  const titulo = codigo ? `${codigo} · ${ficha.data?.nombre ?? ''}` : t('fde.nuevo_despliegue')
  return (
    <Modal open onClose={onClose} size="xl" title={titulo} subtitle={ficha.data?.cliente ?? undefined}>
      {!datos ? <Spinner /> : (
        <div className="u-stack-16">
          <div className="ui-rejilla-campos">
            {!codigo && <SelectorDeCuenta valor={datos.client_id} onChange={v => poner({ client_id: v })} required />}
            <Input label={t('fde.nombre')} required value={datos.nombre} maxLength={255} onChange={ev => poner({ nombre: ev.target.value })} />
            <Select label={t('fde.entorno')} placeholder={false} value={datos.entorno} options={op('entorno', ENTORNOS)} onChange={ev => poner({ entorno: ev.target.value })} />
            <Select label={t('fde.alojamiento')} placeholder={false} value={datos.alojamiento} options={op('alojamiento', ALOJAMIENTOS)} onChange={ev => poner({ alojamiento: ev.target.value })} />
            <Input label={t('fde.region')} value={datos.region} maxLength={60} onChange={ev => poner({ region: ev.target.value })} />
            <Input label={t('fde.version')} value={datos.version} maxLength={60} onChange={ev => poner({ version: ev.target.value })} hint={codigo ? t('fde.version_ayuda') : undefined} />
            <Input label={t('fde.url')} type="url" value={datos.url} maxLength={500} onChange={ev => poner({ url: ev.target.value })} hint={t('fde.url_ayuda')} />
            <Select label={t('fde.estado')} placeholder={false} value={datos.estado} options={op('estado_despliegue', ESTADOS_DE_DESPLIEGUE)} onChange={ev => poner({ estado: ev.target.value })} />
            <UserSelect label={t('fde.responsable')} value={datos.responsable_user_id} onChange={id => poner({ responsable_user_id: id })} />
            <Input label={t('fde.repositorio')} value={datos.repositorio} maxLength={256} placeholder={t('fde.repositorio_ejemplo')} onChange={ev => poner({ repositorio: ev.target.value })} hint={t('fde.repositorio_ayuda')} />
            <Input label={t('fde.entorno_git')} value={datos.entorno_git} maxLength={128} onChange={ev => poner({ entorno_git: ev.target.value })} hint={t('fde.entorno_git_ayuda')} />
            <Input label={t('fde.credenciales_ref')} value={datos.credenciales_ref} maxLength={200} autoComplete="off" onChange={ev => poner({ credenciales_ref: ev.target.value })} hint={t('fde.credenciales_ayuda')} />
            <div className="ui-rejilla-campos__ancho">
              {conexiones.length === 0 ? <p className="u-hint">{t('fde.integraciones')}: {t('fde.sin_integraciones')}</p> : (
                <GrupoDeOpciones tipo="checkbox" forma="chips" leyenda={t('fde.integraciones')} valor={datos.integraciones}
                  onChange={v => poner({ integraciones: v })} opciones={conexiones.map(c => ({ valor: c.id, titulo: c.nombre }))} />
              )}
              <p className="u-hint">{t('fde.integraciones_ayuda')}</p>
            </div>
            <Textarea className="ui-rejilla-campos__ancho" inputClassName="u-mono" label={t('fde.configuracion')} rows={5} value={datos.configuracion}
              onChange={ev => poner({ configuracion: ev.target.value })} hint={t('fde.configuracion_ayuda')} error={errorJson ? t('fde.configuracion_no_valida') : undefined} />
            <Textarea className="ui-rejilla-campos__ancho" label={t('fde.runbook')} rows={6} value={datos.runbook} maxLength={100000}
              onChange={ev => poner({ runbook: ev.target.value })} hint={t('fde.runbook_ayuda')} />
          </div>
          {ficha.data?.runbook_kb && (
            <p className="u-text2-sm">{t('fde.runbook_kb')}: <Link to={`/service-desk?kb=${encodeURIComponent(ficha.data.runbook_kb.id)}`}>{ficha.data.runbook_kb.codigo} · {ficha.data.runbook_kb.titulo}</Link></p>
          )}
          <p className="u-text2-sm">
            <FileText size={14} aria-hidden /> {t('fde.arquitectura_ayuda')} <Link to="/documents">{t('fde.ir_a_documentos')}</Link>
          </p>
          {codigo && ficha.data && (
            <section className="u-stack-8" aria-label={t('fde.historial')}>
              <h3 className="ds-eyebrow">{t('fde.historial')}</h3>
              {ficha.data.historial.length === 0 ? <p className="u-hint">{t('fde.sin_historial')}</p> : (
                <TablaSimple>
                  <caption className="u-sr-only">{t('fde.historial')}</caption>
                  <thead><tr><th scope="col">{t('fde.fecha')}</th><th scope="col">{t('fde.version')}</th><th scope="col">{t('fde.origen')}</th><th scope="col">{t('fde.detalle')}</th></tr></thead>
                  <tbody>
                    {ficha.data.historial.map((h, i) => (
                      <tr key={`${h.fecha}-${i}`}>
                        <td>{fmtDateTime(h.fecha)}</td>
                        <td className="u-mono">{h.version ?? '—'}</td>
                        <td>{e('origen_historial', h.origen)}</td>
                        <td className="u-text3-sm">
                          {h.anterior ? t('fde.desde_version', { anterior: h.anterior }) : ''}{h.por ? ` · ${h.por}` : ''}
                          {h.estado ? ` · ${t(`estado.${h.estado}`, h.estado)}` : ''}
                          {h.url && <> · <a href={h.url} target="_blank" rel="noopener noreferrer">{t('fde.abrir')}</a></>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </TablaSimple>
              )}
            </section>
          )}
          <PieDeModal>
            <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
            <Button loading={guardar.isPending} disabled={!datos.nombre.trim() || !datos.client_id} onClick={enviar}>{t('fde.guardar')}</Button>
          </PieDeModal>
        </div>
      )}
    </Modal>
  )
}

export default function DesplieguesFde() {
  const t = useAppT()
  const e = useEtiquetaFde()
  const [params, setParams] = useSearchParams()
  const cuenta = params.get('cuenta') ?? ''
  const [retirados, setRetirados] = useState(false)
  const [nuevo, setNuevo] = useState(false)
  const { data: filas = [], isLoading } = useQuery({
    queryKey: CLAVES_FDE.despliegues(cuenta, retirados),
    queryFn: () => fdeApi.despliegues({ client_id: cuenta || undefined, retirados }),
  })
  const idAbierto = params.get('despliegue')
  const abierto = idAbierto ? filas.find(d => d.id === idAbierto) ?? null : null
  const cambiar = (clave: string, valor: string | null) => {
    const sig = new URLSearchParams(params)
    if (valor) sig.set(clave, valor)
    else sig.delete(clave)
    setParams(sig, { replace: true })
  }
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('fde.nuevo_despliegue')}</Button>}>
        <SelectorDeCuenta suelto todas valor={cuenta} onChange={v => cambiar('cuenta', v || null)} />
        <Checkbox label={t('fde.ver_retirados')} checked={retirados} onChange={setRetirados} />
      </BarraDeFiltros>
      <Tabla<Despliegue> etiqueta={t('fde.despliegues')} filas={filas} claveDeFila={d => d.id} cargando={isLoading} ordenable
        onFila={d => cambiar('despliegue', d.id)} filaActiva={abierto?.id ?? null}
        vacio={{ icono: <Server size={28} />, titulo: t('fde.sin_despliegues') }}
        columnas={[
          { key: 'codigo', label: t('fde.despliegue'), cabeceraDeFila: true, render: (_, d) => `${d.codigo} · ${d.nombre}`, valorOrden: d => d.codigo },
          { key: 'cliente', label: t('fde.cuenta') },
          { key: 'entorno', label: t('fde.entorno'), render: (_, d) => e('entorno', d.entorno), valorOrden: d => d.entorno },
          { key: 'estado', label: t('fde.estado'), render: (_, d) => <EstadoFde catalogo="estado_despliegue" valor={d.estado} />, valorOrden: d => d.estado },
          { key: 'version', label: t('fde.version'), render: (_, d) => d.version ?? '—' },
          { key: 'responsable', label: t('fde.responsable'), render: (_, d) => d.responsable ?? '—' },
          { key: 'actualizado', label: t('fde.actualizado'), render: (_, d) => fmtDate(d.actualizado) },
        ]} />
      {!isLoading && idAbierto && !abierto && <EmptyState compacto icon={<Server />} title={t('fde.despliegue_no_visible')} />}
      {abierto && <FichaDeDespliegue key={abierto.codigo} codigo={abierto.codigo} clientId={abierto.client_id} onClose={() => cambiar('despliegue', null)} />}
      {nuevo && <FichaDeDespliegue codigo={null} clientId={cuenta} onClose={() => setNuevo(false)} />}
    </div>
  )
}
