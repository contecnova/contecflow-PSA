// Paridad de la evaluación de formularios (Auditorías F1, docs/AUDITORIAS.md §10.3).
// Los MISMOS casos que tests/test_formularios_f1.py, leídos del fichero común
// app/data/formularios/casos_de_paridad.json. `comprobar` hace lo mismo que
// `comprobar_evaluacion` del lado de Python: solo mira lo que el caso pone en `espera`.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

import { cumple, evaluar } from './evaluar'
import type { Definicion, Evaluacion, OpcionesDeEvaluacion, Respuestas } from './evaluar'

interface CasoCondicion { nombre: string; condicion: unknown; valores: Record<string, unknown>; espera: boolean }
interface CasoEvaluacion {
  nombre: string; definicion: string; respuestas?: Respuestas; opciones?: OpcionesDeEvaluacion
  espera: Record<string, unknown>
}
interface Casos {
  definiciones: Record<string, Definicion>; condiciones: CasoCondicion[]; evaluaciones: CasoEvaluacion[]
}

const RUTA = resolve(__dirname, '..', '..', '..', '..', 'app', 'data', 'formularios', 'casos_de_paridad.json')
const CASOS = JSON.parse(readFileSync(RUTA, 'utf8')) as Casos

type Mapa<T> = Record<string, T>

function comprobar(r: Evaluacion, espera: Record<string, unknown>): void {
  for (const clave of ['nota', 'semaforo', 'critica_fallada', 'completa', 'errores', 'progreso'] as const) {
    if (clave in espera) expect(r[clave], clave).toEqual(espera[clave])
  }
  for (const [s, nota] of Object.entries((espera.secciones ?? {}) as Mapa<number | null>)) {
    expect(r.secciones[s].nota, s).toBe(nota)
  }
  for (const [s, vis] of Object.entries((espera.secciones_visibles ?? {}) as Mapa<boolean>)) {
    expect(r.secciones[s].visible, s).toBe(vis)
  }
  for (const [p, vis] of Object.entries((espera.visibles ?? {}) as Mapa<boolean>)) {
    expect(r.preguntas[p].visible, p).toBe(vis)
  }
  for (const [p, errores] of Object.entries((espera.errores_por_pregunta ?? {}) as Mapa<string[]>)) {
    expect(r.preguntas[p].errores, p).toEqual(errores)
  }
  for (const [p, puntos] of Object.entries((espera.puntos ?? {}) as Mapa<number>)) {
    expect(r.preguntas[p].puntos, p).toBe(puntos)
  }
  for (const [p, na] of Object.entries((espera.na ?? {}) as Mapa<boolean>)) {
    expect(r.preguntas[p].na, p).toBe(na)
  }
  for (const [p, muestras] of Object.entries((espera.muestras_falladas ?? {}) as Mapa<number[]>)) {
    expect(r.preguntas[p].muestras_falladas, p).toEqual(muestras)
  }
  if ('hallazgos' in espera) expect(r.hallazgos_propuestos.map(h => h.pregunta)).toEqual(espera.hallazgos)
  for (const [p, clasif] of Object.entries((espera.clasificaciones ?? {}) as Mapa<string>)) {
    expect(r.hallazgos_propuestos.find(h => h.pregunta === p)?.clasificacion, p).toBe(clasif)
  }
}

describe('evaluación de formularios: paridad con Python (casos comunes)', () => {
  it('el fichero común tiene casos de los dos tipos', () => {
    expect(CASOS.condiciones.length).toBeGreaterThan(10)
    expect(CASOS.evaluaciones.length).toBeGreaterThan(10)
  })

  for (const caso of CASOS.condiciones) {
    it(`condición: ${caso.nombre}`, () => {
      const valores = caso.valores
      expect(cumple(caso.condicion, k => (k in valores ? valores[k] : null))).toBe(caso.espera)
    })
  }

  for (const caso of CASOS.evaluaciones) {
    it(`evaluación: ${caso.nombre}`, () => {
      comprobar(evaluar(CASOS.definiciones[caso.definicion], caso.respuestas ?? {}, caso.opciones ?? {}), caso.espera)
    })
  }
})
