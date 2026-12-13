/**
 * Pestaña «Activos» de `/fde` (PENDIENTE 75, docs/FDE.md §1.6): catálogo de piezas reutilizables (conectores,
 * scripts, plantillas…) con buscador por texto, tipo y estado, y sus usos por cliente. Proponer un activo lo deja
 * en borrador; validarlo o darlo por obsoleto es de gestión (`fde.gestionar`).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Package, Plus, Trash2 } from 'lucide-react'
import { BarraDeFiltros, Buscador, Button, CampoFecha, IconButton, Input, Modal, PieDeModal, Select, Tabla, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate } from '../../utils/helpers'
import { CLAVES_FDE, ESTADOS_DE_ACTIVO, TIPOS_DE_ACTIVO, fdeApi } from '../../services/api/fde'
import type { Activo, ActivoIn, UsoDeActivo } from '../../services/api/fde'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'

function FichaDeActivo({ activo, onClose }: { activo: Activo | null; onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const gestiona = useAuth().puede('fde.gestionar')
  const [f, setF] = useState<Required<Omit<ActivoIn, 'estado'>> & { estado: string }>({
    nombre: activo?.nombre ?? '', tipo: activo?.tipo ?? 'conector', descripcion: activo?.descripcion ?? '',
    repositorio: activo?.repositorio ?? '', version: activo?.version ?? '', estado: activo?.estado ?? 'borrador',
  })
  const [uso, setUso] = useState({ client_id: '', despliegue: '', version_usada: '', desde: '' })
  const despliegues = useQuery({
    queryKey: CLAVES_FDE.despliegues(uso.client_id, false),
    queryFn: () => fdeApi.despliegues({ client_id: uso.client_id }),
    enabled: !!uso.client_id,
  })
  const refrescar = () => qc.invalidateQueries({ queryKey: ['fde', 'activos'] })
  const guardar = useMutation({
    mutationFn: () => {
      const d: ActivoIn = { nombre: f.nombre.trim(), tipo: f.tipo, descripcion: f.descripcion || null, repositorio: f.repositorio || null, version: f.version || null }
      if (activo && f.estado !== activo.estado) d.estado = f.estado as ActivoIn['estado']
      return activo ? fdeApi.cambiarActivo(activo.codigo, d) : fdeApi.crearActivo(d)
    },
    onSuccess: () => { toast.success(t('fde.guardado')); refrescar(); onClose() },
    onError: aviso,
  })
  const anotar = useMutation({
    mutationFn: () => fdeApi.anotarUso(activo?.codigo ?? '', { client_id: uso.client_id, despliegue: uso.despliegue || null, version_usada: uso.version_usada || null, desde: uso.desde || null }),
    onSuccess: () => { toast.success(t('fde.uso_anotado')); setUso({ client_id: '', despliegue: '', version_usada: '', desde: '' }); refrescar() },
    onError: aviso,
  })
  const quitar = useMutation({ mutationFn: (u: UsoDeActivo) => fdeApi.quitarUso(activo?.codigo ?? '', u.id), onSuccess: refrescar, onError: aviso })
  // Validar u obsoleto es de gestión: sin ella solo se ve el estado actual (y borrador al proponer).
  const estados = gestiona ? ESTADOS_DE_ACTIVO : ESTADOS_DE_ACTIVO.filter(v => v === f.estado)
  return (
    <Modal open onClose={onClose} size="xl" title={activo ? `${activo.codigo} · ${activo.nombre}` : t('fde.nuevo_activo')} subtitle={t('fde.activo_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input label={t('fde.nombre')} required maxLength={255} value={f.nombre} onChange={ev => setF(x => ({ ...x, nombre: ev.target.value }))} />
          <Select label={t('fde.tipo')} placeholder={false} value={f.tipo} options={op('tipo_activo', TIPOS_DE_ACTIVO)} onChange={ev => setF(x => ({ ...x, tipo: ev.target.value as Activo['tipo'] }))} />
          <Input label={t('fde.version')} maxLength={60} value={f.version ?? ''} onChange={ev => setF(x => ({ ...x, version: ev.target.value }))} />
          {activo && <Select label={t('fde.estado')} placeholder={false} value={f.estado} disabled={!gestiona} options={op('estado_activo', estados)}
            onChange={ev => setF(x => ({ ...x, estado: ev.target.value }))} hint={gestiona ? undefined : t('fde.estado_activo_ayuda')} />}
          <Input className="ui-rejilla-campos__ancho" label={t('fde.repositorio_o_ruta')} maxLength={500} value={f.repositorio ?? ''} onChange={ev => setF(x => ({ ...x, repositorio: ev.target.value }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('fde.descripcion')} rows={4} maxLength={10000} value={f.descripcion ?? ''} onChange={ev => setF(x => ({ ...x, descripcion: ev.target.value }))} />
        </div>
        {activo && (
          <section className="u-stack-12" aria-label={t('fde.usos')}>
            <h3 className="ds-eyebrow">{t('fde.usos')}</h3>
            <Tabla<UsoDeActivo> etiqueta={t('fde.usos')} filas={activo.usos} claveDeFila={u => u.id} densidad="compacta"
              vacio={{ titulo: t('fde.sin_usos') }}
              columnas={[
                { key: 'cliente', label: t('fde.cuenta'), cabeceraDeFila: true, render: (_, u) => u.cliente ?? '—' },
                { key: 'despliegue', label: t('fde.despliegue'), render: (_, u) => u.despliegue ?? '—' },
                { key: 'version_usada', label: t('fde.version_usada'), render: (_, u) => u.version_usada ?? '—' },
                { key: 'desde', label: t('fde.desde'), render: (_, u) => fmtDate(u.desde) },
                { key: 'acciones', sortable: false, label: <span className="u-sr-only">{t('fde.acciones')}</span>, render: (_, u) => (
                  <IconButton variante="caja" ariaLabel={t('fde.quitar_uso', { cliente: u.cliente ?? '' })} onClick={() => quitar.mutate(u)}><Trash2 size={14} /></IconButton>
                ) },
              ]} />
            <div className="ui-rejilla-campos">
              <SelectorDeCuenta valor={uso.client_id} onChange={v => setUso(x => ({ ...x, client_id: v, despliegue: '' }))} />
              <Select label={t('fde.despliegue_opcional')} value={uso.despliegue} disabled={!uso.client_id}
                options={(despliegues.data ?? []).map(d => ({ value: d.codigo, label: `${d.codigo} · ${d.nombre}` }))} onChange={ev => setUso(x => ({ ...x, despliegue: ev.target.value }))} />
              <Input label={t('fde.version_usada')} maxLength={60} value={uso.version_usada} onChange={ev => setUso(x => ({ ...x, version_usada: ev.target.value }))} />
              <CampoFecha label={t('fde.desde')} value={uso.desde} onChange={v => setUso(x => ({ ...x, desde: v }))} />
              <div className="ui-rejilla-campos__accion">
                <Button variant="secondary" icon={<Plus />} disabled={!uso.client_id} loading={anotar.isPending} onClick={() => anotar.mutate()}>{t('fde.anotar_uso')}</Button>
              </div>
            </div>
          </section>
        )}
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!f.nombre.trim()} onClick={() => guardar.mutate()}>{activo ? t('fde.guardar') : t('fde.proponer')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function ActivosFde() {
  const t = useAppT()
  const e = useEtiquetaFde()
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [estado, setEstado] = useState('')
  const [abierto, setAbierto] = useState<string | null>(null)
  const [nuevo, setNuevo] = useState(false)
  const { data: filas = [], isLoading } = useQuery({ queryKey: CLAVES_FDE.activos(q, tipo, estado), queryFn: () => fdeApi.activos({ q, tipo, estado }) })
  const activo = abierto ? filas.find(a => a.codigo === abierto) ?? null : null
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNuevo(true)}>{t('fde.nuevo_activo')}</Button>}>
        <Buscador value={q} onChange={setQ} retardo={300} placeholder={t('fde.buscar_activos')} aria-label={t('fde.buscar_activos')} />
        <Select suelto aria-label={t('fde.tipo')} value={tipo} placeholder={t('fde.todos_los_tipos')}
          options={TIPOS_DE_ACTIVO.map(v => ({ value: v, label: e('tipo_activo', v) }))} onChange={ev => setTipo(ev.target.value)} />
        <Select suelto aria-label={t('fde.estado')} value={estado} placeholder={t('fde.todos_los_estados')}
          options={ESTADOS_DE_ACTIVO.map(v => ({ value: v, label: e('estado_activo', v) }))} onChange={ev => setEstado(ev.target.value)} />
      </BarraDeFiltros>
      <Tabla<Activo> etiqueta={t('fde.activos')} filas={filas} claveDeFila={a => a.codigo} cargando={isLoading} ordenable onFila={a => setAbierto(a.codigo)}
        vacio={{ icono: <Package size={28} />, titulo: t('fde.sin_activos') }}
        columnas={[
          { key: 'codigo', label: t('fde.activo'), cabeceraDeFila: true, render: (_, a) => `${a.codigo} · ${a.nombre}`, valorOrden: a => a.codigo },
          { key: 'tipo', label: t('fde.tipo'), render: (_, a) => e('tipo_activo', a.tipo), valorOrden: a => a.tipo },
          { key: 'version', label: t('fde.version'), render: (_, a) => a.version ?? '—' },
          { key: 'autor', label: t('fde.autor'), render: (_, a) => a.autor ?? '—' },
          { key: 'estado', label: t('fde.estado'), render: (_, a) => <EstadoFde catalogo="estado_activo" valor={a.estado} />, valorOrden: a => a.estado },
          { key: 'clientes', label: t('fde.clientes'), alinear: 'derecha' },
          { key: 'actualizado', label: t('fde.actualizado'), render: (_, a) => fmtDate(a.actualizado) },
        ]} />
      {activo && <FichaDeActivo key={activo.codigo} activo={activo} onClose={() => setAbierto(null)} />}
      {nuevo && <FichaDeActivo activo={null} onClose={() => setNuevo(false)} />}
    </div>
  )
}
