// PENDIENTE 66 (10-12-2026): vigilante del menú de Configuración. Recorre TODAS las
// entradas (`SECCIONES_DE_AJUSTES`) y falla si alguna no lleva a una pantalla: ruta que
// no existe en el router, fichero o export que no existe, enlace a herramienta sin ruta,
// ruta antigua sin redirección o id antiguo que apunta a una sección retirada. También
// los enlaces literales `/settings/<id>` del resto de pantallas. Ver docs/CONFIGURACION.md.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { IDS_ANTIGUOS, SECCIONES_DE_AJUSTES } from '../pages/settings/catalogoDeAjustes'
import { RUTAS_ANTIGUAS } from '../rutasAntiguas'
import { NAV_GROUPS } from '../components/layout/menuLateral'

const raiz = resolve(__dirname, '..')
const leer = (f: string) => readFileSync(resolve(raiz, f), 'utf8')
const app = leer('App.tsx')
const catalogo = leer('pages/settings/catalogoDeAjustes.tsx')
const secciones = leer('pages/SettingsPageSections.tsx')
const rutas = new Set([...app.matchAll(/<Route path="([^"]+)"/g)].map(m => m[1]))
const ids = new Set(SECCIONES_DE_AJUSTES.map(s => s.id))

/** Fichero real de un `import('…')` relativo a pages/settings. */
function ficheroDe(rel: string): string | undefined {
  const base = resolve(raiz, 'pages/settings', rel)
  return ['.tsx', '.ts', '/index.tsx', '/index.ts'].map(e => base + e).find(existsSync)
}

/** Destino declarado de cada entrada, leído de su línea del catálogo. */
function destinoDe(id: string): { tipo: 'pagina' | 'seccion' | 'enlace' | 'aprobaciones'; valor: string } | null {
  const linea = catalogo.split('\n').find(l => l.includes(`{ id: '${id}', grupo:`))
  if (!linea) return null
  const imp = linea.match(/import\('([^']+)'\)/)
  if (imp) return { tipo: 'pagina', valor: imp[1] }
  const sec = linea.match(/seccionDe\('([^']+)'\)/)
  if (sec) return { tipo: 'seccion', valor: sec[1] }
  const enl = linea.match(/enlace: '([^']+)'/)
  if (enl) return { tipo: 'enlace', valor: enl[1] }
  if (/componente: FlujosDeAprobacion/.test(linea)) return { tipo: 'aprobaciones', valor: '../ApprovalsPage' }
  return null
}

describe('menú de Configuración: cada entrada lleva a una pantalla', () => {
  it('el router tiene /settings y /settings/:seccion, y el menú lateral apunta a /settings', () => {
    expect(rutas.has('/settings')).toBe(true)
    expect(rutas.has('/settings/:seccion')).toBe(true)
    const grupo = NAV_GROUPS.find(g => g.id === 'configuracion')
    expect(grupo?.items.map(i => i.to)).toEqual(['/settings'])
  })

  it.each(SECCIONES_DE_AJUSTES.map(s => [s.id]))('%s', (id) => {
    const destino = destinoDe(id)
    expect(destino, `${id}: la línea del catálogo no declara import, seccionDe ni enlace`).not.toBeNull()
    if (!destino) return
    if (destino.tipo === 'enlace') {
      expect(rutas.has(destino.valor), `${id} → ${destino.valor} no existe en App.tsx`).toBe(true)
      return
    }
    if (destino.tipo === 'seccion') {
      const exportada = new RegExp(`export (async )?(function|const) ${destino.valor}\\b|export \\{[^}]*\\b${destino.valor}\\b`)
      expect(exportada.test(secciones), `${id} → SettingsPageSections no exporta ${destino.valor}`).toBe(true)
      return
    }
    const f = ficheroDe(destino.valor)
    expect(f, `${id} → ${destino.valor} no existe`).toBeTruthy()
    expect(/export default/.test(readFileSync(f as string, 'utf8')), `${id} → ${destino.valor} sin export default`).toBe(true)
  })

  it('cada ruta antigua redirige a su sección', () => {
    for (const s of SECCIONES_DE_AJUSTES.filter(x => x.rutaAntigua)) {
      const r = RUTAS_ANTIGUAS.find(x => x.desde === s.rutaAntigua)
      expect(r?.hasta, s.rutaAntigua).toBe(`/settings/${s.id}`)
    }
  })

  it('los ids antiguos apuntan a secciones que existen', () => {
    for (const [viejo, nuevo] of Object.entries(IDS_ANTIGUOS)) {
      expect(ids.has(nuevo.split('?')[0]), `${viejo} → ${nuevo}`).toBe(true)
    }
  })

  it('los enlaces /settings/<id> del resto de pantallas apuntan a una sección', () => {
    const rotos: string[] = []
    const recorrer = (dir: string) => {
      for (const n of readdirSync(dir)) {
        const p = join(dir, n)
        if (statSync(p).isDirectory()) { if (n !== '__tests__' && n !== 'node_modules') recorrer(p); continue }
        if (!/\.(tsx?|jsx?)$/.test(n)) continue
        const src = readFileSync(p, 'utf8')
        // Solo navegación (to=, navigate(, href=, to:), no las llamadas a la API (`api.get('/settings/…')`).
        for (const m of src.matchAll(/(?:to=\{?|navigate\(|href=\{?|to:\s*)['"`]\/settings\/([a-z0-9-]+)/g)) {
          if (!ids.has(m[1]) && !IDS_ANTIGUOS[m[1]]) rotos.push(`${p.slice(raiz.length)} → /settings/${m[1]}`)
        }
      }
    }
    recorrer(raiz)
    expect(rotos).toEqual([])
  }, 60_000)   // recorre todo src/ (en OneDrive tarda más de los 5 s por defecto)

  // Medido 10-12-2026: 12 secciones pintaban `<Spinner/>` mientras faltara el borrador
  // (`if (isLoading || !b)`); si la carga fallaba se quedaban «cargando» para siempre
  // («Mi cuaderno se queda tieso»). Quien espera así un dato tiene que pintar el error.
  it('ninguna sección se queda cargando para siempre si la carga falla', () => {
    const sinError: string[] = []
    for (const s of SECCIONES_DE_AJUSTES) {
      const d = destinoDe(s.id)
      if (d?.tipo !== 'pagina') continue
      const src = readFileSync(ficheroDe(d.valor) as string, 'utf8')
      const esperaSinFin = src.split('\n').some(l =>
        /if \((.*\|\|\s*)?!\w+(\.\w+)?\) return <(Spinner|Cargando)\b/.test(l) && !/isLoading\)/.test(l))
      if (esperaSinFin && !/isError|EstadoDeError/.test(src)) sinError.push(s.id)
    }
    expect(sinError).toEqual([])
  })
})
