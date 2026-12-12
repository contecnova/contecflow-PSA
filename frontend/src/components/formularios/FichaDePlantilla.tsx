/**
 * Ficha de una plantilla de formulario (docs/AUDITORIAS.md §10.5): cabecera, versiones (publicar,
 * nueva versión desde la publicada, comparar), duplicar, exportar a JSON, retirar o borrar, y el
 * constructor de la versión elegida (`?version=`; por defecto el borrador o la vigente).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Copy, Download, GitCompare, GitBranchPlus, Pencil, RotateCcw, Archive, Trash2 } from 'lucide-react'
import { Button, Card, Cargando, Input, Modal, PieDeModal, Select, SelectRico, StatusBadge, Tabla, Textarea } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { PlantillaConVersiones, Textos, VersionFrm } from '../../services/api/formularios'
import Constructor from './Constructor'
import { CLAVE_VALIDA, EstadoFrm, IDIOMAS_FRM, descargarJson, textoEn, useCatalogoFrm } from './comun'

interface Props {
  id: string
  versionId: string | null
  onVersion: (id: string | null) => void
  onVolver: () => void
  onAbrir: (plantillaId: string) => void
}

export default function FichaDePlantilla({ id, versionId, onVersion, onVolver, onAbrir }: Props) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const { confirmar } = useConfirm()
  const editar = puede('auditorias.plantillas')
  const { data: p, isLoading } = useQuery({ queryKey: CLAVES_FRM.plantilla(id), queryFn: () => frmApi.plantilla(id) })
  const [cabecera, setCabecera] = useState(false)
  const [duplicar, setDuplicar] = useState(false)
  const [comparar, setComparar] = useState(false)
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['frm', 'plantilla'] }); qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] }) }
  const accion = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(), onSuccess: refrescar, onError: e => toast.error(extractErr(e)) })
  const nueva = useMutation({
    mutationFn: () => frmApi.nuevaVersion(id),
    onSuccess: v => { refrescar(); onVersion(v.version.id); toast.success(t('frm.version_nueva_hecha', { numero: v.version.numero })) },
    onError: e => toast.error(extractErr(e)),
  })
  if (isLoading || !p) return <Cargando />

  const elegida = p.versiones.find(v => v.id === versionId)
    ?? p.versiones.find(v => v.estado === 'borrador')
    ?? p.versiones.find(v => v.numero === p.version_vigente)
    ?? p.versiones[0]
  const nunca = p.versiones.every(v => v.estado === 'borrador')
  const exportar = async () => {
    try {
      const datos = await frmApi.exportar(p.id, elegida?.id)
      descargarJson(`${p.clave}-v${elegida?.numero ?? ''}.json`, datos)
    } catch (e) {
      toast.error(extractErr(e))
    }
  }
  const borrar = async () => {
    if (await confirmar({ title: t('frm.borrar'), message: t('frm.borrar_ayuda'), danger: true, confirmLabel: t('frm.borrar') })) {
      accion.mutate(async () => { await frmApi.borrar(p.id); onVolver() })
    }
  }
  return (
    <div className="u-stack-16">
      <div><Button variant="link" icon={<ArrowLeft />} onClick={onVolver}>{t('frm.volver_biblioteca')}</Button></div>
      <Card>
        <div className="u-stack-8">
          <div className="u-row-between">
            <div className="u-stack-6">
              <strong>{textoEn(p.nombres, lang) || p.clave}</strong>
              <span className="frm-apagado">{p.clave} · {t(`frm.uso_${p.uso}`)}{p.familia ? ` · ${t(`frm.familia_${p.familia}`)}` : ''}</span>
            </div>
            <div className="frm-fila">
              <EstadoFrm valor={p.estado} />
              <StatusBadge kind={p.sembrada ? 'info' : 'neutral'} caps={false}>
                {p.sembrada ? (p.editada ? t('frm.sembrada_editada') : t('frm.sembrada')) : t('frm.de_la_empresa')}</StatusBadge>
            </div>
          </div>
          {p.descripciones && <p className="frm-apagado">{textoEn(p.descripciones, lang)}</p>}
          <div className="frm-fila">
            {editar && <Button variant="secondary" icon={<Pencil />} onClick={() => setCabecera(true)}>{t('frm.editar_cabecera')}</Button>}
            {editar && <Button variant="secondary" icon={<Copy />} onClick={() => setDuplicar(true)}>{t('frm.duplicar')}</Button>}
            <Button variant="secondary" icon={<Download />} onClick={exportar}>{t('frm.exportar')}</Button>
            {p.versiones.length > 1 && <Button variant="secondary" icon={<GitCompare />} onClick={() => setComparar(true)}>{t('frm.comparar')}</Button>}
            {editar && p.estado !== 'retirada' && !nunca && (
              <Button variant="secondary" icon={<Archive />} onClick={() => accion.mutate(() => frmApi.retirar(p.id))}>{t('frm.retirar')}</Button>)}
            {editar && p.estado === 'retirada' && (
              <Button variant="secondary" icon={<RotateCcw />} onClick={() => accion.mutate(() => frmApi.reactivar(p.id))}>{t('frm.reactivar')}</Button>)}
            {editar && nunca && !p.sembrada && <Button variant="danger" icon={<Trash2 />} onClick={borrar}>{t('frm.borrar')}</Button>}
          </div>
        </div>
      </Card>
      <Card>
        <div className="u-stack-8">
          <div className="u-row-between">
            <strong>{t('frm.versiones')}</strong>
            {editar && !p.borrador && (
              <Button icon={<GitBranchPlus />} loading={nueva.isPending} onClick={() => nueva.mutate()}>{t('frm.version_nueva')}</Button>)}
          </div>
          <Tabla<VersionFrm> etiqueta={t('frm.versiones')} filas={p.versiones} claveDeFila={v => v.id} densidad="compacta"
            onFila={v => onVersion(v.id)} filaActiva={elegida?.id}
            columnas={[
              { key: 'numero', label: t('frm.version'), cabeceraDeFila: true, render: (_v, v) => `v${v.numero}${v.numero === p.version_vigente ? ` · ${t('frm.vigente')}` : ''}` },
              { key: 'estado', label: t('frm.estado'), render: (_v, v) => <EstadoFrm valor={v.estado} /> },
              { key: 'publicada_en', label: t('frm.publicada_en'), render: (_v, v) => (v.publicada_en ? fmtDateTime(v.publicada_en) : '—') },
              { key: 'huella', label: t('frm.huella_col'), render: (_v, v) => (v.huella ? v.huella.slice(0, 12) : '—') },
              { key: 'idiomas', label: t('frm.idiomas'), render: (_v, v) => v.idiomas.map(i => i.toUpperCase()).join(' · ') },
              { key: 'notas_cambio', label: t('frm.notas_cambio'), render: (_v, v) => v.notas_cambio || '—' },
            ]} />
        </div>
      </Card>
      {elegida && <Constructor key={elegida.id} versionId={elegida.id} puedeEditar={editar} onDescartada={() => onVersion(null)} />}
      {cabecera && <ModalCabecera plantilla={p} onClose={() => setCabecera(false)} />}
      {duplicar && <ModalDuplicar plantilla={p} version={elegida} onClose={() => setDuplicar(false)} onHecho={onAbrir} />}
      {comparar && <ModalComparar plantilla={p} onClose={() => setComparar(false)} />}
    </div>
  )
}

/** Nombres en los tres idiomas (es obligatorio). */
export function CamposDeNombres({ valor, onChange, etiqueta }: { valor: Textos; onChange: (v: Textos) => void; etiqueta: string }) {
  return (
    <div className="ui-rejilla-campos">
      {IDIOMAS_FRM.map(i => (
        <Input key={i} label={`${etiqueta} (${i.toUpperCase()})`} required={i === 'es'} value={valor[i] ?? ''} maxLength={300}
          onChange={e => onChange({ ...valor, [i]: e.target.value })} />))}
    </div>
  )
}

const limpiar = (v: Textos): Textos => Object.fromEntries(Object.entries(v).filter(([, x]) => x && x.trim()))

function ModalCabecera({ plantilla: p, onClose }: { plantilla: PlantillaConVersiones; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoFrm()
  const [nombres, setNombres] = useState<Textos>({ ...p.nombres })
  const [descripcion, setDescripcion] = useState<Textos>({ ...(p.descripciones ?? {}) })
  const [familia, setFamilia] = useState(p.familia ?? '')
  const guardar = useMutation({
    mutationFn: () => frmApi.editar(p.id, { nombres: limpiar(nombres), descripciones: limpiar(descripcion), familia: familia || null }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['frm'] }); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.editar_cabecera')} subtitle={p.clave} onClose={onClose} size="lg">
      <div className="u-stack-12">
        <CamposDeNombres etiqueta={t('frm.nombre')} valor={nombres} onChange={setNombres} />
        {IDIOMAS_FRM.map(i => (
          <Textarea key={i} label={`${t('frm.descripcion')} (${i.toUpperCase()})`} rows={2} value={descripcion[i] ?? ''}
            onChange={e => setDescripcion({ ...descripcion, [i]: e.target.value })} />))}
        <Select label={t('frm.familia')} value={familia} placeholder={t('frm.sin_familia')} onChange={e => setFamilia(e.target.value)}
          options={(catalogo?.familias ?? []).map(f => ({ value: f, label: t(`frm.familia_${f}`) }))} />
        <PieDeModal>
          <Button disabled={!nombres.es?.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('frm.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function ModalDuplicar({ plantilla: p, version, onClose, onHecho }: {
  plantilla: PlantillaConVersiones; version: VersionFrm | undefined; onClose: () => void; onHecho: (id: string) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [clave, setClave] = useState(`${p.clave}_copia`.slice(0, 80))
  const [nombres, setNombres] = useState<Textos>({ ...p.nombres })
  const duplicar = useMutation({
    mutationFn: () => frmApi.duplicar(p.id, { clave, nombres: limpiar(nombres), version_id: version?.id }),
    onSuccess: r => { qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] }); onClose(); onHecho(r.id) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.duplicar')} subtitle={version ? t('frm.desde_version', { numero: version.numero }) : undefined}
      onClose={onClose} size="lg">
      <div className="u-stack-12">
        <Input label={t('frm.clave')} value={clave} maxLength={80} hint={t('frm.clave_ayuda')}
          error={clave && !CLAVE_VALIDA.test(clave) ? t('frm.clave_no_valida') : undefined} onChange={e => setClave(e.target.value)} />
        <CamposDeNombres etiqueta={t('frm.nombre')} valor={nombres} onChange={setNombres} />
        <PieDeModal>
          <Button disabled={!CLAVE_VALIDA.test(clave) || !nombres.es?.trim()} loading={duplicar.isPending}
            onClick={() => duplicar.mutate()}>{t('frm.duplicar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function ModalComparar({ plantilla: p, onClose }: { plantilla: PlantillaConVersiones; onClose: () => void }) {
  const t = useAppT()
  const ordenadas = [...p.versiones].sort((x, y) => x.numero - y.numero)
  const [a, setA] = useState(ordenadas[ordenadas.length - 2]?.id ?? '')
  const [b, setB] = useState(ordenadas[ordenadas.length - 1]?.id ?? '')
  const { data: d, isLoading } = useQuery({ queryKey: CLAVES_FRM.diferencias(a, b), queryFn: () => frmApi.diferencias(a, b),
    enabled: !!a && !!b && a !== b })
  const opciones = ordenadas.map(v => ({ valor: v.id, etiqueta: `v${v.numero} · ${t(`frm.estado_${v.estado}`)}` }))
  const campos = (lista: string[]) => lista.map(c => t(`frm.campo_${c}`)).join(', ')
  return (
    <Modal open title={t('frm.comparar')} onClose={onClose} size="lg">
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <SelectRico label={t('frm.antes')} valor={a} onChange={setA} opciones={opciones} />
          <SelectRico label={t('frm.despues')} valor={b} onChange={setB} opciones={opciones} />
        </div>
        {a === b && <p className="frm-apagado">{t('frm.elige_dos')}</p>}
        {isLoading && a !== b && <Cargando compacto />}
        {d && d.iguales && <p className="frm-apagado">{t('frm.sin_diferencias')}</p>}
        {d && !d.iguales && (
          <ul className="frm-lista">
            {d.secciones.anadidas.map(s => <li key={`sa-${s}`}>{t('frm.dif_seccion_anadida', { clave: s })}</li>)}
            {d.secciones.quitadas.map(s => <li key={`sq-${s}`}>{t('frm.dif_seccion_quitada', { clave: s })}</li>)}
            {d.secciones.cambiadas.map(s => <li key={`sc-${s.clave}`}>{t('frm.dif_seccion_cambiada', { clave: s.clave, campos: campos(s.campos) })}</li>)}
            {d.preguntas.anadidas.map(q => <li key={`pa-${q.clave}`}>{t('frm.dif_pregunta_anadida', { clave: q.clave, seccion: q.seccion })}</li>)}
            {d.preguntas.quitadas.map(q => <li key={`pq-${q.clave}`}>{t('frm.dif_pregunta_quitada', { clave: q.clave, seccion: q.seccion })}</li>)}
            {d.preguntas.cambiadas.map(q => <li key={`pc-${q.clave}`}>{t('frm.dif_pregunta_cambiada', { clave: q.clave, campos: campos(q.campos) })}</li>)}
          </ul>)}
        <PieDeModal><Button variant="secondary" onClick={onClose}>{t('frm.cerrar')}</Button></PieDeModal>
      </div>
    </Modal>
  )
}
