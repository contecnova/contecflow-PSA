// @vitest-environment node
/**
 * PENDIENTE 72 (12-12-2026): el ámbito de las copias sin conexión vive fuera de Dexie. La sesión lo fija aquí; el
 * almacén de auditorías lo sigue desde que se carga, y al salir borra la copia de quien se fue aunque el ámbito ya
 * se haya soltado. La clave de BI lleva empresa y persona.
 */
import { afterEach, describe, expect, it } from 'vitest'
import Dexie from 'dexie'
import { ambitoSinConexion, fijarAmbitoSinConexion } from './ambitoSinConexion'
import { almacenDeSesion, borrarAlSalirDe, encolar, nombreDeLaBase } from '../lib/auditorias/almacenSinConexion'
import { cacheBiKpis, getCachedBiKpis } from './biOfflineDb'

afterEach(() => { fijarAmbitoSinConexion(null, null) })

describe('ámbito sin conexión', () => {
  it('el almacén de auditorías sigue el ámbito fijado por la sesión', () => {
    fijarAmbitoSinConexion('user-1', 'org-a')
    expect(ambitoSinConexion()).toEqual({ userId: 'user-1', orgId: 'org-a' })
    expect(almacenDeSesion.ambito).toBe(nombreDeLaBase('user-1', 'org-a'))
    fijarAmbitoSinConexion(null, null)
    expect(almacenDeSesion.ambito).toBeNull()
  })

  it('al salir borra la copia de quien se fue aunque el ámbito ya esté suelto', async () => {
    fijarAmbitoSinConexion('user-2', 'org-a')
    const nombre = nombreDeLaBase('user-2', 'org-a')
    await encolar('aud-1', 'empezar', {})
    expect(await Dexie.getDatabaseNames()).toContain(nombre)
    const previo = ambitoSinConexion()
    fijarAmbitoSinConexion(null, null)
    await borrarAlSalirDe(previo)
    expect(await Dexie.getDatabaseNames()).not.toContain(nombre)
    expect(almacenDeSesion.ambito).toBeNull()
  })

  it('la copia de BI no guarda ni lee sin ámbito y separa personas', async () => {
    await cacheBiKpis('p', { a: 1 })
    expect(await getCachedBiKpis('p')).toBeNull()
    fijarAmbitoSinConexion('user-1', 'org-a')
    await cacheBiKpis('p', { a: 1 })
    expect(await getCachedBiKpis('p')).toEqual({ a: 1 })
    fijarAmbitoSinConexion('user-3', 'org-a')
    expect(await getCachedBiKpis('p')).toBeNull()
  })
})
