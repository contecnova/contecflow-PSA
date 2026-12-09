/**
 * Riesgo de desvío de proyectos en lote (PENDIENTE 55, rendimiento, 09-12-2026).
 *
 * Medido en el navegador: la lista de proyectos hacía una petición `POST /predictions/overrun-risk` por tarjeta (40 en
 * una página de 40). Cada insignia sigue pidiendo el suyo con react-query, pero las peticiones del mismo instante se
 * juntan en una sola (`project_ids`). Lo que el servidor no devuelva (su tope es `PREDICTIONS_BATCH_MAX`) se pide
 * suelto, como antes.
 */
import { predictionsApi } from './api'
import type { PrediccionDeDesvio, PrediccionImposible } from './api/tipos-analitica'

type Prediccion = PrediccionDeDesvio | PrediccionImposible
interface Espera { resolver: (p: Prediccion) => void; fallar: (e: unknown) => void }

let pendientes = new Map<string, Espera[]>()
let programado = false

async function vaciar(): Promise<void> {
  const lote = pendientes
  pendientes = new Map()
  programado = false
  let items: Record<string, Prediccion> = {}
  try {
    items = (await predictionsApi.overrunRiskLote([...lote.keys()])).data?.items ?? {}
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
