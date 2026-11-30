/**
 * Vínculo de mi usuario con el bot de Teams (29-11-2026, docs/seguridad/multitenant.md §6.2).
 *
 * El bot ya no reconoce a nadie por su nombre visible: la persona pide aquí un
 * código de un solo uso (30 minutos) y escribe al bot `vincular <código>`. Desde
 * entonces el bot la reconoce por su identidad de Entra ID. Aquí se ve el vínculo
 * y se quita.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from '../../services/api'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { Aviso, Button, EmptyState } from '../ui'

interface Vinculo {
  id: string
  tenant_id: string
  display_name?: string | null
  created_at?: string | null
  last_seen_at?: string | null
}

export default function VinculoTeamsSection() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const [orden, setOrden] = useState<string | null>(null)
  const { data: vinculos = [] } = useQuery({
    queryKey: ['vinculos-teams'],
    queryFn: () => api.get('/identidad-externa/teams/mios').then(r => (r.data?.items ?? []) as Vinculo[]),
  })
  const refrescar = () => qc.invalidateQueries({ queryKey: ['vinculos-teams'] })

  const { mutate: pedirCodigo, isPending } = useMutation({
    mutationFn: () => api.post('/identidad-externa/teams/codigo').then(r => r.data?.data ?? r.data),
    onSuccess: (d: { orden?: string }) => setOrden(d?.orden ?? null),
    onError: (e: unknown) => toast.error(extractErr(e, t('vinculoteams.error'))),
  })
  const { mutate: quitar } = useMutation({
    mutationFn: (id: string) => api.delete(`/identidad-externa/teams/mios/${id}`),
    onSuccess: () => { refrescar(); toast.success(t('vinculoteams.quitado')) },
    onError: (e: unknown) => toast.error(extractErr(e, t('vinculoteams.error'))),
  })

  return (
    <div className="u-stack-8">
      <div className="u-text1-sm-600">{t('vinculoteams.titulo')}</div>
      <div className="u-text2-sm">{t('vinculoteams.desc')}</div>
      {vinculos.length === 0 && <EmptyState compacto title={t('vinculoteams.ninguno')} />}
      <ul className="u-stack-6">
        {vinculos.map(v => (
          <li key={v.id} className="u-row-8">
            <span className="u-flex1">
              {v.display_name || t('vinculoteams.vinculado')}
              {v.last_seen_at ? ` · ${t('vinculoteams.ultimo_uso')} ${String(v.last_seen_at).slice(0, 10)}` : ''}
            </span>
            <Button variant="secondary" size="sm" onClick={() => quitar(v.id)}>{t('vinculoteams.quitar')}</Button>
          </li>
        ))}
      </ul>
      {orden && <Aviso tono="info">{t('vinculoteams.escribe', { orden })}</Aviso>}
      <div>
        <Button variant="secondary" size="sm" loading={isPending} onClick={() => pedirCodigo()}>
          {t('vinculoteams.pedir_codigo')}
        </Button>
      </div>
    </div>
  )
}
