/**
 * useListaPaginada — una lista larga pedida al servidor página a página (PENDIENTE 138, 22-12-2026).
 *
 * Sustituye al recorrido de todas las páginas (`todasLasPaginas`) en las listas de tareas y proyectos: se pide la
 * primera página con los filtros y el orden (que van en la clave) y las siguientes cuando la persona llega al final
 * (`cargarMas`, que llaman la lista virtualizada del kit al acercarse al final o el botón «Cargar más»). El total
 * real llega del servidor (`meta.total`), así que «N de M» y los recuentos no dependen de lo cargado.
 */
import { keepPreviousData, useInfiniteQuery, type QueryKey } from '@tanstack/react-query'

export interface PaginaDeLista<T> { items: T[]; total: number }

export interface ListaPaginada<T> {
  items: T[]
  total: number
  isLoading: boolean
  hayMas: boolean
  cargandoMas: boolean
  cargarMas: () => void
}

/** Lo que devuelve un listado paginado del cliente de API: los elementos y el total de `meta` o de la cabecera. */
export function aPagina<T>(r: { data: unknown; meta?: { total?: number }; headers?: unknown }): PaginaDeLista<T> {
  const d = r.data as T[] | { items?: T[]; total?: number }
  const items = Array.isArray(d) ? d : (d?.items ?? [])
  const cabecera = (r.headers as Record<string, unknown> | undefined)?.['x-total-count']
  const total = Number(r.meta?.total ?? cabecera ?? (Array.isArray(d) ? undefined : d?.total) ?? items.length)
  return { items, total }
}

export default function useListaPaginada<T>(
  clave: QueryKey,
  pedir: (pagina: number) => Promise<PaginaDeLista<T>>,
  opciones?: { enabled?: boolean },
): ListaPaginada<T> {
  const consulta = useInfiniteQuery({
    queryKey: clave,
    queryFn: ({ pageParam }) => pedir(pageParam),
    initialPageParam: 1,
    getNextPageParam: (ultima, todas) => {
      const cargadas = todas.reduce((n, p) => n + p.items.length, 0)
      return ultima.items.length > 0 && cargadas < ultima.total ? todas.length + 1 : undefined
    },
    // Al cambiar un filtro se sigue viendo lo anterior hasta que llega lo nuevo (sin parpadeo a vacío).
    placeholderData: keepPreviousData,
    enabled: opciones?.enabled ?? true,
  })
  const paginas = consulta.data?.pages ?? []
  return {
    items: paginas.flatMap(p => p.items),
    total: paginas.length ? paginas[paginas.length - 1].total : 0,
    isLoading: consulta.isLoading,
    hayMas: !!consulta.hasNextPage,
    cargandoMas: consulta.isFetchingNextPage,
    cargarMas: () => { if (consulta.hasNextPage && !consulta.isFetchingNextPage) void consulta.fetchNextPage() },
  }
}
