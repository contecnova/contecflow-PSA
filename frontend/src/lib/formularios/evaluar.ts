/**
 * Evaluación de un formulario (Auditorías F1, docs/AUDITORIAS.md §10): gemela de
 * `app/services/formularios/evaluar.py`.
 *
 * Misma estructura, mismos nombres y mismo orden de operaciones (también el de las sumas, para que
 * la coma flotante dé lo mismo). Los dos lados pasan los MISMOS casos, leídos del fichero común
 * `app/data/formularios/casos_de_paridad.json` (`evaluar.test.ts` aquí y `tests/test_formularios_f1.py`
 * en el servidor). Quien cambie una cosa aquí la cambia allí y añade el caso al fichero común.
 *
 * La usa la vista previa del constructor y, en F2/F4, el ejecutor (también sin conexión). El
 * servidor vuelve a evaluar siempre: esto es para responder al momento, no para decidir.
 */

export type Valor = unknown
export type Condicion = Record<string, unknown> | null | undefined

export interface OpcionDePregunta { clave: string; textos?: Record<string, string>; puntos?: number; falla?: boolean }

export interface PreguntaDef {
  clave: string
  tipo: string
  textos?: Record<string, string>
  ayudas?: Record<string, string> | null
  opciones?: OpcionDePregunta[] | null
  escala?: { min?: number; max?: number; paso?: number } | null
  unidad?: string | null
  tolerancia_min?: number | null
  tolerancia_max?: number | null
  obligatoria?: boolean
  critica?: boolean
  peso?: number
  puntos_max?: number | null
  permite_na?: boolean
  evidencia?: string
  evidencia_solo_si_falla?: boolean
  visible_si?: Condicion
  obligatoria_si?: Condicion
  clasificacion_hallazgo?: string | null
  control_clave_comun?: string | null
  niveles_lpa?: number[] | null
  etiquetas_riesgo?: string[] | null
  muestras?: number | null
  /** F7: lo propio del módulo de origen que el motor guarda y no interpreta. */
  extra?: Record<string, unknown> | null
  [otro: string]: unknown
}

export interface SeccionDef {
  clave: string
  titulos?: Record<string, string>
  descripciones?: Record<string, string> | null
  peso?: number
  visible_si?: Condicion
  preguntas: PreguntaDef[]
  [otro: string]: unknown
}

export interface Definicion { secciones: SeccionDef[]; [otro: string]: unknown }

export interface Respuesta { valor?: Valor; na?: boolean; comentario?: string; evidencias?: number }
export type Respuestas = Record<string, Respuesta | Valor>

/** `contexto` (F7): valores de fuera del formulario para las condiciones (p. ej. campos del ticket). */
export interface OpcionesDeEvaluacion {
  umbral_verde?: number; umbral_ambar?: number; nivel_lpa?: number; contexto?: Record<string, unknown>
}

export interface EstadoDePregunta {
  visible: boolean; obligatoria: boolean; respondida: boolean; na: boolean; puntos: number | null
  puntos_max: number | null; falla: boolean; errores: string[]; muestras_falladas: number[]
}
export interface EstadoDeSeccion { visible: boolean; obtenidos: number; posibles: number; nota: number | null }
export interface HallazgoPropuesto {
  pregunta: string; seccion: string; clasificacion: string; critica: boolean; muestras: number[]
}
export interface Evaluacion {
  preguntas: Record<string, EstadoDePregunta>
  secciones: Record<string, EstadoDeSeccion>
  nota: number | null
  obtenidos: number
  posibles: number
  critica_fallada: boolean
  semaforo: 'verde' | 'ambar' | 'rojo' | null
  errores: number
  completa: boolean
  progreso: { respondidas: number; total: number }
  hallazgos_propuestos: HallazgoPropuesto[]
}

/** Operadores de una regla, en el orden en que se buscan en el objeto. */
export const OPERADORES = ['equals', 'not_equals', 'in', 'not_in', 'gt', 'gte', 'lt', 'lte', 'answered', 'contains'] as const
/** Combinadores, en el orden en que se buscan.
 *  PENDIENTE 70: sin uso en el frontend; se deja por paridad con `app/services/formularios/evaluar.py`
 *  (el esquema del servidor valida con estas listas) para que las dos copias se lean y cambien juntas. */
export const COMBINADORES = ['all', 'any', 'not'] as const
/** Tipos que se puntúan (con los demás solo se valida el valor).
 *  PENDIENTE 70: sin uso en el frontend; paridad con `PUNTUABLES` de `app/services/formularios/evaluar.py`. */
export const PUNTUABLES = ['ok_nok_na', 'si_no_na', 'escala', 'opcion_unica', 'opcion_multiple', 'numero', 'muestreo']
export const UMBRAL_VERDE = 85
export const UMBRAL_AMBAR = 70
const FECHA = /^\d{4}-\d{2}-\d{2}$/

type Obj = Record<string, unknown>
const esObjeto = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)
const tiene = (o: Obj, k: string) => Object.prototype.hasOwnProperty.call(o, k)

/** Dos decimales, igual en Python y en TypeScript. */
export function redondear(x: number): number {
  return Math.floor(x * 100 + 0.5) / 100
}

export function esNumero(v: unknown): v is number {
  return typeof v === 'number' && Number.isFinite(v)
}

/** Igualdad estricta de valores JSON (un booleano no es un número). */
export function igual(a: unknown, b: unknown): boolean {
  const na = a === undefined ? null : a
  const nb = b === undefined ? null : b
  if (typeof na === 'boolean' || typeof nb === 'boolean') {
    return typeof na === 'boolean' && typeof nb === 'boolean' && na === nb
  }
  if (esNumero(na) && esNumero(nb)) return na === nb
  if (typeof na === 'string' && typeof nb === 'string') return na === nb
  if (na === null || nb === null) return na === null && nb === null
  if (Array.isArray(na) && Array.isArray(nb)) {
    if (na.length !== nb.length) return false
    for (let i = 0; i < na.length; i++) {
      if (!igual(na[i], nb[i])) return false
    }
    return true
  }
  if (esObjeto(na) && esObjeto(nb)) {
    const ka = Object.keys(na).sort()
    const kb = Object.keys(nb).sort()
    if (ka.length !== kb.length || ka.some((k, i) => k !== kb[i])) return false
    for (const k of ka) {
      if (!igual(na[k], nb[k])) return false
    }
    return true
  }
  return false
}

export function vacio(v: unknown): boolean {
  if (v === null || v === undefined) return true
  if (typeof v === 'string') return v.trim() === ''
  if (Array.isArray(v)) return v.length === 0
  return false
}

/** ¿Se cumple la condición? `valorDe(clave)` da el valor visible de una pregunta (o null). */
export function cumple(cond: unknown, valorDe: (clave: string) => unknown): boolean {
  if (cond === null || cond === undefined) return true
  if (!esObjeto(cond)) return false
  if (Object.keys(cond).length === 0) return true
  if (tiene(cond, 'all')) {
    const lista = cond.all
    if (!Array.isArray(lista)) return false
    for (const c of lista) {
      if (!cumple(c, valorDe)) return false
    }
    return true
  }
  if (tiene(cond, 'any')) {
    const lista = cond.any
    if (!Array.isArray(lista)) return false
    for (const c of lista) {
      if (cumple(c, valorDe)) return true
    }
    return false
  }
  if (tiene(cond, 'not')) return !cumple(cond.not, valorDe)
  const campo = cond.field
  if (typeof campo !== 'string') return false
  const v = valorDe(campo)
  for (const op of OPERADORES) {
    if (!tiene(cond, op)) continue
    const x = cond[op]
    if (op === 'equals') return igual(v, x)
    if (op === 'not_equals') return !igual(v, x)
    if (op === 'in' || op === 'not_in') {
      if (!Array.isArray(x)) return false
      let dentro = false
      for (const y of x) {
        if (igual(v, y)) { dentro = true; break }
      }
      return op === 'in' ? dentro : !dentro
    }
    if (op === 'gt' || op === 'gte' || op === 'lt' || op === 'lte') {
      if (!esNumero(v) || !esNumero(x)) return false
      if (op === 'gt') return v > x
      if (op === 'gte') return v >= x
      if (op === 'lt') return v < x
      return v <= x
    }
    if (op === 'answered') {
      if (typeof x !== 'boolean') return false
      return !vacio(v) === x
    }
    if (op === 'contains') {
      if (!Array.isArray(v)) return false
      for (const y of v) {
        if (igual(y, x)) return true
      }
      return false
    }
  }
  return false
}

/** `obligatoria_si`: sin condición no obliga (a diferencia de `visible_si`, que sin condición muestra). */
export function cumpleSi(cond: unknown, valorDe: (clave: string) => unknown): boolean {
  if (cond === null || cond === undefined) return false
  if (esObjeto(cond) && Object.keys(cond).length === 0) return false
  return cumple(cond, valorDe)
}

function respuestaDe(respuestas: Respuestas, clave: string): Obj | null {
  const r = tiene(respuestas, clave) ? respuestas[clave] : undefined
  if (r === undefined || r === null) return null
  if (esObjeto(r)) return r
  return { valor: r }
}

/** Valor de la respuesta tal cual (N/A = "na"; sin responder = null). */
function bruto(respuestas: Respuestas, clave: string): unknown {
  const r = respuestaDe(respuestas, clave)
  if (r === null) return null
  if (r.na === true) return 'na'
  const v = r.valor
  return v === undefined ? null : v
}

const num = (v: unknown, defecto: number): number => (esNumero(v) ? v : defecto)

function opcionesDe(p: PreguntaDef): unknown[] {
  return Array.isArray(p.opciones) ? p.opciones : []
}

function opcion(p: PreguntaDef, clave: unknown): Obj | null {
  for (const o of opcionesDe(p)) {
    if (esObjeto(o) && o.clave === clave) return o
  }
  return null
}

/** Puntos posibles de una pregunta (sin el peso). */
function puntosMax(p: PreguntaDef): number {
  const pm = p.puntos_max
  if (esNumero(pm)) return pm
  if (p.tipo === 'opcion_unica') {
    let mejor = 0
    for (const o of opcionesDe(p)) {
      if (esObjeto(o) && esNumero(o.puntos) && o.puntos > mejor) mejor = o.puntos
    }
    return mejor
  }
  if (p.tipo === 'opcion_multiple') {
    let total = 0
    for (const o of opcionesDe(p)) {
      if (esObjeto(o) && esNumero(o.puntos) && o.puntos > 0) total = total + o.puntos
    }
    return total
  }
  return 1
}

function fueraDeTolerancia(p: PreguntaDef, v: number): boolean {
  const tmin = p.tolerancia_min
  const tmax = p.tolerancia_max
  if (esNumero(tmin) && v < tmin) return true
  if (esNumero(tmax) && v > tmax) return true
  return false
}

interface Calificacion {
  error?: string; puntos?: number | null; posibles?: number | null; falla?: boolean; na?: boolean
  muestras_falladas?: number[]
}

/** Puntos, posibles y falla de un valor respondido (no N/A). `error` si el valor no vale. */
function calificar(p: PreguntaDef, v: unknown): Calificacion {
  const tipo = p.tipo
  const pm = puntosMax(p)
  if (tipo === 'ok_nok_na' || tipo === 'si_no_na') {
    const [bueno, malo] = tipo === 'ok_nok_na' ? ['ok', 'nok'] : ['si', 'no']
    if (v === bueno) return { puntos: pm, posibles: pm, falla: false }
    if (v === malo) return { puntos: 0, posibles: pm, falla: true }
    return { error: 'valor_no_valido' }
  }
  if (tipo === 'escala') {
    if (!esNumero(v)) return { error: 'valor_no_valido' }
    const escala: Obj = esObjeto(p.escala) ? (p.escala as Obj) : {}
    const mn = num(escala.min, 1)
    const mx = num(escala.max, 5)
    if (v < mn || v > mx) return { error: 'fuera_de_rango' }
    const puntos = mx <= mn ? pm : pm * (v - mn) / (mx - mn)
    return { puntos, posibles: pm, falla: fueraDeTolerancia(p, v) }
  }
  if (tipo === 'opcion_unica') {
    if (typeof v !== 'string') return { error: 'valor_no_valido' }
    const o = opcion(p, v)
    if (o === null) return { error: 'opcion_desconocida' }
    return { puntos: num(o.puntos, 0), posibles: pm, falla: o.falla === true }
  }
  if (tipo === 'opcion_multiple') {
    if (!Array.isArray(v)) return { error: 'valor_no_valido' }
    const vistas: string[] = []
    let puntos = 0
    let falla = false
    for (const x of v) {
      if (typeof x !== 'string' || vistas.includes(x)) return { error: 'valor_no_valido' }
      vistas.push(x)
      const o = opcion(p, x)
      if (o === null) return { error: 'opcion_desconocida' }
      puntos = puntos + num(o.puntos, 0)
      if (o.falla === true) falla = true
    }
    if (puntos > pm) puntos = pm
    if (puntos < 0) puntos = 0
    return { puntos, posibles: pm, falla }
  }
  if (tipo === 'numero') {
    if (!esNumero(v)) return { error: 'valor_no_valido' }
    const falla = fueraDeTolerancia(p, v)
    if (esNumero(p.tolerancia_min) || esNumero(p.tolerancia_max)) return { puntos: falla ? 0 : pm, posibles: pm, falla }
    return { puntos: null, posibles: null, falla: false }
  }
  if (tipo === 'muestreo') {
    const n = esNumero(p.muestras) && p.muestras >= 1 ? p.muestras : 1
    if (!Array.isArray(v)) return { error: 'valor_no_valido' }
    if (v.length !== n) return { error: 'muestras_incompletas' }
    let ok = 0
    let nok = 0
    const falladas: number[] = []
    for (let i = 0; i < v.length; i++) {
      const m = v[i]
      if (m === 'ok') ok = ok + 1
      else if (m === 'nok') { nok = nok + 1; falladas.push(i) }
      else if (m !== 'na') return { error: 'valor_no_valido' }
    }
    if (ok + nok === 0) return { puntos: null, posibles: null, falla: false, na: true, muestras_falladas: [] }
    return { puntos: pm * ok / (ok + nok), posibles: pm, falla: nok > 0, muestras_falladas: falladas }
  }
  if (tipo === 'texto_corto' || tipo === 'texto_largo' || tipo === 'codigo' || tipo === 'usuario') {
    if (typeof v !== 'string') return { error: 'valor_no_valido' }
    return { puntos: null, posibles: null, falla: false }
  }
  if (tipo === 'fecha') {
    if (typeof v !== 'string' || !FECHA.test(v)) return { error: 'valor_no_valido' }
    return { puntos: null, posibles: null, falla: false }
  }
  if (tipo === 'foto' || tipo === 'adjunto' || tipo === 'firma') {
    if (typeof v === 'string') return { puntos: null, posibles: null, falla: false }
    if (Array.isArray(v)) {
      for (const x of v) {
        if (typeof x !== 'string') return { error: 'valor_no_valido' }
      }
      return { puntos: null, posibles: null, falla: false }
    }
    return { error: 'valor_no_valido' }
  }
  if (tipo === 'ubicacion') {
    if (esObjeto(v) && esNumero(v.lat) && esNumero(v.lon) && v.lat >= -90 && v.lat <= 90 && v.lon >= -180 && v.lon <= 180) {
      return { puntos: null, posibles: null, falla: false }
    }
    return { error: 'valor_no_valido' }
  }
  return { error: 'tipo_desconocido' }
}

function semaforo(nota: number | null, critica: boolean, opciones: OpcionesDeEvaluacion): Evaluacion['semaforo'] {
  if (critica) return 'rojo'
  if (nota === null) return null
  const verde = num(opciones.umbral_verde, UMBRAL_VERDE)
  const ambar = num(opciones.umbral_ambar, UMBRAL_AMBAR)
  if (nota >= verde) return 'verde'
  if (nota >= ambar) return 'ambar'
  return 'rojo'
}

/** Evalúa el formulario con estas respuestas (ver el comentario del módulo). */
export function evaluar(definicion: Definicion, respuestasEntrada?: Respuestas | null,
  opcionesEntrada?: OpcionesDeEvaluacion | null): Evaluacion {
  const respuestas: Respuestas = esObjeto(respuestasEntrada) ? respuestasEntrada : {}
  const opciones: OpcionesDeEvaluacion = esObjeto(opcionesEntrada) ? opcionesEntrada : {}
  const secciones: SeccionDef[] = esObjeto(definicion) && Array.isArray(definicion.secciones) ? definicion.secciones : []
  const nivel = opciones.nivel_lpa
  const contexto: Record<string, unknown> = esObjeto(opciones.contexto) ? opciones.contexto as Record<string, unknown> : {}

  const preguntas = new Map<string, PreguntaDef>()
  const seccionDe = new Map<string, SeccionDef>()
  for (const s of secciones) {
    for (const p of s.preguntas ?? []) {
      preguntas.set(p.clave, p)
      seccionDe.set(p.clave, s)
    }
  }

  const visPregunta = new Map<string, boolean>()
  const visSeccion = new Map<string, boolean>()
  const enCurso = new Set<string>()

  const valorVisible = (clave: string): unknown => {
    if (!preguntas.has(clave)) return Object.prototype.hasOwnProperty.call(contexto, clave) ? contexto[clave] : null
    if (!visible(clave)) return null
    return bruto(respuestas, clave)
  }

  const seccionVisible = (s: SeccionDef): boolean => {
    const k = 's:' + String(s.clave)
    const ya = visSeccion.get(k)
    if (ya !== undefined) return ya
    if (enCurso.has(k)) return false
    enCurso.add(k)
    const r = cumple(s.visible_si, valorVisible)
    enCurso.delete(k)
    visSeccion.set(k, r)
    return r
  }

  function visible(clave: string): boolean {
    const ya = visPregunta.get(clave)
    if (ya !== undefined) return ya
    const k = 'p:' + clave
    if (enCurso.has(k)) return false
    enCurso.add(k)
    const p = preguntas.get(clave) as PreguntaDef
    let r = seccionVisible(seccionDe.get(clave) as SeccionDef)
    if (r && esNumero(nivel)) {
      const niveles = p.niveles_lpa
      if (Array.isArray(niveles) && niveles.length > 0 && !niveles.includes(nivel)) r = false
    }
    if (r) r = cumple(p.visible_si, valorVisible)
    enCurso.delete(k)
    visPregunta.set(clave, r)
    return r
  }

  const salidaPreguntas: Record<string, EstadoDePregunta> = {}
  const salidaSecciones: Record<string, EstadoDeSeccion> = {}
  const hallazgos: HallazgoPropuesto[] = []
  let criticaFallada = false
  let erroresTotal = 0
  let respondidas = 0
  let total = 0
  let obtenidosT = 0
  let posiblesT = 0

  for (const s of secciones) {
    const sv = seccionVisible(s)
    let obtS = 0
    let posS = 0
    for (const p of s.preguntas ?? []) {
      const clave = p.clave
      const tipo = p.tipo
      const vis = visible(clave)
      const e: EstadoDePregunta = { visible: vis, obligatoria: false, respondida: false, na: false, puntos: null,
        puntos_max: null, falla: false, errores: [], muestras_falladas: [] }
      salidaPreguntas[clave] = e
      if (!vis || tipo === 'instruccion') continue
      total = total + 1
      const r: Obj = respuestaDe(respuestas, clave) ?? {}
      const v = r.valor === undefined ? null : r.valor
      const na = r.na === true || ((tipo === 'ok_nok_na' || tipo === 'si_no_na') && v === 'na')
      const respondida = na || !vacio(v)
      const obligatoria = p.obligatoria !== false || cumpleSi(p.obligatoria_si, valorVisible)
      e.obligatoria = obligatoria
      e.respondida = respondida
      e.na = na
      if (respondida) respondidas = respondidas + 1
      if (na && p.permite_na === false) e.errores.push('na_no_permitida')
      if (!respondida) {
        if (obligatoria) e.errores.push('falta')
      } else if (!na) {
        const c = calificar(p, v)
        if (c.error !== undefined) {
          e.errores.push(c.error)
        } else if (c.na === true) {
          e.na = true
        } else {
          e.falla = c.falla === true
          e.muestras_falladas = c.muestras_falladas ?? []
          if (c.posibles !== null && c.posibles !== undefined && c.posibles > 0) {
            const peso = num(p.peso, 1)
            e.puntos = c.puntos as number
            e.puntos_max = c.posibles
            obtS = obtS + (c.puntos as number) * peso
            posS = posS + c.posibles * peso
          }
          const evidencia = p.evidencia || 'ninguna'
          if (evidencia !== 'ninguna' && (p.evidencia_solo_si_falla === false || e.falla)) {
            if (evidencia === 'comentario') {
              if (vacio(r.comentario) || typeof r.comentario !== 'string') e.errores.push('evidencia_falta')
            } else if (!(esNumero(r.evidencias) && r.evidencias >= 1)) {
              e.errores.push('evidencia_falta')
            }
          }
          if (e.falla) {
            const critica = p.critica === true
            if (critica) criticaFallada = true
            let clasif = p.clasificacion_hallazgo
            if (typeof clasif !== 'string' || clasif === '') clasif = critica ? 'nc_mayor' : 'nc_menor'
            hallazgos.push({ pregunta: clave, seccion: s.clave, clasificacion: clasif, critica, muestras: e.muestras_falladas })
          }
        }
      }
      erroresTotal = erroresTotal + e.errores.length
    }
    const pesoS = num(s.peso, 1)
    if (sv) {
      obtenidosT = obtenidosT + obtS * pesoS
      posiblesT = posiblesT + posS * pesoS
    }
    salidaSecciones[s.clave] = { visible: sv, obtenidos: redondear(obtS), posibles: redondear(posS),
      nota: posS > 0 ? redondear(100 * obtS / posS) : null }
  }

  const nota = posiblesT > 0 ? redondear(100 * obtenidosT / posiblesT) : null
  return {
    preguntas: salidaPreguntas,
    secciones: salidaSecciones,
    nota,
    obtenidos: redondear(obtenidosT),
    posibles: redondear(posiblesT),
    critica_fallada: criticaFallada,
    semaforo: semaforo(nota, criticaFallada, opciones),
    errores: erroresTotal,
    completa: erroresTotal === 0,
    progreso: { respondidas, total },
    hallazgos_propuestos: hallazgos,
  }
}
