/**
 * Incidente NIS2 (PENDIENTE 88): alta y edición con el mismo formulario, y ficha con los relojes, la descripción, el
 * impacto, el ticket, las comunicaciones enviadas enteras y el registro de una nueva.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Send } from 'lucide-react'
import { Button, Card, Checkbox, EstadoDeError, Input, Modal, PieDeModal, SelectRico, Spinner, Tabla, Textarea, UserSelect } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_CERT, certApi } from '../../services/api/certificaciones'
import type { Incidente, Reloj } from '../../services/api/certificaciones'
import { Estado } from './comun'

const TIPOS = ['alerta_temprana', 'notificacion', 'informe_intermedio', 'informe_final', 'otra']
const ESTADOS = ['abierto', 'alerta_enviada', 'notificado', 'informe_final', 'cerrado', 'descartado']

type Comunicacion = NonNullable<Incidente['comunicaciones']>[number]

export function CeldaReloj({ reloj }: { reloj: Reloj }) {
  const t = useAppT()
  const horas = reloj.segundos_restantes == null ? null : Math.round(reloj.segundos_restantes / 3600)
  return (
    <div className="cert-reloj">
      <Estado valor={reloj.estado} />
      <span className="cert-apagado">{fmtDateTime(reloj.plazo)}</span>
      {horas != null && reloj.estado === 'pendiente' && <span className="cert-apagado">{t('cert.quedan_horas', { n: horas })}</span>}
    </div>
  )
}

/** Fecha y hora guardadas → valor de un `datetime-local` en la hora de quien mira. */
function aLocal(iso: string | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export function FormularioDeIncidente({ incidente: i, programaId, onHecho, onCancelar }: {
  incidente?: Incidente; programaId?: string; onHecho: () => void; onCancelar: () => void
}) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const detectado = aLocal(i?.detectado_en)
  const [d, setD] = useState({ ticket: '', titulo: i?.titulo ?? '', descripcion: i?.descripcion ?? '', impacto: i?.impacto ?? '',
    detectado_en: detectado, significativo: i?.significativo ?? true, transfronterizo: i?.transfronterizo ?? false,
    estado: i?.estado ?? 'abierto', autoridad: i?.autoridad ?? '', responsable_id: i?.responsable_id ?? '' })
  const set = (c: Partial<typeof d>) => setD(x => ({ ...x, ...c }))
  const guardar = useMutation({
    mutationFn: () => {
      const { ticket, detectado_en, estado, responsable_id, autoridad, ...base } = d
      const cuando = detectado_en && detectado_en !== detectado ? new Date(detectado_en).toISOString() : undefined
      if (i) return certApi.editarIncidente(i.id, { ...base, estado, autoridad, responsable_id: responsable_id || null, detectado_en: cuando })
      return certApi.crearIncidente({ ...base, ticket: ticket || undefined, detectado_en: cuando, autoridad: autoridad || undefined,
        responsable_id: responsable_id || undefined, programa_id: programaId || undefined })
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: CLAVES_CERT.todo }); toast.success(t('cert.guardado')); onHecho() },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      <div className="ui-rejilla-campos">
        {!i && <Input label={t('cert.ticket')} value={d.ticket} hint={t('cert.ticket_ayuda')} onChange={e => set({ ticket: e.target.value })} />}
        <Input label={t('cert.detectado')} type="datetime-local" value={d.detectado_en}
          onChange={e => set({ detectado_en: e.target.value })} hint={i ? t('cert.detectado_relojes') : t('cert.detectado_ayuda')} />
        {i && (
          <SelectRico label={t('cert.estado')} valor={d.estado} onChange={v => set({ estado: v })}
            opciones={ESTADOS.map(x => ({ valor: x, etiqueta: t(`cert.nis2_estado_${x}`) }))} />)}
        <Input label={t('cert.cfg_autoridad')} value={d.autoridad} maxLength={200} onChange={e => set({ autoridad: e.target.value })} />
        <UserSelect label={t('cert.responsable')} value={d.responsable_id} onChange={v => set({ responsable_id: v })} />
      </div>
      <Input label={t('cert.titulo')} value={d.titulo} maxLength={300} onChange={e => set({ titulo: e.target.value })} />
      <Textarea label={t('cert.descripcion')} value={d.descripcion} onChange={e => set({ descripcion: e.target.value })} />
      <Textarea label={t('cert.impacto')} value={d.impacto} maxLength={8000} onChange={e => set({ impacto: e.target.value })} />
      <Checkbox checked={d.significativo} label={t('cert.significativo')} onChange={v => set({ significativo: v })} />
      <Checkbox checked={d.transfronterizo} label={t('cert.transfronterizo')} onChange={v => set({ transfronterizo: v })} />
      <PieDeModal>
        <Button disabled={!d.titulo.trim() && !d.ticket.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>
          {t(i ? 'cert.guardar' : 'cert.crear')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('cert.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

function NuevaComunicacion({ incidente: inc }: { incidente: Incidente }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [c, setC] = useState({ tipo: 'alerta_temprana', destinatario: '', asunto: '', contenido: '', referencia: '' })
  const cargarPlantilla = useMutation({
    mutationFn: () => certApi.plantillaNis2(inc.id, c.tipo, lang),
    onSuccess: p => setC(x => ({ ...x, asunto: p.asunto, contenido: p.contenido })), onError: e => toast.error(extractErr(e)),
  })
  const enviar = useMutation({
    mutationFn: () => certApi.comunicar(inc.id, c),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: CLAVES_CERT.todo })
      toast.success(t('cert.comunicacion_registrada'))
      setC({ ...c, asunto: '', contenido: '', referencia: '' })
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Card>
      <h3 className="cert-bloque__titulo"><Send size={16} aria-hidden />{t('cert.registrar_comunicacion')}</h3>
      <div className="ui-rejilla-campos">
        <SelectRico label={t('cert.tipo')} valor={c.tipo} onChange={v => setC({ ...c, tipo: v })}
          opciones={TIPOS.map(x => ({ valor: x, etiqueta: t(`cert.comunicacion_${x}`) }))} />
        <Input label={t('cert.destinatario')} value={c.destinatario} placeholder={inc.autoridad ?? ''}
          onChange={e => setC({ ...c, destinatario: e.target.value })} />
        <Input label={t('cert.referencia')} value={c.referencia} onChange={e => setC({ ...c, referencia: e.target.value })} />
      </div>
      <Input label={t('cert.asunto')} value={c.asunto} onChange={e => setC({ ...c, asunto: e.target.value })} />
      <Textarea label={t('cert.contenido')} value={c.contenido} rows={10} onChange={e => setC({ ...c, contenido: e.target.value })} />
      <PieDeModal>
        <Button variant="secondary" loading={cargarPlantilla.isPending} onClick={() => cargarPlantilla.mutate()}>{t('cert.usar_plantilla')}</Button>
        <Button icon={<Send />} loading={enviar.isPending} onClick={() => enviar.mutate()}>{t('cert.registrar_envio')}</Button>
      </PieDeModal>
    </Card>
  )
}

function Datos({ inc }: { inc: Incidente }) {
  const t = useAppT()
  return (<>
    <DatosDeFicha datos={[
      { clave: 'estado', etiqueta: t('cert.estado'), valor: t(`cert.nis2_estado_${inc.estado}`) },
      { clave: 'detectado', etiqueta: t('cert.detectado'), valor: fmtDateTime(inc.detectado_en) },
      { clave: 'significativo', etiqueta: t('cert.significativo'), valor: inc.significativo ? t('cert.si') : t('cert.no') },
      { clave: 'transfronterizo', etiqueta: t('cert.transfronterizo'), valor: inc.transfronterizo ? t('cert.si') : t('cert.no') },
      { clave: 'autoridad', etiqueta: t('cert.cfg_autoridad'), valor: inc.autoridad || '—' },
      { clave: 'responsable', etiqueta: t('cert.responsable'), valor: <EnlaceAFicha tipo="persona" id={inc.responsable_id} nombre={inc.responsable} /> },
      { clave: 'ticket', etiqueta: t('cert.ticket'), valor: <EnlaceAFicha tipo="ticket" id={inc.ticket?.id} codigo={inc.ticket?.number} nombre={inc.ticket?.title} /> },
      ...(inc.cerrado_en ? [{ clave: 'cerrado', etiqueta: t('cert.nis2_estado_cerrado'), valor: fmtDateTime(inc.cerrado_en) }] : []),
    ]} />
    <SeccionDeFicha titulo={t('cert.descripcion')}><p className="cert-texto">{inc.descripcion || '—'}</p></SeccionDeFicha>
    <SeccionDeFicha titulo={t('cert.impacto')}><p className="cert-texto">{inc.impacto || '—'}</p></SeccionDeFicha>
  </>)
}

function LeerComunicacion({ c, codigo, onClose }: { c: Comunicacion; codigo: string; onClose: () => void }) {
  const t = useAppT()
  return (
    <Modal open title={c.asunto || t(`cert.comunicacion_${c.tipo}`)} subtitle={codigo} onClose={onClose} size="lg" avisarSinGuardar={false}>
      <div className="u-stack-16">
        <DatosDeFicha datos={[
          { clave: 'tipo', etiqueta: t('cert.tipo'), valor: t(`cert.comunicacion_${c.tipo}`) },
          { clave: 'cuando', etiqueta: t('cert.cuando'), valor: fmtDateTime(c.enviado_en) },
          { clave: 'destinatario', etiqueta: t('cert.destinatario'), valor: c.destinatario || '—' },
          { clave: 'referencia', etiqueta: t('cert.referencia'), valor: c.referencia || '—' },
          { clave: 'por', etiqueta: t('cert.enviado_por'), valor: c.enviado_por || '—' },
        ]} />
        <p className="cert-texto">{c.contenido || '—'}</p>
      </div>
    </Modal>)
}

export default function FichaDeIncidente({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const { puede } = useAuth()
  const gestiona = puede('certificaciones.gestionar')
  const [editando, setEditando] = useState(false)
  const [leida, setLeida] = useState<Comunicacion | null>(null)
  const { data: inc, isLoading, error, refetch } = useQuery({ queryKey: ['cert', 'incidente', id], queryFn: () => certApi.incidente(id) })
  if (!inc) return (
    <Modal open title={t('cert.incidentes')} onClose={onClose} avisarSinGuardar={false}>
      {isLoading ? <Spinner /> : <EstadoDeError error={error} titulo={t('cert.incidentes')} onReintentar={() => { void refetch() }} />}
    </Modal>)
  if (leida) return <LeerComunicacion c={leida} codigo={inc.codigo} onClose={() => setLeida(null)} />
  return (
    <Modal open title={`${inc.codigo} · ${inc.titulo}`} onClose={onClose} size="lg">
      {editando ? <FormularioDeIncidente incidente={inc} onHecho={() => setEditando(false)} onCancelar={() => setEditando(false)} /> : (
        <div className="u-stack-16">
          <div className="ui-rejilla-campos">
            {(['alerta', 'notificacion', 'informe_final'] as const).map(k => (
              <Card key={k}><h4 className="cert-bloque__titulo">{t(`cert.reloj_${k}`)}</h4><CeldaReloj reloj={inc.relojes[k]} /></Card>))}
          </div>
          <Datos inc={inc} />
          {gestiona && <div className="cert-acciones"><Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button></div>}
          <Card>
            <h3 className="cert-bloque__titulo">{t('cert.comunicaciones')}</h3>
            <Tabla<Comunicacion> etiqueta={t('cert.comunicaciones')} filas={inc.comunicaciones ?? []} onFila={setLeida} vacio={{ titulo: t('cert.sin_comunicaciones') }}
              columnas={[
                { key: 'enviado_en', label: t('cert.cuando'), render: (_v, x) => fmtDateTime(x.enviado_en) },
                { key: 'tipo', label: t('cert.tipo'), render: (_v, x) => t(`cert.comunicacion_${x.tipo}`) },
                { key: 'asunto', label: t('cert.asunto'), render: (_v, x) => x.asunto || '—' },
                { key: 'destinatario', label: t('cert.destinatario'), render: (_v, x) => x.destinatario || '—' },
                { key: 'enviado_por', label: t('cert.enviado_por'), render: (_v, x) => x.enviado_por || '—' },
              ]} />
          </Card>
          {gestiona && <NuevaComunicacion incidente={inc} />}
        </div>)}
    </Modal>
  )
}
