/** Claves internas que la pantalla saca del nombre: nadie tiene que escribirlas (docs/GUIA_DE_DISENO.md «Nunca ids a la vista»). */

/** Convierte un texto libre en una clave técnica (minúsculas, guiones bajos). */
export function claveDesdeTexto(texto: string): string {
  const base = texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')
  return /^[a-z]/.test(base) ? base : base ? `x_${base}` : ''
}

/**
 * Una clave que no usa nadie, sacada del nombre. Un nombre repetido lleva número («acta», «acta_2»): el servidor guarda
 * por clave, y repetirla pisaría lo que ya existe. Un nombre sin letras latinas (chino) parte de `respaldo`.
 */
export function claveLibre(nombre: string, usadas: Iterable<string>, largo: number, respaldo: string): string {
  const ocupadas = new Set(usadas)
  const base = (claveDesdeTexto(nombre) || respaldo).slice(0, largo).replace(/_+$/, '')
  if (base.length > 1 && !ocupadas.has(base)) return base
  for (let n = 2; ; n++) {
    const clave = `${base.slice(0, largo - String(n).length - 1)}_${n}`
    if (!ocupadas.has(clave)) return clave
  }
}
