// portalTranslations.ts — thin aggregator. Source of truth lives in ./portal/*.ts
// PENDIENTE 131 (22-12-2026): la lista de idiomas, la cadena del idioma y la carga perezosa están en
// `portalIdiomas.ts`; el código de pantalla importa de allí. Aquí quedan los 8 diccionarios juntos, solo para quien los
// necesita todos a la vez (editor de traducciones de Ajustes, el manual y los tests): importar este módulo los descarga.
import es from './portal/es'
import en from './portal/en'
import fr from './portal/fr'
import de from './portal/de'
import pt from './portal/pt'
import it from './portal/it'
import pl from './portal/pl'
import zh from './portal/zh'
import type { PortalTranslationsMap } from './portalIdiomas'

export * from './portalIdiomas'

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
