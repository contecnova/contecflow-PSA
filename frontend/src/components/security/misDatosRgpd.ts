/**
 * «Mis datos personales (RGPD)»: tipos y constantes comunes a la pantalla de la persona
 * (`MisDatosRgpdSection`) y a la del portal de clientes (`PortalMisDatosRgpd`).
 * Servidor: `app/api/v1/endpoints/mis_datos_rgpd.py` (04-12-2026).
 */
import type { StatusBadgeKind } from '../ui'

/** Una solicitud propia. `id` solo sirve para pedir la copia: nunca se muestra. */
export interface MiSolicitudRgpd {
  id: string
  request_type: string
  status: string
  notes: string | null
  deadline: string | null
  created_at: string | null
  completed_at: string | null
  /** Acceso o portabilidad completada y con la copia aún sin caducar. */
  has_export: boolean
}

/** Derechos que se pueden pedir (el servidor decide cuáles admite). */
export const DERECHOS_RGPD = ['access', 'portability', 'rectification', 'erasure', 'restriction'] as const

export const TONO_DE_ESTADO_RGPD: Record<string, StatusBadgeKind> = {
  pending: 'warning', processing: 'accent', completed: 'success', rejected: 'danger',
}

/** La rectificación necesita decir qué se corrige (mismo mínimo que el servidor). */
export const LARGO_MINIMO_RECTIFICACION = 5
export const LARGO_MAXIMO_NOTAS = 2000

/** Una solicitud abierta cuenta como tal hasta que se completa o se rechaza. */
export const estaAbierta = (estado: string) => estado === 'pending' || estado === 'processing'
