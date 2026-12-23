/**
 * Menú desplegable del cuaderno (barra del editor y árbol). Desde el 22-12-2026 (PENDIENTE 152) es el del kit,
 * `MenuDeAcciones`; aquí solo se le da el color de los botones de la barra del cuaderno.
 */
import { MenuDeAcciones } from '../ui'
import type { MenuDeAccionesProps } from '../ui'

export type { OpcionDeMenu } from '../ui'

export default function Menu(props: Omit<MenuDeAccionesProps, 'variante' | 'claseDelBoton'>) {
  return <MenuDeAcciones {...props} claseDelBoton="cdn-boton" />
}
