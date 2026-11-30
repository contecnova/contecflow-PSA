/**
 * Procesos que vienen de un flujo de otro editor (migración 227, docs/BPM.md §12).
 *
 * El backend genera el diagrama con los textos de estructura como fichas `⟦clave|k=v|_=alternativa⟧`
 * (`app/services/bpm/flujos/grafo.py::ficha`) para que la huella no dependa del idioma. Aquí se
 * traducen antes de abrir el diagrama:
 * - `⟦i18n|es=…|en=…|zh=…|_=…⟧`: un nombre que el origen guarda en varios idiomas (fases de demanda).
 * - `⟦clave|…⟧`: `t(clave, params)`; si la clave no tiene texto, la alternativa `_` (o la clave).
 * Los valores llegan escapados en XML: se desescapan para traducir y el resultado se vuelve a escapar.
 */
import { xmlEsc } from './generadorBpmn'
import type { TipoDeFlujoBpmn, UsoDeFlujoBpmn } from '../../services/api/tipos-documentos'

type Traducir = (k: string, p?: Record<string, unknown>) => string

export const TIPOS_DE_FLUJO: TipoDeFlujoBpmn[] = [
  'aprobacion', 'automatizacion_regla', 'automatizacion_flujo', 'demanda',
  'estados_proyecto', 'disenador_sd', 'politica', 'ciclo_ticket',
]

/** Valor del filtro por origen: todos, los del catálogo y propios, o un tipo de flujo. */
export type FiltroDeOrigen = 'todos' | 'bpm' | TipoDeFlujoBpmn

const FICHA = /⟦([^⟦⟧|]+)((?:\|[^⟦⟧|]*)*)⟧/g

function desescapar(s: string): string {
  return s.replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
}

/** Traduce una ficha ya separada (clave y `k=v`). Exportada para las pruebas. */
export function traducirFicha(t: Traducir, lang: string, clave: string, params: Record<string, string>): string {
  if (clave === 'i18n') return params[lang] || params.es || params._ || Object.values(params)[0] || ''
  const texto = t(clave, params)
  return texto && texto !== clave ? texto : (params._ ?? clave)
}

/** Lee los parámetros `|k=v|k2=v2` de una ficha. */
export function leerParametros(cola: string): Record<string, string> {
  const params: Record<string, string> = {}
  cola.split('|').slice(1).forEach(parte => {
    const i = parte.indexOf('=')
    if (i > 0) params[parte.slice(0, i)] = parte.slice(i + 1)
  })
  return params
}

/** Texto (no XML) con fichas → texto traducido. Para etiquetas fuera del diagrama (el paso atascado). */
export function traducirTexto(t: Traducir, lang: string, texto: string): string {
  return texto.replace(FICHA, (_m, clave: string, cola: string) => traducirFicha(t, lang, clave, leerParametros(cola)))
}

/** XML BPMN de un proceso de flujo → el mismo XML con las fichas traducidas al idioma de quien mira. */
export function traducirDiagramaDeFlujo(xml: string, t: Traducir, lang: string): string {
  return xml.replace(FICHA, (_m, clave: string, cola: string) => {
    const params = Object.fromEntries(Object.entries(leerParametros(cola)).map(([k, v]) => [k, desescapar(v)]))
    return xmlEsc(traducirFicha(t, lang, desescapar(clave), params))
  })
}

/** Nombre del paso atascado: texto o `{es, en, zh}` (fases de demanda). */
export function textoDelPaso(t: Traducir, lang: string, paso: NonNullable<UsoDeFlujoBpmn['atasco']>['paso']): string {
  if (typeof paso === 'string') return traducirTexto(t, lang, paso)
  return paso[lang] || paso.es || Object.values(paso)[0] || ''
}

/** Horas → texto corto («3,5 h», «2,1 d»). `null`: «sin datos». */
export function textoDeHoras(t: Traducir, horas: number | null | undefined, lang: string): string {
  if (horas === null || horas === undefined) return t('bpm_flujos.sin_datos')
  const nf = new Intl.NumberFormat(lang, { maximumFractionDigits: 1 })
  return horas >= 48 ? t('bpm_flujos.n_dias', { n: nf.format(horas / 24) }) : t('bpm_flujos.n_horas', { n: nf.format(horas) })
}
