/**
 * Marco de una ficha en el panel lateral cuando los datos ya están en la pantalla (PENDIENTE 88): título, cerrar,
 * cuerpo y, si los hay, botones. Si hay que pedir los datos, usa `FichaLateral`.
 */
import type { ReactNode } from 'react'
import { Button } from '../ui'
import { Drawer } from '../ui/Drawer'
import { useAppT } from '../../i18n/AppLangContext'

interface Props {
  titulo: string
  onClose: () => void
  children: ReactNode
  acciones?: ReactNode
  avisarSinGuardar?: boolean
}

export default function MarcoDeFicha({ titulo, onClose, children, acciones, avisarSinGuardar = false }: Props) {
  const t = useAppT()
  return (
    <Drawer open onClose={onClose} ariaLabel={titulo} size="lg" avisarSinGuardar={avisarSinGuardar}>
      <div className="ds-ficha">
        <header className="ds-row-between ds-ficha__cabecera">
          <h2 className="ds-ficha__titulo">{titulo}</h2>
          <Button size="sm" variant="ghost" onClick={onClose} data-cierra-dialogo="">{t('common.close')}</Button>
        </header>
        <div className="ds-ficha__cuerpo ds-stack-lg">
          {children}
          {acciones && <div className="u-wrap-8">{acciones}</div>}
        </div>
      </div>
    </Drawer>
  )
}
