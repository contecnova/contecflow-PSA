/**
 * Pestaña «Del campo al producto» de `/fde` (PENDIENTE 75, docs/FDE.md §1.5).
 *
 * - Peticiones de las cuentas (portal y campo); el FDE registra las de campo (FeatureRequest con origen `campo`).
 * - Necesidades de producto ordenadas por peso (clientes, ingresos de 12 meses y urgencia). Agrupar peticiones,
 *   quitar una y decidir (aceptar con épica existente o nueva, descartar, entregada) solo con `fde.gestionar`.
 * - Parches por cliente: tareas y PR hechos «solo para este cliente» (deuda de fork), con desmarcar y marcar una
 *   tarea por su código.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { GitPullRequest, Layers, Lightbulb, Pencil, Plus, X } from 'lucide-react'
import { AccionesDeFila, BarraDeFiltros, Button, Card, Checkbox, EmptyState, EpicSelect, IconButton, Input, Modal, PieDeModal, ProjectSelect, Pulsable, Section, Segmentado, Select, Spinner, Switch, Tabla, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtNumber } from '../../utils/helpers'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { CLAVES_FDE, ESTADOS_DE_NECESIDAD, PRIORIDADES, fdeApi } from '../../services/api/fde'
import type { DecisionIn, EstadoNecesidad, Necesidad, Peticion, PeticionIn } from '../../services/api/fde'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { CamposDeNecesidad, EditarNecesidad, FichaDePeticion, type DatosDeNecesidad } from './FichasDeCampo'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'

function NuevaPeticion({ cuenta, onClose }: { cuenta: string; onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [p, setP] = useState<PeticionIn & { proyectoId: string }>({ client_id: cuenta, titulo: '', descripcion: '', prioridad: 'medium', proyectoId: '' })
  const crear = useMutation({
    mutationFn: () => fdeApi.crearPeticion({ client_id: p.client_id, proyecto: p.proyecto || null, titulo: p.titulo.trim(), descripcion: p.descripcion.trim(),
      justificacion: p.justificacion || null, area: p.area || null, prioridad: p.prioridad }),
    onSuccess: r => { toast.success(t('fde.peticion_creada', { codigo: r.codigo })); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="lg" title={t('fde.nueva_peticion')} subtitle={t('fde.nueva_peticion_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <SelectorDeCuenta required valor={p.client_id} onChange={v => setP(x => ({ ...x, client_id: v }))} />
          <ProjectSelect label={t('fde.proyecto_opcional')} value={p.proyectoId} onChange={(id, pr) => setP(x => ({ ...x, proyectoId: id, proyecto: pr?.code ?? null }))} />
          <Input className="ui-rejilla-campos__ancho" label={t('fde.titulo')} required maxLength={255} value={p.titulo} onChange={ev => setP(x => ({ ...x, titulo: ev.target.value }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('fde.descripcion')} required rows={4} maxLength={10000} value={p.descripcion} onChange={ev => setP(x => ({ ...x, descripcion: ev.target.value }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('fde.justificacion')} rows={2} maxLength={10000} value={p.justificacion ?? ''} onChange={ev => setP(x => ({ ...x, justificacion: ev.target.value }))} hint={t('fde.justificacion_ayuda')} />
          <Input label={t('fde.area')} maxLength={100} value={p.area ?? ''} onChange={ev => setP(x => ({ ...x, area: ev.target.value }))} />
          <Select label={t('fde.prioridad')} placeholder={false} value={p.prioridad} options={op('prioridad', PRIORIDADES)} onChange={ev => setP(x => ({ ...x, prioridad: ev.target.value as PeticionIn['prioridad'] }))} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={crear.isPending} disabled={!p.client_id || !p.titulo.trim() || !p.descripcion.trim()} onClick={() => crear.mutate()}>{t('fde.registrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Crear una necesidad con las peticiones elegidas o añadirlas a una existente (gestión). */
function AgruparPeticiones({ codigos, necesidades, onClose }: { codigos: string[]; necesidades: Necesidad[]; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [destino, setDestino] = useState('')
  const [n, setN] = useState<DatosDeNecesidad>({ titulo: '', descripcion: '', urgencia: 'media' })
  const guardar = useMutation({
    mutationFn: () => {
      if (destino) {
        const actual = necesidades.find(x => x.codigo === destino)
        return fdeApi.cambiarNecesidad(destino, { peticiones: [...new Set([...(actual?.peticiones ?? []).map(p => p.codigo), ...codigos])] })
      }
      return fdeApi.crearNecesidad({ titulo: n.titulo.trim(), descripcion: n.descripcion || null, urgencia: n.urgencia, peticiones: codigos })
    },
    onSuccess: r => { toast.success(t('fde.necesidad_guardada', { codigo: r.codigo })); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('fde.agrupar')} subtitle={t('fde.agrupar_ayuda', { n: codigos.length })}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Select className="ui-rejilla-campos__ancho" label={t('fde.anadir_a')} value={destino} placeholder={t('fde.necesidad_nueva')}
            options={necesidades.filter(x => x.estado === 'abierta').map(x => ({ value: x.codigo, label: `${x.codigo} · ${x.titulo}` }))}
            onChange={ev => setDestino(ev.target.value)} />
          {!destino && <CamposDeNecesidad valor={n} onChange={setN} />}
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!destino && !n.titulo.trim()} onClick={() => guardar.mutate()}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Decidir({ necesidad, onClose }: { necesidad: Necesidad; onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [estado, setEstado] = useState<EstadoNecesidad>(necesidad.estado === 'abierta' ? 'aceptada' : necesidad.estado)
  const [modo, setModo] = useState<'nueva' | 'existente'>('nueva')
  const [proyectoId, setProyectoId] = useState('')
  const [proyecto, setProyecto] = useState('')
  const [epica, setEpica] = useState('')
  const decidir = useMutation({
    mutationFn: () => {
      const d: DecisionIn = { estado }
      if (estado === 'aceptada' && !necesidad.epica) {
        if (modo === 'existente') d.epica_id = epica || null
        else d.proyecto = proyecto || null
      }
      return fdeApi.decidir(necesidad.codigo, d)
    },
    onSuccess: () => { toast.success(t('fde.decision_guardada')); qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('fde.decidir_necesidad', { codigo: necesidad.codigo })} subtitle={necesidad.titulo}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Select className="ui-rejilla-campos__ancho" label={t('fde.estado')} placeholder={false} value={estado} options={op('estado_necesidad', ESTADOS_DE_NECESIDAD)} onChange={ev => setEstado(ev.target.value as EstadoNecesidad)} />
          {estado === 'aceptada' && !necesidad.epica && <>
            <div className="ui-rejilla-campos__ancho">
              <Segmentado aria-label={t('fde.epica')} valor={modo} onChange={v => setModo(v as 'nueva' | 'existente')}
                opciones={[{ valor: 'nueva', etiqueta: t('fde.epica_nueva') }, { valor: 'existente', etiqueta: t('fde.epica_existente') }]} />
            </div>
            <ProjectSelect label={modo === 'nueva' ? t('fde.proyecto_de_la_epica') : t('fde.proyecto')} value={proyectoId}
              onChange={(id, p) => { setProyectoId(id); setProyecto(p?.code ?? ''); setEpica('') }} />
            {modo === 'existente' && (
              // EpicSelect no lleva etiqueta propia: la etiqueta envuelve al desplegable (asociación implícita).
              <label className="ui-field">
                <span className="uiinde-estiloetiqueta">{t('fde.epica')}</span>
                <EpicSelect projectId={proyectoId || undefined} value={epica} onChange={id => setEpica(id)} />
              </label>
            )}
          </>}
        </div>
        {necesidad.epica && <p className="u-text2-sm">{t('fde.ya_tiene_epica')}: <Link to={necesidad.epica.ruta}>{necesidad.epica.titulo}</Link></p>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={decidir.isPending} onClick={() => decidir.mutate()}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Necesidades({ gestiona }: { gestiona: boolean }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const moneda = useFormatoMoneda()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const [estado, setEstado] = useState('')
  const [decidir, setDecidir] = useState<Necesidad | null>(null)
  const [editar, setEditar] = useState<Necesidad | null>(null)
  const [peticion, setPeticion] = useState<Peticion | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_FDE.necesidades(estado), queryFn: () => fdeApi.necesidades(estado || undefined) })
  const quitar = useMutation({
    mutationFn: ({ n, p }: { n: string; p: string }) => fdeApi.quitarPeticion(n, p),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_FDE.todo }),
    onError: aviso,
  })
  return (
    <Section title={t('fde.necesidades')} subtitle={t('fde.necesidades_ayuda')}
      actions={<Select suelto aria-label={t('fde.estado')} value={estado} placeholder={t('fde.todos_los_estados')}
        options={ESTADOS_DE_NECESIDAD.map(v => ({ value: v, label: e('estado_necesidad', v) }))} onChange={ev => setEstado(ev.target.value)} />}>
      {isLoading ? <Spinner /> : data.length === 0 ? <EmptyState compacto icon={<Layers />} title={t('fde.sin_necesidades')} /> : (
        <div className="u-stack-12">
          {data.map(n => (
            <Card key={n.codigo} tamano="compacto">
              <div className="ds-row-between">
                <span className="u-base-700">{n.codigo} · {n.titulo}</span>
                <AccionesDeFila>
                  <EstadoFde catalogo="urgencia" valor={n.urgencia} />
                  <EstadoFde catalogo="estado_necesidad" valor={n.estado} />
                  {gestiona && <Button variant="ghost" icon={<Pencil />} onClick={() => setEditar(n)}>{t('common.edit')}</Button>}
                  {gestiona && <Button variant="secondary" onClick={() => setDecidir(n)}>{t('fde.decidir')}</Button>}
                </AccionesDeFila>
              </div>
              {n.descripcion && <p className="u-text2-sm">{n.descripcion}</p>}
              <p className="u-text3-sm">
                {t('fde.peso_resumen', { peso: fmtNumber(n.peso.valor, 1), clientes: n.peso.clientes, ingresos: moneda(n.peso.ingresos_12m, { decimales: 0 }), factor: fmtNumber(n.peso.factor_urgencia, 2) })}
              </p>
              {n.epica && <p className="u-text2-sm">{t('fde.epica')}: <EnlaceAFicha tipo="epica" id={n.epica.id} nombre={`${n.epica.proyecto} · ${n.epica.titulo}`} /></p>}
              {n.peticiones.length > 0 && (
                <ul className="fde-lista">
                  {n.peticiones.map(p => (
                    <li key={p.codigo} className="u-row-center-8">
                      <Pulsable type="button" className="ficha-enlace" onClick={() => setPeticion(p)}>{p.codigo} · {p.titulo}{p.cliente ? ` (${p.cliente})` : ''}</Pulsable>
                      {gestiona && n.estado === 'abierta' && (
                        <IconButton ariaLabel={t('fde.quitar_peticion', { codigo: p.codigo })} onClick={() => quitar.mutate({ n: n.codigo, p: p.codigo })}><X size={14} /></IconButton>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          ))}
        </div>
      )}
      {decidir && <Decidir necesidad={decidir} onClose={() => setDecidir(null)} />}
      {editar && <EditarNecesidad necesidad={editar} onClose={() => setEditar(null)} />}
      {peticion && <FichaDePeticion peticion={peticion} onClose={() => setPeticion(null)} />}
    </Section>
  )
}

function Parches({ cuenta, onCuenta }: { cuenta: string; onCuenta: (v: string) => void }) {
  const t = useAppT()
  const aviso = useAvisoDeError()
  const toast = useToast()
  const qc = useQueryClient()
  const [codigo, setCodigo] = useState('')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FDE.parches(cuenta), queryFn: () => fdeApi.parches(cuenta), enabled: !!cuenta })
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_FDE.parches(cuenta) })
  const tarea = useMutation({ mutationFn: ({ c, si }: { c: string; si: boolean }) => fdeApi.marcarTarea(c, si),
    onSuccess: (_, v) => { if (v.si) { toast.success(t('fde.tarea_marcada')); setCodigo('') } refrescar() }, onError: aviso })
  const pr = useMutation({ mutationFn: ({ id, si }: { id: string; si: boolean }) => fdeApi.marcarPr(id, si), onSuccess: refrescar, onError: aviso })
  return (
    <Section title={t('fde.parches')} subtitle={t('fde.parches_ayuda')}>
      <BarraDeFiltros>
        <SelectorDeCuenta suelto valor={cuenta} onChange={onCuenta} />
        {cuenta && (
          <form className="u-row-center-8" onSubmit={ev => { ev.preventDefault(); if (codigo.trim()) tarea.mutate({ c: codigo.trim(), si: true }) }}>
            <Input aria-label={t('fde.codigo_de_tarea')} placeholder={t('fde.codigo_de_tarea')} value={codigo} maxLength={30} onChange={ev => setCodigo(ev.target.value)} />
            <Button type="submit" variant="secondary" disabled={!codigo.trim()} loading={tarea.isPending}>{t('fde.marcar_tarea')}</Button>
          </form>
        )}
      </BarraDeFiltros>
      {!cuenta ? <p className="u-hint">{t('fde.elige_cuenta_parches')}</p> : isLoading || !data ? <Spinner /> : (
        <div className="u-stack-12">
          <Tabla etiqueta={t('fde.tareas_parche')} filas={data.tareas} claveDeFila={x => x.codigo} densidad="compacta"
            vacio={{ titulo: t('fde.sin_tareas_parche') }}
            columnas={[
              { key: 'codigo', label: t('fde.tarea'), cabeceraDeFila: true, render: (_, x) => `${x.codigo} · ${x.titulo}` },
              { key: 'estado', label: t('fde.estado'), render: (_, x) => t(`estado.${x.estado}`, x.estado) },
              { key: 'solo', label: t('fde.solo_para_cliente'), render: (_, x) => (
                <Switch checked aria-label={t('fde.desmarcar', { codigo: x.codigo })} onChange={si => tarea.mutate({ c: x.codigo, si })} />
              ) },
            ]} />
          <Tabla etiqueta={t('fde.prs_parche')} filas={data.prs} claveDeFila={x => x.id} densidad="compacta"
            vacio={{ icono: <GitPullRequest size={28} />, titulo: t('fde.sin_prs_parche') }}
            columnas={[
              { key: 'numero', label: t('fde.pr'), cabeceraDeFila: true, render: (_, x) => (x.url
                ? <a href={x.url} target="_blank" rel="noopener noreferrer">{x.repositorio} #{x.numero} · {x.titulo}</a>
                : `${x.repositorio} #${x.numero} · ${x.titulo}`) },
              { key: 'estado', label: t('fde.estado'), render: (_, x) => t(`estado.${x.estado}`, x.estado) },
              { key: 'solo', label: t('fde.solo_para_cliente'), render: (_, x) => (
                <Switch checked aria-label={t('fde.desmarcar', { codigo: `${x.repositorio} #${x.numero}` })} onChange={si => pr.mutate({ id: x.id, si })} />
              ) },
            ]} />
        </div>
      )}
    </Section>
  )
}

export default function CampoFde({ cuenta, onCuenta }: { cuenta: string; onCuenta: (clientId: string) => void }) {
  const t = useAppT()
  const gestiona = useAuth().puede('fde.gestionar')
  const [origen, setOrigen] = useState('')
  const [sinNecesidad, setSinNecesidad] = useState(false)
  const [nueva, setNueva] = useState(false)
  const [sel, setSel] = useState<string[]>([])
  const [agrupar, setAgrupar] = useState(false)
  const [abierta, setAbierta] = useState<Peticion | null>(null)
  const { data: peticiones = [], isLoading } = useQuery({
    queryKey: [...CLAVES_FDE.peticiones(cuenta, origen), sinNecesidad],
    queryFn: () => fdeApi.peticiones({ client_id: cuenta || undefined, origen: origen || undefined, sin_necesidad: sinNecesidad || undefined }),
  })
  const necesidades = useQuery({ queryKey: CLAVES_FDE.necesidades(''), queryFn: () => fdeApi.necesidades(), enabled: gestiona && agrupar })
  return (
    <div className="u-stack-20">
      <Section title={t('fde.peticiones')} subtitle={t('fde.peticiones_ayuda')}>
        <BarraDeFiltros acciones={(
          <>
            {gestiona && <Button variant="secondary" icon={<Layers />} disabled={sel.length === 0} onClick={() => setAgrupar(true)}>{t('fde.agrupar_n', { n: sel.length })}</Button>}
            <Button icon={<Plus />} onClick={() => setNueva(true)}>{t('fde.nueva_peticion')}</Button>
          </>
        )}>
          <SelectorDeCuenta suelto todas valor={cuenta} onChange={onCuenta} />
          <Segmentado aria-label={t('fde.origen')} valor={origen} onChange={setOrigen}
            opciones={[{ valor: '', etiqueta: t('fde.todas') }, { valor: 'campo', etiqueta: t('fde.origen_campo') }, { valor: 'portal', etiqueta: t('fde.origen_portal') }]} />
          <Checkbox label={t('fde.sin_necesidad')} checked={sinNecesidad} onChange={setSinNecesidad} />
        </BarraDeFiltros>
        <Tabla<Peticion> etiqueta={t('fde.peticiones')} filas={peticiones} claveDeFila={p => p.codigo} cargando={isLoading} ordenable onFila={setAbierta}
          seleccion={gestiona ? sel : undefined} onSeleccion={gestiona ? (c => setSel(c.map(String))) : undefined}
          vacio={{ icono: <Lightbulb size={28} />, titulo: t('fde.sin_peticiones') }}
          columnas={[
            { key: 'codigo', label: t('fde.peticion'), cabeceraDeFila: true, render: (_, p) => `${p.codigo} · ${p.titulo}`, valorOrden: p => p.codigo },
            { key: 'cliente', label: t('fde.cuenta'), render: (_, p) => <EnlaceAFicha tipo="cliente" id={p.client_id} nombre={p.cliente} /> },
            { key: 'proyecto', label: t('fde.proyecto'), render: (_, p) => <EnlaceAFicha tipo="proyecto" id={p.project_id} codigo={p.proyecto} nombre={p.proyecto_nombre} /> },
            { key: 'prioridad', label: t('fde.prioridad'), render: (_, p) => <EstadoFde catalogo="prioridad" valor={p.prioridad} /> },
            { key: 'estado', label: t('fde.estado'), render: (_, p) => <EstadoFde catalogo="estado_peticion" valor={p.estado} /> },
            { key: 'origen', label: t('fde.origen'), render: (_, p) => (p.origen ? t(`fde.origen_${p.origen}`) : '—') },
            { key: 'creada', label: t('fde.creada'), render: (_, p) => fmtDate(p.creada) },
          ]} />
      </Section>
      <Necesidades gestiona={gestiona} />
      <Parches cuenta={cuenta} onCuenta={onCuenta} />
      {nueva && <NuevaPeticion cuenta={cuenta} onClose={() => setNueva(false)} />}
      {abierta && <FichaDePeticion peticion={abierta} onClose={() => setAbierta(null)} />}
      {agrupar && (necesidades.isLoading ? <Spinner /> : (
        <AgruparPeticiones codigos={sel} necesidades={necesidades.data ?? []} onClose={() => { setAgrupar(false); setSel([]) }} />
      ))}
    </div>
  )
}
