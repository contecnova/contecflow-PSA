/**
 * Marca de clasificación de la información (PENDIENTE 54, docs/seguridad/clasificacion_de_la_informacion.md).
 *
 * La misma en proyectos, tickets y cualquier ficha: el nivel de la empresa con su nombre (o el de D6 traducido) y su
 * tono, y una segunda marca «Prototipo» si el nivel (o lo que lo contiene) es de prototipo (TISAX). Si la base
 * efectiva es más alta que la propia (p. ej. el proyecto del ticket), lo dice en el título.
 */
import StatusBadge, { type StatusBadgeKind } from './StatusBadge'
import { useTextoUi } from './useTextoUi'

export interface MarcaDeClasificacionDatos {
  clave: string; nombre: string | null; base: string; color: string; prototipo: boolean; efectiva: string; propia?: boolean
}

const TONOS: StatusBadgeKind[] = ['neutral', 'success', 'warning', 'danger', 'info', 'accent', 'purple', 'orange']

export default function MarcaDeClasificacion({ marca }: { marca: MarcaDeClasificacionDatos | null | undefined }) {
  const t = useTextoUi()
  if (!marca) return null
  const nombre = marca.nombre || t(`documentos.clasif_${marca.base}`)
  const tono = (TONOS as string[]).includes(marca.color) ? marca.color as StatusBadgeKind : 'neutral'
  const titulo = marca.efectiva !== marca.base
    ? t('clasificacion.efectiva_mas_alta', { nivel: t(`documentos.clasif_${marca.efectiva}`) })
    : t('clasificacion.marca_titulo')
  return (
    <span className="ui-marca-clasificacion" title={titulo}>
      <StatusBadge kind={tono}>{nombre}</StatusBadge>
      {marca.prototipo && <StatusBadge kind="danger">{t('clasificacion.prototipo')}</StatusBadge>}
    </span>
  )
}
