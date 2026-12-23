import { resumenDeValidacionSinHook } from './erroresDeValidacion'
import { textoDeErrorDelOperador } from './errorDelOperador'
import { traducirSinHook } from '../i18n/traducirSinHook'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { IDIOMA_DE_RESPALDO, resolverIdioma } from '../i18n/cadenaDeIdioma'

export type DateInput = Date | string | number | null | undefined
export type Maybe<T> = T | null | undefined

// ── Date helpers ──────────────────────────────────────────────────────────────
// Las fechas salen en el idioma activo de la interfaz (es, en, zh), con el
// orden y los nombres que tocan en cada uno, y la zona horaria del navegador.

/** La clave con la que AppLangProvider recuerda el idioma. */
const CLAVE_IDIOMA = 'contecflow_operator_lang'

/** Idioma de formato impuesto por una pantalla que no sigue al operador: el
 *  portal de clientes (8 idiomas) fija el del cliente mientras está montado,
 *  para que fechas y números salgan en su idioma (16-11-2026). */
let _idiomaDeFormato: string | null = null

/** Fija (o, con `null`, suelta) el idioma de fechas y números. */
export function fijarIdiomaDeFormato(lang: string | null): void {
  _idiomaDeFormato = lang
}

/** Idioma activo leído sin hooks: sirve en formateadores y en boundaries. */
export function idiomaActivo(): string {
  if (_idiomaDeFormato) return _idiomaDeFormato
  // PENDIENTE 64: sin idioma resuelto todavía, la cadena sin elección (navegador → respaldo).
  try {
    return localStorage.getItem(CLAVE_IDIOMA) || resolverIdioma()
  } catch {
    return resolverIdioma()   // almacenamiento bloqueado: la cadena y seguir
  }
}

const _locales = new Map<string, string>()

/**
 * Locale para `Intl.*` y `toLocale*String`: el idioma activo, o el que se le
 * pase. Un valor que el navegador no reconoce cae a castellano en vez de
 * lanzar RangeError en mitad del render.
 */
export function localeActivo(lang: string = idiomaActivo()): string {
  let l = _locales.get(lang)
  if (l === undefined) {
    try { l = Intl.getCanonicalLocales(lang)[0] ?? IDIOMA_DE_RESPALDO } catch { l = IDIOMA_DE_RESPALDO }
    _locales.set(lang, l)
  }
  return l
}

const FORMATOS: Record<'date' | 'datetime' | 'month', Intl.DateTimeFormatOptions> = {
  date:     { day: '2-digit', month: '2-digit', year: 'numeric' },
  datetime: { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' },
  month:    { month: 'long', year: 'numeric' },
}
const _formateadores = new Map<string, Intl.DateTimeFormat>()

/** Intl.DateTimeFormat del idioma activo, uno por idioma y formato. */
export function formateadorDeFecha(opciones: Intl.DateTimeFormatOptions, lang = idiomaActivo()): Intl.DateTimeFormat {
  const clave = lang + JSON.stringify(opciones)
  let f = _formateadores.get(clave)
  if (!f) {
    try { f = new Intl.DateTimeFormat(lang, opciones) } catch { f = new Intl.DateTimeFormat(IDIOMA_DE_RESPALDO, opciones) }
    _formateadores.set(clave, f)
  }
  return f
}

/*
 * PENDIENTE 72 (12-12-2026, docs/auditoria/72_CHUNK_INDEX.md, propuesta F): la fecha relativa salía de `date-fns`
 * con 8 idiomas fijos en el JS del arranque (~54 KiB). Ahora `Intl.RelativeTimeFormat` del navegador, en el idioma
 * activo (cualquiera, no solo 8) y con la unidad mayor que cabe: «hace 2 horas», «ayer», «dentro de 3 días».
 */
const UNIDADES_RELATIVAS: ReadonlyArray<[Intl.RelativeTimeFormatUnit, number]> = [
  ['year', 365 * 24 * 3600], ['month', 30 * 24 * 3600], ['week', 7 * 24 * 3600],
  ['day', 24 * 3600], ['hour', 3600], ['minute', 60], ['second', 1],
]
const _relativos = new Map<string, Intl.RelativeTimeFormat>()

function formateadorRelativo(lang = idiomaActivo()): Intl.RelativeTimeFormat {
  let f = _relativos.get(lang)
  if (!f) {
    try { f = new Intl.RelativeTimeFormat(localeActivo(lang), { numeric: 'auto' }) } catch { f = new Intl.RelativeTimeFormat(IDIOMA_DE_RESPALDO, { numeric: 'auto' }) }
    _relativos.set(lang, f)
  }
  return f
}

/** «hace 2 horas» / «dentro de 3 días» respecto a ahora, en el idioma activo. */
export function textoRelativo(d: Date, ahora = Date.now()): string {
  const segundos = (d.getTime() - ahora) / 1000
  if (!Number.isFinite(segundos)) return '—'
  const abs = Math.abs(segundos)
  const [unidad, tamano] = UNIDADES_RELATIVAS.find(([, s]) => abs >= s) ?? ['second', 1]
  return formateadorRelativo().format(Math.round(segundos / tamano), unidad)
}

export const fmtDate     = (d: DateInput): string => d ? formateadorDeFecha(FORMATOS.date).format(new Date(d)) : '—'
export const fmtDateTime = (d: DateInput): string => d ? formateadorDeFecha(FORMATOS.datetime).format(new Date(d)) : '—'
export const fmtRelative = (d: DateInput): string => d ? textoRelativo(new Date(d)) : '—'
export const fmtMonth    = (d: DateInput): string => d ? formateadorDeFecha(FORMATOS.month).format(new Date(d)) : '—'

// ── Number helpers ────────────────────────────────────────────────────────────
// Importe redondeado a unidades con SU moneda, en el idioma activo (separadores
// de miles y decimales del idioma; la moneda no cambia con él).
// PENDIENTE 70 (10-12-2026): la moneda es obligatoria. Es la del registro
// (`fila.currency`) o, si el dato no la trae, la de la empresa resuelta de
// forma explícita en la pantalla: `fila.currency || useFormatoMoneda().moneda`.
// Antes era opcional y sin ella se pintaba la cifra sin símbolo (69 llamadas).
// Vigilantes: el tipo (tsc) y `__tests__/importesConMoneda.test.ts`.
export const fmtCurrency = (n: Maybe<number>, currency: string): string =>
  formatearMoneda(n ?? 0, currency, { decimales: 0 })

/** Suma de importes de varias filas sin mezclar monedas: una cifra por moneda,
 *  en el orden en que aparecen («1.200 € · 300 US$»). Cadena vacía si no hay
 *  ningún importe distinto de cero. `moneda(fila)` ya resuelve la de la
 *  empresa cuando la fila no trae la suya. */
export function fmtSumaPorMoneda<T>(filas: readonly T[], importe: (f: T) => Maybe<number>,
  moneda: (f: T) => string): string {
  const sumas = new Map<string, number>()
  for (const f of filas) {
    const n = Number(importe(f) ?? 0)
    if (!n) continue
    const m = moneda(f)
    sumas.set(m, (sumas.get(m) ?? 0) + n)
  }
  return [...sumas].map(([m, n]) => fmtCurrency(n, m)).join(' · ')
}

// ── Moneda ────────────────────────────────────────────────────────────────────
// Auditoria 2026-11 (#18): EL formateador de importes. La moneda es la del dato
// (factura, gasto...) o, si no trae, la de la empresa (`useFormatoMoneda()`, que
// lee useOrgSettings().currency); nunca un '€' o 'EUR' escrito en la pantalla.
export interface OpcionesMoneda {
  /** Decimales fijos (min = max). Sin ellos, los de la moneda (2 en EUR/USD). */
  decimales?: number
  /** Notacion compacta: 12,3 mil €. */
  compacto?: boolean
}
const _monedas = new Map<string, Intl.NumberFormat>()
function formateadorDeMoneda(moneda: string, op: OpcionesMoneda = {}): Intl.NumberFormat {
  const lang = localeActivo()
  const clave = `${lang}|${moneda}|${op.decimales ?? ''}|${op.compacto ? 1 : 0}`
  let f = _monedas.get(clave)
  if (!f) {
    const o: Intl.NumberFormatOptions = { style: 'currency', currency: moneda }
    if (op.decimales != null) { o.minimumFractionDigits = op.decimales; o.maximumFractionDigits = op.decimales }
    if (op.compacto) { o.notation = 'compact'; o.maximumFractionDigits = op.decimales ?? 1 }
    try { f = new Intl.NumberFormat(lang, o) } catch { f = new Intl.NumberFormat(lang, { ...o, currency: 'EUR' }) }
    _monedas.set(clave, f)
  }
  return f
}

/** Importe con su moneda en el idioma activo. `null`/`undefined`/NaN -> '—'. */
export function formatearMoneda(n: Maybe<number | string>, moneda: string, op: OpcionesMoneda = {}): string {
  if (n == null || n === '' || Number.isNaN(Number(n))) return '—'
  return formateadorDeMoneda(moneda || 'EUR', op).format(Number(n))
}

/** El simbolo de una moneda en el idioma activo ('€', 'US$', '£'...). */
export function simboloMoneda(moneda: string): string {
  const parte = formateadorDeMoneda(moneda || 'EUR', { decimales: 0 }).formatToParts(0).find((p) => p.type === 'currency')
  return parte?.value ?? moneda
}

// PENDIENTE 110 (22-12-2026): un formateador por idioma y decimales, reutilizado (crear un Intl.NumberFormat por
// cifra cuesta en tablas largas). Sustituyen a `.toFixed()`, que pinta «35.8» con punto en todos los idiomas
// (regla `contec/sin-tofixed-en-pantalla` en pages y components).
const _numeros = new Map<string, Intl.NumberFormat>()
function formateadorDeNumero(minimo: number, maximo: number): Intl.NumberFormat {
  const lang = localeActivo()
  const clave = `${lang}|${minimo}|${maximo}`
  let f = _numeros.get(clave)
  if (!f) {
    f = new Intl.NumberFormat(lang, { minimumFractionDigits: minimo, maximumFractionDigits: maximo })
    _numeros.set(clave, f)
  }
  return f
}

/** Número en el idioma activo con hasta `decimals` decimales («35,8»; «36» si no los tiene). */
export const fmtNumber = (n: Maybe<number>, decimals = 1): string =>
  formateadorDeNumero(0, decimals).format(Number(n ?? 0))

/** Número con decimales fijos en el idioma activo («1,00»): el sustituto de `x.toFixed(d)` en pantalla.
 *  `null`/`undefined`/NaN → '—'. */
export const fmtFijo = (n: Maybe<number | string>, decimales = 1): string =>
  n == null || n === '' || Number.isNaN(Number(n)) ? '—' : formateadorDeNumero(decimales, decimales).format(Number(n))

export const fmtHours = (h: Maybe<number>): string => `${fmtNumber(h ?? 0, 1)}h`

/** Porcentaje en el idioma activo con hasta `decimales` decimales («35,8%»). */
export const fmtPct = (n: Maybe<number>, decimales = 1): string => `${fmtNumber(n ?? 0, decimales)}%`

// ── Color helpers ─────────────────────────────────────────────────────────────
export function statusColor(status: Maybe<string>): string {
  const map: Record<string, string> = {
    active: 'var(--accent)', planning: 'var(--text-3)', paused: 'var(--warning)',
    closed: 'var(--success)', cancelled: 'var(--danger)',
    todo: 'var(--text-3)', in_progress: 'var(--accent)', done: 'var(--success)',
    blocked: 'var(--danger)', review: 'var(--warning)', backlog: 'var(--surface-5)',
  }
  return (status && map[status]) ?? 'var(--text-3)'
}

// ── File download helper ──────────────────────────────────────────────────────
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  // Revocar en la vuelta siguiente: en el mismo tick algunos navegadores cancelan la descarga.
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

// 19-11-2026: PRIORITY_LABELS, STATUS_LABELS y TYPE_LABELS (etiquetas fijas en
// castellano, distintas de las de constants.json) se borraron. Estados y
// prioridades: `constants/catalogos.ts` + i18n `estado.*`; tipos de proyecto:
// catálogo de la empresa (`hooks/useCatalogo`).

// ── Normaliza errores de API (Pydantic 422 devuelve array de objetos) ──────────
interface PydanticIssue {
  loc?: unknown
  msg?: unknown
}

export function extractErr(e: unknown, fallbackPasado?: string): string {
  // 18-11-2026: sin fallback, o con el genérico de siempre (GENERIC_ERROR_FALLBACK), el texto sale
  // de `errors.generic` en el idioma del operador; un fallback propio se respeta tal cual.
  const fallback = fallbackPasado === undefined || fallbackPasado === GENERIC_ERROR_FALLBACK
    ? traducirSinHook('errors.generic')
    : fallbackPasado
  // 17-11-2026: un 422 de validacion trae codigo y errores por campo: el aviso sale traducido.
  const validacion = resumenDeValidacionSinHook(e)
  if (validacion) return validacion
  // 17-11-2026: los errores con código del operador (`err_srv.*`) salen en su idioma.
  const delOperador = textoDeErrorDelOperador(e)
  if (delOperador) return delOperador
  // 09-12-2026: un 500 sin código («Internal Server Error») lleva el `request_id` con el que el servidor lo registró
  // (app/main.py, ExceptionHandlerMiddleware): se muestra para poder encontrar la traza en el registro.
  const resp = (e as { response?: { status?: number; data?: { detail?: unknown; request_id?: unknown } } } | null | undefined)?.response
  if (resp?.status === 500 && typeof resp.data?.request_id === 'string' && resp.data.request_id) {
    return traducirSinHook('errors.interno_con_referencia').replace('{ref}', resp.data.request_id.slice(0, 8)) // sin-ids-ok: referencia del registro que pide soporte (usuario, de1ddc9)
  }
  const d = resp?.data?.detail
  if (!d) return fallback
  if (typeof d === 'string') return d
  if (Array.isArray(d)) {
    return (d as PydanticIssue[]).map((item) => {
      const field = Array.isArray(item?.loc) ? item.loc.slice(1).join('.') : ''
      const msg = typeof item?.msg === 'string' ? item.msg : ''
      return field ? `${field}: ${msg}` : msg
    }).filter(Boolean).join(' · ') || fallback
  }
  return String(d) || fallback
}

export function fmtBytes(b: number | null | undefined) {
  if (!b) return ''
  if (b < 1024) return `${b} B`
  if (b < 1048576) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / 1048576).toFixed(1)} MB`
}
