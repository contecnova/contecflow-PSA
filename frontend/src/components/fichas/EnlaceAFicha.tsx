/**
 * El nombre de un objeto que se puede abrir (PENDIENTE 88): tarea, persona, proyecto, cliente, ticket…
 *
 *   <EnlaceAFicha tipo="tarea" id={r.task_id} codigo={r.task_code} nombre={r.task_title} />
 *
 * Tarea y persona se abren encima de la pantalla; lo demás va a su página. Es un enlace de verdad (clic central,
 * copiar dirección). Sin `id`, o si quien mira no puede abrir esa pantalla, queda el texto.
 */
import type { MouseEvent, ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { puedeAbrir } from '../../permisos/navegacion'
import { abrirFicha } from './abrirFicha'
import { rutaDeFicha, SE_ABREN_ENCIMA, type FichaEncima, type TipoDeFicha } from './rutas'
import './EnlaceAFicha.css'

export interface EnlaceAFichaProps {
  tipo: TipoDeFicha
  id?: string | null
  codigo?: string | null
  nombre?: string | null
  /** Contenido propio en lugar de código y nombre. */
  children?: ReactNode
  className?: string
  ariaLabel?: string
}

/** Una ficha de la pantalla en la que ya se está se abre sin perder su pestaña ni sus filtros. */
function sinPerderElSitio(ruta: string, sitio: { pathname: string; search: string }): string {
  const [camino, busqueda = ''] = ruta.split('?')
  if (camino !== sitio.pathname || !busqueda) return ruta
  const p = new URLSearchParams(sitio.search)
  new URLSearchParams(busqueda).forEach((v, k) => p.set(k, v))
  return `${camino}?${p}`
}

export default function EnlaceAFicha({ tipo, id, codigo, nombre, children, className, ariaLabel }: EnlaceAFichaProps) {
  const { puede } = useAuth()
  const sitio = useLocation()
  const contenido = children ?? (codigo && nombre
    ? <><span className="ficha-enlace__codigo">{codigo}</span> {nombre}</>
    : codigo || nombre || '—')
  // La ficha mínima de una persona la da el servidor a cualquiera; el resto, según su pantalla.
  const abre = !!id && (tipo === 'persona' || puedeAbrir(rutaDeFicha(tipo, id), puede))
  if (!id || !abre) return <span className={className}>{contenido}</span>
  const alPulsar = (e: MouseEvent) => {
    e.stopPropagation()
    if (!SE_ABREN_ENCIMA.includes(tipo) || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return
    if (abrirFicha(tipo as FichaEncima, id)) e.preventDefault()
  }
  return (
    <Link to={sinPerderElSitio(rutaDeFicha(tipo, id), sitio)} onClick={alPulsar} aria-label={ariaLabel} className={`ficha-enlace${className ? ` ${className}` : ''}`}>
      {contenido}
    </Link>
  )
}
