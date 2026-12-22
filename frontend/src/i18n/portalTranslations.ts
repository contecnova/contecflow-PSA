// portalTranslations.ts — thin aggregator. Source of truth lives in ./portal/*.ts
import { IDIOMA_DE_RESPALDO, resolverIdioma } from './cadenaDeIdioma'
import es from './portal/es'
import en from './portal/en'
import fr from './portal/fr'
import de from './portal/de'
import pt from './portal/pt'
import it from './portal/it'
import pl from './portal/pl'
import zh from './portal/zh'

export type PortalLangCode = 'es' | 'en' | 'fr' | 'de' | 'pt' | 'it' | 'pl' | 'zh'

export interface PortalLanguage {
  code: PortalLangCode
  /** Nombre del idioma en ese idioma. Sin banderas: un idioma no es un país (16-11-2026). */
  label: string
}

export type PortalDictionary = Record<string, string>
export type PortalTranslationsMap = Record<PortalLangCode, PortalDictionary>

/**
 * Idioma que se MUESTRA cuando no hay elección, ni navegador, ni empresa, ni instalación conocidos: el de
 * respaldo de la cadena única (`cadenaDeIdioma.IDIOMA_DE_RESPALDO`, PENDIENTE 64). El castellano sigue
 * siendo el idioma FUENTE de los textos (`IDIOMA_FUENTE`: último respaldo de una clave sin traducir).
 */
export const IDIOMA_POR_DEFECTO = IDIOMA_DE_RESPALDO as PortalLangCode
/** Idioma en el que se escriben los textos y último respaldo de una clave. */
export const IDIOMA_FUENTE: PortalLangCode = 'es'

export const PORTAL_LANGUAGES: PortalLanguage[] = [
  { code: 'es', label: 'Español' },
  { code: 'en', label: 'English' },
  { code: 'fr', label: 'Français' },
  { code: 'de', label: 'Deutsch' },
  { code: 'pt', label: 'Português' },
  { code: 'it', label: 'Italiano' },
  { code: 'pl', label: 'Polski' },
  { code: 'zh', label: '中文' },
]

// Compatibilidad con código antiguo
export const LANGUAGES: PortalLanguage[] = PORTAL_LANGUAGES

/** `true` si el código es uno de los 8 idiomas del portal. */
export function esIdiomaDelPortal(code: string | null | undefined): code is PortalLangCode {
  return !!code && PORTAL_LANGUAGES.some(l => l.code === code)
}

/** Lo que manda el servidor del usuario del portal (`/portal/auth/me` y el login). */
interface FichaDeIdiomas {
  language?: string | null
  idioma_de_la_empresa?: string | null
  idioma_de_la_instalacion?: string | null
  /** PENDIENTE 97: los idiomas que ofrece el portal de su empresa (sin dato: los 8) y el de por defecto. */
  idiomas_activos?: string[] | null
  idioma_por_defecto?: string | null
}

/** PENDIENTE 97 (DECISIONES §14): los idiomas que la empresa ofrece en su portal; sin dato (antes de entrar), los 8. */
export function idiomasActivosDelPortal(ficha?: FichaDeIdiomas | null): PortalLanguage[] {
  const activos = ficha?.idiomas_activos
  const lista = Array.isArray(activos) && activos.length ? PORTAL_LANGUAGES.filter(l => activos.includes(l.code)) : []
  return lista.length ? lista : PORTAL_LANGUAGES
}

/**
 * Idioma del portal con la cadena única (PENDIENTE 64, la misma que la de operadores con los 8 idiomas
 * del portal): (1) elegido a mano —el `?lang=` de un enlace de correo, el de su ficha o el que eligió en
 * este navegador (`portal_lang`)— → (2) el del navegador → (3) el de su empresa → (4) el de la instalación.
 */
export function idiomaInicialDelPortal(ficha?: FichaDeIdiomas | null): PortalLangCode {
  let elegido: string | null = null
  try {
    const deLaUrl = new URLSearchParams(globalThis.location?.search ?? '').get('lang')
    if (esIdiomaDelPortal(deLaUrl)) elegido = deLaUrl
  } catch { /* sin URL (tests) */ }
  let datos: FichaDeIdiomas | null = ficha ?? null
  try {
    datos ??= JSON.parse(globalThis.localStorage?.getItem('client_user') || 'null') as FichaDeIdiomas | null
    if (!elegido && esIdiomaDelPortal(datos?.language)) elegido = datos.language
    const guardado = globalThis.localStorage?.getItem('portal_lang')
    if (!elegido && esIdiomaDelPortal(guardado)) elegido = guardado
  } catch { /* accesorio: almacenamiento bloqueado o dato corrupto */ }
  // PENDIENTE 97: solo los idiomas que ofrece el portal de su empresa. Un idioma elegido que se desactivó cae al
  // de por defecto (no al del navegador); sin ninguno, el de por defecto va antes que el de la instalación.
  const admitidos = idiomasActivosDelPortal(datos).map(l => l.code)
  const pedidoPorDefecto = datos?.idioma_por_defecto
  const porDefecto = esIdiomaDelPortal(pedidoPorDefecto) && admitidos.includes(pedidoPorDefecto) ? pedidoPorDefecto : null
  if (elegido && !admitidos.includes(elegido as PortalLangCode)) elegido = porDefecto
  return resolverIdioma({ elegido, empresa: datos?.idioma_de_la_empresa, instalacion: porDefecto ?? datos?.idioma_de_la_instalacion },
    admitidos) as PortalLangCode
}

export const PORTAL_TRANSLATIONS: PortalTranslationsMap = { es, en, fr, de, pt, it, pl, zh }

// Compatibilidad con código antiguo
export const T: PortalTranslationsMap = PORTAL_TRANSLATIONS

export interface PortalKeyEntry {
  key: string
  base_es: string
}

/** Obtener todas las claves con su valor ES base */
export function getPortalKeys(): PortalKeyEntry[] {
  return Object.entries(es).map(([key, base_es]) => ({ key, base_es }))
}

export default PORTAL_TRANSLATIONS
