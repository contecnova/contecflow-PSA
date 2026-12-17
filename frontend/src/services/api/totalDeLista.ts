/** Total de un listado paginado: `meta.total` o, en los que lo mandan en cabecera, `X-Total-Count`. */
export function totalDeLista(respuesta?: { headers?: object; meta?: { total?: number | null } } | null): number {
  const cabecera = (respuesta?.headers as Record<string, unknown> | undefined)?.['x-total-count']
  const total = Number(respuesta?.meta?.total ?? cabecera)
  return Number.isFinite(total) ? total : 0
}
