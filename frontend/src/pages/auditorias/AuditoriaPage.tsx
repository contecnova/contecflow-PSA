/**
 * Ficha de una auditoría (`/auditorias/:id`; docs/AUDITORIAS.md §11): cabecera, ejecutor (responder con la
 * evaluación común, evidencias, firmas), revisión (hallazgos propuestos → hallazgos), hallazgos y acciones,
 * cierre con conclusión, anulación e informe PDF (exportador único con la marca de la empresa).
 *
 * Lo que se puede hacer lo dice el servidor (`permisos` de la ficha, con la SoD del tipo: quien la ejecuta no la
 * revisa ni la cierra si el tipo exige independencia, D14); el servidor lo vuelve a comprobar en cada paso.
 * Las de Certificaciones se ven aquí y se gestionan en Certificaciones hasta F6 (D2).
 * F4 (docs/AUDITORIAS.md §13): «Trabajar sin conexión» abre el ejecutor móvil (`/auditorias/:id/movil`) y, si hay
 * copias de trabajo sin conexión pendientes de resolver de esta auditoría, se avisa.
 * En campo (PENDIENTE 37; docs/AUDITORIAS.md §17): leer el QR del ámbito con la cámara (o venir de la pantalla del QR
 * con `?qr=`) antes de empezar o enviar, y la auditoría in situ desde una autoevaluación de proveedor o cliente.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  Ban, CheckCheck, ClipboardCheck, CloudOff, FileDown, MapPinned, PenLine, Play, Plus, QrCode, Send, ShieldCheck,
} from 'lucide-react'
import {
  Aviso, Button, Card, Cargando, Checkbox, DateInput, EmptyState, EnlaceBoton, Input, Modal, Page, PieDeModal, Select, Textarea,
} from '../../components/ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi, urlDeInforme } from '../../services/api/auditorias'
import type { FichaAud } from '../../services/api/auditorias'
import { CLAVES_AUD_SC, audScApi } from '../../services/api/auditoriasSinConexion'
import Ejecutor from '../../components/auditorias/Ejecutor'
import Firma from '../../components/auditorias/Firma'
import HallazgosYAcciones from '../../components/auditorias/HallazgosYAcciones'
import { RevisionConIa } from '../../components/auditorias/PropuestasIa'
import { ClasificacionAud, EstadoAud, OrigenAud, SemaforoAud, textoEn, useCatalogoAud } from '../../components/auditorias/comun'
import LectorQr, { comprobarQr } from '../../components/auditorias/LectorQr'
import type { LecturaQr } from '../../components/auditorias/LectorQr'

export default function AuditoriaPage(): JSX.Element {
  const t = useAppT()
  const { id = '' } = useParams()
  const { data: a, isLoading, error } = useQuery({ queryKey: CLAVES_AUD.ficha(id), queryFn: () => audApi.ficha(id), enabled: !!id })
  return (
    <Page icon={<ClipboardCheck size={18} />} title={a ? `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` : t('aud.titulo')}
      subtitle={a ? <Cabecera a={a} /> : undefined} actions={a ? <Acciones a={a} /> : undefined}>
      {isLoading && <Cargando />}
      {error && <EmptyState icon={<ClipboardCheck />} title={extractErr(error)} />}
      {a && <Cuerpo a={a} />}
    </Page>
  )
}

function Cabecera({ a }: { a: FichaAud }) {
  const { lang } = useAppLang()
  return (
    <span className="frm-fila">
      <span>{textoEn(a.tipo_nombres, lang) || a.tipo}</span>
      <EstadoAud valor={a.estado} />
      <SemaforoAud valor={a.semaforo} nota={a.nota} />
      {a.origen !== 'auditorias' && <OrigenAud valor={a.origen} />}
    </span>
  )
}

function Acciones({ a }: { a: FichaAud }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { pedirTexto } = useConfirm()
  const [modal, setModal] = useState<'revisar' | 'cerrar' | 'firma' | 'qr' | 'in_situ' | null>(null)
  const p = a.permisos
  // PENDIENTE 37: lo leído del QR del ámbito va con empezar o enviar; el servidor lo vuelve a comprobar.
  const [qr, setQr] = useState<LecturaQr | null>(null)
  const [params, setParams] = useSearchParams()
  const leido = params.get('qr')
  const huella = a.ambito_qr_huella
  const tomarQr = async (texto: string) => {
    const r = await comprobarQr(texto, huella)
    setQr(r)
    setModal(null)
    if (r.coincide) toast.success(t('aud.qr_coincide')); else toast.warning(t('aud.qr_no_coincide'), 8000)
  }
  useEffect(() => {
    // Desde la pantalla del QR (`/auditorias/qr/<código>`): lo leído con la cámara del sistema llega en `?qr=`.
    if (!leido) return
    void tomarQr(leido)
    params.delete('qr')
    setParams(params, { replace: true })
  }, [leido]) // eslint-disable-line react-hooks/exhaustive-deps
  const conQr = (d: Record<string, unknown>) => (qr ? { ...d, ambito_qr: { codigo: qr.codigo, leido_en: qr.leido_en } } : d)
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.guardado')) }
  const paso = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(), onSuccess: hecho, onError: e => toast.error(extractErr(e)) })
  const conUbicacion = (f: (d: Record<string, unknown>) => Promise<unknown>) => {
    // D8: solo si el tipo la exige y la empresa la permite; si no, ni se pide.
    if (!a.ubicacion_permitida || !navigator.geolocation) { paso.mutate(() => f(conQr({ idioma: a.idioma }))); return }
    navigator.geolocation.getCurrentPosition(
      pos => paso.mutate(() => f(conQr({ idioma: a.idioma, ubicacion: { lat: pos.coords.latitude, lon: pos.coords.longitude,
        precision: pos.coords.accuracy } }))),
      () => paso.mutate(() => f(conQr({ idioma: a.idioma }))))
  }
  const anular = async () => {
    const motivo = await pedirTexto({ title: t('aud.anular'), message: t('aud.anular_ayuda'), label: t('aud.motivo'),
      multiline: true, required: true, danger: true })
    if (motivo) paso.mutate(() => audApi.anular(a.id, motivo))
  }
  const firmar = useMutation({
    mutationFn: (png: Blob) => audApi.firmar(a.id, png, p.firmar_auditado ? 'auditado' : 'auditor'),
    onSuccess: () => { setModal(null); hecho() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="frm-fila">
      {p.empezar && <Button icon={<Play />} loading={paso.isPending} onClick={() => conUbicacion(d => audApi.empezar(a.id, d))}>
        {t('aud.empezar')}</Button>}
      {(p.empezar || p.responder) && (
        <EnlaceBoton to={`/auditorias/${a.id}/movil`} variant="secondary" icon={<CloudOff />}>{t('aud.sc_trabajar_sin_conexion')}</EnlaceBoton>)}
      {huella && (p.empezar || p.responder) && (
        <Button variant="secondary" icon={<QrCode />} onClick={() => setModal('qr')}>
          {qr ? t(qr.coincide ? 'aud.qr_comprobado' : 'aud.qr_otra_vez') : t('aud.qr_leer')}</Button>)}
      {p.in_situ && <Button variant="secondary" icon={<MapPinned />} onClick={() => setModal('in_situ')}>{t('aud.in_situ')}</Button>}
      {p.responder && !a.firma_auditor && (
        <Button variant="secondary" icon={<PenLine />} onClick={() => setModal('firma')}>{t('aud.firma_auditor')}</Button>)}
      {p.responder && <Button icon={<Send />} loading={paso.isPending} onClick={() => conUbicacion(d => audApi.enviar(a.id, d))}>
        {t('aud.enviar')}</Button>}
      {p.firmar_auditado && (
        <Button variant="secondary" icon={<PenLine />} onClick={() => setModal('firma')}>{t('aud.firma_auditado')}</Button>)}
      {p.revisar && <Button icon={<ShieldCheck />} onClick={() => setModal('revisar')}>{t('aud.revisar')}</Button>}
      {p.cerrar && <Button icon={<CheckCheck />} onClick={() => setModal('cerrar')}>{t('aud.cerrar')}</Button>}
      {a.origen === 'auditorias' && (
        <EnlaceBoton href={urlDeInforme(a.id, lang)} externo variant="secondary" icon={<FileDown />}>{t('aud.informe_pdf')}</EnlaceBoton>)}
      {p.anular && <Button variant="danger" icon={<Ban />} onClick={anular}>{t('aud.anular')}</Button>}
      {modal === 'revisar' && <Revisar a={a} onClose={() => setModal(null)} />}
      {modal === 'cerrar' && <Cerrar a={a} onClose={() => setModal(null)} />}
      {modal === 'qr' && <LectorQr onClose={() => setModal(null)} onLeido={texto => { void tomarQr(texto) }} />}
      {modal === 'in_situ' && <InSitu a={a} onClose={() => setModal(null)} />}
      {modal === 'firma' && (
        <Firma titulo={p.firmar_auditado ? t('aud.firma_auditado') : t('aud.firma_auditor')} enviando={firmar.isPending}
          onClose={() => setModal(null)} onFirmar={png => firmar.mutate(png)} />)}
    </div>
  )
}

function Cuerpo({ a }: { a: FichaAud }) {
  const t = useAppT()
  const [nuevoHallazgo, setNuevoHallazgo] = useState(false)
  if (a.origen !== 'auditorias') {
    return (
      <div className="u-stack-16">
        <Aviso tono="info" accion={<EnlaceBoton to="/certificaciones?tab=auditorias" variant="secondary">{t('aud.ir_a_certificaciones')}</EnlaceBoton>}>
          {t('aud.de_certificacion')}</Aviso>
        <HallazgosYAcciones hallazgos={a.hallazgos} />
      </div>)
  }
  const editable = !!a.permisos.responder
  const trasEnvio = !!a.permisos.cambiar_tras_envio
  return (
    <div className="aud-ficha">
      <div className="u-stack-16">
        <CopiasPendientes auditoriaId={a.id} />
        {/* F5 (docs/AUDITORIAS.md §14): la responde alguien de fuera; nadie de dentro la toma. */}
        {a.ejecutor_externo && (
          <Aviso tono="info" titulo={t(`aud.ext_ejecutor_${a.ejecutor_externo}`)}
            accion={<EnlaceBoton to="/auditorias?tab=externos" variant="secondary">{t('aud.ext_pestana')}</EnlaceBoton>}>
            {t('aud.ext_la_hace_fuera')}</Aviso>)}
        {a.estado === 'planificada' || a.estado === 'asignada'
          ? <Aviso tono="info">{t('aud.aun_no_empezada')}</Aviso> : null}
        {a.estado !== 'planificada' && a.estado !== 'asignada' && <Ejecutor ficha={a} editable={editable} trasEnvio={trasEnvio} />}
      </div>
      <div className="u-stack-16">
        <Card>
          <dl className="aud-datos">
            <dt>{t('aud.ambito')}</dt><dd>{a.ambito || '—'}</dd>
            <dt>{t('aud.auditor')}</dt><dd>{a.auditor || '—'}</dd>
            <dt>{t('aud.auditado')}</dt><dd>{a.auditado || '—'}</dd>
            <dt>{t('aud.responsable')}</dt><dd>{a.responsable || '—'}</dd>
            <dt>{t('aud.fecha_prevista')}</dt><dd>{fmtDate(a.fecha_prevista)}</dd>
            <dt>{t('aud.fechas')}</dt><dd>{fmtDate(a.fecha_inicio)} – {fmtDate(a.fecha_fin)}</dd>
            <dt>{t('aud.formulario')}</dt>
            <dd>{a.plantilla ? `${a.plantilla.clave} · v${a.version?.numero ?? '—'}` : '—'}</dd>
            <dt>{t('aud.firmas')}</dt>
            <dd>{t(a.firma_auditor ? 'aud.firma_auditor_si' : 'aud.firma_auditor_no')} · {t(a.firma_auditado ? 'aud.firma_auditado_si' : 'aud.firma_auditado_no')}</dd>
            {a.conclusion && (<><dt>{t('aud.conclusion')}</dt><dd>{t(`aud.conclusion_${a.conclusion}`)}</dd></>)}
            {a.tipo_def?.exige_independencia && (<><dt>{t('aud.independencia')}</dt><dd>{t('aud.independencia_exigida')}</dd></>)}
            {a.ambito_qr_en && (
              <><dt>{t('aud.qr_del_ambito')}</dt>
                <dd>{t(a.ambito_qr_coincide ? 'aud.qr_leido_coincide' : 'aud.qr_leido_no_coincide', { fecha: fmtDate(a.ambito_qr_en) })}</dd></>)}
            {a.origen_auditoria && (
              <><dt>{t('aud.in_situ_de')}</dt>
                <dd><Link to={`/auditorias/${a.origen_auditoria.id}`}>{a.origen_auditoria.codigo}{a.origen_auditoria.titulo ? ` · ${a.origen_auditoria.titulo}` : ''}</Link></dd></>)}
            {(a.auditorias_in_situ ?? []).length > 0 && (
              <><dt>{t('aud.in_situ')}</dt>
                <dd>{(a.auditorias_in_situ ?? []).map(x => (
                  <span key={x.id} className="frm-fila"><Link to={`/auditorias/${x.id}`}>{x.codigo}</Link> <EstadoAud valor={x.estado} /></span>))}</dd></>)}
          </dl>
        </Card>
        <Card>
          <div className="u-stack-12">
            <div className="u-row-between">
              <strong>{t('aud.hallazgos_y_acciones')}</strong>
              {a.permisos.hallazgos && (
                <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setNuevoHallazgo(true)}>{t('aud.hallazgo_nuevo')}</Button>)}
            </div>
            <HallazgosYAcciones hallazgos={a.hallazgos} />
          </div>
        </Card>
      </div>
      {nuevoHallazgo && <NuevoHallazgo a={a} onClose={() => setNuevoHallazgo(false)} />}
    </div>
  )
}

/** F4: aviso de copias de trabajo sin conexión de esta auditoría pendientes de resolver (se resuelven en la pestaña). */
function CopiasPendientes({ auditoriaId }: { auditoriaId: string }) {
  const t = useAppT()
  const f = { auditoria_id: auditoriaId, estado: 'pendiente' }
  const { data = [] } = useQuery({ queryKey: CLAVES_AUD_SC.copias(f), queryFn: () => audScApi.copias(f) })
  if (data.length === 0) return null
  return (
    <Aviso tono="aviso" titulo={t('aud.sc_copias_de_esta', { n: data.length })}
      accion={<EnlaceBoton to="/auditorias?tab=sin_conexion" variant="secondary">{t('aud.sc_ver_pendientes')}</EnlaceBoton>}>
      {t('aud.sc_conflicto_ayuda')}</Aviso>)
}

/** Revisión: los hallazgos propuestos (respuestas que fallan) pasan a hallazgos; quien revisa acepta o cambia. */
function Revisar({ a, onClose }: { a: FichaAud; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const propuestos = a.evaluacion?.hallazgos_propuestos ?? []
  const permitidas = a.tipo_def?.clasificaciones?.length ? a.tipo_def.clasificaciones : catalogo?.clasificaciones ?? []
  const [decisiones, setDecisiones] = useState<Record<string, { aceptar: boolean; clasificacion: string }>>(
    () => Object.fromEntries(propuestos.map(h => [h.pregunta, { aceptar: true, clasificacion: h.clasificacion }])))
  const revisar = useMutation({
    mutationFn: () => audApi.revisar(a.id, Object.entries(decisiones).map(([pregunta, d]) => ({ pregunta, ...d }))),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.revisada')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.revisar')} subtitle={a.codigo} onClose={onClose} size="lg">
      <div className="u-stack-12">
        <p className="frm-apagado">{t('aud.revisar_ayuda')}</p>
        <RevisionConIa auditoriaId={a.id} />
        {propuestos.length === 0 && <EmptyState compacto icon={<ClipboardCheck />} title={t('aud.sin_propuestos')} />}
        {propuestos.map(h => (
          <div key={h.pregunta} className="ui-rejilla-campos">
            <Checkbox label={`${h.pregunta}${h.critica ? ` · ${t('frm.critica')}` : ''}`} checked={decisiones[h.pregunta]?.aceptar !== false}
              onChange={m => setDecisiones(x => ({ ...x, [h.pregunta]: { ...x[h.pregunta], aceptar: m } }))} />
            <Select label={t('aud.clasificacion')} value={decisiones[h.pregunta]?.clasificacion ?? h.clasificacion} placeholder={false}
              onChange={e => setDecisiones(x => ({ ...x, [h.pregunta]: { ...x[h.pregunta], clasificacion: e.target.value } }))}
              options={permitidas.map(c => ({ value: c, label: t(`frm.clasif_${c}`) }))} />
          </div>))}
        <PieDeModal>
          <Button loading={revisar.isPending} onClick={() => revisar.mutate()}>{t('aud.revisar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function Cerrar({ a, onClose }: { a: FichaAud; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const [conclusion, setConclusion] = useState('')
  const [resultado, setResultado] = useState('')
  const ncMayor = a.hallazgos.some(h => h.tipo === 'nc_mayor' && h.estado !== 'cerrado')
  const cerrar = useMutation({
    mutationFn: () => audApi.cerrar(a.id, conclusion, resultado || undefined),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.cerrada')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.cerrar')} subtitle={a.codigo} onClose={onClose} size="md" cambiosSinGuardar={!!resultado}>
      <div className="u-stack-12">
        {ncMayor && <Aviso tono="aviso">{t('aud.nc_mayor_abierta')}</Aviso>}
        {a.tipo_def?.exige_firma_auditado && !a.firma_auditado && <Aviso tono="aviso">{t('aud.falta_firma_auditado')}</Aviso>}
        <Select label={t('aud.conclusion')} value={conclusion} required placeholder={t('aud.elige_conclusion')}
          onChange={e => setConclusion(e.target.value)}
          options={(catalogo?.conclusiones ?? []).map(c => ({ value: c, label: t(`aud.conclusion_${c}`) }))} />
        <Textarea label={t('aud.resultado')} rows={4} value={resultado} onChange={e => setResultado(e.target.value)} />
        <PieDeModal>
          <Button disabled={!conclusion || (conclusion === 'favorable' && ncMayor)} loading={cerrar.isPending}
            onClick={() => cerrar.mutate()}>{t('aud.cerrar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function NuevoHallazgo({ a, onClose }: { a: FichaAud; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: catalogo } = useCatalogoAud()
  const permitidas = a.tipo_def?.clasificaciones?.length ? a.tipo_def.clasificaciones : catalogo?.clasificaciones ?? []
  const [d, setD] = useState({ tipo: '', titulo: '', descripcion: '', fecha_limite: '' })
  const set = (k: keyof typeof d, v: string) => setD(x => ({ ...x, [k]: v }))
  const crear = useMutation({
    mutationFn: () => audApi.crearHallazgo(a.id, Object.fromEntries(Object.entries(d).filter(([, v]) => v !== ''))),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.hallazgo_nuevo')} subtitle={a.codigo} onClose={onClose} size="md" cambiosSinGuardar={!!d.titulo}>
      <div className="u-stack-12">
        <Select label={t('aud.clasificacion')} value={d.tipo} required placeholder={t('aud.elige_clasificacion')}
          onChange={e => set('tipo', e.target.value)} options={permitidas.map(c => ({ value: c, label: t(`frm.clasif_${c}`) }))} />
        {d.tipo && <ClasificacionAud valor={d.tipo} />}
        <Input label={t('aud.titulo_col')} value={d.titulo} required maxLength={300} onChange={e => set('titulo', e.target.value)} />
        <Textarea label={t('aud.descripcion')} rows={3} value={d.descripcion} onChange={e => set('descripcion', e.target.value)} />
        <DateInput label={t('aud.fecha_limite')} value={d.fecha_limite} onChange={e => set('fecha_limite', e.target.value)} />
        <PieDeModal>
          <Button disabled={!d.tipo || !d.titulo.trim()} loading={crear.isPending} onClick={() => crear.mutate()}>{t('aud.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** PENDIENTE 37: auditoría in situ desde una autoevaluación (mismo formulario, ámbito y responsable; por dentro). */
function InSitu({ a, onClose }: { a: FichaAud; onClose: () => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const navegar = useNavigate()
  const { data: catalogo } = useCatalogoAud()
  const familia = a.ejecutor_externo === 'cliente' ? 'cliente' : 'proveedor'
  const tipos = (catalogo?.tipos ?? []).filter(x => x.activo && x.familia === familia)
  const [d, setD] = useState({ tipo: '', fecha_prevista: '', titulo: '' })
  const crear = useMutation({
    mutationFn: () => audApi.inSitu(a.id, Object.fromEntries(Object.entries(d).filter(([, v]) => v !== ''))),
    onSuccess: nueva => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.in_situ_creada', { codigo: nueva.codigo })); onClose(); navegar(`/auditorias/${nueva.id}`) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.in_situ')} subtitle={a.codigo} onClose={onClose} size="md">
      <div className="u-stack-12">
        <p className="frm-apagado">{t('aud.in_situ_ayuda')}</p>
        <Select label={t('aud.tipo')} value={d.tipo} placeholder={t('aud.in_situ_tipo_por_defecto')}
          onChange={e => setD(x => ({ ...x, tipo: e.target.value }))}
          options={tipos.map(x => ({ value: x.clave, label: textoEn(x.nombres, lang) || x.clave }))} />
        <DateInput label={t('aud.fecha_prevista')} value={d.fecha_prevista} title={t('aud.in_situ_fecha_ayuda')}
          onChange={e => setD(x => ({ ...x, fecha_prevista: e.target.value }))} />
        <Input label={t('aud.titulo_col')} value={d.titulo} maxLength={300} onChange={e => setD(x => ({ ...x, titulo: e.target.value }))} />
        <PieDeModal>
          <Button icon={<MapPinned />} loading={crear.isPending} onClick={() => crear.mutate()}>{t('aud.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
