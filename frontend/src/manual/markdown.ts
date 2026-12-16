/**
 * El Markdown del manual, en bloques (16-12-2026, PENDIENTE 82). Puro: lo usan la pantalla, el buscador y los tests.
 *
 * Admite títulos `##`/`###`, párrafos, listas (`1.` y `-`, con un nivel de anidado), tablas, avisos
 * (`> [!consejo]`, `[!importante]`, `[!ojo]`), capturas (`![texto](captura:nombre)`) y, en línea, **negrita**,
 * `código`, enlaces (`manual:pagina`, `app:/ruta` o https) y `{{modulo.clave}}`: el texto real de la pantalla.
 */
export type TonoDeNota = 'consejo' | 'importante' | 'ojo'
export type Elemento = { texto: string; hijos: Bloque[] }
export type Bloque =
  | { tipo: 'titulo'; nivel: 2 | 3; texto: string; ancla: string }
  | { tipo: 'parrafo'; texto: string }
  | { tipo: 'lista'; ordenada: boolean; elementos: Elemento[] }
  | { tipo: 'tabla'; cabecera: string[]; filas: string[][] }
  | { tipo: 'nota'; tono: TonoDeNota; texto: string }
  | { tipo: 'captura'; nombre: string; texto: string }

const TITULO = /^(#{2,3})\s+(.*)$/
const ELEMENTO = /^(\s*)(\d+\.|-)\s+(.*)$/
const CAPTURA = /^!\[([^\]]*)\]\(captura:([a-z0-9-]+)\)$/
const NOTA = /^>\s*\[!(consejo|importante|ojo)\]\s*(.*)$/

/** Parte la cabecera `título` / `resumen` (`clave: valor` entre `---`) del cuerpo. */
export function partirCabecera(md: string): { titulo: string; resumen: string; cuerpo: string } {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(md)
  const de = (clave: string) => new RegExp(`^${clave}:\\s*(.*)$`, 'm').exec(m?.[1] ?? '')?.[1].trim() ?? ''
  return { titulo: de('titulo'), resumen: de('resumen'), cuerpo: m ? md.slice(m[0].length) : md }
}

const celdas = (linea: string) => linea.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim())

/** Los bloques de una página. El ancla de cada título es su posición: la misma en todos los idiomas. */
export function aBloques(cuerpo: string): Bloque[] {
  const lineas = cuerpo.split(/\r?\n/)
  const bloques: Bloque[] = []
  let i = 0
  let titulos = 0
  while (i < lineas.length) {
    const linea = lineas[i]
    if (!linea.trim()) { i++; continue }
    const titulo = TITULO.exec(linea)
    if (titulo) {
      bloques.push({ tipo: 'titulo', nivel: titulo[1].length as 2 | 3, texto: titulo[2].trim(), ancla: `s${++titulos}` })
      i++
      continue
    }
    const captura = CAPTURA.exec(linea.trim())
    if (captura) { bloques.push({ tipo: 'captura', texto: captura[1], nombre: captura[2] }); i++; continue }
    const nota = NOTA.exec(linea)
    if (nota) {
      const texto = [nota[2]]
      for (i++; i < lineas.length && lineas[i].startsWith('>'); i++) texto.push(lineas[i].replace(/^>\s?/, ''))
      bloques.push({ tipo: 'nota', tono: nota[1] as TonoDeNota, texto: texto.join(' ').trim() })
      continue
    }
    if (linea.trimStart().startsWith('|')) {
      const tabla: string[][] = []
      for (; i < lineas.length && lineas[i].trimStart().startsWith('|'); i++) tabla.push(celdas(lineas[i]))
      const [cabecera, , ...filas] = tabla
      bloques.push({ tipo: 'tabla', cabecera, filas })
      continue
    }
    const elemento = ELEMENTO.exec(linea)
    if (elemento) {
      const margen = elemento[1].length
      const ordenada = elemento[2] !== '-'
      const elementos: Elemento[] = []
      while (i < lineas.length) {
        const e = ELEMENTO.exec(lineas[i])
        if (!e || e[1].length !== margen || (e[2] !== '-') !== ordenada) break
        const dentro: string[] = []
        let texto = e[3]
        for (i++; i < lineas.length; i++) {
          const l = lineas[i]
          if (l.trim() && !/^\s{2,}/.test(l.slice(margen))) break
          if (!l.trim() && !/^\s{2,}\S/.test((lineas[i + 1] ?? '').slice(margen))) break
          dentro.push(l.slice(margen).replace(/^ {2,3}/, ''))
        }
        // Las líneas seguidas sin marca continúan el texto del elemento; lo demás son bloques suyos.
        while (dentro.length && dentro[0].trim() && !ELEMENTO.test(dentro[0]) && !CAPTURA.test(dentro[0].trim()) && !NOTA.test(dentro[0]) && !dentro[0].startsWith('|')) {
          texto += ' ' + dentro.shift()!.trim()
        }
        elementos.push({ texto, hijos: aBloques(dentro.join('\n')) })
        while (i < lineas.length && !lineas[i].trim() && ELEMENTO.test(lineas[i + 1] ?? '')) i++
      }
      bloques.push({ tipo: 'lista', ordenada, elementos })
      continue
    }
    const parrafo: string[] = []
    for (; i < lineas.length && lineas[i].trim() && !TITULO.test(lineas[i]) && !ELEMENTO.test(lineas[i]) && !CAPTURA.test(lineas[i].trim()) && !lineas[i].startsWith('>') && !lineas[i].trimStart().startsWith('|'); i++) parrafo.push(lineas[i].trim())
    if (parrafo.length) bloques.push({ tipo: 'parrafo', texto: parrafo.join(' ') })
    else i++
  }
  return bloques
}

export const CLAVE_DE_PANTALLA = /\{\{([\w.:-]+)\}\}/g
/** `{{portal:clave}}`: el texto está en el diccionario del portal de clientes (`i18n/portal`). */
export const PREFIJO_DEL_PORTAL = 'portal:'

/** Claves de la aplicación (`{{modulo.clave}}`) que nombra un texto. */
export const clavesDe = (md: string): string[] => [...md.matchAll(CLAVE_DE_PANTALLA)].map(m => m[1])

/** Texto sin marcas, para el buscador. */
export function aTextoPlano(md: string, traducir: (clave: string) => string): string {
  return md.replace(CLAVE_DE_PANTALLA, (_m, c: string) => traducir(c))
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/\[!\w+\]/g, '').replace(/^[#>\s]*|[*`|]/gm, ' ').replace(/\s+/g, ' ').trim()
}
