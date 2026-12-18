/**
 * Elegir ficheros, igual en todas las pantallas (PENDIENTE 84). El campo nativo del navegador va oculto: escribe
 * «Choose file / No file chosen» en el idioma del navegador y no en el de la aplicación.
 *
 * - `BotonFichero`: un botón que entrega lo elegido al momento (importar, subir).
 * - `SelectorDeFichero`: se elige uno y se ve su nombre hasta que se envía el formulario.
 * - `SelectorDeFicheros`: lo mismo con varios, y cada uno se puede quitar.
 */
import { useRef, type ReactNode } from 'react'
import { Paperclip, X } from 'lucide-react'
import { Button } from './index'
import IconButton from './IconButton'
import { useAppT } from '../../i18n/AppLangContext'
import { fmtBytes } from '../../utils/helpers'
import './Ficheros.css'

interface PropsDeBoton {
  children: ReactNode
  onFichero?: (f: File) => void
  onFicheros?: (f: File[]) => void
  multiple?: boolean
  /** Tipos que ofrece el diálogo del sistema (el servidor valida igual). */
  accept?: string
  loading?: boolean
  icon?: ReactNode
  variant?: 'primary' | 'secondary' | 'ghost'
  size?: 'xs' | 'sm' | 'md'
  disabled?: boolean
}

/** Botón que abre el selector de ficheros y entrega el elegido. */
export function BotonFichero({ children, onFichero, onFicheros, multiple, accept, loading, icon, variant = 'secondary', size = 'sm', disabled }: PropsDeBoton) {
  const ref = useRef<HTMLInputElement>(null)
  return (
    <>
      <input ref={ref} type="file" hidden accept={accept} multiple={multiple} disabled={disabled} aria-hidden="true" tabIndex={-1}
        onChange={e => {
          const lista = Array.from(e.target.files ?? [])
          if (lista.length) { onFicheros?.(lista); onFichero?.(lista[0]) }
          e.target.value = ''
        }} />
      <Button size={size} variant={variant} icon={icon} loading={loading} disabled={disabled} onClick={() => ref.current?.click()}>{children}</Button>
    </>
  )
}

/** Botón «Elegir fichero» con el nombre elegido al lado (input nativo oculto, con nombre accesible). */
export function SelectorDeFichero({ fichero, onFichero, etiqueta, disabled, accept }: {
  fichero: File | null
  onFichero: (f: File | null) => void
  etiqueta: string
  disabled?: boolean
  accept?: string
}) {
  const t = useAppT()
  const ref = useRef<HTMLInputElement | null>(null)
  return (
    <div className="ui-fichero">
      <input ref={ref} type="file" className="u-sr-only" aria-label={etiqueta} disabled={disabled} accept={accept}
        onChange={e => { onFichero(e.target.files?.[0] ?? null); e.target.value = '' }} />
      <Button variant="secondary" icon={<Paperclip />} onClick={() => ref.current?.click()} disabled={disabled}>
        {fichero ? t('documentos.cambiar_fichero') : etiqueta}
      </Button>
      {fichero && <span className="ui-fichero__nombre">{fichero.name} · {fmtBytes(fichero.size)}</span>}
    </div>
  )
}

/** Varios ficheros: cada elección se añade a la lista y cada uno se puede quitar antes de enviar. */
export function SelectorDeFicheros({ ficheros, onFicheros, etiqueta, disabled, accept }: {
  ficheros: File[]
  onFicheros: (f: File[]) => void
  etiqueta: string
  disabled?: boolean
  accept?: string
}) {
  const t = useAppT()
  return (
    <div className="ui-fichero">
      <BotonFichero multiple size="md" icon={<Paperclip />} accept={accept} disabled={disabled}
        onFicheros={nuevos => onFicheros([...ficheros, ...nuevos])}>{etiqueta}</BotonFichero>
      {ficheros.map((f, i) => (
        <span key={`${f.name}-${i}`} className="ui-fichero__nombre">
          {f.name} · {fmtBytes(f.size)}
          <IconButton ariaLabel={t('settings_sections.eliminar_x', { nombre: f.name })} disabled={disabled}
            onClick={() => onFicheros(ficheros.filter((_, j) => j !== i))}><X size={14} aria-hidden="true" /></IconButton>
        </span>
      ))}
    </div>
  )
}
