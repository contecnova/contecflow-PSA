/** Un paquete de trabajo entero: proyecto, fechas, alcance, criterios de aceptación y las tareas externalizadas. */
import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Aviso, DatosDeFicha, EmptyState, EstadoDeError, SeccionDeFicha, Spinner } from '../../components/ui'
import StatusBadge from '../../components/ui/StatusBadge'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import MarcoDeFicha from '../../components/fichas/MarcoDeFicha'
import { proveedoresApi } from '../../services/api/proveedores'
import type { PaqueteDeTrabajo } from '../../services/api/tipos-proveedores'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { fmtDate, fmtNumber } from '../../utils/helpers'
import { TONO_PAQUETE } from './logica'
import { etiquetaDe, useT } from './comunes'

export default function FichaDePaquete({ paquete: w, acciones, onClose }: { paquete: PaqueteDeTrabajo; acciones?: ReactNode; onClose: () => void }) {
  const t = useT()
  const fmtMoneda = useFormatoMoneda()
  const q = useQuery({
    queryKey: ['suppliers', 'by-project', w.project_id],
    queryFn: () => proveedoresApi.externalizadoDelProyecto(w.project_id).then(r => r.data),
  })
  const tareas = (q.data?.tasks ?? []).filter(x => x.supplier_work_package_id === w.id)
  return (
    <MarcoDeFicha titulo={w.title} onClose={onClose} acciones={acciones}>
      <DatosDeFicha datos={[
        { clave: 'estado', etiqueta: t('subcontractors.col_estado'), valor: <StatusBadge kind={TONO_PAQUETE[w.status] || 'neutral'} caps={false}>{etiquetaDe(t, 'paquete_estado_', w.status)}</StatusBadge> },
        { clave: 'proyecto', etiqueta: t('subcontractors.col_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={w.project_id} nombre={w.project_name} /> },
        { clave: 'alcance', etiqueta: t('prov88.alcance'), valor: etiquetaDe(t, 'alcance_', w.scope_type) },
        { clave: 'fechas', etiqueta: t('prov88.fechas_previstas'), valor: w.planned_start || w.planned_end ? `${fmtDate(w.planned_start)} – ${fmtDate(w.planned_end)}` : '—' },
        { clave: 'precio', etiqueta: t('prov88.precio'), valor: w.price != null ? fmtMoneda(w.price, { moneda: w.currency }) : '—' },
        { clave: 'avance', etiqueta: t('proveedores.avance_pct'), valor: w.progress_pct != null ? `${fmtNumber(w.progress_pct, 0)}%` : '—' },
        { clave: 'entregado', etiqueta: t('prov88.entregado'), valor: w.delivered_at ? fmtDate(w.delivered_at) : '—' },
        { clave: 'aceptado', etiqueta: t('prov88.aceptado'), valor: w.accepted_at ? fmtDate(w.accepted_at) : '—' },
      ]} />
      {w.status === 'rejected' && w.rejection_reason && <Aviso tono="peligro">{w.rejection_reason}</Aviso>}
      {w.description && <SeccionDeFicha titulo={t('subcontractors.descripcion')}><p className="u-sm u-prewrap">{w.description}</p></SeccionDeFicha>}
      <SeccionDeFicha titulo={t('proveedores.criterios_aceptacion')}><p className="u-sm u-prewrap">{w.acceptance_criteria || '—'}</p></SeccionDeFicha>
      <SeccionDeFicha titulo={t('prov88.tareas')}>
        {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => void q.refetch()} />
          : tareas.length === 0 ? <EmptyState compacto title={t('prov88.sin_tareas')} /> : (
            <ul className="u-stack-8">{tareas.map(x => <li key={x.id}><EnlaceAFicha tipo="tarea" id={x.id} codigo={x.code} nombre={x.title} /></li>)}</ul>
          )}
      </SeccionDeFicha>
    </MarcoDeFicha>
  )
}
