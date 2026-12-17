/**
 * Pestaña «Ámbitos» de `/auditorias` (PENDIENTE 37; docs/AUDITORIAS.md §17.1): el árbol de lo que se audita (sede ›
 * planta › área › línea › puesto, proceso, departamento) con su QR. Medido antes: el árbol solo se creaba en los tests
 * y ningún ámbito tenía QR. Quien administra (`auditorias.administrar`) da de alta (cada ámbito nace con su QR),
 * cambia nombre, código, nivel y responsable, lo desactiva y pide un QR nuevo (el anterior deja de valer); todos los
 * que ven el módulo imprimen la etiqueta (SVG). Código y nombre, nunca ids. Solo kit.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MapPinned, Pencil, Plus, Printer, QrCode, RefreshCw } from 'lucide-react'
import {
  Button, Checkbox, IconButton, Input, Modal, PieDeModal, Segmentado, Select, SelectRico, StatusBadge, Tabla,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { AmbitoGestion } from '../../services/api/auditorias'
import SoloLectura from '../fichas/SoloLectura'
import { useOpcionesDePersonas } from './comun'

/** Niveles del árbol (los mismos que `NIVELES_DE_AMBITO` del servidor). */
export const NIVELES_DE_AMBITO = ['sede', 'planta', 'area', 'linea', 'puesto', 'proceso', 'departamento', 'otro'] as const

export default function Ambitos() {
  const t = useAppT()
  const { puede } = useAuth()
  const administra = puede('auditorias.administrar')
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const [todos, setTodos] = useState('no')
  const [editando, setEditando] = useState<AmbitoGestion | 'nuevo' | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_AUD.ambitos(todos === 'si'), queryFn: () => audApi.ambitos(todos === 'si') })
  const recargar = () => { void qc.invalidateQueries({ queryKey: ['aud', 'ambitos'] }); void qc.invalidateQueries({ queryKey: CLAVES_AUD.catalogo }) }
  const nuevoQr = useMutation({
    mutationFn: (a: AmbitoGestion) => audApi.nuevoQr(a.id),
    onSuccess: () => { recargar(); toast.success(t('aud.amb_qr_nuevo_hecho')) },
    onError: e => toast.error(extractErr(e)),
  })
  const pedirNuevoQr = async (a: AmbitoGestion) => {
    if (await confirmar({ title: t('aud.amb_qr_nuevo'), message: t('aud.amb_qr_nuevo_aviso'), danger: true })) nuevoQr.mutate(a)
  }
  const imprimir = async (a: AmbitoGestion) => {
    try {
      const url = URL.createObjectURL(await audApi.etiquetaQr(a.id))
      window.open(url, '_blank', 'noopener')
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (e) { toast.error(extractErr(e)) }
  }
  return (
    <div className="u-stack-16">
      <div className="u-row-between">
        <Segmentado aria-label={t('aud.amb_mostrar')} valor={todos} onChange={setTodos} opciones={[
          { valor: 'no', etiqueta: t('aud.amb_activos') }, { valor: 'si', etiqueta: t('aud.amb_todos') }]} />
        {administra && <Button icon={<Plus />} onClick={() => setEditando('nuevo')}>{t('aud.amb_nuevo')}</Button>}
      </div>
      <Tabla<AmbitoGestion> etiqueta={t('aud.amb_titulo')} filas={data} cargando={isLoading} claveDeFila={a => a.id}
        vacio={{ icono: <MapPinned />, titulo: t('aud.amb_vacio'), descripcion: administra ? t('aud.amb_vacio_ayuda') : undefined }}
        onFila={setEditando}
        columnas={[
          { key: 'nombre', label: t('aud.amb_nombre'), cabeceraDeFila: true,
            render: (_v, a) => `${'· '.repeat(a.profundidad)}${a.codigo ? `${a.codigo} · ` : ''}${a.nombre}` },
          { key: 'nivel', label: t('aud.amb_nivel'), render: (_v, a) => t(`aud.nivel_${a.nivel}`) },
          { key: 'responsable', label: t('aud.responsable'), render: (_v, a) => a.responsable || '—' },
          { key: 'activo', label: t('aud.estado'), render: (_v, a) => (
            <StatusBadge kind={a.activo ? 'success' : 'neutral'} caps={false}>{t(a.activo ? 'aud.amb_activo' : 'aud.amb_inactivo')}</StatusBadge>) },
          { key: 'tiene_qr', label: t('aud.qr_del_ambito'), render: (_v, a) => (
            <span className="frm-fila">
              <IconButton variante="caja" ariaLabel={t('aud.amb_imprimir_qr')} disabled={!a.tiene_qr} title={t(a.tiene_qr ? 'aud.amb_imprimir_qr' : 'aud.amb_sin_qr')} onClick={() => { void imprimir(a) }}><Printer /></IconButton>
              {administra && <IconButton variante="caja" ariaLabel={t('aud.amb_qr_nuevo')} onClick={() => { void pedirNuevoQr(a) }}><RefreshCw /></IconButton>}
            </span>) },
          ...(administra ? [{ key: 'id', label: t('aud.amb_editar'), render: (_v: unknown, a: AmbitoGestion) => (
            <IconButton variante="caja" ariaLabel={t('aud.amb_editar')} onClick={() => setEditando(a)}><Pencil /></IconButton>) }] : []),
        ]} />
      {editando && <Editor ambito={editando === 'nuevo' ? null : editando} padres={data.filter(a => a.activo)}
        onClose={() => setEditando(null)} onHecho={() => { recargar(); setEditando(null) }} />}
    </div>
  )
}

function Editor({ ambito, padres, onClose, onHecho }: {
  ambito: AmbitoGestion | null; padres: AmbitoGestion[]; onClose: () => void; onHecho: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const editable = useAuth().puede('auditorias.administrar')
  const personas = useOpcionesDePersonas(t('aud.sin_asignar'))
  // Un ámbito no puede colgar de sí mismo ni de algo que cuelga de él.
  const porId = new Map(padres.map(p => [p.id, p]))
  const cuelgaDeEste = (a: AmbitoGestion): boolean => {
    if (a.id === ambito?.id) return true
    const padre = a.padre_id ? porId.get(a.padre_id) : undefined
    return !!padre && cuelgaDeEste(padre)
  }
  const posibles = ambito ? padres.filter(a => !cuelgaDeEste(a)) : padres
  const [d, setD] = useState({
    nombre: ambito?.nombre ?? '', codigo: ambito?.codigo ?? '', nivel: ambito?.nivel ?? 'area',
    responsable_id: ambito?.responsable_id ?? '', padre_id: ambito?.padre_id ?? '', activo: ambito?.activo ?? true,
  })
  const set = <K extends keyof typeof d>(k: K, v: (typeof d)[K]) => setD(x => ({ ...x, [k]: v }))
  const guardar = useMutation({
    mutationFn: () => {
      const comun = { nombre: d.nombre.trim(), codigo: d.codigo.trim() || null, nivel: d.nivel, responsable_id: d.responsable_id || null }
      return ambito ? audApi.editarAmbito(ambito.id, { ...comun, activo: d.activo, padre_id: d.padre_id || null })
        : audApi.crearAmbito({ ...comun, ...(d.padre_id ? { padre_id: d.padre_id } : {}) })
    },
    onSuccess: () => { toast.success(t('aud.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  const cambiado = !!d.nombre && d.nombre !== (ambito?.nombre ?? '')
  return (
    <Modal open title={ambito ? (editable ? t('aud.amb_editar') : ambito.nombre) : t('aud.amb_nuevo')} subtitle={editable ? ambito?.nombre : undefined} onClose={onClose} size="md"
      cambiosSinGuardar={cambiado}>
      <div className="u-stack-12">
        <SoloLectura si={!editable} className="u-stack-12">
        <Input label={t('aud.amb_nombre')} value={d.nombre} required maxLength={200} onChange={e => set('nombre', e.target.value)} />
        <Input label={t('aud.amb_codigo')} value={d.codigo} maxLength={60} onChange={e => set('codigo', e.target.value)} />
        <Select label={t('aud.amb_nivel')} value={d.nivel} placeholder={false} onChange={e => set('nivel', e.target.value)}
          options={NIVELES_DE_AMBITO.map(n => ({ value: n, label: t(`aud.nivel_${n}`) }))} />
        <Select label={t('aud.amb_padre')} value={d.padre_id} placeholder={t('aud.amb_sin_padre')} onChange={e => set('padre_id', e.target.value)}
            options={posibles.map(a => ({ value: a.id, label: `${'· '.repeat(a.profundidad)}${a.codigo ? `${a.codigo} · ` : ''}${a.nombre}` }))} />
        <SelectRico label={t('aud.responsable')} valor={d.responsable_id} onChange={v => set('responsable_id', v)} opciones={personas} />
        {ambito && <Checkbox label={t('aud.amb_activo')} checked={d.activo} onChange={m => set('activo', m)} />}
        </SoloLectura>
        {!ambito && <p className="frm-apagado"><QrCode size={14} aria-hidden="true" /> {t('aud.amb_nace_con_qr')}</p>}
        <PieDeModal>
          {editable && <Button disabled={!d.nombre.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.guardar')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t(editable ? 'aud.cancelar' : 'common.close')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
