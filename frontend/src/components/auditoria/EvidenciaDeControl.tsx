/** Una evidencia de cumplimiento entera. Es un registro con huella: se lee, no se cambia. */
import { DatosDeFicha, Modal } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtDateTime } from '../../utils/helpers'
import type { EvidenciaDeCumplimiento } from '../../services/api/tipos-grc'

const ES_ENLACE = /^https?:\/\//i

export default function EvidenciaDeControl({ evidencia: ev, control, onClose }: { evidencia: EvidenciaDeCumplimiento; control: string; onClose: () => void }) {
  const t = useAppT()
  return (
    <Modal open title={ev.title} onClose={onClose}>
      <div className="u-stack-12">
        <DatosDeFicha datos={[
          { clave: 'marco', etiqueta: t('grc.evidencia_marco'), valor: ev.framework },
          { clave: 'control', etiqueta: t('grc.evidencias_control'), valor: `${ev.control_id} · ${control}` },
          { clave: 'tipo', etiqueta: t('grc.evidencias_tipo'), valor: t(`grc.evidencia_tipo_${ev.evidence_type}`) },
          { clave: 'fecha', etiqueta: t('grc.ficha_fecha'), valor: fmtDateTime(ev.created_at) },
          { clave: 'descripcion', etiqueta: t('common.description'), valor: <span className="u-prewrap">{ev.description || '—'}</span> },
          { clave: 'uri', etiqueta: t('grc.evidencias_uri'), valor: !ev.artifact_uri ? '—' : ES_ENLACE.test(ev.artifact_uri)
            ? <a href={ev.artifact_uri} target="_blank" rel="noopener noreferrer">{ev.artifact_uri}</a> : ev.artifact_uri },
          { clave: 'huella', etiqueta: t('grc.evidencias_sha256'), valor: ev.artifact_hash ? <code className="ds-codigo ds-codigo--bloque">{ev.artifact_hash}</code> : '—' },
        ]} />
        <p className="u-text2-sm">{t('grc.evidencia_no_se_cambia')}</p>
      </div>
    </Modal>
  )
}
