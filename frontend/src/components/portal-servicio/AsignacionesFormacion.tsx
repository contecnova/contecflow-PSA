/**
 * Pestañas «Asignaciones» y «Reglas» de `/formacion-portal` (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.3):
 *
 * - Asignar un curso publicado en 4 niveles (todos, un cliente, un papel —de un cliente o de todos— o una persona),
 *   obligatorio con plazo (días o fecha) o recomendado. Quitar una asignación conserva el avance.
 * - Reglas automáticas: al dar de alta un usuario, al publicar una alerta (de un tipo) o al activar un despliegue.
 *
 * Clientes y personas salen de `GET /portal-alertas/opciones` (código · nombre; nombre · correo). Sin el permiso de
 * alertas, el cliente se elige con el selector de clientes de siempre y el nivel «persona» no se ofrece.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, UserCheck, Zap } from 'lucide-react'
import {
  Aviso, BarraDeFiltros, Button, CampoFecha, Checkbox, ClientSelect, Input, Modal, PieDeModal, Select, StatusBadge, Switch, Tabla,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import {
  CLAVES_PS, EVENTOS_DE_REGLA, NIVELES_DE_ASIGNACION, TIPOS_DE_ALERTA, formacionApi,
} from '../../services/api/portalServicio'
import type { Asignacion, EventoRegla, NivelAsignacion, Regla } from '../../services/api/portalServicio'
import { textoCliente, textoPersona, useAvisoDeErrorPS, useEtiquetaPS, useOpcionesPS } from './comun'
import { useTextoPapel } from './destino'
import EnlaceARuta from '../fichas/EnlaceARuta'

/** Cursos publicados (lo único que se puede asignar) como opciones «código · título». */
function useCursosPublicados() {
  const { data = [] } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'publicados'], queryFn: () => formacionApi.cursos({ estado: 'publicado' }) })
  return data.map(c => ({ value: c.codigo, label: `${c.codigo} · ${c.titulo}` }))
}

/** Clientes, papeles y personas del portal (`GET /formacion-portal/opciones`, con `formacion.gestionar`). */
function useOpcionesDelPortal() {
  const { data } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'opciones'], queryFn: formacionApi.opciones, staleTime: 60_000 })
  return { conOpciones: true, opciones: data }
}

function SelectorDeCliente({ valor, onChange, label, opcional }: { valor: string; onChange: (v: string) => void; label: string; opcional?: boolean }) {
  const t = useAppT()
  const { conOpciones, opciones } = useOpcionesDelPortal()
  if (!conOpciones) return <ClientSelect label={label} required={!opcional} value={valor} onChange={id => onChange(id)} placeholder={opcional ? t('portalServicio.todos_los_clientes') : undefined} />
  return (
    <Select label={label} required={!opcional} placeholder={opcional ? t('portalServicio.todos_los_clientes') : t('portalServicio.elige_cliente')} value={valor}
      options={(opciones?.clientes ?? []).map(c => ({ value: c.valor, label: c.codigo ? `${c.codigo} · ${c.nombre}` : c.nombre }))}
      onChange={e => onChange(e.target.value)} />
  )
}

function NuevaAsignacion({ onClose }: { onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const papel = useTextoPapel()
  const cursos = useCursosPublicados()
  const { conOpciones, opciones } = useOpcionesDelPortal()
  const [f, setF] = useState({ curso: '', nivel: 'todos' as NivelAsignacion, client_id: '', papel: '', client_user_id: '',
    obligatoria: false, plazo_dias: '', plazo: '' })
  const poner = (c: Partial<typeof f>) => setF(x => ({ ...x, ...c }))
  const niveles = NIVELES_DE_ASIGNACION.filter(n => n !== 'persona' || conOpciones)
  const papeles = opciones?.papeles ?? ['administrador', 'usuario_clave', 'responsable_formacion']
  const completo = !!f.curso && (f.nivel !== 'cliente' || !!f.client_id) && (f.nivel !== 'rol' || !!f.papel) && (f.nivel !== 'persona' || !!f.client_user_id)
  const crear = useMutation({
    mutationFn: () => formacionApi.asignar({
      curso: f.curso, nivel: f.nivel, obligatoria: f.obligatoria,
      client_id: (f.nivel === 'cliente' || f.nivel === 'rol') && f.client_id ? f.client_id : null,
      papel: f.nivel === 'rol' ? f.papel : null, client_user_id: f.nivel === 'persona' ? f.client_user_id : null,
      plazo_dias: f.obligatoria && f.plazo_dias ? Number(f.plazo_dias) : null, plazo: f.obligatoria && f.plazo ? f.plazo : null,
    }),
    onSuccess: r => { toast.success(t('portalServicio.asignacion_creada', { n: r.inscripciones })); qc.invalidateQueries({ queryKey: CLAVES_PS.formacion }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('portalServicio.nueva_asignacion')} subtitle={t('portalServicio.asignacion_ayuda')}>
      <div className="u-stack-16">
        {cursos.length === 0 && <Aviso tono="info">{t('portalServicio.sin_publicados')}</Aviso>}
        <div className="ui-rejilla-campos">
          <Select label={t('portalServicio.curso')} required placeholder={t('portalServicio.elige_curso')} value={f.curso} options={cursos} onChange={e => poner({ curso: e.target.value })} />
          <Select label={t('portalServicio.nivel_asignacion')} placeholder={false} value={f.nivel} options={op('nivel_asig', niveles)} onChange={e => poner({ nivel: e.target.value as NivelAsignacion })} />
          {(f.nivel === 'cliente' || f.nivel === 'rol') && (
            <SelectorDeCliente label={t('portalServicio.cliente')} opcional={f.nivel === 'rol'} valor={f.client_id} onChange={v => poner({ client_id: v })} />
          )}
          {f.nivel === 'rol' && (
            <Select label={t('portalServicio.papel')} required placeholder={t('portalServicio.elige_papel')} value={f.papel}
              options={papeles.map(p => ({ value: p, label: papel(p) }))} onChange={e => poner({ papel: e.target.value })} />
          )}
          {f.nivel === 'persona' && (
            <Select label={t('portalServicio.persona')} required placeholder={t('portalServicio.elige_persona')} value={f.client_user_id}
              options={(opciones?.personas ?? []).map(p => ({ value: p.valor, label: [p.nombre, p.correo].filter(Boolean).join(' · ') }))}
              onChange={e => poner({ client_user_id: e.target.value })} />
          )}
          <Checkbox label={t('portalServicio.obligatoria')} ayuda={t('portalServicio.obligatoria_ayuda')} checked={f.obligatoria} onChange={m => poner({ obligatoria: m })} />
          {f.obligatoria && <CamposDePlazo valor={f} onChange={poner} />}
        </div>
        {!conOpciones && <p className="u-hint">{t('portalServicio.sin_personas_ayuda')}</p>}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={crear.isPending} disabled={!completo} onClick={() => crear.mutate()}>{t('portalServicio.asignar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

interface Plazo { plazo_dias: string; plazo: string }

/** Días desde que se asigna o una fecha: poner uno quita el otro. */
function CamposDePlazo({ valor, onChange }: { valor: Plazo; onChange: (v: Plazo) => void }) {
  const t = useAppT()
  return <>
    <Input label={t('portalServicio.plazo_dias')} type="number" min={1} max={3650} value={valor.plazo_dias} onChange={e => onChange({ plazo_dias: e.target.value, plazo: '' })} />
    <CampoFecha label={t('portalServicio.plazo_fecha')} value={valor.plazo} onChange={v => onChange({ plazo: v, plazo_dias: '' })} />
  </>
}

function CambiarPlazo({ asignacion, onClose }: { asignacion: Asignacion; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const [f, setF] = useState<Plazo>({ plazo_dias: asignacion.plazo_dias ? String(asignacion.plazo_dias) : '', plazo: asignacion.plazo ?? '' })
  const guardar = useMutation({
    mutationFn: () => formacionApi.cambiarPlazo(asignacion.clave, { plazo_dias: f.plazo_dias ? Number(f.plazo_dias) : null, plazo: f.plazo || null }),
    onSuccess: r => { toast.success(t('portalServicio.plazo_cambiado', { n: r.inscripciones })); qc.invalidateQueries({ queryKey: CLAVES_PS.formacion }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="sm" title={t('portalServicio.cambiar_plazo')} subtitle={asignacion.curso ? `${asignacion.curso.codigo} · ${asignacion.curso.titulo}` : undefined}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos"><CamposDePlazo valor={f} onChange={setF} /></div>
        <p className="u-hint">{t('portalServicio.cambiar_plazo_ayuda')}</p>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function AsignacionesFormacion() {
  const t = useAppT()
  const e = useEtiquetaPS()
  const papel = useTextoPapel()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const cursos = useCursosPublicados()
  const [curso, setCurso] = useState('')
  const [nueva, setNueva] = useState(false)
  const [conPlazo, setConPlazo] = useState<Asignacion | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'asignaciones', curso], queryFn: () => formacionApi.asignaciones({ curso }) })
  const quitar = useMutation({
    mutationFn: (clave: string) => formacionApi.quitar(clave),
    onSuccess: () => { toast.success(t('portalServicio.asignacion_quitada')); qc.invalidateQueries({ queryKey: CLAVES_PS.formacion }) },
    onError: aviso,
  })
  const aQuien = (a: Asignacion) => {
    if (a.nivel === 'cliente') return textoCliente(a.cliente)
    if (a.nivel === 'rol') return `${a.papel ? papel(a.papel) : '—'} · ${a.cliente ? textoCliente(a.cliente) : t('portalServicio.todos_los_clientes')}`
    if (a.nivel === 'persona') return textoPersona(a.persona)
    return t('portalServicio.todos_los_clientes')
  }
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNueva(true)}>{t('portalServicio.nueva_asignacion')}</Button>}>
        <Select suelto aria-label={t('portalServicio.curso')} placeholder={t('portalServicio.todos_los_cursos')} value={curso} options={cursos} onChange={ev => setCurso(ev.target.value)} />
      </BarraDeFiltros>
      <Tabla<Asignacion> etiqueta={t('portalServicio.pestana_asignaciones')} filas={data} cargando={isLoading} claveDeFila={a => a.clave} ordenable
        vacio={{ icono: <UserCheck size={28} />, titulo: t('portalServicio.sin_asignaciones') }}
        columnas={[
          { key: 'curso', label: t('portalServicio.curso'), cabeceraDeFila: true, render: (_, a) => (a.curso ? <EnlaceARuta a={`/formacion-portal?curso=${encodeURIComponent(a.curso.codigo)}`}>{a.curso.codigo} · {a.curso.titulo}</EnlaceARuta> : '—'), valorOrden: a => a.curso?.codigo },
          { key: 'nivel', label: t('portalServicio.nivel_asignacion'), render: (_, a) => e('nivel_asig', a.nivel), valorOrden: a => a.nivel },
          { key: 'a_quien', label: t('portalServicio.a_quien'), render: (_, a) => aQuien(a), sortable: false },
          { key: 'obligatoria', label: t('portalServicio.obligatoria'), render: (_, a) => (
            <StatusBadge kind={a.obligatoria ? 'warning' : 'neutral'} caps={false}>{a.obligatoria ? t('portalServicio.obligatoria') : t('portalServicio.recomendada')}</StatusBadge>) },
          { key: 'plazo', label: t('portalServicio.plazo'), render: (_, a) => (a.plazo ? fmtDate(a.plazo) : a.plazo_dias ? t('portalServicio.n_dias', { n: a.plazo_dias }) : '—') },
          { key: 'origen', label: t('portalServicio.origen'), render: (_, a) => e('origen', a.origen) },
          { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('portalServicio.acciones')}</span>, render: (_, a) => (a.activa
            ? <span className="u-actions-8">
                {a.obligatoria && <Button size="sm" variant="ghost" onClick={() => setConPlazo(a)}>{t('portalServicio.cambiar_plazo')}</Button>}
                <Button size="sm" variant="ghost" loading={quitar.isPending && quitar.variables === a.clave} onClick={() => quitar.mutate(a.clave)}>{t('portalServicio.quitar')}</Button>
              </span>
            : <StatusBadge kind="neutral" caps={false}>{t('portalServicio.inactiva')}</StatusBadge>) },
        ]} />
      {nueva && <NuevaAsignacion onClose={() => setNueva(false)} />}
      {conPlazo && <CambiarPlazo asignacion={conPlazo} onClose={() => setConPlazo(null)} />}
    </div>
  )
}

function NuevaRegla({ onClose }: { onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const cursos = useCursosPublicados()
  const [f, setF] = useState({ evento: 'alta_usuario' as EventoRegla, curso: '', tipo_alerta: '', obligatoria: true, plazo_dias: '' })
  const poner = (c: Partial<typeof f>) => setF(x => ({ ...x, ...c }))
  const crear = useMutation({
    mutationFn: () => formacionApi.crearRegla({ evento: f.evento, curso: f.curso, obligatoria: f.obligatoria,
      tipo_alerta: f.evento === 'alerta' && f.tipo_alerta ? f.tipo_alerta : null, plazo_dias: f.plazo_dias ? Number(f.plazo_dias) : null }),
    onSuccess: () => { toast.success(t('portalServicio.regla_creada')); qc.invalidateQueries({ queryKey: CLAVES_PS.formacion }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={t('portalServicio.nueva_regla')} subtitle={t('portalServicio.regla_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Select label={t('portalServicio.evento')} placeholder={false} value={f.evento} options={op('evento', EVENTOS_DE_REGLA)} onChange={e => poner({ evento: e.target.value as EventoRegla })} />
          <Select label={t('portalServicio.curso')} required placeholder={t('portalServicio.elige_curso')} value={f.curso} options={cursos} onChange={e => poner({ curso: e.target.value })} />
          {f.evento === 'alerta' && (
            <Select label={t('portalServicio.tipo_alerta')} placeholder={t('portalServicio.todos_los_tipos')} value={f.tipo_alerta} options={op('tipo', TIPOS_DE_ALERTA)} onChange={e => poner({ tipo_alerta: e.target.value })} />
          )}
          <Checkbox label={t('portalServicio.obligatoria')} checked={f.obligatoria} onChange={m => poner({ obligatoria: m })} />
          <Input label={t('portalServicio.plazo_dias')} type="number" min={1} max={3650} value={f.plazo_dias} onChange={e => poner({ plazo_dias: e.target.value })} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={crear.isPending} disabled={!f.curso} onClick={() => crear.mutate()}>{t('portalServicio.crear')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export function ReglasFormacion() {
  const t = useAppT()
  const e = useEtiquetaPS()
  const toast = useToast()
  const aviso = useAvisoDeErrorPS()
  const qc = useQueryClient()
  const [nueva, setNueva] = useState(false)
  const { data = [], isLoading } = useQuery({ queryKey: [...CLAVES_PS.formacion, 'reglas'], queryFn: formacionApi.reglas })
  const activar = useMutation({
    mutationFn: ({ clave, activa }: { clave: string; activa: boolean }) => formacionApi.activarRegla(clave, activa),
    onSuccess: r => { toast.success(t(r.activa ? 'portalServicio.regla_activada' : 'portalServicio.regla_pausada')); qc.invalidateQueries({ queryKey: [...CLAVES_PS.formacion, 'reglas'] }) },
    onError: aviso,
  })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNueva(true)}>{t('portalServicio.nueva_regla')}</Button>}>
        <p className="u-hint">{t('portalServicio.reglas_ayuda')}</p>
      </BarraDeFiltros>
      <Tabla<Regla> etiqueta={t('portalServicio.pestana_reglas')} filas={data} cargando={isLoading} claveDeFila={r => r.clave} ordenable
        vacio={{ icono: <Zap size={28} />, titulo: t('portalServicio.sin_reglas') }}
        columnas={[
          { key: 'evento', label: t('portalServicio.evento'), cabeceraDeFila: true, render: (_, r) => e('evento', r.evento), valorOrden: r => r.evento },
          { key: 'tipo_alerta', label: t('portalServicio.tipo_alerta'), render: (_, r) => (r.evento === 'alerta' ? (r.tipo_alerta ? e('tipo', r.tipo_alerta) : t('portalServicio.todos_los_tipos')) : '—') },
          { key: 'curso', label: t('portalServicio.curso'), render: (_, r) => (r.curso ? `${r.curso.codigo} · ${r.curso.titulo}` : '—'), valorOrden: r => r.curso?.codigo },
          { key: 'obligatoria', label: t('portalServicio.obligatoria'), render: (_, r) => (r.obligatoria ? t('portalServicio.obligatoria') : t('portalServicio.recomendada')) },
          { key: 'plazo_dias', label: t('portalServicio.plazo'), render: (_, r) => (r.plazo_dias ? t('portalServicio.n_dias', { n: r.plazo_dias }) : '—') },
          { key: 'activa', label: t('portalServicio.activa'), sortable: false, render: (_, r) => (
            <Switch aria-label={t('portalServicio.activa')} checked={r.activa} disabled={activar.isPending}
              onChange={m => activar.mutate({ clave: r.clave, activa: m })} />) },
        ]} />
      {nueva && <NuevaRegla onClose={() => setNueva(false)} />}
    </div>
  )
}
