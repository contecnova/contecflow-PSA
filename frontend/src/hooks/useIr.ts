/**
 * Ir a una pantalla desde una tarjeta o una cifra (PENDIENTE 88): `onClick={ir('/risks')}`.
 * Si quien mira no puede abrirla devuelve `undefined` y la tarjeta no parece pulsable.
 */
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { puedeAbrir } from '../permisos/navegacion'

export function useIr() {
  const navigate = useNavigate()
  const { puede } = useAuth()
  return (ruta: string) => (puedeAbrir(ruta, puede) ? () => navigate(ruta) : undefined)
}
