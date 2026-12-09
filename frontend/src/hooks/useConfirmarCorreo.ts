/**
 * Confirma el cambio del correo propio (PENDIENTE 55) cuando se abre el enlace del correo
 * (`/?confirmar_correo=<token>`) con la sesión iniciada. Quita el token de la barra de direcciones
 * antes de enviarlo, para que no quede en el historial ni se reenvíe al recargar.
 */
import { useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useAppLang } from '../i18n/AppLangContext'
import { usersApi } from '../services/api'

export const PARAMETRO_CONFIRMAR_CORREO = 'confirmar_correo'

export default function useConfirmarCorreo(): void {
  const { user, setUser } = useAuth()
  const { search, pathname } = useLocation()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const { t: traducir } = useAppLang()
  const hecho = useRef(false)

  useEffect(() => {
    if (!user || hecho.current) return
    const params = new URLSearchParams(search)
    const token = params.get(PARAMETRO_CONFIRMAR_CORREO)
    if (!token) return
    hecho.current = true
    params.delete(PARAMETRO_CONFIRMAR_CORREO)
    navigate({ pathname, search: params.toString() }, { replace: true })
    usersApi.confirmarCorreo(token)
      .then(res => {
        setUser(res.data as unknown as import('../context/AuthContext').User)
        qc.invalidateQueries({ queryKey: ['auth-me'] })
        toast.success(traducir('userprofilepanel.correo_confirmado'))
      })
      .catch(() => toast.error(traducir('userprofilepanel.correo_no_confirmado')))
  }, [user, search, pathname, navigate, qc, toast, traducir, setUser])
}
