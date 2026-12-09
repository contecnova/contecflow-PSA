/**
 * Sincronización de lo hecho sin conexión (F4, docs/AUDITORIAS.md §13.4).
 *
 * Sube la cola de `almacenSinConexion` por las RUTAS DE SIEMPRE de F2 (empezar, evidencias, respuestas en lotes
 * con clave de idempotencia, firma, enviar), en el orden en que se hizo, con el bloque `sin_conexion`
 * ({dispositivo, lote, capturado_desde, capturado_hasta}) para el registro. El servidor vuelve a evaluar siempre.
 * Todo es idempotente: si la red se corta a mitad, repetir no duplica (respuestas por clave, evidencias y firmas por
 * huella, empezar y enviar por estado).
 *
 * Por cada operación:
 * - bien → fuera de la cola (y su fichero); las evidencias guardan su id del servidor para las respuestas;
 * - sin red (sin respuesta, 502–504 o el 503 del service worker) → se para todo y se reintenta al volver la red;
 * - CONFLICTO (otro auditor tiene el bloqueo `aud_bloqueada`, la auditoría cambió de estado
 *   `aud_estado_no_permite`, ya no es suya `aud_no_eres_el_auditor` o ya no existe) → todo lo de esa auditoría
 *   queda en `conflicto` y se DEPOSITA como copia en el servidor (`/sin-conexion/copias` + sus ficheros) para
 *   resolverla a mano; cuando el depósito llega entero, se quita del dispositivo. No se pierde nada;
 * - otro error (p. ej. 422 `aud_incompleta`) → esa operación queda en `error` con su código, visible; lo que va
 *   detrás en esa auditoría espera (el orden importa) hasta reintentar, guardarlo como copia o descartarlo.
 */
import type { AlmacenDeAuditorias, Operacion, TrabajoLocal } from './almacenSinConexion'
import { almacenDeSesion } from './almacenSinConexion'

/** Lo que la sincronización necesita del servidor (en la app, `clienteDeSincronizacion` de abajo; en los tests, uno falso). */
export interface ClienteDeSincronizacion {
  empezar(id: string, d: Record<string, unknown>): Promise<unknown>
  subirEvidencia(id: string, fichero: File, d: Record<string, unknown>): Promise<{ id: string }>
  responder(id: string, respuestas: Record<string, unknown>[], sinConexion: Record<string, unknown>): Promise<unknown>
  firmar(id: string, png: Blob, sinConexion: Record<string, unknown>): Promise<unknown>
  enviar(id: string, d: Record<string, unknown>): Promise<unknown>
  depositar(id: string, d: Record<string, unknown>): Promise<{ id: string }>
  subirFicheroDeCopia(copiaId: string, localId: string, fichero: File): Promise<unknown>
}

export interface ResultadoDeSincronizacion { enviadas: number; conflictos: number; errores: number; depositadas: number; sin_red: boolean }

interface ErrorHttp { response?: { status?: number; data?: { code?: string; error?: string } }; code?: string }

/** Sin red: sin respuesta, error de red de axios, pasarela caída o el 503 «Sin conexion» del service worker. */
export function esSinRed(e: unknown): boolean {
  const r = (e as ErrorHttp)?.response
  if (!r || (e as ErrorHttp)?.code === 'ERR_NETWORK') return true
  const s = r.status ?? 0
  return s === 0 || s === 502 || s === 503 || s === 504
}

export const CODIGOS_DE_CONFLICTO = ['aud_bloqueada', 'aud_estado_no_permite', 'aud_no_eres_el_auditor', 'no_encontrado'] as const

/** Código del conflicto o `null` si el error no lo es. */
export function codigoDeConflicto(e: unknown): string | null {
  const r = (e as ErrorHttp)?.response
  const codigo = r?.data?.code ?? ''
  if (r?.status === 404) return 'no_encontrado'
  if ((r?.status === 409 || r?.status === 403) && (CODIGOS_DE_CONFLICTO as readonly string[]).includes(codigo)) return codigo
  return null
}

function codigoDeError(e: unknown): string {
  const r = (e as ErrorHttp)?.response
  return r?.data?.code || `http_${r?.status ?? 0}`
}

const esLocal = (v: unknown): v is string => typeof v === 'string' && v.startsWith('local:')

/** Cambia los ids locales de evidencias (`local:…`) por los del servidor en el valor de una respuesta. */
export function conIdsDelServidor(valor: unknown, mapa: Record<string, string>): unknown {
  if (Array.isArray(valor)) return valor.map(v => (esLocal(v) && mapa[v] ? mapa[v] : v))
  return esLocal(valor) && mapa[valor] ? mapa[valor] : valor
}

async function bloqueSinConexion(op: Operacion, dispositivo: string): Promise<Record<string, unknown>> {
  const capturado = (op.datos.capturado_en as string | undefined) ?? op.creada_en
  const desde = (op.datos.capturado_desde as string | undefined) ?? capturado
  return { dispositivo, lote: `${op.auditoria_id.slice(0, 8)}:${op.id}`, capturado_desde: desde, capturado_hasta: capturado }
}

async function ejecutar(op: Operacion, cliente: ClienteDeSincronizacion, dispositivo: string,
  al: AlmacenDeAuditorias): Promise<void> {
  const sinConexion = await bloqueSinConexion(op, dispositivo)
  const d = op.datos
  switch (op.clase) {
    case 'empezar':
      await cliente.empezar(op.auditoria_id, { idioma: d.idioma, ubicacion: d.ubicacion ?? undefined,
        ambito_qr: d.ambito_qr ?? undefined, sin_conexion: sinConexion })
      return
    case 'evidencia': {
      const f = op.local_id ? await al.leerFichero(op.local_id) : null
      if (!f) return                                   // ya no está (se quitó): nada que subir
      const r = await cliente.subirEvidencia(op.auditoria_id, new File([f.blob], f.nombre, { type: f.blob.type }), {
        tipo: d.tipo, pregunta: d.pregunta ?? undefined, tomada_en: d.tomada_en, anotada: !!d.anotada,
        ubicacion: d.ubicacion ?? undefined, sin_conexion: sinConexion,
      })
      const t = await al.leerTrabajo(op.auditoria_id)
      if (t && op.local_id) {
        t.mapa[op.local_id] = r.id
        t.evidencias = t.evidencias.map(e => (e.id === op.local_id ? { ...e, id: r.id, local: false } : e))
        // El valor de las preguntas de foto/adjunto/firma pasa a llevar el id del servidor.
        for (const [k, resp] of Object.entries(t.respuestas)) {
          if (resp?.valor !== undefined) t.respuestas[k] = { ...resp, valor: conIdsDelServidor(resp.valor, t.mapa) }
        }
        await al.guardarTrabajo(op.auditoria_id, t)
      }
      return
    }
    case 'respuestas': {
      const t = await al.leerTrabajo(op.auditoria_id)
      const mapa = t?.mapa ?? {}
      const items = ((d.items as Record<string, unknown>[] | undefined) ?? []).map(x => ({ ...x, valor: conIdsDelServidor(x.valor, mapa) }))
      await cliente.responder(op.auditoria_id, items, sinConexion)
      return
    }
    case 'firma': {
      const f = op.local_id ? await al.leerFichero(op.local_id) : null
      if (!f) return
      await cliente.firmar(op.auditoria_id, f.blob, sinConexion)
      return
    }
    case 'enviar':
      await cliente.enviar(op.auditoria_id, { ubicacion: d.ubicacion ?? undefined, ambito_qr: d.ambito_qr ?? undefined,
        sin_conexion: sinConexion })
  }
}

/** Arma la copia de todo lo de una auditoría (para depositarla en el servidor). */
export function copiaDeOperaciones(ops: Operacion[]): { respuestas: Record<string, unknown>[]; evidencias: Record<string, unknown>[] } {
  const respuestas = new Map<string, Record<string, unknown>>()
  const evidencias: Record<string, unknown>[] = []
  for (const op of ops) {
    if (op.clase === 'respuestas') {
      for (const x of (op.datos.items as Record<string, unknown>[] | undefined) ?? []) respuestas.set(String(x.pregunta), x)
    } else if ((op.clase === 'evidencia' || op.clase === 'firma') && op.local_id) {
      evidencias.push({ local_id: op.local_id, tipo: op.clase === 'firma' ? 'firma' : op.datos.tipo,
        pregunta: op.datos.pregunta ?? null, rol: op.clase === 'firma' ? 'auditor' : null,
        tomada_en: op.datos.tomada_en ?? op.creada_en, anotada: !!op.datos.anotada, ubicacion: op.datos.ubicacion ?? null })
    }
  }
  return {
    respuestas: [...respuestas.values()].map(x => ({ pregunta: x.pregunta, valor: x.valor, na: x.na, comentario: x.comentario,
      respondida_en: x.respondida_en })),
    evidencias,
  }
}

/** Guarda en el servidor lo de una auditoría que no se pudo aplicar. Si llega entero, lo quita del dispositivo. */
export async function depositarCopia(auditoriaId: string, motivo: string, cliente: ClienteDeSincronizacion,
  al: AlmacenDeAuditorias = almacenDeSesion): Promise<boolean> {
  const ops = await al.operaciones(auditoriaId)
  if (ops.length === 0) return true
  const dispositivo = await al.descripcionDelDispositivo()
  const { respuestas, evidencias } = copiaDeOperaciones(ops)
  const fechas = ops.map(o => (o.datos.capturado_en as string | undefined) ?? o.creada_en).sort()
  const copia = await cliente.depositar(auditoriaId, {
    clave: `${auditoriaId.slice(0, 8)}:${dispositivo.split(' ')[0]}:${ops[0].id}`, motivo, respuestas, evidencias,
    sin_conexion: { dispositivo, capturado_desde: fechas[0], capturado_hasta: fechas[fechas.length - 1] },
  })
  for (const ev of evidencias) {
    const f = await al.leerFichero(String(ev.local_id))
    if (f) await cliente.subirFicheroDeCopia(copia.id, String(ev.local_id), new File([f.blob], f.nombre, { type: f.blob.type }))
  }
  await al.quitarDescarga(auditoriaId)
  return true
}

const enCurso = new Map<AlmacenDeAuditorias, Promise<ResultadoDeSincronizacion>>()

/**
 * Sube lo pendiente de una copia local: por defecto la de ESTA persona y empresa (la fija la sesión); PENDIENTE 37,
 * también la de una persona de fuera con el cliente de su canal (`clienteDeCanal`). Una sola vez a la vez por copia.
 */
export function sincronizarAuditorias(cliente: ClienteDeSincronizacion,
  al: AlmacenDeAuditorias = almacenDeSesion): Promise<ResultadoDeSincronizacion> {
  const previa = enCurso.get(al)
  if (previa) return previa
  const promesa = (async () => {
    const res: ResultadoDeSincronizacion = { enviadas: 0, conflictos: 0, errores: 0, depositadas: 0, sin_red: false }
    const dispositivo = await al.descripcionDelDispositivo()
    const todas = await al.operaciones()
    const porAuditoria = new Map<string, Operacion[]>()
    for (const op of todas) porAuditoria.set(op.auditoria_id, [...(porAuditoria.get(op.auditoria_id) ?? []), op])
    for (const [auditoriaId, ops] of porAuditoria) {
      // Una auditoría ya en conflicto: se reintenta el depósito (idempotente por clave).
      const conflicto = ops.find(o => o.situacion === 'conflicto')
      if (conflicto) {
        try {
          await depositarCopia(auditoriaId, conflicto.error || 'error', cliente, al)
          res.depositadas += 1
        } catch (e) {
          if (esSinRed(e)) { res.sin_red = true; return res }
          res.conflictos += 1
        }
        continue
      }
      for (const op of ops) {
        if (op.situacion !== 'pendiente') break        // un error para lo que va detrás (el orden importa)
        try {
          await ejecutar(op, cliente, dispositivo, al)
          await al.quitarOperacion(op.id)
          res.enviadas += 1
        } catch (e) {
          if (esSinRed(e)) { res.sin_red = true; return res }
          const codigo = codigoDeConflicto(e)
          if (codigo) {
            for (const o of ops) await al.marcar(o.id, 'conflicto', codigo)
            res.conflictos += 1
            try {
              await depositarCopia(auditoriaId, codigo, cliente, al)
              res.depositadas += 1
              res.conflictos -= 1
            } catch (e2) {
              if (esSinRed(e2)) { res.sin_red = true; return res }
            }
          } else {
            await al.marcar(op.id, 'error', codigoDeError(e))
            res.errores += 1
          }
          break
        }
      }
      // Enviada y sin nada pendiente: ya no hace falta la copia local (minimización).
      const quedan = await al.operaciones(auditoriaId)
      const t: TrabajoLocal | null = await al.leerTrabajo(auditoriaId)
      if (quedan.length === 0 && t?.estado === 'enviada') await al.quitarDescarga(auditoriaId)
    }
    return res
  })().finally(() => { enCurso.delete(al) })
  enCurso.set(al, promesa)
  return promesa
}
