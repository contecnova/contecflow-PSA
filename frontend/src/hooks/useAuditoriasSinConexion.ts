/**
 * Auditorías sin conexión (F4, docs/AUDITORIAS.md §13): fija el ámbito de la copia local (persona y empresa de la
 * sesión), borra lo caducado y sincroniza lo pendiente al montar, cada vez que vuelve la red y cuando se pide.
 * El estado de la red sale de `useOnlineStatus` (la fuente única); aquí solo los efectos al cambiar.
 */
import { useCallback, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../context/AuthContext'
import { useOnlineStatus } from './useOnlineStatus'
import { useAppT } from '../i18n/AppLangContext'
import { useToast } from '../context/ToastContext'
import { CLAVES_AUD } from '../services/api/auditorias'
import { clienteDeSincronizacion } from '../services/api/auditoriasSinConexion'
import {
  EVENTO_CAMBIO_SIN_CONEXION, avisarCambio, disponible, establecerAmbitoAuditorias, purgarCaducadas, resumenDeCola,
} from '../lib/auditorias/almacenSinConexion'
import type { ResumenDeCola } from '../lib/auditorias/almacenSinConexion'
import { sincronizarAuditorias } from '../lib/auditorias/sincronizar'
import type { ResultadoDeSincronizacion } from '../lib/auditorias/sincronizar'

export interface EstadoSinConexion {
  enLinea: boolean
  disponible: boolean
  resumen: ResumenDeCola
  sincronizando: boolean
  sincronizar: () => Promise<ResultadoDeSincronizacion | null>
}

export function useAuditoriasSinConexion(): EstadoSinConexion {
  const { user } = useAuth()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const enLinea = useOnlineStatus()
  const [resumen, setResumen] = useState<ResumenDeCola>({ pendientes: 0, conflictos: 0, errores: 0 })
  const [sincronizando, setSincronizando] = useState(false)
  const userId = user?.id
  const orgId = (user?.organization_id as string | null | undefined) ?? null

  const contar = useCallback(async () => setResumen(await resumenDeCola()), [])

  const sincronizar = useCallback(async (): Promise<ResultadoDeSincronizacion | null> => {
    if (!disponible() || (typeof navigator !== 'undefined' && navigator.onLine === false)) return null
    setSincronizando(true)
    try {
      await purgarCaducadas()
      const r = await sincronizarAuditorias(clienteDeSincronizacion)
      if (r.enviadas || r.depositadas) void qc.invalidateQueries({ queryKey: CLAVES_AUD.todo })
      if (r.enviadas) toast.success(t('aud.sc_sincronizado', { n: r.enviadas }))
      if (r.depositadas) toast.warning(t('aud.sc_depositadas', { n: r.depositadas }), 10000)
      if (r.errores || r.conflictos) toast.error(t('aud.sc_con_errores', { n: r.errores + r.conflictos }))
      return r
    } catch {
      return null
    } finally {
      setSincronizando(false)
      avisarCambio()
    }
  }, [qc, t, toast])

  useEffect(() => {
    establecerAmbitoAuditorias(userId, orgId)
    let vivo = true
    const recontar = () => { void resumenDeCola().then(r => { if (vivo) setResumen(r) }) }
    const alVolver = () => { void sincronizar() }
    window.addEventListener('online', alVolver)
    window.addEventListener(EVENTO_CAMBIO_SIN_CONEXION, recontar)
    void purgarCaducadas().then(() => sincronizar())
    recontar()
    return () => {
      vivo = false
      window.removeEventListener('online', alVolver)
      window.removeEventListener(EVENTO_CAMBIO_SIN_CONEXION, recontar)
    }
  }, [userId, orgId, sincronizar])

  return { enLinea, disponible: disponible(), resumen, sincronizando, sincronizar: async () => { const r = await sincronizar(); await contar(); return r } }
}
