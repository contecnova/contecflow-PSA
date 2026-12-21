import { useCallback, useEffect, useRef } from 'react'
import { collabApi } from '../services/collaborationApi'
import { CHAT_DRAFT_SAVE_MS } from '../constants/timings'
import { useToast } from '../context/ToastContext'
import { useAppT } from '../i18n/AppLangContext'
import { extractErr } from '../utils/helpers'

/**
 * Borrador de una conversación del chat (PENDIENTE 90, `PUT/GET /collaboration/conversations/{id}/draft`).
 *
 * - Al abrir la conversación se recupera lo que quedó escrito (una lectura por conversación abierta).
 * - Mientras se escribe se guarda tras `CHAT_DRAFT_SAVE_MS` sin teclear: una llamada por pausa, no por tecla,
 *   y ninguna si el texto no cambió desde lo último guardado.
 * - Al cambiar de conversación (o cerrar) se guarda al momento lo que estuviera pendiente.
 * - Enviar lo borra el servidor en la misma transacción del mensaje: `descartar()` solo olvida lo pendiente
 *   para no hacer otra llamada. Vaciar el cuadro guarda «vacío», que en el servidor borra la fila.
 * - `activo = false` (p. ej. editando un mensaje ya enviado): no se guarda; al volver, lo que haya en el cuadro
 *   pasa a ser la referencia sin llamar.
 */
export function useBorradorDelChat(
  convId: string | null | undefined,
  texto: string,
  setTexto: (valor: string) => void,
  activo = true,
): { descartar: () => void } {
  const t = useAppT()
  const toast = useToast()
  const guardado = useRef<{ conv: string | null; texto: string }>({ conv: null, texto: '' })
  const pendiente = useRef<ReturnType<typeof setTimeout> | null>(null)
  const textoActual = useRef(texto)
  textoActual.current = texto
  const estabaActivo = useRef(activo)

  const guardar = useCallback((conv: string, valor: string) => {
    guardado.current = { conv, texto: valor }
    collabApi.saveDraft(conv, valor).catch((e: unknown) => toast.error(extractErr(e, t('chat.borrador_no_guardado'))))
  }, [t, toast])

  // Recupera el borrador al abrir la conversación; al dejarla, guarda lo pendiente.
  useEffect(() => {
    if (!convId) return
    let vigente = true
    // Lo escrito en otra conversación no se arrastra a esta (ya se guardó arriba, en la limpieza).
    if (textoActual.current) setTexto('')
    collabApi.getDraft(convId)
      .then(b => {
        if (!vigente) return
        const cuerpo = b.body || ''
        guardado.current = { conv: convId, texto: cuerpo }
        // Si ya se empezó a escribir mientras llegaba, manda lo escrito (se guardará en la próxima pausa).
        if (!textoActual.current) setTexto(cuerpo)
      })
      .catch(() => { if (vigente) guardado.current = { conv: convId, texto: textoActual.current } })
    return () => {
      vigente = false
      if (pendiente.current) {
        clearTimeout(pendiente.current)
        pendiente.current = null
        if (guardado.current.conv === convId && textoActual.current !== guardado.current.texto) guardar(convId, textoActual.current)
      }
    }
    // `setTexto` es el setter de un estado (estable); `guardar` solo cambia con el idioma.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `setTexto` es estable y `guardar` solo cambia con el idioma
  }, [convId])

  // Guarda con espera mientras se escribe.
  useEffect(() => {
    const volvio = activo && !estabaActivo.current
    estabaActivo.current = activo
    if (!convId || guardado.current.conv !== convId) return
    if (!activo) { if (pendiente.current) { clearTimeout(pendiente.current); pendiente.current = null } return }
    if (volvio) { guardado.current = { conv: convId, texto }; return }
    if (texto === guardado.current.texto) return
    if (pendiente.current) clearTimeout(pendiente.current)
    pendiente.current = setTimeout(() => { pendiente.current = null; guardar(convId, texto) }, CHAT_DRAFT_SAVE_MS)
  }, [texto, convId, activo, guardar])

  const descartar = useCallback(() => {
    if (pendiente.current) { clearTimeout(pendiente.current); pendiente.current = null }
    if (guardado.current.conv) guardado.current = { conv: guardado.current.conv, texto: '' }
  }, [])

  return { descartar }
}
