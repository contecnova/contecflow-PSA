/** Valores y niveles de un riesgo, compartidos por el registro, la ficha y la pestaña del proyecto. */
import type { RiesgoSerializado } from '../../services/api/tipos-proyectos'

/** `risk_service.serialize_risk`; el proyecto solo viene en la cartera y en la lectura por id. */
export type RiskItem = RiesgoSerializado & { project_name?: string | null; project_code?: string | null }

// Valores que acepta el backend; los textos salen de `risks.options.*`.
export const PROB_OPTIONS = ['very_low', 'low', 'medium', 'high', 'very_high']
export const IMPACT_OPTIONS = ['negligible', 'minor', 'moderate', 'major', 'critical']
export const STATUS_OPTIONS = ['identified', 'analyzing', 'mitigating', 'monitoring', 'closed', 'materialized']
export const CATEGORIES = ['technical', 'financial', 'schedule', 'resource', 'external', 'quality']
export const RESPONSE_TYPES = ['avoid', 'mitigate', 'transfer', 'accept']
export const LEVELS = ['critical', 'high', 'medium', 'low'] as const
export type Level = typeof LEVELS[number]
export const nivel = (l: string | null | undefined): Level => (LEVELS as readonly string[]).includes(l ?? '') ? l as Level : 'low'
