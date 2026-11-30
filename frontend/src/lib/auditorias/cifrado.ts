/**
 * Cifrado de la copia local de auditorías sin conexión (F4, docs/AUDITORIAS.md §13.3).
 *
 * AES-GCM de 256 bits con la Web Crypto del navegador (sin librerías). La clave la genera el propio navegador
 * para cada persona y empresa, NO EXTRAÍBLE (`extractable = false`): se guarda como `CryptoKey` en la misma base
 * IndexedDB y ningún script puede leer sus bytes. Cada registro lleva su vector de inicialización aleatorio.
 *
 * Qué protege: lo guardado no se lee en claro desde las herramientas del navegador, una copia del perfil ni otra
 * aplicación; borrar la clave («borrado criptográfico») deja ilegible lo que quedara. Qué no protege: a alguien
 * que use la propia sesión abierta en el dispositivo (para eso están el bloqueo del móvil, la caducidad de la
 * copia y el borrado al salir).
 *
 * Si el navegador no guarda una `CryptoKey` en IndexedDB (entornos de prueba antiguos), se cae a una clave
 * extraíble guardada como bytes: sigue cifrado en reposo, con la clave al lado (se documenta).
 */

export interface Cifrado {
  iv: Uint8Array<ArrayBuffer>
  datos: ArrayBuffer
}

const ALGORITMO = 'AES-GCM'

/** ¿Hay Web Crypto? (solo en contextos seguros: https o localhost). Sin ella no se guarda nada sin conexión. */
export function hayCifrado(): boolean {
  return typeof crypto !== 'undefined' && !!crypto.subtle && typeof crypto.getRandomValues === 'function'
}

export async function nuevaClave(extraible = false): Promise<CryptoKey> {
  return crypto.subtle.generateKey({ name: ALGORITMO, length: 256 }, extraible, ['encrypt', 'decrypt'])
}

export async function exportarClave(clave: CryptoKey): Promise<Uint8Array<ArrayBuffer>> {
  return new Uint8Array(await crypto.subtle.exportKey('raw', clave))
}

export async function importarClave(bytes: Uint8Array<ArrayBuffer>): Promise<CryptoKey> {
  return crypto.subtle.importKey('raw', bytes, { name: ALGORITMO }, false, ['encrypt', 'decrypt'])
}

export async function cifrarBytes(clave: CryptoKey, bytes: ArrayBuffer | Uint8Array<ArrayBuffer>): Promise<Cifrado> {
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const datos = await crypto.subtle.encrypt({ name: ALGORITMO, iv }, clave, bytes)
  return { iv, datos }
}

export async function descifrarBytes(clave: CryptoKey, c: Cifrado): Promise<ArrayBuffer> {
  return crypto.subtle.decrypt({ name: ALGORITMO, iv: c.iv }, clave, c.datos)
}

export async function cifrarJson(clave: CryptoKey, valor: unknown): Promise<Cifrado> {
  return cifrarBytes(clave, new TextEncoder().encode(JSON.stringify(valor ?? null)))
}

export async function descifrarJson<T>(clave: CryptoKey, c: Cifrado): Promise<T> {
  return JSON.parse(new TextDecoder().decode(await descifrarBytes(clave, c))) as T
}
