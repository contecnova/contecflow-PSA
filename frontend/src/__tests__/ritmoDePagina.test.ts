// @vitest-environment node
// Punto 11 de diseño (30-11-2026): ritmo de página, acciones de fila y piezas pequeñas con borde.
// Ver docs/GUIA_DE_DISENO.md §8 («Separación entre bloques de la página») y §8.1.1.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect } from 'vitest'
import { recuentoRitmo, COMPROBACIONES_RITMO } from '../../scripts/kit/comprobarRitmo.mjs'
import { recuentoTarjetas } from '../../scripts/kit/comprobarTarjetas.mjs'

const RAIZ = path.resolve(__dirname, '../..')
const leer = (rel: string) => fs.readFileSync(path.join(RAIZ, rel), 'utf8')
const PENDIENTES = JSON.parse(leer('kit-pendientes.json'))

describe('ritmo de página (vigilante `ritmo`)', () => {
  it('ningún bloque de página supera su cupo de margenSobreElHueco', () => {
    const r = recuentoRitmo(RAIZ)
    for (const c of COMPROBACIONES_RITMO) {
      for (const [f, n] of Object.entries(r[c] as Record<string, number>)) {
        expect(n, `${c} ${f}`).toBeLessThanOrEqual(PENDIENTES.ritmo?.[c]?.[f] ?? 0)
      }
    }
  }, 60_000)  // recorre todo src: más de 5 s en un disco lento (01-12-2026)
  it('las tres formas de página son la misma pila: hueco común y márgenes anulados', () => {
    const css = leer('src/index.css')
    expect(css).toMatch(/\.page-content > :not\(\.pagehead-cabecera\),\s*\.ds-page > :not\(\.pagehead-cabecera\),\s*\.page-shell--incrustada > :not\(\.pagehead-cabecera\) \{ margin-block: 0; \}/)
    expect(css).toMatch(/\.page-shell--incrustada \{\s*display: flex;\s*flex-direction: column;\s*gap: var\(--space-5\);/)
    // Envoltorio sin clase o panel de pestaña sin clase: se apila igual.
    expect(css).toMatch(/:where\(\.page-content, \.ds-page, \.page-shell--incrustada\) > :where\(div:not\(\[class\]\), \[role="tabpanel"\]:not\(\[class\]\)\)/)
  })
  it('ninguna hoja vuelve a poner margen con !important a las pestañas de una página', () => {
    expect(leer('src/pages/ALMPage.css')).not.toMatch(/\.alm-tabs\s*\{[^}]*!important/)
    expect(leer('src/pages/TimesheetsPage.css')).not.toMatch(/\.ts-tabs\s*\{[^}]*margin-bottom/)
    expect(leer('src/pages/TasksPage.css')).not.toMatch(/\.ds-row-wrap\.tsk-pills|\.ds-toolbar\.tsk-toolbar/)
  })
})

describe('acciones de fila: AccionesDeFila', () => {
  it('el kit la exporta y pone `sm` a los botones de dentro', () => {
    const kit = leer('src/components/ui/index.tsx')
    expect(kit).toMatch(/export function AccionesDeFila\(/)
    expect(kit).toMatch(/<div className=\{`ui-acciones\$\{className \? ` \$\{className\}` : ''\}`\}>\s*<ZonaDeBotones tamano="sm">/)
  })
  it('nadie pinta `<div className="ui-acciones">` a mano fuera del kit', () => {
    const pendientes = new Set<string>()  // 30-11-2026: los dos de BPM ya usan AccionesDeFila
    const malos: string[] = []
    const recorrer = (dir: string) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        const p = path.join(dir, e.name)
        if (e.isDirectory()) { if (e.name !== 'ui' && e.name !== '__tests__') recorrer(p); continue }
        if (!e.name.endsWith('.tsx')) continue
        const rel = path.relative(RAIZ, p).split(path.sep).join('/')
        if (!pendientes.has(rel) && fs.readFileSync(p, 'utf8').includes('<div className="ui-acciones">')) malos.push(rel)
      }
    }
    recorrer(path.join(RAIZ, 'src'))
    expect(malos).toEqual([])
  }, 60_000)
})

describe('piezas pequeñas con borde al kit (tarjetaAMano)', () => {
  it('cupo 0: ninguna regla de tarjeta propia', () => {
    const r = recuentoTarjetas(RAIZ)
    expect(r.tarjetaAMano).toEqual({})
  }, 60_000)
  it('cada pieza usa la del kit', () => {
    expect(leer('src/pages/SearchPage.tsx')).toMatch(/<Segmentado aria-label=\{_t\('search_page\.modo'\)\}/)
    expect(leer('src/pages/SearchPage.css')).not.toMatch(/\.srch-modes?\s*\{/)
    expect(leer('src/pages/GrcAuditoriaYAprobaciones.tsx')).not.toMatch(/grc-card-14/)
    expect(leer('src/pages/BPMPage.tsx')).not.toMatch(/bpmp-step__box/)
    expect(leer('src/pages/CapacityPage.tsx')).toMatch(/className="ui-chip cap-plan"/)
    expect(leer('src/components/planificador/VistasDeTrabajo.tsx')).toMatch(/ds-card ds-card--inset plan-cal__dia/)
    expect(leer('src/components/layout/Layout.tsx')).toMatch(/<IconButton variante="caja" onClick=\{onLogout\}/)
  })
})
