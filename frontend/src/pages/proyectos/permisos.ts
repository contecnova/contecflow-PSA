import { useAuth } from '../../context/AuthContext'

/** Quién corrige un proyecto, como el servidor (`PATCH /projects/{id}`): quien los dirige y, siendo PM, solo los suyos. */
export function usePuedeEditarProyecto(): (p: { pm_id?: string | null } | null | undefined) => boolean {
  const { user, puede } = useAuth()
  const dirige = puede('proyectos.dirigir')
  const todos = puede('org.administrar')   // administración corrige cualquiera; un PM, los suyos y los que aún no tienen PM
  return p => dirige && !!p && (todos || !p.pm_id || p.pm_id === user?.id)
}
