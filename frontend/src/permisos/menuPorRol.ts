/**
 * Menú por rol más corto (PENDIENTE 144, 22-12-2026). La auditoría midió 95 entradas en el menú lateral y hasta 94
 * a la vista de un rol (admin; pm 91). El menú de fábrica de cada rol se ordena ahora en tres niveles:
 *
 * 1. **Lo esencial** (arriba, siempre a la vista): las pantallas del día a día del rol, como mucho 10.
 * 2. **Categorías principales** del rol (plegables, como siempre): las 1–3 de su trabajo.
 * 3. **Más**: el resto de categorías, dentro de un único desplegable.
 *
 * A primer nivel se ven, como mucho, `MAXIMO_PRIMER_NIVEL` (15) entradas: esenciales + categorías principales + «Más».
 * No quita nada: cada pantalla sigue en su categoría (principal o dentro de «Más»), en la búsqueda (⌘K), en los
 * atajos y por su dirección. No cambia permisos: todo llega ya filtrado por la matriz (`navegacion.ts`) y por el
 * menú de la persona o de su rol (`menuPersonal.ts`: sus pestañas ocultas tampoco salen en «Lo esencial» y su orden
 * de categorías se respeta dentro de cada nivel). Las rutas que el rol no puede abrir simplemente no aparecen.
 *
 * Vigilante: `src/__tests__/menuPorRol144.test.ts` (tope por rol, esenciales permitidos y nada inalcanzable).
 */

type Item = { to?: string; divider?: boolean }
type Grupo<I extends Item = Item> = { id?: string; items: I[] }

export interface MenuDeFabrica {
  /** Rutas de «Lo esencial», en este orden. */
  esenciales: string[]
  /** Ids de las categorías que quedan fuera de «Más». */
  principales: string[]
}

/** Tope de entradas a primer nivel (esenciales + categorías principales + «Más»). */
export const MAXIMO_PRIMER_NIVEL = 15
/** Tope de «Lo esencial». */
export const MAXIMO_ESENCIALES = 10

/** Menú de fábrica por rol base (`users.role`). Un rol desconocido usa el de `employee`. */
export const MENU_DE_FABRICA: Record<string, MenuDeFabrica> = {
  // Dirección: los paneles de cada área y su bandeja.
  admin: {
    esenciales: ['/work-dashboard', '/inbox', '/approvals', '/projects-dashboard', '/projects', '/team-dashboard',
      '/finance-dashboard', '/support-dashboard', '/executive', '/settings'],
    principales: ['proyectos', 'negocio', 'analisis'],
  },
  pm: {
    esenciales: ['/work-dashboard', '/inbox', '/tasks', '/time', '/approvals', '/projects-dashboard', '/projects',
      '/gantt', '/risks', '/resources'],
    principales: ['trabajo', 'proyectos', 'negocio'],
  },
  team_lead: {
    esenciales: ['/work-dashboard', '/inbox', '/tasks', '/time', '/approvals', '/team-dashboard', '/projects',
      '/sprints', '/resources/planning', '/absences'],
    principales: ['trabajo', 'proyectos', 'equipo'],
  },
  hr: {
    esenciales: ['/work-dashboard', '/inbox', '/approvals', '/team-dashboard', '/resources', '/absences', '/overtime',
      '/skills', '/performance-reviews', '/training'],
    principales: ['trabajo', 'equipo'],
  },
  employee: {
    esenciales: ['/work-dashboard', '/inbox', '/tasks', '/time', '/absences', '/overtime', '/expenses', '/documents',
      '/projects', '/wiki'],
    principales: ['trabajo', 'proyectos'],
  },
  subcontractor: {
    esenciales: ['/work-dashboard', '/inbox', '/tasks', '/time', '/absences'],
    principales: ['trabajo'],
  },
}

export function menuDeFabrica(rol: string | null | undefined): MenuDeFabrica {
  return MENU_DE_FABRICA[String(rol || '')] ?? MENU_DE_FABRICA.employee
}

export interface PrimerNivel<I extends Item, G extends Grupo<I>> {
  esenciales: I[]
  principales: G[]
  mas: G[]
}

const reales = <I extends Item>(g: Grupo<I>) => g.items.filter(i => !i.divider && i.to)

/**
 * Reparte el menú ya filtrado (permisos + menú de la persona/rol, en su orden) en los tres niveles. Las categorías
 * vacías no cuentan. Si «Más» se quedaría con una sola categoría, esa sube a principal (un desplegable para uno no
 * ahorra nada).
 */
export function primerNivel<I extends Item, G extends Grupo<I>>(grupos: G[], rol: string | null | undefined): PrimerNivel<I, G> {
  const fabrica = menuDeFabrica(rol)
  const conAlgo = grupos.filter(g => reales(g).length > 0)
  const porRuta = new Map<string, I>()
  for (const g of conAlgo) for (const i of reales(g)) if (!porRuta.has(i.to as string)) porRuta.set(i.to as string, i)
  const esenciales = fabrica.esenciales.map(r => porRuta.get(r)).filter((i): i is I => !!i).slice(0, MAXIMO_ESENCIALES)
  let principales = conAlgo.filter(g => fabrica.principales.includes(g.id || ''))
  let mas = conAlgo.filter(g => !fabrica.principales.includes(g.id || ''))
  if (mas.length === 1) { principales = conAlgo; mas = [] }
  return { esenciales, principales, mas }
}

/** Entradas a la vista con todo plegado: esenciales + categorías principales + «Más» (si hay). */
export function entradasDePrimerNivel(n: PrimerNivel<Item, Grupo>): number {
  return n.esenciales.length + n.principales.length + (n.mas.length ? 1 : 0)
}

/** ¿La ruta abierta es (o cuelga de) una de «Lo esencial»? Entonces no se despliega su categoría. */
export function esRutaEsencial(ruta: string, esenciales: Item[]): boolean {
  return esenciales.some(i => !!i.to && (ruta === i.to || ruta.startsWith(i.to + '/')))
}

/** ¿La ruta abierta está en alguna categoría de «Más»? Entonces «Más» se abre solo. */
export function rutaEnMas(ruta: string, mas: Grupo[]): boolean {
  return mas.some(g => reales(g).some(i => ruta === i.to || ruta.startsWith(i.to + '/')))
}
