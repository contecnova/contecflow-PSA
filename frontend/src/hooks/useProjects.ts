import { useQuery } from '@tanstack/react-query'
import type { UseQueryResult } from '@tanstack/react-query'
import { projectsApi } from '../services/api'
import type { ProjectListItem } from '../services/api'
import { queryKeys } from '../constants/queryKeys'
import { STALE_REFERENCE_DATA_MS } from '../constants/timings'

/** Elemento de `GET /projects` (`ProjectListItem` de services/api/projects). */
export type Project = ProjectListItem
// Convenience: all projects with no filter — used in selectors across the app
export function useAllProjects(): UseQueryResult<Project[]> {
  return useQuery<Project[]>({
    queryKey: queryKeys.projects.all(),
    queryFn: () => projectsApi.list({}).then((r) => r.data),
    staleTime: STALE_REFERENCE_DATA_MS,
  })
}
