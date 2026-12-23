/**
 * ¿Puede esta sesión pedir datos de empresa? (PENDIENTE 132, 22-12-2026)
 *
 * El superadmin (capacidad `plataforma.empresas`) solo ve datos de la empresa que elige con motivo y caducidad
 * (docs/seguridad/multitenant.md §5.1). Sin elegirla, toda ruta de datos responde 409 `empresa_requerida`, a propósito:
 * es la señal con la que el selector de la cabecera se abre. Lo que estaba mal era que, al entrar, la aplicación pedía
 * por su cuenta y de fondo `/settings/general`, `/ws/ticket` y `/collaboration/notifications` (3×409 en cada entrada del
 * superadmin, `e2e/resultados/api.log:35-39`). Esas peticiones automáticas preguntan antes aquí; las que pide la persona
 * al abrir una pantalla siguen dando el 409 que abre la elección.
 *
 * El estado se pregunta una vez por carga de página a `/plataforma/acceso-empresa` (ruta de plataforma: nunca 409):
 * elegir o salir de una empresa recarga la página entera, y si la elegida caduca la siguiente petición da el 409 de
 * siempre.
 */
import { accesoEmpresaApi } from './api/plataforma'

interface UsuarioConCapacidades { id?: string; capacidades?: string[] | null }

/** `true` si la sesión es de plataforma: para ver datos de empresa necesita una empresa elegida. */
export function necesitaEmpresaElegida(user: UsuarioConCapacidades | null | undefined): boolean {
  return !!user?.capacidades?.includes('plataforma.empresas')
}

let estado: Promise<boolean> | null = null

/** ¿Tiene el superadmin una empresa elegida vigente? Una sola petición por carga de página. */
export function hayEmpresaElegida(): Promise<boolean> {
  estado ??= accesoEmpresaApi.estado()
    .then(r => !!r.data?.acceso)
    .catch((e: unknown) => {
      console.warn('[empresa activa] no se ha podido leer la empresa elegida', e)
      estado = null   // se vuelve a preguntar la próxima vez
      return false
    })
  return estado
}

/** Para lo que la aplicación pide sola (sin que la persona abra nada): `false` si daría 409 `empresa_requerida`. */
export async function puedePedirDatosDeEmpresa(user: UsuarioConCapacidades | null | undefined): Promise<boolean> {
  if (!user) return false
  if (!necesitaEmpresaElegida(user)) return true
  return hayEmpresaElegida()
}

// La sesión actual, la registra `AuthProvider` al entrar, restaurar o salir. Así el WebSocket de avisos y el contador del
// chat (módulos sin React o fuera del árbol de la sesión) preguntan sin depender del contexto.
let sesion: UsuarioConCapacidades | null = null

/** `AuthProvider`: la persona con sesión (o `null` al salir). Olvida la empresa elegida que se hubiera preguntado. */
export function fijarUsuarioDeSesion(user: UsuarioConCapacidades | null): void {
  if (user?.id !== sesion?.id) estado = null
  sesion = user
}

/** Como `puedePedirDatosDeEmpresa`, con la sesión registrada. Sin sesión registrada (piezas sueltas en tests) no frena. */
export function puedePedirDatosDeEmpresaAhora(): Promise<boolean> {
  return sesion ? puedePedirDatosDeEmpresa(sesion) : Promise.resolve(true)
}

/** Tests: olvida lo preguntado y la sesión. */
export function olvidarEmpresaElegida(): void {
  estado = null
  sesion = null
}
