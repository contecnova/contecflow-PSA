/** Tipos de `comprobarCss.mjs` (comprobación de CSS de la migración al kit). */
export interface HallazgoCss { linea: number; texto: string }
export type ComprobacionCss = 'mayusculas' | 'monoespaciada' | 'colorLiteral' | 'altoFijoControl' | 'minAltoCampo' | 'selectorDsInput' | 'botonDeIcono'
export const COMPROBACIONES_CSS: ComprobacionCss[]
export function analizarCss(texto: string): Record<ComprobacionCss, HallazgoCss[]>
export function hojasFueraDelKit(raiz: string): string[]
export function recuentoCss(raiz: string): Record<string, Record<string, number>>
