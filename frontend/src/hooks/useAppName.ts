/**
 * useAppName — el nombre que se enseña como marca de la aplicación.
 *
 * Con sesión: `app_name` de la marca de la empresa (`/orgs/{org}/branding`; sin
 * marca propia el backend devuelve su `PROJECT_NAME`). Sin sesión o mientras
 * carga: `PRODUCT_NAME`.
 *
 * PENDIENTE 96: `useLogotipo` lee de la MISMA consulta (misma clave y caché de
 * 5 min) el logotipo subido de la empresa: la cabecera no hace ninguna
 * petición más. Sin logotipo, `undefined` y la cabecera queda como antes.
 */
import { useQuery } from '@tanstack/react-query'
import { useAuth } from '../context/AuthContext'
import { settingsApi } from '../services/api'
import { srcDeLaApi } from '../services/api/urls'
import { PRODUCT_NAME } from '../constants/brand'
import { STALE_5_MIN_MS } from '../constants/timings'

type MarcaDeCabecera = { app_name?: string; logotipo_url?: string | null }

function useMarcaDeCabecera(): MarcaDeCabecera | undefined {
  const { user } = useAuth()
  const org = user?.organization_id ?? null
  const { data } = useQuery({
    queryKey: ['branding', org],
    enabled: !!org,
    queryFn: () => settingsApi.branding(org as string).then(r => r.data as MarcaDeCabecera),
    staleTime: STALE_5_MIN_MS,
    retry: false,
  })
  return data
}

export function useAppName(): string {
  return useMarcaDeCabecera()?.app_name?.trim() || PRODUCT_NAME
}

/** `src` del logotipo subido de la empresa, o `undefined` si no tiene. */
export function useLogotipo(): string | undefined {
  return srcDeLaApi(useMarcaDeCabecera()?.logotipo_url)
}
