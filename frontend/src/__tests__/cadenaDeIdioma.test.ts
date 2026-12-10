/**
 * PENDIENTE 64 (10-12-2026, docs/DECISIONES.md §9): una sola cadena para el idioma, igual que el backend.
 * Elegido a mano → navegador → empresa → instalación (de fábrica `en`).
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { IDIOMA_DE_RESPALDO, resolverIdioma } from '../i18n/cadenaDeIdioma'
import { idiomaDeOperador } from '../i18n/appTranslations.ts'
import { idiomaInicialDelPortal } from '../i18n/portalTranslations'

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear() })

describe('cadena única del idioma', () => {
  it('lo elegido a mano manda; luego navegador, empresa e instalación', () => {
    expect(resolverIdioma({ elegido: 'zh', navegador: ['es-ES'], empresa: 'fr', instalacion: 'de' })).toBe('zh')
    expect(resolverIdioma({ navegador: ['es-ES'], empresa: 'fr', instalacion: 'de' })).toBe('es')
    expect(resolverIdioma({ navegador: [], empresa: 'fr', instalacion: 'de' })).toBe('fr')
    expect(resolverIdioma({ navegador: [], instalacion: 'de' })).toBe('de')
    expect(resolverIdioma({ navegador: [] })).toBe(IDIOMA_DE_RESPALDO)
  })
  it('empresa en España y navegador en inglés: en inglés', () => {
    vi.stubGlobal('navigator', { language: 'en-GB', languages: ['en-GB', 'en'] })
    expect(idiomaDeOperador({ empresa: 'es', instalacion: 'es' })).toBe('en')
  })
  it('operador: un navegador en francés no se ofrece y pasa a la empresa', () => {
    vi.stubGlobal('navigator', { language: 'fr-FR', languages: ['fr-FR'] })
    expect(idiomaDeOperador({ empresa: 'zh', instalacion: 'en' })).toBe('zh')
    expect(idiomaDeOperador({ elegido: 'es', empresa: 'zh' })).toBe('es')
  })
  it('portal: sus 8 idiomas con la misma cadena', () => {
    vi.stubGlobal('navigator', { language: 'fr-FR', languages: ['fr-FR'] })
    expect(idiomaInicialDelPortal({ language: null, idioma_de_la_empresa: 'zh', idioma_de_la_instalacion: 'en' })).toBe('fr')
    vi.stubGlobal('navigator', { language: 'ja-JP', languages: ['ja-JP'] })
    expect(idiomaInicialDelPortal({ language: null, idioma_de_la_empresa: 'pl', idioma_de_la_instalacion: 'en' })).toBe('pl')
    expect(idiomaInicialDelPortal({ language: 'it', idioma_de_la_empresa: 'pl' })).toBe('it')
    localStorage.setItem('portal_lang', 'de')
    expect(idiomaInicialDelPortal({ language: null, idioma_de_la_empresa: 'pl' })).toBe('de')
  })
})
