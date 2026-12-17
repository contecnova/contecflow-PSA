/**
 * Hallazgos y acciones de cualquier auditoría (docs/AUDITORIAS.md §11.4; BPM `audit_nonconformity_capa`).
 *
 * - Hallazgo: clasificación, estado, plazo; corregido → cerrado (SoD: no quien corrigió ni hizo sus acciones).
 * - Destino (D12): acción (por defecto), riesgo (registro de riesgos del proyecto) o mejora (lección aprendida).
 * - Acción: clase (contención, correctiva, preventiva, mejora) y método de causa (simple, 5 porqués, Ishikawa, 8D)
 *   con su análisis; nace como TAREA (enlace a la tarea); hecha → verificación de eficacia a partir de la fecha
 *   (SoD: no quien la hizo). Las de Certificaciones van por su fachada (el servidor lo decide).
 */
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCheck, ClipboardList, Plus, Route, ShieldCheck, Wrench } from 'lucide-react'
import {
  Button, Card, EmptyState, Modal, PieDeModal, Pulsable, Segmentado, Select, SelectRico, Textarea,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { useListaDeProyectos } from '../../hooks/useListas'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { AccionAud, HallazgoAud } from '../../services/api/auditorias'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import FichaDeAccion, { FormularioDeAccion } from './FichaDeAccion'
import type { AccionDeFicha } from './FichaDeAccion'
import FichaDeHallazgo from './FichaDeHallazgo'
import { ClasificacionAud, EstadoAud, OrigenAud, rutaDeAuditoria, useCatalogoAud } from './comun'

interface Props {
  hallazgos: HallazgoAud[]
  /** Mostrar la auditoría de cada hallazgo (en la lista general). */
  conAuditoria?: boolean
}

export default function HallazgosYAcciones({ hallazgos, conAuditoria }: Props) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { user, puede } = useAuth()
  const { pedirTexto } = useConfirm()
  const gestiona = puede('auditorias.gestionar')
  const ejecuta = puede('auditorias.ejecutar')
  const [accionDe, setAccionDe] = useState<HallazgoAud | null>(null)
  const [destinoDe, setDestinoDe] = useState<HallazgoAud | null>(null)
  const [abierto, setAbierto] = useState<HallazgoAud | null>(null)
  const [accionAbierta, setAccionAbierta] = useState<{ hallazgo: HallazgoAud; accion: AccionDeFicha } | null>(null)
  const { data: catalogo } = useCatalogoAud()
  const hecho = () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.guardado')) }
  const paso = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(), onSuccess: hecho, onError: e => toast.error(extractErr(e)) })
  const verificar = async (a: AccionAud, eficaz: boolean) => {
    const texto = await pedirTexto({ title: t(eficaz ? 'aud.verificar_eficaz' : 'aud.verificar_no_eficaz'),
      message: t('aud.verificar_ayuda'), label: t('aud.verificacion'), multiline: true })
    if (texto !== null && texto !== undefined) paso.mutate(() => audApi.verificar(a.id, eficaz, texto))
  }
  const cerrar = async (h: HallazgoAud) => {
    const texto = await pedirTexto({ title: t('aud.cerrar_hallazgo'), message: t('aud.cerrar_hallazgo_ayuda'),
      label: t('aud.comentario'), multiline: true })
    if (texto !== null && texto !== undefined) paso.mutate(() => audApi.cerrarHallazgo(h.id, texto || undefined))
  }
  if (hallazgos.length === 0) return <EmptyState compacto icon={<ClipboardList />} title={t('aud.sin_hallazgos')} />
  return (
    <div className="u-stack-12">
      {hallazgos.map(h => (
        <Card key={h.id}>
          <div className="u-stack-8">
            <div className="frm-fila">
              <Pulsable className="ficha-enlace" onClick={() => setAbierto(h)}><strong>{h.codigo}</strong></Pulsable>
              <ClasificacionAud valor={h.tipo} />
              <EstadoAud valor={h.estado} />
              {h.origen !== 'auditorias' && <OrigenAud valor={h.origen} />}
              {conAuditoria && h.auditoria && <Link to={rutaDeAuditoria({ id: h.auditoria_id, origen: h.origen })}>{h.auditoria}</Link>}
              <span>{h.titulo}</span>
              {h.vencido && <EstadoAud valor="vencida" />}
            </div>
            {h.descripcion && <p className="frm-apagado">{h.descripcion}</p>}
            <div className="frm-fila">
              {h.fecha_limite && <span className="frm-apagado">{t('aud.plazo', { fecha: fmtDate(h.fecha_limite) })}</span>}
              {h.destino !== 'accion' && <span className="frm-apagado">{t(`aud.destino_${h.destino}`)}</span>}
              {h.corregido && <span className="frm-apagado">{t('aud.corregido_por', { quien: h.corregido })}</span>}
              {h.cerrado && <span className="frm-apagado">{t('aud.cerrado_por', { quien: h.cerrado })}</span>}
            </div>
            {h.estado !== 'cerrado' && (
              <div className="frm-fila">
                {gestiona && <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setAccionDe(h)}>{t('aud.accion_nueva')}</Button>}
                {gestiona && h.origen === 'auditorias' && (
                  <Button size="sm" variant="secondary" icon={<Route />} onClick={() => setDestinoDe(h)}>{t('aud.destino')}</Button>)}
                {ejecuta && h.estado !== 'corregido' && (
                  <Button size="sm" variant="secondary" icon={<Wrench />} onClick={() => paso.mutate(() => audApi.corregido(h.id))}>
                    {t('aud.marcar_corregido')}</Button>)}
                {gestiona && h.estado === 'corregido' && h.corregido_por !== user?.id && (
                  <Button size="sm" icon={<CheckCheck />} onClick={() => cerrar(h)}>{t('aud.cerrar_hallazgo')}</Button>)}
              </div>)}
            {(h.acciones ?? []).map(a => (
              <div key={a.id} className="frm-previa__pregunta">
                <div className="frm-fila">
                  <EstadoAud valor={a.estado} />
                  <span>{t(`aud.clase_${a.clase}`)} · {t(`aud.metodo_${a.metodo}`)}</span>
                  <Pulsable className="ficha-enlace" onClick={() => setAccionAbierta({ hallazgo: h, accion: a })}><strong>{a.plan}</strong></Pulsable>
                </div>
                <div className="frm-fila">
                  {a.responsable && <span className="frm-apagado">{t('aud.responsable_de', { quien: a.responsable })}</span>}
                  {a.fecha_limite && <span className="frm-apagado">{t('aud.plazo', { fecha: fmtDate(a.fecha_limite) })}</span>}
                  {a.vencida && <EstadoAud valor="vencida" />}
                  {a.tarea && <EnlaceAFicha tipo="tarea" id={a.tarea.id} nombre={a.tarea.code} />}
                  {a.verificar_el && a.estado === 'hecha' && (
                    <span className="frm-apagado">{t('aud.verificar_el', { fecha: fmtDate(a.verificar_el) })}</span>)}
                  {a.verificacion && <span className="frm-apagado">{a.verificacion}</span>}
                </div>
                {a.analisis_causa && <p className="frm-apagado">{t('aud.causa', { causa: a.analisis_causa })}</p>}
                <div className="frm-fila">
                  {ejecuta && (a.responsable_id === user?.id || gestiona) && ['abierta', 'en_curso', 'no_eficaz'].includes(a.estado) && (
                    <Button size="sm" variant="secondary" icon={<CheckCheck />} onClick={() => paso.mutate(() => audApi.hecha(a.id))}>
                      {t('aud.marcar_hecha')}</Button>)}
                  {gestiona && a.estado === 'hecha' && a.hecho_por !== user?.id && (<>
                    <Button size="sm" icon={<ShieldCheck />} onClick={() => verificar(a, true)}>{t('aud.verificar_eficaz')}</Button>
                    <Button size="sm" variant="secondary" onClick={() => verificar(a, false)}>{t('aud.verificar_no_eficaz')}</Button>
                  </>)}
                </div>
              </div>
            ))}
          </div>
        </Card>
      ))}
      {accionDe && (
        <Modal open title={t('aud.accion_nueva')} subtitle={`${accionDe.codigo} · ${accionDe.titulo}`} onClose={() => setAccionDe(null)} size="lg">
          <FormularioDeAccion hallazgo={accionDe} certificacion={accionDe.origen !== 'auditorias'} onHecho={() => setAccionDe(null)}
            onCancelar={() => setAccionDe(null)} />
        </Modal>)}
      {abierto && (
        <FichaDeHallazgo hallazgo={abierto} tipos={catalogo?.clasificaciones ?? []} conCritica={abierto.origen === 'auditorias'}
          editable={gestiona && (abierto.origen === 'auditorias' || puede('certificaciones.auditar'))} onClose={() => setAbierto(null)}
          onAbrirAccion={accion => { setAccionAbierta({ hallazgo: abierto, accion }); setAbierto(null) }} />)}
      {accionAbierta && (
        <FichaDeAccion {...accionAbierta} certificacion={accionAbierta.hallazgo.origen !== 'auditorias'} onClose={() => setAccionAbierta(null)}
          editable={accionAbierta.hallazgo.origen === 'auditorias'
            ? ejecuta && (gestiona || accionAbierta.accion.responsable_id === user?.id)
            : ejecuta && puede('certificaciones.auditar')} />)}
      {destinoDe && <Destino hallazgo={destinoDe} onClose={() => setDestinoDe(null)} />}
    </div>
  )
}

// ── Destino: acción, riesgo o mejora (D12) ───────────────────────────────────

function Destino({ hallazgo, onClose }: { hallazgo: HallazgoAud; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: proyectos = [] } = useListaDeProyectos()
  const [destino, setDestino] = useState(hallazgo.destino || 'accion')
  const [proyecto, setProyecto] = useState('')
  const [probabilidad, setProbabilidad] = useState('medium')
  const [impacto, setImpacto] = useState(hallazgo.tipo === 'nc_mayor' ? 'major' : 'moderate')
  const [recomendacion, setRecomendacion] = useState('')
  const guardar = useMutation({
    mutationFn: () => audApi.destino(hallazgo.id, destino === 'riesgo'
      ? { destino, project_id: proyecto, probability: probabilidad, impact: impacto }
      : destino === 'mejora' ? { destino, recomendacion: recomendacion || undefined } : { destino }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_AUD.todo }); toast.success(t('aud.guardado')); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('aud.destino')} subtitle={`${hallazgo.codigo} · ${hallazgo.titulo}`} onClose={onClose} size="md">
      <div className="u-stack-12">
        <Segmentado aria-label={t('aud.destino')} valor={destino} onChange={setDestino}
          opciones={['accion', 'riesgo', 'mejora'].map(d => ({ valor: d, etiqueta: t(`aud.destino_${d}`) }))} />
        <p className="frm-apagado">{t(`aud.destino_${destino}_ayuda`)}</p>
        {destino === 'riesgo' && (
          <div className="ui-rejilla-campos">
            <SelectRico label={t('aud.proyecto')} valor={proyecto} onChange={setProyecto}
              opciones={[{ valor: '', etiqueta: t('aud.elige_proyecto') }, ...proyectos.map(p => ({ valor: p.id, etiqueta: p.name }))]} />
            <Select label={t('aud.probabilidad')} value={probabilidad} placeholder={false} onChange={e => setProbabilidad(e.target.value)}
              options={['very_low', 'low', 'medium', 'high', 'very_high'].map(v => ({ value: v, label: t(`aud.prob_${v}`) }))} />
            <Select label={t('aud.impacto')} value={impacto} placeholder={false} onChange={e => setImpacto(e.target.value)}
              options={['negligible', 'minor', 'moderate', 'major', 'critical'].map(v => ({ value: v, label: t(`aud.imp_${v}`) }))} />
          </div>)}
        {destino === 'mejora' && (
          <Textarea label={t('aud.recomendacion')} rows={3} value={recomendacion} onChange={e => setRecomendacion(e.target.value)} />)}
        <PieDeModal>
          <Button disabled={destino === 'riesgo' && !proyecto} loading={guardar.isPending} onClick={() => guardar.mutate()}>
            {t('aud.guardar')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
