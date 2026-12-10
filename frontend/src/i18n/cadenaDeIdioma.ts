/**
 * La cadena única del idioma (PENDIENTE 64, docs/DECISIONES.md §9, decidida por el usuario el 10-12-2026):
 *
 *   (1) el idioma que la persona eligió a mano (siempre manda y siempre se puede cambiar)
 *   → (2) el del navegador (`navigator.languages`), si está entre los admitidos
 *   → (3) el de la empresa (ajuste `DEFAULT_LANGUAGE` del grupo `locale`, lo manda el servidor)
 *   → (4) el de la instalación (`DEFAULT_LANGUAGE`, lo manda el servidor; de fábrica `en`).
 *
 * Es la misma que aplica el backend (`app/services/formato_regional.resolver_idioma`). La usan la
 * interfaz de operadores (es/en/zh) y el portal de clientes (sus 8 idiomas), cada una con sus idiomas.
 * Sin dependencias: la importan el cliente HTTP y los formateadores sin arrastrar el cargador de i18n.
 */

/**
 * Idioma de la instalación de fábrica (`DEFAULT_LANGUAGE=en`): el único literal de idioma de respaldo del
 * frontend. Solo se usa mientras el servidor no ha dicho el de la instalación (pantallas sin sesión).
 */
export const IDIOMA_DE_RESPALDO = 'en'

/** `pt-BR` → `pt`, `EN_us` → `en`; `null` si no hay código. */
export function codigoCorto(valor: string | null | undefined): string | null {
  const c = (valor || '').trim().toLowerCase().replace('_', '-').split('-')[0]
  return c || null
}

/** Idiomas del navegador por preferencia (`navigator.languages` y, detrás, `navigator.language`). */
export function idiomasDelNavegador(): string[] {
  const nav = globalThis.navigator
  return [...(nav?.languages ?? []), nav?.language].filter((l): l is string => !!l)
}

export interface EslabonesDeIdioma {
  /** (1) Elegido a mano por la persona (perfil, selector, `?lang=` de un enlace). */
  elegido?: string | null
  /** (2) Idiomas del navegador; sin darlos, los de `navigator`. */
  navegador?: readonly (string | null | undefined)[]
  /** (3) El de la empresa. */
  empresa?: string | null
  /** (4) El de la instalación (`DEFAULT_LANGUAGE`). */
  instalacion?: string | null
}

/**
 * El primer eslabón de la cadena que está en `admitidos`; si ninguno, el de respaldo si se admite y, si
 * no, el primero admitido. Sin `admitidos`, vale cualquier código.
 */
export function resolverIdioma(eslabones: EslabonesDeIdioma = {}, admitidos?: readonly string[]): string {
  const navegador = eslabones.navegador ?? idiomasDelNavegador()
  const candidatos = [eslabones.elegido, ...navegador, eslabones.empresa, eslabones.instalacion, IDIOMA_DE_RESPALDO]
  for (const candidato of candidatos) {
    const codigo = codigoCorto(candidato)
    if (codigo && (!admitidos || admitidos.includes(codigo))) return codigo
  }
  return admitidos?.[0] ?? IDIOMA_DE_RESPALDO
}
