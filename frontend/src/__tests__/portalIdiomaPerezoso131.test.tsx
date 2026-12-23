/**
 * PENDIENTE 131 (22-12-2026): el portal carga cada idioma al usarlo, no los 8 diccionarios (632 KB) de golpe.
 */
import fs from 'node:fs'
import path from 'node:path'
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { cargarIdiomaDelPortal, diccionarioDelPortal, idiomaDelPortalListo } from '../i18n/portalIdiomas'
import { ProveedorDeIdiomaDelPortal, useLang } from '../pages/portal-client/portalClientContext'

const RAIZ = path.resolve(__dirname, '..')
// Los únicos que pueden traer los 8 a la vez: el editor de traducciones de Ajustes (los compara todos).
const PERMITIDOS = new Set(['pages/settings-sections/SettingsIdiomasSection.tsx'])

describe('idiomas del portal por demanda (131)', () => {
  it('el módulo ligero no importa ningún diccionario de forma estática', () => {
    const fuente = fs.readFileSync(path.join(RAIZ, 'i18n/portalIdiomas.ts'), 'utf8')
    expect(fuente).not.toMatch(/^import\s+\w+\s+from\s+'\.\/portal\//m)
    expect(fuente).toMatch(/import\('\.\/portal\/fr'\)/)
  })

  it('ninguna pantalla importa los 8 diccionarios estáticamente salvo las permitidas', () => {
    const malos: string[] = []
    const recorrer = (dir: string) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, e.name)
        if (e.isDirectory()) { if (e.name !== '__tests__') recorrer(p); continue }
        if (!/\.(ts|tsx)$/.test(e.name) || /\.test\.tsx?$/.test(e.name) || e.name === 'vitest.setup.ts') continue
        const rel = path.relative(RAIZ, p).split(path.sep).join('/')
        if (rel === 'i18n/portalTranslations.ts' || PERMITIDOS.has(rel)) continue
        const texto = fs.readFileSync(p, 'utf8')
        if (/^import[^\n]*from\s+'[./]*(i18n\/)?portalTranslations'/m.test(texto) || /^import\s+\w+\s+from\s+'[./]*i18n\/portal\/\w+'/m.test(texto)) malos.push(rel)
      }
    }
    recorrer(RAIZ)
    expect(malos).toEqual([])
  })

  it('cargar un idioma lo deja disponible y una segunda carga no repite la descarga', async () => {
    const a = await cargarIdiomaDelPortal('fr')
    const b = await cargarIdiomaDelPortal('fr')
    expect(a).toBe(b)
    expect(diccionarioDelPortal('fr')).toBe(a)
    expect(idiomaDelPortalListo('fr')).toBe(true)
    // Un código que no es del portal cae al idioma fuente.
    expect(await cargarIdiomaDelPortal('xx')).toBe(diccionarioDelPortal('es'))
  })

  it('el proveedor da el idioma ya cargado a sus hijos', async () => {
    function Texto() { const t = useLang(); return <span>{t('ayuda.abrir')}</span> }
    render(<ProveedorDeIdiomaDelPortal lang="fr"><Texto /></ProveedorDeIdiomaDelPortal>)
    expect(await screen.findByText(diccionarioDelPortal('fr')?.['ayuda.abrir'] ?? '¿?')).toBeInTheDocument()
  })
})
