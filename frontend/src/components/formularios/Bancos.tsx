/**
 * Bancos de preguntas (docs/AUDITORIAS.md §10.6): conjuntos de preguntas sin versión para sacar
 * «n al azar» en las LPA (planificador, F3) o insertarlas en un formulario desde el constructor.
 * Las preguntas se editan con el mismo panel que las del formulario, sin lógica condicional.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Library, Plus, Save, Trash2 } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Card, Cargando, EmptyState, IconButton, Input, Modal, PieDeModal, Pulsable, Segmentado, StatusBadge, Switch, Tabla,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { BancoFrm, PreguntaDef, Textos } from '../../services/api/formularios'
import { EditorDePregunta } from './EditorDePregunta'
import { CamposDeNombres } from './FichaDePlantilla'
import { CLAVE_VALIDA, IDIOMAS_FRM, claveNueva, preguntaNueva, textoEn, useCatalogoFrm, useTextoProblema } from './comun'

export default function Bancos({ puedeEditar, nuevo, onNuevo }: { puedeEditar: boolean; nuevo: boolean; onNuevo: (v: boolean) => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const { data: bancos = [], isLoading } = useQuery({ queryKey: CLAVES_FRM.bancos, queryFn: frmApi.bancos })
  const [abierto, setAbierto] = useState<string | null>(null)
  if (abierto) return <EditorDeBanco id={abierto} puedeEditar={puedeEditar} onVolver={() => setAbierto(null)} />
  return (
    <div className="u-stack-16">
      <Tabla<BancoFrm> etiqueta={t('frm.bancos')} filas={bancos} cargando={isLoading} ordenable claveDeFila={b => b.id}
        onFila={b => setAbierto(b.id)} vacio={{ icono: <Library />, titulo: t('frm.sin_bancos') }}
        columnas={[
          { key: 'nombre', label: t('frm.nombre'), cabeceraDeFila: true, valorOrden: b => textoEn(b.nombres, lang),
            render: (_v, b) => (<div className="u-stack-6"><span>{textoEn(b.nombres, lang) || b.clave}</span><span className="frm-apagado">{b.clave}</span></div>) },
          { key: 'n_preguntas', label: t('frm.preguntas'), alinear: 'derecha' },
          { key: 'activo', label: t('frm.estado'), render: (_v, b) => (
            <StatusBadge kind={b.activo ? 'success' : 'neutral'} caps={false}>{b.activo ? t('frm.activo') : t('frm.inactivo')}</StatusBadge>) },
          { key: 'sembrado', label: t('frm.origen'), render: (_v, b) => (b.sembrado ? t('frm.sembrada') : t('frm.de_la_empresa')) },
        ]} />
      {nuevo && <ModalNuevoBanco onClose={() => onNuevo(false)} onHecho={id => { onNuevo(false); setAbierto(id) }} />}
    </div>
  )
}

function EditorDeBanco({ id, puedeEditar, onVolver }: { id: string; puedeEditar: boolean; onVolver: () => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const textoProblema = useTextoProblema()
  const { data: catalogo } = useCatalogoFrm()
  const { data: banco, isLoading } = useQuery({ queryKey: CLAVES_FRM.banco(id), queryFn: () => frmApi.banco(id) })
  const [preguntas, setPreguntas] = useState<PreguntaDef[]>([])
  const [nombres, setNombres] = useState<Textos>({})
  const [activo, setActivo] = useState(true)
  const [sel, setSel] = useState<number | null>(null)
  const [sucio, setSucio] = useState(false)
  const [idioma, setIdioma] = useState<string>(IDIOMAS_FRM.includes(lang as never) ? lang : 'es')
  useEffect(() => {
    if (!banco) return
    setPreguntas(banco.preguntas ?? [])
    setNombres({ ...banco.nombres })
    setActivo(banco.activo)
    setSucio(false)
  }, [banco])
  const guardar = useMutation({
    mutationFn: () => frmApi.guardarBanco(id, { nombres, activo, preguntas }),
    onSuccess: b => { qc.setQueryData(CLAVES_FRM.banco(id), b); qc.invalidateQueries({ queryKey: CLAVES_FRM.bancos }); toast.success(t('frm.guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const borrar = useMutation({
    mutationFn: () => frmApi.borrarBanco(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_FRM.bancos }); onVolver() },
    onError: e => toast.error(extractErr(e)),
  })
  if (isLoading || !banco) return <Cargando />
  const editable = puedeEditar
  const claves = preguntas.map(p => p.clave)
  const mal = claves.some(c => !CLAVE_VALIDA.test(c)) || new Set(claves).size !== claves.length || !nombres.es?.trim()
  const cambiar = (sig: PreguntaDef[]) => { setPreguntas(sig); setSucio(true) }
  const pedirBorrar = async () => {
    if (await confirmar({ title: t('frm.borrar_banco'), message: t('frm.borrar_banco_ayuda'), danger: true, confirmLabel: t('frm.borrar') })) {
      borrar.mutate()
    }
  }
  const errores = (banco.problemas ?? []).filter(p => p.nivel === 'error')
  return (
    <div className="u-stack-16">
      <div><Button variant="link" icon={<ArrowLeft />} onClick={onVolver}>{t('frm.volver_bancos')}</Button></div>
      <Card>
        <div className="u-stack-12">
          <div className="u-row-between">
            <strong>{textoEn(banco.nombres, lang) || banco.clave}</strong>
            {banco.sembrado && <StatusBadge kind="info" caps={false}>{t('frm.sembrada')}</StatusBadge>}
          </div>
          <CamposDeNombres etiqueta={t('frm.nombre')} valor={nombres} onChange={v => { setNombres(v); setSucio(true) }} />
          <div className="frm-fila">
            <Switch label={t('frm.activo')} checked={activo} disabled={!editable} onChange={m => { setActivo(m); setSucio(true) }} />
            {editable && <Button icon={<Save />} disabled={!sucio || mal} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('frm.guardar')}</Button>}
            {editable && !banco.sembrado && <Button variant="danger" icon={<Trash2 />} onClick={pedirBorrar}>{t('frm.borrar_banco')}</Button>}
          </div>
          {sucio && <Aviso tono="aviso">{t('frm.sin_guardar')}</Aviso>}
          {errores.length > 0 && (
            <Aviso tono="peligro" titulo={t('frm.errores_banco', { n: errores.length })}>
              <ul className="frm-lista">{errores.slice(0, 30).map((p, i) => <li key={i}>{textoProblema(p)}</li>)}</ul>
            </Aviso>)}
        </div>
      </Card>
      <Segmentado aria-label={t('frm.idioma_edicion')} valor={idioma} onChange={setIdioma}
        opciones={IDIOMAS_FRM.map(i => ({ valor: i, etiqueta: i.toUpperCase() }))} />
      <div className="frm-constructor">
        <Card>
          <div className="frm-arbol">
            {preguntas.length === 0 && <EmptyState compacto title={t('frm.banco_vacio')} />}
            {preguntas.map((p, i) => (
              <div key={`${p.clave}-${i}`} className="frm-fila">
                <Pulsable className={`frm-nodo${sel === i ? ' frm-nodo--activo' : ''}`} onClick={() => setSel(i)}>
                  <span className="frm-nodo__texto">{textoEn(p.textos, idioma) || p.clave}</span>
                  <span className="frm-nodo__tipo">{t(`frm.tipo_${p.tipo}`)}</span>
                </Pulsable>
                {editable && (
                  <AccionesDeFila>
                    <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.quitar_pregunta')}
                      onClick={() => { cambiar(preguntas.filter((_x, j) => j !== i)); setSel(null) }}><Trash2 /></IconButton>
                  </AccionesDeFila>)}
              </div>
            ))}
            {editable && (
              <div><Button variant="secondary" icon={<Plus />}
                onClick={() => { cambiar([...preguntas, preguntaNueva(claveNueva('pregunta', claves))]); setSel(preguntas.length) }}>
                {t('frm.anadir_pregunta')}</Button></div>)}
          </div>
        </Card>
        <Card>
          {sel === null || !preguntas[sel]
            ? <EmptyState compacto title={t('frm.elige_algo')} />
            : <EditorDePregunta pregunta={preguntas[sel]} idioma={idioma} catalogo={catalogo} disabled={!editable} clavesUsadas={claves}
                onChange={q => cambiar(preguntas.map((x, j) => (j === sel ? q : x)))} />}
        </Card>
      </div>
    </div>
  )
}

function ModalNuevoBanco({ onClose, onHecho }: { onClose: () => void; onHecho: (id: string) => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [clave, setClave] = useState('')
  const [nombres, setNombres] = useState<Textos>({})
  const crear = useMutation({
    mutationFn: () => frmApi.crearBanco({ clave, nombres: Object.fromEntries(Object.entries(nombres).filter(([, x]) => x?.trim())) }),
    onSuccess: b => { qc.invalidateQueries({ queryKey: CLAVES_FRM.bancos }); onHecho(b.id) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.banco_nuevo')} onClose={onClose} size="lg" cambiosSinGuardar={!!clave}>
      <div className="u-stack-12">
        <Input label={t('frm.clave')} value={clave} maxLength={80} required hint={t('frm.clave_ayuda')}
          error={clave && !CLAVE_VALIDA.test(clave) ? t('frm.clave_no_valida') : undefined} onChange={e => setClave(e.target.value)} />
        <CamposDeNombres etiqueta={t('frm.nombre')} valor={nombres} onChange={setNombres} />
        <PieDeModal>
          <Button disabled={!CLAVE_VALIDA.test(clave) || !nombres.es?.trim()} loading={crear.isPending} onClick={() => crear.mutate()}>
            {t('frm.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
