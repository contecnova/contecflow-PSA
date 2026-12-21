/** Importaciones hechas: cada una se abre con su recuento y las filas que no entraron (`integraciones.importar`). */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { History } from 'lucide-react'
import { Cargando, DatosDeFicha, EmptyState, Modal, Pulsable, StatusBadge, TablaSimple } from '../ui'
import Pagination from '../ui/Pagination'
import type { StatusBadgeKind } from '../ui/StatusBadge'
import { importApi } from '../../services/api'
import type { TrabajoDeImportacion } from '../../services/api/tipos-plataforma'
import { SMALL_PAGE_SIZE } from '../../constants/pagination'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { fmtDateTime } from '../../utils/helpers'

const ESTADOS: Record<string, StatusBadgeKind> = { completed: 'success', partial: 'warning', failed: 'danger' }

export default function HistorialDeImportaciones({ entidades }: { entidades: Record<string, string> }) {
  const t = useAppT()
  const [page, setPage] = useState(1)
  const [abierto, setAbierto] = useState<TrabajoDeImportacion | null>(null)
  const { data, isLoading } = useQuery({
    queryKey: ['import-jobs', page],
    queryFn: () => importApi.jobs({ page, page_size: SMALL_PAGE_SIZE }).then(r => ({
      items: r.data,
      total: Number(r.headers?.['x-total-count'] ?? r.data.length),
    })),
    placeholderData: previo => previo,
  })
  const trabajos = data?.items ?? []
  const total = data?.total ?? 0
  const entidad = (j: TrabajoDeImportacion) => entidades[j.entity_type] || j.entity_type
  const estado = (j: TrabajoDeImportacion) => <StatusBadge kind={ESTADOS[j.status ?? ''] ?? 'neutral'} caps={false}>{etiquetaCodigo(t, 'import_data.estado', j.status)}</StatusBadge>
  return (
    <div className="ds-card ds-card--plano import-page-historial">
      <div className="impt-box-11">{t('import_data.import_history')}</div>
      {isLoading ? <Cargando compacto /> : trabajos.length === 0 ? <EmptyState icon={<History />} title={t('import_data.no_imports')} /> : trabajos.map(j => (
        <Pulsable key={j.id} className="impt-grid-3" onClick={() => setAbierto(j)}>
          {estado(j)}
          <div className="u-min0">
            <div className="impt-box-13">{entidad(j)}</div>
            <div className="u-text3-xs impt-corta">{j.filename} · {fmtDateTime(j.started_at)}</div>
          </div>
          <span className="impt-label-2">{j.succeeded}/{j.total_rows}</span>
          <span className="impt-label-3">{j.failed_rows > 0 ? t('import_data.con_errores', { n: j.failed_rows }) : ''}</span>
        </Pulsable>
      ))}
      <Pagination page={page} totalPages={Math.max(1, Math.ceil(total / SMALL_PAGE_SIZE))} onChange={setPage} total={total} pageSize={SMALL_PAGE_SIZE} />
      {abierto && <FichaDeImportacion trabajo={abierto} entidad={entidad(abierto)} estado={estado(abierto)} onClose={() => setAbierto(null)} />}
    </div>
  )
}

function FichaDeImportacion({ trabajo: j, entidad, estado, onClose }: { trabajo: TrabajoDeImportacion; entidad: string; estado: JSX.Element; onClose: () => void }) {
  const t = useAppT()
  const fallos = j.errors ?? []
  return (
    <Modal open size="lg" title={j.filename || entidad} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'que', etiqueta: t('import_data.que_se_importo'), valor: entidad },
          { clave: 'estado', etiqueta: t('common.status'), valor: estado },
          { clave: 'inicio', etiqueta: t('import_data.empezo'), valor: fmtDateTime(j.started_at) },
          { clave: 'fin', etiqueta: t('import_data.termino'), valor: j.completed_at ? fmtDateTime(j.completed_at) : '—' },
          { clave: 'total', etiqueta: t('import_data.total'), valor: String(j.total_rows) },
          { clave: 'bien', etiqueta: t('import_data.imported'), valor: String(j.succeeded) },
          { clave: 'mal', etiqueta: t('import_data.errors'), valor: String(j.failed_rows) },
        ]} />
        {fallos.length > 0 && (
          <TablaSimple claseTabla="u-table-sm">
            <thead><tr><th scope="col">{t('import_data.row')}</th><th scope="col">{t('import_data.columna')}</th><th scope="col">{t('import_data.motivo')}</th></tr></thead>
            <tbody>{fallos.map((e, i) => <tr key={i}><td>{e.row ?? '—'}</td><td>{e.field ?? '—'}</td><td className="u-prewrap">{e.error}</td></tr>)}</tbody>
          </TablaSimple>
        )}
        {j.failed_rows > fallos.length && (
          <p className="u-text2-sm">{fallos.length ? t('import_data.primeras_filas', { n: fallos.length, total: j.failed_rows }) : t('import_data.sin_detalle_de_filas')}</p>
        )}
      </div>
    </Modal>
  )
}
