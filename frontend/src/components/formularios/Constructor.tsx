/**
 * Constructor de formularios (Auditorías F1, docs/AUDITORIAS.md §10.1): árbol de secciones y
 * preguntas a la izquierda, propiedades a la derecha, vista previa evaluada al momento.
 *
 * Trabaja sobre una copia local del contenido del BORRADOR; «Guardar» la manda entera
 * (`PUT /formularios/versiones/{id}`, el servidor conserva las filas por clave). La validación
 * completa la hace el servidor y se ve aquí (los problemas del último guardado). Una versión
 * publicada o retirada se ve en solo lectura: para cambiarla se abre una versión nueva.
 */
import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, Eye, Languages, Library, PencilRuler, Plus, Rocket, Save, Sparkles, Trash2 } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Card, Cargando, Checkbox, EmptyState, GrupoDeOpciones, IconButton, Modal, PieDeModal, Pulsable, Segmentado,
  SelectRico, StatusBadge, Switch,
} from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { InformeTraduccion, PreguntaDef, SeccionDef, VersionConContenido } from '../../services/api/formularios'
import { EditorDePregunta, EditorDeSeccion } from './EditorDePregunta'
import VistaPrevia from './VistaPrevia'
import { PreguntasConIa, useIaDeAuditorias } from '../auditorias/PropuestasIa'
import {
  CLAVE_VALIDA, EstadoFrm, IDIOMAS_FRM, claveNueva, preguntaNueva, textoEn, todasLasPreguntas, useCatalogoFrm, useTextoProblema,
} from './comun'

type Seleccion = { s: number; p?: number } | null

const mover = <T,>(lista: T[], i: number, d: number): T[] => {
  const j = i + d
  if (j < 0 || j >= lista.length) return lista
  const sig = [...lista]
  ;[sig[i], sig[j]] = [sig[j], sig[i]]
  return sig
}

export default function Constructor({ versionId, puedeEditar, onDescartada }: {
  versionId: string; puedeEditar: boolean; onDescartada: () => void
}) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar, pedirTexto } = useConfirm()
  const textoProblema = useTextoProblema()
  const { data: catalogo } = useCatalogoFrm()
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FRM.version(versionId), queryFn: () => frmApi.version(versionId) })
  const [secciones, setSecciones] = useState<SeccionDef[]>([])
  const [idiomas, setIdiomas] = useState<string[]>([...IDIOMAS_FRM])
  const [sucio, setSucio] = useState(false)
  const [sel, setSel] = useState<Seleccion>(null)
  const [vista, setVista] = useState<'diseno' | 'previa'>('diseno')
  const [idioma, setIdioma] = useState<string>(IDIOMAS_FRM.includes(lang as never) ? lang : 'es')
  const [traducir, setTraducir] = useState(false)
  const [desdeBanco, setDesdeBanco] = useState(false)
  // F7 (D11, docs/AUDITORIAS.md §16.4): preguntas propuestas por la IA (si la empresa la activó); se añaden al borrador.
  const [conIa, setConIa] = useState(false)
  const iaActivada = useIaDeAuditorias()

  useEffect(() => {
    if (!data) return
    setSecciones(data.contenido.secciones)
    setIdiomas(data.version.idiomas)
    setSucio(false)
    setSel(s => s ?? (data.contenido.secciones.length ? { s: 0 } : null))
  }, [data])

  const editable = puedeEditar && data?.version.estado === 'borrador'
  const cambiar = (sig: SeccionDef[]) => { setSecciones(sig); setSucio(true) }
  const preguntas = useMemo(() => todasLasPreguntas(secciones), [secciones])
  const clavesPreguntas = preguntas.map(p => p.clave)
  const clavesSecciones = secciones.map(s => s.clave)
  const clavesMal = [...clavesPreguntas, ...clavesSecciones].some(c => !CLAVE_VALIDA.test(c))
    || new Set(clavesPreguntas).size !== clavesPreguntas.length || new Set(clavesSecciones).size !== clavesSecciones.length

  const listo = (v: VersionConContenido) => {
    qc.setQueryData(CLAVES_FRM.version(v.version.id), v)
    qc.invalidateQueries({ queryKey: CLAVES_FRM.plantilla(v.plantilla.id) })
    qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] })
  }
  const guardar = useMutation({
    mutationFn: () => frmApi.guardar(versionId, { secciones, idiomas }),
    onSuccess: v => { listo(v); toast.success(t('frm.guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  const publicar = useMutation({
    mutationFn: (notas: string) => frmApi.publicar(versionId, notas || undefined),
    onSuccess: v => { listo(v); toast.success(t('frm.publicada', { numero: v.version.numero })) },
    onError: e => toast.error(extractErr(e)),
  })
  const descartar = useMutation({
    mutationFn: () => frmApi.descartar(versionId),
    onSuccess: () => {
      qc.removeQueries({ queryKey: CLAVES_FRM.version(versionId) })
      qc.invalidateQueries({ queryKey: ['frm', 'plantilla'] })
      qc.invalidateQueries({ queryKey: ['frm', 'plantillas'] })
      toast.success(t('frm.descartado'))
      onDescartada()
    },
    onError: e => toast.error(extractErr(e)),
  })

  if (isLoading || !data) return <Cargando />

  const pedirPublicar = async () => {
    if (sucio) { toast.error(t('frm.guarda_antes')); return }
    const notas = await pedirTexto({ title: t('frm.publicar'), message: t('frm.publicar_ayuda'), label: t('frm.notas_cambio'),
      multiline: true, confirmLabel: t('frm.publicar') })
    if (notas !== null) publicar.mutate(notas)
  }
  const pedirDescartar = async () => {
    if (await confirmar({ title: t('frm.descartar'), message: t('frm.descartar_ayuda'), danger: true, confirmLabel: t('frm.descartar') })) {
      descartar.mutate()
    }
  }

  const seccionSel = sel ? secciones[sel.s] : undefined
  const preguntaSel = sel && sel.p !== undefined && seccionSel ? seccionSel.preguntas[sel.p] : undefined
  const setPregunta = (s: number, p: number, q: PreguntaDef) =>
    cambiar(secciones.map((x, i) => (i === s ? { ...x, preguntas: x.preguntas.map((y, j) => (j === p ? q : y)) } : x)))
  const anadirSeccion = () => {
    const clave = claveNueva('seccion', clavesSecciones)
    cambiar([...secciones, { clave, titulos: {}, peso: 1, preguntas: [] }])
    setSel({ s: secciones.length })
  }
  const anadirPregunta = (s: number) => {
    const p = preguntaNueva(claveNueva('pregunta', clavesPreguntas))
    cambiar(secciones.map((x, i) => (i === s ? { ...x, preguntas: [...x.preguntas, p] } : x)))
    setSel({ s, p: secciones[s].preguntas.length })
  }
  const quitar = (s: number, p?: number) => {
    if (p === undefined) cambiar(secciones.filter((_x, i) => i !== s))
    else cambiar(secciones.map((x, i) => (i === s ? { ...x, preguntas: x.preguntas.filter((_y, j) => j !== p) } : x)))
    setSel(null)
  }
  const moverSeccion = (s: number, d: number) => { cambiar(mover(secciones, s, d)); setSel({ s: Math.max(0, Math.min(secciones.length - 1, s + d)) }) }
  const moverPregunta = (s: number, p: number, d: number) => {
    const lista = secciones[s].preguntas
    cambiar(secciones.map((x, i) => (i === s ? { ...x, preguntas: mover(lista, p, d) } : x)))
    setSel({ s, p: Math.max(0, Math.min(lista.length - 1, p + d)) })
  }
  const errores = data.problemas.filter(p => p.nivel === 'error')
  const avisos = data.problemas.filter(p => p.nivel === 'aviso')

  return (
    <div className="u-stack-16">
      <div className="frm-fila">
        <Segmentado aria-label={t('frm.vista')} valor={vista} onChange={v => setVista(v as 'diseno' | 'previa')} opciones={[
          { valor: 'diseno', etiqueta: t('frm.vista_diseno'), icon: <PencilRuler size={14} /> },
          { valor: 'previa', etiqueta: t('frm.vista_previa'), icon: <Eye size={14} /> }]} />
        {vista === 'diseno' && (
          <Segmentado aria-label={t('frm.idioma_edicion')} valor={idioma} onChange={setIdioma}
            opciones={idiomas.map(i => ({ valor: i, etiqueta: i.toUpperCase() }))} />)}
        <EstadoFrm valor={data.version.estado} />
        {data.version.huella && <StatusBadge kind="neutral" caps={false}>{t('frm.huella', { huella: data.version.huella.slice(0, 12) })}</StatusBadge>}
        {data.intacta === false && <StatusBadge kind="danger" caps={false}>{t('frm.huella_no_cuadra')}</StatusBadge>}
        {editable && (<>
          <Button icon={<Save />} disabled={!sucio || clavesMal} loading={guardar.isPending} onClick={() => guardar.mutate()}>
            {t('frm.guardar')}</Button>
          <Button variant="secondary" icon={<Languages />} disabled={sucio} title={sucio ? t('frm.guarda_antes') : undefined}
            onClick={() => setTraducir(true)}>{t('frm.traducir')}</Button>
          <Button variant="secondary" icon={<Rocket />} disabled={sucio || !data.publicable} loading={publicar.isPending}
            onClick={pedirPublicar}>{t('frm.publicar')}</Button>
          <Button variant="danger" icon={<Trash2 />} loading={descartar.isPending} onClick={pedirDescartar}>{t('frm.descartar')}</Button>
        </>)}
      </div>
      {!editable && <Aviso tono="info">{puedeEditar ? t('frm.solo_lectura_publicada') : t('frm.solo_lectura')}</Aviso>}
      {sucio && <Aviso tono="aviso">{t('frm.sin_guardar')}</Aviso>}
      {editable && errores.length > 0 && (
        <Aviso tono="peligro" titulo={t('frm.errores_para_publicar', { n: errores.length })}>
          <ul className="frm-lista">{errores.slice(0, 30).map((p, i) => <li key={i}>{textoProblema(p)}</li>)}</ul>
        </Aviso>)}
      {editable && avisos.length > 0 && (
        <Aviso tono="info" titulo={t('frm.avisos', { n: avisos.length })}>
          <ul className="frm-lista">{avisos.slice(0, 30).map((p, i) => <li key={i}>{textoProblema(p)}</li>)}</ul>
        </Aviso>)}
      {editable && vista === 'diseno' && (
        <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={t('frm.idiomas_version')} valor={idiomas}
          onChange={v => { setIdiomas(Array.from(new Set(['es', ...v]))); setSucio(true) }}
          opciones={IDIOMAS_FRM.map(i => ({ valor: i, titulo: i.toUpperCase(), disabled: i === 'es' }))} />)}

      {vista === 'previa' && (
        <VistaPrevia definicion={{ secciones }} idiomas={idiomas} idiomaInicial={idioma} catalogo={catalogo}
          versionId={versionId} sinGuardar={sucio} />)}

      {vista === 'diseno' && (
        <div className="frm-constructor">
          <Card>
            <div className="frm-arbol">
              {secciones.length === 0 && <EmptyState compacto title={t('frm.sin_secciones')} />}
              {secciones.map((s, i) => (
                <div key={`${s.clave}-${i}`} className="frm-arbol">
                  <div className="frm-fila">
                    <Pulsable className={`frm-nodo${sel?.s === i && sel.p === undefined ? ' frm-nodo--activo' : ''}`} onClick={() => setSel({ s: i })}>
                      <strong className="frm-nodo__texto">{textoEn(s.titulos, idioma) || s.clave}</strong>
                      <span className="frm-nodo__tipo">{s.preguntas.length}</span>
                    </Pulsable>
                    {editable && (
                      <AccionesDeFila>
                        <IconButton variante="caja" ariaLabel={t('frm.subir')} disabled={i === 0} onClick={() => moverSeccion(i, -1)}><ArrowUp /></IconButton>
                        <IconButton variante="caja" ariaLabel={t('frm.bajar')} disabled={i === secciones.length - 1} onClick={() => moverSeccion(i, 1)}><ArrowDown /></IconButton>
                        <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.quitar_seccion')} onClick={() => quitar(i)}><Trash2 /></IconButton>
                      </AccionesDeFila>)}
                  </div>
                  {s.preguntas.map((p, j) => (
                    <div key={`${p.clave}-${j}`} className="frm-fila">
                      <Pulsable className={`frm-nodo frm-nodo--pregunta${sel?.s === i && sel.p === j ? ' frm-nodo--activo' : ''}`}
                        onClick={() => setSel({ s: i, p: j })}>
                        <span className="frm-nodo__texto">{textoEn(p.textos, idioma) || p.clave}</span>
                        {p.critica && <StatusBadge kind="danger" caps={false}>{t('frm.critica')}</StatusBadge>}
                        <span className="frm-nodo__tipo">{t(`frm.tipo_${p.tipo}`)}</span>
                      </Pulsable>
                      {editable && (
                        <AccionesDeFila>
                          <IconButton variante="caja" ariaLabel={t('frm.subir')} disabled={j === 0} onClick={() => moverPregunta(i, j, -1)}><ArrowUp /></IconButton>
                          <IconButton variante="caja" ariaLabel={t('frm.bajar')} disabled={j === s.preguntas.length - 1} onClick={() => moverPregunta(i, j, 1)}><ArrowDown /></IconButton>
                          <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.quitar_pregunta')} onClick={() => quitar(i, j)}><Trash2 /></IconButton>
                        </AccionesDeFila>)}
                    </div>
                  ))}
                  {editable && (
                    <div><Button variant="link" icon={<Plus />} onClick={() => anadirPregunta(i)}>{t('frm.anadir_pregunta')}</Button></div>)}
                </div>
              ))}
              {editable && (
                <div className="frm-fila">
                  <Button variant="secondary" icon={<Plus />} onClick={anadirSeccion}>{t('frm.anadir_seccion')}</Button>
                  <Button variant="secondary" icon={<Library />} disabled={!seccionSel} onClick={() => setDesdeBanco(true)}>
                    {t('frm.desde_banco')}</Button>
                  {iaActivada && (
                    <Button variant="secondary" icon={<Sparkles />} onClick={() => setConIa(true)}>{t('aud.ia_preguntas')}</Button>)}
                </div>)}
            </div>
          </Card>
          <Card>
            {!seccionSel && <EmptyState compacto title={t('frm.elige_algo')} />}
            {seccionSel && !preguntaSel && sel && (
              <EditorDeSeccion seccion={seccionSel} idioma={idioma} disabled={!editable} clavesUsadas={clavesSecciones}
                campos={preguntas.filter(p => p.tipo !== 'instruccion')}
                onChange={s => cambiar(secciones.map((x, i) => (i === sel.s ? s : x)))} />)}
            {preguntaSel && sel && sel.p !== undefined && (
              <EditorDePregunta pregunta={preguntaSel} idioma={idioma} catalogo={catalogo} disabled={!editable}
                clavesUsadas={clavesPreguntas} campos={preguntas.filter(p => p.clave !== preguntaSel.clave && p.tipo !== 'instruccion')}
                onChange={q => setPregunta(sel.s, sel.p as number, q)} />)}
          </Card>
        </div>)}
      {traducir && <ModalTraducir datos={data} onClose={() => setTraducir(false)} onHecho={listo} />}
      {desdeBanco && sel && (
        <ModalDesdeBanco idioma={idioma} usadas={clavesPreguntas} onClose={() => setDesdeBanco(false)}
          onElegir={nuevas => { cambiar(secciones.map((x, i) => (i === sel.s ? { ...x, preguntas: [...x.preguntas, ...nuevas] } : x))); setDesdeBanco(false) }} />)}
      {conIa && (
        <PreguntasConIa onClose={() => setConIa(false)} onAnadir={propuestas => {
          const usadas = new Set(clavesPreguntas)
          const nuevas = propuestas.map(p => {
            const clave = usadas.has(p.clave) ? claveNueva(p.clave, usadas) : p.clave
            usadas.add(clave)
            return { ...p, clave }
          })
          if (secciones.length === 0) {
            cambiar([{ clave: 'ia', titulos: {}, peso: 1, preguntas: nuevas }])
            setSel({ s: 0 })
          } else {
            const destino = sel?.s ?? 0
            cambiar(secciones.map((x, i) => (i === destino ? { ...x, preguntas: [...x.preguntas, ...nuevas] } : x)))
          }
        }} />)}
    </div>
  )
}

function ModalTraducir({ datos, onClose, onHecho }: {
  datos: VersionConContenido; onClose: () => void; onHecho: (v: VersionConContenido) => void
}) {
  const t = useAppT()
  const toast = useToast()
  const destinos = datos.version.idiomas.filter(i => i !== 'es')
  const [idiomas, setIdiomas] = useState<string[]>(destinos)
  const [servicio, setServicio] = useState(false)
  const [sobrescribir, setSobrescribir] = useState(false)
  const [informe, setInforme] = useState<InformeTraduccion | null>(null)
  const traducir = useMutation({
    mutationFn: () => frmApi.traducir(datos.version.id, { idiomas, usar_servicio: servicio, sobrescribir }),
    onSuccess: async r => { setInforme(r); onHecho(await frmApi.version(datos.version.id)) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.traducir')} subtitle={t('frm.traducir_ayuda')} onClose={onClose} size="md">
      <div className="u-stack-12">
        <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={t('frm.idiomas_destino')} valor={idiomas} onChange={setIdiomas}
          opciones={destinos.map(i => ({ valor: i, titulo: i.toUpperCase() }))} />
        <Switch label={t('frm.usar_servicio')} ayuda={t('frm.usar_servicio_ayuda')} checked={servicio} onChange={setServicio} />
        <Checkbox label={t('frm.sobrescribir')} ayuda={t('frm.sobrescribir_ayuda')} checked={sobrescribir} onChange={setSobrescribir} />
        {informe && (
          <Aviso tono={Object.values(informe.idiomas).some(c => c.pendientes > 0) ? 'aviso' : 'exito'} titulo={t('frm.traduccion_hecha')}>
            <ul className="frm-lista">
              {Object.entries(informe.idiomas).map(([i, c]) => (
                <li key={i}>{t('frm.traduccion_linea', { idioma: i.toUpperCase(), catalogo: c.catalogo, servicio: c.servicio, pendientes: c.pendientes })}</li>))}
            </ul>
            {informe.servicio && <span className="frm-apagado">{t('frm.servicio_estado', { motivo: informe.servicio })}</span>}
          </Aviso>)}
        <PieDeModal>
          <Button icon={<Languages />} disabled={idiomas.length === 0} loading={traducir.isPending} onClick={() => traducir.mutate()}>
            {t('frm.traducir')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function ModalDesdeBanco({ idioma, usadas, onClose, onElegir }: {
  idioma: string; usadas: string[]; onClose: () => void; onElegir: (p: PreguntaDef[]) => void
}) {
  const t = useAppT()
  const { data: bancos = [] } = useQuery({ queryKey: CLAVES_FRM.bancos, queryFn: frmApi.bancos })
  const [bancoId, setBancoId] = useState('')
  const { data: banco } = useQuery({ queryKey: CLAVES_FRM.banco(bancoId), queryFn: () => frmApi.banco(bancoId), enabled: !!bancoId })
  const [elegidas, setElegidas] = useState<string[]>([])
  const aceptar = () => {
    const ya = new Set(usadas)
    const nuevas = (banco?.preguntas ?? []).filter(p => elegidas.includes(p.clave)).map(p => {
      const clave = ya.has(p.clave) ? claveNueva(p.clave, ya) : p.clave
      ya.add(clave)
      return { ...p, clave }
    })
    onElegir(nuevas)
  }
  return (
    <Modal open title={t('frm.desde_banco')} subtitle={t('frm.desde_banco_ayuda')} onClose={onClose} size="md">
      <div className="u-stack-12">
        <SelectRico label={t('frm.banco')} valor={bancoId} onChange={v => { setBancoId(v); setElegidas([]) }}
          opciones={bancos.filter(b => b.activo).map(b => ({ valor: b.id, etiqueta: textoEn(b.nombres, idioma) || b.clave,
            descripcion: t('frm.n_preguntas', { n: b.n_preguntas ?? 0 }) }))} />
        {banco && (
          <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('frm.preguntas_del_banco')} valor={elegidas} onChange={setElegidas}
            opciones={(banco.preguntas ?? []).map(p => ({ valor: p.clave, titulo: textoEn(p.textos, idioma) || p.clave,
              ayuda: t(`frm.tipo_${p.tipo}`) }))} />)}
        <PieDeModal>
          <Button disabled={elegidas.length === 0} onClick={aceptar}>{t('frm.anadir_n', { n: elegidas.length })}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
