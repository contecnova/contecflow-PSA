/** Estado de un PR y de un despliegue: el mismo distintivo en la tabla y en la ficha. */
import type { EstadoDeDespliegue, EstadoDePullRequest } from '../../services/api/tipos-proyectos'
import { StatusBadge } from '../ui'
import type { StatusBadgeKind } from '../ui/StatusBadge'
import { useAppT } from '../../i18n/AppLangContext'

const TONO_PR: Record<EstadoDePullRequest, StatusBadgeKind> = { open: 'success', draft: 'neutral', merged: 'purple', closed: 'danger' }
const TONO_DESPLIEGUE: Record<EstadoDeDespliegue, StatusBadgeKind> = {
  pending: 'warning', running: 'accent', success: 'success', failure: 'danger', cancelled: 'neutral',
}

export function EstadoDePr({ status }: { status: EstadoDePullRequest }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_PR[status]}>{t(`git_integration.status_${status}`)}</StatusBadge>
}

export function EstadoDeDespliegueGit({ status }: { status: EstadoDeDespliegue }) {
  const t = useAppT()
  return <StatusBadge kind={TONO_DESPLIEGUE[status]}>{t(`git_integration.status_${status}`)}</StatusBadge>
}

export const ESTADOS_DE_PR = Object.keys(TONO_PR) as EstadoDePullRequest[]
export const ESTADOS_DE_DESPLIEGUE = Object.keys(TONO_DESPLIEGUE) as EstadoDeDespliegue[]
