/** Los riesgos de un proyecto, en su ficha (PENDIENTE 88): se abren, se añaden y se corrigen ahí mismo. */
import { useState } from 'react'
import type { CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus, ShieldCheck } from 'lucide-react'
import { risksApi } from '../../services/api'
import { Button, Cargando, EmptyState, EnlaceBoton, Pulsable } from '../ui'
import { alpha } from '../../constants/theme'
import { useAuth } from '../../context/AuthContext'
import { useAppT } from '../../i18n/AppLangContext'
import { useFichaEnUrl } from '../../hooks/useFichaEnUrl'
import FichaDeRiesgo from './FichaDeRiesgo'
import FormularioDeRiesgo from './FormularioDeRiesgo'
import { nivel } from './comun'

const COLOR = { low: 'var(--success)', medium: 'var(--warning)', high: 'var(--danger)', critical: 'var(--danger)' }

export default function RiesgosDeProyecto({ projectId }: { projectId: string }) {
  const t = useAppT()
  const dirige = useAuth().puede('proyectos.dirigir')
  const [creando, setCreando] = useState(false)
  const [abierto, abrir, cerrar] = useFichaEnUrl('riesgo')
  const { data: riesgos = [], isLoading } = useQuery({
    queryKey: ['risks', projectId], queryFn: () => risksApi.list(projectId, {}).then(r => r.data), select: d => d.risks ?? [],
  })
  if (isLoading) return <Cargando />
  const nuevo = dirige && <Button icon={<Plus />} onClick={() => setCreando(true)}>{t('risks.new_risk')}</Button>
  return (
    <div className="u-stack-10">
      {riesgos.length === 0
        ? <EmptyState icon={<ShieldCheck size={28} />} title={t('project_detail.no_risks')} action={nuevo || undefined} />
        : (
          <>
            <div className="u-wrap-center-8">{nuevo}<EnlaceBoton to="/risks">{t('project_detail.view_risk_mgmt')}</EnlaceBoton></div>
            {riesgos.map(r => {
              const color = COLOR[nivel(r.risk_level)]
              return (
                <Pulsable key={r.id} className="pd-card-2 pd-card-2--pulsable" onClick={() => abrir(r.id)}
                  style={{ '--pd-card-2-border': `1px solid ${alpha(color, '30')}`, '--pd-card-2-border-left': `3px solid ${color}` } as CSSProperties}>
                  <span className="pd-row-4">
                    <span>
                      <span className="pd-text-base-3">{r.code} — {r.title}</span>
                      {r.description && <span className="pd-text-muted-sm pd-bloque">{r.description}</span>}
                    </span>
                    <span className="pd-row-5">
                      <span className="pd-box-4 pd-box-10" style={{ '--pd-box-10-background': alpha(color, '18'), '--pd-box-10-color': color } as CSSProperties}>{t(`risks.options.level_${nivel(r.risk_level)}`)}</span>
                      <span className="pd-card-muted">{t(`risks.options.status_${r.status}`)}</span>
                    </span>
                  </span>
                </Pulsable>
              )
            })}
          </>
        )}
      {creando && <FormularioDeRiesgo projectId={projectId} onClose={() => setCreando(false)} />}
      {abierto && <FichaDeRiesgo id={abierto} onClose={cerrar} />}
    </div>
  )
}
