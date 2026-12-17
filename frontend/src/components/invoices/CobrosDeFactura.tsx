/**
 * Cobros de una factura (PENDIENTE 74, docs/FACTURACION_COBROS.md).
 *
 * Dentro de la ficha de la factura: lo cobrado, el saldo y el estado de cobro (pendiente, parcial, cobrada o
 * vencida), la lista de cobros con su conciliación bancaria y el alta de un cobro total o parcial. Solo piezas
 * del kit (KpiCard, Tabla, FormField/Input/Select/DateInput en `.ui-rejilla-campos`, StatusBadge) y tokens.
 * Nunca identificadores: las personas salen por nombre y los cobros por fecha, importe y referencia.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Banknote, CheckCircle2, Hourglass, Landmark, Plus, Trash2, Undo2 } from 'lucide-react'
import { COBROS, type FuenteDeCobros } from './fuentesDeCobros'
import type { Cobro, CobrosDeFactura as Datos, EstadoDeCobro, MedioDeCobro, NuevoCobro } from '../../services/api/tipos-finanzas'
import { Button, IconButton, Input, KpiCard, Section, Select, Spinner, StatusBadge, Tabla, useErroresDeCampo } from '../ui'
import type { ColumnaTabla, StatusBadgeKind } from '../ui'
import DateInput from '../ui/DateInput'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { extractErr, fmtDate, formatearMoneda } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

export const MEDIOS_DE_COBRO: MedioDeCobro[] = ['transferencia', 'domiciliacion', 'tarjeta', 'pasarela', 'cheque', 'efectivo', 'compensacion', 'otro']
export const TONO_DE_COBRO: Record<EstadoDeCobro, StatusBadgeKind> = { pendiente: 'info', parcial: 'warning', cobrada: 'success', vencida: 'danger' }

const hoy = () => new Date().toISOString().slice(0, 10)

/** `fuente`: cobros de una factura nuestra (por defecto) o pagos de una recibida (`pagosDeProveedor`). */
export default function CobrosDeFactura({ id, onCambio, fuente = COBROS }: { id: string; onCambio: () => void; fuente?: FuenteDeCobros }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const { data, isLoading } = useQuery<Datos>({ queryKey: [fuente.clave, id], queryFn: () => fuente.listar(id) })
  // PENDIENTE 85: en una rectificativa el dinero va al cliente; se enseña y se escribe en positivo.
  const textos = data?.devolucion ? 'devoluciones85' : fuente.textos
  const tt = (clave: string, p?: Record<string, string | number>) => t(`${textos}.${clave}`, p)
  const [abierto, setAbierto] = useState(false)
  const [form, setForm] = useState({ importe: '', fecha: hoy(), medio: 'transferencia' as MedioDeCobro, referencia: '', nota: '' })
  useEffect(() => { if (data && !abierto) setForm(f => ({ ...f, importe: String(Math.abs(data.saldo) || '') })) }, [data, abierto])

  const listo = (d: Datos) => { qc.setQueryData([fuente.clave, id], d); onCambio() }
  const registrar = useMutation({
    mutationFn: (d: NuevoCobro) => fuente.registrar(id, d),
    onMutate: () => campos.limpiar(),
    onSuccess: d => { listo(d); setAbierto(false); setForm({ importe: '', fecha: hoy(), medio: 'transferencia', referencia: '', nota: '' }); toast.success(tt('registrado')) },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const conciliar = useMutation({
    mutationFn: ({ c, valor }: { c: Cobro; valor: boolean }) => fuente.conciliar(id, c.id, valor),
    onSuccess: listo,
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const quitar = (c: Cobro) => openConfirmGlobal({
    title: tt('quitar_titulo'), message: tt('quitar_msg', { fecha: fmtDate(c.fecha), importe: formatearMoneda(Math.abs(c.importe), c.moneda) }),
    confirmLabel: t('cobros.quitar'), danger: true,
    onConfirm: async () => {
      try { listo(await fuente.quitar(id, c.id)); toast.success(tt('quitado')) }
      catch (e) { toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) }
    },
  })

  if (isLoading || !data) return <Spinner />
  const moneda = data.moneda || 'EUR'
  const dinero = (n: number) => formatearMoneda(data.devolucion ? Math.abs(n) : n, moneda)
  const columnas: Array<ColumnaTabla<Cobro>> = [
    { key: 'fecha', label: t('cobros.fecha'), render: (_v, c) => fmtDate(c.fecha) },
    { key: 'importe', label: t('cobros.importe'), alinear: 'derecha', render: (_v, c) => dinero(c.importe) },
    { key: 'medio', label: t('cobros.medio'), render: (_v, c) => t(`cobros.medio_${c.medio}`) },
    { key: 'referencia', label: t('cobros.referencia'), render: (_v, c) => c.factura_relacionada_id
      ? <EnlaceAFicha tipo="factura" id={c.factura_relacionada_id} nombre={c.referencia} /> : c.referencia || '—' },
    { key: 'registrado_por', label: t('cobros.registrado_por'), render: (_v, c) => c.registrado_por || t('cobros.sistema') },
    { key: 'conciliado', label: t('cobros.conciliacion'), render: (_v, c) => c.factura_relacionada_id ? '—' : c.conciliado
      ? <StatusBadge kind="success" caps={false} title={c.conciliado_por ? t('cobros.conciliado_por', { quien: c.conciliado_por, fecha: fmtDate(c.conciliado_en ?? '') }) : undefined}>{t('cobros.conciliado')}</StatusBadge>
      : <StatusBadge kind="neutral" caps={false}>{t('cobros.sin_conciliar')}</StatusBadge> },
    { key: 'acciones', label: <span className="u-sr-only">{t('cobros.acciones')}</span>, alinear: 'derecha', render: (_v, c) => c.factura_relacionada_id ? null : (
      <span className="u-row-6">
        <Button size="sm" variant="ghost" icon={c.conciliado ? <Undo2 /> : <Landmark />} loading={conciliar.isPending && conciliar.variables?.c.id === c.id}
          onClick={() => conciliar.mutate({ c, valor: !c.conciliado })}>{c.conciliado ? t('cobros.desconciliar') : t('cobros.conciliar')}</Button>
        {!c.conciliado && <IconButton variante="caja" tono="peligro" ariaLabel={t('cobros.quitar')} onClick={() => quitar(c)}><Trash2 /></IconButton>}
      </span>) },
  ]
  const estado = data.estado_cobro
  return (
    <Section title={tt('titulo')}
      actions={data.cobrable && !abierto ? <Button icon={<Plus />} onClick={() => setAbierto(true)}>{tt('registrar')}</Button> : null}>
      <div className="ds-grid-stats">
        <KpiCard icon={<Banknote />} label={t('cobros.total')} value={dinero(data.total)} />
        <KpiCard icon={<CheckCircle2 />} label={tt('cobrado')} value={dinero(data.cobrado)} />
        <KpiCard icon={<Hourglass />} label={data.devolucion ? tt('saldo') : t('cobros.saldo')} value={dinero(data.saldo)} warning={data.saldo !== 0 && estado !== 'vencida'} danger={estado === 'vencida'}
          sub={estado ? <StatusBadge kind={TONO_DE_COBRO[estado]} caps={false}>{data.devolucion ? tt(`estado_${estado}`) : t(`cobros.estado_${estado}`)}</StatusBadge> : undefined} />
      </div>
      {abierto && (
        <form className="ds-stack-sm" onSubmit={e => { e.preventDefault(); registrar.mutate({ importe: Number(form.importe), fecha: form.fecha, medio: form.medio, referencia: form.referencia || undefined, nota: form.nota || undefined }) }}>
          <div className="ui-rejilla-campos">
            <Input label={t('cobros.importe')} type="number" required value={form.importe} error={campos.de('importe')}
              hint={t('cobros.saldo_pendiente', { saldo: dinero(data.saldo) })} onChange={e => setForm(f => ({ ...f, importe: e.target.value }))} />
            <DateInput label={t('cobros.fecha')} required value={form.fecha} error={campos.de('fecha')} onChange={e => setForm(f => ({ ...f, fecha: e.target.value }))} />
            <Select label={t('cobros.medio')} placeholder={false} value={form.medio} error={campos.de('medio')} onChange={e => setForm(f => ({ ...f, medio: e.target.value as MedioDeCobro }))}>
              {MEDIOS_DE_COBRO.map(m => <option key={m} value={m}>{t(`cobros.medio_${m}`)}</option>)}
            </Select>
            <Input label={t('cobros.referencia')} value={form.referencia} error={campos.de('referencia')} onChange={e => setForm(f => ({ ...f, referencia: e.target.value }))} />
            <Input label={t('cobros.nota')} value={form.nota} error={campos.de('nota')} className="ui-rejilla-campos__ancho" onChange={e => setForm(f => ({ ...f, nota: e.target.value }))} />
          </div>
          <div className="u-row-6">
            <Button type="submit" loading={registrar.isPending} disabled={!(Number(form.importe) > 0)}>{tt('guardar')}</Button>
            <Button variant="secondary" onClick={() => { setAbierto(false); campos.limpiar() }}>{t('invoices.cancel')}</Button>
          </div>
        </form>
      )}
      <Tabla columnas={columnas} filas={data.cobros} etiqueta={tt('titulo')} densidad="compacta"
        vacio={{ icono: <Banknote />, titulo: tt('vacio'), descripcion: data.cobrable ? tt('vacio_desc') : undefined }} />
    </Section>
  )
}
