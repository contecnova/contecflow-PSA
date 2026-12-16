/**
 * AyudaPage — el manual de contecflow dentro de la aplicación (16-12-2026, PENDIENTE 82; docs/MANUAL.md).
 *
 * `/ayuda` abre la primera página que la persona puede ver; `/ayuda/:pagina`, esa. El índice filtra por la misma
 * matriz de permisos que las pantallas: cada cual ve la ayuda de lo que puede usar. Las páginas escritas para el
 * cliente (`portal`) las ve quien gestiona el portal, y sus textos salen del diccionario del portal.
 */
import { useCallback, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import VisorDelManual from '../components/manual/VisorDelManual'
import { useAuth } from '../context/AuthContext'
import { useAppLang } from '../i18n/AppLangContext'
import { idiomaDelManual } from '../manual/contenido'
import { indiceVisible } from '../manual/indice'
import { PREFIJO_DEL_PORTAL } from '../manual/markdown'

export default function AyudaPage() {
  const { pagina } = useParams()
  const { puede } = useAuth()
  const { t, lang } = useAppLang()
  const idioma = idiomaDelManual(lang)
  const indice = useMemo(() => indiceVisible(p => !p.capacidad || puede(p.capacidad)), [puede])
  // Los 8 diccionarios del portal pesan: se descargan solo si la persona ve sus páginas.
  const { data: portal } = useQuery({
    queryKey: ['manual-textos-del-portal'], queryFn: () => import('../i18n/portalTranslations').then(m => m.PORTAL_TRANSLATIONS),
    enabled: indice.some(s => s.paginas.some(p => p.portal)), staleTime: Infinity,
  })
  const textos = useCallback((clave: string, variables?: Record<string, unknown>) => {
    if (!clave.startsWith(PREFIJO_DEL_PORTAL)) return t(clave, variables)
    return portal?.[idioma][clave.slice(PREFIJO_DEL_PORTAL.length)] ?? ''
  }, [t, portal, idioma])

  return <VisorDelManual indice={indice} pagina={pagina} base="/ayuda" idioma={idioma} t={textos} />
}
