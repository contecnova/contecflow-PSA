/** Enlace a una pantalla (con sus filtros en la dirección); sin permiso para abrirla queda el texto. */
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { puedeAbrir } from '../../permisos/navegacion'
import './EnlaceAFicha.css'

export default function EnlaceARuta({ a, children }: { a: string; children: ReactNode }) {
  const { puede } = useAuth()
  return puedeAbrir(a, puede) ? <Link to={a} className="ficha-enlace">{children}</Link> : <>{children}</>
}
