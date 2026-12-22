/** Las últimas 50 llamadas de un webhook entrante, cada una con su error y lo recibido (PENDIENTE 88: se veían 5 y recortadas). */
import { useQuery } from '@tanstack/react-query'
import { EmptyState, Spinner } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { webhooksApi } from '../../services/api'
import { fmtDateTime } from '../../utils/helpers'

/** Estado de una llamada recibida (sitio común de webhooks entrantes, D-17) → su texto. */
const ETIQUETA: Record<string, string> = {
  ok: 'pagina_ent.llamada_ok',
  pendiente: 'pagina_ent.llamada_pendiente',
  rechazada: 'pagina_ent.llamada_rechazada',
  unauthorized: 'pagina_ent.llamada_rechazada',
  agotada: 'pagina_ent.llamada_agotada',
  error: 'pagina_ent.llamada_error',
}

export default function LlamadasDelWebhook({ id }: { id: string }) {
  const t = useAppT()
  const { data: llamadas = [], isLoading } = useQuery({ queryKey: ['wh-logs', id], queryFn: () => webhooksApi.logs(id).then(r => r.data) })
  if (isLoading) return <Spinner />
  if (!llamadas.length) return <EmptyState compacto title={t('enterprise.sin_llamadas_aun')} />
  return (
    <div className="ent-pie-llamadas">
      {llamadas.map(l => (
        <details key={l.id}>
          <summary className="ent-resumen-llamada">
            <span className={l.status === 'ok' || l.status === 'pendiente' ? 'enterprise-page-estado-ok' : 'enterprise-page-estado-error'}>{t(ETIQUETA[l.status] ?? 'pagina_ent.llamada_error')}</span>
            <span className="u-text2">{fmtDateTime(l.received_at)}</span>
            <span className="ent-mensaje-error-llamada">{l.error ? t(`err_srv.${l.error}`, l.error) : l.payload_preview}</span>
          </summary>
          {l.error && <p className="u-danger">{t(`err_srv.${l.error}`, l.error)}</p>}
          {!!l.intentos && l.intentos > 1 && <p className="u-text2-sm">{t('pagina_ent.llamada_intentos', { n: l.intentos })}</p>}
          <pre className="ds-codigo ds-codigo--bloque">{l.payload || l.payload_preview || '—'}</pre>
        </details>
      ))}
    </div>
  )
}
