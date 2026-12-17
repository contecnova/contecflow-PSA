/** Lo que comparten las pestañas de administración del chat: tipos, etiquetas y listas de canales y equipos. */
import { useQuery } from '@tanstack/react-query'
import { collabApi } from '../../services/collaborationApi'
import { humanizar } from '../../lib/legible'

export type Elegido = { id: string; nombre: string }

export type PoliticaDeRetencionDelChat = {
  id: string
  name: string
  scope: string
  target_id?: string | null
  apply_to: string
  retention_months: number
  is_active?: boolean
}

export type BloqueoLegalDelChat = {
  id: string
  case_reference: string
  description?: string | null
  custodian_user_ids?: string[]
  custodian_client_ids?: string[]
  channel_ids?: string[]
  is_active?: boolean
  started_at?: string
  ended_at?: string | null
}

export type IntegracionDelChat = {
  id: string
  kind?: string
  name?: string
  is_enabled?: boolean
  created_at?: string
  /** PENDIENTE 24: `requiere_autorizar` lo pone el servidor cuando el proveedor ya no acepta el refresco. */
  config?: { requiere_autorizar?: boolean }
}

export type WebhookDelChat = {
  id: string
  direction?: string
  name?: string
  url?: string | null
  secret_token?: string
  target_channel_id?: string | null
  is_active?: boolean
  last_called_at?: string | null
  failure_count?: number
}

export const SCOPE_KEYS: Record<string, string> = {
  workspace: 'chat_admin.scope_workspace', team: 'chat_admin.scope_team', channel: 'chat_admin.scope_channel',
}
export const APPLY_KEYS: Record<string, string> = {
  all: 'chat_admin.apply_all', messages: 'chat_admin.apply_messages',
  attachments: 'chat_admin.apply_attachments', calls: 'chat_admin.apply_calls',
}

/** Nombre visible de una integración: las marcas tal cual; las genéricas, traducidas. */
const NOMBRE_DE_MARCA: Record<string, string> = { jira: 'Jira', github: 'GitHub', gitlab: 'GitLab', google_calendar: 'Google Calendar', microsoft_365: 'Microsoft 365', nexus_ai: 'Nexus AI' }
export function etiquetaDeIntegracion(t: (k: string) => string, kind?: string | null): string {
  if (!kind) return '—'
  if (kind === 'service_desk') return t('chat_admin.integracion_service_desk')
  if (kind === 'custom_webhook') return t('chat_admin.custom_webhook')
  return NOMBRE_DE_MARCA[kind] ?? humanizar(kind)
}

export const conUnoMas = (valor: Elegido[], id: string, nombre: string): Elegido[] =>
  (id && !valor.some(x => x.id === id) ? [...valor, { id, nombre }] : valor)

type ConNombre = { id: string; name: string }
const comoElegidos = (filas: ConNombre[]): Elegido[] => filas.map(f => ({ id: f.id, nombre: f.name }))

/** Los canales del chat, con su nombre. */
export function useCanales(): Elegido[] {
  const { data = [] } = useQuery<ConNombre[]>({ queryKey: ['chat-admin', 'canales'], queryFn: () => collabApi.listChannels() as Promise<ConNombre[]> })
  return comoElegidos(data)
}

/** Los equipos del chat, con su nombre. */
export function useEquipos(): Elegido[] {
  const { data = [] } = useQuery<ConNombre[]>({ queryKey: ['chat-admin', 'equipos'], queryFn: () => collabApi.listTeams() as Promise<ConNombre[]> })
  return comoElegidos(data)
}
