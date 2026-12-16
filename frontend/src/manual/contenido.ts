/**
 * Las páginas del manual por idioma (docs/MANUAL.md). El castellano es la fuente; lo que no está traducido se enseña en
 * castellano con un aviso. `estado.json` lo escribe `scripts/manual_traducir.py`: qué traducciones están sin revisar.
 */
import estado from './estado.json'
import { partirCabecera } from './markdown'

export type IdiomaDelManual = 'es' | 'en' | 'zh'
export type AvisoDeTraduccion = 'sin_traducir' | 'desfasada' | 'sin_revisar'
export type PaginaCargada = { titulo: string; resumen: string; cuerpo: string; idioma: IdiomaDelManual; aviso?: AvisoDeTraduccion }

const CARGAR: Record<IdiomaDelManual, () => Promise<{ default: Record<string, string> }>> = {
  es: () => import('virtual:manual-es'),
  en: () => import('virtual:manual-en'),
  zh: () => import('virtual:manual-zh'),
}
const ESTADO = estado as Record<string, Partial<Record<IdiomaDelManual, AvisoDeTraduccion>>>

export const idiomaDelManual = (idioma: string, respaldo = 'es'): IdiomaDelManual => (idioma in CARGAR ? idioma : respaldo) as IdiomaDelManual

/** Todas las páginas en `idioma`, con las que falten en castellano. */
export async function cargarManual(idioma: IdiomaDelManual): Promise<Record<string, PaginaCargada>> {
  const [fuente, traducidas] = await Promise.all([CARGAR.es(), CARGAR[idioma]()])
  return Object.fromEntries(Object.entries(fuente.default).map(([id, original]) => {
    const texto = traducidas.default[id]
    return [id, texto
      ? { ...partirCabecera(texto), idioma, aviso: idioma === 'es' ? undefined : ESTADO[id]?.[idioma] }
      : { ...partirCabecera(original), idioma: 'es' as const, aviso: 'sin_traducir' as const }]
  }))
}
