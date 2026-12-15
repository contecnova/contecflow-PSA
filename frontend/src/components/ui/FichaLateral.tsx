/**
 * Ficha de solo lectura en el panel lateral (15-12-2026): la de una aprobación, la de un proceso… se ven igual.
 *
 *   <FichaLateral titulo={t('…')} cerrar={t('common.close')} onClose={cerrar} consulta={q} tituloDeError={t('…')}>
 *     {datos => <><h3 className="ds-ficha__resumen">…</h3>
 *       <SeccionDeFicha titulo={t('…')}><DatosDeFicha datos={[{ clave: 'a', etiqueta: …, valor: … }]} /></SeccionDeFicha></>}
 *   </FichaLateral>
 *
 * Pinta la cabecera con su botón de cerrar, la carga y el error con reintento; el contenido llega con los datos ya leídos.
 */
import { useId } from 'react'
import type { ReactNode } from 'react'
import type { UseQueryResult } from '@tanstack/react-query'
import { Button, EstadoDeError, Spinner } from './index'
import { Drawer } from './Drawer'
import './FichaLateral.css'

export interface FichaLateralProps<T> {
  open?: boolean
  onClose: () => void
  titulo: string
  cerrar: string
  tituloDeError: string
  consulta: Pick<UseQueryResult<T>, 'data' | 'error' | 'isError' | 'isLoading' | 'refetch'>
  children: (datos: T) => ReactNode
}

export function FichaLateral<T>({ open = true, onClose, titulo, cerrar, tituloDeError, consulta, children }: FichaLateralProps<T>) {
  return (
    <Drawer open={open} onClose={onClose} ariaLabel={titulo} size="lg" avisarSinGuardar={false}>
      <div className="ds-ficha">
        <header className="ds-row-between ds-ficha__cabecera">
          <h2 className="ds-ficha__titulo">{titulo}</h2>
          <Button size="sm" variant="ghost" onClick={onClose} data-cierra-dialogo="">{cerrar}</Button>
        </header>
        {consulta.isLoading && <Spinner label={titulo} />}
        {consulta.isError && <EstadoDeError error={consulta.error} titulo={tituloDeError} onReintentar={() => { void consulta.refetch() }} />}
        {consulta.data !== undefined && <div className="ds-ficha__cuerpo ds-stack-lg">{children(consulta.data)}</div>}
      </div>
    </Drawer>
  )
}

export function SeccionDeFicha({ titulo, children }: { titulo: ReactNode; children: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id}>
      <h4 id={id} className="ds-ficha__seccion">{titulo}</h4>
      {children}
    </section>
  )
}

export interface DatoDeFicha { clave: string; etiqueta: ReactNode; valor: ReactNode }

export function DatosDeFicha({ datos }: { datos: DatoDeFicha[] }) {
  return (
    <dl className="ds-ficha__datos">
      {datos.map(d => <div key={d.clave} className="ds-ficha__dato"><dt>{d.etiqueta}</dt><dd>{d.valor}</dd></div>)}
    </dl>
  )
}
