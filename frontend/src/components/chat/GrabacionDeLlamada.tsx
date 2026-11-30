/**
 * Grabación con aviso y consentimiento de las llamadas con clientes del portal
 * (24-11-2026, migración 214, docs/portal/CHAT_DEL_PORTAL.md §11).
 *
 * Pieza compartida por los tres chats del portal (`LlamadaDelPortal`) y la
 * llamada del chat interno (`CallPage`) cuando hay clientes en la conversación:
 *
 * - Operador: botón «Grabar» (solo si la empresa lo permite), «Esperando
 *   consentimiento…» mientras el cliente decide y «Parar grabación».
 * - Cliente: diálogo de consentimiento con el aviso (Aceptar / No aceptar) y,
 *   mientras se graba, «Retirar consentimiento» (la grabación se para al momento).
 * - Todos: indicador «Grabando» visible mientras se graba.
 *
 * El servidor impone las reglas (`app/services/portal_conversation_service/
 * grabacion.py`); aquí solo se pinta el estado y se piden los cambios.
 * Textos `governedconversations.grabacion_*` (operador es/en/zh y portal en 8 idiomas).
 */
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query'
import { Circle, Disc, ShieldCheck } from 'lucide-react'
import type { AxiosInstance } from 'axios'
import { Button, Modal, PieDeModal, StatusBadge } from '../ui'
import { POLL_FAST_MS } from '../../constants/timings'

type T = (clave: string, vars?: Record<string, string | number>) => string
export type CanalDeGrabacion = 'colaboracion' | 'conversacion' | 'en_vivo'
export type ClienteHttpDeGrabacion = Pick<AxiosInstance, 'get' | 'post'>

export interface EstadoDeGrabacion {
  channel: CanalDeGrabacion
  call_id: string
  with_clients: boolean
  recording_enabled: boolean
  transcription_enabled: boolean
  recording: boolean
  open: boolean
  round: number
  transcribe: boolean
  notice: string
  custom_notice: boolean
  retention_days: number
  my_consent: string | null
  pending_for_me: boolean
}

export interface GrabacionDeLlamadaProps {
  http: ClienteHttpDeGrabacion
  canal: CanalDeGrabacion
  callId: string
  lado: 'operador' | 'cliente'
  t: T
  /** Idioma en que el cliente ve el aviso (queda en la evidencia). */
  idioma?: string
}

const datos = <X,>(r: { data: unknown }) => {
  const d = r.data as { data?: X } | X
  return ((d && typeof d === 'object' && 'data' in (d as object)) ? (d as { data: X }).data : d) as X
}

function ruta(lado: 'operador' | 'cliente', canal: CanalDeGrabacion, callId: string): string {
  const base = `/portal-call-recording/${lado === 'cliente' ? 'portal/' : ''}${canal}/${encodeURIComponent(callId)}`
  return base
}

/** Estado y acciones de la grabación de una llamada (sondeo corto mientras la llamada está abierta). */
export function useGrabacionDeLlamada({ http, canal, callId, lado, idioma }: Omit<GrabacionDeLlamadaProps, 't'>) {
  const qc = useQueryClient()
  const base = ruta(lado, canal, callId)
  const clave = ['grabacion-de-llamada', lado, canal, callId]
  const estado = useQuery({
    queryKey: clave,
    queryFn: () => http.get(base).then(datos<EstadoDeGrabacion>),
    refetchInterval: POLL_FAST_MS,
    enabled: !!callId,
    retry: false,
  })
  const alTerminar = { onSuccess: (e: EstadoDeGrabacion) => qc.setQueryData(clave, e) }
  const proponer = useMutation({
    mutationFn: (transcribir: boolean) => http.post(`${base}/propose`, { transcribe: transcribir }).then(datos<EstadoDeGrabacion>),
    ...alTerminar,
  })
  const parar = useMutation({ mutationFn: () => http.post(`${base}/stop`).then(datos<EstadoDeGrabacion>), ...alTerminar })
  const responder = useMutation({
    mutationFn: (acepta: boolean) => http.post(`${base}/consent`, { accept: acepta, lang: idioma || document.documentElement.lang || undefined }).then(datos<EstadoDeGrabacion>),
    ...alTerminar,
  })
  const retirar = useMutation({ mutationFn: () => http.post(`${base}/withdraw`).then(datos<EstadoDeGrabacion>), ...alTerminar })
  return { estado: estado.data, proponer, parar, responder, retirar }
}

/** Indicador «Grabando» (rojo, con punto) visible a todos los de la llamada. */
export function IndicadorGrabando({ t }: { t: T }) {
  return (
    <StatusBadge kind="danger" dot caps={false} className="chat-grabando" title={t('governedconversations.grabacion_grabando_titulo')}>
      <span role="status" aria-live="polite">{t('governedconversations.grabacion_grabando')}</span>
    </StatusBadge>
  )
}

/** Barra de grabación de la llamada: aviso, indicador y la acción que toca según el lado. */
export default function GrabacionDeLlamada(props: GrabacionDeLlamadaProps) {
  const { lado, t } = props
  const g = useGrabacionDeLlamada(props)
  const e = g.estado
  if (!e || !e.with_clients) return null
  const ocupado = g.proponer.isPending || g.parar.isPending || g.responder.isPending || g.retirar.isPending
  const aviso = e.custom_notice ? e.notice : t('governedconversations.grabacion_aviso_defecto', { dias: e.retention_days })

  return (
    <div className="chat-grabacion" role="region" aria-label={t('governedconversations.grabacion_region')}>
      {e.recording
        ? <IndicadorGrabando t={t} />
        : (
          <p className="chat-portal-llamada__aviso" role="note">
            <ShieldCheck size={14} aria-hidden="true" />
            {e.open ? t('governedconversations.grabacion_esperando') : t('governedconversations.llamada_no_se_graba')}
          </p>
        )}

      {lado === 'operador' && e.recording_enabled && (
        <div className="chat-grabacion__acciones">
          {!e.open && (
            <>
              <Button size="sm" variant="secondary" icon={<Disc />} disabled={ocupado} onClick={() => g.proponer.mutate(false)}>
                {t('governedconversations.grabacion_proponer')}
              </Button>
              {e.transcription_enabled && (
                <Button size="sm" variant="ghost" disabled={ocupado} onClick={() => g.proponer.mutate(true)}>
                  {t('governedconversations.grabacion_proponer_transcribir')}
                </Button>
              )}
            </>
          )}
          {e.open && (
            <Button size="sm" variant={e.recording ? 'danger' : 'ghost'} icon={<Circle />} disabled={ocupado} onClick={() => g.parar.mutate()}>
              {e.recording ? t('governedconversations.grabacion_parar') : t('governedconversations.grabacion_retirar_propuesta')}
            </Button>
          )}
        </div>
      )}

      {lado === 'cliente' && e.recording && e.my_consent === 'granted' && (
        <div className="chat-grabacion__acciones">
          <Button size="sm" variant="secondary" disabled={ocupado} onClick={() => g.retirar.mutate()}>
            {t('governedconversations.grabacion_retirar_consentimiento')}
          </Button>
        </div>
      )}

      {lado === 'cliente' && e.pending_for_me && (
        <Modal open onClose={() => g.responder.mutate(false)} title={t('governedconversations.grabacion_dialogo_titulo')}
          size="sm" avisarSinGuardar={false}>
          <div className="chat-grabacion__dialogo">
            <p>{aviso}</p>
            {e.transcribe && <p>{t('governedconversations.grabacion_tambien_transcribe')}</p>}
            <p className="u-text2-sm">{t('governedconversations.grabacion_puedes_retirar')}</p>
            <PieDeModal>
              <Button variant="secondary" disabled={ocupado} onClick={() => g.responder.mutate(false)}>
                {t('governedconversations.grabacion_no_acepto')}
              </Button>
              <Button variant="primary" disabled={ocupado} onClick={() => g.responder.mutate(true)}>
                {t('governedconversations.grabacion_acepto')}
              </Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </div>
  )
}
