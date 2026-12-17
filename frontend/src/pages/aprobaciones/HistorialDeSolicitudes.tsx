/** Solicitudes ya hechas o decididas (PENDIENTE 88: una vez resueltas no había dónde verlas). Cada una abre su ficha. */
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { History } from 'lucide-react'
import { approvalsApi } from '../../services/api'
import { Cargando, EmptyState, Select, StatusBadge, Table } from '../../components/ui'
import type { StatusBadgeKind } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime } from '../../utils/helpers'
import { etiquetaDeTipo } from '../../lib/legible'
import { entityLabels } from './compartido'
import FichaDeAprobacion from './FichaDeAprobacion'

const ESTADOS = ['pending', 'approved', 'rejected', 'cancelled'] as const
const TONO: Record<string, StatusBadgeKind> = { pending: 'warning', approved: 'success', rejected: 'danger', cancelled: 'neutral' }
const TOPE = 100

export default function HistorialDeSolicitudes({ estadoInicial = '' }: { estadoInicial?: string }) {
  const t = useAppT()
  const { puede } = useAuth()
  const qc = useQueryClient()
  // Dirección, PM y RRHH: los mismos que admite `GET /approvals/requests?mine=false`.
  const puedeTodas = puede('partes.equipo')
  const [estado, setEstado] = useState(estadoInicial)
  const [tipo, setTipo] = useState('')
  const [mias, setMias] = useState(!puedeTodas)
  const [abierta, setAbierta] = useState<string | null>(null)
  const params = { mine: mias, ...(estado ? { status: estado } : {}), ...(tipo ? { entity_type: tipo } : {}) }
  const { data = [], isLoading } = useQuery({
    queryKey: ['approval-requests-historial', params],
    queryFn: () => approvalsApi.listRequests(params).then(r => r.data),
  })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['approval-requests-historial'] }); qc.invalidateQueries({ queryKey: ['approval-stats'] }) }

  return (
    <div className="ds-stack-lg">
      <FichaDeAprobacion id={abierta} onCerrar={() => setAbierta(null)} onDecidido={refrescar} />
      <div className="ds-toolbar">
        <Select suelto placeholder={false} aria-label={t('approvals.col_status')} value={estado} onChange={e => setEstado(e.target.value)} className="ds-input apv-input--auto">
          <option value="">{t('approvals.historial_todos_los_estados')}</option>
          {ESTADOS.map(s => <option key={s} value={s}>{t(`approvals.historial_estado_${s}`)}</option>)}
        </Select>
        <Select suelto placeholder={false} aria-label={t('approvals.filter_by_entity')} value={tipo} onChange={e => setTipo(e.target.value)} className="ds-input apv-input--auto">
          <option value="">{t('approvals.all_entities')}</option>
          {Object.entries(entityLabels(t)).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </Select>
        {puedeTodas && (
          <Select suelto placeholder={false} aria-label={t('approvals.historial_de_quien')} value={mias ? 'mias' : 'todas'} onChange={e => setMias(e.target.value === 'mias')} className="ds-input apv-input--auto">
            <option value="todas">{t('approvals.historial_todas')}</option>
            <option value="mias">{t('approvals.historial_mias')}</option>
          </Select>
        )}
      </div>
      {isLoading ? <Cargando texto={t('approvals.loading')} /> : data.length === 0 ? (
        <div className="ds-card"><EmptyState icon={<History />} title={t('approvals.historial_vacio')} /></div>
      ) : (
        <>
          <Table
            data={data}
            onRowClick={r => setAbierta(r.id)}
            columns={[
              { key: 'entity_summary', label: t('approvals.historial_solicitud'), render: (_v, r) => r.entity_summary || etiquetaDeTipo(t, r.entity_type) },
              { key: 'entity_type', label: t('approvals.col_type'), render: (_v, r) => entityLabels(t)[r.entity_type]?.label ?? etiquetaDeTipo(t, r.entity_type) },
              { key: 'requester_name', label: t('approvals.col_requester'), render: (_v, r) => r.requester_name || '—' },
              { key: 'status', label: t('approvals.col_status'), render: (_v, r) => <StatusBadge kind={TONO[r.status] ?? 'neutral'} caps={false}>{t(`approvals.historial_estado_${r.status}`)}</StatusBadge> },
              { key: 'created_at', label: t('approvals.historial_pedida'), render: (_v, r) => fmtDateTime(r.created_at) },
              { key: 'completed_at', label: t('approvals.historial_resuelta'), render: (_v, r) => r.completed_at ? fmtDateTime(r.completed_at) : '—' },
            ]}
          />
          {data.length >= TOPE && <p className="u-text3-sm">{t('approvals.historial_tope', { n: TOPE })}</p>}
        </>
      )}
    </div>
  )
}
