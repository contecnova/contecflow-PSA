/**
 * Capa semántica de la empresa (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §3, §6 y §12). Capacidad
 * `analitica.catalogo`. Cuatro piezas para `/metricas/catalogo`:
 *
 * - `EntidadesSemanticas`: entidades (vista, columna de fecha, activa) y sus columnas con la
 *   sensibilidad (`publica`, `interna`, `personal`, `salarial`), visibilidad, unidad y sinónimos. Bajar
 *   la sensibilidad es desclasificar: exige `analitica.certificar` (lo comprueba el servidor).
 * - `RelacionesSemanticas`: relaciones n:1 (de claves ajenas, medidas o manuales); activar y declarar.
 * - `GlosarioSemantico`: términos con definición es/en/zh, alias y la entidad o métrica a la que apuntan.
 * - `FrescuraDelAlmacen`: el almacén DuckDB de la empresa por entidad (estado, filas, última carga y
 *   última completa, antigüedad, error) y los botones de carga (incremental o completa, en segundo plano).
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Database, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import {
  Aviso, Button, Card, IconButton, Input, KpiCard, Modal, PieDeModal, Select, StatusBadge, Switch, Tabla, Textarea,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_ANALITICA, analiticaApi } from '../../services/api/analitica'
import type {
  Columna, Entidad, EstadoDeEntidadEnAlmacen, I18n, Relacion, Sensibilidad, Termino,
} from '../../services/api/analitica'
import { authApi } from '../../services/api'
import { STALE_REFERENCE_DATA_MS } from '../../constants/timings'
import { SensibilidadDeColumna, TONO_CARGA, formatearBytes } from './comun'

const IDIOMAS = ['es', 'en', 'zh'] as const
const SENSIBILIDADES: Sensibilidad[] = ['publica', 'interna', 'personal', 'salarial']
const lista = (texto: string) => texto.split(',').map(s => s.trim()).filter(Boolean)

/** Los permisos con su nombre legible (la matriz del servidor), por orden alfabético. */
function usePermisos() {
  const { data = [] } = useQuery({ queryKey: ['auth', 'capacidades', 'catalogo'], staleTime: STALE_REFERENCE_DATA_MS,
    queryFn: () => authApi.capacidades().then(r => [...r.data.catalogo].sort((a, b) => a.descripcion.localeCompare(b.descripcion))) })
  return data
}
const nombreDePermiso = (permisos: { id: string; descripcion: string }[], id: string) => permisos.find(p => p.id === id)?.descripcion ?? id

function useRefrescar() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.todo })
}

// ── Entidades y columnas ────────────────────────────────────────────────────

export function EntidadesSemanticas() {
  const t = useAppT()
  const toast = useToast()
  const refrescar = useRefrescar()
  const { data: entidades = [], isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.entidades, queryFn: analiticaApi.entidades })
  const [elegida, setElegida] = useState<string | null>(null)
  const [editarEntidad, setEditarEntidad] = useState<Entidad | null>(null)
  const [editarColumna, setEditarColumna] = useState<Columna | null>(null)
  const permisos = usePermisos()
  const entidad = entidades.find(e => e.clave === elegida) ?? null
  const activar = useMutation({
    mutationFn: ({ clave, activa }: { clave: string; activa: boolean }) => analiticaApi.editarEntidad(clave, { activa }),
    onSuccess: refrescar, onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <Tabla<Entidad> etiqueta={t('analitica.entidades')} filas={entidades} cargando={isLoading} ordenable
        claveDeFila={e => e.clave} onFila={e => setElegida(e.clave)} filaActiva={elegida}
        vacio={{ icono: <Database />, titulo: t('analitica.sin_entidades') }}
        columnas={[
          { key: 'etiqueta', label: t('analitica.entidad'), cabeceraDeFila: true, render: (_v, e) => (
            <span className="u-stack-6"><span>{e.etiqueta || e.clave}</span><span className="u-text3-mono-xs">{e.vista}</span></span>) },
          { key: 'descripcion', label: t('analitica.descripcion'), render: (_v, e) => e.descripcion || '—' },
          { key: 'columna_fecha', label: t('analitica.columna_fecha'), render: (_v, e) => (e.columna_fecha ? <span className="u-mono">{e.columna_fecha}</span> : '—') },
          { key: 'columnas', label: t('analitica.columnas'), alinear: 'derecha', sortable: false, render: (_v, e) => e.columnas?.length ?? 0 },
          { key: 'origen', label: t('analitica.origen'), render: (_v, e) => t(`analitica.origen_${e.origen ?? 'semilla'}`, e.origen ?? '—') },
          { key: 'activa', label: t('analitica.activa'), sortable: false, render: (_v, e) => (
            <Switch aria-label={t('analitica.activa')} checked={e.activa} disabled={activar.isPending}
              onChange={v => activar.mutate({ clave: e.clave, activa: v })} />) },
          { key: 'acciones', label: t('analitica.acciones'), sortable: false, render: (_v, e) => (
            <IconButton variante="caja" ariaLabel={t('analitica.editar_entidad', { entidad: e.etiqueta || e.clave })} onClick={() => setEditarEntidad(e)}>
              <Pencil />
            </IconButton>) },
        ]} />
      {entidad && (
        <Card tamano="plano">
          <Tabla<Columna> etiqueta={t('analitica.columnas_de', { entidad: entidad.etiqueta || entidad.clave })} filas={entidad.columnas ?? []}
            claveDeFila={c => c.columna} ordenable densidad="compacta"
            vacio={{ titulo: t('analitica.sin_columnas') }}
            columnas={[
              { key: 'columna', label: t('analitica.columna'), cabeceraDeFila: true, render: (_v, c) => (
                <span className="u-stack-6"><span>{c.etiqueta || c.columna}</span><span className="u-text3-mono-xs">{c.columna}</span></span>) },
              { key: 'tipo', label: t('analitica.tipo_dato'), render: (_v, c) => c.tipo || '—' },
              { key: 'sensibilidad', label: t('analitica.sensibilidad'), render: (_v, c) => <SensibilidadDeColumna valor={c.sensibilidad} /> },
              { key: 'capacidad_requerida', label: t('analitica.capacidad_requerida'), render: (_v, c) => (c.capacidad_requerida ? nombreDePermiso(permisos, c.capacidad_requerida) : '—') },
              { key: 'unidad', label: t('analitica.unidad'), render: (_v, c) => c.unidad || '—' },
              { key: 'sinonimos', label: t('analitica.sinonimos'), sortable: false, render: (_v, c) => c.sinonimos.join(', ') || '—' },
              { key: 'visible', label: t('analitica.visible'), render: (_v, c) => (
                <StatusBadge kind={c.visible ? 'success' : 'neutral'} caps={false}>{t(c.visible ? 'analitica.visible_si' : 'analitica.visible_no')}</StatusBadge>) },
              { key: 'acciones', label: t('analitica.acciones'), sortable: false, render: (_v, c) => (
                <IconButton variante="caja" ariaLabel={t('analitica.editar_columna', { columna: c.columna })} onClick={() => setEditarColumna(c)}>
                  <Pencil />
                </IconButton>) },
            ]} />
        </Card>
      )}
      {editarEntidad && <EditorDeEntidad entidad={editarEntidad} onClose={() => setEditarEntidad(null)} onHecho={() => { setEditarEntidad(null); refrescar() }} />}
      {editarColumna && entidad && (
        <EditorDeColumna entidad={entidad.clave} columna={editarColumna} onClose={() => setEditarColumna(null)}
          onHecho={() => { setEditarColumna(null); refrescar() }} />
      )}
    </div>
  )
}

function CamposI18n({ titulo, valor, onCambiar, area }: { titulo: string; valor: I18n; onCambiar: (v: I18n) => void; area?: boolean }) {
  const t = useAppT()
  return (
    <div className="ui-rejilla-campos">
      {IDIOMAS.map(l => (area
        ? <Textarea key={l} rows={2} label={t('analitica.campo_idioma', { campo: titulo, idioma: t(`analitica.idioma_${l}`) })} value={valor[l] ?? ''}
            onChange={e => onCambiar({ ...valor, [l]: e.target.value })} />
        : <Input key={l} label={t('analitica.campo_idioma', { campo: titulo, idioma: t(`analitica.idioma_${l}`) })} value={valor[l] ?? ''}
            onChange={e => onCambiar({ ...valor, [l]: e.target.value })} />))}
    </div>
  )
}

function EditorDeEntidad({ entidad, onClose, onHecho }: { entidad: Entidad; onClose: () => void; onHecho: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const [etiqueta, setEtiqueta] = useState<I18n>(entidad.etiqueta_i18n ?? {})
  const [descripcion, setDescripcion] = useState<I18n>(entidad.descripcion_i18n ?? {})
  const [tocado, setTocado] = useState(false)
  const guardar = useMutation({
    mutationFn: () => analiticaApi.editarEntidad(entidad.clave, { etiqueta_i18n: etiqueta, descripcion_i18n: descripcion }),
    onSuccess: () => { toast.success(t('analitica.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open size="md" title={t('analitica.editar_entidad', { entidad: entidad.etiqueta || entidad.clave })} onClose={onClose} cambiosSinGuardar={tocado}>
      <div className="u-stack-12">
        <CamposI18n titulo={t('analitica.etiqueta')} valor={etiqueta} onCambiar={v => { setEtiqueta(v); setTocado(true) }} />
        <CamposI18n titulo={t('analitica.descripcion')} valor={descripcion} area onCambiar={v => { setDescripcion(v); setTocado(true) }} />
        <PieDeModal>
          <Button loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('analitica.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function EditorDeColumna({ entidad, columna, onClose, onHecho }: { entidad: string; columna: Columna; onClose: () => void; onHecho: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const { puede } = useAuth()
  const permisos = usePermisos()
  const [etiqueta, setEtiqueta] = useState<I18n>(columna.etiqueta_i18n ?? {})
  const [unidad, setUnidad] = useState(columna.unidad ?? '')
  const [sinonimos, setSinonimos] = useState(columna.sinonimos.join(', '))
  const [sensibilidad, setSensibilidad] = useState<Sensibilidad>(columna.sensibilidad)
  const [capacidad, setCapacidad] = useState(columna.capacidad_requerida ?? '')
  const [visible, setVisible] = useState(columna.visible)
  const [tocado, setTocado] = useState(false)
  // Bajar la sensibilidad (o quitar la capacidad) es desclasificar: lo hace quien certifica.
  const baja = SENSIBILIDADES.indexOf(sensibilidad) < SENSIBILIDADES.indexOf(columna.sensibilidad)
    || (!!columna.capacidad_requerida && !capacidad.trim())
  const guardar = useMutation({
    mutationFn: () => analiticaApi.editarColumna(entidad, columna.columna, {
      etiqueta_i18n: etiqueta, unidad: unidad || null, sinonimos: lista(sinonimos), sensibilidad,
      capacidad_requerida: capacidad.trim() || null, visible,
    }),
    onSuccess: () => { toast.success(t('analitica.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  const marcar = <T,>(set: (v: T) => void) => (v: T) => { set(v); setTocado(true) }
  return (
    <Modal open size="md" title={t('analitica.editar_columna', { columna: columna.columna })} onClose={onClose} cambiosSinGuardar={tocado}>
      <div className="u-stack-12">
        <CamposI18n titulo={t('analitica.etiqueta')} valor={etiqueta} onCambiar={marcar(setEtiqueta)} />
        <div className="ui-rejilla-campos">
          <Select label={t('analitica.sensibilidad')} value={sensibilidad} onChange={e => marcar(setSensibilidad)(e.target.value as Sensibilidad)}
            options={SENSIBILIDADES.map(s => ({ value: s, label: t(`analitica.sensibilidad_${s}`) }))} />
          <Select label={t('analitica.capacidad_requerida')} value={capacidad} hint={t('analitica.capacidad_requerida_ayuda')}
            placeholder={t('analitica.capacidad_ninguna')} onChange={e => marcar(setCapacidad)(e.target.value)}
            options={permisos.map(p => ({ value: p.id, label: p.descripcion }))} />
          <Input label={t('analitica.unidad')} value={unidad} onChange={e => marcar(setUnidad)(e.target.value)} />
          <Input label={t('analitica.sinonimos')} value={sinonimos} hint={t('analitica.lista_comas')} onChange={e => marcar(setSinonimos)(e.target.value)} />
        </div>
        <Switch label={t('analitica.visible')} checked={visible} onChange={marcar(setVisible)} />
        {baja && <Aviso tono={puede('analitica.certificar') ? 'aviso' : 'peligro'}>{t('analitica.desclasificar_aviso')}</Aviso>}
        <PieDeModal>
          <Button disabled={baja && !puede('analitica.certificar')} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('analitica.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Relaciones ──────────────────────────────────────────────────────────────

export function RelacionesSemanticas() {
  const t = useAppT()
  const toast = useToast()
  const refrescar = useRefrescar()
  const { data: relaciones = [], isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.relaciones, queryFn: analiticaApi.relaciones })
  const [nueva, setNueva] = useState(false)
  const activar = useMutation({
    mutationFn: ({ id, activa }: { id: string; activa: boolean }) => analiticaApi.activarRelacion(id, activa),
    onSuccess: refrescar, onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <div className="u-row-end">
        <Button icon={<Plus />} onClick={() => setNueva(true)}>{t('analitica.relacion_nueva')}</Button>
      </div>
      <Tabla<Relacion> etiqueta={t('analitica.relaciones')} filas={relaciones} cargando={isLoading} ordenable
        vacio={{ titulo: t('analitica.sin_relaciones') }}
        columnas={[
          { key: 'origen', label: t('analitica.relacion_origen'), cabeceraDeFila: true, render: (_v, r) => <span className="u-mono">{`${r.origen}.${r.columna_origen}`}</span> },
          { key: 'destino', label: t('analitica.relacion_destino'), render: (_v, r) => <span className="u-mono">{`${r.destino}.${r.columna_destino}`}</span> },
          { key: 'cardinalidad', label: t('analitica.cardinalidad') },
          { key: 'origen_dato', label: t('analitica.origen'), render: (_v, r) => t(`analitica.relacion_de_${r.origen_dato}`, r.origen_dato) },
          { key: 'admite_nulos', label: t('analitica.admite_nulos'), render: (_v, r) => t(r.admite_nulos ? 'analitica.nulos_si' : 'analitica.nulos_no') },
          { key: 'activa', label: t('analitica.activa'), sortable: false, render: (_v, r) => (
            <Switch aria-label={t('analitica.activa')} checked={r.activa} disabled={activar.isPending}
              onChange={v => activar.mutate({ id: r.id, activa: v })} />) },
        ]} />
      {nueva && <NuevaRelacion onClose={() => setNueva(false)} onHecho={() => { setNueva(false); refrescar() }} />}
    </div>
  )
}

function NuevaRelacion({ onClose, onHecho }: { onClose: () => void; onHecho: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const { data: entidades = [] } = useQuery({ queryKey: CLAVES_ANALITICA.entidades, queryFn: analiticaApi.entidades })
  const [origen, setOrigen] = useState('')
  const [colOrigen, setColOrigen] = useState('')
  const [destino, setDestino] = useState('')
  const [colDestino, setColDestino] = useState('')
  const [nulos, setNulos] = useState(true)
  const columnasDe = (clave: string) => (entidades.find(e => e.clave === clave)?.columnas ?? []).map(c => ({ value: c.columna, label: c.etiqueta || c.columna }))
  const opcionesEntidad = [{ value: '', label: t('analitica.elige_entidad') }, ...entidades.map(e => ({ value: e.clave, label: e.etiqueta || e.clave }))]
  const crear = useMutation({
    mutationFn: () => analiticaApi.crearRelacion({ origen, columna_origen: colOrigen, destino, columna_destino: colDestino, admite_nulos: nulos }),
    onSuccess: () => { toast.success(t('analitica.relacion_creada')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open size="md" title={t('analitica.relacion_nueva')} subtitle={t('analitica.relacion_ayuda')} onClose={onClose} cambiosSinGuardar={!!origen}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <Select label={t('analitica.relacion_origen')} value={origen} onChange={e => { setOrigen(e.target.value); setColOrigen('') }} options={opcionesEntidad} />
          <Select label={t('analitica.columna')} value={colOrigen} onChange={e => setColOrigen(e.target.value)}
            options={[{ value: '', label: t('analitica.elige_columna') }, ...columnasDe(origen)]} />
          <Select label={t('analitica.relacion_destino')} value={destino} onChange={e => { setDestino(e.target.value); setColDestino('') }} options={opcionesEntidad} />
          <Select label={t('analitica.columna')} value={colDestino} onChange={e => setColDestino(e.target.value)}
            options={[{ value: '', label: t('analitica.elige_columna') }, ...columnasDe(destino)]} />
        </div>
        <Switch label={t('analitica.admite_nulos')} checked={nulos} onChange={setNulos} />
        <PieDeModal>
          <Button disabled={!origen || !colOrigen || !destino || !colDestino} loading={crear.isPending} onClick={() => crear.mutate()}>{t('analitica.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Glosario ────────────────────────────────────────────────────────────────

export function GlosarioSemantico() {
  const t = useAppT()
  const toast = useToast()
  const refrescar = useRefrescar()
  const { data: terminos = [], isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.glosario, queryFn: analiticaApi.glosario })
  const { data: entidades = [] } = useQuery({ queryKey: CLAVES_ANALITICA.entidades, queryFn: analiticaApi.entidades })
  const [editar, setEditar] = useState<Termino | 'nuevo' | null>(null)
  const borrar = useMutation({
    mutationFn: (id: string) => analiticaApi.borrarTermino(id),
    onSuccess: () => { refrescar(); toast.success(t('analitica.termino_borrado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const entidadDe = (id: string | null) => entidades.find(e => e.id === id)
  return (
    <div className="u-stack-12">
      <div className="u-row-end">
        <Button icon={<Plus />} onClick={() => setEditar('nuevo')}>{t('analitica.termino_nuevo')}</Button>
      </div>
      <Tabla<Termino> etiqueta={t('analitica.glosario')} filas={terminos} cargando={isLoading} ordenable
        vacio={{ titulo: t('analitica.sin_terminos') }}
        columnas={[
          { key: 'termino', label: t('analitica.termino'), cabeceraDeFila: true },
          { key: 'definicion', label: t('analitica.definicion'), render: (_v, g) => g.definicion || '—' },
          { key: 'alias', label: t('analitica.alias'), sortable: false, render: (_v, g) => g.alias.join(', ') || '—' },
          { key: 'apunta', label: t('analitica.apunta_a'), sortable: false, render: (_v, g) => {
            const e = entidadDe(g.entidad_id)
            return g.metrica_clave ? <span className="u-mono">{g.metrica_clave}</span> : e ? (e.etiqueta || e.clave) : '—'
          } },
          { key: 'acciones', label: t('analitica.acciones'), sortable: false, render: (_v, g) => (
            <span className="u-row-6">
              <IconButton variante="caja" ariaLabel={t('analitica.editar_termino', { termino: g.termino })} onClick={() => setEditar(g)}><Pencil /></IconButton>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('analitica.borrar_termino', { termino: g.termino })} disabled={borrar.isPending}
                onClick={async () => {
                  if (await confirmar({ title: t('analitica.borrar_termino', { termino: g.termino }), message: t('analitica.borrar_termino_confirmar'), danger: true })) borrar.mutate(g.id)
                }}><Trash2 /></IconButton>
            </span>) },
        ]} />
      {editar && <EditorDeTermino termino={editar === 'nuevo' ? null : editar} entidades={entidades}
        onClose={() => setEditar(null)} onHecho={() => { setEditar(null); refrescar() }} />}
    </div>
  )
}

function EditorDeTermino({ termino, entidades, onClose, onHecho }: {
  termino: Termino | null; entidades: Entidad[]; onClose: () => void; onHecho: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const { data: metricas = [] } = useQuery({ queryKey: CLAVES_ANALITICA.metricas(), queryFn: () => analiticaApi.metricas() })
  const [nombre, setNombre] = useState(termino?.termino ?? '')
  const [definicion, setDefinicion] = useState<I18n>(termino?.definicion_i18n ?? {})
  const [alias, setAlias] = useState((termino?.alias ?? []).join(', '))
  const [entidad, setEntidad] = useState(entidades.find(e => e.id === termino?.entidad_id)?.clave ?? '')
  const [metrica, setMetrica] = useState(termino?.metrica_clave ?? '')
  const [tocado, setTocado] = useState(false)
  const guardar = useMutation({
    mutationFn: () => {
      const d = { termino: nombre.trim(), definicion_i18n: definicion, alias: lista(alias), entidad: entidad || null, metrica_clave: metrica || null }
      return termino ? analiticaApi.editarTermino(termino.id, d) : analiticaApi.crearTermino(d)
    },
    onSuccess: () => { toast.success(t('analitica.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  const marcar = <T,>(set: (v: T) => void) => (v: T) => { set(v); setTocado(true) }
  return (
    <Modal open size="md" title={termino ? t('analitica.editar_termino', { termino: termino.termino }) : t('analitica.termino_nuevo')}
      onClose={onClose} cambiosSinGuardar={tocado}>
      <div className="u-stack-12">
        <Input label={t('analitica.termino')} value={nombre} required onChange={e => marcar(setNombre)(e.target.value)} />
        <CamposI18n titulo={t('analitica.definicion')} valor={definicion} area onCambiar={marcar(setDefinicion)} />
        <Input label={t('analitica.alias')} value={alias} hint={t('analitica.lista_comas')} onChange={e => marcar(setAlias)(e.target.value)} />
        <div className="ui-rejilla-campos">
          <Select label={t('analitica.entidad')} value={entidad} onChange={e => marcar(setEntidad)(e.target.value)}
            options={[{ value: '', label: t('analitica.ninguna') }, ...entidades.map(e => ({ value: e.clave, label: e.etiqueta || e.clave }))]} />
          <Select label={t('analitica.metrica')} value={metrica} onChange={e => marcar(setMetrica)(e.target.value)}
            options={[{ value: '', label: t('analitica.ninguna') }, ...metricas.map(m => ({ value: m.clave, label: m.etiqueta || m.clave }))]} />
        </div>
        <PieDeModal>
          <Button disabled={!nombre.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('analitica.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('analitica.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

// ── Frescura del almacén ────────────────────────────────────────────────────

export function FrescuraDelAlmacen() {
  const t = useAppT()
  const toast = useToast()
  const refrescar = useRefrescar()
  const { data: almacen, isLoading, error } = useQuery({ queryKey: CLAVES_ANALITICA.almacen, queryFn: analiticaApi.almacen })
  const { data: entidades = [] } = useQuery({ queryKey: CLAVES_ANALITICA.entidades, queryFn: analiticaApi.entidades })
  const etiquetaDe = useMemo(() => Object.fromEntries(entidades.map(e => [e.clave, e.etiqueta || e.clave])), [entidades])
  const cargar = useMutation({
    mutationFn: (completa: boolean) => analiticaApi.cargarAlmacen(completa),
    onSuccess: () => { refrescar(); toast.success(t('analitica.carga_pedida')) },
    onError: e => toast.error(extractErr(e)),
  })
  const rol = almacen?.rol_solo_lectura
  // `GET /almacen/estado` → `rol_solo_lectura: {rol, motivo}` (sql/sesion.py::estado_del_rol).
  const rolOk = rol === true || (typeof rol === 'object' && rol !== null && (rol as { rol?: boolean }).rol === true)
  return (
    <div className="u-stack-12">
      {error && <Aviso tono="peligro">{extractErr(error)}</Aviso>}
      {almacen && (
        <>
          <div className="u-grid2-12">
            <KpiCard label={t('analitica.almacen_activo')} value={t(almacen.activo ? 'analitica.activado' : 'analitica.desactivado')} />
            <KpiCard label={t('analitica.almacen_tamano')} value={formatearBytes(almacen.tamano_bytes)}
              sub={almacen.fichero ? t('analitica.almacen_con_fichero') : t('analitica.almacen_sin_fichero')} />
          </div>
          {!almacen.activo && <Aviso tono="info">{t('analitica.almacen_inactivo')}</Aviso>}
          {!almacen.duckdb && <Aviso tono="aviso">{t('analitica.almacen_sin_duckdb')}</Aviso>}
          {rol !== undefined && !rolOk && <Aviso tono="aviso">{t('analitica.rol_solo_lectura_falta')}</Aviso>}
        </>
      )}
      <div className="u-row-end u-wrap-8">
        <Button variant="secondary" icon={<RefreshCw />} loading={cargar.isPending && cargar.variables === false} disabled={cargar.isPending || !almacen?.duckdb}
          onClick={() => cargar.mutate(false)}>{t('analitica.cargar_incremental')}</Button>
        <Button icon={<Database />} loading={cargar.isPending && cargar.variables === true} disabled={cargar.isPending || !almacen?.duckdb}
          onClick={async () => {
            if (await confirmar({ title: t('analitica.cargar_completa'), message: t('analitica.cargar_completa_confirmar') })) cargar.mutate(true)
          }}>{t('analitica.cargar_completa')}</Button>
      </div>
      <Tabla<EstadoDeEntidadEnAlmacen> etiqueta={t('analitica.frescura_por_entidad')} filas={almacen?.entidades ?? []} cargando={isLoading} ordenable
        claveDeFila={e => e.clave} vacio={{ icono: <Database />, titulo: t('analitica.almacen_vacio') }}
        columnas={[
          { key: 'clave', label: t('analitica.entidad'), cabeceraDeFila: true, render: (_v, e) => etiquetaDe[e.clave] ?? e.clave },
          { key: 'estado', label: t('analitica.estado'), render: (_v, e) => (
            <StatusBadge kind={TONO_CARGA[e.estado ?? 'pendiente'] ?? 'neutral'} caps={false} title={e.error ?? undefined}>
              {t(`analitica.carga_${e.estado ?? 'pendiente'}`, e.estado ?? '—')}
            </StatusBadge>) },
          { key: 'filas', label: t('analitica.filas'), alinear: 'derecha', render: (_v, e) => e.filas ?? '—' },
          { key: 'cargado_en', label: t('analitica.ultima_carga'), render: (_v, e) => fmtDateTime(e.cargado_en) },
          { key: 'completa_en', label: t('analitica.ultima_completa'), render: (_v, e) => fmtDateTime(e.completa_en) },
          { key: 'antiguedad_min', label: t('analitica.antiguedad'), alinear: 'derecha',
            render: (_v, e) => (e.antiguedad_min == null ? '—' : t('analitica.minutos', { n: e.antiguedad_min })) },
          { key: 'error', label: t('analitica.error_de_carga'), sortable: false, render: (_v, e) => e.error || '—' },
        ]} />
    </div>
  )
}
