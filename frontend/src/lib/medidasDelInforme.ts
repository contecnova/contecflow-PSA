/**
 * Lo que mide cada control del informe de cumplimiento, en texto para personas (PENDIENTE 71, 10-12-2026).
 *
 * El servidor manda `measured` como un objeto de claves técnicas (`rows_checked`, `audit_chain_head`, `checkpoint`…).
 * Aquí cada medida se pinta con su rótulo traducido (`grc.medido_<clave>`), nunca con la clave:
 *   · booleanos → Sí / No; nulos → «—»;
 *   · fechas ISO → formato regional; porcentajes (`*_pct`) y cantidades → formateador de números; importes `*_usd`;
 *   · listas → unidas; objetos anidados → sub-lista con sus rótulos;
 *   · `mode` → su texto (`grc.medido_modo_<valor>`); `evidence` y `reason` ya llegan legibles y van tal cual.
 * Una clave sin rótulo no debería llegar nunca: la vigila `tests/test_medidas_del_informe_con_rotulo.py`
 * (todas las claves que produce el servidor tienen `grc.medido_*` en es, en y zh). Si aun así llegara, se pinta
 * humanizada, no la clave en bruto.
 */
import { fmtCurrency, fmtDateTime, fmtNumber } from '../utils/helpers'
import { etiquetaDeCodigo, humanizar } from './legible'

type Traducir = (clave: string, vars?: Record<string, unknown>) => string

/** Una medida lista para pintar: rótulo, valor en texto (si es simple) o sub-medidas (si es un objeto o una lista de objetos). */
export interface MedidaVista {
  etiqueta: string
  valor?: string
  hijos?: MedidaVista[]
}

const FECHA_ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/
const ES_IMPORTE = /_([a-z]{3})$/
const IMPORTES = new Set(['usd'])

/** Claves cuyo valor es un texto ya legible para la persona (el servidor lo escribe en su idioma). */
const TEXTO_TAL_CUAL = new Set(['evidence', 'reason'])

/** Medidas cuyo texto es un código con su traducción (`grc.medido_valor_<código>`); el resto (correos, dominios, códigos de solicitud) va tal cual. */
const CLAVES_DE_CODIGOS = new Set(['bot_provider', 'external_stt_configured', 'methods', 'capabilities', 'dialect', 'environment'])

/** Objetos cuyas claves son DATOS (un estado, un nivel, un módulo, un conector…) y no nombres de medida. */
const CLAVES_DE_DATOS = new Set(['connectors', 'metrics_by_state', 'documents_by_own_classification', 'module_documents',
  'sensitive_columns', 'by_layer_pct_90d'])

/** Rótulo de una clave de medida; si no está traducida, la clave humanizada (nunca la clave en bruto). */
export function rotuloDeMedida(t: Traducir, clave: string): string {
  const clavei18n = `grc.medido_${clave}`
  const texto = t(clavei18n)
  return texto && texto !== clavei18n ? texto : humanizar(clave)
}

/** Un código (rol, método, conector…) con su texto traducido si lo hay; si no, humanizado. */
function codigoLegible(t: Traducir, codigo: string): string {
  const clavei18n = `grc.medido_valor_${codigo.toLowerCase().replace(/[^a-z0-9_]+/g, '_')}`
  const texto = t(clavei18n)
  return texto && texto !== clavei18n ? texto : codigo
}

function simple(t: Traducir, clave: string, v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'boolean') return t(v ? 'common.yes' : 'common.no')
  if (typeof v === 'number') {
    const moneda = ES_IMPORTE.exec(clave)?.[1]
    if (moneda && IMPORTES.has(moneda)) return fmtCurrency(v, moneda.toUpperCase())
    const texto = fmtNumber(v, Number.isInteger(v) ? 0 : 2)
    return clave === 'pct' || clave.endsWith('_pct') || clave.includes('_pct_') ? `${texto} %` : texto
  }
  const s = String(v)
  if (clave === 'role' || clave === 'roles') return etiquetaDeCodigo(t as never, 'rol_usuario', s)
  if (clave === 'days' && /^[1-7](,[1-7])*$/.test(s)) return s.split(',').map(d => t(`grc.medido_dia_${d}`)).join(', ')
  if (clave === 'mode') return t(`grc.medido_modo_${s}`)
  if (TEXTO_TAL_CUAL.has(clave)) return s
  if (FECHA_ISO.test(s)) return fmtDateTime(s)
  return CLAVES_DE_CODIGOS.has(clave) ? codigoLegible(t, s) : s
}

const esObjeto = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

/** Rótulo de una clave que es un dato (nivel numérico, estado, conector…): nunca el código en bruto. */
function rotuloDeDato(t: Traducir, padre: string, clave: string): string {
  if (padre === 'by_layer_pct_90d') return t('grc.medido_nivel', { n: clave })
  if (padre === 'module_documents') return humanizar(clave)   // nombre del módulo: dato de la empresa, sin catálogo
  const traducida = codigoLegible(t, clave)
  return traducida !== clave ? traducida : humanizar(clave)
}

/** Las medidas de un control (o de un objeto anidado) como lista de rótulo + valor, en el orden que mandó el servidor. */
export function medidasLegibles(t: Traducir, medido: Record<string, unknown>, padre = ''): MedidaVista[] {
  const esDato = CLAVES_DE_DATOS.has(padre)
  return Object.entries(medido).map(([clave, v]) => {
    const claveDeValor = esDato ? padre : clave
    const etiqueta = esDato ? rotuloDeDato(t, padre, clave) : rotuloDeMedida(t, clave)
    if (esObjeto(v)) {
      const hijos = Object.keys(v).length ? medidasLegibles(t, v, clave) : undefined
      return hijos ? { etiqueta, hijos } : { etiqueta, valor: '—' }
    }
    if (Array.isArray(v)) {
      if (!v.length) return { etiqueta, valor: '—' }
      if (v.some(esObjeto)) return { etiqueta, hijos: v.map((x, i) => esObjeto(x)
        ? { etiqueta: typeof x.email === 'string' ? x.email : String(i + 1), hijos: medidasLegibles(t, x, clave) } : { etiqueta: String(i + 1), valor: simple(t, claveDeValor, x) }) }
      return { etiqueta, valor: v.map(x => simple(t, claveDeValor, x)).join(', ') }
    }
    return { etiqueta, valor: simple(t, claveDeValor, v) }
  })
}
