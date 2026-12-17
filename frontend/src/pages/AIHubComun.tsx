// Constantes y tipos compartidos por el centro de IA. 23-11-2026: troceado de AIHubPage sin cambio de comportamiento.
// PENDIENTE 8 (04-12-2026): fuera la lista fija de 8 proveedores (nombre, color y enlace) del frontend; todo sale del
// catálogo del servidor (`GET /ai-providers/catalog`), el mismo que usa el backend.
import { type CSSProperties } from 'react'
import type { EntradaCatalogoIa } from '../services/api/tipos-grc'

/** Descripción del proveedor en el idioma de la persona (o en inglés, o la primera que haya). */
export const descripcionDe = (entrada: Partial<EntradaCatalogoIa> | undefined, lang: string): string =>
  entrada?.descripcion?.[lang] || entrada?.descripcion?.en || Object.values(entrada?.descripcion || {})[0] || ''

export const STATUS_KEYS = ['active', 'inactive', 'error'] as const

/** Color de marca del proveedor como variable CSS (--aih-color); lo consumen las clases aih-*. */
export const colorVar = (color?: string | null): CSSProperties | undefined =>
  color ? ({ '--aih-color': color } as CSSProperties) : undefined

export interface ProviderForm {
  name: string
  provider: string
  api_key: string
  api_base_url: string
  default_model: string
  max_tokens: number
  temperature: number
  is_default: boolean
  priority: number
}

export interface AiPolicy {
  id: string; name: string; description?: string | null; is_active?: boolean; scope?: string; action?: string
  applies_to_roles?: string[]; applies_to_modules?: string[]; pii_entity_types?: string[]; redact_strategy?: string
  forbidden_keywords?: string[]; max_prompt_tokens?: number; priority?: number
}

export interface AiAuditEntry {
  id: string
  evaluated_at?: string | null
  module?: string | null
  scope?: string
  was_blocked?: boolean
  action_taken?: string | null
  pii_types_found?: string[]
  user_id?: string | null
  user_name?: string | null
  policy_id?: string | null
  blocked_reason?: string | null
  original_length?: number
  warnings?: string[]
}
