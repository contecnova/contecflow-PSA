/** Cada cuántos segundos se refresca el panel en directo: se ve y se cambia (PENDIENTE 88; antes la política era de solo lectura). */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Timer } from 'lucide-react'
import { Button, Select } from '../../ui'
import { useAuth } from '../../../context/AuthContext'
import { useToast } from '../../../context/ToastContext'
import { useAppT } from '../../../i18n/AppLangContext'
import { biCollaborationApi } from '../../../services/api'
import { extractErr } from '../../../utils/helpers'

/** Los que admite el servidor (`CachePolicyIn`). */
const SEGUNDOS = [5, 6, 7, 8, 9, 10]
const CLAVE = ['bi-cache-policy']

export default function RefrescoDelPanel() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const [elegido, setElegido] = useState<number | null>(null)
  const { data } = useQuery({ queryKey: CLAVE, queryFn: () => biCollaborationApi.cachePolicy().then(r => r.data) })
  const guardar = useMutation({
    mutationFn: (s: number) => biCollaborationApi.updateCachePolicy(s),
    onSuccess: () => { setElegido(null); void qc.invalidateQueries({ queryKey: CLAVE }); toast.success(t('bigovernance.reglas_guardadas')) },
    onError: e => toast.error(extractErr(e, t('bigovernance.error_guardar'))),
  })
  if (!data) return null
  const actual = elegido ?? data.critical_refresh_seconds
  if (!puede('bi.usar')) return <span className="u-text2-sm">{t('bigovernance.refresco_del_panel')}: {t('bigovernance.n_segundos', { n: actual })}</span>
  return (
    <div className="u-row-8">
      <Select label={t('bigovernance.refresco_del_panel')} placeholder={false} value={String(actual)} onChange={e => setElegido(Number(e.target.value))}
        options={SEGUNDOS.map(s => ({ value: String(s), label: t('bigovernance.n_segundos', { n: s }) }))} />
      <Button size="sm" variant="secondary" icon={<Timer />} loading={guardar.isPending} disabled={actual === data.critical_refresh_seconds} onClick={() => guardar.mutate(actual)}>
        {t('common.save')}
      </Button>
    </div>
  )
}
