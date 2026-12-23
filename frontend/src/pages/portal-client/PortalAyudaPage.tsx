/**
 * PortalAyudaPage — el manual del cliente, `/portal/ayuda` (16-12-2026, PENDIENTE 82; docs/MANUAL.md).
 *
 * Se abre sin sesión a propósito: explica también cómo entrar y no contiene datos de nadie. Va en el idioma del portal
 * si el manual lo tiene y, si no, en inglés (el de respaldo del portal).
 */
import { useCallback, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { useParams } from 'react-router-dom'
import VisorDelManual from '../../components/manual/VisorDelManual'
import { Cargando, EnlaceBoton } from '../../components/ui'
import { loadLanguage } from '../../i18n/appTranslations.ts'
import { IDIOMA_POR_DEFECTO, idiomaInicialDelPortal, prepararIdiomaDelPortal } from '../../i18n/portalIdiomas'
import { idiomaDelManual } from '../../manual/contenido'
import { indiceVisible } from '../../manual/indice'
import { PREFIJO_DEL_PORTAL } from '../../manual/markdown'
import { textoDelPortal } from './portalClientContext'
import './PortalAyudaPage.css'

const INDICE = indiceVisible(p => !!p.portal)

export default function PortalAyudaPage() {
  const { pagina } = useParams()
  const delPortal = useMemo(() => idiomaInicialDelPortal(), [])
  const idioma = idiomaDelManual(delPortal, IDIOMA_POR_DEFECTO)
  const { data: textos } = useQuery({ queryKey: ['manual-textos', idioma], queryFn: () => loadLanguage(idioma), staleTime: Infinity })
  // PENDIENTE 131: los textos del portal se cargan por idioma (el del manual y el del botón «Volver»).
  const { data: textosDelPortal } = useQuery({ queryKey: ['textos-del-portal', idioma, delPortal], staleTime: Infinity,
    queryFn: () => Promise.all([prepararIdiomaDelPortal(idioma), prepararIdiomaDelPortal(delPortal)]).then(() => true) })
  const t = useCallback((clave: string, variables: Record<string, unknown> = {}) => {
    if (clave.startsWith(PREFIJO_DEL_PORTAL)) return textoDelPortal(idioma, clave.slice(PREFIJO_DEL_PORTAL.length))
    const valor = clave.split('.').reduce<unknown>((o, parte) => (o as Record<string, unknown> | undefined)?.[parte], textos)
    return typeof valor === 'string' ? valor.replace(/\{(\w+)\}/g, (_, v: string) => String(variables[v] ?? '')) : clave
  }, [textos, idioma])

  if (!textos || !textosDelPortal) return <Cargando />
  return (
    <main className="portal-ayuda">
      <EnlaceBoton variant="secondary" to="/portal" icon={<ArrowLeft />}>{textoDelPortal(delPortal, 'ayuda.volver')}</EnlaceBoton>
      <VisorDelManual indice={INDICE} pagina={pagina} base="/portal/ayuda" idioma={idioma} t={t} />
    </main>
  )
}
