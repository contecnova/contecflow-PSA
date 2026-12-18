// @vitest-environment node
/**
 * Auditorías F4 (docs/AUDITORIAS.md §13): cola local cifrada y sincronización con conflicto.
 *
 * En entorno `node` (Web Crypto, Blob y File de verdad) con `fake-indexeddb` (vitest.setup.ts). El servidor es un
 * cliente falso que apunta lo que recibe: así se prueba el orden, el cambio de ids locales por los del servidor,
 * la idempotencia y que en conflicto NO se pierde nada (se deposita como copia y solo entonces se borra).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Dexie from 'dexie'
import {
  PaqueteAjeno, borrarAlSalir, disponible, encolar, establecerAmbitoAuditorias, guardarPaquete, leerPaquete, leerTrabajo,
  listarDescargas, nombreDeLaBase, operaciones, purgarCaducadas, resumenDeCola,
} from './almacenSinConexion'
import { codigoDeConflicto, conIdsDelServidor, esSinRed, sincronizarAuditorias } from './sincronizar'
import type { ClienteDeSincronizacion } from './sincronizar'
import type { PaqueteAud } from '../../services/api/auditoriasSinConexion'

const ORG = 'org-a'
const YO = 'user-1'
const AUD = 'aud-00000001'

function paquete(extra: Partial<PaqueteAud> = {}): PaqueteAud {
  const dentro = new Date(Date.now() + 7 * 86400000).toISOString()
  return {
    version_paquete: 1, organization_id: ORG, user_id: YO, descargado_en: new Date().toISOString(), caduca_en: dentro, sello: 'x',
    auditoria: { id: AUD, codigo: 'AUD-0001', estado: 'asignada', idioma: 'es', bloqueada_por: null, iniciada_en: null } as PaqueteAud['auditoria'],
    version: { id: 'v1', numero: 1, huella: 'h', idiomas: ['es'] }, plantilla: null, tipo_def: null,
    definicion: { secciones: [{ clave: 's1', titulos: { es: 'S1' }, preguntas: [
      { clave: 'p1', tipo: 'ok_nok_na', textos: { es: '¿Orden?' } }, { clave: 'p2', tipo: 'foto', textos: { es: 'Foto' } }] }] } as unknown as PaqueteAud['definicion'],
    opciones: {}, ambito: null, respuestas: {}, evidencias: [], firma_auditor: false, imagenes: [], ubicacion_permitida: false,
    politica: { dias_copia_local: 7, dias_descarga: 7, borrar_local_al_salir: true, fotos_max: 10, foto_max_kb: 2048, video_max_kb: 0, firma_exigida: false, ubicacion_permitida: false },
    ...extra,
  }
}

/** Servidor falso: apunta las llamadas; `fallos` decide qué lanza cada ruta. */
function servidor(fallos: Partial<Record<keyof ClienteDeSincronizacion, unknown>> = {}) {
  const llamadas: { ruta: string; args: unknown[] }[] = []
  let n = 0
  const hacer = <T,>(ruta: keyof ClienteDeSincronizacion, valor: T) => async (...args: unknown[]): Promise<T> => {
    llamadas.push({ ruta, args })
    if (fallos[ruta]) throw fallos[ruta]
    return valor
  }
  const cliente: ClienteDeSincronizacion = {
    empezar: hacer('empezar', {}),
    subirEvidencia: async (...args: unknown[]) => { llamadas.push({ ruta: 'subirEvidencia', args }); if (fallos.subirEvidencia) throw fallos.subirEvidencia; n += 1; return { id: `srv-ev-${n}` } },
    responder: hacer('responder', {}),
    firmar: hacer('firmar', {}),
    enviar: hacer('enviar', {}),
    depositar: hacer('depositar', { id: 'copia-1' }),
    subirFicheroDeCopia: hacer('subirFicheroDeCopia', {}),
  }
  return { cliente, llamadas }
}

const conflicto = (code: string, status = 409) => ({ response: { status, data: { code } } })

beforeEach(() => { establecerAmbitoAuditorias(YO, ORG) })
afterEach(async () => {
  establecerAmbitoAuditorias(null, null)
  for (const n of await Dexie.getDatabaseNames()) await Dexie.delete(n)
  vi.unstubAllGlobals()
})

describe('copia local cifrada', () => {
  it('sin sesión no hay almacén ni nada que contar', async () => {
    establecerAmbitoAuditorias(null, null)
    expect(disponible()).toBe(false)
    await expect(encolar(AUD, 'empezar', {})).rejects.toThrow()
    expect(await resumenDeCola()).toEqual({ pendientes: 0, conflictos: 0, errores: 0 })
  })

  it('rechaza un paquete de otra empresa o de otra persona', async () => {
    await expect(guardarPaquete(paquete({ organization_id: 'org-b' }))).rejects.toBeInstanceOf(PaqueteAjeno)
    await expect(guardarPaquete(paquete({ user_id: 'otra' }))).rejects.toBeInstanceOf(PaqueteAjeno)
    expect(await listarDescargas()).toEqual([])
  })

  it('guarda cifrado: en IndexedDB no queda el texto en claro', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'nok', comentario: 'SECRETO-COMENTARIO' }] })
    const crudo = new Dexie(nombreDeLaBase(YO, ORG))
    crudo.version(1).stores({ meta: 'id', paquetes: 'id, caduca_en', trabajo: 'id', cola: '++id, auditoria_id, situacion', ficheros: 'id, auditoria_id' })
    const filas = await crudo.table('cola').toArray()
    crudo.close()
    expect(filas).toHaveLength(1)
    const bytes = new TextDecoder().decode(new Uint8Array(filas[0].datos as ArrayBuffer))
    expect(bytes).not.toContain('SECRETO-COMENTARIO')
    // Descifrado por la API del almacén, sí.
    const ops = await operaciones(AUD)
    expect((ops[0].datos.items as { comentario: string }[])[0].comentario).toBe('SECRETO-COMENTARIO')
  })

  it('cada persona y empresa tiene su base: otra no ve lo de la primera', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', { idioma: 'es' })
    establecerAmbitoAuditorias(YO, 'org-b')
    expect(await operaciones()).toEqual([])
    expect(await leerPaquete(AUD)).toBeNull()
    establecerAmbitoAuditorias('otra-persona', ORG)
    expect(await operaciones()).toEqual([])
    establecerAmbitoAuditorias(YO, ORG)
    expect(await operaciones()).toHaveLength(1)
  })

  it('lo caducado se borra (también lo pendiente)', async () => {
    await guardarPaquete(paquete({ caduca_en: new Date(Date.now() - 1000).toISOString() }))
    await encolar(AUD, 'empezar', {})
    expect(await purgarCaducadas()).toBe(1)
    expect(await leerPaquete(AUD)).toBeNull()
    expect(await operaciones()).toEqual([])
  })

  it('al salir con red y la política de la empresa, se borra la base entera (clave incluida)', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', {})
    await borrarAlSalir()
    expect(disponible()).toBe(false)
    expect(await Dexie.getDatabaseNames()).not.toContain(nombreDeLaBase(YO, ORG))
  })

  it('al salir SIN red se conserva lo pendiente y se borra lo descargado', async () => {
    vi.stubGlobal('navigator', { onLine: false, userAgent: 'test' })
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', {})
    await borrarAlSalir()
    establecerAmbitoAuditorias(YO, ORG)
    expect(await leerPaquete(AUD)).toBeNull()
    expect(await operaciones(AUD)).toHaveLength(1)
  })
})

describe('sincronización', () => {
  it('sube en orden, cambia los ids locales por los del servidor y deja el dispositivo limpio al enviar', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', { idioma: 'es', capturado_en: '2026-11-30T08:00:00Z' })
    const foto = new Blob(['jpeg'], { type: 'image/jpeg' })
    await encolar(AUD, 'evidencia', { local_id: 'local:f1', tipo: 'foto', pregunta: 'p2', tomada_en: '2026-11-30T08:01:00Z' },
      { local_id: 'local:f1', blob: foto, nombre: 'p2.jpg' })
    await encolar(AUD, 'respuestas', { items: [
      { pregunta: 'p1', valor: 'ok', clave_idempotencia: 'k1' }, { pregunta: 'p2', valor: ['local:f1'], clave_idempotencia: 'k2' }] })
    await encolar(AUD, 'enviar', { capturado_en: '2026-11-30T08:05:00Z' })
    const t = await leerTrabajo(AUD)
    expect(t).not.toBeNull()
    const { guardarTrabajo } = await import('./almacenSinConexion')
    await guardarTrabajo(AUD, { ...t!, estado: 'enviada' })

    const { cliente, llamadas } = servidor()
    const r = await sincronizarAuditorias(cliente)
    expect(r).toMatchObject({ enviadas: 4, conflictos: 0, errores: 0, sin_red: false })
    expect(llamadas.map(l => l.ruta)).toEqual(['empezar', 'subirEvidencia', 'responder', 'enviar'])
    // Las respuestas llevan el id de la evidencia en el servidor y el bloque del registro de sincronización.
    const [, items, sc] = llamadas[2].args as [string, { pregunta: string; valor: unknown; clave_idempotencia: string }[], Record<string, string>]
    expect(items.find(x => x.pregunta === 'p2')?.valor).toEqual(['srv-ev-1'])
    expect(items.map(x => x.clave_idempotencia)).toEqual(['k1', 'k2'])
    expect(sc.dispositivo).toBeTruthy()
    expect(sc.capturado_desde).toBeTruthy()
    // Enviada y sin nada pendiente: fuera del dispositivo (minimización).
    expect(await operaciones()).toEqual([])
    expect(await leerPaquete(AUD)).toBeNull()
  })

  it('sin red no se pierde nada y se para', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', {})
    await encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'ok' }] })
    const { cliente } = servidor({ empezar: { code: 'ERR_NETWORK' } })
    const r = await sincronizarAuditorias(cliente)
    expect(r.sin_red).toBe(true)
    expect((await operaciones(AUD)).map(o => o.situacion)).toEqual(['pendiente', 'pendiente'])
  })

  it('CONFLICTO: otro auditor tiene el bloqueo → todo se deposita como copia (con sus ficheros) y solo entonces se borra', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', {})
    await encolar(AUD, 'evidencia', { local_id: 'local:f9', tipo: 'foto', pregunta: 'p2' },
      { local_id: 'local:f9', blob: new Blob(['x'], { type: 'image/jpeg' }), nombre: 'p2.jpg' })
    await encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'nok', comentario: 'roto' }, { pregunta: 'p2', valor: ['local:f9'] }] })
    const { cliente, llamadas } = servidor({ empezar: conflicto('aud_bloqueada') })
    const r = await sincronizarAuditorias(cliente)
    expect(r).toMatchObject({ depositadas: 1, conflictos: 0, enviadas: 0 })
    const dep = llamadas.find(l => l.ruta === 'depositar')!
    const datos = dep.args[1] as { clave: string; motivo: string; respuestas: { pregunta: string; valor: unknown }[]; evidencias: { local_id: string }[] }
    expect(datos.motivo).toBe('aud_bloqueada')
    expect(datos.clave).toContain(AUD.slice(0, 8))
    expect(datos.respuestas.map(x => x.pregunta).sort()).toEqual(['p1', 'p2'])
    expect(datos.evidencias.map(e => e.local_id)).toEqual(['local:f9'])
    expect(llamadas.filter(l => l.ruta === 'subirFicheroDeCopia').map(l => l.args[1])).toEqual(['local:f9'])
    // Ya está en el servidor: fuera del dispositivo.
    expect(await operaciones()).toEqual([])
  })

  it('CONFLICTO sin red para depositar: queda visible en conflicto y se deposita en la siguiente (idempotente por clave)', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'empezar', {})
    await encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'ok' }] })
    const primero = servidor({ empezar: conflicto('aud_estado_no_permite'), depositar: { code: 'ERR_NETWORK' } })
    const r1 = await sincronizarAuditorias(primero.cliente)
    expect(r1.sin_red).toBe(true)
    expect((await operaciones(AUD)).every(o => o.situacion === 'conflicto')).toBe(true)
    expect(await resumenDeCola()).toEqual({ pendientes: 0, conflictos: 2, errores: 0 })
    const segundo = servidor()
    const r2 = await sincronizarAuditorias(segundo.cliente)
    expect(r2.depositadas).toBe(1)
    expect(segundo.llamadas.map(l => l.ruta)).toEqual(['depositar'])
    expect((segundo.llamadas[0].args[1] as { motivo: string }).motivo).toBe('aud_estado_no_permite')
    expect(await operaciones()).toEqual([])
  })

  it('un error que no es conflicto (422) se queda visible y para lo que va detrás', async () => {
    await guardarPaquete(paquete())
    await encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'ok' }] })
    await encolar(AUD, 'enviar', {})
    const { cliente, llamadas } = servidor({ enviar: { response: { status: 422, data: { code: 'aud_incompleta' } } } })
    const r = await sincronizarAuditorias(cliente)
    expect(r.errores).toBe(1)
    expect(llamadas.map(l => l.ruta)).toEqual(['responder', 'enviar'])
    const ops = await operaciones(AUD)
    expect(ops).toHaveLength(1)
    expect(ops[0]).toMatchObject({ clase: 'enviar', situacion: 'error', error: 'aud_incompleta' })
  })
})

describe('utilidades de la sincronización', () => {
  it('distingue sin red, conflicto y otros errores', () => {
    expect(esSinRed({})).toBe(true)
    expect(esSinRed({ response: { status: 503, data: { error: 'Sin conexion' } } })).toBe(true)
    expect(esSinRed({ response: { status: 409 } })).toBe(false)
    expect(codigoDeConflicto(conflicto('aud_bloqueada'))).toBe('aud_bloqueada')
    expect(codigoDeConflicto(conflicto('aud_no_eres_el_auditor', 403))).toBe('aud_no_eres_el_auditor')
    expect(codigoDeConflicto({ response: { status: 404, data: {} } })).toBe('no_encontrado')
    expect(codigoDeConflicto({ response: { status: 422, data: { code: 'aud_incompleta' } } })).toBeNull()
  })

  it('cambia ids locales por los del servidor', () => {
    expect(conIdsDelServidor(['local:a', 'srv-x', 'local:b'], { 'local:a': 'S1' })).toEqual(['S1', 'srv-x', 'local:b'])
    expect(conIdsDelServidor('ok', { 'local:a': 'S1' })).toBe('ok')
  })
})
