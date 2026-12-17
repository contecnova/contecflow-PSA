/** Actividades de una oportunidad (notas, llamadas, correos y reuniones): se leen y se apuntan; son un registro, no se editan. */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { pipelineApi } from '../../services/api'
import { Button, EmptyState, EstadoDeError, SeccionDeFicha, Select, Spinner, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'

const TIPOS = ['note', 'call', 'email', 'meeting'] as const

export default function ActividadesDeOportunidad({ oportunidadId }: { oportunidadId: string }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [tipo, setTipo] = useState<string>('note')
  const [texto, setTexto] = useState('')
  const clave = ['pipeline-actividades', oportunidadId]
  const q = useQuery({ queryKey: clave, queryFn: () => pipelineApi.actividades(oportunidadId).then(r => r.data) })
  const { mutate: anadir, isPending } = useMutation({
    mutationFn: () => pipelineApi.anadirActividad(oportunidadId, { type: tipo, content: texto.trim() }),
    onSuccess: () => { setTexto(''); void qc.invalidateQueries({ queryKey: clave }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const nombreDelTipo = (k: string) => ((TIPOS as readonly string[]).includes(k) ? t(`oportunidad88.act_${k}`) : t('oportunidad88.act_cambio'))

  return (
    <SeccionDeFicha titulo={t('oportunidad88.actividades')}>
      <div className="u-stack-8">
        <Select label={t('oportunidad88.tipo')} placeholder={false} value={tipo} onChange={e => setTipo(e.target.value)}>
          {TIPOS.map(k => <option key={k} value={k}>{nombreDelTipo(k)}</option>)}
        </Select>
        <Textarea label={t('oportunidad88.que_ha_pasado')} rows={2} value={texto} onChange={e => setTexto(e.target.value)} />
        <div><Button size="sm" icon={<Plus />} loading={isPending} disabled={!texto.trim()} onClick={() => anadir()}>{t('oportunidad88.apuntar')}</Button></div>
        {q.isLoading ? <Spinner /> : q.isError ? <EstadoDeError error={q.error} onReintentar={() => void q.refetch()} />
          : !q.data?.length ? <EmptyState compacto title={t('oportunidad88.sin_actividades')} /> : q.data.map(a => (
            <div key={a.id} className="ds-card ds-card--compacto">
              <div className="u-text3-xs">{nombreDelTipo(a.type)} · {a.user_name} · {fmtDateTime(a.created_at.replace(' ', 'T'))}</div>
              <div className="u-sm u-prewrap">{a.content}</div>
            </div>
          ))}
      </div>
    </SeccionDeFicha>
  )
}
