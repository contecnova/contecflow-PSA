/**
 * Fotos y ubicación en el móvil (F4, docs/AUDITORIAS.md §13.5).
 *
 * - `prepararFoto`: vuelve a dibujar la foto en un lienzo y la guarda como JPEG (lado mayor ≤ 1600 px). Así ocupa
 *   menos en el dispositivo y en la red y SE QUITAN LOS METADATOS EXIF (también la posición GPS que mete la
 *   cámara): la ubicación solo viaja aparte y solo si el tipo la exige y la empresa la permite (D8). Si aun así
 *   pasa del máximo de la empresa (`foto_max_kb`), baja la calidad. Los vídeos se guardan tal cual.
 * - `ubicacionActual`: `navigator.geolocation` (funciona sin red con el GPS) con tiempo máximo; `null` si no hay o
 *   la persona no la da. Solo se llama si el paquete dice `ubicacion_permitida`.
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

/** Id local de una evidencia (se cambia por el del servidor al sincronizar). */
export function idLocal(): string {
  const r = Array.from(crypto.getRandomValues(new Uint8Array(8)), x => x.toString(16).padStart(2, '0')).join('')
  return `local:${r}`
}
