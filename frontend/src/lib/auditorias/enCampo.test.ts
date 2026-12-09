// @vitest-environment node
/**
 * Auditorías en campo (PENDIENTE 37; docs/AUDITORIAS.md §17): difuminar en la foto, tasa del vídeo comprimido, QR del
 * ámbito comprobado por huella, copia local de una persona de FUERA separada de la de la sesión y sincronizada por el
 * canal (con el depósito de la copia en conflicto por la ruta del canal).
 */
import { afterEach, describe, expect, it } from 'vitest'
import Dexie from 'dexie'
import { almacenDeFuera, almacenDeSesion, establecerAmbitoAuditorias, operaciones } from './almacenSinConexion'
import { codigoDeQr, comoFichero, huellaDe, pixelar, tasaDeVideo } from './fotos'
import { sincronizarAuditorias } from './sincronizar'
import { clienteDeCanal, paqueteDeFuera } from './externoSinConexion'
import { comprobarQr } from '../../components/auditorias/LectorQr'
import type { CanalExterno, FichaExterna } from '../../services/api/auditoriasExternos'

describe('difuminar la foto (pixelado por bloques)', () => {
  it('iguala cada bloque y no toca lo de fuera de la zona', () => {
    const ancho = 8
    const alto = 4
    const data = new Uint8ClampedArray(ancho * alto * 4)
    for (let i = 0; i < ancho * alto; i += 1) { data[i * 4] = i * 7 % 256; data[i * 4 + 1] = 10; data[i * 4 + 2] = 20; data[i * 4 + 3] = 255 }
    const antes = Array.from(data)
    const tocados = pixelar({ data, width: ancho, height: alto }, 0, 0, 4, 4, 4)
    expect(tocados).toBe(16)
    const rojos = new Set<number>()
    for (let y = 0; y < 4; y += 1) for (let x = 0; x < 4; x += 1) rojos.add(data[(y * ancho + x) * 4])
    expect(rojos.size).toBe(1)                                    // un solo color en el bloque: irreconocible
    for (let y = 0; y < 4; y += 1) for (let x = 4; x < 8; x += 1) {
      const i = (y * ancho + x) * 4
      expect(data[i]).toBe(antes[i])                              // fuera de la zona, igual
    }
  })
  it('una zona fuera de la imagen no toca nada y acepta arrastrar hacia atrás', () => {
    const img = { data: new Uint8ClampedArray(4 * 4 * 4), width: 4, height: 4 }
    expect(pixelar(img, 10, 10, 5, 5)).toBe(0)
    expect(pixelar(img, 4, 4, -4, -4, 2)).toBe(16)
  })
})

describe('vídeo comprimido en el dispositivo', () => {
  it('la tasa deja la grabación por debajo del tope (con margen y audio)', () => {
    const bps = tasaDeVideo(10_240, 60)                            // 10 MB, 1 minuto
    expect(bps).toBeGreaterThan(0)
    expect(((bps + 64_000) * 60) / 8).toBeLessThanOrEqual(10_240 * 1024)
    expect(tasaDeVideo(0, 60)).toBe(0)
    expect(tasaDeVideo(10_240, 0)).toBe(0)
  })
  it('el fichero listo lleva un nombre que casa con su tipo', () => {
    const original = new File(['x'], 'IMG_0001.HEIC', { type: 'image/heic' })
    expect(comoFichero(original, original, 'p1')).toBe(original)
    expect(comoFichero(new Blob(['y'], { type: 'image/jpeg' }), original, 'p1').name).toBe('p1.jpg')
    expect(comoFichero(new Blob(['y'], { type: 'video/webm' }), original, 'p1').name).toBe('p1.webm')
  })
})

describe('QR del ámbito', () => {
  it('saca el código de la dirección de la etiqueta o del texto suelto', () => {
    expect(codigoDeQr('https://app.example/auditorias/qr/AbC_123-x?y=1')).toBe('AbC_123-x')
    expect(codigoDeQr('AbC_123-x')).toBe('AbC_123-x')
    expect(codigoDeQr('https://otra.example/cosa')).toBe('')
  })
  it('se comprueba por huella: el dispositivo nunca conoce el código', async () => {
    const huella = await huellaDe('codigo-del-ambito')
    expect((await comprobarQr('https://x/auditorias/qr/codigo-del-ambito', huella)).coincide).toBe(true)
    expect((await comprobarQr('otro', huella)).coincide).toBe(false)
    expect((await comprobarQr('otro', null)).coincide).toBeNull()
  })
})

const AUD = 'aud-fuera-0001'
function ficha(): FichaExterna {
  return {
    id: AUD, codigo: 'AUD-0099', titulo: null, tipo_nombres: { es: 'Proveedor' }, estado: 'en_curso', fecha_prevista: null,
    ventana_hasta: null, enviada_en: null, idioma: 'es', definicion: { secciones: [] } as unknown as FichaExterna['definicion'],
    idiomas: ['es'], respuestas: {}, evidencias: [], firma_auditor: false, evaluacion: {} as FichaExterna['evaluacion'],
    ubicacion_permitida: false, politica: { fotos_max: 10, foto_max_kb: 2048, firma_exigida: false, dias_copia_local: 3 },
    permisos: { empezar: false, responder: true, enviar: true }, almacen: 'ext-0123456789abcdef', ambito: null,
  }
}

describe('sin conexión para quien ejecuta desde fuera', () => {
  afterEach(async () => {
    establecerAmbitoAuditorias(null, null)
    await Dexie.delete('contecflow_auditorias_ext-0123456789abcdef')
  })

  it('su copia es aparte de la de la sesión y caduca con el plazo de la empresa', async () => {
    establecerAmbitoAuditorias('user-1', 'org-a')
    const fuera = almacenDeFuera(ficha().almacen as string)
    expect(fuera).not.toBe(almacenDeSesion)
    const p = paqueteDeFuera(ficha(), new Date('2026-12-09T00:00:00Z'))
    expect(p.caduca_en).toBe('2026-12-12T00:00:00.000Z')
    await fuera.guardarPaquete(p)
    await fuera.encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'ok' }] })
    expect(await fuera.operaciones(AUD)).toHaveLength(1)
    expect(await operaciones(AUD)).toHaveLength(0)                // nada en la de la sesión
  })

  it('sube por el canal y, en conflicto, deposita la copia y su fichero por la ruta del canal', async () => {
    const fuera = almacenDeFuera(ficha().almacen as string)
    await fuera.guardarPaquete(paqueteDeFuera(ficha()))
    await fuera.encolar(AUD, 'respuestas', { items: [{ pregunta: 'p1', valor: 'ok' }] })
    await fuera.encolar(AUD, 'evidencia', { local_id: 'local:1', tipo: 'foto', pregunta: 'p1' },
      { local_id: 'local:1', blob: new Blob(['jpg'], { type: 'image/jpeg' }), nombre: 'p1.jpg' })
    const llamadas: string[] = []
    const conflicto = { response: { status: 409, data: { code: 'aud_estado_no_permite' } } }
    const canal = {
      responder: async () => { llamadas.push('responder'); throw conflicto },
      depositar: async (id: string) => { llamadas.push(`depositar:${id}`); return { id: 'copia-1' } },
      subirFicheroDeCopia: async (id: string, copia: string, local: string) => { llamadas.push(`fichero:${id}:${copia}:${local}`); return {} },
    } as unknown as CanalExterno
    const r = await sincronizarAuditorias(clienteDeCanal(canal), fuera)
    expect(r.depositadas).toBe(1)
    expect(llamadas).toEqual(['responder', `depositar:${AUD}`, `fichero:${AUD}:copia-1:local:1`])
    expect(await fuera.operaciones(AUD)).toHaveLength(0)          // llegó entera: fuera del dispositivo
  })
})
