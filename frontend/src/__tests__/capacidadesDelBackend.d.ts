/** Tipos de `capacidadesDelBackend.mjs` (capacidades por rol leídas del catálogo del backend). */
export const CATALOGO_DEL_BACKEND: Record<string, string[]>
/** Capacidades por defecto de un rol base (superadmin: todas). */
export function capacidadesDe(rol: string, esSuperadmin?: boolean): string[]
/** `puede` de un usuario de prueba con ese rol. */
export const puedeComo: (rol: string, esSuperadmin?: boolean) => (c: string) => boolean
