// PENDIENTE 55 (rendimiento, 09-12-2026): ningún diccionario va en el chunk inicial. El castellano (1,4 MB de fuente)
// iba siempre, también a quien usa la interfaz en inglés o chino, que nunca lo leía. Ahora se pide con import() como
// los otros dos; su lugar de último respaldo lo ocupa `virtual:i18n-respaldo-es` hasta que se carga entero.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it, vi } from 'vitest'

const I18N = resolve(__dirname, '..')

describe('castellano bajo demanda', () => {
  it('ni el registro ni el cargador importan un diccionario de forma estática', () => {
    for (const f of ['appTranslations.mjs', 'appTranslations.ts']) {
      const fuente = readFileSync(resolve(I18N, f), 'utf-8')
      expect(fuente, f).not.toMatch(/^import[^\n]*['"]\.\/langs\//m)
    }
  })

  it('el inglés no descarga el castellano y el respaldo castellano resuelve lo que le falta', async () => {
    vi.resetModules()   // módulo fresco: vitest.setup.ts precargó el castellano en el anterior
    const m = await import('../appTranslations.ts')
    expect(m.APP_TRANSLATIONS.es).toBeUndefined()
    const respaldo = m.respaldoCastellano()
    await m.loadLanguage('en')
    expect(m.APP_TRANSLATIONS.es).toBeUndefined()
    expect(m.APP_TRANSLATIONS.en).toBeDefined()
    // El respaldo es pequeño: solo lo que el inglés no resuelve (no el diccionario entero).
    expect(JSON.stringify(respaldo).length).toBeLessThan(JSON.stringify(m.APP_TRANSLATIONS.en).length / 10)
    const es = await m.cargarCastellano()
    expect(m.respaldoCastellano()).toBe(es)
    expect(m.getAllKeys(es).length).toBeGreaterThan(1000)
  })
})
