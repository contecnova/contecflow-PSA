/**
 * Bandeja de aprobaciones del cliente (PENDIENTE 76, bloque 2; docs/portal/PORTAL_DE_VALOR.md §5): presupuestos,
 * cambios de alcance, hitos, actas y pases a producción que el equipo pide aprobar. Cada decisión va con firma
 * (nombre, cargo y la aceptación expresa) por el motor de aprobaciones común: el cliente es el aprobador externo del
 * paso. Decidir exige el permiso de aprobar entregables; ver el importe, el de presupuesto (el servidor lo quita).
 */
import { useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, FileSignature, PenLine, X } from 'lucide-react'
import { AccionesDeFila, Button, Checkbox, Input, Pulsable, StatusBadge, Tabla, Textarea } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtDateTime } from '../../utils/helpers'
import { useErrorDelPortal, useLang } from './portalClientContext'
import { PortalModal, PortalPageHeader, PortalTabs, formatMoney } from './PortalUI'
import { CLAVES_PV, portalValorApi } from './portalValorApi'
import type { Aprobacion } from './portalValorApi'
import { usePermisosDelCliente } from './PortalValor'

const TONO: Record<string, StatusBadgeKind> = { pendiente: 'warning', aprobada: 'success', rechazada: 'danger', retirada: 'neutral' }

function ModalDeFirma({ a, decision, onClose }: { a: Aprobacion; decision: 'aprobar' | 'rechazar'; onClose: () => void }) {
  const t = useLang()
  const qc = useQueryClient()
  const toast = useToast()
  const error = useErrorDelPortal()
  const [f, setF] = useState({ nombre: '', cargo: '', nota: '', acepto: false })
  const firmar = useMutation({
    mutationFn: () => portalValorApi.decidir(a.codigo, { decision, nombre: f.nombre.trim(), cargo: f.cargo.trim() || null, nota: f.nota.trim() || null, acepto: true }),
    onSuccess: () => {
      toast.success(t(decision === 'aprobar' ? 'pv.aprobada_ok' : 'pv.rechazada_ok'))
      qc.invalidateQueries({ queryKey: CLAVES_PV.aprobaciones }); qc.invalidateQueries({ queryKey: CLAVES_PV.portada }); onClose()
    },
    onError: e => toast.error(error(e, t('pv.error'))),
  })
  const valido = f.nombre.trim().length >= 2 && f.acepto && (decision === 'aprobar' || f.nota.trim().length > 0)
  return (
    <PortalModal open onClose={onClose} size="md" title={t(decision === 'aprobar' ? 'pv.firmar_aprobacion' : 'pv.firmar_rechazo')}
      subtitle={`${a.codigo} · ${a.titulo}`}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('pv.cancelar')}</Button>
        <Button variant={decision === 'aprobar' ? 'primary' : 'danger'} icon={<FileSignature />} loading={firmar.isPending} disabled={!valido} onClick={() => firmar.mutate()}>
          {t(decision === 'aprobar' ? 'pv.aprobar_y_firmar' : 'pv.rechazar_y_firmar')}
        </Button>
      </>}>
      <div className="u-stack-12">
        {a.descripcion && <p className="u-text2-sm u-prewrap">{a.descripcion}</p>}
        {a.importe != null && <p><strong>{t('pv.importe')}:</strong> {formatMoney(a.importe, a.moneda)}</p>}
        <div className="ui-rejilla-campos">
          <Input label={t('pv.firma_nombre')} required minLength={2} maxLength={200} value={f.nombre} onChange={e => setF(x => ({ ...x, nombre: e.target.value }))} />
          <Input label={t('pv.firma_cargo')} maxLength={120} value={f.cargo} onChange={e => setF(x => ({ ...x, cargo: e.target.value }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t(decision === 'aprobar' ? 'pv.nota_opcional' : 'pv.motivo_del_rechazo')} required={decision === 'rechazar'}
            rows={3} maxLength={4000} value={f.nota} onChange={e => setF(x => ({ ...x, nota: e.target.value }))} />
          <div className="ui-rejilla-campos__ancho">
            <Checkbox checked={f.acepto} onChange={v => setF(x => ({ ...x, acepto: v }))} label={t('pv.acepto_firma')} />
          </div>
        </div>
      </div>
    </PortalModal>
  )
}

/** Todo lo que se pide aprobar, antes de firmar; ya decidida, también quién firmó y su comentario. */
function DetalleDeAprobacion({ a, acciones, onClose }: { a: Aprobacion; acciones?: ReactNode; onClose: () => void }) {
  const t = useLang()
  const dato = (clave: string, valor: ReactNode) => <div className="u-stack-6"><span className="u-text3-xs">{t(clave)}</span><span>{valor}</span></div>
  return (
    <PortalModal open onClose={onClose} size="lg" avisarSinGuardar={false} title={`${a.codigo} · ${a.titulo}`}
      subtitle={a.proyecto ? `${a.proyecto.codigo} · ${a.proyecto.nombre}` : undefined}
      footer={<><Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>{acciones}</>}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          {dato('pv.estado', <StatusBadge kind={TONO[a.estado] ?? 'neutral'} caps={false}>{t(`pv.aprobacion_${a.estado}`)}</StatusBadge>)}
          {dato('pv.tipo', t(`pv.tipo_${a.tipo}`))}
          {a.importe != null && dato('pv.importe', formatMoney(a.importe, a.moneda))}
          {dato('pv.creada', fmtDate(a.creada))}
          {a.fecha_limite && dato('pv.fecha_limite', fmtDate(a.fecha_limite))}
          {a.decidida && dato('pv.decidida', <>{fmtDateTime(a.decidida)}{a.firma?.nombre ? ` · ${t('pv.firmada_por', { nombre: a.firma.nombre })}` : ''}</>)}
        </div>
        <p className="u-prewrap">{a.descripcion || t('pv.sin_descripcion')}</p>
        {a.nota && dato('ps.srv.nota', <span className="u-prewrap">{a.nota}</span>)}
      </div>
    </PortalModal>
  )
}

export function PortalAprobaciones() {
  const t = useLang()
  const puede = !!usePermisosDelCliente().can_approve_deliverables
  const [pestana, setPestana] = useState('pendiente')
  const [firma, setFirma] = useState<{ a: Aprobacion; decision: 'aprobar' | 'rechazar' } | null>(null)
  const [abierta, setAbierta] = useState<Aprobacion | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_PV.aprobaciones, queryFn: () => portalValorApi.aprobaciones() })
  const pendientes = data.filter(a => a.estado === 'pendiente')
  const filas = pestana === 'pendiente' ? pendientes : data.filter(a => a.estado !== 'pendiente')
  return (
    <div className="u-stack-16">
      <PortalPageHeader title={t('pv.aprobaciones_titulo')} subtitle={t(puede ? 'pv.aprobaciones_subtitulo' : 'pv.aprobaciones_sin_permiso')} />
      <PortalTabs ariaLabel={t('pv.aprobaciones_titulo')} value={pestana} onChange={setPestana}
        tabs={[{ id: 'pendiente', label: t('pv.pendientes'), badge: pendientes.length }, { id: 'historial', label: t('pv.historial') }]} />
      <Tabla<Aprobacion> etiqueta={t('pv.aprobaciones_titulo')} filas={filas} cargando={isLoading} claveDeFila={a => a.codigo}
        vacio={{ icono: <PenLine />, titulo: t(pestana === 'pendiente' ? 'pv.sin_pendientes' : 'pv.sin_historial') }}
        columnas={[
          { key: 'titulo', label: t('pv.solicitud'), cabeceraDeFila: true, render: (_v, a) => <Pulsable className="ficha-enlace" onClick={() => setAbierta(a)}>{a.codigo} · {a.titulo}</Pulsable> },
          { key: 'tipo', label: t('pv.tipo'), render: (_v, a) => t(`pv.tipo_${a.tipo}`) },
          { key: 'proyecto', label: t('pv.proyecto'), render: (_v, a) => (a.proyecto ? `${a.proyecto.codigo} · ${a.proyecto.nombre}` : '—') },
          { key: 'importe', label: t('pv.importe'), alinear: 'derecha', render: (_v, a) => (a.importe == null ? '—' : formatMoney(a.importe, a.moneda)) },
          pestana === 'pendiente'
            ? { key: 'fecha_limite', label: t('pv.fecha_limite'), render: (_v, a) => fmtDate(a.fecha_limite) }
            : { key: 'decidida', label: t('pv.decidida'), render: (_v, a) => (
                <span>{fmtDateTime(a.decidida)}{a.firma?.nombre ? <span className="u-text3-xs"> · {t('pv.firmada_por', { nombre: a.firma.nombre })}</span> : null}</span>) },
          { key: 'estado', label: t('pv.estado'), render: (_v, a) => <StatusBadge kind={TONO[a.estado] ?? 'neutral'} caps={false}>{t(`pv.aprobacion_${a.estado}`)}</StatusBadge> },
          ...(puede && pestana === 'pendiente' ? [{ key: 'acciones', label: <span className="u-sr-only">{t('pv.acciones')}</span>, alinear: 'derecha' as const, render: (_v: never, a: Aprobacion) => (
            <AccionesDeFila>
              <Button icon={<Check />} onClick={() => setFirma({ a, decision: 'aprobar' })}>{t('pv.aprobar')}</Button>
              <Button variant="secondary" icon={<X />} onClick={() => setFirma({ a, decision: 'rechazar' })}>{t('pv.rechazar')}</Button>
            </AccionesDeFila>
          ) }] : []),
        ]} />
      {abierta && (
        <DetalleDeAprobacion a={abierta} onClose={() => setAbierta(null)} acciones={puede && abierta.estado === 'pendiente' && <>
          <Button variant="secondary" icon={<X />} onClick={() => { setFirma({ a: abierta, decision: 'rechazar' }); setAbierta(null) }}>{t('pv.rechazar')}</Button>
          <Button icon={<Check />} onClick={() => { setFirma({ a: abierta, decision: 'aprobar' }); setAbierta(null) }}>{t('pv.aprobar')}</Button>
        </>} />
      )}
      {firma && <ModalDeFirma key={`${firma.a.codigo}-${firma.decision}`} a={firma.a} decision={firma.decision} onClose={() => setFirma(null)} />}
    </div>
  )
}
