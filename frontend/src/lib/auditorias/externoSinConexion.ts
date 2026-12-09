/**
 * Sin conexión para quien ejecuta DESDE FUERA (PENDIENTE 37; docs/AUDITORIAS.md §17.3): el auditor externo por enlace
 * y las personas del proveedor o del cliente en sus portales. Misma copia local cifrada y misma sincronización que
 * dentro (`almacenSinConexion.ts`, `sincronizar.ts`), en una base propia por persona de fuera y empresa
 * (`almacenDeFuera`, nombrada con la huella que da el servidor), y el cliente de su CANAL (rutas del enlace o del
 * portal, que aceptan el bloque `sin_conexion` y guardan como copia lo que no se pudo aplicar).
 *
 * No se descarga nada aparte: la ficha que ya se ve es el paquete. Lo que se hace sin red se guarda cifrado y sube al
 * volver la red, con la página abierta o al volver a abrirla CON red (la decisión del usuario de no recuperar sesiones
 * sin red vale también fuera: sin red no se abre).
 */
import type { CanalExterno, FichaExterna } from '../../services/api/auditoriasExternos'
import type { PaqueteAud } from '../../services/api/auditoriasSinConexion'
import type { ResumenAud } from '../../services/api/auditorias'
import type { ClienteDeSincronizacion } from './sincronizar'

const DIAS_POR_DEFECTO = 7

/** El cliente de la sincronización sobre las rutas del canal de fuera. */
export function clienteDeCanal(canal: CanalExterno): ClienteDeSincronizacion {
  // La ruta del fichero de una copia lleva la auditoría (alcance del canal): se recuerda al depositarla.
  const auditoriaDeCopia = new Map<string, string>()
  return {
    empezar: (id, d) => canal.empezar(id, d),
    subirEvidencia: async (id, fichero, d) => {
      const r = await canal.subirEvidencia(id, fichero, {
        tipo: String(d.tipo ?? 'foto'), pregunta: d.pregunta ? String(d.pregunta) : undefined,
        tomada_en: d.tomada_en ? String(d.tomada_en) : undefined, anotada: !!d.anotada,
        sin_conexion: d.sin_conexion as Record<string, unknown> | undefined,
      })
      return { id: String((r as { id?: string }).id ?? '') }
    },
    responder: (id, respuestas, sinConexion) => canal.responder(id, respuestas, sinConexion),
    firmar: (id, png, sinConexion) => canal.firmar(id, png, sinConexion),
    enviar: (id, d) => canal.enviar(id, d),
    depositar: async (id, d) => {
      const c = await canal.depositar(id, d)
      auditoriaDeCopia.set(c.id, id)
      return c
    },
    subirFicheroDeCopia: (copiaId, localId, fichero) =>
      canal.subirFicheroDeCopia(auditoriaDeCopia.get(copiaId) ?? '', copiaId, localId, fichero),
  }
}

/** La ficha de fuera como paquete de la copia local (dueño: la huella `almacen`; sin empresa). */
export function paqueteDeFuera(ficha: FichaExterna, ahora: Date = new Date()): PaqueteAud {
  const dias = ficha.politica.dias_copia_local || DIAS_POR_DEFECTO
  const imagenes = [...new Set((ficha.definicion?.secciones ?? []).flatMap(s => s.preguntas)
    .map(p => p.imagen_document_id).filter((x): x is string => typeof x === 'string' && !!x))]
  return {
    version_paquete: 1,
    organization_id: null as unknown as string,
    user_id: ficha.almacen ?? '',
    descargado_en: ahora.toISOString(),
    caduca_en: new Date(ahora.getTime() + dias * 86_400_000).toISOString(),
    sello: '',
    auditoria: {
      id: ficha.id, codigo: ficha.codigo, titulo: ficha.titulo, estado: ficha.estado, tipo_nombres: ficha.tipo_nombres,
      fecha_prevista: ficha.fecha_prevista, ventana_hasta: ficha.ventana_hasta, idioma: ficha.idioma,
      bloqueada_por: null, iniciada_en: null,
    } as unknown as ResumenAud & { idioma: string; bloqueada_por: string | null; iniciada_en: string | null },
    version: null, plantilla: null, tipo_def: null,
    definicion: ficha.definicion, opciones: ficha.opciones ?? {},
    ambito: ficha.ambito ? { id: '', codigo: ficha.ambito.codigo, nombre: ficha.ambito.nombre, nivel: '', ruta: ficha.ambito.ruta,
      qr_huella: ficha.ambito.qr_huella } : null,
    respuestas: ficha.respuestas, evidencias: ficha.evidencias, firma_auditor: ficha.firma_auditor, imagenes,
    ubicacion_permitida: ficha.ubicacion_permitida,
    politica: {
      dias_copia_local: dias, dias_descarga: 0, borrar_local_al_salir: ficha.politica.borrar_local_al_salir ?? true,
      fotos_max: ficha.politica.fotos_max, foto_max_kb: ficha.politica.foto_max_kb, firma_exigida: ficha.politica.firma_exigida,
      ubicacion_permitida: ficha.ubicacion_permitida, video_max_kb: ficha.politica.video_max_kb ?? 0,
    },
  }
}
