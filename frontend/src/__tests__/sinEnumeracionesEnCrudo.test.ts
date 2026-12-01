// Vigilante «Enumeraciones sin traducir» (30-11-2026; docs/GUIA_DE_DISENO.md §10,
// regla permanente «nada técnico ante personas»).
//
// Un código de enumeración (estado, prioridad, severidad, tipo de recurso,
// acción, canal, origen…) nunca se pinta tal cual («in_review», «UPDATE»,
// «resource_type»): se pinta su etiqueta es/en/zh con `etiquetaDeCodigo`,
// `etiquetaDeTipo` o `etiquetaDeAccion` (src/lib/legible.ts) o con el catálogo
// propio del módulo (`etiquetaCodigo(t, 'estado', …)`, `t(\`alm.license_type_${…}\`)`).
//
// Mide lo que se puede medir sin ambigüedad en las pantallas (.tsx):
//  - `{x.status}` (y prioridad, severidad, tipo, acción, canal, origen…) como
//    hijo de un elemento JSX: ni `atributo={…}` (key, value, className) ni `${…}`;
//  - una columna de Tabla con clave de enumeración y sin `render`.
//
// EXCEPCIONES (marca `sin-enum-ok:` con el motivo en la misma línea): textos que
// el servidor ya manda traducidos (frases, «diferido»), nombres externos que la
// persona reconoce tal cual (estado de Jira, término de Azure, referencia de una
// norma) y el método/ruta HTTP del simulador de acceso.
//
// CUPO por fichero (`ruta:regla` → casos): medido el 30-11-2026, vacío. Solo baja.
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'

const RAIZ = resolve(__dirname, '..')

const CAMPOS = 'status|state|priority|severity|resource_type|entity_type|action_type|request_type|event_type|channel|kind|intent|action|source|type|level|stage|phase|mode|frequency|method'

const REGLAS: Record<string, RegExp> = {
  enumeracion_como_texto: new RegExp(`(?<![=$\\w])\\{\\s*[\\w.?]+\\??\\.(?:${CAMPOS})\\s*\\}`),
  columna_de_enumeracion: new RegExp(`\\{\\s*key:\\s*'(?:${CAMPOS})'\\s*,\\s*label:[^}]*\\}`),
}

const EXCEPCIONES = ['sin-enum-ok:']

const CUPO: Record<string, number> = {}

function ficheros(dir: string): string[] {
  const salida: string[] = []
  for (const nombre of readdirSync(dir)) {
    const ruta = join(dir, nombre)
    if (statSync(ruta).isDirectory()) {
      if (nombre === '__tests__' || nombre === 'i18n' || nombre === 'node_modules') continue
      salida.push(...ficheros(ruta))
    } else if (nombre.endsWith('.tsx') && !nombre.endsWith('.test.tsx')) {
      salida.push(ruta)
    }
  }
  return salida
}

function hallazgos(): Record<string, string[]> {
  const res: Record<string, string[]> = {}
  for (const f of ficheros(RAIZ)) {
    const rel = relative(RAIZ, f).split(sep).join('/')
    if (rel.startsWith('services/api/')) continue
    readFileSync(f, 'utf8').split('\n').forEach((linea, i) => {
      if (EXCEPCIONES.some(e => linea.includes(e))) return
      for (const [regla, rx] of Object.entries(REGLAS)) {
        const m = rx.exec(linea)
        if (!m) continue
        // Una columna con `render` ya decide qué pintar; las listas de opciones de un
        // constructor (`{ key: 'priority', label: t(…) }`) no son columnas de Tabla.
        if (regla === 'columna_de_enumeracion' && (/render\s*:/.test(linea) || !/<Tabla|columnas|columns/.test(contexto(f, i)))) continue
        ;(res[`${rel}:${regla}`] ??= []).push(`${rel}:${i + 1}: ${m[0].slice(0, 100)}`)
      }
    })
  }
  return res
}

const cache = new Map<string, string[]>()
/** Las 8 líneas anteriores: para saber si la clave está dentro de las columnas de una tabla. */
function contexto(fichero: string, i: number): string {
  if (!cache.has(fichero)) cache.set(fichero, readFileSync(fichero, 'utf8').split('\n'))
  const lineas = cache.get(fichero) as string[]
  return lineas.slice(Math.max(0, i - 8), i + 1).join('\n')
}

describe('enumeraciones sin traducir (pantallas)', () => {
  const encontrados = hallazgos()

  it('ningún fichero pasa de su cupo', () => {
    const fuera = Object.entries(encontrados)
      .filter(([clave, lista]) => lista.length > (CUPO[clave] ?? 0))
      .flatMap(([, lista]) => lista)
    expect(fuera, `Códigos en crudo: pinta su etiqueta con etiquetaDeCodigo/etiquetaDeTipo/etiquetaDeAccion (src/lib/legible.ts)\n${fuera.join('\n')}`).toEqual([])
  })

  it('el cupo solo baja: ninguna entrada sobra', () => {
    const sobran = Object.entries(CUPO).filter(([clave, n]) => (encontrados[clave]?.length ?? 0) < n).map(([c]) => c)
    expect(sobran, 'Baja el cupo de estas entradas (o quítalas)').toEqual([])
  })

  it('los catálogos de enumeraciones existen en es, en y zh', async () => {
    for (const l of ['es', 'en', 'zh']) {
      const d = (await import(`../i18n/langs/${l}.mjs`)).default as Record<string, Record<string, Record<string, string>>>
      for (const k of ['tipo', 'accion', 'severidad', 'origen']) {
        expect(Object.keys(d.legible?.[k] ?? {}).length, `${l}: legible.${k}`).toBeGreaterThan(0)
      }
      // Lo que se añadió el 30-11-2026 para GRC y la auditoría de empresa.
      expect(d.legible.tipo.approval_request, `${l}: legible.tipo.approval_request`).toBeTruthy()
      expect(d.legible.accion.update, `${l}: legible.accion.update`).toBeTruthy()
    }
  })
})
