import type { ReactNode } from 'react'
import { useTextoUi } from './useTextoUi'

/**
 * Lo técnico de un formulario (valores internos que se generan solos), plegado.
 * `abierto` lo despliega cuando hay algo que resolver dentro (un error o un valor que no se ha podido generar).
 */
export default function Avanzado({ abierto = false, children }: { abierto?: boolean; children: ReactNode }) {
  const t = useTextoUi()
  return (
    <details className="ds-card ds-card--compacto" open={abierto || undefined}>
      <summary>{t('uikit.avanzado')}</summary>
      {children}
    </details>
  )
}
