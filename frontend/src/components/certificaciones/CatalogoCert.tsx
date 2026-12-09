/**
 * Biblioteca de marcos y controles (§3.1): un control implantado una vez cuenta para todas las
 * normas que lo exigen. Muestra la descripción propia y, si la empresa lo importó con su
 * licencia, el texto oficial; marca lo afectado por un cambio de versión. Administración:
 * validación del contenido, sembrar/poner al día e importar el texto oficial (CSV o JSON pegado, o
 * un fichero `.csv`/`.txt`/`.json` que el servidor valida en tamaño y tipo: PENDIENTE 39).
 *
 * 30-11-2026 (Biblioteca editable, docs/CERTIFICACIONES.md §3.1.1): con
 * `certificaciones.administrar` se crean, editan, desactivan y reactivan marcos y controles, y se
 * añaden, editan y quitan correspondencias control ↔ marco/nivel. Lo de la plataforma (sembrado)
 * se edita y se desactiva pero no se borra; un marco propio se borra solo si nunca se usó. Cada
 * fila dice si es de la plataforma o propia, si se editó y si está desactivada.
 */
import { useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, Library, ListChecks, Pencil, Plus, Power, RefreshCw, RotateCcw, Trash2, Upload } from 'lucide-react'
import {
  Aviso, Button, Buscador, Card, Checkbox, FiltrosDeLista, IconButton, Input, Modal, PieDeModal, Section, Segmentado,
  SelectRico, StatusBadge, Tabla, Textarea,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Control, Correspondencia, Marco } from '../../services/api/certificaciones'
import { etiquetaNivel, nombreDeMarco, useNombreDeMarco } from './comun'
import { SelectorDeFichero } from '../documentos/comun'

/** Tipos de fichero que ofrece el diálogo para el texto oficial (el servidor valida con su perfil `TEXT_IMPORT`). */
const TIPOS_DE_TEXTO_OFICIAL = '.csv,.txt,.json,text/csv,text/plain,application/json'

type Origen = 'todos' | 'plataforma' | 'propio'

function encajaOrigen(sembrado: boolean, origen: Origen) {
  return origen === 'todos' || (origen === 'plataforma' ? sembrado : !sembrado)
}

/** Pastillas de origen y estado de un marco o control: plataforma/propio, editado, desactivado. */
function Procedencia({ sembrado, editado, activo }: { sembrado: boolean; editado: boolean; activo: boolean }) {
  const t = useAppT()
  return (
    <div className="cert-marcos">
      {sembrado
        ? <StatusBadge kind="neutral" caps={false}>{t('cert.bib_plataforma')}</StatusBadge>
        : <StatusBadge kind="accent" caps={false}>{t('cert.bib_propio')}</StatusBadge>}
      {sembrado && editado && <StatusBadge kind="info" caps={false}>{t('cert.bib_editado')}</StatusBadge>}
      {!activo && <StatusBadge kind="warning" caps={false}>{t('cert.bib_desactivado')}</StatusBadge>}
    </div>
  )
}

function useInvalidar() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: CLAVES_CERT.todo })
}

export default function CatalogoCert() {
  const t = useAppT()
  const toast = useToast()
  const invalidar = useInvalidar()
  const { puede } = useAuth()
  const administrar = puede('certificaciones.administrar')
  const nombreMarco = useNombreDeMarco()
  const [marco, setMarco] = useState('')
  const [q, setQ] = useState('')
  const [afectados, setAfectados] = useState(false)
  const [origen, setOrigen] = useState<Origen>('todos')
  const [verDesactivados, setVerDesactivados] = useState(false)
  const [abiertoId, setAbiertoId] = useState<string | null>(null)
  const [importar, setImportar] = useState(false)
  const [formMarco, setFormMarco] = useState<Marco | 'nuevo' | null>(null)
  const [formControl, setFormControl] = useState<Control | 'nuevo' | null>(null)
  const listaDeControles = useRef<HTMLDivElement>(null)
  const filtros = { marco: marco || undefined, q: q || undefined, afectados: afectados || undefined }
  const { data: marcos = [] } = useQuery({ queryKey: CLAVES_CERT.marcos, queryFn: certApi.marcos })
  const { data: controles = [], isLoading } = useQuery({ queryKey: CLAVES_CERT.controles(filtros), queryFn: () => certApi.controles(filtros) })
  // La biblioteca entera (sin filtros): dominios conocidos y la ficha abierta al día tras cada cambio.
  const { data: todos = [] } = useQuery({ queryKey: CLAVES_CERT.controles({}), queryFn: () => certApi.controles({}) })
  const { data: validacion } = useQuery({ queryKey: CLAVES_CERT.validacion, queryFn: certApi.validacion, enabled: administrar })
  const dominios = useMemo(() => [...new Set(todos.map(c => c.dominio).filter((d): d is string => !!d))].sort(), [todos])
  const marcosVisibles = marcos.filter(m => (verDesactivados || m.activo) && encajaOrigen(m.sembrado, origen))
  const controlesVisibles = controles.filter(c => (verDesactivados || c.activo) && encajaOrigen(c.sembrado, origen))
  const abierto = abiertoId ? todos.find(c => c.id === abiertoId) ?? null : null

  const sembrar = useMutation({
    mutationFn: certApi.sembrar,
    onSuccess: r => { void invalidar();
      toast.success(t('cert.sembrado', { c: r.controles_creados + r.controles_actualizados, r: r.correspondencias_creadas })) },
    onError: e => toast.error(extractErr(e)),
  })
  const activarMarco = useMutation({
    mutationFn: (m: Marco) => certApi.editarMarco(m.id, { activo: !m.activo }),
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')) }, onError: e => toast.error(extractErr(e)),
  })
  const borrarMarco = useMutation({
    mutationFn: (m: Marco) => certApi.borrarMarco(m.id),
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')) }, onError: e => toast.error(extractErr(e)),
  })
  const activarControl = useMutation({
    mutationFn: (c: Control) => certApi.editarControl(c.id, { activo: !c.activo }),
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')) }, onError: e => toast.error(extractErr(e)),
  })

  const verControles = (m: Marco) => {
    setMarco(m.clave)
    if (!m.activo) setVerDesactivados(true)
    listaDeControles.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  const cambiarActivoMarco = async (m: Marco) => {
    if (m.activo && !(await confirmar({ message: t('cert.bib_confirmar_desactivar_marco') }))) return
    activarMarco.mutate(m)
  }
  const cambiarActivoControl = async (c: Control) => {
    if (c.activo && !(await confirmar({ message: t('cert.bib_confirmar_desactivar_control') }))) return
    activarControl.mutate(c)
  }

  return (
    <div className="u-stack-16">
      <Section title={t('cert.marcos')} subtitle={t('cert.bib_ayuda')}
        actions={administrar ? <Button icon={<Plus />} onClick={() => setFormMarco('nuevo')}>{t('cert.bib_nuevo_marco')}</Button> : undefined}>
      <div className="u-stack-12">
      <FiltrosDeLista aria-label={t('cert.filtros')}
        segmentado={<Segmentado aria-label={t('cert.bib_origen')} valor={origen} onChange={v => setOrigen(v as Origen)} opciones={[
          { valor: 'todos', etiqueta: t('cert.bib_todos_los_origenes') },
          { valor: 'plataforma', etiqueta: t('cert.bib_solo_plataforma') },
          { valor: 'propio', etiqueta: t('cert.bib_solo_propios') }]} />} />
      <Checkbox checked={verDesactivados} onChange={setVerDesactivados} label={t('cert.bib_ver_desactivados')} />
      <Tabla<Marco> etiqueta={t('cert.marcos')} filas={marcosVisibles} ordenable
        vacio={{ icono: <Library />, titulo: t('cert.bib_sin_marcos') }}
        columnas={[
          { key: 'nombre', label: t('cert.marco'), cabeceraDeFila: true, render: (_v, m) => (
            <div className="cert-celda"><span>{nombreDeMarco(t, m)}</span><span className="cert-apagado">{m.clave}</span>
              <Procedencia sembrado={m.sembrado} editado={m.editado} activo={m.activo} /></div>) },
          { key: 'version', label: t('cert.version'), render: (_v, m) => (
            <div className="cert-celda"><span>{m.version ?? '—'}</span>
              {m.version_anterior && <span className="cert-apagado">{t('cert.antes', { version: m.version_anterior })}</span>}</div>) },
          { key: 'publico', label: t('cert.texto'), render: (_v, m) => (m.publico ? t('cert.texto_publico') : t('cert.texto_con_licencia')) },
          { key: 'niveles', label: t('cert.niveles'), sortable: false, render: (_v, m) => m.niveles.map(n => etiquetaNivel(t, n)).join(', ') || '—' },
          { key: 'controles_activos', label: t('cert.bib_controles_activos'), alinear: 'derecha' },
          { key: 'acciones', label: t('cert.acciones'), sortable: false, render: (_v, m) => (
            <div className="cert-acciones">
              <IconButton variante="caja" ariaLabel={t('cert.bib_ver_controles_de', { nombre: m.nombre })} onClick={() => verControles(m)}>
                <ListChecks /></IconButton>
              {administrar && <>
                <IconButton variante="caja" ariaLabel={t('cert.bib_editar_de', { nombre: m.nombre })} onClick={() => setFormMarco(m)}>
                  <Pencil /></IconButton>
                <IconButton variante="caja" tono={m.activo ? 'peligro' : 'acento'}
                  ariaLabel={t(m.activo ? 'cert.bib_desactivar_de' : 'cert.bib_reactivar_de', { nombre: m.nombre })}
                  onClick={() => { void cambiarActivoMarco(m) }}>
                  {m.activo ? <Power /> : <RotateCcw />}</IconButton>
                {!m.sembrado && !m.en_uso && (
                  <IconButton variante="caja" tono="peligro" ariaLabel={t('cert.bib_borrar_de', { nombre: m.nombre })}
                    onClick={async () => { if (await confirmar({ message: t('cert.bib_confirmar_borrar_marco'), danger: true })) borrarMarco.mutate(m) }}>
                    <Trash2 /></IconButton>)}
              </>}
            </div>) },
        ]} />
      </div>
      </Section>
      {administrar && validacion && (
        <Card>
          <div className="cert-acciones">
            <span>{t('cert.validacion_resumen', { m: validacion.marcos, c: validacion.controles, p: validacion.plantillas, d: validacion.documentos })}</span>
            {validacion.errores.length > 0 && <Aviso tono="peligro">{t('cert.validacion_errores', { n: validacion.errores.length })}</Aviso>}
            <Button size="sm" variant="secondary" icon={<RefreshCw />} loading={sembrar.isPending} onClick={() => sembrar.mutate()}>
              {t('cert.sembrar')}</Button>
            <Button size="sm" variant="secondary" icon={<Upload />} onClick={() => setImportar(true)}>{t('cert.importar_texto')}</Button>
          </div>
          {validacion.errores.length > 0 && <pre className="cert-texto">{validacion.errores.slice(0, 20).join('\n')}</pre>}
        </Card>
      )}
      <div ref={listaDeControles}>
      <Section title={t('cert.controles')}
        actions={administrar ? <Button icon={<Plus />} onClick={() => setFormControl('nuevo')}>{t('cert.bib_nuevo_control')}</Button> : undefined}>
      <div className="u-stack-12">
      <FiltrosDeLista aria-label={t('cert.filtros')}
        buscador={<Buscador value={q} onChange={setQ} retardo={300} placeholder={t('cert.buscar_control')} />}>
        <SelectRico aria-label={t('cert.marco')} valor={marco} onChange={setMarco} opciones={[
          { valor: '', etiqueta: t('cert.todos_los_marcos') },
          ...marcos.filter(m => verDesactivados || m.activo || m.clave === marco).map(m => ({ valor: m.clave, etiqueta: nombreDeMarco(t, m) }))]} />
      </FiltrosDeLista>
      <Checkbox checked={afectados} onChange={setAfectados} label={t('cert.solo_afectados')} />
      <Tabla<Control> etiqueta={t('cert.controles')} filas={controlesVisibles} cargando={isLoading} ordenable onFila={c => setAbiertoId(c.id)}
        vacio={{ icono: <BookOpen />, titulo: t('cert.sin_controles') }}
        columnas={[
          { key: 'clave_comun', label: t('cert.control'), cabeceraDeFila: true, render: (_v, c) => (
            <div className="cert-celda"><span>{c.titulo}</span><span className="cert-apagado">{c.clave_comun}</span>
              <Procedencia sembrado={c.sembrado} editado={c.editado} activo={c.activo} /></div>) },
          { key: 'dominio', label: t('cert.dominio'), render: (_v, c) => (c.dominio ? t(`cert.dominio_${c.dominio}`, c.dominio) : '—') },
          { key: 'correspondencias', label: t('cert.correspondencias'), sortable: false, render: (_v, c) => (
            <div className="cert-marcos">{c.correspondencias.map(r => (
              <span key={r.id} className="cert-apagado">{nombreMarco(r.marco)} {r.id_control}{r.afectado_por_version ? ' ⚠' : ''}</span>))}</div>) },
          { key: 'medible_por_plataforma', label: t('cert.medible'), render: (_v, c) => (c.medible_por_plataforma ? t('cert.si') : '—') },
          ...(administrar ? [{ key: 'acciones', label: t('cert.acciones'), sortable: false, render: (_v: never, c: Control) => (
            <div className="cert-acciones">
              <IconButton variante="caja" ariaLabel={t('cert.bib_editar_de', { nombre: c.titulo })} onClick={() => setFormControl(c)}>
                <Pencil /></IconButton>
              <IconButton variante="caja" tono={c.activo ? 'peligro' : 'acento'}
                ariaLabel={t(c.activo ? 'cert.bib_desactivar_de' : 'cert.bib_reactivar_de', { nombre: c.titulo })}
                onClick={() => { void cambiarActivoControl(c) }}>
                {c.activo ? <Power /> : <RotateCcw />}</IconButton>
            </div>) }] : []),
        ]} />
      </div>
      </Section>
      </div>
      {abierto && <FichaControl control={abierto} marcos={marcos} onEditar={() => setFormControl(abierto)}
        onActivar={() => { void cambiarActivoControl(abierto) }} onClose={() => setAbiertoId(null)} />}
      {importar && <ImportarTexto onClose={() => setImportar(false)} />}
      {formMarco && <FormMarco marco={formMarco === 'nuevo' ? null : formMarco} onClose={() => setFormMarco(null)} />}
      {formControl && <FormControl control={formControl === 'nuevo' ? null : formControl} dominios={dominios}
        onClose={() => setFormControl(null)} onCreado={c => setAbiertoId(c.id)} />}
    </div>
  )
}

/** Alta o edición de un marco. La clave solo se pide al crear (la usan los objetivos de los programas). */
function FormMarco({ marco, onClose }: { marco: Marco | null; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const invalidar = useInvalidar()
  const inicial = { clave: '', nombre: marco?.nombre ?? '', version: marco?.version ?? '', niveles: (marco?.niveles ?? []).join(', '),
    descripcion: marco?.descripcion ?? '', publico: marco?.publico ?? false }
  const [f, setF] = useState(inicial)
  const set = <K extends keyof typeof inicial>(k: K, v: (typeof inicial)[K]) => setF(x => ({ ...x, [k]: v }))
  const sucio = JSON.stringify(f) !== JSON.stringify(inicial)
  const guardar = useMutation({
    mutationFn: () => {
      const d = { nombre: f.nombre.trim(), version: f.version.trim() || null, descripcion: f.descripcion.trim() || null,
        publico: f.publico, niveles: f.niveles.split(',').map(x => x.trim()).filter(Boolean) }
      return marco ? certApi.editarMarco(marco.id, d) : certApi.crearMarco({ ...d, clave: f.clave.trim() })
    },
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={marco ? t('cert.bib_editar_marco') : t('cert.bib_nuevo_marco')} subtitle={marco?.clave} onClose={onClose}
      size="md" cambiosSinGuardar={sucio}>
      <div className="u-stack-12">
        {marco?.sembrado && <Aviso tono="info">{t('cert.bib_aviso_sembrado_marco')}</Aviso>}
        {!marco && <Input label={t('cert.bib_clave')} hint={t('cert.bib_clave_ayuda')} value={f.clave} maxLength={60} required
          onChange={e => set('clave', e.target.value)} />}
        <Input label={t('cert.nombre')} value={f.nombre} maxLength={200} required onChange={e => set('nombre', e.target.value)} />
        <Input label={t('cert.version')} value={f.version} maxLength={40} onChange={e => set('version', e.target.value)} />
        <Input label={t('cert.niveles')} hint={t('cert.bib_niveles_ayuda')} value={f.niveles} onChange={e => set('niveles', e.target.value)} />
        <Textarea label={t('cert.descripcion')} value={f.descripcion} rows={3} onChange={e => set('descripcion', e.target.value)} />
        <Checkbox checked={f.publico} onChange={v => set('publico', v)} label={t('cert.texto_publico')} />
        <PieDeModal>
          <Button disabled={!f.nombre.trim() || (!marco && !f.clave.trim()) || !sucio} loading={guardar.isPending}
            onClick={() => guardar.mutate()}>{t('cert.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('cert.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Alta o edición de un control. Las correspondencias se gestionan en su ficha. */
function FormControl({ control, dominios, onClose, onCreado }: {
  control: Control | null; dominios: string[]; onClose: () => void; onCreado: (c: Control) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const invalidar = useInvalidar()
  const inicial = { clave_comun: '', titulo: control?.titulo ?? '', descripcion: control?.descripcion ?? '',
    dominio: control?.dominio ?? '', evidencia: (control?.evidencia_sugerida ?? []).join('\n') }
  const [f, setF] = useState(inicial)
  const set = (k: keyof typeof inicial, v: string) => setF(x => ({ ...x, [k]: v }))
  const sucio = JSON.stringify(f) !== JSON.stringify(inicial)
  const opcionesDeDominio = [...new Set([...dominios, ...(f.dominio ? [f.dominio] : [])])].sort()
  const guardar = useMutation({
    mutationFn: () => {
      const d = { titulo: f.titulo.trim(), descripcion: f.descripcion.trim() || null, dominio: f.dominio || null,
        evidencia_sugerida: f.evidencia.split(/\r?\n/).map(x => x.trim()).filter(Boolean) }
      return control ? certApi.editarControl(control.id, d) : certApi.crearControl({ ...d, clave_comun: f.clave_comun.trim() })
    },
    onSuccess: c => { void invalidar(); toast.success(t('cert.guardado')); onClose(); if (!control) onCreado(c) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={control ? t('cert.bib_editar_control') : t('cert.bib_nuevo_control')} subtitle={control?.clave_comun}
      onClose={onClose} size="md" cambiosSinGuardar={sucio}>
      <div className="u-stack-12">
        {control?.sembrado && <Aviso tono="info">{t('cert.bib_aviso_sembrado_control')}</Aviso>}
        {!control && <Input label={t('cert.bib_clave')} hint={t('cert.bib_clave_ayuda')} value={f.clave_comun} maxLength={80} required
          onChange={e => set('clave_comun', e.target.value)} />}
        <Input label={t('cert.titulo')} value={f.titulo} maxLength={300} required onChange={e => set('titulo', e.target.value)} />
        <Textarea label={t('cert.descripcion')} value={f.descripcion} rows={4} onChange={e => set('descripcion', e.target.value)} />
        <SelectRico label={t('cert.dominio')} valor={f.dominio} onChange={v => set('dominio', v)} opciones={[
          { valor: '', etiqueta: t('cert.bib_sin_dominio') },
          ...opcionesDeDominio.map(d => ({ valor: d, etiqueta: t(`cert.dominio_${d}`, d) }))]} />
        <Textarea label={t('cert.evidencia_sugerida')} hint={t('cert.bib_evidencia_ayuda')} value={f.evidencia} rows={3}
          onChange={e => set('evidencia', e.target.value)} />
        <PieDeModal>
          <Button disabled={!f.titulo.trim() || (!control && !f.clave_comun.trim()) || !sucio} loading={guardar.isPending}
            onClick={() => guardar.mutate()}>{t('cert.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('cert.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function FichaControl({ control: c, marcos, onEditar, onActivar, onClose }: {
  control: Control; marcos: Marco[]; onEditar: () => void; onActivar: () => void; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const invalidar = useInvalidar()
  const { puede } = useAuth()
  const administrar = puede('certificaciones.administrar')
  const nombreMarco = useNombreDeMarco()
  const [formCorr, setFormCorr] = useState<Correspondencia | 'nueva' | null>(null)
  const revisar = useMutation({ mutationFn: (id: string) => certApi.revisada(id),
    onSuccess: () => { void invalidar() }, onError: e => toast.error(extractErr(e)) })
  const quitar = useMutation({ mutationFn: (id: string) => certApi.quitarCorrespondencia(id),
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')) }, onError: e => toast.error(extractErr(e)) })
  return (
    <Modal open title={c.titulo} subtitle={c.clave_comun} onClose={onClose} size="lg" avisarSinGuardar={false}>
      <div className="u-stack-12">
        <Procedencia sembrado={c.sembrado} editado={c.editado} activo={c.activo} />
        {administrar && (
          <div className="cert-acciones">
            <Button size="sm" variant="secondary" icon={<Pencil />} onClick={onEditar}>{t('cert.bib_editar_control')}</Button>
            <Button size="sm" variant="secondary" icon={c.activo ? <Power /> : <RotateCcw />} onClick={onActivar}>
              {c.activo ? t('cert.bib_desactivar') : t('cert.bib_reactivar')}</Button>
            <Button size="sm" icon={<Plus />} onClick={() => setFormCorr('nueva')}>{t('cert.bib_anadir_correspondencia')}</Button>
          </div>
        )}
        {c.descripcion && <p className="cert-texto">{c.descripcion}</p>}
        {c.evidencia_sugerida.length > 0 && (
          <div><strong>{t('cert.evidencia_sugerida')}</strong><ul>{c.evidencia_sugerida.map(x => <li key={x}>{x}</li>)}</ul></div>)}
        <Tabla<Correspondencia> etiqueta={t('cert.correspondencias')} filas={c.correspondencias}
          vacio={{ icono: <ListChecks />, titulo: t('cert.bib_sin_correspondencias') }}
          columnas={[
            { key: 'marco', label: t('cert.marco'), render: (_v, r) => nombreMarco(r.marco) },
            { key: 'id_control', label: t('cert.identificador'), render: (_v, r) => (
              <div className="cert-celda"><span>{r.id_control}</span>
                {r.id_semilla && r.id_semilla !== r.id_control && <span className="cert-apagado">{t('cert.antes', { version: r.id_semilla })}</span>}</div>) },
            { key: 'nivel', label: t('cert.nivel'), render: (_v, r) => etiquetaNivel(t, r.nivel) },
            { key: 'texto_oficial', label: t('cert.texto_oficial'), render: (_v, r) => (r.texto_oficial
              ? <span className="cert-texto">{r.texto_oficial}</span> : <span className="cert-apagado">{t('cert.sin_texto_oficial')}</span>) },
            { key: 'afectado', label: t('cert.version'), sortable: false, render: (_v, r) => (r.afectado_por_version
              ? (administrar
                ? <Button size="sm" variant="secondary" onClick={() => revisar.mutate(r.id)}>{t('cert.marcar_revisada')}</Button>
                : t('cert.afectado_por_version'))
              : '—') },
            ...(administrar ? [{ key: 'acciones', label: t('cert.acciones'), sortable: false, render: (_v: never, r: Correspondencia) => (
              <div className="cert-acciones">
                <IconButton variante="caja" ariaLabel={t('cert.bib_editar_de', { nombre: r.id_control })} onClick={() => setFormCorr(r)}>
                  <Pencil /></IconButton>
                <IconButton variante="caja" tono="peligro" ariaLabel={t('cert.bib_quitar_de', { nombre: r.id_control })}
                  onClick={async () => { if (await confirmar({ message: t('cert.bib_confirmar_quitar_correspondencia'), danger: true })) quitar.mutate(r.id) }}>
                  <Trash2 /></IconButton>
              </div>) }] : []),
          ]} />
      </div>
      {formCorr && <FormCorrespondencia control={c} marcos={marcos} correspondencia={formCorr === 'nueva' ? null : formCorr}
        onClose={() => setFormCorr(null)} />}
    </Modal>
  )
}

/** Añadir (marco, identificador, nivel) o editar (identificador, nivel) una correspondencia. Valida el servidor
 *  igual que la carga del contenido: marco activo, identificador, nivel de los del marco y sin repetir. */
function FormCorrespondencia({ control, marcos, correspondencia, onClose }: {
  control: Control; marcos: Marco[]; correspondencia: Correspondencia | null; onClose: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const invalidar = useInvalidar()
  const inicial = { marco: correspondencia?.marco ?? '', id_control: correspondencia?.id_control ?? '', nivel: correspondencia?.nivel ?? '' }
  const [f, setF] = useState(inicial)
  const sucio = JSON.stringify(f) !== JSON.stringify(inicial)
  const elegido = marcos.find(m => m.clave === f.marco)
  const guardar = useMutation({
    mutationFn: () => {
      const nivel = f.nivel.trim() || null
      return correspondencia
        ? certApi.editarCorrespondencia(correspondencia.id, { id_control: f.id_control.trim(), nivel })
        : certApi.anadirCorrespondencia(control.id, { marco: f.marco, id_control: f.id_control.trim(), nivel })
    },
    onSuccess: () => { void invalidar(); toast.success(t('cert.guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={correspondencia ? t('cert.bib_editar_correspondencia') : t('cert.bib_anadir_correspondencia')}
      subtitle={control.titulo} onClose={onClose} size="sm" cambiosSinGuardar={sucio}>
      <div className="u-stack-12">
        {control.sembrado && <Aviso tono="info">{t('cert.bib_aviso_sembrado_control')}</Aviso>}
        <SelectRico label={t('cert.marco')} valor={f.marco} disabled={!!correspondencia} required
          onChange={v => setF(x => ({ ...x, marco: v, nivel: '' }))}
          opciones={marcos.filter(m => m.activo || m.clave === f.marco).map(m => ({ valor: m.clave, etiqueta: nombreDeMarco(t, m) }))} />
        <Input label={t('cert.identificador')} value={f.id_control} maxLength={60} required
          onChange={e => setF(x => ({ ...x, id_control: e.target.value }))} />
        {elegido && elegido.niveles.length > 0
          ? <SelectRico label={t('cert.nivel')} valor={f.nivel} onChange={v => setF(x => ({ ...x, nivel: v }))} opciones={[
            { valor: '', etiqueta: t('cert.bib_sin_nivel') }, ...elegido.niveles.map(n => ({ valor: n, etiqueta: etiquetaNivel(t, n) }))]} />
          : <Input label={t('cert.nivel')} hint={t('cert.bib_nivel_libre_ayuda')} value={f.nivel} maxLength={30}
            onChange={e => setF(x => ({ ...x, nivel: e.target.value }))} />}
        <PieDeModal>
          <Button disabled={!f.marco || !f.id_control.trim() || !sucio} loading={guardar.isPending} onClick={() => guardar.mutate()}>
            {t('cert.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('cert.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** CSV `marco;id_control;texto_oficial[;id_control_nuevo]` o JSON `[{marco, id_control, texto_oficial, id_control_nuevo}]`,
 *  pegado o desde un fichero (PENDIENTE 39: lo lee y valida el servidor; nada del fichero se ejecuta). */
function ImportarTexto({ onClose }: { onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [texto, setTexto] = useState('')
  const [titular, setTitular] = useState('')
  const [fichero, setFichero] = useState<File | null>(null)
  const filas = (): Record<string, unknown>[] => {
    const s = texto.trim()
    if (s.startsWith('[')) return JSON.parse(s) as Record<string, unknown>[]
    return s.split(/\r?\n/).filter(Boolean).map(l => {
      const [marco, id_control, texto_oficial, id_control_nuevo] = l.split(';')
      return { marco: marco?.trim(), id_control: id_control?.trim(), texto_oficial: texto_oficial ?? null,
        id_control_nuevo: id_control_nuevo?.trim() || undefined }
    })
  }
  const importar = useMutation({
    mutationFn: () => (fichero ? certApi.importarTextoDeFichero(fichero, titular) : certApi.importarTexto(filas(), { titular })),
    onSuccess: r => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo });
      toast.success(t('cert.importado', { a: r.actualizados, r: r.renombrados, s: r.sin_casar.length })); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('cert.importar_texto')} subtitle={t('cert.importar_texto_ayuda')} onClose={onClose} size="lg"
      cambiosSinGuardar={!!texto || !!fichero}>
      <div className="u-stack-12">
        <Textarea label={t('cert.licencia_titular')} value={titular} rows={1} onChange={e => setTitular(e.target.value)} />
        <SelectorDeFichero fichero={fichero} onFichero={setFichero} etiqueta={t('cert.elegir_fichero_texto')}
          accept={TIPOS_DE_TEXTO_OFICIAL} />
        {!fichero && <Textarea label={t('cert.contenido_a_importar')} value={texto} rows={12} onChange={e => setTexto(e.target.value)} />}
        <PieDeModal>
          <Button disabled={!fichero && !texto.trim()} loading={importar.isPending} onClick={() => importar.mutate()}>{t('cert.importar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('cert.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
