/** Editar un canal y leer el resumen de una llamada (PENDIENTE 88). */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Cargando, Checkbox, Input, Modal, Textarea, useErroresDeCampo } from '../../components/ui'
import { DatosDeFicha } from '../../components/ui/FichaLateral'
import { collabApi } from '../../services/collaborationApi'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import type { Channel, Conv, ResumenDeLlamada, Team } from './compartido'

/** El canal de una conversación, de la lista que la pantalla ya tiene cargada. */
export function useCanalDe(conv: Conv | null | undefined): Channel | undefined {
  const { data: canales = [] } = useQuery({
    queryKey: ['collab-channels'], queryFn: () => collabApi.listChannels(undefined) as Promise<Channel[]>, enabled: conv?.kind === 'channel',
  })
  return canales.find(c => c.conversation_id === conv?.id)
}

export function EditarCanalModal({ canal, onClose }: { canal: Channel; onClose: () => void }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const inicial = { name: canal.name, topic: canal.topic ?? '', description: canal.description ?? '' }
  const [f, setF] = useState(inicial)
  const campos = useErroresDeCampo()
  const guardar = useMutation({
    mutationFn: () => collabApi.updateChannel(canal.id, { name: f.name.trim(), topic: f.topic.trim() || null, description: f.description.trim() || null }),
    onSuccess: () => {
      for (const clave of ['collab-channels', 'collab-conversations']) qc.invalidateQueries({ queryKey: [clave] })
      toast.success(t('chat.canal_guardado'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('chat.error_generic'))) },
  })
  const poner = (k: keyof typeof inicial, v: string) => { campos.limpiar(k); setF(x => ({ ...x, [k]: v })) }
  return (
    <Modal open onClose={onClose} size="sm" title={t('chat.editar_canal')} cambiosSinGuardar={JSON.stringify(f) !== JSON.stringify(inicial)}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('chat.cancel')}</Button>
        <Button disabled={!f.name.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </>}>
      <div className="u-stack-14">
        <Input label={t('chat.canal_nombre')} value={f.name} error={campos.de('name')} onChange={e => poner('name', e.target.value)} />
        <Input label={t('chat.canal_tema')} value={f.topic} error={campos.de('topic')} onChange={e => poner('topic', e.target.value)} />
        <Textarea label={t('chat.canal_descripcion')} value={f.description} error={campos.de('description')} rows={3} onChange={e => poner('description', e.target.value)} />
      </div>
    </Modal>
  )
}

/**
 * PENDIENTE 90: editar un equipo desde la lista del chat (`PATCH /collaboration/teams/{id}`). Archivar no se ofrece:
 * un equipo archivado sale de todas las listas y no habría pantalla para devolverlo.
 */
export function EditarEquipoModal({ equipo, onClose }: { equipo: Team; onClose: () => void }) {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const inicial = { name: equipo.name, description: equipo.description ?? '', is_private: !!equipo.is_private }
  const [f, setF] = useState(inicial)
  const campos = useErroresDeCampo()
  const guardar = useMutation({
    mutationFn: () => collabApi.updateTeam(equipo.id, { name: f.name.trim(), description: f.description.trim() || null, is_private: f.is_private }),
    onSuccess: () => {
      for (const clave of ['collab-teams', 'chat-admin']) qc.invalidateQueries({ queryKey: [clave] })
      toast.success(t('chat.equipo_guardado'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, t('chat.error_generic'))) },
  })
  return (
    <Modal open onClose={onClose} size="sm" title={t('chat.editar_equipo')} cambiosSinGuardar={JSON.stringify(f) !== JSON.stringify(inicial)}
      footer={<>
        <Button variant="secondary" onClick={onClose}>{t('chat.cancel')}</Button>
        <Button disabled={!f.name.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </>}>
      <div className="u-stack-14">
        <Input label={t('chat.equipo_nombre')} value={f.name} error={campos.de('name')} onChange={e => { campos.limpiar('name'); setF(x => ({ ...x, name: e.target.value })) }} />
        <Textarea label={t('chat.equipo_descripcion')} value={f.description} error={campos.de('description')} rows={3} onChange={e => { campos.limpiar('description'); setF(x => ({ ...x, description: e.target.value })) }} />
        <Checkbox label={t('chat.equipo_privado')} ayuda={t('chat.equipo_privado_ayuda')} checked={f.is_private} onChange={v => setF(x => ({ ...x, is_private: v }))} />
      </div>
    </Modal>
  )
}

export function ResumenDeLlamadaModal({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useAppLang()
  const { data, isLoading, error } = useQuery({ queryKey: ['collab-call', id], queryFn: () => collabApi.getCall(id) as Promise<ResumenDeLlamada> })
  return (
    <Modal open onClose={onClose} title={t('chat.resumen_de_llamada')} footer={<Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>}>
      {isLoading && <Cargando compacto />}
      {error && <p role="alert">{extractErr(error)}</p>}
      {data && (
        <div className="u-stack-14">
          <DatosDeFicha datos={[
            { clave: 'inicio', etiqueta: t('chat.llamada_inicio'), valor: data.started_at ? fmtDateTime(data.started_at) : null },
            { clave: 'fin', etiqueta: t('chat.llamada_fin'), valor: data.ended_at ? fmtDateTime(data.ended_at) : null },
          ]} />
          <p className="ds-ficha__texto">{data.summary_text || t('chat.sin_resumen')}</p>
        </div>
      )}
    </Modal>
  )
}
