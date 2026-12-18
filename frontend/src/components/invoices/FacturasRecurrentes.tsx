/**
 * Facturas recurrentes (PENDIENTE 90): pestaña de Facturación.
 *
 * Lista de plantillas (cliente, proyecto con código y nombre, importe con su moneda, cada cuánto, próxima emisión y si
 * está activa) en una sola consulta; alta y edición en un Modal; activar o pausar; borrar con confirmación. Las
 * frecuencias y las monedas las da el servidor (`/bookings/recurring/options`). Sin `facturacion.gestionar` no hay
 * botones ni se pide nada.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pause, Pencil, Play, Plus, Repeat, Trash2 } from 'lucide-react'
import { clientsApi, recurringInvoicesApi, unwrapList } from '../../services/api'
import type { DatosDeRecurrente, FacturaRecurrente } from '../../services/api/tipos-finanzas'
import {
  Button, ClientSelect, EmptyState, FormField, IconButton, Input, Modal, PieDeModal, ProjectSelect, Select, Spinner,
  StatusBadge, Switch, Tabla, Textarea, Toolbar, useErroresDeCampo, type ColumnaTabla,
} from '../ui'
import DateInput from '../ui/DateInput'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { openConfirmGlobal } from '../../context/ConfirmContext'
import { usePermiso } from '../../permisos/usePermiso'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { extractErr, fmtDate } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { STALE_5_MIN_MS } from '../../constants/timings'

const CLAVE = ['facturas-recurrentes'] as const

interface ClienteLigero { id: string | number; name?: string }

interface Formulario {
  name: string
  project_id: string
  client_id: string
  client_name: string
  client_email: string
  frequency: string
  next_date: string
  end_date: string
  amount: string
  tax_rate: string
  currency: string
  payment_terms_days: string
  description: string
  is_active: boolean
}

function formularioDe(r: FacturaRecurrente | null, clientes: ClienteLigero[], defecto: { frecuencia: string; moneda: string; iva: number }): Formulario {
  return {
    name: r?.name ?? '',
    project_id: r?.project_id ?? '',
    client_id: r?.client_name ? String(clientes.find(c => c.name === r.client_name)?.id ?? '') : '',
    client_name: r?.client_name ?? '',
    client_email: r?.client_email ?? '',
    frequency: r?.frequency ?? defecto.frecuencia,
    next_date: r?.next_date ?? '',
    end_date: r?.end_date ?? '',
    amount: r ? String(r.amount) : '',
    tax_rate: String(r?.tax_rate ?? defecto.iva),
    currency: r?.currency ?? defecto.moneda,
    payment_terms_days: String(r?.payment_terms_days ?? 30),
    description: r?.description ?? '',
    is_active: r?.is_active ?? true,
  }
}

function datosDe(f: Formulario): DatosDeRecurrente {
  return {
    name: f.name.trim(), project_id: f.project_id || null, frequency: f.frequency, next_date: f.next_date,
    end_date: f.end_date || null, client_name: f.client_name || null, client_email: f.client_email.trim() || null,
    amount: Number(f.amount), tax_rate: Number(f.tax_rate), currency: f.currency,
    description: f.description.trim() || null, payment_terms_days: Number(f.payment_terms_days), is_active: f.is_active,
  }
}

export default function FacturasRecurrentes() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const fmtMoneda = useFormatoMoneda()
  const puede = usePermiso('facturacion.gestionar')
  const campos = useErroresDeCampo()
  const [editando, setEditando] = useState<FacturaRecurrente | 'nueva' | null>(null)
  const [form, setForm] = useState<Formulario | null>(null)

  const { data: filas = [], isLoading } = useQuery({
    queryKey: CLAVE, enabled: puede,
    queryFn: () => recurringInvoicesApi.list().then(r => unwrapList(r) as FacturaRecurrente[]),
  })
  const { data: opciones } = useQuery({
    queryKey: [...CLAVE, 'opciones'], enabled: puede, staleTime: STALE_5_MIN_MS,
    queryFn: () => recurringInvoicesApi.opciones().then(r => r.data),
  })
  const { data: clientes = [] } = useQuery({
    queryKey: ['clients'], enabled: puede && editando !== null,
    queryFn: () => clientsApi.list().then(unwrapList) as Promise<ClienteLigero[]>,
  })

  const etiquetaDeFrecuencia = (f: string) => t(`facturas_recurrentes.freq_${f}`)
  const cerrar = () => { setEditando(null); setForm(null); campos.limpiar() }
  const abrir = (r: FacturaRecurrente | null) => {
    campos.limpiar()
    setEditando(r ?? 'nueva')
    setForm(formularioDe(r, clientes, {
      frecuencia: opciones?.frequencies.includes('monthly') ? 'monthly' : (opciones?.frequencies[0] ?? ''),
      moneda: opciones?.default_currency ?? fmtMoneda.moneda, iva: opciones?.default_tax_rate ?? 0,
    }))
  }
  const cambiar = (k: keyof Formulario, v: string | boolean) => { campos.limpiar(k); setForm(f => (f ? { ...f, [k]: v } : f)) }
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVE })

  const guardar = useMutation({
    mutationFn: (f: Formulario) => (editando && editando !== 'nueva'
      ? recurringInvoicesApi.update(editando.id, datosDe(f)) : recurringInvoicesApi.create(datosDe(f))),
    onMutate: () => campos.limpiar(),
    onSuccess: () => { refrescar(); toast.success(t('facturas_recurrentes.guardada')); cerrar() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  const activar = useMutation({
    mutationFn: (r: FacturaRecurrente) => recurringInvoicesApi.update(r.id, { is_active: !r.is_active }),
    onSuccess: refrescar,
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const borrar = useMutation({
    mutationFn: (r: FacturaRecurrente) => recurringInvoicesApi.remove(r.id),
    onSuccess: () => { refrescar(); toast.success(t('facturas_recurrentes.borrada')) },
    onError: (e: unknown) => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const pedirBorrar = (r: FacturaRecurrente) => openConfirmGlobal({
    title: t('facturas_recurrentes.borrar_titulo'), message: t('facturas_recurrentes.borrar_msg', { nombre: r.name }),
    confirmLabel: t('common.delete'), danger: true, onConfirm: () => borrar.mutate(r),
  })

  const columnas: ColumnaTabla<FacturaRecurrente>[] = [
    { key: 'name', label: t('facturas_recurrentes.nombre'), sortable: true },
    { key: 'client_name', label: t('facturas_recurrentes.cliente'), sortable: true, render: (_v, r) => r.client_name || '—' },
    {
      key: 'project_code', label: t('facturas_recurrentes.proyecto'), sortable: true,
      render: (_v, r) => (r.project_id ? <EnlaceAFicha tipo="proyecto" id={r.project_id} codigo={r.project_code} nombre={r.project_name} /> : '—'),
    },
    { key: 'amount', label: t('facturas_recurrentes.importe'), sortable: true, alinear: 'derecha', sinSalto: true,
      render: (_v, r) => fmtMoneda(r.amount, { moneda: r.currency }) },
    { key: 'frequency', label: t('facturas_recurrentes.frecuencia'), sortable: true, render: (_v, r) => etiquetaDeFrecuencia(r.frequency) },
    { key: 'next_date', label: t('facturas_recurrentes.proxima'), sortable: true, sinSalto: true, render: (_v, r) => (r.next_date ? fmtDate(r.next_date) : '—') },
    { key: 'is_active', label: t('facturas_recurrentes.estado'), sortable: true,
      render: (_v, r) => <StatusBadge kind={r.is_active ? 'success' : 'neutral'} caps={false}>{t(r.is_active ? 'facturas_recurrentes.activa' : 'facturas_recurrentes.pausada')}</StatusBadge> },
    ...(puede ? [{
      key: 'acciones', label: t('facturas_recurrentes.acciones'), sortable: false,
      render: (_v: never, r: FacturaRecurrente) => (
        <span className="u-row-6">
          <IconButton ariaLabel={t('facturas_recurrentes.editar_x', { nombre: r.name })} onClick={() => abrir(r)}><Pencil size={14} /></IconButton>
          <IconButton ariaLabel={t(r.is_active ? 'facturas_recurrentes.pausar_x' : 'facturas_recurrentes.activar_x', { nombre: r.name })}
            onClick={() => activar.mutate(r)} disabled={activar.isPending}>{r.is_active ? <Pause size={14} /> : <Play size={14} />}</IconButton>
          <IconButton ariaLabel={t('facturas_recurrentes.borrar_x', { nombre: r.name })} onClick={() => pedirBorrar(r)}><Trash2 size={14} /></IconButton>
        </span>
      ),
    } as ColumnaTabla<FacturaRecurrente>] : []),
  ]

  const nueva = puede ? <Button icon={<Plus />} onClick={() => abrir(null)}>{t('facturas_recurrentes.nueva')}</Button> : null
  const listo = form && form.name.trim() && form.next_date && Number(form.amount) > 0 && form.frequency && form.currency

  return (
    <>
      {filas.length > 0 && nueva && <Toolbar right={nueva} />}
      {puede && isLoading ? <Spinner /> : filas.length === 0 ? (
        <EmptyState icon={<Repeat />} title={t('facturas_recurrentes.vacio_titulo')} description={t('facturas_recurrentes.vacio_desc')} action={nueva} />
      ) : (
        <Tabla columnas={columnas} filas={filas} etiqueta={t('facturas_recurrentes.titulo')} ordenable
          ordenInicial={{ col: 'next_date', dir: 'asc' }} />
      )}

      {editando && form && (
        <Modal open size="lg" onClose={cerrar}
          title={editando === 'nueva' ? t('facturas_recurrentes.nueva') : t('facturas_recurrentes.editar_titulo')}
          footer={<PieDeModal>
            <Button variant="secondary" onClick={cerrar}>{t('common.cancel')}</Button>
            <Button onClick={() => guardar.mutate(form)} loading={guardar.isPending} disabled={!listo}>{t('common.save')}</Button>
          </PieDeModal>}>
          <div className="ui-rejilla-campos">
            <Input label={t('facturas_recurrentes.nombre')} required value={form.name} error={campos.de('name')}
              onChange={e => cambiar('name', e.target.value)} />
            <FormField label={t('facturas_recurrentes.proyecto')} error={campos.de('project_id')}>
              <ProjectSelect value={form.project_id} onChange={(id, p) => {
                cambiar('project_id', id)
                // El cliente del proyecto, si aún no hay uno elegido (la lista de proyectos trae `client_id`).
                const delProyecto = (p as { client_id?: string | null } | null)?.client_id
                const cliente = delProyecto ? clientes.find(c => String(c.id) === String(delProyecto)) : undefined
                if (cliente && !form.client_id) setForm(f => (f ? { ...f, client_id: String(cliente.id), client_name: cliente.name ?? '' } : f))
              }} />
            </FormField>
            <FormField label={t('facturas_recurrentes.cliente')} error={campos.de('client_name')}>
              <ClientSelect value={form.client_id} onChange={(id, c) => setForm(f => (f ? { ...f, client_id: id, client_name: c?.name ?? '' } : f))} />
            </FormField>
            <Input label={t('facturas_recurrentes.email')} type="email" value={form.client_email} error={campos.de('client_email')}
              onChange={e => cambiar('client_email', e.target.value)} />
            <Input label={t('facturas_recurrentes.importe')} required type="number" min={0} step="0.01" value={form.amount}
              error={campos.de('amount')} onChange={e => cambiar('amount', e.target.value)} />
            <Select label={t('facturas_recurrentes.moneda')} placeholder={false} value={form.currency} error={campos.de('currency')}
              onChange={e => cambiar('currency', e.target.value)}
              options={(opciones?.currencies ?? [form.currency]).map(m => ({ value: m, label: m }))} />
            <Input label={t('facturas_recurrentes.iva')} type="number" min={0} max={100} step="0.01" value={form.tax_rate}
              error={campos.de('tax_rate')} onChange={e => cambiar('tax_rate', e.target.value)} />
            <Select label={t('facturas_recurrentes.frecuencia')} placeholder={false} value={form.frequency} error={campos.de('frequency')}
              onChange={e => cambiar('frequency', e.target.value)}
              options={(opciones?.frequencies ?? []).map(f => ({ value: f, label: etiquetaDeFrecuencia(f) }))} />
            <DateInput label={t('facturas_recurrentes.proxima')} required value={form.next_date} error={campos.de('next_date')}
              onChange={e => cambiar('next_date', e.target.value)} />
            <DateInput label={t('facturas_recurrentes.fin')} value={form.end_date} error={campos.de('end_date')}
              onChange={e => cambiar('end_date', e.target.value)} />
            <Input label={t('facturas_recurrentes.plazo')} type="number" min={0} value={form.payment_terms_days}
              error={campos.de('payment_terms_days')} onChange={e => cambiar('payment_terms_days', e.target.value)} />
            <Switch label={t('facturas_recurrentes.activa')} checked={form.is_active} onChange={v => cambiar('is_active', v)} />
          </div>
          <Textarea label={t('facturas_recurrentes.concepto')} value={form.description} error={campos.de('description')}
            onChange={e => cambiar('description', e.target.value)} />
        </Modal>
      )}
    </>
  )
}
