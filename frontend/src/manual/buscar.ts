/** Buscador del manual (docs/MANUAL.md): por apartado, sin acentos ni mayúsculas, con el título por delante. */
import type { PaginaCargada } from './contenido'
import { aTextoPlano } from './markdown'

export type ResultadoDelManual = { id: string; titulo: string; apartado: string; ancla: string; extracto: string }

const MAXIMO = 20
const ALREDEDOR = 70
const llano = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

/** Los apartados que contienen todas las palabras de `consulta`, en el orden del índice. */
export function buscarEnElManual(
  paginas: Record<string, PaginaCargada>, orden: string[], consulta: string, traducir: (clave: string) => string,
): ResultadoDelManual[] {
  const palabras = llano(consulta).split(/\s+/).filter(Boolean)
  if (!palabras.length) return []
  const hallados: { r: ResultadoDelManual; peso: number }[] = []
  for (const id of orden) {
    const pagina = paginas[id]
    if (!pagina) continue
    let ancla = 0
    for (const trozo of `${pagina.resumen}\n${pagina.cuerpo}`.split(/^(?=#{2,3}\s)/m)) {
      const titulo = /^#{2,3}\s+(.*)$/m.exec(trozo)?.[1] ?? ''
      if (titulo) ancla++
      const texto = aTextoPlano(titulo ? trozo.slice(trozo.indexOf('\n') + 1) : trozo, traducir)
      const [enTitulo, enTexto] = [llano(`${pagina.titulo} ${titulo}`), llano(texto)]
      if (!palabras.every(p => enTitulo.includes(p) || enTexto.includes(p))) continue
      const donde = Math.max(0, enTexto.indexOf(palabras[0]) - ALREDEDOR)
      hallados.push({
        peso: palabras.filter(p => llano(titulo || pagina.titulo).includes(p)).length,
        r: {
          id, titulo: pagina.titulo, apartado: titulo, ancla: titulo ? `s${ancla}` : '',
          extracto: `${donde ? '…' : ''}${texto.slice(donde, donde + ALREDEDOR * 3)}${donde + ALREDEDOR * 3 < texto.length ? '…' : ''}`,
        },
      })
    }
  }
  return hallados.sort((a, b) => b.peso - a.peso).slice(0, MAXIMO).map(h => h.r)
}
