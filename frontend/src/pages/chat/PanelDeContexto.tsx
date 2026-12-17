/**
 * Panel lateral de contexto de la conversación.
 * Troceado de ChatPage.tsx sin cambio de comportamiento (23-11-2026).
 */
import { type ReactNode, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Pin, PinOff, Bookmark, AtSign, Phone, Video, Sparkles, X, FileSignature, UserPlus, CalendarDays } from 'lucide-react'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { useAuth } from '../../context/AuthContext'
import { collabApi } from '../../services/collaborationApi'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime, fmtNumber } from '../../utils/helpers'
import { sanitizeUrl } from '../../utils/security'
import { Button, IconButton, Pulsable } from '../../components/ui'
import EnlaceAFicha from '../../components/fichas/EnlaceAFicha'
import { POLL_FREQUENT_MS, POLL_SLOW_MS } from '../../constants/timings'
import {
  type CalendarData,
  type CallRow,
  type Channel,
  type CollabNotification,
  type Conv,
  type Decision,
  type Member,
  type Presence,
  type PreviewRow,
} from './compartido'
import { AddGroupMembersModal } from './ModalesDeConversacion'
import { ResumenDeLlamadaModal } from './FichasDeConversacion'

/** Abre una conversación y, si se da, salta a ese mensaje. */
export type AbrirMensaje = (conversationId: string, messageId?: string | null) => void

// ── Right context panel ─────────────────────────────────────────────────────
export function ContextPanel({ conv, onAbrirMensaje }: { conv: Conv; onAbrirMensaje: AbrirMensaje }) {
  const { t: traducir } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const { user: me } = useAuth()
  const [showAddMember, setShowAddMember] = useState(false)
  const [llamada, setLlamada] = useState<string | null>(null)
  const { data: pins = [] } = useQuery({
    queryKey: ['collab-pins', conv.id],
    queryFn: () => collabApi.listPins(conv.id) as Promise<PreviewRow[]>,
    enabled: !!conv?.id,
  })
  const { data: members = [] } = useQuery({
    queryKey: ['collab-members', conv?.id, conv?.kind],
    queryFn: async (): Promise<Member[]> => {
      if (conv?.kind === 'channel') {
        const all = await collabApi.listChannels(undefined)
        const ch = (all as Channel[]).find(x => x.conversation_id === conv.id)
        if (ch) return collabApi.listChannelMembers(ch.id) as Promise<Member[]>
        return []
      }
      if (conv?.kind === 'group') {
        return collabApi.listConversationMembers(conv.id) as Promise<Member[]>
      }
      return []
    },
    enabled: !!conv?.id,
  })
  const removeMember = useMutation({
    mutationFn: (uid: string) => collabApi.removeConversationMember(conv.id, uid),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['collab-members', conv.id] })
      qc.invalidateQueries({ queryKey: ['collab-conversations'] })
      toast.success(traducir('chat.member_removed'))
    },
    onError: (e: unknown) => toast.error(extractErr(e, traducir('chat.err_remove'))),
  })
  const desfijar = useMutation({
    mutationFn: (messageId: string) => collabApi.unpinMessage(conv.id, messageId),
    onSuccess: () => { for (const clave of ['collab-pins', 'collab-messages']) qc.invalidateQueries({ queryKey: [clave, conv.id] }) },
    onError: (e: unknown) => toast.error(extractErr(e, traducir('chat.error_generic'))),
  })
  const { data: calls = [] } = useQuery({
    queryKey: ['collab-calls', conv.id],
    queryFn: () => collabApi.listCalls(conv.id) as Promise<CallRow[]>,
    enabled: !!conv?.id,
  })
  const { data: calendar } = useQuery<CalendarData>({
    queryKey: ['collab-calendar'],
    queryFn: () => collabApi.calendarEvents(7) as Promise<CalendarData>,
    refetchInterval: POLL_SLOW_MS,
  })
  const { data: decisions = [] } = useQuery({
    queryKey: ['collab-decisions-context'],
    queryFn: () => collabApi.listDecisions(5) as Promise<Decision[]>,
  })
  const { data: presenceList = [] } = useQuery({
    queryKey: ['collab-presence'],
    queryFn: () => collabApi.listPresence() as Promise<Presence[]>,
    refetchInterval: POLL_FREQUENT_MS,
  })
  const onlineUsers = presenceList.filter(p => p.user_id && p.status && p.status !== 'offline')

  return (
    <aside className="chat-ctx" aria-label={traducir('chat.informacion')}>
      <Section title={traducir('chat.informacion')}>
        <div className="u-text2-sm">{traducir(conv.kind === 'channel' ? 'chat.tab_channel' : conv.kind === 'group' ? 'chat.tab_group' : 'chat.tab_direct')}</div>
      </Section>
      <Section title={traducir('chat.online_count', { count: onlineUsers.length })}>
        {onlineUsers.length === 0 ? <Empty>{traducir('chat.nobody_online')}</Empty> : <ListaCorta tope={12} filas={onlineUsers} fila={p => {
          const name = p.user_name || traducir('chat.user')
          return (
            <div key={p.user_id} className="chat-ctx__person">
              <span className="chat-presence-wrap">
                <span className="chat-avatar" aria-hidden="true">{name.charAt(0).toUpperCase()}</span>
                <span className={`chat-presence-dot chat-presence-dot--${p.status}`} role="img" aria-label={traducir(`chat.presence_${p.status}`, p.status)} />
              </span>
              <EnlaceAFicha tipo="persona" id={p.user_id} nombre={name} className="chat-ctx__name" />
              {p.is_in_call && <Phone size={12} className="u-accent" role="img" aria-label={traducir('chat.in_call')} />}
            </div>
          )
        }} />}
      </Section>
      {(members.length > 0 || conv.kind !== 'direct') && (
        <Section
          title={traducir('chat.members_count', { count: members.length })}
          right={conv.kind !== 'direct' ? (
            <Button variant="ghost" size="sm" icon={<UserPlus />}
              onClick={() => setShowAddMember(true)}
              title={traducir('chat.anadir_miembro')}>
              {traducir('chat.anadir')}
            </Button>
          ) : null}
        >
          <ListaCorta tope={12} filas={members} fila={m => {
            const isMe = m.user_id === me?.id
            const canRemove = conv.kind === 'group' && (isMe || members.find(mm => mm.user_id === me?.id)?.is_admin)
            return (
              <div key={m.id} className="chat-ctx__person chat-ctx__person--sm">
                <div className="chat-avatar" aria-hidden="true">
                  {(m.user_name || '?').charAt(0).toUpperCase()}
                </div>
                <EnlaceAFicha tipo="persona" id={m.user_id} className="chat-ctx__name">
                  {m.user_name || traducir('chat.client')}{isMe && ` ${traducir('chat.me_suffix')}`}
                </EnlaceAFicha>
                {(m.role && m.role !== 'member') && <span className="chat-ctx__role">{traducir(`chat.role_${m.role}`, m.role)}</span>}
                {m.is_admin && <span className="chat-ctx__role chat-ctx__role--admin">{traducir('chat.admin')}</span>}
                {canRemove && (
                  <IconButton variante="caja" tono="peligro" ariaLabel={isMe ? traducir('chat.leave_group') : traducir('chat.remove_from_group')}
                    onClick={async () => { if (await confirmar({ message: isMe ? traducir('chat.leave_group_q') : traducir('chat.remove_member_q', { name: m.user_name ?? '' }), danger: true, confirmLabel: isMe ? traducir('chat.leave') : traducir('chat.remove') })) removeMember.mutate(m.user_id) }}
                    title={isMe ? traducir('chat.leave_group') : traducir('chat.remove_from_group')}
                  >
                    <X aria-hidden="true" />
                  </IconButton>
                )}
              </div>
            )
          }} />
        </Section>
      )}
      {showAddMember && conv.kind !== 'direct' && (
        <AddGroupMembersModal
          conv={conv}
          existingUserIds={members.map(m => m.user_id).filter(Boolean)}
          onClose={() => setShowAddMember(false)}
          onAdded={() => {
            qc.invalidateQueries({ queryKey: ['collab-members', conv.id] })
            qc.invalidateQueries({ queryKey: ['collab-conversations'] })
            setShowAddMember(false)
            toast.success(traducir('chat.members_added'))
          }}
        />
      )}
      <Section title={traducir('chat.pinned_count', { count: pins.length })}>
        {pins.length === 0 ? <Empty>{traducir('chat.ningun_mensaje_anclado')}</Empty> : pins.map(p => (
          <div key={p.id} className="chat-ctx-muted chat-ctx__fila">
            <Pulsable type="button" className="chat-ctx__abrir" onClick={() => onAbrirMensaje(conv.id, p.message_id)}>
              <Pin size={12} aria-hidden="true" /> {p.preview}
            </Pulsable>
            {p.message_id && <IconButton variante="caja" tamano="xs" ariaLabel={traducir('chat.desfijar')} title={traducir('chat.desfijar')}
              disabled={desfijar.isPending} onClick={() => desfijar.mutate(p.message_id!)}><PinOff /></IconButton>}
          </div>
        ))}
      </Section>
      <Section title={traducir('chat.calls_count', { count: calls.length })}>
        {calls.length === 0 ? <Empty>{traducir('chat.sin_llamadas')}</Empty> : <ListaCorta tope={5} filas={calls} fila={c => (
          <div key={c.id} className="chat-ctx-muted">
            {c.kind === 'video'
              ? <Video size={12} role="img" aria-label={traducir('chat.video_call')} />
              : <Phone size={12} role="img" aria-label={traducir('chat.llamada_de_voz')} />} {traducir('chat.seconds', { count: fmtNumber(c.duration_seconds, 0) })} — {traducir(`chat.call_status_${c.status}`, c.status)}
            {c.has_summary && <IconButton variante="caja" tamano="xs" ariaLabel={traducir('chat.ver_resumen')} title={traducir('chat.ver_resumen')}
              onClick={() => setLlamada(c.id)}><Sparkles /></IconButton>}
          </div>
        )} />}
      </Section>
      {llamada && <ResumenDeLlamadaModal id={llamada} onClose={() => setLlamada(null)} />}
      <Section title={traducir('chat.proximos_eventos_7d')}>
        {!calendar?.events?.length ? (
          <Empty>{calendar?.providers_connected?.length ? traducir('chat.no_upcoming_events') : traducir('chat.connect_calendar')}</Empty>
        ) : calendar.events.slice(0, 6).map(ev => (
          <a key={ev.id} href={sanitizeUrl(ev.link)} target="_blank" rel="noopener noreferrer"
            className="chat-ctx__event">
            <div className="chat-ctx__event-title">{ev.title}</div>
            <div className="chat-ctx__event-meta">
              <CalendarDays size={12} aria-hidden="true" />
              <span>{ev.start ? fmtDateTime(ev.start) : ''}</span>
              <span className="chat-ctx__event-src">{ev.source === 'google' ? 'Google' : 'Microsoft 365'}</span>
            </div>
          </a>
        ))}
      </Section>
      <Section title={traducir('chat.decisions_count', { count: decisions.length })}>
        {decisions.length === 0 ? <Empty>{traducir('chat.sin_decisiones_registradas')}</Empty> : decisions.map(d => (
          <div key={d.id} className="chat-ctx-muted">
            <FileSignature size={12} className="chat-ctx__decision-icon" aria-hidden="true" /> {d.text}
          </div>
        ))}
      </Section>
    </aside>
  )
}

/** Las primeras filas y «ver todos»: nada queda fuera sin forma de verlo. */
function ListaCorta<F>({ filas, tope, fila }: { filas: F[]; tope: number; fila: (f: F) => ReactNode }) {
  const { t } = useAppLang()
  const [todas, setTodas] = useState(false)
  return (
    <>
      {(todas ? filas : filas.slice(0, tope)).map(fila)}
      {filas.length > tope && (
        <Button variant="ghost" size="sm" aria-expanded={todas} onClick={() => setTodas(v => !v)}>
          {todas ? t('chat.ver_menos') : t('chat.ver_todos', { n: filas.length })}
        </Button>
      )}
    </>
  )
}

function Section({ title, children, right }: { title: ReactNode; children?: ReactNode; right?: ReactNode }) {
  return (
    <section className="chat-sec">
      <div className="chat-sec__head">
        <h3 className="chat-sec__title">{title}</h3>
        {right}
      </div>
      {children}
    </section>
  )
}

function Empty({ children }: { children?: ReactNode }) { return <div className="chat-empty">{children}</div> }

export function Loader() {
  const { t: traducir } = useAppLang()
  return <div className="chat-loader" role="status" aria-label={traducir('chat.loading')}>
    <div className="chat-loader__spin" />
  </div>
}

// ── Activity tab ────────────────────────────────────────────────────────────
export function ActivityList({ narrow = false, conversations, onAbrirMensaje }: { narrow?: boolean; conversations: Conv[]; onAbrirMensaje: AbrirMensaje }) {
  const { t: traducir } = useAppLang()
  const qc = useQueryClient()
  const toast = useToast()
  const quitar = useMutation({
    mutationFn: (messageId: string) => collabApi.unsaveMessage(messageId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['collab-saved'] }),
    onError: (e: unknown) => toast.error(extractErr(e, traducir('chat.error_generic'))),
  })
  /** Abre la conversación del aviso; si ya no se puede entrar en ella, queda el texto. */
  const abrible = (f: { conversation_id?: string | null; message_id?: string | null }, clase: string, contenido: ReactNode) => {
    const destino = conversations.find(c => c.id === f.conversation_id)
    return destino
      ? <Pulsable type="button" className={`${clase} chat-ctx__abrir`} onClick={() => onAbrirMensaje(destino.id, f.message_id)}>{contenido}</Pulsable>
      : <div className={clase}>{contenido}</div>
  }
  const { data: notifs = [] } = useQuery({ queryKey: ['collab-notifications'], queryFn: () => collabApi.listNotifications(false) as Promise<CollabNotification[]> })
  const { data: mentions = [] } = useQuery({ queryKey: ['collab-mentions'], queryFn: () => collabApi.listMyMentions() as Promise<PreviewRow[]> })
  const { data: saved = [] } = useQuery({ queryKey: ['collab-saved'], queryFn: () => collabApi.listSaved() as Promise<PreviewRow[]> })
  return (
    <div className={`chat-activity${narrow ? ' chat-activity--narrow' : ''}`}>
      <Section title={traducir('chat.notifications_count', { count: notifs.length })}>
        {notifs.length === 0 ? <Empty>{traducir('chat.sin_notificaciones')}</Empty> : <ListaCorta tope={30} filas={notifs} fila={n => (
          <div key={n.id}>{abrible(n, `chat-notif${n.is_read ? '' : ' chat-notif--unread'}`, <>
            <div className="chat-notif__title">{n.title}</div>
            <div className="u-text3-xs">{n.body}</div>
          </>)}</div>
        )} />}
      </Section>
      <Section title={traducir('chat.mentions_count', { count: mentions.length })}>
        {mentions.length === 0 ? <Empty>{traducir('chat.sin_menciones')}</Empty> : <ListaCorta tope={20} filas={mentions} fila={m => (
          <div key={m.id}>{abrible(m, 'chat-ctx-muted', <><AtSign size={12} aria-hidden="true" /> {m.preview}</>)}</div>
        )} />}
      </Section>
      <Section title={traducir('chat.saved_count', { count: saved.length })}>
        {saved.length === 0 ? <Empty>{traducir('chat.sin_guardados')}</Empty> : <ListaCorta tope={20} filas={saved} fila={s => (
          <div key={s.id} className="chat-ctx__fila">
            {abrible(s, 'chat-ctx-muted', <><Bookmark size={12} aria-hidden="true" /> {s.preview}</>)}
            {s.message_id && <IconButton variante="caja" tamano="xs" ariaLabel={traducir('chat.quitar_guardado')} title={traducir('chat.quitar_guardado')}
              disabled={quitar.isPending} onClick={() => quitar.mutate(s.message_id!)}><X /></IconButton>}
          </div>
        )} />}
      </Section>
    </div>
  )
}
