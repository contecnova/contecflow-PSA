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
import { registrarFallo } from '../utils/registrarFallo'

/** PENDIENTE 153: evento cuando la subida de auditorías sin conexión falla (lo oye `AuthProvider` y avisa). */
export const EVENTO_AUDITORIAS_SIN_SUBIR = 'offline:auditorias-sin-subir'

// PENDIENTE 72: las auditorías sin conexión (y Dexie) se cargan tras pintar, no en el JS del arranque.
const almacen = () => import('../lib/auditorias/almacenSinConexion')
const resumenDeCola = () => almacen().then(m => m.resumenDeCola())

export default function useOfflineSync(intervaloMs = 3000) {
  const isOnline = useOnlineStatus()
  const [pendingCount, setPendingCount] = useState(0)
  const [pendingAudits, setPendingAudits] = useState(0)

  const refresh = useCallback(() => {
    // Se sondea cada pocos segundos: el fallo (sin IndexedDB, almacén bloqueado) se registra una vez.
    contarPendientes()
      .then(n => setPendingCount(Number(n) || 0))
      .catch(registrarFallo('sin conexión: contar imputaciones pendientes', { unaVez: true }))
    resumenDeCola()
      .then(r => setPendingAudits(r.pendientes + r.conflictos + r.errores))
      .catch(registrarFallo('sin conexión: contar auditorías pendientes', { unaVez: true }))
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
      if (r.pendientes + r.conflictos > 0) {
        // PENDIENTE 153: antes un fallo aquí se tragaba y la persona creía subidas unas auditorías que seguían en su
        // navegador. Ahora queda en la consola, se avisa (evento → aviso de `AuthProvider`) y el contador se refresca.
        void Promise.all([import('../lib/auditorias/sincronizar'), import('../services/api/auditoriasSinConexion')])
          .then(([s, c]) => s.sincronizarAuditorias(c.clienteDeSincronizacion))
          .catch((e: unknown) => {
            registrarFallo('sin conexión: subir auditorías')(e)
            window.dispatchEvent(new CustomEvent(EVENTO_AUDITORIAS_SIN_SUBIR, { detail: { count: r.pendientes + r.conflictos } }))
          })
          .finally(refresh)
      }
    }).catch(registrarFallo('sin conexión: leer la cola de auditorías'))
  }, [isOnline, refresh])

  return { isOnline, pendingCount, pendingAudits, refresh }
}
