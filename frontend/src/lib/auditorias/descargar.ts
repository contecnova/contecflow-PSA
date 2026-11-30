/**
 * Descargar una auditoría para trabajar sin conexión (F4, docs/AUDITORIAS.md §13.2): el paquete (definición
 * congelada, ámbito mínimo, respuestas, límites), las imágenes del estándar que usa (cifradas) y la pantalla del
 * ejecutor móvil (su código se pide ahora para que el service worker lo guarde y abra sin red).
 */
import { audScApi } from '../../services/api/auditoriasSinConexion'
import type { PaqueteAud } from '../../services/api/auditoriasSinConexion'
import { avisarCambio, guardarFichero, guardarPaquete, leerFichero } from './almacenSinConexion'

/** Id local de una imagen del estándar de una auditoría. */
export const idDeImagen = (auditoriaId: string, documentId: string) => `img:${auditoriaId}:${documentId}`

export async function descargarParaLlevar(auditoriaId: string): Promise<PaqueteAud> {
  const p = await audScApi.paquete(auditoriaId)
  await guardarPaquete(p)
  for (const doc of p.imagenes ?? []) {
    try {
      if (await leerFichero(idDeImagen(auditoriaId, doc))) continue
      const blob = await audScApi.imagen(doc)
      await guardarFichero(idDeImagen(auditoriaId, doc), auditoriaId, blob, doc)
    } catch { /* accesorio: sin la imagen se trabaja igual (es una ayuda) */ }
  }
  // Que el navegador no borre la base por falta de espacio (iOS borra las de PWA poco usadas).
  try { await navigator.storage?.persist?.() } catch { /* accesorio */ }
  // El código de la pantalla del ejecutor móvil: al pedirlo, el service worker lo guarda (caché de estáticos).
  try { await import('../../pages/auditorias/EjecutorMovilPage') } catch { /* accesorio: se cargará con red */ }
  avisarCambio()
  return p
}
