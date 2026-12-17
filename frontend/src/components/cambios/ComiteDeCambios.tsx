/** El comité de cambios de proyecto: lo que espera votos y las ventanas de mantenimiento. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, ThumbsDown, ThumbsUp, Users, X } from 'lucide-react'
import { cabApi } from '../../services/api'
import type { CambioEnCab } from '../../services/api/tipos-cambios'
import { Button, EmptyState, Pulsable, Spinner } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { useAuth } from '../../context/AuthContext'
import { pedirTexto } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useFormatoMoneda } from '../../hooks/useFormatoMoneda'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { impactoDe, tone } from './comun'
import VentanasDeMantenimiento from './VentanasDeMantenimiento'

export default function ComiteDeCambios({ abrir }: { abrir: (id: string) => void }) {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const { puede } = useAuth()
  // Cerrar es de admin en el servidor. Contra el recuento, o con empate, pide motivo (revisión 2026-11).
  const cerrar = async (cr: CambioEnCab, decision: 'approved' | 'rejected') => {
    const aFavor = cr.votes?.approve ?? 0, enContra = cr.votes?.reject ?? 0
    const mayoria = aFavor > enContra ? 'approved' : enContra > aFavor ? 'rejected' : null
    if (decision === mayoria) { close({ id: cr.id, decision }); return }
    const reason = await pedirTexto({
      title: t('changes.close_reason_title'),
      message: t('changes.close_reason_msg', { approve: aFavor, reject: enContra }),
      label: t('changes.close_reason_label'),
      required: true,
      multiline: true,
    })
    if (reason && reason.trim()) close({ id: cr.id, decision, reason })
  }
  const toast = useToast()
  const qc = useQueryClient()
  const { data: pendingCRs = [], isLoading } = useQuery({
    queryKey: ['cab-pending'],
    queryFn: () => cabApi.changes().then(r => r.data),
  })
  const { mutate: vote } = useMutation({
    mutationFn: ({ id, vote, comment }: { id: string | number; vote: 'approve' | 'reject' | 'abstain'; comment?: string }) => cabApi.vote(id, { vote, comment }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['cab-pending'] }); qc.invalidateQueries({ queryKey: ['changes'] }); qc.invalidateQueries({ queryKey: ['all-pending-crs'] }); },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: close } = useMutation({
    mutationFn: ({ id, decision, reason }: { id: string | number; decision: 'approved' | 'rejected'; reason?: string }) => cabApi.close(id, { decision, reason }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['cab-pending'] }); qc.invalidateQueries({ queryKey: ['changes'] }); qc.invalidateQueries({ queryKey: ['all-pending-crs'] }); },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })

  const VOTE_LABEL: Record<string, string> = {
    approve: t('changes.vote_approve'),
    reject: t('changes.vote_reject'),
    abstain: t('changes.vote_abstain'),
  }

  return (
    <div>
      <div className="chg-cab-grid">
        <div>
          <div className="chg-section-title">{t('changes.cab_pending_title', { count: pendingCRs.length })}</div>
          {isLoading ? <Spinner /> :
            pendingCRs.length === 0 ? (
              <EmptyState icon={<Users />} title={t('changes.sin_crs_pendientes_de_votacion')} />
            ) : pendingCRs.map((cr) => {
              const ic = impactoDe(cr.impact)
              return (
                <div key={cr.id} className="ds-card chg-card--cr">
                  <div className="chg-cab-head">
                    <div className="u-min0">
                      <div className="chg-meta"><EnlaceAFicha tipo="proyecto" id={cr.project_id} codigo={cr.project_code} /> · {cr.code}</div>
                      <Pulsable className="chg-cab-title ficha-enlace" onClick={() => abrir(cr.id)}>{cr.title}</Pulsable>
                      <div className="chg-facts">
                        <span className="chg-tone chg-tone--500" style={tone(ic.color)}>{t('changes.impact_suffix', { level: t(ic.labelKey) })}</span>
                        {cr.cost_impact && <span className="u-danger">+{fmtMoneda(cr.cost_impact)}</span>}
                        {cr.schedule_impact_days && <span className="u-warning">{t('changes.plus_days', { n: cr.schedule_impact_days })}</span>}
                      </div>
                    </div>
                    <div className="chg-votes">
                      <div className="chg-votes__count" aria-label={t('changes.votes_aria', { approve: cr.votes?.approve ?? 0, reject: cr.votes?.reject ?? 0 })}>
                        <span className="chg-vote-n chg-vote-n--ok"><ThumbsUp size={14} aria-hidden="true" />{cr.votes?.approve ?? 0}</span>
                        <span className="chg-vote-n chg-vote-n--ko"><ThumbsDown size={14} aria-hidden="true" />{cr.votes?.reject ?? 0}</span>
                      </div>
                      <div>{cr.requester}</div>
                    </div>
                  </div>
                  <div className="chg-cab-actions">
                    {cr.my_vote ? (
                      <span className="chg-my-vote">{t('changes.you_voted', { vote: VOTE_LABEL[cr.my_vote] ?? cr.my_vote })}</span>
                    ) : <>
                      <Button size="sm" variant="secondary" icon={<Check />} onClick={() => vote({ id:cr.id, vote:'approve' })}>{t('changes.approve')}</Button>
                      <Button size="sm" variant="secondary" icon={<X />} onClick={() => vote({ id:cr.id, vote:'reject' })}>{t('changes.reject')}</Button>
                      <Button size="sm" variant="ghost" onClick={() => vote({ id:cr.id, vote:'abstain' })}>{t('changes.abstain')}</Button>
                    </>}
                    {puede('cab.administrar') && ['submitted', 'under_review'].includes(cr.status ?? '') && (
                      <div className="chg-admin-actions">
                        <Button size="sm" onClick={() => cerrar(cr, 'approved')}>{t('changes.close_approved')}</Button>
                        <Button size="sm" variant="secondary" onClick={() => cerrar(cr, 'rejected')}>{t('changes.close_rejected')}</Button>
                      </div>
                    )}
                  </div>
                </div>
              )
            })
          }
        </div>

        <VentanasDeMantenimiento />
      </div>
    </div>
  )
}
