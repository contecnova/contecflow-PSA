/**
 * Llama a `fn` como mucho una vez cada `ms` (16-12-2026): la primera llamada va al momento y las que lleguen dentro
 * del plazo se juntan en una sola al terminar. Para lo que llega a ráfagas (avisos en vivo).
 */
export function agrupar(fn: () => void, ms: number): { (): void; cancelar: () => void } {
  let espera: ReturnType<typeof setTimeout> | null = null
  let pendiente = false
  const llamar = () => {
    if (espera) { pendiente = true; return }
    fn()
    espera = setTimeout(() => {
      espera = null
      if (pendiente) { pendiente = false; llamar() }
    }, ms)
  }
  llamar.cancelar = () => {
    if (espera) clearTimeout(espera)
    espera = null
    pendiente = false
  }
  return llamar
}
