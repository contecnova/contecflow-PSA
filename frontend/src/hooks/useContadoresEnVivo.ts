/**
 * useContadoresEnVivo — los contadores de la barra superior por el WebSocket de avisos (PENDIENTE 139, 22-12-2026).
 *
 * El servidor manda `{"type": "contadores", "claves": [...]}` a las personas a las que les cambia un contador
 * (`app/services/contadores_en_vivo.py`): avisos, alertas, aprobaciones pendientes o menciones. Aquí se vuelven a
 * pedir SOLO esas consultas (agrupadas: una ráfaga de cambios es una petición cada `AVISOS_REFRESCO_MIN_MS`).
 *
 * Devuelve el `refetchInterval` que deben usar esos contadores: nada con el socket abierto y el sondeo lento de
 * respaldo (`POLL_CONTADORES_RESPALDO_MS`) mientras está caído. Antes cada pestaña pedía los cuatro cada minuto
 * aunque nada cambiara (con la campana y el chat, ~6 peticiones por minuto y pestaña).
 */
import { useCallback, useEffect, useMemo, useRef } from 'react'
import { useQueryClient, type QueryKey } from '@tanstack/react-query'
import useAvisosEnVivo, { type MensajeDeAvisos } from './useAvisosEnVivo'
import { queryKeys } from '../constants/queryKeys'
import { AVISOS_REFRESCO_MIN_MS, POLL_CONTADORES_RESPALDO_MS } from '../constants/timings'
import { agrupar } from '../utils/agrupar'

/** Tipo del mensaje del servidor (`contadores_en_vivo.TIPO`). */
export const MENSAJE_DE_CONTADORES = 'contadores'

/** Consultas de cada clave del mensaje. */
export const CONSULTAS_DE_CLAVE: Record<string, QueryKey[]> = {
  avisos: [queryKeys.notifications.all()],
  alertas: [queryKeys.alerts.count(), ['alerts-drawer']],
  aprobaciones: [queryKeys.approvals.pendingCount()],
  menciones: [queryKeys.mentions.unread()],
}

export default function useContadoresEnVivo(activo: boolean): number | false {
  const qc = useQueryClient()
  const pendientes = useRef(new Set<string>())
  const refrescar = useMemo(() => agrupar(() => {
    const claves = [...pendientes.current]
    pendientes.current.clear()
    for (const clave of claves) {
      for (const consulta of CONSULTAS_DE_CLAVE[clave] ?? []) void qc.invalidateQueries({ queryKey: consulta })
    }
  }, AVISOS_REFRESCO_MIN_MS), [qc])
  useEffect(() => () => refrescar.cancelar(), [refrescar])

  const alRecibir = useCallback((m: MensajeDeAvisos) => {
    if (m.type !== MENSAJE_DE_CONTADORES || !Array.isArray(m.claves)) return
    for (const clave of m.claves) if (typeof clave === 'string' && CONSULTAS_DE_CLAVE[clave]) pendientes.current.add(clave)
    if (pendientes.current.size) refrescar()
  }, [refrescar])

  const enVivo = useAvisosEnVivo(activo, alRecibir)
  return enVivo ? false : POLL_CONTADORES_RESPALDO_MS
}
