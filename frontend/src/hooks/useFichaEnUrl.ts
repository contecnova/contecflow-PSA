/**
 * La ficha abierta vive en la dirección (`?id=…`): se puede enlazar, compartir y cerrar con «atrás» (PENDIENTE 88).
 *
 *   const [id, abrir, cerrar] = useFichaEnUrl()
 */
import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

export function useFichaEnUrl(parametro = 'id'): [string | null, (id: string) => void, () => void] {
  const [params, setParams] = useSearchParams()
  const poner = useCallback((id: string | null) => setParams(previos => {
    const p = new URLSearchParams(previos)
    if (id) p.set(parametro, id)
    else p.delete(parametro)
    return p
  }, { replace: !id }), [setParams, parametro])
  return [params.get(parametro), poner, useCallback(() => poner(null), [poner])]
}
