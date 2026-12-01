/**
 * Copia local CIFRADA de las auditorías para trabajar sin conexión (F4, D7; docs/AUDITORIAS.md §13).
 *
 * Misma pauta que «Mi cuaderno» (`components/cuaderno/colaOffline.ts`): una base IndexedDB (Dexie) POR PERSONA Y
 * EMPRESA (`contecflow_auditorias_<empresa>_<usuario>`), que fija la sesión con `establecerAmbitoAuditorias`;
 * fuera de sesión no hay base y nada de otra empresa entra en ella (el paquete trae su empresa y su persona y se
 * rechaza si no son las de la sesión). Todo el contenido va cifrado con AES-GCM (`cifrado.ts`); en claro solo
 * quedan ids, fechas de caducidad y el tipo y la situación de cada operación (lo que hace falta para indexar).
 *
 * Tablas:
 * - `meta`: la clave (no extraíble), el id del dispositivo y la política de la empresa (caducidad, borrar al salir).
 * - `paquetes`: lo descargado de cada auditoría (definición congelada, ámbito mínimo, respuestas…), con `caduca_en`.
 * - `trabajo`: el estado local de cada auditoría (respuestas, evidencias, firma, ids locales → del servidor).
 * - `cola`: lo hecho que falta subir, EN ORDEN (empezar, evidencia, respuestas, firma, enviar), con su situación
 *   (`pendiente`, `conflicto` o `error`).
 * - `ficheros`: fotos, firmas y adjuntos capturados, y las imágenes del estándar (cifrados).
 *
 * Caducidad: cada paquete caduca a los `dias_copia_local` días de la empresa; `purgarCaducadas` lo borra todo de
 * esa auditoría (también lo pendiente: la seguridad manda; el aviso de caducidad sale antes en pantalla).
 * Al cerrar sesión o cambiar de empresa (`borrarAlSalir`): fuera siempre lo descargado; lo pendiente de subir se
 * borra también si la empresa lo pide (`borrar_local_al_salir`) salvo que no haya red en ese momento (entonces se
 * conserva cifrado hasta que vuelva a entrar la misma persona en la misma empresa o caduque): nunca se pierde
 * trabajo por salir sin red.
 */
import Dexie from 'dexie'
import type { Table } from 'dexie'
import type { Respuesta } from '../formularios/evaluar'
import type { PaqueteAud, PoliticaLocal } from '../../services/api/auditoriasSinConexion'
import {
  cifrarBytes, cifrarJson, descifrarBytes, descifrarJson, exportarClave, hayCifrado, importarClave, nuevaClave,
} from './cifrado'
import type { Cifrado } from './cifrado'

export type ClaseDeOperacion = 'empezar' | 'evidencia' | 'respuestas' | 'firma' | 'enviar'
export type Situacion = 'pendiente' | 'conflicto' | 'error'

/** Estado de trabajo de una auditoría en este dispositivo. */
export interface TrabajoLocal {
  /** planificada | asignada | en_curso | enviada (lo que la persona ha hecho aquí). */
  estado: string
  respuestas: Record<string, Respuesta>
  evidencias: { id: string; tipo: string; pregunta: string | null; local: boolean }[]
  firma_auditor: boolean
  /** id local de una evidencia → id en el servidor (tras subirla). */
  mapa: Record<string, string>
  actualizado_en: string
}

export interface Operacion {
  id: number
  auditoria_id: string
  clase: ClaseDeOperacion
  situacion: Situacion
  creada_en: string
  intentos: number
  error: string | null
  local_id: string | null
  datos: Record<string, unknown>
}

interface FilaCifrada { iv: Uint8Array<ArrayBuffer>; datos: ArrayBuffer }
interface FilaPaquete extends FilaCifrada { id: string; caduca_en: string; descargado_en: string }
interface FilaTrabajo extends FilaCifrada { id: string }
interface FilaCola extends FilaCifrada {
  id?: number; auditoria_id: string; clase: ClaseDeOperacion; situacion: Situacion; creada_en: string
  intentos: number; error: string | null; local_id: string | null
}
interface FilaFichero extends FilaCifrada { id: string; auditoria_id: string | null; tipo: string; nombre: string }
interface FilaMeta { id: string; valor: unknown }

class BaseDeAuditorias extends Dexie {
  meta!: Table<FilaMeta, string>
  paquetes!: Table<FilaPaquete, string>
  trabajo!: Table<FilaTrabajo, string>
  cola!: Table<FilaCola, number>
  ficheros!: Table<FilaFichero, string>
  constructor(nombre: string) {
    super(nombre)
    this.version(1).stores({
      meta: 'id', paquetes: 'id, caduca_en', trabajo: 'id', cola: '++id, auditoria_id, situacion', ficheros: 'id, auditoria_id',
    })
  }
}

let ambito: string | null = null
let duenoActual: { user: string; org: string | null } | null = null
let base: BaseDeAuditorias | null = null
let clave: CryptoKey | null = null

const limpio = (x: string) => x.replace(/[^\w-]/g, '')

/** Nombre de la base de una persona y empresa (lo usa también la limpieza al salir). */
export function nombreDeLaBase(userId: string, orgId: string | null | undefined): string {
  return `contecflow_auditorias_${limpio(orgId || 'sin-empresa')}_${limpio(userId)}`
}

/** Lo fija la sesión: `null` al salir (cierra la base de la persona anterior y olvida su clave en memoria). */
export function establecerAmbitoAuditorias(userId: string | null | undefined, orgId: string | null | undefined): void {
  const nuevo = userId ? nombreDeLaBase(userId, orgId) : null
  if (nuevo === ambito) return
  base?.close()
  base = null
  clave = null
  ambito = nuevo
  duenoActual = userId ? { user: userId, org: orgId ?? null } : null
}

/** ¿Se puede trabajar sin conexión aquí? (sesión, IndexedDB y Web Crypto). */
export function disponible(): boolean {
  return !!ambito && typeof indexedDB !== 'undefined' && hayCifrado()
}

function bd(): BaseDeAuditorias | null {
  if (!disponible()) return null
  if (!base) base = new BaseDeAuditorias(ambito as string)
  return base
}

const esCryptoKey = (v: unknown): v is CryptoKey => typeof CryptoKey !== 'undefined' && v instanceof CryptoKey

async function laClave(b: BaseDeAuditorias): Promise<CryptoKey> {
  if (clave) return clave
  const fila = await b.meta.get('clave')
  if (esCryptoKey(fila?.valor)) { clave = fila.valor; return clave }
  if (fila?.valor instanceof Uint8Array) { clave = await importarClave(fila.valor as Uint8Array<ArrayBuffer>); return clave }
  const nueva = await nuevaClave(false)
  try {
    await b.meta.put({ id: 'clave', valor: nueva })
    // Se comprueba que vuelve como CryptoKey: si no, se perdería todo lo cifrado al recargar.
    if (!esCryptoKey((await b.meta.get('clave'))?.valor)) throw new Error('clave_no_persistente')
    clave = nueva
  } catch {
    // Sin CryptoKey en IndexedDB (entornos antiguos): clave extraíble guardada como bytes (ver cifrado.ts).
    const bytes = await exportarClave(await nuevaClave(true))
    await b.meta.put({ id: 'clave', valor: bytes })
    clave = await importarClave(bytes)
  }
  return clave
}

async function sellar(b: BaseDeAuditorias, valor: unknown): Promise<Cifrado> {
  return cifrarJson(await laClave(b), valor)
}

async function abrir<T>(b: BaseDeAuditorias, fila: FilaCifrada): Promise<T> {
  return descifrarJson<T>(await laClave(b), fila)
}

const ahora = () => new Date().toISOString()

// ── Dispositivo y política ───────────────────────────────────────────────────

/** Id corto y aleatorio de este navegador (no identifica a nadie; sirve para el registro de la sincronización). */
export async function idDelDispositivo(): Promise<string> {
  const b = bd()
  if (!b) return 'sin-id'
  const fila = await b.meta.get('dispositivo')
  if (typeof fila?.valor === 'string') return fila.valor
  const id = Array.from(crypto.getRandomValues(new Uint8Array(6)), x => x.toString(16).padStart(2, '0')).join('')
  await b.meta.put({ id: 'dispositivo', valor: id })
  return id
}

/** Texto del dispositivo que va al servidor: id corto + sistema y navegador resumidos. */
export async function descripcionDelDispositivo(): Promise<string> {
  const ua = typeof navigator !== 'undefined' ? navigator.userAgent : ''
  const so = /Android/i.test(ua) ? 'Android' : /iPhone|iPad|iPod/i.test(ua) ? 'iOS' : /Windows/i.test(ua) ? 'Windows'
    : /Mac OS/i.test(ua) ? 'macOS' : /Linux/i.test(ua) ? 'Linux' : '?'
  const nav = /Edg\//.test(ua) ? 'Edge' : /Chrome\//.test(ua) ? 'Chrome' : /Firefox\//.test(ua) ? 'Firefox'
    : /Safari\//.test(ua) ? 'Safari' : '?'
  const pwa = typeof window !== 'undefined' && window.matchMedia?.('(display-mode: standalone)').matches ? ' · PWA' : ''
  return `${await idDelDispositivo()} · ${so} · ${nav}${pwa}`
}

async function guardarPolitica(b: BaseDeAuditorias, p: PoliticaLocal): Promise<void> {
  // En claro: solo booleanos y números de la empresa (hacen falta al salir, sin descifrar nada).
  await b.meta.put({ id: 'politica', valor: { borrar_local_al_salir: !!p.borrar_local_al_salir, dias_copia_local: p.dias_copia_local } })
}

// ── Paquetes y trabajo ───────────────────────────────────────────────────────

export class PaqueteAjeno extends Error {}

/** Guarda lo descargado. Rechaza un paquete de otra empresa o de otra persona (nada ajeno entra en la base). */
export async function guardarPaquete(p: PaqueteAud): Promise<void> {
  const b = bd()
  if (!b || !duenoActual) throw new PaqueteAjeno('sin_sesion')
  if (p.user_id !== duenoActual.user || (p.organization_id ?? null) !== duenoActual.org) throw new PaqueteAjeno('ajeno')
  const id = p.auditoria.id
  const sellado = await sellar(b, p)
  await b.paquetes.put({ id, caduca_en: p.caduca_en, descargado_en: p.descargado_en, ...sellado })
  await guardarPolitica(b, p.politica)
  // El trabajo local se crea con lo que ya había en el servidor; si ya existe, se conserva (lo hecho aquí manda).
  if (!(await b.trabajo.get(id))) {
    const t: TrabajoLocal = {
      estado: p.auditoria.estado,
      respuestas: Object.fromEntries(Object.entries(p.respuestas ?? {}).map(([k, x]) => {
        const r = (x ?? {}) as Respuesta
        return [k, { valor: r.valor, na: r.na, comentario: r.comentario ?? undefined }]
      })),
      evidencias: (p.evidencias ?? []).filter(e => e.tipo !== 'firma').map(e => ({ ...e, local: false })),
      firma_auditor: !!p.firma_auditor, mapa: {}, actualizado_en: ahora(),
    }
    await guardarTrabajo(id, t)
  }
}

/** El paquete de una auditoría, o `null` si no está o ha caducado (entonces se purga). */
export async function leerPaquete(id: string): Promise<PaqueteAud | null> {
  const b = bd()
  if (!b) return null
  const fila = await b.paquetes.get(id)
  if (!fila) return null
  if (fila.caduca_en && fila.caduca_en < ahora()) {
    await quitarDescarga(id)
    return null
  }
  try { return await abrir<PaqueteAud>(b, fila) } catch { return null }
}

export async function leerTrabajo(id: string): Promise<TrabajoLocal | null> {
  const b = bd()
  if (!b) return null
  const fila = await b.trabajo.get(id)
  if (!fila) return null
  try { return await abrir<TrabajoLocal>(b, fila) } catch { return null }
}

export async function guardarTrabajo(id: string, t: TrabajoLocal): Promise<void> {
  const b = bd()
  if (!b) return
  await b.trabajo.put({ id, ...(await sellar(b, { ...t, actualizado_en: ahora() })) })
}

export interface DescargaLocal {
  id: string; codigo: string; titulo: string | null; estado: string; caduca_en: string; descargado_en: string
  pendientes: number; conflictos: number; errores: number
}

/** Lo descargado en este dispositivo con lo que le queda por subir. */
export async function listarDescargas(): Promise<DescargaLocal[]> {
  const b = bd()
  if (!b) return []
  const salida: DescargaLocal[] = []
  const cola = await b.cola.toArray()
  for (const fila of await b.paquetes.toArray()) {
    let p: PaqueteAud | null = null
    try { p = await abrir<PaqueteAud>(b, fila) } catch { p = null }
    const tr = await leerTrabajo(fila.id)
    const suyas = cola.filter(o => o.auditoria_id === fila.id)
    salida.push({
      id: fila.id, codigo: p?.auditoria.codigo ?? '—',  // nunca el id a la vista (30-11-2026)
      titulo: p?.auditoria.titulo ?? null,
      estado: tr?.estado ?? p?.auditoria.estado ?? '', caduca_en: fila.caduca_en, descargado_en: fila.descargado_en,
      pendientes: suyas.filter(o => o.situacion === 'pendiente').length,
      conflictos: suyas.filter(o => o.situacion === 'conflicto').length,
      errores: suyas.filter(o => o.situacion === 'error').length,
    })
  }
  return salida.sort((x, y) => x.caduca_en.localeCompare(y.caduca_en))
}

// ── Cola ─────────────────────────────────────────────────────────────────────

/** Añade una operación al final de la cola (y su fichero, cifrado, si lo lleva). Devuelve su id. */
export async function encolar(auditoriaId: string, claseOp: ClaseDeOperacion, datos: Record<string, unknown>,
  fichero?: { local_id: string; blob: Blob; nombre: string }): Promise<number> {
  const b = bd()
  if (!b) throw new Error('sin_almacen')
  if (fichero) await guardarFichero(fichero.local_id, auditoriaId, fichero.blob, fichero.nombre)
  const fila: FilaCola = {
    auditoria_id: auditoriaId, clase: claseOp, situacion: 'pendiente', creada_en: ahora(), intentos: 0, error: null,
    local_id: fichero?.local_id ?? (typeof datos.local_id === 'string' ? datos.local_id : null), ...(await sellar(b, datos)),
  }
  return (await b.cola.add(fila)) as number
}

/** Las operaciones (descifradas) de una auditoría o de todas, en orden. */
export async function operaciones(auditoriaId?: string): Promise<Operacion[]> {
  const b = bd()
  if (!b) return []
  const filas = auditoriaId ? await b.cola.where('auditoria_id').equals(auditoriaId).sortBy('id') : await b.cola.orderBy('id').toArray()
  const salida: Operacion[] = []
  for (const f of filas) {
    let datos: Record<string, unknown> = {}
    try { datos = await abrir<Record<string, unknown>>(b, f) } catch { datos = {} }
    salida.push({ id: f.id as number, auditoria_id: f.auditoria_id, clase: f.clase, situacion: f.situacion, creada_en: f.creada_en,
      intentos: f.intentos, error: f.error, local_id: f.local_id, datos })
  }
  return salida
}

export async function marcar(id: number, situacion: Situacion, error: string | null = null): Promise<void> {
  const b = bd()
  if (!b) return
  const f = await b.cola.get(id)
  if (!f) return
  await b.cola.update(id, { situacion, error, intentos: f.intentos + (situacion === 'pendiente' ? 0 : 1) })
}

/** Vuelve a poner en `pendiente` lo que quedó en error o en conflicto de una auditoría (reintentar). */
export async function reintentar(auditoriaId: string): Promise<void> {
  const b = bd()
  if (!b) return
  await b.cola.where('auditoria_id').equals(auditoriaId).modify({ situacion: 'pendiente', error: null })
}

export async function quitarOperacion(id: number): Promise<void> {
  const b = bd()
  if (!b) return
  const f = await b.cola.get(id)
  await b.cola.delete(id)
  // El fichero de una evidencia ya subida no hace falta: fuera (minimización).
  if (f?.local_id && (f.clase === 'evidencia' || f.clase === 'firma')) await b.ficheros.delete(f.local_id)
}

export interface ResumenDeCola { pendientes: number; conflictos: number; errores: number }

export async function resumenDeCola(): Promise<ResumenDeCola> {
  const b = bd()
  if (!b) return { pendientes: 0, conflictos: 0, errores: 0 }
  try {
    const filas = await b.cola.toArray()
    return {
      pendientes: filas.filter(f => f.situacion === 'pendiente').length,
      conflictos: filas.filter(f => f.situacion === 'conflicto').length,
      errores: filas.filter(f => f.situacion === 'error').length,
    }
  } catch { return { pendientes: 0, conflictos: 0, errores: 0 } }
}

// ── Ficheros (evidencias e imágenes del estándar) ────────────────────────────

export async function guardarFichero(id: string, auditoriaId: string | null, blob: Blob, nombre: string): Promise<void> {
  const b = bd()
  if (!b) throw new Error('sin_almacen')
  const c = await cifrarBytes(await laClave(b), await blob.arrayBuffer())
  await b.ficheros.put({ id, auditoria_id: auditoriaId, tipo: blob.type || 'application/octet-stream', nombre, ...c })
}

export async function leerFichero(id: string): Promise<{ blob: Blob; nombre: string } | null> {
  const b = bd()
  if (!b) return null
  const f = await b.ficheros.get(id)
  if (!f) return null
  try {
    const bytes = await descifrarBytes(await laClave(b), f)
    return { blob: new Blob([bytes], { type: f.tipo }), nombre: f.nombre }
  } catch { return null }
}

export async function quitarFichero(id: string): Promise<void> {
  const b = bd()
  if (!b) return
  await b.ficheros.delete(id)
}

// ── Borrados (caducidad, quitar, salir) ──────────────────────────────────────

/** Fuera todo lo de una auditoría en este dispositivo (paquete, trabajo, cola y ficheros). */
export async function quitarDescarga(id: string): Promise<void> {
  const b = bd()
  if (!b) return
  await b.transaction('rw', [b.paquetes, b.trabajo, b.cola, b.ficheros], async () => {
    await b.paquetes.delete(id)
    await b.trabajo.delete(id)
    await b.cola.where('auditoria_id').equals(id).delete()
    await b.ficheros.where('auditoria_id').equals(id).delete()
  })
}

/** Borra lo caducado (plazo de la empresa). Devuelve cuántas auditorías se han borrado. */
export async function purgarCaducadas(): Promise<number> {
  const b = bd()
  if (!b) return 0
  const caducadas = await b.paquetes.where('caduca_en').below(ahora()).primaryKeys()
  for (const id of caducadas) await quitarDescarga(id as string)
  return caducadas.length
}

/** Aviso a las pantallas (contadores, indicador de red) de que algo cambió en la copia local. */
export const EVENTO_CAMBIO_SIN_CONEXION = 'aud:sin-conexion-cambio'

export function avisarCambio(): void {
  try { window.dispatchEvent(new CustomEvent(EVENTO_CAMBIO_SIN_CONEXION)) } catch { /* accesorio: sin window */ }
}

/**
 * Al cerrar sesión o cambiar de empresa (lo llaman `AuthContext` y `limpiezaDeSesion`). Nunca lanza.
 * Fuera siempre lo descargado (paquetes e imágenes del estándar); lo pendiente, según la política (ver arriba).
 * Suelta el ámbito al momento (nadie más escribe en esa base) y trabaja con su propia conexión a la base.
 */
export function borrarAlSalir(): Promise<void> {
  const nombre = ambito
  establecerAmbitoAuditorias(null, null)
  if (!nombre || typeof indexedDB === 'undefined') return Promise.resolve()
  return (async () => {
    const b = new BaseDeAuditorias(nombre)
    try {
      const politica = (await b.meta.get('politica'))?.valor as { borrar_local_al_salir?: boolean } | undefined
      const sinRed = typeof navigator !== 'undefined' && navigator.onLine === false
      const pendientes = await b.cola.count()
      if ((politica?.borrar_local_al_salir ?? true) && (!sinRed || pendientes === 0)) {
        // Borrado criptográfico: fuera la base entera, clave incluida.
        b.close()
        await Dexie.delete(nombre)
      } else {
        const conTrabajo = new Set((await b.cola.toArray()).map(o => o.auditoria_id))
        await b.paquetes.clear()
        await b.ficheros.filter(f => !f.auditoria_id || !conTrabajo.has(f.auditoria_id)).delete()
        await b.trabajo.filter(x => !conTrabajo.has(x.id)).delete()
        b.close()
      }
    } catch { b.close() /* accesorio: sin IndexedDB (modo privado) */ }
    avisarCambio()
  })()
}
