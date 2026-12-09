// PENDIENTE 34 (09-12-2026): todas las redirecciones antiguas en la tabla única `rutasAntiguas.ts` (D-40).
import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { RUTAS_ANTIGUAS, destinoDe } from '../rutasAntiguas'
import { SECCIONES_DE_AJUSTES } from '../pages/settings/catalogoDeAjustes'

const ruta = (desde: string) => {
  const r = RUTAS_ANTIGUAS.find((x) => x.desde === desde)
  if (!r) throw new Error(`falta ${desde}`)
  return r
}

describe('rutas antiguas: una sola tabla', () => {
  it('cada sección de Ajustes con ruta antigua está en la tabla y conserva consulta y ancla', () => {
    const conRuta = SECCIONES_DE_AJUSTES.filter((s) => s.rutaAntigua)
    expect(conRuta.length).toBeGreaterThan(0)
    for (const s of conRuta) {
      const r = ruta(s.rutaAntigua as string)
      expect(destinoDe(r, {}, '?tab=sso', '#x')).toBe(`/settings/${s.id}?tab=sso#x`)
    }
  })

  it('BI con sección conocida, desconocida y de proyecto', () => {
    expect(destinoDe(ruta('/bi/explore'), {})).toBe('/preguntar')
    expect(destinoDe(ruta('/bi/governance'), {})).toBe('/data-governance')
    expect(destinoDe(ruta('/bi/:section'), { section: 'otra' })).toBe('/executive')
    expect(destinoDe(ruta('/bi/project/:projectId'), { projectId: 'P-1' }, '?a=1')).toBe('/projects/P-1/analytics')
  })

  it('sin duplicados y App.tsx sin redirecciones sueltas', () => {
    const desdes = RUTAS_ANTIGUAS.map((r) => r.desde)
    expect(new Set(desdes).size).toBe(desdes.length)
    const app = readFileSync(join(__dirname, '..', 'App.tsx'), 'utf8')
    expect(app).not.toMatch(/RedirigirAAjustes|BiLegacyRedirect|BiProjectLegacyRedirect|BI_LEGACY_TARGETS/)
    // Ninguna ruta pinta un <Navigate> fijo: las redirecciones salen todas de la tabla.
    expect(app).not.toMatch(/<Route [^>]*element=\{<Navigate /)
  })
})
