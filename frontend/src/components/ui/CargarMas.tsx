/**
 * CargarMas — pie de una lista que se pide al servidor por páginas (PENDIENTE 138, 22-12-2026).
 *
 * Dice cuántas hay cargadas de cuántas («Se muestran 50 de 366») y trae la página siguiente sola al llegar al final
 * (un `IntersectionObserver` sobre el propio pie) o con el botón «Cargar más» (teclado, lectores de pantalla y
 * navegadores sin observador). Con todo cargado no pinta nada. Va con `useListaPaginada`.
 */
import { useEffect, useRef } from 'react'
import { Button } from './index'
import { useTextoUi } from './useTextoUi'
import './CargarMas.css'

export interface CargarMasProps {
  cargadas: number
  total: number
  hayMas: boolean
  cargando?: boolean
  onCargar: () => void
  /** Sin carga automática al llegar al final (solo el botón). */
  soloBoton?: boolean
}

export default function CargarMas({ cargadas, total, hayMas, cargando = false, onCargar, soloBoton = false }: CargarMasProps) {
  const t = useTextoUi()
  const pie = useRef<HTMLDivElement | null>(null)
  const cargar = useRef(onCargar)
  useEffect(() => { cargar.current = onCargar }, [onCargar])

  useEffect(() => {
    if (soloBoton || !hayMas || !pie.current || typeof IntersectionObserver === 'undefined') return undefined
    const observador = new IntersectionObserver(entradas => { if (entradas.some(e => e.isIntersecting)) cargar.current() })
    observador.observe(pie.current)
    return () => observador.disconnect()
  }, [hayMas, soloBoton])

  if (!hayMas) return null
  return (
    <div ref={pie} className="ui-cargar-mas">
      <span role="status" aria-live="polite" className="ui-cargar-mas-resumen">
        {t('uikit.mostrando_de', { n: cargadas, total })}
      </span>
      <Button variant="secondary" size="sm" onClick={onCargar} loading={cargando} disabled={cargando}>
        {cargando ? t('uikit.cargando_mas') : t('uikit.cargar_mas')}
      </Button>
    </div>
  )
}
