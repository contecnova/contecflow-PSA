/** Registro general de auditoría, paginado y filtrable; cada fila se abre con el antes y el después (PENDIENTE 88: se veían 30 y sin detalle). */
import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { ScrollText } from 'lucide-react'
import { DatosDeFicha, EmptyState, Spinner, Table } from '../ui'
import Pagination from '../ui/Pagination'
import MarcoDeFicha from '../fichas/MarcoDeFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { enterpriseApi } from '../../services/api'
import type { EventoDeAuditoria } from '../../services/api/tipos'
import { SMALL_PAGE_SIZE } from '../../constants/pagination'
import { etiquetaDeCodigo, etiquetaDeTipo } from '../../lib/legible'
import { fmtDateTime } from '../../utils/helpers'
import CambiosDeRegistro from './CambiosDeRegistro'

export default function RegistroDeAuditoria({ accion }: { accion?: string }) {
  const t = useAppT()
  const [pagina, setPagina] = useState(1)
  const [abierto, setAbierto] = useState<EventoDeAuditoria | null>(null)
  const { data, isLoading } = useQuery({
    queryKey: ['audit-ent', 'registro', accion ?? '', pagina],
    queryFn: () => enterpriseApi.auditLog({ page: pagina, page_size: SMALL_PAGE_SIZE, ...(accion ? { action: accion } : {}) }).then(r => r.data),
    placeholderData: keepPreviousData,
  })
  if (isLoading) return <Spinner />
  if (!data?.logs.length) return <EmptyState icon={<ScrollText />} title={t('enterprise.sin_entradas_en_el_audit_log')} />
  const que = (l: EventoDeAuditoria) => `${etiquetaDeTipo(t, l.resource)} ${l.resource_name || ''}`.trim()
  return (
    <>
      <Table
        data={data.logs}
        onRowClick={setAbierto}
        columns={[
          { key: 'created_at', label: t('approvals.col_date'), render: (_v, l) => fmtDateTime(l.created_at) },
          { key: 'action', label: t('governance.col_prompt'), render: (_v, l) => etiquetaDeCodigo(t, 'legible.accion', l.action) },
          { key: 'resource', label: t('grc.registro_sobre'), render: (_v, l) => que(l) },
          { key: 'user_name', label: t('grc.registro_quien'), render: (_v, l) => l.user_name || '—' },
        ]}
      />
      {data.pages > 1 && <Pagination page={pagina} totalPages={data.pages} onChange={setPagina} />}
      {abierto && (
        <MarcoDeFicha titulo={`${etiquetaDeCodigo(t, 'legible.accion', abierto.action)} · ${que(abierto)}`} onClose={() => setAbierto(null)}>
          <DatosDeFicha datos={[
            { clave: 'd1', etiqueta: t('approvals.col_date'), valor: fmtDateTime(abierto.created_at) },
            { clave: 'd2', etiqueta: t('grc.registro_quien'), valor: abierto.user_name || '—' },
            { clave: 'd3', etiqueta: t('grc.registro_ip'), valor: abierto.ip_address || '—' },
          ]} />
          <CambiosDeRegistro antes={abierto.old_values} despues={abierto.new_values} />
        </MarcoDeFicha>
      )}
    </>
  )
}
