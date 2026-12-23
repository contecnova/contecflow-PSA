import { useQuery } from '@tanstack/react-query'
import type { UseQueryResult } from '@tanstack/react-query'
import { projectsApi } from '../services/api'
import type { ProyectoDeOpciones } from '../services/api/projects'
import { queryKeys } from '../constants/queryKeys'
import { STALE_REFERENCE_DATA_MS } from '../constants/timings'

/** Elemento de `GET /projects/opciones` (PENDIENTE 138: lista ligera, sin coste, avance ni equipo). */
export type Project = ProyectoDeOpciones
// Todos los proyectos visibles, para selectores: una petición (antes, todas las páginas de `/projects`).
export function useAllProjects(): UseQueryResult<Project[]> {
  return useQuery<Project[]>({
    queryKey: queryKeys.projects.all(),
    queryFn: () => projectsApi.opciones(),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
}
