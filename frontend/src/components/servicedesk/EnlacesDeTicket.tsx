/**
 * Piezas comunes de la mesa de servicio para ir de una cosa a otra (PENDIENTE 88): lista de tickets que se abren,
 * buscador de un ticket por número o título y artículo de la base que se lee encima de la pantalla.
 */
import { useEffect, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button, EmptyState, Input, Pulsable } from '../ui'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { ticketsApi } from '../../services/api'
import { useAppT } from '../../i18n/AppLangContext'
import { SEARCH_DEBOUNCE_MS } from '../../constants/timings'
import { SBadge } from '../../pages/service-desk/sdUtils'
import LecturaDeArticulo from './LecturaDeArticulo'
import './sdMercado.css'

export interface TicketEnlazable { id: string; number: string; title: string; status?: string | null }

/** Cada ticket con su código, su título y su estado; se abre al pulsarlo. `accion` añade un botón al final. */
export function ListaDeTickets({ tickets, accion }: { tickets: TicketEnlazable[]; accion?: (t: TicketEnlazable) => ReactNode }) {
  return (
    <ul className="sdm-list">
      {tickets.map(tk => (
        <li key={tk.id} className="sdm-list__item">
          <div className="u-flex1-min0 sdm-wrap"><EnlaceAFicha tipo="ticket" id={tk.id} codigo={tk.number} nombre={tk.title} /></div>
          {tk.status && <SBadge v={String(tk.status)} />}
          {accion?.(tk)}
        </li>
      ))}
    </ul>
  )
}

/** Busca por número o título y entrega el ticket elegido. `excluir`: los que no se ofrecen. */
export function BuscarTicket({ etiqueta, boton, excluir = [], ocupado, onElegir }: {
  etiqueta: string; boton: string; excluir?: string[]; ocupado?: boolean; onElegir: (t: TicketEnlazable) => void
}) {
  const t = useAppT()
  const [texto, setTexto] = useState('')
  const [busqueda, setBusqueda] = useState('')
  useEffect(() => {
    const espera = setTimeout(() => setBusqueda(texto.trim()), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(espera)
  }, [texto])
  const { data, isFetching } = useQuery({
    queryKey: ['sd-tickets', 'buscar', busqueda],
    queryFn: () => ticketsApi.list({ search: busqueda, page_size: 10 }).then(r => r.data),
    enabled: busqueda.length >= 2,
  })
  const encontrados = (data ?? []).filter(x => !excluir.includes(x.id))
  return (
    <div className="u-stack-10">
      <Input label={etiqueta} value={texto} onChange={e => setTexto(e.target.value)} hint={t('soporte88.buscar_ticket_ayuda')} />
      {busqueda.length >= 2 && !isFetching && encontrados.length === 0 && <EmptyState compacto title={t('soporte88.sin_resultados')} />}
      <ListaDeTickets tickets={encontrados} accion={x => (
        <Button size="sm" variant="secondary" disabled={ocupado} onClick={() => onElegir(x)}>{boton}</Button>
      )} />
    </div>
  )
}

/** Un artículo de la base de conocimiento: se lee encima, sin perder el ticket. */
export function ArticuloKb({ id, numero, titulo }: { id?: string | null; numero?: string | null; titulo?: string | null }) {
  const [abierto, setAbierto] = useState(false)
  const texto = [numero, titulo].filter(Boolean).join(' · ') || '—'
  if (!id) return <>{texto}</>
  return <>
    <Pulsable className="ficha-enlace" onClick={() => setAbierto(true)}>{texto}</Pulsable>
    {abierto && <LecturaDeArticulo id={id} onClose={() => setAbierto(false)} />}
  </>
}
