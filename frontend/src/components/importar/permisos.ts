/**
 * Quién puede importar cada tipo desde Excel (PENDIENTE 99): exactamente quien puede darlo de alta a mano, la misma
 * capacidad que exige el servidor en `app/api/v1/endpoints/importar.py`.
 *
 * - clientes: `clientes.dirigir` (el alta de clientes solo deja a admin y PM; con `clientes.gestionar` un jefe de
 *   equipo o RRHH veía el botón y cada fila fallaba).
 * - imputaciones: `null` = solo sesión, como imputar a mano (cada persona importa SUS horas).
 * - gastos: `gastos.trabajar`, como presentar un gasto (cada persona importa SUS gastos, en borrador).
 */
import type { Capacidad } from '../../permisos/capacidades'
import { TIPOS_DE_IMPORTACION, type TipoDeImportacion } from '../../services/api/importar'

export const CAPACIDAD_DE_IMPORTAR: Record<TipoDeImportacion, Capacidad | null> = {
  clientes: 'clientes.dirigir',
  personas: 'personas.administrar',
  proyectos: 'proyectos.dirigir',
  cmdb: 'cmdb.gestionar',
  imputaciones: null,
  gastos: 'gastos.trabajar',
}

export function puedeImportar(tipo: TipoDeImportacion, puede: (capacidad: Capacidad) => boolean): boolean {
  const capacidad = CAPACIDAD_DE_IMPORTAR[tipo]
  return capacidad === null || puede(capacidad)
}

export function tiposQuePuedeImportar(puede: (capacidad: Capacidad) => boolean): TipoDeImportacion[] {
  return TIPOS_DE_IMPORTACION.filter(tipo => puedeImportar(tipo, puede))
}
