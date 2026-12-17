/**
 * Enlaces de licencias y activos (PENDIENTE 88). `/alm` abre cada ficha por la dirección: `?id=` (activo),
 * `?licencia=`, `?contrato=` y `?proveedor=`. Dentro de `/alm` se conserva la pestaña y los filtros de donde se viene.
 */
import type { ReactNode } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import EnlaceARuta from '../fichas/EnlaceARuta'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import type { TipoDeFicha } from '../fichas/rutas'

export const PARAMETRO_DE_FICHA = { activo: 'id', licencia: 'licencia', contrato: 'contrato', proveedor: 'proveedor' } as const
export type TipoDeFichaAlm = keyof typeof PARAMETRO_DE_FICHA

/** Los parámetros de la pantalla sin ninguna ficha abierta. */
export function sinFichas(params: URLSearchParams): URLSearchParams {
  const p = new URLSearchParams(params)
  Object.values(PARAMETRO_DE_FICHA).forEach(k => p.delete(k))
  return p
}

export default function EnlaceAlm({ tipo, id, nombre, children }: { tipo: TipoDeFichaAlm; id?: string | null; nombre?: string | null; children?: ReactNode }) {
  const { pathname } = useLocation()
  const [params] = useSearchParams()
  const contenido = children ?? (nombre || '—')
  if (!id) return <>{contenido}</>
  const p = sinFichas(pathname === '/alm' ? params : new URLSearchParams())
  p.set(PARAMETRO_DE_FICHA[tipo], id)
  return <EnlaceARuta a={`/alm?${p}`}>{contenido}</EnlaceARuta>
}

const FICHA_DEL_TITULAR: Record<string, TipoDeFicha> = { user: 'persona', project: 'proyecto', client: 'cliente', asset: 'activo' }

/** Quién tiene una licencia o un equipo; un departamento no tiene ficha y queda en texto. */
export function TitularAlm({ tipo, id, nombre }: { tipo?: string | null; id?: string | null; nombre: string }) {
  const ficha = FICHA_DEL_TITULAR[tipo ?? '']
  return ficha ? <EnlaceAFicha tipo={ficha} id={id} nombre={nombre} /> : <>{nombre}</>
}
