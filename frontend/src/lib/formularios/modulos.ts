/**
 * Formularios de otros módulos sobre el motor común (Auditorías F7, docs/AUDITORIAS.md §16): pasos entre la forma
 * de cada módulo y la del motor, en el navegador. Son los mismos criterios que
 * `app/services/formularios/adaptadores.py` (el servidor es quien guarda: aquí solo se pinta y se envía).
 */
import type { Definicion, PreguntaDef, Respuesta, Respuestas } from './evaluar'

type Extra = Record<string, unknown>
const extraDe = (p: PreguntaDef): Extra => (p.extra && typeof p.extra === 'object' ? p.extra as Extra : {})

export function preguntasDe(d: Definicion | null | undefined): PreguntaDef[] {
  return (d?.secciones ?? []).flatMap(s => s.preguntas ?? [])
}

const valorDe = (r: Respuesta | unknown): unknown =>
  (typeof r === 'object' && r !== null && !Array.isArray(r) ? (r as Respuesta).valor : r)

// ── Campos libres (formularios públicos y Service Desk): {id del campo: valor} ⇄ respuestas ──

/** Respuestas del motor → `{id del campo: valor}` (lo que manda el formulario público). */
export function valoresDeCampos(d: Definicion, respuestas: Respuestas): Record<string, unknown> {
  const salida: Record<string, unknown> = {}
  for (const p of preguntasDe(d)) {
    const r = respuestas[p.clave]
    if (r === undefined) continue
    const extra = extraDe(p)
    const id = typeof extra.id === 'string' ? extra.id : p.clave
    let v = valorDe(r)
    const valores = extra.valores as Record<string, unknown> | undefined
    if (typeof v === 'string' && valores && v in valores) v = valores[v]
    if (p.tipo === 'si_no_na' && extra.tipo === 'checkbox') v = v === 'si' ? true : v === 'no' ? false : v
    if (v === null || v === undefined || v === '') continue
    salida[id] = v
  }
  return salida
}

/** `{id del campo: valor}` → respuestas del motor (para pintar lo ya guardado o evaluar la visibilidad). */
export function respuestasDeCampos(d: Definicion, valores: Record<string, unknown>): Respuestas {
  const salida: Respuestas = {}
  for (const p of preguntasDe(d)) {
    const extra = extraDe(p)
    const id = typeof extra.id === 'string' ? extra.id : p.clave
    if (!(id in valores)) continue
    let v = valores[id]
    const valoresMapa = extra.valores as Record<string, unknown> | undefined
    if (valoresMapa) {
      const clave = Object.keys(valoresMapa).find(k => valoresMapa[k] === v)
      if (clave) v = clave
    }
    if (typeof v === 'boolean' && p.tipo === 'si_no_na') v = v ? 'si' : 'no'
    salida[p.clave] = { valor: v }
  }
  return salida
}

// ── Evaluaciones de desempeño: preguntas del ciclo y `answers` ⇄ definición y respuestas del motor ──

export interface PreguntaDeDesempeno {
  id: string; key: string; label: string; hint?: string | null; kind: string; required: boolean
  scale_min?: number | null; scale_max?: number | null; order?: number | null
  /** Cierre de F7: el texto y la ayuda en cada idioma (del motor); `label`/`hint` son los del idioma de la empresa. */
  textos?: Record<string, string> | null; ayudas?: Record<string, string> | null
}

const ESCALAS: Record<string, [number, number]> = { rating_5: [1, 5], rating_10: [1, 10], scale_likert: [1, 5] }

/** Las preguntas del ciclo como definición del motor (la clave es la `key` de siempre). */
export function definicionDeDesempeno(preguntas: PreguntaDeDesempeno[], idioma: string): Definicion {
  return {
    secciones: [{
      clave: 'cuestionario',
      preguntas: preguntas.map((q): PreguntaDef => {
        const escala = ESCALAS[q.kind]
        const tipo = escala ? 'escala' : q.kind === 'yes_no' ? 'si_no_na' : q.kind === 'text_long' ? 'texto_largo' : 'texto_corto'
        return {
          clave: q.key, tipo,
          // Cierre de F7: los textos de cada idioma si los hay (el ejecutor elige el de quien responde).
          textos: q.textos && Object.keys(q.textos).length ? q.textos : { [idioma]: q.label },
          ayudas: q.ayudas && Object.keys(q.ayudas).length ? q.ayudas : (q.hint ? { [idioma]: q.hint } : null),
          obligatoria: q.required, permite_na: false,
          escala: escala ? { min: q.scale_min ?? escala[0], max: q.scale_max ?? escala[1], paso: 1 } : null,
        }
      }),
    }],
  }
}

/** `answers` del módulo → respuestas del motor (`yes` es `si`). */
export function respuestasDeDesempeno(preguntas: PreguntaDeDesempeno[], answers: Record<string, unknown>): Respuestas {
  const salida: Respuestas = {}
  for (const q of preguntas) {
    if (!(q.key in answers)) continue
    let v = answers[q.key]
    if (q.kind === 'yes_no') v = v === 'yes' || v === true ? 'si' : v === 'no' || v === false ? 'no' : v
    if (ESCALAS[q.kind] && typeof v === 'string' && v.trim() !== '' && !Number.isNaN(Number(v))) v = Number(v)
    salida[q.key] = { valor: v }
  }
  return salida
}

/** Respuestas del motor → `answers` del módulo (`si` vuelve a ser `yes`; vacío, `null`). */
export function answersDeDesempeno(preguntas: PreguntaDeDesempeno[], respuestas: Respuestas): Record<string, unknown> {
  const salida: Record<string, unknown> = {}
  for (const q of preguntas) {
    const r = respuestas[q.key]
    if (r === undefined) continue
    let v = valorDe(r)
    if (q.kind === 'yes_no') v = v === 'si' ? 'yes' : v
    salida[q.key] = v === '' || v === undefined ? null : v
  }
  return salida
}


// ── Actas de ALM (cierre de F7, docs/AUDITORIAS.md §16.8): respuestas del ejecutor común ⇄ checklist ──

/** Una fila del checklist del acta (`[{item, ok, note}]`, lo que guarda el servidor). */
export interface FilaDeActa { item: string; ok: boolean; note: string }

/** El elemento del checklist de una pregunta del acta (`extra.item`; si no, su clave). */
export function elementoDeActa(p: PreguntaDef): string {
  const item = extraDe(p).item
  return typeof item === 'string' ? item : p.clave
}

/** Respuestas del ejecutor común → checklist del acta: «ok» es `ok`; lo demás (sin marcar o `nok`), no. */
export function checklistDeActa(d: Definicion | null | undefined, respuestas: Respuestas): FilaDeActa[] {
  return preguntasDe(d).map(p => {
    const r = respuestas[p.clave]
    const comentario = typeof r === 'object' && r !== null && !Array.isArray(r) ? (r as Respuesta).comentario : undefined
    return { item: elementoDeActa(p), ok: valorDe(r) === 'ok', note: (comentario ?? '').slice(0, 300) }
  })
}

/** La definición con el texto de cada elemento traducido (los códigos conocidos del checklist tienen su texto en
 *  la interfaz, `alm.chk_<código>`; los añadidos a mano se quedan como se escribieron). */
export function definicionDeActaEn(d: Definicion | null | undefined, idioma: string,
  textoDe: (item: string) => string): Definicion {
  return {
    secciones: (d?.secciones ?? []).map(s => ({
      ...s,
      preguntas: (s.preguntas ?? []).map(p => {
        const item = elementoDeActa(p)
        const texto = textoDe(item)
        return texto && texto !== item ? { ...p, textos: { ...(p.textos ?? {}), [idioma]: texto } } : p
      }),
    })),
  }
}
