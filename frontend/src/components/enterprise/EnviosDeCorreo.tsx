/** Historial de correos enviados: filtra por estado, carga más y abre cada envío (PENDIENTE 88: se veían 15 y sin detalle). */
import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Mail } from 'lucide-react'
import { Button, DatosDeFicha, EmptyState, Select, Spinner, Table } from '../ui'
import MarcoDeFicha from '../fichas/MarcoDeFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { emailApi } from '../../services/api'
import type { EnvioDeCorreo } from '../../services/api/tipos'
import { fmtDateTime } from '../../utils/helpers'
import { etiq } from '../../pages/EnterpriseComun'

const TANDA = 50
/** El tope de página del servidor. */
const TOPE = 200

export default function EnviosDeCorreo() {
  const t = useAppT()
  const [estado, setEstado] = useState('')
  const [limite, setLimite] = useState(TANDA)
  const [abierto, setAbierto] = useState<EnvioDeCorreo | null>(null)
  const { data: envios = [], isLoading } = useQuery({
    queryKey: ['email-logs', estado, limite],
    queryFn: () => emailApi.logs({ limit: limite, ...(estado ? { status: estado } : {}) }).then(r => r.data),
    placeholderData: keepPreviousData,
  })
  return (
    <div className="u-stack-10">
      <Select suelto placeholder={false} className="ds-input" aria-label={t('common.status')} value={estado} onChange={e => { setEstado(e.target.value); setLimite(TANDA) }}>
        <option value="">{t('approvals.historial_todos_los_estados')}</option>
        {['sent', 'failed', 'simulated'].map(s => <option key={s} value={s}>{etiq(t, 'pagina_ent.envio', s)}</option>)}
      </Select>
      {isLoading ? <Spinner /> : envios.length === 0 ? (
        <EmptyState icon={<Mail />} title={t('enterprise.sin_historial_de_envios')} description={t('pagina_ent.todavia_no_se_han_enviado_correos')} />
      ) : (
        <Table data={envios} onRowClick={setAbierto} columns={[
          { key: 'status', label: t('common.status'), render: (_v, l) => <span className={l.status === 'sent' ? 'enterprise-page-texto-exito' : 'enterprise-page-texto-peligro'}>{etiq(t, 'pagina_ent.envio', l.status)}</span> },
          { key: 'to', label: t('enterprise.para') },
          { key: 'subject', label: t('pagina_ent.asunto') },
          { key: 'created_at', label: t('approvals.col_date'), render: (_v, l) => fmtDateTime(l.sent_at || l.created_at) },
        ]} />
      )}
      {envios.length >= limite && limite < TOPE && (
        <div><Button size="sm" variant="secondary" onClick={() => setLimite(l => Math.min(TOPE, l + TANDA))}>{t('pagina_ent.ver_mas')}</Button></div>
      )}
      {abierto && (
        <MarcoDeFicha titulo={abierto.subject} onClose={() => setAbierto(null)}>
          <DatosDeFicha datos={[
            { clave: 'd4', etiqueta: t('common.status'), valor: etiq(t, 'pagina_ent.envio', abierto.status) },
            { clave: 'd5', etiqueta: t('enterprise.para'), valor: abierto.to },
            { clave: 'd6', etiqueta: t('pagina_ent.en_copia'), valor: abierto.cc?.join(', ') || '—' },
            { clave: 'd7', etiqueta: t('approvals.col_date'), valor: fmtDateTime(abierto.sent_at || abierto.created_at) },
          ]} />
          {abierto.body_preview && <pre className="ds-codigo ds-codigo--bloque">{abierto.body_preview}</pre>}
        </MarcoDeFicha>
      )}
    </div>
  )
}
