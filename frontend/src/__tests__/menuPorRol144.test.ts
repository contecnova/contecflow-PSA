// PENDIENTE 144 (22-12-2026): menú por rol más corto. Con todo plegado, cada rol ve como mucho
// MAXIMO_PRIMER_NIVEL entradas (esenciales + categorías principales + «Más»), y nada deja de ser alcanzable: cada
// pantalla permitida sigue en su categoría (principal o dentro de «Más»). Las capacidades por rol se leen del
// catálogo del backend (`app/core/capacidades.py`), como en `matrizDePermisos.test.tsx`.
import { describe, expect, it } from 'vitest'
import { NAV_GROUPS } from '../components/layout/menuLateral'
import { aplicarMenu } from '../permisos/menuPersonal'
import { puedeAbrir } from '../permisos/navegacion'
import type { Capacidad } from '../permisos/capacidades'
import {
  MAXIMO_ESENCIALES, MAXIMO_PRIMER_NIVEL, MENU_DE_FABRICA, entradasDePrimerNivel, esRutaEsencial, primerNivel, rutaEnMas,
} from '../permisos/menuPorRol'
import { puedeComo } from './capacidadesDelBackend'

const ROLES = ['admin', 'pm', 'team_lead', 'hr', 'employee', 'subcontractor']

const menuDe = (rol: string) => {
  const puede = puedeComo(rol) as (c: Capacidad) => boolean
  return NAV_GROUPS.map(g => ({ ...g, items: g.items.filter(i => i.divider || !i.to || puedeAbrir(i.to, puede)) }))
}
const rutas = (gs: { items: { to?: string; divider?: boolean }[] }[]) =>
  gs.flatMap(g => g.items.filter(i => !i.divider && i.to).map(i => i.to as string))

describe('menú por rol (PENDIENTE 144)', () => {
  it.each(ROLES)('%s: como mucho 15 entradas a primer nivel y nada inalcanzable', rol => {
    const grupos = menuDe(rol)
    const n = primerNivel(grupos, rol)
    expect(n.esenciales.length).toBeLessThanOrEqual(MAXIMO_ESENCIALES)
    expect(entradasDePrimerNivel(n)).toBeLessThanOrEqual(MAXIMO_PRIMER_NIVEL)
    // Todo lo permitido sigue en una categoría a la vista o dentro de «Más».
    expect(new Set(rutas([...n.principales, ...n.mas]))).toEqual(new Set(rutas(grupos)))
  })

  it.each(ROLES)('%s: cada esencial existe en el menú y el rol puede abrirla', rol => {
    const puede = puedeComo(rol) as (c: Capacidad) => boolean
    const delMenu = new Set(rutas(NAV_GROUPS))
    for (const r of MENU_DE_FABRICA[rol].esenciales) {
      expect(delMenu.has(r), r).toBe(true)
      expect(puedeAbrir(r, puede), `${rol} ${r}`).toBe(true)
    }
    const ids = new Set(NAV_GROUPS.map(g => g.id))
    for (const c of MENU_DE_FABRICA[rol].principales) expect(ids.has(c), c).toBe(true)
  })

  it('respeta el menú de la persona: lo oculto no sale en «Lo esencial» y su orden de categorías se mantiene', () => {
    const pref = { version: 1, orden: ['negocio', 'proyectos'], ocultas: { trabajo: ['/inbox'] }, orden_pestanas: {} }
    const n = primerNivel(aplicarMenu(menuDe('pm'), pref), 'pm')
    expect(n.esenciales.map(i => i.to)).not.toContain('/inbox')
    expect(n.principales.map(g => g.id).slice(0, 2)).toEqual(['negocio', 'proyectos'])
  })

  it('un rol desconocido usa el menú del empleado; la ruta decide qué se despliega', () => {
    const n = primerNivel(menuDe('employee'), 'rol_que_no_existe')
    expect(n.esenciales.map(i => i.to)).toEqual(primerNivel(menuDe('employee'), 'employee').esenciales.map(i => i.to))
    expect(esRutaEsencial('/projects/7', n.esenciales)).toBe(true)
    expect(esRutaEsencial('/projects-dashboard', n.esenciales)).toBe(false)
    const pm = primerNivel(menuDe('pm'), 'pm')
    expect(rutaEnMas('/service-desk', pm.mas)).toBe(true)
    expect(rutaEnMas('/projects', pm.mas)).toBe(false)
  })
})
