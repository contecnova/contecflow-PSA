/** Fichas de un contrato y de un proveedor de licencias y activos (PENDIENTE 88): todo lo suyo, con enlaces. */
import { useQuery } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { almExtApi, vendorsApi } from '../../services/api'
import type { AlmContratoDetalle, AlmProveedorDetalle } from '../../services/api/tipos-alm'
import { useAppT } from '../../i18n/AppLangContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { fmtCurrency, fmtDate } from '../../utils/helpers'
import { sanitizeUrl } from '../../utils/security'
import { Button, EnlaceBoton } from '../ui'
import { DatosDeFicha, FichaLateral, SeccionDeFicha, type DatoDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import EnlaceAlm, { type TipoDeFichaAlm } from './EnlaceAlm'

interface Elemento { id: string; nombre: string; estado: string }

/** Contratos o licencias de la ficha, cada uno con su estado y su enlace. */
function ListaDeRecursos({ tipo, prefijo, elementos }: { tipo: TipoDeFichaAlm; prefijo: string; elementos: Elemento[] }) {
  const t = useAppT()
  if (elementos.length === 0) return <p className="u-text2-sm">{t('alm88.ninguno')}</p>
  return (
    <ul className="almf-lista">
      {elementos.map(x => (
        <li key={x.id} className="ds-card ds-card--inset almf-fila">
          <span className="almf-fila__nombre"><EnlaceAlm tipo={tipo} id={x.id} nombre={x.nombre} /></span>
          <span className="almf-fila__meta">{t(`alm.${prefijo}_${x.estado}`, x.estado)}</span>
        </li>
      ))}
    </ul>
  )
}

const licencias = (l: { id: string; name: string; status: string }[]): Elemento[] => l.map(x => ({ id: x.id, nombre: x.name, estado: x.status }))

export function FichaContrato({ id, onClose, onEditar }: { id: string; onClose: () => void; onEditar?: (c: AlmContratoDetalle) => void }) {
  const t = useAppT()
  const { moneda } = useFormatoMoneda()
  const consulta = useQuery({ queryKey: ['alm-contracts', 'ficha', id], queryFn: () => almExtApi.contract(id).then(r => r.data) })
  const importe = (c: AlmContratoDetalle, v: number | null) => (v == null ? '—' : fmtCurrency(v, c.currency || moneda))
  const datos = (c: AlmContratoDetalle): DatoDeFicha[] => [
    { clave: 'proveedor', etiqueta: t('alm.contracts_label_vendor'), valor: <EnlaceAlm tipo="proveedor" id={c.vendor_id} nombre={c.vendor_name} /> },
    { clave: 'tipo', etiqueta: t('alm.contracts_label_type'), valor: t(`alm.contract_type_${c.type}`, c.type) },
    { clave: 'estado', etiqueta: t('alm.contracts_label_status'), valor: t(`alm.contract_status_${c.status}`, c.status) },
    { clave: 'responsable', etiqueta: t('alm.contracts_label_owner'), valor: <EnlaceAFicha tipo="persona" id={c.owner_id} nombre={c.owner_name} /> },
    { clave: 'inicio', etiqueta: t('alm.contracts_label_start_date'), valor: fmtDate(c.start_date) },
    { clave: 'fin', etiqueta: t('alm.contracts_label_end_date'), valor: fmtDate(c.end_date) },
    { clave: 'renovacion', etiqueta: t('alm.contracts_label_renewal_date'), valor: fmtDate(c.renewal_date) },
    { clave: 'auto', etiqueta: t('alm.contracts_label_auto_renew'), valor: c.auto_renew ? t('alm.contracts_yes') : t('alm.contracts_no') },
    { clave: 'preaviso', etiqueta: t('alm.contracts_label_notice_days'), valor: c.notice_days ?? '—' },
    { clave: 'total', etiqueta: t('alm.contracts_label_total_value'), valor: importe(c, c.total_value) },
    { clave: 'anual', etiqueta: t('alm.contracts_label_annual_cost'), valor: importe(c, c.annual_value) },
    { clave: 'ciclo', etiqueta: t('alm.contracts_label_billing_cycle'), valor: t(`alm.contracts_cycle_${c.billing_cycle}`, c.billing_cycle) },
    { clave: 'pedido', etiqueta: t('alm.contracts_label_po'), valor: c.po_number || '—' },
    { clave: 'pago', etiqueta: t('alm.contracts_label_payment_method'), valor: c.payment_method || '—' },
    { clave: 'respuesta', etiqueta: t('alm.contracts_label_uc_response'), valor: c.response_hours ?? '—' },
    { clave: 'resolucion', etiqueta: t('alm.contracts_label_uc_hours'), valor: c.resolution_hours ?? '—' },
  ]
  return (
    <FichaLateral titulo={t('alm88.contrato')} cerrar={t('common.close')} tituloDeError={t('alm88.ficha_error')} onClose={onClose} consulta={consulta}>
      {c => <>
        <h3 className="ds-ficha__resumen">{c.title}</h3>
        <div className="u-wrap-8">
          {onEditar && <Button size="sm" icon={<Pencil />} onClick={() => onEditar(c)}>{t('common.edit')}</Button>}
          {c.document_url && <EnlaceBoton href={sanitizeUrl(c.document_url)} externo size="sm">{t('alm88.documento')}</EnlaceBoton>}
        </div>
        <DatosDeFicha datos={datos(c)} />
        {c.notes && <SeccionDeFicha titulo={t('alm.contracts_label_notes')}><p className="almf-evento__motivo">{c.notes}</p></SeccionDeFicha>}
        <SeccionDeFicha titulo={t('alm88.licencias', { n: c.licenses.length })}><ListaDeRecursos tipo="licencia" prefijo="license_status" elementos={licencias(c.licenses)} /></SeccionDeFicha>
        {c.linked_clients.length > 0 && (
          <SeccionDeFicha titulo={t('alm88.clientes')}>
            <div className="u-wrap-8">{c.linked_clients.map(x => <EnlaceAFicha key={x.id} tipo="cliente" id={x.id} nombre={x.name} />)}</div>
          </SeccionDeFicha>
        )}
      </>}
    </FichaLateral>
  )
}

export function FichaProveedor({ id, onClose, onEditar }: { id: string; onClose: () => void; onEditar?: (v: AlmProveedorDetalle) => void }) {
  const t = useAppT()
  const consulta = useQuery({ queryKey: ['alm-vendors', 'ficha', id], queryFn: () => vendorsApi.get(id).then(r => r.data) })
  const web = (url: string | null) => (url ? <a href={sanitizeUrl(url)} target="_blank" rel="noopener noreferrer" className="ficha-enlace">{url}</a> : '—')
  const datos = (v: AlmProveedorDetalle): DatoDeFicha[] => [
    { clave: 'categoria', etiqueta: t('alm.vendor_label_category'), valor: v.category ? t(`alm.vendor_cat_${v.category}`, v.category) : '—' },
    { clave: 'pais', etiqueta: t('alm.vendor_label_country'), valor: v.country || '—' },
    { clave: 'gestor', etiqueta: t('alm.vendor_label_account_manager'), valor: v.account_manager || '—' },
    { clave: 'cuenta', etiqueta: t('alm.vendor_label_account_number'), valor: v.account_number || '—' },
    { clave: 'nif', etiqueta: t('alm.vendor_label_tax_id'), valor: v.vat_number || '—' },
    { clave: 'correo', etiqueta: t('alm.vendor_label_support_email'), valor: v.support_email ? <a href={`mailto:${v.support_email}`} className="ficha-enlace">{v.support_email}</a> : '—' },
    { clave: 'telefono', etiqueta: t('alm.vendor_label_support_phone'), valor: v.support_phone ? <a href={`tel:${v.support_phone}`} className="ficha-enlace">{v.support_phone}</a> : '—' },
    { clave: 'web', etiqueta: t('alm.vendor_label_web'), valor: web(v.website) },
    { clave: 'soporte', etiqueta: t('alm.vendor_label_support_url'), valor: web(v.support_url) },
  ]
  return (
    <FichaLateral titulo={t('alm88.proveedor')} cerrar={t('common.close')} tituloDeError={t('alm88.ficha_error')} onClose={onClose} consulta={consulta}>
      {v => <>
        <h3 className="ds-ficha__resumen"><EnlaceAFicha tipo="proveedor" id={v.id} codigo={v.code} nombre={v.name} /></h3>
        {onEditar && <div className="u-wrap-8"><Button size="sm" icon={<Pencil />} onClick={() => onEditar(v)}>{t('common.edit')}</Button></div>}
        <DatosDeFicha datos={datos(v)} />
        {v.notes && <SeccionDeFicha titulo={t('alm.vendor_label_notes')}><p className="almf-evento__motivo">{v.notes}</p></SeccionDeFicha>}
        <SeccionDeFicha titulo={t('alm88.contratos', { n: v.contracts.length })}>
          <ListaDeRecursos tipo="contrato" prefijo="contract_status" elementos={v.contracts.map(c => ({ id: c.id, nombre: c.title, estado: c.status }))} />
        </SeccionDeFicha>
        <SeccionDeFicha titulo={t('alm88.licencias', { n: v.licenses.length })}><ListaDeRecursos tipo="licencia" prefijo="license_status" elementos={licencias(v.licenses)} /></SeccionDeFicha>
      </>}
    </FichaLateral>
  )
}
