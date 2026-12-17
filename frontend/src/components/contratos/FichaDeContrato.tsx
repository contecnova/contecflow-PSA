/**
 * Ficha de un contrato de servicio (PENDIENTE 88): se lee del servidor por su id —no de una copia de la lista—, con su
 * proyecto, su cliente y sus órdenes de trabajo, que se abren y se editan.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Trash2, Wrench } from 'lucide-react'
import { contractsApi } from '../../services/api'
import type { ContratoDeServicio, OrdenDeTrabajo } from '../../services/api/tipos-finanzas'
import { Button, EmptyState, EstadoDeError, IconButton, Modal, PieDeModal, Pulsable, Select, Spinner } from '../ui'
import { DatosDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { extractErr, fmtDate, fmtNumber } from '../../utils/helpers'
import FormularioDeContrato from './FormularioDeContrato'
import FormularioDeOrden from './FormularioDeOrden'
import { STATUS_COLOR, WO_COLOR, colorVar } from './comun'

function Orden({ contrato, orden: o, gestiona }: { contrato: ContratoDeServicio; orden: OrdenDeTrabajo; gestiona: boolean }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const [abierta, setAbierta] = useState(false)
  const [editando, setEditando] = useState(false)
  const cambiar = useMutation({
    mutationFn: (status: string) => contractsApi.updateWorkOrderStatus(contrato.id, o.id, status),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ['contract', contrato.id] }); void qc.invalidateQueries({ queryKey: ['contracts'] }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const estado = WO_COLOR[o.status] ? o.status : 'open'
  if (editando) return <FormularioDeOrden contratoId={contrato.id} orden={o} onClose={() => setEditando(false)} />
  return (
    <div className="ds-card ds-card--compacto">
      <div className="ctr-wo">
        <div className="u-flex1">
          <Pulsable className="ficha-enlace u-base-600" aria-expanded={abierta} onClick={() => setAbierta(v => !v)}>{o.code} — {o.name}</Pulsable>
          <div className="u-text2-xs">
            {[o.amount ? fmtMoneda(o.amount, { moneda: contrato.currency, decimales: 0 }) : '', o.hours ? `${fmtNumber(o.hours, 0)}h` : '', o.start_date ? fmtDate(o.start_date) : ''].filter(Boolean).join(' · ')}
          </div>
        </div>
        {gestiona ? (
          <Select suelto placeholder={false} value={o.status} onChange={e => cambiar.mutate(e.target.value)} disabled={cambiar.isPending}
            aria-label={t('contractspage.estado_de_ot', { code: o.code })} className="ctr-wo-status" style={colorVar(WO_COLOR[estado])}>
            {Object.keys(WO_COLOR).map(v => <option key={v} value={v}>{t(`contractspage.ot_${v}`)}</option>)}
          </Select>
        ) : <span className="u-text2-sm">{t(`contractspage.ot_${estado}`)}</span>}
        {gestiona && <IconButton ariaLabel={t('contratos.ot_editar', { codigo: o.code })} onClick={() => setEditando(true)}><Pencil /></IconButton>}
      </div>
      {abierta && <>
        <DatosDeFicha datos={[
          { clave: 'inicio', etiqueta: t('contractspage.dato_inicio'), valor: o.start_date ? fmtDate(o.start_date) : '—' },
          { clave: 'fin', etiqueta: t('contractspage.dato_fin'), valor: o.end_date ? fmtDate(o.end_date) : '—' },
        ]} />
        <p className="u-text2-sm u-prewrap">{o.description || t('portaleq.sin_descripcion')}</p>
      </>}
    </div>
  )
}

export default function FichaDeContrato({ id, onClose }: { id: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const { puede } = useAuth()
  const gestiona = puede('contratos.gestionar')
  const [editando, setEditando] = useState(false)
  const [nuevaOt, setNuevaOt] = useState(false)
  const { data: c, isError, error, refetch } = useQuery({ queryKey: ['contract', id], queryFn: () => contractsApi.get(id).then(r => r.data) })
  const borrar = useMutation({
    mutationFn: () => contractsApi.delete(id),
    onSuccess: () => {
      onClose()
      void qc.invalidateQueries({ queryKey: ['contracts'] })
      void qc.invalidateQueries({ queryKey: ['client-contracts'] })
      toast.success(t('contratos.eliminado'))
    },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  if (!c) {
    return (
      <Modal open title={t('contratos.ficha')} onClose={onClose} size="lg">
        {isError ? <EstadoDeError error={error} titulo={t('contratos.error')} onReintentar={() => { void refetch() }} /> : <Spinner />}
      </Modal>
    )
  }
  if (editando) return <FormularioDeContrato contract={c} onClose={() => setEditando(false)} />
  const dinero = (n: number) => fmtMoneda(n, { moneda: c.currency, decimales: 0 })
  const estado = STATUS_COLOR[c.status] ? c.status : 'draft'
  const importe = c.total_amount ? dinero(c.total_amount) : c.monthly_retainer ? t('contractspage.por_mes', { importe: dinero(c.monthly_retainer) }) : '—'
  return (
    <Modal open title={`${c.code} — ${c.name}`} onClose={onClose} size="lg">
      <div className="ctr-detail-head">
        <span className="ctr-status-pill" style={colorVar(STATUS_COLOR[estado])}>{t(`contractspage.estado_${estado}`)}</span>
        <span className="u-text2-sm">{c.contract_type_label}</span>
      </div>
      <DatosDeFicha datos={[
        { clave: 'proyecto', etiqueta: t('uikit.etiqueta_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={c.project_id} codigo={c.project_code} nombre={c.project_name} /> },
        { clave: 'cliente', etiqueta: t('contractspage.dato_cliente'), valor: <EnlaceAFicha tipo="cliente" id={c.client_id} nombre={c.client_name} /> },
        { clave: 'contacto', etiqueta: t('contratos.contacto'), valor: c.client_contact },
        { clave: 'importe', etiqueta: t('contractspage.dato_importe'), valor: importe },
        { clave: 'tarifa', etiqueta: t('contractspage.dato_tarifa'), valor: c.hourly_rate && t('contractspage.por_hora', { importe: fmtMoneda(c.hourly_rate, { moneda: c.currency }) }) },
        { clave: 'inicio', etiqueta: t('contractspage.dato_inicio'), valor: c.start_date ? fmtDate(c.start_date) : '—' },
        { clave: 'fin', etiqueta: t('contractspage.dato_fin'), valor: c.end_date ? fmtDate(c.end_date) : '—' },
        { clave: 'firma', etiqueta: t('contractspage.dato_firma'), valor: c.signed_date ? fmtDate(c.signed_date) : '—' },
        { clave: 'bolsa', etiqueta: t('contractspage.dato_bolsa'), valor: c.hours_bag && t('contractspage.bolsa_uso', { usadas: fmtNumber(c.hours_used || 0, 0), total: fmtNumber(c.hours_bag, 0), pct: c.hours_pct || 0 }) },
        { clave: 'pago', etiqueta: t('contractspage.dato_pago'), valor: c.payment_terms },
      ].filter(d => d.valor)} />
      {c.notes && <p className="u-text2-sm u-prewrap u-mb-16">{c.notes}</p>}

      <div className="u-mb-16">
        <div className="ctr-section-head">
          <h4 className="ctr-section-title">{t('contractspage.ordenes_n', { count: c.work_orders.length })}</h4>
          {gestiona && <Button size="sm" onClick={() => setNuevaOt(true)} icon={<Plus />}>{t('contracts.nueva_ot')}</Button>}
        </div>
        {c.work_orders.length === 0 && !nuevaOt && <EmptyState icon={<Wrench />} title={t('contracts.sin_ordenes_de_trabajo')} />}
        <div className="u-stack-8">{c.work_orders.map(o => <Orden key={o.id} contrato={c} orden={o} gestiona={gestiona} />)}</div>
        {nuevaOt && <FormularioDeOrden contratoId={c.id} onClose={() => setNuevaOt(false)} />}
      </div>

      <PieDeModal>
        {puede('contratos.administrar') && (
          <Button variant="danger" icon={<Trash2 />} disabled={c.work_orders.length > 0 || borrar.isPending}
            title={c.work_orders.length > 0 ? t('contratos.no_se_elimina_con_ot') : undefined}
            onClick={() => openConfirmGlobal({ message: t('contratos.confirmar_eliminar', { nombre: `${c.code} ${c.name}` }), danger: true, onConfirm: () => borrar.mutate() })}>
            {t('common.delete')}
          </Button>
        )}
        <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
        {gestiona && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
      </PieDeModal>
    </Modal>
  )
}
