import { useQuery } from '@tanstack/react-query'
import { mentionsApi } from '../services/api'
import { avisosApi } from '../services/api/avisos'
import { useAuth } from '../context/AuthContext'
import type { Mencion } from '../services/api/tipos-personas'
import { queryKeys } from '../constants/queryKeys'
import { STALE_SHORT_MS } from '../constants/timings'
import useContadoresEnVivo from './useContadoresEnVivo'
import { useMarcoAbierto } from '../lib/marcoDiferido'

export interface NotificationBadges {
  alertCount: number
  notifUnreadCount: number
  approvalCount: number
  mentionCount: number
  inboxTotal: number
}

/**
 * Centralises badge queries (alerts + approvals + mentions) y
 * los unifica en un total para el inbox bell del header.
 * notifUnreadCount es exclusivo para el badge de la pestaña Notificaciones del Inbox.
 */
export default function useNotificationBadges(): NotificationBadges {
  const { puede, user, loading } = useAuth()
  // PENDIENTE 72: los contadores esperan a que la pantalla tenga sus datos (src/lib/marcoDiferido.ts).
  const marco = useMarcoAbierto()
  const canQueryProtected = !loading && !!user && marco
  // PENDIENTE 139: los cuatro llegan por el WebSocket de avisos; solo con el socket caído se sondean (despacio).
  const sondeo = useContadoresEnVivo(canQueryProtected)

  const { data: alerts } = useQuery({
    queryKey: queryKeys.alerts.count(),
    queryFn: () => avisosApi.alertas(),
    refetchInterval: sondeo,
    staleTime: STALE_SHORT_MS,
    enabled: marco && puede('alertas.ver'),
  })

  // Misma clave y misma consulta que la campana de la barra superior
  // (16-11-2026): un COUNT en `/unread-count`, una sola petición para las dos.
  const { data: notifUnread = 0 } = useQuery<number>({
    queryKey: queryKeys.notifications.badges(),
    queryFn: () => avisosApi.contador().catch(() => 0),
    refetchInterval: sondeo,
    staleTime: STALE_SHORT_MS,
    enabled: canQueryProtected,
  })

  // PENDIENTE 78 (13-12-2026): solo el número; antes se descargaba la bandeja entera en cada pantalla.
  const { data: approvalCount = 0 } = useQuery<number>({
    queryKey: queryKeys.approvals.pendingCount(),
    queryFn: () => avisosApi.aprobacionesPendientes().catch(() => 0),
    refetchInterval: sondeo,
    staleTime: STALE_SHORT_MS,
    enabled: canQueryProtected,
  })

  const { data: mentions = [] } = useQuery<Mencion[]>({
    queryKey: queryKeys.mentions.unread(),
    queryFn: () =>
      mentionsApi.mentions(true).then((r) => r.data).catch(() => [] as Mencion[]),
    refetchInterval: sondeo,
    staleTime: STALE_SHORT_MS,
    enabled: canQueryProtected,
  })

  const alertCount = alerts ? alerts.filter(a => !a.is_read).length : 0
  const notifUnreadCount = Number(notifUnread || 0)
  const mentionCount = mentions.length
  const inboxTotal = alertCount + approvalCount + mentionCount

  return { alertCount, notifUnreadCount, approvalCount, mentionCount, inboxTotal }
}

// Export con nombre (el barril hooks/index.ts se retiró el 23-11-2026: nadie lo importaba)
export { useNotificationBadges }
