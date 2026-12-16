/** Manual de usuario (docs/MANUAL.md, PENDIENTE 82): lector, buscador, pantalla y vigilante del contenido. */
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { render, screen, fireEvent } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'
import { buscarEnElManual } from '../manual/buscar'
import { PORTAL_TRANSLATIONS } from '../i18n/portalTranslations'
import { PORTAL_NAV_GROUPS } from '../pages/portal-client/PortalShell'
import { MANUAL, indiceVisible, paginaDeLaRuta, paginaDelPortal } from '../manual/indice'
import { RUTAS } from '../permisos/navegacion'
import { aBloques, clavesDe, partirCabecera, PREFIJO_DEL_PORTAL } from '../manual/markdown'

const RAIZ = process.cwd()
const CONTENIDO = join(RAIZ, 'src/manual/contenido')
const IDIOMAS = { es, en, zh } as unknown as Record<string, Record<string, unknown>>
const valor = (idioma: string, clave: string) => clave.startsWith(PREFIJO_DEL_PORTAL)
  ? PORTAL_TRANSLATIONS[idioma as 'es'][clave.slice(PREFIJO_DEL_PORTAL.length)]
  : clave.split('.').reduce<unknown>((o, p) => (o as Record<string, unknown> | undefined)?.[p], IDIOMAS[idioma])
const leer = (idioma: string, id: string) => readFileSync(join(CONTENIDO, idioma, `${id}.md`), 'utf8')
const PAGINAS = MANUAL.flatMap(s => s.paginas)
const IDS = PAGINAS.map(p => p.id)

/** Las pantallas de la aplicación y las secciones de Ajustes. */
const AJUSTES = [...readFileSync(join(RAIZ, 'src/pages/settings/catalogoDeAjustes.tsx'), 'utf8').matchAll(/\{ id: '([\w-]+)', grupo:/g)].map(m => `/settings/${m[1]}`)
const SECCIONES_DEL_PORTAL: string[] = PORTAL_NAV_GROUPS.flatMap(g => g.items.map(i => i.id))
const PANTALLAS = [...RUTAS.map(r => r.patron), ...AJUSTES]

/** Cargar el manual y los textos enteros en jsdom pasa del segundo que espera `findBy` por defecto. */
const CARGA = { timeout: 20_000 }

const sesion = vi.hoisted(() => ({ puede: (_c: string): boolean => true }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ puede: sesion.puede, user: { id: 'u1' } }) }))

async function pintar(ruta: string) {
  const { default: AyudaPage } = await import('../pages/AyudaPage')
  const { AppLangProvider } = await import('../i18n/AppLangContext')
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <AppLangProvider><MemoryRouter initialEntries={[ruta]}><Routes>
        <Route path="/ayuda" element={<AyudaPage />} /><Route path="/ayuda/:pagina" element={<AyudaPage />} />
      </Routes></MemoryRouter></AppLangProvider>
    </QueryClientProvider>)
}

describe('lector de Markdown', () => {
  it('separa la cabecera y reconoce cada bloque', () => {
    const { titulo, resumen, cuerpo } = partirCabecera('---\ntitulo: Uno\nresumen: Dos\n---\n## A\n\nTexto\nseguido\n\n1. Uno\n2. Dos\n   - Dentro\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n> [!ojo] Cuidado\n\n![Foto](captura:mi-foto)\n')
    expect([titulo, resumen]).toEqual(['Uno', 'Dos'])
    const bloques = aBloques(cuerpo)
    expect(bloques.map(b => b.tipo)).toEqual(['titulo', 'parrafo', 'lista', 'tabla', 'nota', 'captura'])
    expect(bloques[2]).toMatchObject({ ordenada: true, elementos: [{ texto: 'Uno' }, { texto: 'Dos', hijos: [{ tipo: 'lista' }] }] })
    expect(bloques[3]).toMatchObject({ cabecera: ['a', 'b'], filas: [['1', '2']] })
  })
})

describe('buscador e índice', () => {
  it('encuentra sin acentos por el texto real del botón y lleva a su apartado', () => {
    const paginas = { p: { titulo: 'Horas', resumen: '', cuerpo: '## Uno\n\nNada.\n\n## Dos\n\nPulsa {{a.b}}.', idioma: 'es' as const } }
    const r = buscarEnElManual(paginas, ['p'], 'imputacion', () => 'Nueva imputación')
    expect(r).toMatchObject([{ id: 'p', apartado: 'Dos', ancla: 's2' }])
    expect(buscarEnElManual(paginas, ['p'], 'inexistente', k => k)).toEqual([])
  })
  it('cada cual ve solo la ayuda de lo que puede usar', () => {
    const soloLibres = (p: { capacidad?: string }) => !p.capacidad
    expect(indiceVisible(soloLibres).flatMap(s => s.paginas).every(p => !p.capacidad)).toBe(true)
    expect(paginaDeLaRuta('/invoices', () => true)).toBe('facturas-y-cobros')
    expect(paginaDeLaRuta('/settings/users', () => true)).toBe('admin-personas-y-permisos')
    expect(paginaDeLaRuta('/invoices', soloLibres)).toBeUndefined()
  })
})

describe('pantalla /ayuda', () => {
  beforeEach(() => { localStorage.clear(); localStorage.setItem('contecflow_operator_lang', 'es'); sesion.puede = () => true })
  it('enseña la página con los textos reales de los botones y busca', async () => {
    await pintar('/ayuda/registrar-horas')
    expect(await screen.findByRole('heading', { level: 1, name: 'Registrar tus horas' }, CARGA)).toBeInTheDocument()
    expect(document.querySelector('.doc-md')?.textContent).not.toContain('{{')
    fireEvent.change(screen.getByRole('searchbox', { name: String(valor('es', 'ayuda.buscar')) }), { target: { value: 'cobro' } })
    expect((await screen.findAllByRole('link', { name: /cobro/i })).length).toBeGreaterThan(0)
  })
  it('una página sin permiso no se enseña', async () => {
    sesion.puede = () => false
    await pintar('/ayuda/flujo-oportunidad-a-cobro')
    expect(await screen.findByText(String(valor('es', 'ayuda.no_existe')))).toBeInTheDocument()
  })
})

describe('/portal/ayuda', () => {
  it('sin sesión, solo las páginas del cliente y en inglés si el manual no está en su idioma', async () => {
    localStorage.setItem('portal_lang', 'de')
    const { default: PortalAyudaPage } = await import('../pages/portal-client/PortalAyudaPage')
    render(
      <QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={['/portal/ayuda']}><Routes>
        <Route path="/portal/ayuda" element={<PortalAyudaPage />} />
      </Routes></MemoryRouter></QueryClientProvider>)
    expect(await screen.findByRole('link', { name: 'Zurück zum Portal' })).toHaveAttribute('href', '/portal')
    const indice = await screen.findByRole('navigation', { name: String(valor('en', 'ayuda.indice')) }, CARGA)
    expect(indice.querySelectorAll('a')).toHaveLength(PAGINAS.filter(p => p.portal).length)
  })
})

describe('vigilante del contenido', () => {
  it('el índice y los ficheros son los mismos en los tres idiomas', () => {
    for (const idioma of Object.keys(IDIOMAS)) {
      expect(readdirSync(join(CONTENIDO, idioma)).map(f => f.replace(/\.md$/, '')).sort(), idioma).toEqual([...IDS].sort())
    }
  })
  it('cada pantalla y cada sección de Ajustes tiene su página', () => {
    const sinPagina = PANTALLAS.filter(r => !r.startsWith('/ayuda') && r !== '/403' && !paginaDeLaRuta(r, () => true))
    expect(sinPagina).toEqual([])
    const explicadas = PAGINAS.flatMap(p => p.rutas ?? [])
    expect(explicadas.filter(r => !PANTALLAS.includes(r)), 'rutas que no existen').toEqual([])
    expect(AJUSTES.filter(r => !explicadas.includes(r)), 'ajustes sin página propia').toEqual([])
  })
  it('cada sección del portal de clientes tiene su página', () => {
    expect(SECCIONES_DEL_PORTAL.filter(x => !paginaDelPortal(x))).toEqual([])
    expect(PAGINAS.flatMap(p => p.portal ?? []).filter(x => !SECCIONES_DEL_PORTAL.includes(x)), 'secciones que no existen').toEqual([])
  })
  it('cada sección tiene nombre', () => {
    for (const idioma of Object.keys(IDIOMAS)) for (const s of MANUAL) expect(valor(idioma, `ayuda.seccion_${s.id}`), `${idioma} ${s.id}`).toBeTypeOf('string')
  })
  it.each(Object.keys(IDIOMAS))('en «%s» los botones, los enlaces y las capturas existen', idioma => {
    const fallos: string[] = []
    for (const id of IDS) {
      const md = leer(idioma, id)
      const { titulo, resumen } = partirCabecera(md)
      if (!titulo || !resumen) fallos.push(`${id}: falta título o resumen`)
      for (const c of clavesDe(md)) if (typeof valor(idioma, c) !== 'string') fallos.push(`${id}: {{${c}}}`)
      for (const [, tipo, destino] of md.matchAll(/\]\((manual|app|portal|captura):([^)#]+)[^)]*\)/g)) {
        const existe = tipo === 'manual' ? IDS.includes(destino)
          : tipo === 'app' ? PANTALLAS.includes(destino)
            : tipo === 'portal' ? SECCIONES_DEL_PORTAL.includes(destino)
            : existsSync(join(RAIZ, 'public/manual', idioma, `${destino}.webp`))
        if (!existe) fallos.push(`${id}: ${tipo}:${destino}`)
      }
    }
    expect(fallos).toEqual([])
  })
})
