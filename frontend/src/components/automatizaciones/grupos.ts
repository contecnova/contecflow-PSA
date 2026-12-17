/** Condiciones de una regla: una sola, o un grupo «todas / alguna» que puede llevar otros grupos dentro. */
import type { CondicionDeRegla } from '../../services/api/tipos-plataforma'

export interface GrupoDeCondiciones { match: string; conditions: CondicionDeRegla[] }

export const esGrupo = (c: CondicionDeRegla | null | undefined) => !!c && ('conditions' in c || 'match' in c)
export const condicionVacia = (): CondicionDeRegla => ({ field: '', operator: 'equals', value: '' })

export function aGrupo(c: CondicionDeRegla | null | undefined): GrupoDeCondiciones {
  if (!c) return { match: 'all', conditions: [] }
  if (esGrupo(c)) return { match: c.match || 'all', conditions: c.conditions || [] }
  return { match: 'all', conditions: [c] }
}

/** Lo que se manda: sin filas a medias ni grupos vacíos; una sola condición viaja suelta, como siempre. */
export function paraGuardar(g: GrupoDeCondiciones): CondicionDeRegla | null {
  const limpiar = (c: CondicionDeRegla): CondicionDeRegla | null => {
    if (!esGrupo(c)) return c.field ? c : null
    const hijas = (c.conditions || []).map(limpiar).filter((x): x is CondicionDeRegla => !!x)
    return hijas.length ? { match: c.match || 'all', conditions: hijas } : null
  }
  const validas = g.conditions.map(limpiar).filter((x): x is CondicionDeRegla => !!x)
  if (!validas.length) return null
  return validas.length === 1 && !esGrupo(validas[0]) ? validas[0] : { match: g.match, conditions: validas }
}
