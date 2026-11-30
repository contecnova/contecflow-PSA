/**
 * useOfflineSync — estado de conexión y número de imputaciones en la cola
 * offline (`services/offlineQueue`).
 *
 * Auditoría 2026-11: antes leía de una segunda cola (Dexie, `offlineSync.ts`)
 * en la que nada escribía, así que el contador era siempre 0 aunque hubiera
 * imputaciones pendientes. La subida al reconectar la hace `initOfflineSync`
 * (main.tsx); aquí sólo se observa.
 *
 * 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): también cuenta lo que queda por subir de las auditorías
 * hechas sin conexión (`pendingAudits`: pendiente, en conflicto o con error) y, al volver la red, lo sube.
 *
 * Uso:
 *   const { isOnline, pendingCount, pendingAudits, refresh } = useOfflineSync()
 */
import { useState, useEffect, useCallback } from 'react'
import { pendingCount as contarPendientes } from '../services/offlineQueue'
import { useOnlineStatus } from './useOnlineStatus'
import { resumenDeCola } from '../lib/auditorias/almacenSinConexion'
import { sincronizarAuditorias } from '../lib/auditorias/sincronizar'
import { clienteDeSincronizacion } from '../services/api/auditoriasSinConexion'

export default function useOfflineSync(intervaloMs = 3000) {
  const isOnline = useOnlineStatus()
  const [pendingCount, setPendingCount] = useState(0)
  const [pendingAudits, setPendingAudits] = useState(0)

  const refresh = useCallback(() => {
    contarPendientes()
      .then(n => setPendingCount(Number(n) || 0))
      .catch(() => {})
    resumenDeCola()
      .then(r => setPendingAudits(r.pendientes + r.conflictos + r.errores))
      .catch(() => {})
  }, [])

  useEffect(() => {
    refresh()
    const id = setInterval(refresh, intervaloMs)
    return () => clearInterval(id)
  }, [isOnline, intervaloMs, refresh])

  // Al volver la red, lo de auditorías sin conexión sube solo (la cola de imputaciones la sube initOfflineSync).
  useEffect(() => {
    if (!isOnline) return
    void resumenDeCola().then(r => {
      if (r.pendientes + r.conflictos > 0) void sincronizarAuditorias(clienteDeSincronizacion).then(refresh).catch(() => {})
    }).catch(() => {})
  }, [isOnline, refresh])

  return { isOnline, pendingCount, pendingAudits, refresh }
}
