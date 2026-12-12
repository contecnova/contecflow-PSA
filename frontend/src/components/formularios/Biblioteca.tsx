/**
 * Biblioteca de plantillas de formulario (docs/AUDITORIAS.md §10.5): las de la empresa y las
 * sembradas (5S, LPA, ISO 9001/14001/45001, Gemba, proveedor, inspección), con filtros; crear,
 * importar un JSON exportado y «generar desde norma» (catálogo de Certificaciones).
 */
import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, FileUp, Upload } from 'lucide-react'
import {
  BarraDeFiltros, Buscador, Button, Input, Modal, PieDeModal, Segmentado, Select, SelectRico, Tabla, Textarea,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { PlantillaEnLista, Textos } from '../../services/api/formularios'
import { CamposDeNombres } from './FichaDePlantilla'
import { CLAVE_VALIDA, EstadoFrm, textoEn, useCatalogoFrm } from './comun'

export type ModalDeBiblioteca = 'nueva' | 'importar' | 'norma' | null

interface Props {
  onAbrir: (id: string) => void
  puedeEditar: boolean
  modal: ModalDeBiblioteca
  onModal: (m: ModalDeBiblioteca) => void
}

export default function Biblioteca({ onAbrir, puedeEditar, modal, onModal }: Props) {
  const t = useAppT()
  const { lang } = useAppLang()
  const [q, setQ] = useState('')
  const [origen, setOrigen] = useState('')
  const [estado, setEstado] = useState('')
  const filtros = { origen: origen || undefined, estado: estado || undefined, q: q || undefined }
  const { data: filas = [], isLoading } = useQuery({ queryKey: CLAVES_FRM.plantillas(filtros), queryFn: () => frmApi.plantillas(filtros) })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={puedeEditar ? (
        <div className="frm-fila">
          <Button variant="secondary" icon={<Upload />} onClick={() => onModal('importar')}>{t('frm.importar')}</Button>
          <Button variant="secondary" icon={<BookOpen />} onClick={() => onModal('norma')}>{t('frm.desde_norma')}</Button>
        </div>) : undefined}>
        <Buscador value={q} onChange={setQ} retardo={300} placeholder={t('frm.buscar')} />
        <Segmentado aria-label={t('frm.origen')} valor={origen} onChange={setOrigen} opciones={[
          { valor: '', etiqueta: t('frm.origen_todas') }, { valor: 'empresa', etiqueta: t('frm.origen_empresa') },
          { valor: 'sembradas', etiqueta: t('frm.origen_sembradas') }]} />
        <Select suelto aria-label={t('frm.estado')} value={estado} placeholder={t('frm.todos_los_estados')}
          onChange={e => setEstado(e.target.value)}
          options={['borrador', 'publicada', 'retirada'].map(e => ({ value: e, label: t(`frm.estado_${e}`) }))} />
      </BarraDeFiltros>
      <Tabla<PlantillaEnLista> etiqueta={t('frm.biblioteca')} filas={filas} cargando={isLoading} ordenable claveDeFila={p => p.id}
        onFila={p => onAbrir(p.id)}
        vacio={{ icono: <BookOpen />, titulo: t('frm.sin_plantillas') }}
        columnas={[
          { key: 'nombre', label: t('frm.nombre'), cabeceraDeFila: true, valorOrden: p => textoEn(p.nombres, lang),
            render: (_v, p) => (
              <div className="u-stack-6"><span>{textoEn(p.nombres, lang) || p.clave}</span><span className="frm-apagado">{p.clave}</span></div>) },
          { key: 'familia', label: t('frm.familia'), render: (_v, p) => (p.familia ? t(`frm.familia_${p.familia}`) : '—') },
          { key: 'estado', label: t('frm.estado'), render: (_v, p) => <EstadoFrm valor={p.estado} /> },
          { key: 'version_vigente', label: t('frm.vigente'), alinear: 'derecha',
            render: (_v, p) => (p.version_vigente ? `v${p.version_vigente}` : '—') },
          { key: 'borrador', label: t('frm.borrador'), render: (_v, p) => (p.borrador ? `v${p.borrador}` : '—') },
          { key: 'sembrada', label: t('frm.origen'),
            render: (_v, p) => (p.sembrada ? (p.editada ? t('frm.sembrada_editada') : t('frm.sembrada')) : t('frm.de_la_empresa')) },
        ]} />
      {modal === 'nueva' && <ModalNueva onClose={() => onModal(null)} onHecho={onAbrir} />}
      {modal === 'importar' && <ModalImportar onClose={() => onModal(null)} onHecho={onAbrir} />}
      {modal === 'norma' && <ModalDesdeNorma onClose={() => onModal(null)} onHecho={onAbrir} />}
    </div>
  )
}

const limpiar = (v: Textos): Textos => Object.fromEntries(Object.entries(v).filter(([, x]) => x && x.trim()))

function ModalNueva({ onClose, onHecho }: { onClose: () => void; onHecho: (id: string) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoFrm()
  const [clave, setClave] = useState('')
  const [nombres, setNombres] = useState<Textos>({})
  const [familia, setFamilia] = useState('')
  const crear = useMutation({
    mutationFn: () => frmApi.crear({ clave, nombres: limpiar(nombres), familia: familia || null, uso: 'auditoria',
      contenido: { secciones: [{ clave: 'seccion_1', titulos: limpiar(nombres), preguntas: [] }] } }),
    onSuccess: p => { qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] }); onClose(); onHecho(p.id) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.nueva')} onClose={onClose} size="lg" cambiosSinGuardar={!!clave}>
      <div className="u-stack-12">
        <Input label={t('frm.clave')} value={clave} maxLength={80} hint={t('frm.clave_ayuda')} required
          error={clave && !CLAVE_VALIDA.test(clave) ? t('frm.clave_no_valida') : undefined} onChange={e => setClave(e.target.value)} />
        <CamposDeNombres etiqueta={t('frm.nombre')} valor={nombres} onChange={setNombres} />
        <Select label={t('frm.familia')} value={familia} placeholder={t('frm.sin_familia')} onChange={e => setFamilia(e.target.value)}
          options={(catalogo?.familias ?? []).map(f => ({ value: f, label: t(`frm.familia_${f}`) }))} />
        <PieDeModal>
          <Button disabled={!CLAVE_VALIDA.test(clave) || !nombres.es?.trim()} loading={crear.isPending} onClick={() => crear.mutate()}>
            {t('frm.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function ModalImportar({ onClose, onHecho }: { onClose: () => void; onHecho: (id: string) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fichero = useRef<HTMLInputElement>(null)
  const [texto, setTexto] = useState('')
  const [clave, setClave] = useState('')
  const [mal, setMal] = useState(false)
  const importar = useMutation({
    mutationFn: () => frmApi.importar(JSON.parse(texto), clave || undefined),
    onSuccess: p => { qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] }); onClose(); onHecho(p.id) },
    onError: e => toast.error(extractErr(e)),
  })
  const enviar = () => {
    try {
      JSON.parse(texto)
      setMal(false)
      importar.mutate()
    } catch {
      setMal(true)
    }
  }
  return (
    <Modal open title={t('frm.importar')} subtitle={t('frm.importar_ayuda')} onClose={onClose} size="lg" cambiosSinGuardar={!!texto}>
      <div className="u-stack-12">
        <input ref={fichero} type="file" hidden accept="application/json,.json" aria-hidden="true" tabIndex={-1}
          onChange={async e => { const f = e.target.files?.[0]; if (f) setTexto(await f.text()) }} />
        <div><Button variant="secondary" icon={<FileUp />} onClick={() => fichero.current?.click()}>{t('frm.elegir_fichero')}</Button></div>
        <Textarea label={t('frm.contenido_json')} value={texto} rows={10} error={mal ? t('frm.json_mal') : undefined}
          onChange={e => setTexto(e.target.value)} />
        <Input label={t('frm.clave_nueva')} value={clave} maxLength={80} hint={t('frm.clave_nueva_ayuda')}
          error={clave && !CLAVE_VALIDA.test(clave) ? t('frm.clave_no_valida') : undefined} onChange={e => setClave(e.target.value)} />
        <PieDeModal>
          <Button disabled={!texto.trim() || (!!clave && !CLAVE_VALIDA.test(clave))} loading={importar.isPending} onClick={enviar}>
            {t('frm.importar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function ModalDesdeNorma({ onClose, onHecho }: { onClose: () => void; onHecho: (id: string) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoFrm()
  const { data: normas = [] } = useQuery({ queryKey: CLAVES_FRM.normas, queryFn: frmApi.normas })
  const [norma, setNorma] = useState('')
  const [clave, setClave] = useState('')
  const [tipo, setTipo] = useState('ok_nok_na')
  const [evidencia, setEvidencia] = useState('ninguna')
  const [familia, setFamilia] = useState('sistema')
  const generar = useMutation({
    mutationFn: () => frmApi.desdeNorma({ norma, clave, tipo, evidencia, familia }),
    onSuccess: p => { qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] }); onClose(); onHecho(p.id) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.desde_norma')} subtitle={t('frm.desde_norma_ayuda')} onClose={onClose} size="lg">
      <div className="u-stack-12">
        <SelectRico label={t('frm.norma')} valor={norma}
          onChange={v => { setNorma(v); if (!clave) setClave(`auditoria_${v}`.replace(/[^a-z0-9_]/g, '_').slice(0, 80)) }}
          opciones={normas.map(n => ({ valor: n.clave, etiqueta: n.nombre, descripcion: t('frm.n_controles', { n: n.controles }) }))} />
        <Input label={t('frm.clave')} value={clave} maxLength={80}
          error={clave && !CLAVE_VALIDA.test(clave) ? t('frm.clave_no_valida') : undefined} onChange={e => setClave(e.target.value)} />
        <div className="ui-rejilla-campos">
          <Select label={t('frm.tipo_de_las_preguntas')} value={tipo} placeholder={false} onChange={e => setTipo(e.target.value)}
            options={['ok_nok_na', 'si_no_na', 'escala'].map(x => ({ value: x, label: t(`frm.tipo_${x}`) }))} />
          <Select label={t('frm.evidencia')} value={evidencia} placeholder={false} onChange={e => setEvidencia(e.target.value)}
            options={(catalogo?.evidencias ?? ['ninguna']).map(x => ({ value: x, label: t(`frm.evidencia_${x}`) }))} />
          <Select label={t('frm.familia')} value={familia} placeholder={false} onChange={e => setFamilia(e.target.value)}
            options={(catalogo?.familias ?? ['sistema']).map(f => ({ value: f, label: t(`frm.familia_${f}`) }))} />
        </div>
        <PieDeModal>
          <Button disabled={!norma || !CLAVE_VALIDA.test(clave)} loading={generar.isPending} onClick={() => generar.mutate()}>
            {t('frm.generar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
