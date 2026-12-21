/** Elegir un elemento de la CMDB por código, nombre, host o IP: nunca se teclea un identificador (PENDIENTE 88). */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { cmdbApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { useValorConRetardo } from '../../hooks/useValorConRetardo'
import { SEARCH_DEBOUNCE_MS } from '../../constants/timings'
import { Button, EmptyState, Input } from '../ui'

export interface CiElegible { id: string; code?: string | null; name?: string | null }

export default function SelectorDeCi({ etiqueta, elegido, onElegir }: {
  etiqueta: string; elegido?: string | null; onElegir: (ci: CiElegible) => void
}) {
  const t = useAppT()
  const [texto, setTexto] = useState('')
  const busqueda = useValorConRetardo(texto.trim(), SEARCH_DEBOUNCE_MS)
  const busca = busqueda.length >= 2
  const { data = [], isFetching } = useQuery<CiElegible[]>({
    queryKey: ['cmdb-items', 'selector', busqueda],
    queryFn: () => cmdbApi.sdList({ q: busqueda, page: 1, page_size: 10 }).then(r => r.data),
    enabled: busca,
  })
  return (
    <div className="u-stack-6">
      <Input label={etiqueta} value={texto} onChange={e => setTexto(e.target.value)} hint={t('cmdb88.selector_ayuda')} />
      {busca && !isFetching && data.length === 0 && <EmptyState compacto title={t('cmdb88.sin_resultados')} />}
      {busca && (
        <div className="u-wrap-6">
          {data.map(c => (
            <Button key={c.id} size="sm" variant={elegido === c.id ? 'primary' : 'secondary'} aria-pressed={elegido === c.id} onClick={() => onElegir(c)}>
              <span className="u-mono">{c.code}</span> {c.name}
            </Button>
          ))}
        </div>
      )}
    </div>
  )
}
