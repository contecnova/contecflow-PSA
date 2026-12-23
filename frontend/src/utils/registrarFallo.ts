/**
 * PENDIENTE 153 (22-12-2026): lo accesorio que falla (marcar leído, contar la cola sin conexión, cerrar un sonido…) no
 * rompe la pantalla ni saca un aviso rojo, pero tampoco se traga el error en silencio como hacían los 18
 * `.catch(() => {})`: queda en la consola con su contexto. Lo que la persona tiene que saber (una subida que no se ha
 * hecho) no va por aquí, va por un aviso (`useToast`).
 *
 * `unaVez`: para lo que se repite en un sondeo (cada 3 s): se registra el primer fallo de ese contexto y no los demás.
 */
const yaRegistrados = new Set<string>()

export function registrarFallo(contexto: string, { unaVez = false }: { unaVez?: boolean } = {}): (e: unknown) => void {
  return (e: unknown) => {
    if (unaVez) {
      if (yaRegistrados.has(contexto)) return
      yaRegistrados.add(contexto)
    }
    console.warn(`[${contexto}]`, e)
  }
}

/** Igual, devolviendo `null` para seguir la cadena (consultas cuyo fallo se pinta como «sin dato»). */
export function registrarYNulo(contexto: string, opciones: { unaVez?: boolean } = {}): (e: unknown) => null {
  const registrar = registrarFallo(contexto, opciones)
  return (e: unknown) => { registrar(e); return null }
}
