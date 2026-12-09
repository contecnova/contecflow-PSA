/**
 * Fotos y ubicación en el móvil (F4, docs/AUDITORIAS.md §13.5).
 *
 * - `prepararFoto`: vuelve a dibujar la foto en un lienzo y la guarda como JPEG (lado mayor ≤ 1600 px). Así ocupa
 *   menos en el dispositivo y en la red y SE QUITAN LOS METADATOS EXIF (también la posición GPS que mete la
 *   cámara): la ubicación solo viaja aparte y solo si el tipo la exige y la empresa la permite (D8). Si aun así
 *   pasa del máximo de la empresa (`foto_max_kb`), baja la calidad. Los vídeos, con `comprimirVideo` (abajo).
 * - `ubicacionActual`: `navigator.geolocation` (funciona sin red con el GPS) con tiempo máximo; `null` si no hay o
 *   la persona no la da. Solo se llama si el paquete dice `ubicacion_permitida`.
 *
 * En campo (PENDIENTE 37; docs/AUDITORIAS.md §17):
 * - `pixelar`: difumina (pixelado por bloques) un rectángulo de la imagen: caras y datos que no hagan falta antes de
 *   guardar la foto (`components/formularios/AnotarFoto.tsx`). Es irreversible en la foto que se guarda.
 * - `comprimirVideo`: vuelve a grabar el vídeo en el dispositivo (lienzo + `MediaRecorder`, lado ≤ 1280 px) con la
 *   tasa de bits que lo deja por debajo de `video_max_kb`; si el navegador no puede o no gana nada, se queda el
 *   original (el servidor hace cumplir el tope: 413 `aud_video_demasiado_grande`).
 * - `prepararEvidencia`: lo que hacen los tres ejecutores (web, móvil y de fuera) antes de subir o guardar.
 * - `huellaDe`: SHA-256 en hexadecimal (comprobar el QR del ámbito sin conocer su código).
 */

const LADO_MAXIMO = 1600

export async function prepararFoto(fichero: File | Blob, maxKb: number): Promise<Blob> {
  if (!fichero.type.startsWith('image/') || typeof createImageBitmap !== 'function' || typeof document === 'undefined') return fichero
  try {
    const imagen = await createImageBitmap(fichero)
    const escala = Math.min(1, LADO_MAXIMO / Math.max(imagen.width, imagen.height))
    const lienzo = document.createElement('canvas')
    lienzo.width = Math.round(imagen.width * escala)
    lienzo.height = Math.round(imagen.height * escala)
    lienzo.getContext('2d')?.drawImage(imagen, 0, 0, lienzo.width, lienzo.height)
    imagen.close?.()
    let calidad = 0.82
    let salida: Blob | null = null
    for (let i = 0; i < 5; i += 1) {
      salida = await new Promise<Blob | null>(ok => lienzo.toBlob(ok, 'image/jpeg', calidad))
      if (!salida || !maxKb || salida.size <= maxKb * 1024) break
      calidad -= 0.15
    }
    return salida ?? fichero
  } catch {
    return fichero
  }
}

export interface Ubicacion { lat: number; lon: number; precision?: number }

export function ubicacionActual(esperaMs = 15000): Promise<Ubicacion | null> {
  if (typeof navigator === 'undefined' || !navigator.geolocation) return Promise.resolve(null)
  return new Promise(ok => {
    navigator.geolocation.getCurrentPosition(
      pos => ok({ lat: pos.coords.latitude, lon: pos.coords.longitude, precision: pos.coords.accuracy }),
      () => ok(null),
      { enableHighAccuracy: true, timeout: esperaMs, maximumAge: 60000 })
  })
}

/** Datos de una imagen (como `ImageData`, sin depender del navegador: se prueba en node). */
export interface Pixeles { data: Uint8ClampedArray; width: number; height: number }

/** Difumina por bloques el rectángulo (x, y, ancho, alto) de la imagen, en su sitio. Devuelve los píxeles tocados. */
export function pixelar(img: Pixeles, x: number, y: number, ancho: number, alto: number, bloque = 0): number {
  const x0 = Math.max(0, Math.floor(Math.min(x, x + ancho)))
  const y0 = Math.max(0, Math.floor(Math.min(y, y + alto)))
  const x1 = Math.min(img.width, Math.ceil(Math.max(x, x + ancho)))
  const y1 = Math.min(img.height, Math.ceil(Math.max(y, y + alto)))
  if (x1 <= x0 || y1 <= y0) return 0
  // Bloques de ~1/12 del lado menor de la zona (mín. 6 px): una cara deja de reconocerse.
  const b = bloque > 0 ? bloque : Math.max(6, Math.round(Math.min(x1 - x0, y1 - y0) / 12))
  let tocados = 0
  for (let by = y0; by < y1; by += b) {
    for (let bx = x0; bx < x1; bx += b) {
      const ex = Math.min(bx + b, x1)
      const ey = Math.min(by + b, y1)
      let r = 0; let g = 0; let bl = 0; let a = 0; let n = 0
      for (let py = by; py < ey; py += 1) {
        for (let px = bx; px < ex; px += 1) {
          const i = (py * img.width + px) * 4
          r += img.data[i]; g += img.data[i + 1]; bl += img.data[i + 2]; a += img.data[i + 3]; n += 1
        }
      }
      for (let py = by; py < ey; py += 1) {
        for (let px = bx; px < ex; px += 1) {
          const i = (py * img.width + px) * 4
          img.data[i] = r / n; img.data[i + 1] = g / n; img.data[i + 2] = bl / n; img.data[i + 3] = a / n
        }
      }
      tocados += n
    }
  }
  return tocados
}

const LADO_VIDEO = 1280
const AUDIO_BPS = 64_000

/** Bits por segundo de vídeo para que `segundos` de grabación quepan en `maxKb` (con un 10 % de margen). */
export function tasaDeVideo(maxKb: number, segundos: number): number {
  if (!maxKb || !segundos || segundos <= 0) return 0
  return Math.max(150_000, Math.floor((maxKb * 1024 * 8 * 0.9) / segundos) - AUDIO_BPS)
}

/** Vuelve a grabar el vídeo para que quepa en `maxKb`. Si no se puede (navegador, formato) o no gana nada, el original. */
export async function comprimirVideo(fichero: File | Blob, maxKb: number): Promise<Blob> {
  if (!fichero.type.startsWith('video/') || !maxKb || fichero.size <= maxKb * 1024) return fichero
  if (typeof document === 'undefined' || typeof MediaRecorder === 'undefined') return fichero
  const url = URL.createObjectURL(fichero)
  try {
    const video = document.createElement('video')
    video.muted = true
    video.playsInline = true
    video.src = url
    await new Promise<void>((ok, mal) => { video.onloadedmetadata = () => ok(); video.onerror = () => mal(new Error('video')) })
    const segundos = Number.isFinite(video.duration) ? video.duration : 0
    const bps = tasaDeVideo(maxKb, segundos)
    if (!bps) return fichero
    const escala = Math.min(1, LADO_VIDEO / Math.max(video.videoWidth || 1, video.videoHeight || 1))
    const lienzo = document.createElement('canvas')
    lienzo.width = Math.max(2, Math.round((video.videoWidth || 2) * escala))
    lienzo.height = Math.max(2, Math.round((video.videoHeight || 2) * escala))
    const ctx = lienzo.getContext('2d')
    const flujo = (lienzo as HTMLCanvasElement & { captureStream?: (fps?: number) => MediaStream }).captureStream?.(24)
    if (!ctx || !flujo) return fichero
    const tipo = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm', 'video/mp4']
      .find(x => MediaRecorder.isTypeSupported?.(x))
    if (!tipo) return fichero
    const grabador = new MediaRecorder(flujo, { mimeType: tipo, videoBitsPerSecond: bps })
    const trozos: Blob[] = []
    grabador.ondataavailable = e => { if (e.data.size) trozos.push(e.data) }
    const fin = new Promise<void>(ok => { grabador.onstop = () => ok() })
    let vivo = true
    const pintar = () => { if (!vivo) return; ctx.drawImage(video, 0, 0, lienzo.width, lienzo.height); requestAnimationFrame(pintar) }
    grabador.start(1000)
    await video.play()
    pintar()
    await new Promise<void>(ok => { video.onended = () => ok() })
    vivo = false
    grabador.stop()
    await fin
    const salida = new Blob(trozos, { type: tipo.split(';')[0] })
    return salida.size > 0 && salida.size < fichero.size ? salida : fichero
  } catch {
    return fichero
  } finally {
    URL.revokeObjectURL(url)
  }
}

/** Antes de subir o guardar una evidencia: la foto sin EXIF y dentro de su tope; el vídeo comprimido; lo demás igual. */
export async function prepararEvidencia(fichero: File | Blob, tipo: 'foto' | 'video' | 'adjunto',
  politica: { foto_max_kb?: number; video_max_kb?: number }): Promise<Blob> {
  if (tipo === 'foto') return prepararFoto(fichero, politica.foto_max_kb ?? 0)
  if (tipo === 'video') return comprimirVideo(fichero, politica.video_max_kb ?? 0)
  return fichero
}

/** El fichero listo para subir con un nombre que case con su tipo (JPEG tras quitar el EXIF, WebM tras comprimir). */
export function comoFichero(listo: Blob, original: File | Blob, base: string): File {
  if (listo === original && original instanceof File) return original
  const ext = (listo.type.split('/')[1] || 'bin').split(';')[0].replace('jpeg', 'jpg')
  return new File([listo], `${base}.${ext}`, { type: listo.type || 'application/octet-stream' })
}

/** SHA-256 en hexadecimal (Web Crypto). */
export async function huellaDe(texto: string): Promise<string> {
  const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto)))
  return Array.from(bytes, x => x.toString(16).padStart(2, '0')).join('')
}

/** El código de lo leído en una etiqueta de ámbito: la dirección `…/auditorias/qr/<código>` o el código suelto. */
export function codigoDeQr(leido: string): string {
  const t = (leido || '').trim()
  const i = t.indexOf('/auditorias/qr/')
  const resto = i >= 0 ? t.slice(i + '/auditorias/qr/'.length) : (t.includes('://') ? '' : t)
  return decodeURIComponent(resto.split(/[/?#]/)[0] || '').slice(0, 64)
}

/** Id local de una evidencia (se cambia por el del servidor al sincronizar). */
export function idLocal(): string {
  const r = Array.from(crypto.getRandomValues(new Uint8Array(8)), x => x.toString(16).padStart(2, '0')).join('')
  return `local:${r}`
}
