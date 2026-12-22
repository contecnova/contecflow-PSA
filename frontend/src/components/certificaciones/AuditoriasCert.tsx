/**
 * Auditorías, hallazgos y acciones correctivas (§3.5). Cada acción (CAPA) nace como tarea del
 * proyecto del programa. Segregación: quien corrigió un hallazgo no lo cierra y quien hizo una
 * acción no verifica su eficacia (el servidor responde 403 con su código).
 * PENDIENTE 39 (09-12-2026): cada auditoría abre su plan, agenda y muestras (`PlanDeAuditoriaCert`),
 * editables con `certificaciones.auditar` mientras no esté cerrada.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, CheckCheck, ClipboardList, Plus, Search, Wrench } from 'lucide-react'
import { Button, Card, DateInput, Input, Modal, PieDeModal, Pulsable, SelectRico, Tabla, Textarea, EmptyState } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Accion, Auditoria, Hallazgo } from '../../services/api/certificaciones'
import { Estado, useNombreDeMarco } from './comun'
import PlanDeAuditoriaCert from './PlanDeAuditoriaCert'
import type { PropsDePestana } from './comun'
import { ESTADOS_AUDITORIA, FichaDeAuditoriaCert, FormularioDeAuditoriaCert } from './AuditoriaDeCert'
import FichaDeAccion, { FormularioDeAccion } from '../auditorias/FichaDeAccion'
import type { AccionDeFicha } from '../auditorias/FichaDeAccion'
import FichaDeHallazgo from '../auditorias/FichaDeHallazgo'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'

const TIPOS_HALLAZGO = ['nc_mayor', 'nc_menor', 'observacion', 'oportunidad']

export default function AuditoriasCert({ programaId }: PropsDePestana) {
  const t = useAppT()
  const nombreMarco = useNombreDeMarco()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const { pedirTexto } = useConfirm()
  const auditar = puede('certificaciones.auditar')
  const gestionar = puede('certificaciones.gestionar')
  // Las rutas de edición son las de Auditorías: piden su capacidad y la de Certificaciones.
  const editaHallazgos = auditar && puede('auditorias.gestionar')
  const editaAcciones = auditar && puede('auditorias.ejecutar')
  const [abierta, abrir, cerrar] = useFichaEnUrl()
  const { data: auditorias = [], isLoading } = useQuery({ queryKey: CLAVES_CERT.auditorias(programaId),
    queryFn: () => certApi.auditorias(programaId || undefined) })
  const { data: hallazgos = [] } = useQuery({ queryKey: CLAVES_CERT.hallazgos(programaId),
    queryFn: () => certApi.hallazgos(programaId || undefined) })
  const [nueva, setNueva] = useState(false)
  const [hallazgoDe, setHallazgoDe] = useState<Auditoria | null>(null)
  const [planDe, setPlanDe] = useState<Auditoria | null>(null)
  const [accionDe, setAccionDe] = useState<Hallazgo | null>(null)
  const [hallazgo, setHallazgo] = useState<Hallazgo | null>(null)
  const [accionAbierta, setAccionAbierta] = useState<{ hallazgo: Hallazgo; accion: AccionDeFicha } | null>(null)
  const auditoria = auditorias.find(a => a.id === abierta)
  const ok = () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.guardado')) }
  const mal = (e: unknown) => toast.error(extractErr(e))
  const accion = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(), onSuccess: ok, onError: mal })
  const verificar = async (a: Accion, eficaz: boolean) => {
    const texto = await pedirTexto({ title: t('cert.verificar'), message: t('cert.verificar_ayuda'), label: t('cert.verificacion'),
      multiline: true })
    if (texto !== null && texto !== undefined) accion.mutate(() => certApi.verificar(a.id, eficaz, texto))
  }
  return (
    <div className="u-stack-16">
      {auditar && programaId && (
        <div className="cert-acciones"><Button icon={<Plus />} onClick={() => setNueva(true)}>{t('cert.auditoria_nueva')}</Button></div>)}
      <Tabla<Auditoria> etiqueta={t('cert.auditorias')} filas={auditorias} cargando={isLoading} ordenable onFila={a => abrir(a.id)}
        vacio={{ icono: <Search />, titulo: t('cert.sin_auditorias') }}
        columnas={[
          { key: 'codigo', label: t('cert.codigo'), cabeceraDeFila: true },
          { key: 'tipo', label: t('cert.tipo'), render: (_v, a) => t(`cert.auditoria_${a.tipo}`) },
          { key: 'marco', label: t('cert.marco'), render: (_v, a) => (a.marco ? nombreMarco(a.marco) : '—') },
          { key: 'fecha_inicio', label: t('cert.fechas'), render: (_v, a) => `${fmtDate(a.fecha_inicio)} – ${fmtDate(a.fecha_fin)}` },
          { key: 'entidad', label: t('cert.entidad'), render: (_v, a) => [a.entidad, a.auditor].filter(Boolean).join(' · ') || '—' },
          { key: 'estado', label: t('cert.estado'), render: (_v, a) => (editaHallazgos
            ? <SelectRico aria-label={t('cert.estado')} valor={a.estado}
                onChange={v => accion.mutate(() => certApi.editarAuditoria(a.id, { estado: v }))}
                opciones={ESTADOS_AUDITORIA.map(e => ({ valor: e, etiqueta: t(`cert.estado_${e}`) }))} />
            : <Estado valor={a.estado} />) },
          { key: 'hallazgos_abiertos', label: t('cert.hallazgos_abiertos'), alinear: 'derecha' },
          { key: 'acciones', label: t('cert.acciones'), sortable: false, render: (_v, a) => (
            <div className="cert-acciones">
              <Button size="sm" variant="secondary" icon={<CalendarClock />} onClick={() => setPlanDe(a)}>{t('cert.plan_agenda_muestras')}</Button>
              {auditar && <Button size="sm" variant="secondary" icon={<Plus />} onClick={() => setHallazgoDe(a)}>{t('cert.hallazgo_nuevo')}</Button>}
            </div>) },
        ]} />
      <Card>
        <h3 className="cert-bloque__titulo"><ClipboardList size={16} aria-hidden />{t('cert.hallazgos_y_capa')}</h3>
        <div className="u-stack-12">
          {hallazgos.length === 0 && <EmptyState compacto title={t('cert.sin_hallazgos')} />}
          {hallazgos.map(h => (
            <Card key={h.id}>
              <div className="cert-acciones">
                <Pulsable className="ficha-enlace" onClick={() => setHallazgo(h)}><strong>{h.codigo}</strong> {h.titulo}</Pulsable>
                <Estado valor={h.tipo} /><Estado valor={h.estado} />{h.control && <span className="cert-apagado">{h.control}</span>}
                {h.vencido && <span className="cert-aviso cert-aviso--peligro">{t('cert.vencido_el', { fecha: fmtDate(h.fecha_limite) })}</span>}
              </div>
              {h.descripcion && <p className="cert-texto">{h.descripcion}</p>}
              <Tabla<Accion> etiqueta={t('cert.acciones_correctivas')} filas={h.acciones ?? []} densidad="compacta"
                onFila={a => setAccionAbierta({ hallazgo: h, accion: a })}
                vacio={{ titulo: t('cert.sin_acciones') }}
                columnas={[
                  { key: 'plan', label: t('cert.plan'), render: (_v, a) => (
                    <div className="cert-celda"><span>{a.plan}</span>
                      {a.analisis_causa && <span className="cert-apagado">{t('cert.causa')}: {a.analisis_causa}</span>}</div>) },
                  { key: 'responsable', label: t('cert.responsable'), render: (_v, a) => a.responsable || '—' },
                  { key: 'fecha_limite', label: t('cert.fecha_limite'), render: (_v, a) => fmtDate(a.fecha_limite) },
                  { key: 'tarea', label: t('cert.tarea'), render: (_v, a) => <EnlaceAFicha tipo="tarea" id={a.tarea?.id} nombre={a.tarea?.code} /> },
                  { key: 'estado', label: t('cert.estado'), render: (_v, a) => <Estado valor={a.estado} /> },
                  { key: 'botones', label: t('cert.acciones'), sortable: false, render: (_v, a) => (
                    <div className="cert-acciones">
                      {gestionar && ['abierta', 'en_curso', 'no_eficaz'].includes(a.estado) && (
                        <Button size="sm" variant="secondary" onClick={() => accion.mutate(() => certApi.accionHecha(a.id))}>
                          {t('cert.marcar_hecha')}</Button>)}
                      {auditar && a.estado === 'hecha' && (<>
                        <Button size="sm" variant="secondary" onClick={() => verificar(a, true)}>{t('cert.eficaz')}</Button>
                        <Button size="sm" variant="secondary" onClick={() => verificar(a, false)}>{t('cert.no_eficaz')}</Button>
                      </>)}
                    </div>) },
                ]} />
              <div className="cert-acciones">
                {gestionar && h.estado !== 'cerrado' && (
                  <Button size="sm" variant="secondary" icon={<Wrench />} onClick={() => setAccionDe(h)}>{t('cert.accion_nueva')}</Button>)}
                {gestionar && ['abierto', 'en_correccion'].includes(h.estado) && (
                  <Button size="sm" variant="secondary" onClick={() => accion.mutate(() => certApi.corregido(h.id))}>{t('cert.marcar_corregido')}</Button>)}
                {auditar && h.estado === 'corregido' && (
                  <Button size="sm" icon={<CheckCheck />} onClick={() => accion.mutate(() => certApi.cerrarHallazgo(h.id))}>
                    {t('cert.cerrar_hallazgo')}</Button>)}
              </div>
            </Card>
          ))}
        </div>
      </Card>
      {nueva && (
        <Modal open title={t('cert.auditoria_nueva')} onClose={() => setNueva(false)} size="lg">
          <FormularioDeAuditoriaCert programaId={programaId} onHecho={() => setNueva(false)} onCancelar={() => setNueva(false)} />
        </Modal>)}
      {auditoria && !planDe && !hallazgo && (
        <FichaDeAuditoriaCert auditoria={auditoria} hallazgos={hallazgos.filter(h => h.auditoria_id === auditoria.id)} editable={editaHallazgos}
          onPlan={() => setPlanDe(auditoria)} onHallazgo={setHallazgo} onClose={cerrar} />)}
      {hallazgo && !accionAbierta && (
        <FichaDeHallazgo hallazgo={hallazgo} tipos={TIPOS_HALLAZGO} editable={editaHallazgos} onClose={() => setHallazgo(null)}
          onAbrirAccion={accion => { setAccionAbierta({ hallazgo, accion }); setHallazgo(null) }} />)}
      {accionAbierta && (
        <FichaDeAccion {...accionAbierta} certificacion editable={editaAcciones} onClose={() => setAccionAbierta(null)} />)}
      {planDe && <PlanDeAuditoriaCert auditoria={planDe} editable={auditar} onClose={() => setPlanDe(null)} />}
      {hallazgoDe && <NuevoHallazgo auditoria={hallazgoDe} onClose={() => setHallazgoDe(null)} />}
      {accionDe && (
        <Modal open title={t('cert.accion_nueva')} subtitle={`${accionDe.codigo} · ${accionDe.titulo}`} onClose={() => setAccionDe(null)} size="lg">
          <FormularioDeAccion hallazgo={accionDe} certificacion onHecho={() => setAccionDe(null)} onCancelar={() => setAccionDe(null)} />
        </Modal>)}
    </div>
  )
}

function NuevoHallazgo({ auditoria, onClose }: { auditoria: Auditoria; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data: filas = [] } = useQuery({ queryKey: CLAVES_CERT.aplicabilidad(auditoria.programa_id, {}),
    queryFn: () => certApi.aplicabilidad(auditoria.programa_id) })
  const vacio = { tipo: 'nc_menor', titulo: '', descripcion: '', control_id: '', fecha_limite: '' }
  const [h, setH] = useState(vacio)
  const set = (k: keyof typeof vacio, v: string) => setH(x => ({ ...x, [k]: v }))
  const crear = useMutation({
    mutationFn: () => certApi.crearHallazgo(auditoria.id, Object.fromEntries(Object.entries(h).filter(([, v]) => v !== ''))),
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); onClose() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('cert.hallazgo_nuevo')} subtitle={auditoria.codigo} onClose={onClose} size="lg" cambiosSinGuardar={!!h.titulo}>
      <div className="u-stack-12">
        <div className="ui-rejilla-campos">
          <SelectRico label={t('cert.tipo')} valor={h.tipo} onChange={v => set('tipo', v)}
            opciones={TIPOS_HALLAZGO.map(x => ({ valor: x, etiqueta: t(`cert.estado_${x}`) }))} />
          <SelectRico label={t('cert.control')} valor={h.control_id} onChange={v => set('control_id', v)} opciones={[
            { valor: '', etiqueta: t('cert.ninguno') },
            ...filas.filter(f => !f.sede).map(f => ({ valor: f.control_id, etiqueta: `${f.control} · ${f.titulo}` }))]} />
          <DateInput label={t('cert.fecha_limite')} value={h.fecha_limite} onChange={e => set('fecha_limite', e.target.value)} />
        </div>
        <Input label={t('cert.titulo')} value={h.titulo} onChange={e => set('titulo', e.target.value)} required />
        <Textarea label={t('cert.descripcion')} value={h.descripcion} onChange={e => set('descripcion', e.target.value)} rows={4} />
        <PieDeModal>
          <Button disabled={!h.titulo.trim()} loading={crear.isPending} onClick={() => crear.mutate()}>{t('cert.crear')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('cert.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
