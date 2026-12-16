/**
 * Configuración → Finanzas → Cierre de periodos (PENDIENTE 54, docs/CIERRE_DE_PERIODOS.md).
 *
 * - Cerrar un mes por ámbito (imputaciones, gastos, facturas, ingresos): desde ese momento nada de ese mes se crea,
 *   cambia ni borra (solo el cobro de una factura).
 * - Reabrir se pide con motivo; la aprueba otra persona con `cierre.aprobar` (quien la pide no aprueba).
 * Periodos como AAAA-MM, reaperturas por código (RPE-0001) y personas por nombre: nunca ids.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock } from 'lucide-react'
import {
  Aviso, Button, EmptyState, Input, Section, Select, Spinner, StatusBadge, Tabla, type ColumnaTabla, type StatusBadgeKind,
} from '../../components/ui'
import { confirmar, pedirTexto } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { mesSinTerminar } from '../../utils/periodo'
import { cierreApi, type PeriodoCerrado, type ReaperturaDePeriodo } from '../../services/api/certificar'

const CLAVE = ['cierre-periodos']
const TONO: Record<ReaperturaDePeriodo['estado'], StatusBadgeKind> = { pendiente: 'info', aprobada: 'success', rechazada: 'neutral', caducada: 'neutral' }

function mesAnterior(): string {
  const d = new Date()
  d.setDate(1)
  d.setMonth(d.getMonth() - 1)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

export default function CierreDePeriodosSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE, queryFn: () => cierreApi.estado() })
  const [ambito, setAmbito] = useState('imputaciones')
  const [mes, setMes] = useState(mesAnterior())
  const recargar = () => qc.invalidateQueries({ queryKey: CLAVE })
  const accion = async (hacer: () => Promise<unknown>, ok = 'cierre.hecho') => {
    try { await hacer(); toast.success(t(ok)); recargar() } catch (e) { toast.error(extractErr(e, t('cierre.err'))) }
  }
  const cerrar = useMutation({
    mutationFn: () => { const [a, m] = mes.split('-').map(Number); return cierreApi.cerrar(ambito, a, m) },
    onSuccess: () => { toast.success(t('cierre.cerrado')); recargar() },
    onError: e => toast.error(extractErr(e, t('cierre.err'))),
  })

  const pedirCierre = async () => {
    const [a, m] = mes.split('-').map(Number)
    if (mesSinTerminar(a, m) && !await confirmar({ title: t('cierre.mes_sin_terminar_titulo', { periodo: mes }),
      message: t('cierre.mes_sin_terminar'), confirmLabel: t('cierre.cerrar_igualmente'), danger: true })) return
    cerrar.mutate()
  }

  if (q.isLoading) return <Spinner label={t('cierre.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('cierre.err'))}</Aviso>

  const pedir = async (p: PeriodoCerrado) => {
    const motivo = await pedirTexto({ title: t('cierre.reabrir_titulo', { ambito: t(`cierre.ambito_${p.ambito}`), periodo: p.periodo }),
      message: t('cierre.reabrir_d'), label: t('cierre.motivo'), required: true, multiline: true })
    if (motivo === null) return
    const [a, m] = p.periodo.split('-').map(Number)
    await accion(() => cierreApi.pedirReapertura(p.ambito, a, m, motivo), 'cierre.pedida')
  }
  const decidir = async (r: ReaperturaDePeriodo, aprobar: boolean) => {
    const comentario = await pedirTexto({ title: t(aprobar ? 'cierre.aprobar_titulo' : 'cierre.rechazar_titulo', { codigo: r.codigo }),
      message: t(aprobar ? 'cierre.aprobar_d' : 'cierre.rechazar_d'), label: t('cierre.comentario'), required: !aprobar, multiline: true })
    if (comentario === null) return
    await accion(() => aprobar ? cierreApi.aprobar(r.codigo, comentario) : cierreApi.rechazar(r.codigo, comentario))
  }

  const colPeriodos: ColumnaTabla<PeriodoCerrado>[] = [
    { key: 'periodo', label: t('cierre.col_periodo') },
    { key: 'ambito', label: t('cierre.col_ambito'), render: (_: never, p) => t(`cierre.ambito_${p.ambito}`) },
    { key: 'cerrado', label: t('cierre.col_cerrado'), render: (_: never, p) =>
      <span>{p.cerrado_por ?? '—'}<br /><span className="u-text2-sm">{fmtDateTime(p.cerrado_el)}</span></span> },
    { key: 'acciones', label: t('cierre.col_acciones'), render: (_: never, p) =>
      <Button size="sm" variant="secondary" onClick={() => { void pedir(p) }}>{t('cierre.pedir_reapertura')}</Button> },
  ]
  const colReaperturas: ColumnaTabla<ReaperturaDePeriodo>[] = [
    { key: 'codigo', label: t('cierre.col_codigo') },
    { key: 'que', label: t('cierre.col_periodo'), render: (_: never, r) =>
      <span>{`${t(`cierre.ambito_${r.ambito}`)} ${r.periodo}`}<br /><span className="u-text2-sm">{r.motivo}</span></span> },
    { key: 'pedida', label: t('cierre.col_pedida'), render: (_: never, r) =>
      <span>{r.pedida_por ?? '—'}<br /><span className="u-text2-sm">{fmtDateTime(r.pedida_el)}</span></span> },
    { key: 'estado', label: t('cierre.col_estado'), render: (_: never, r) => <StatusBadge kind={TONO[r.estado]}>{t(`cierre.estado_${r.estado}`)}</StatusBadge> },
    { key: 'acciones', label: t('cierre.col_acciones'), render: (_: never, r) => d.puede_aprobar && !r.es_mia && r.estado === 'pendiente' ? (
      <div className="u-row-6">
        <Button size="sm" onClick={() => { void decidir(r, true) }}>{t('cierre.aprobar')}</Button>
        <Button size="sm" variant="secondary" onClick={() => { void decidir(r, false) }}>{t('cierre.rechazar')}</Button>
      </div>) : (r.decidida_por ?? '—') },
  ]

  return (
    <div className="u-stack-16">
      <Aviso tono="info">{t('cierre.explicacion')}</Aviso>
      <Section title={t('cierre.cerrar_titulo')}>
        <div className="u-row-10">
          <Select label={t('cierre.col_ambito')} value={ambito} onChange={e => setAmbito(e.target.value)}
            options={d.ambitos.map(a => ({ value: a, label: t(`cierre.ambito_${a}`) }))} />
          <Input label={t('cierre.col_periodo')} type="month" value={mes} onChange={e => setMes(e.target.value)} />
        </div>
        <div><Button icon={<Lock />} loading={cerrar.isPending} disabled={!mes} onClick={() => { void pedirCierre() }}>{t('cierre.cerrar')}</Button></div>
      </Section>
      <Section title={t('cierre.cerrados')}>
        {d.periodos.length === 0 ? <EmptyState compacto title={t('cierre.sin_cerrados')} />
          : <Tabla etiqueta={t('cierre.cerrados')} columnas={colPeriodos} filas={d.periodos} />}
      </Section>
      <Section title={t('cierre.reaperturas')}>
        {d.reaperturas.length === 0 ? <EmptyState compacto title={t('cierre.sin_reaperturas')} />
          : <Tabla etiqueta={t('cierre.reaperturas')} columnas={colReaperturas} filas={d.reaperturas} />}
      </Section>
    </div>
  )
}
