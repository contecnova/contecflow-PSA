/**
 * Listas compartidas de proyectos y de personas (auditoría 22-11-2026, A8 del 04
 * y M5 del 04b).
 *
 * Antes cada pantalla pedía `['projects']` o `['users']` con su propia función
 * (respuesta cruda, filtrada por estado, con `.catch(() => [])`…) y react-query
 * compartía la caché: una pantalla recibía la lista con la forma o el filtro de
 * otra, o un `[]` guardado por un error tragado. Ahora la clave lleva los
 * parámetros (`queryKeys.*.list(params)`) y la función es siempre la misma, así
 * que misma clave = mismos datos. La invalidación por prefijo (`['projects']`,
 * `['users']`) sigue alcanzando a estas listas.
 */
import { useQuery } from '@tanstack/react-query'
import { projectsApi, usersApi } from '../services/api'
import type { FiltrosDeProyectos, ProyectoDeOpciones } from '../services/api/projects'
import type { UserListItem, UserListParams } from '../services/api/users'
import { queryKeys } from '../constants/queryKeys'

const comoLista = <T,>(datos: unknown): T[] => {
  if (Array.isArray(datos)) return datos as T[]
  const items = (datos as { items?: unknown } | null | undefined)?.items
  return Array.isArray(items) ? (items as T[]) : []
}

/** Proyectos visibles para selectores y cruces por id. `params` entra en la clave.
 *  PENDIENTE 138 (22-12-2026): una petición a `/projects/opciones` (código, nombre, estado y columnas propias, sin
 *  coste, avance ni equipo; dos consultas en el servidor). Antes recorría todas las páginas de `/projects` con el
 *  enriquecimiento de cada una (2 peticiones y ~32 consultas con los 366 proyectos de la demo). */
export function useListaDeProyectos(params?: FiltrosDeProyectos, opciones?: { enabled?: boolean }) {
  return useQuery<ProyectoDeOpciones[]>({
    queryKey: queryKeys.projects.list({ ...(params ?? {}), opciones: true }),
    queryFn: () => projectsApi.opciones(params).then((r) => comoLista<ProyectoDeOpciones>(r)),
    enabled: opciones?.enabled ?? true,
  })
}

/** Personas de la empresa (todas las páginas). `params` entra en la clave. */
export function useListaDeUsuarios(params?: UserListParams, opciones?: { enabled?: boolean }) {
  return useQuery<UserListItem[]>({
    queryKey: queryKeys.users.list(params as Record<string, unknown> | undefined),
    queryFn: () => usersApi.list(params).then((r) => comoLista<UserListItem>(r.data)),
    enabled: opciones?.enabled ?? true,
  })
}
