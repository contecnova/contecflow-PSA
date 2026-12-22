/**
 * Historial de importaciones (PENDIENTE 99, `integraciones.importar`): cada importación desde Excel confirmada (o que
 * no entró) con qué se importó, cuándo, quién, qué se dio de alta y las filas con errores. También los trabajos
 * antiguos de la importación CSV retirada (su tipo llega en inglés). Nunca enseña identificadores.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { History } from 'lucide-react'
import { DatosDeFicha, Modal, Section, StatusBadge, Tabla, TablaSimple, type ColumnaTabla } from '../ui'
import Pagination from '../ui/Pagination'
import type { StatusBadgeKind } from '../ui/StatusBadge'
import { importarApi, type ErrorDeTrabajo, type TrabajoDeImportacion } from '../../services/api/importar'
import { SMALL_PAGE_SIZE } from '../../constants/pagination'
import { useAppT } from '../../i18n/AppLangContext'
import { etiquetaCodigo } from '../../i18n/etiquetaCodigo'
import { fmtDateTime } from '../../utils/helpers'

type Traductor = ReturnType<typeof useAppT>

const ESTADOS: Record<string, StatusBadgeKind> = { completed: 'success', partial: 'warning', failed: 'danger' }

/** Tipo del trabajo → su rótulo (`importar.tipo_*`). Los de la importación CSV antigua llegan en inglés. */
const TIPO: Record<string, string> = {
  clientes: 'clientes', personas: 'personas', proyectos: 'proyectos', cmdb: 'cmdb', imputaciones: 'imputaciones',
  gastos: 'gastos', projects: 'proyectos', tasks: 'tareas', users: 'personas', imputations: 'imputaciones',
  expenses: 'gastos',
}

export function rotuloDeTipo(t: Traductor, tipo: string): string {
  return TIPO[tipo] ? t(`importar.tipo_${TIPO[tipo]}`) : '—'
}

/** «Clientes: 3 · Contactos: 5»; los trabajos antiguos no traen el desglose: «3 de 10». */
export function resumenDeAltas(t: Traductor, j: TrabajoDeImportacion): string {
  const partes = Object.entries(j.creados ?? {}).map(([que, n]) => t(`importar.creados_${que}`, { n }))
  return partes.length ? partes.join(' · ') : t('importar.historial_n_de_total', { n: j.succeeded, total: j.total_rows })
}

/** El motivo traducido por su código; el texto guardado si no hay código (trabajos antiguos). */
export function motivoDeError(t: Traductor, e: ErrorDeTrabajo): string {
  return e.code ? t(`err_srv.${e.code}`, e.params) : e.error
}

function Estado({ trabajo }: { trabajo: TrabajoDeImportacion }) {
  const t = useAppT()
  return (
    <StatusBadge kind={ESTADOS[trabajo.status] ?? 'neutral'} caps={false}>
      {etiquetaCodigo(t, 'importar.estado_trabajo', trabajo.status)}
    </StatusBadge>
  )
}

function columnasDelHistorial(t: Traductor): ColumnaTabla<TrabajoDeImportacion>[] {
  return [
    { key: 'status', label: t('importar.col_estado'), sinSalto: true, render: (_v, j) => <Estado trabajo={j} /> },
    { key: 'entity_type', label: t('importar.col_que'), render: (_v, j) => rotuloDeTipo(t, j.entity_type) },
    { key: 'started_at', label: t('importar.historial_cuando'), sinSalto: true, render: (_v, j) => fmtDateTime(j.started_at) },
    { key: 'created_by_name', label: t('importar.historial_quien'), render: (_v, j) => j.created_by_name || '—' },
    { key: 'creados', label: t('importar.historial_altas'), render: (_v, j) => resumenDeAltas(t, j) },
    {
      key: 'failed_rows', label: t('importar.historial_errores'), alinear: 'derecha',
      render: (_v, j) => (j.failed_rows > 0 ? t('importar.n_con_errores', { n: j.failed_rows }) : '—'),
    },
  ]
}

export default function HistorialDeImportaciones() {
  const t = useAppT()
  const [page, setPage] = useState(1)
  const [abierto, setAbierto] = useState<TrabajoDeImportacion | null>(null)
  const { data, isLoading } = useQuery({
    queryKey: ['import-jobs', page],
    queryFn: () => importarApi.historial({ page, page_size: SMALL_PAGE_SIZE }),
    placeholderData: previo => previo,
  })
  const total = data?.total ?? 0
  return (
    <Section title={t('importar.historial')}>
      <Tabla etiqueta={t('importar.historial')} columnas={columnasDelHistorial(t)} filas={data?.items ?? []}
        claveDeFila={j => j.id} onFila={setAbierto} cargando={isLoading} densidad="compacta"
        vacio={{ icono: <History />, titulo: t('importar.historial_vacio') }} />
      <Pagination page={page} totalPages={Math.max(1, Math.ceil(total / SMALL_PAGE_SIZE))} onChange={setPage}
        total={total} pageSize={SMALL_PAGE_SIZE} />
      {abierto && <FichaDeImportacion trabajo={abierto} onClose={() => setAbierto(null)} />}
    </Section>
  )
}

function FichaDeImportacion({ trabajo: j, onClose }: { trabajo: TrabajoDeImportacion; onClose: () => void }) {
  const t = useAppT()
  const fallos = j.errors ?? []
  return (
    <Modal open size="lg" title={rotuloDeTipo(t, j.entity_type)} subtitle={fmtDateTime(j.started_at)} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'estado', etiqueta: t('importar.col_estado'), valor: <Estado trabajo={j} /> },
          { clave: 'quien', etiqueta: t('importar.historial_quien'), valor: j.created_by_name || '—' },
          { clave: 'filas', etiqueta: t('importar.historial_filas'), valor: String(j.total_rows) },
          { clave: 'altas', etiqueta: t('importar.historial_altas'), valor: resumenDeAltas(t, j) },
          { clave: 'repetidas', etiqueta: t('importar.historial_repetidas'), valor: String(j.repetidas ?? 0) },
          { clave: 'errores', etiqueta: t('importar.historial_errores'), valor: String(j.failed_rows) },
        ]} />
        {fallos.length > 0 && (
          <TablaSimple claseTabla="u-table-sm">
            <thead><tr><th scope="col">{t('importar.col_fila')}</th><th scope="col">{t('importar.historial_columna')}</th><th scope="col">{t('importar.historial_motivo')}</th></tr></thead>
            <tbody>{fallos.map((e, i) => <tr key={i}><td>{e.row ?? '—'}</td><td>{e.field ?? '—'}</td><td className="u-prewrap">{motivoDeError(t, e)}</td></tr>)}</tbody>
          </TablaSimple>
        )}
        {j.failed_rows > fallos.length && (
          <p className="u-text2-sm">{fallos.length ? t('importar.historial_primeras', { n: fallos.length, total: j.failed_rows }) : t('importar.historial_sin_detalle')}</p>
        )}
      </div>
    </Modal>
  )
}
