/**
 * Ámbito de las copias sin conexión (persona y empresa con sesión), sin Dexie.
 *
 * PENDIENTE 72 (12-12-2026, docs/auditoria/72_CHUNK_INDEX.md, propuesta A): `AuthContext` fijaba el ámbito llamando
 * a los almacenes (`biOfflineDb`, auditorías sin conexión), y eso metía Dexie (~94 KiB) en el JS que se ejecuta antes
 * de pintar. Ahora el ámbito vive aquí, síncrono y ligero: la copia de BI lo lee al formar cada clave y el almacén de
 * auditorías se suscribe al cargarse. Los almacenes (y Dexie) se cargan cuando alguien los usa.
 */
export interface AmbitoSinConexion {
  userId: string
  orgId: string | null
}

type Oyente = (ambito: AmbitoSinConexion | null) => void

let actual: AmbitoSinConexion | null = null
const oyentes = new Set<Oyente>()

/** Lo fija la sesión: `null` al salir. Avisa a los almacenes ya cargados. */
export function fijarAmbitoSinConexion(userId: string | null | undefined, orgId: string | null | undefined): void {
  const nuevo = userId ? { userId, orgId: orgId ?? null } : null
  if (nuevo?.userId === actual?.userId && nuevo?.orgId === actual?.orgId) return
  actual = nuevo
  for (const oyente of oyentes) oyente(actual)
}

export function ambitoSinConexion(): AmbitoSinConexion | null {
  return actual
}

/** Suscribe un almacén a los cambios de ámbito; devuelve la baja. */
export function alCambiarElAmbito(oyente: Oyente): () => void {
  oyentes.add(oyente)
  return () => { oyentes.delete(oyente) }
}
