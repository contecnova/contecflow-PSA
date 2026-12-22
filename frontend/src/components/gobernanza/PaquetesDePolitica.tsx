/** Paquetes de control de la empresa: qué exige cada uno y si se aplica (PENDIENTE 88: había API y no pantalla). */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AvisoDeConfiguracion, Card, Spinner, Switch } from '../ui'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { governanceApi } from '../../services/api'
import type { PaqueteDePolitica } from '../../services/api/tipos-plataforma'
import { extractErr, fmtDateTime } from '../../utils/helpers'

const CLAVE = ['gov-policy-packs']

export default function PaquetesDePolitica() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: CLAVE, queryFn: () => governanceApi.policyPacks().then(r => r.data) })
  const cambiar = useMutation({
    mutationFn: (p: PaqueteDePolitica) => governanceApi.savePolicyPack(p.pack_key, { is_enabled: !p.is_enabled, pack_version: p.pack_version, config: p.config }),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVE }),
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })
  if (isLoading) return <Spinner />
  return (
    <div className="u-stack-12">
      <p className="u-text2-sm">{t('governance.paquetes_ayuda')} <AvisoDeConfiguracion seccion="grc" variante="enlace" className="u-accent" texto={t('governance.ver_evidencias')} /></p>
      <div className="gov-rejilla-paquetes">
        {(data ?? []).map(p => (
          <Card key={p.pack_key}>
            <div className="gov-cabecera-paquete">
              <div className="u-min0">
                <div className="u-base-700">{t(`governance.paquete_${p.pack_key}`)}</div>
                <div className="gov-descripcion-paquete">{t(`governance.paquete_${p.pack_key}_desc`, p.description)}</div>
              </div>
              <Switch aria-label={t(`governance.paquete_${p.pack_key}`)} checked={p.is_enabled} disabled={cambiar.isPending} onChange={() => cambiar.mutate(p)} />
            </div>
            <ul className="u-text2-sm">
              {p.baseline_controls.map(c => <li key={c}>{c} · {t(`grc.marco_control_${c.replace(/[^A-Za-z0-9]/g, '_')}`)}</li>)}
            </ul>
            <div className="u-text3-sm">
              {t('governance.paquete_version', { v: p.pack_version })}{p.updated_at && ` · ${fmtDateTime(p.updated_at)}`}
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
