/**
 * Pide todas las páginas de un listado paginado y devuelve los elementos juntos.
 *
 * Auditoría 2026-11: los selectores de proyecto, persona y tarea llamaban a
 * `/projects`, `/users` o `/tasks` sin `page` y la API devuelve 50 por defecto:
 * con más, los demás no aparecían nunca y nada avisaba. Si quien llama pide una
 * página concreta (`page`), se respeta y se hace una sola petición.
 */
import type { AxiosResponse } from 'axios'
import api from './_core'

// El máximo que aceptan todos estos listados (`/projects` admite 200).
const TAMANO_DE_PAGINA = 200
// PENDIENTE 88: sabiendo el total, el resto de páginas va en tandas y no una detrás de otra.
const PAGINAS_A_LA_VEZ = 4

export async function todasLasPaginas<T>(path: string, params?: Record<string, unknown>): Promise<AxiosResponse<T[]>> {
  if (params && params.page != null) return api.get(path, { params })
  const tamano = TAMANO_DE_PAGINA
  // `limit` es un alias viejo de `page_size` en algunos listados: con él la
  // página llegaría más corta y el recorrido se pararía antes de tiempo.
  const { limit: _limit, page_size: _ps, ...resto } = params || {}
  const pedir = async (pagina: number) => {
    const res = await api.get(path, { params: { ...resto, page: pagina, page_size: tamano } }) as AxiosResponse<T[]> & { meta?: { total?: number } }
    const body = res.data as unknown
    const lote: T[] = Array.isArray(body) ? body : ((body as { items?: T[] })?.items ?? [])
    return { res, lote }
  }
  const { res: primera, lote: primerLote } = await pedir(1)
  let items: T[] = primerLote
  const total = primera.meta?.total
  if (primerLote.length === tamano && typeof total === 'number') {
    const ultima = Math.ceil(total / tamano)
    for (let desde = 2; desde <= ultima; desde += PAGINAS_A_LA_VEZ) {
      const tanda = Array.from({ length: Math.min(PAGINAS_A_LA_VEZ, ultima - desde + 1) }, (_, i) => pedir(desde + i))
      items = items.concat(...(await Promise.all(tanda)).map(r => r.lote))
    }
  } else if (primerLote.length === tamano) {
    for (let pagina = 2; ; pagina += 1) {
      const { lote } = await pedir(pagina)
      items = items.concat(lote)
      if (lote.length < tamano) break
    }
  }
  const meta = { ...((primera as { meta?: object }).meta || {}), total: items.length, page: 1, page_size: items.length }
  return Object.assign({}, primera, { data: items, meta })
}
