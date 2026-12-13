/**
 * Riesgo de desvío de proyectos en lote (PENDIENTE 55, rendimiento, 09-12-2026; PENDIENTE 78, 13-12-2026).
 *
 * Medido en el navegador: la lista de proyectos hacía una petición `POST /predictions/overrun-risk` por tarjeta (40 en
 * una página de 40). Cada insignia sigue pidiendo el suyo con react-query, pero las peticiones del mismo instante se
 * juntan en una sola (`project_ids`).
 *
 * PENDIENTE 78: la lista trae TODOS los proyectos (366 en la demo de 10 años) y el servidor atiende como mucho
 * `lote_max` por petición (`PREDICTIONS_BATCH_MAX`). Lo que no cabía se pedía suelto, uno a uno: medido en la API del
 * usuario, 1 lote de 100 y ~250 peticiones sueltas en un minuto (con 429 del límite de peticiones). Ahora lo que no
 * cabe va en más lotes de `lote_max`, en paralelo; y, conocido el tope, los siguientes lotes ya salen partidos.
 */
import { predictionsApi } from './api'
import type { PrediccionDeDesvio, PrediccionImposible } from './api/tipos-analitica'

type Prediccion = PrediccionDeDesvio | PrediccionImposible
interface Espera { resolver: (p: Prediccion) => void; fallar: (e: unknown) => void }

let pendientes = new Map<string, Espera[]>()
let programado = false
/** El tope que devolvió el servidor la última vez (`lote_max`); sin conocerlo, todo en una petición. */
let loteMax: number | null = null

function trocear(ids: string[]): string[][] {
  const tam = loteMax && loteMax > 0 ? loteMax : ids.length
  const trozos: string[][] = []
  for (let i = 0; i < ids.length; i += tam) trozos.push(ids.slice(i, i + tam))
  return trozos
}

/** Pide un lote; lo que el servidor no devuelva (no cupo) va en lotes del tamaño que diga, en paralelo. */
async function pedir(ids: string[]): Promise<Record<string, Prediccion>> {
  const datos = (await predictionsApi.overrunRiskLote(ids)).data
  const items: Record<string, Prediccion> = { ...(datos?.items ?? {}) }
  if (datos?.lote_max) loteMax = datos.lote_max
  const faltan = ids.filter((id) => !items[id])
  // Sin avance (el servidor no devolvió ninguno), se para: lo que falte lo resuelve la petición de un proyecto.
  if (faltan.length && faltan.length < ids.length) {
    const resto = await Promise.all(trocear(faltan).map(pedir))
    resto.forEach((r) => Object.assign(items, r))
  }
  return items
}

async function vaciar(): Promise<void> {
  const lote = pendientes
  pendientes = new Map()
  programado = false
  let items: Record<string, Prediccion> = {}
  try {
    const trozos = await Promise.all(trocear([...lote.keys()]).map(pedir))
    trozos.forEach((r) => Object.assign(items, r))
  } catch (e) {
    lote.forEach((esperas) => esperas.forEach((x) => x.fallar(e)))
    return
  }
  lote.forEach((esperas, id) => {
    const propia = items[id]
    const resultado = propia ? Promise.resolve(propia) : predictionsApi.overrunRisk(id).then((r) => r.data)
    resultado.then((p) => esperas.forEach((x) => x.resolver(p)), (e) => esperas.forEach((x) => x.fallar(e)))
  })
}

/** La predicción de un proyecto; las pedidas en el mismo instante viajan en una sola petición. */
export function riesgoDeProyecto(projectId: string): Promise<Prediccion> {
  return new Promise((resolver, fallar) => {
    const esperas = pendientes.get(projectId) ?? []
    esperas.push({ resolver, fallar })
    pendientes.set(projectId, esperas)
    if (!programado) {
      programado = true
      setTimeout(() => { void vaciar() }, 0)
    }
  })
}

/** Solo para pruebas: olvida el tope aprendido del servidor. */
export function olvidarTopeDeLote(): void {
  loteMax = null
}
