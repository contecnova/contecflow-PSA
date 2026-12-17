/** Detalle de una evaluación de las políticas de IA: quién, qué se detectó y por qué se bloqueó (PENDIENTE 88). Es registro: no se edita. */
import { DatosDeFicha, Modal } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime, fmtNumber } from '../../utils/helpers'
import type { AiAuditEntry, AiPolicy } from '../../pages/AIHubComun'

export default function FichaDeEvaluacion({ evaluacion: l, politicas, onClose }: { evaluacion: AiAuditEntry; politicas: AiPolicy[]; onClose: () => void }) {
  const t = useAppT()
  const dato = (clave: string, etiqueta: string, valor: React.ReactNode) => ({ clave, etiqueta, valor: valor || '—' })
  return (
    <Modal open title={t('aihub.evaluacion')} subtitle={l.evaluated_at ? fmtDateTime(l.evaluated_at) : ''} onClose={onClose} size="sm">
      <DatosDeFicha datos={[
        dato('persona', t('aihub.persona'), <EnlaceAFicha tipo="persona" id={l.user_id} nombre={l.user_name} />),
        dato('funcion', t('aihub.funcion'), l.module ? t(`aihub.modulo.${l.module}`, l.module) : null),
        dato('ambito', t('aihub.policy_scope'), l.scope ? t(`aihub.scope_${l.scope}`, l.scope) : null),
        dato('accion', t('aihub.policy_action'), l.action_taken ? t(`aihub.taken_${l.action_taken}`, l.action_taken) : t('aihub.action_none')),
        dato('politica', t('aihub.politica'), politicas.find(p => p.id === l.policy_id)?.name),
        dato('motivo', t('aihub.motivo_del_bloqueo'), l.blocked_reason),
        dato('datos', t('aihub.pii_found'), (l.pii_types_found ?? []).map(x => t(`aihub.dato_${x}`, x)).join(', ')),
        dato('avisos', t('aihub.avisos'), (l.warnings ?? []).join(' · ')),
        dato('longitud', t('aihub.longitud_del_texto'), l.original_length == null ? null : t('aihub.n_caracteres', { n: fmtNumber(l.original_length, 0) })),
      ]} />
    </Modal>
  )
}
