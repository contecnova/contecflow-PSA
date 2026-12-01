// Vigilante «Nunca ids a la vista» (30-11-2026; docs/GUIA_DE_DISENO.md, regla permanente).
//
// Ninguna pantalla pinta UUID, ids internos, campos `*_id` ni nombres técnicos:
// se pinta «código · nombre» (PRJ-0001 · Rediseño web), el nombre de la persona
// o un respaldo traducido (`legible.*`, utilidades en src/lib/legible.ts). Los
// ids pueden seguir en URLs, `key`, `value`, `data-*` y enlaces.
//
// Recorre src/ (sin pruebas ni diccionarios) buscando:
//  - `id.slice(0, N)`            → UUID recortado a la vista;
//  - `>{x.id}` / `>{x.algo_id}`  → id como texto de un elemento;
//  - `{x.nombre || x.algo_id}`   → id como respaldo de un nombre;
//  - `{ key: 'algo_id', label }` sin `render` en una Tabla → columna de ids;
//  - `title=` / `aria-label=` con un id (también se lee y se oye);
//  - `#${x.id}`                  → «#3f2a…» en un texto.
// Y en los diccionarios (es/en/zh y los 8 del portal): huecos `{id}` / `{algo_id}`.
//
// EXCEPCIONES: identificadores EXTERNOS que la persona necesita tal cual
// (credenciales OAuth/SAML que hay que copiar, CVE, códigos de norma GRC,
// números de teléfono, n.º de credencial, ids de ENX/TISAX, el «handle» de un
// canal externo), mensajes de validación (`validation.errors.user_id` es el
// texto del error, no el id) y claves técnicas que no se pintan (idempotencia).
//
// CUPO: casos medidos que quedan, por fichero; solo puede BAJAR (objetivo 0).
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve, sep } from 'node:path'

const RAIZ = resolve(__dirname, '..')

const REGLAS: Record<string, RegExp> = {
  uuid_recortado: /(?:\.id|\b[a-z]+_id|[a-z]Id)\??\.slice\(\s*0\s*,\s*\d+\s*\)|String\([\w.?]+(?:\.id|_id)\)\.slice\(\s*0\s*,/,
  id_como_texto: />\s*\{\s*[\w.?]+\??\.(?:id|[a-z]+(?:_[a-z]+)*_id)\s*\}/,
  // `(?<![$=])`: ni `${…}` (claves, URLs) ni `atributo={…}` (key, value, props internas).
  id_de_respaldo: /(?<![$=])\{[^{}]*(?:\|\||\?\?)\s*[\w.?[\]]+\??\.(?:id|[a-z]+(?:_[a-z]+)*_id)\s*\}/,
  columna_de_ids: /\{\s*key:\s*'(?:id|[a-z]+(?:_[a-z]+)*_id)'\s*,\s*label:[^}]*\}/,
  atributo_con_id: /(?:title|aria-label)=\{(?:[^{}]*(?:\|\||\?\?)\s*)?[\w.?]+\??\.(?:id|[a-z]+(?:_[a-z]+)*_id)\s*\}/,
  almohadilla_id: /#\$?\{\s*[\w.?]+\??\.(?:id|[a-z]+(?:_[a-z]+)*_id)\s*\}/,
  // Props de texto (`label`, `name`, `titulo`, `body`…) cuyo respaldo es un id.
  prop_de_texto_con_id: /\b(?:label|etiqueta|titulo|title|body|message|nombre|subtitle|texto|name)(?:=\{|:\s)[^{}]*(?:\|\||\?\?)\s*[\w.?[\]()]+\??\.(?:id|[a-z]+(?:_[a-z]+)*_id)\s*[,})]/,
}

/**
 * Líneas permitidas (identificadores externos o que no se pintan). Ver cabecera.
 * `sin-ids-ok:` en un comentario de la línea, con el motivo, para un falso positivo revisado.
 */
const EXCEPCIONES = [
  'sin-ids-ok:', 'clave_idempotencia', 'lote:', 'clave:', 'validation.errors.', 'Validation.errors.',
  'client_id', 'saml_entity_id', 'caller_id', 'vuln_id', 'cert_id', 'enx_id', 'control_id',
  'external_id', 'docusign_account_id', 'adobe_sign_client_id',
]

/** Cupo por fichero (`ruta:regla` → casos). Medido el 30-11-2026: vacío. Solo baja. */
const CUPO: Record<string, number> = {}

function ficheros(dir: string): string[] {
  const salida: string[] = []
  for (const nombre of readdirSync(dir)) {
    const ruta = join(dir, nombre)
    if (statSync(ruta).isDirectory()) {
      if (nombre === '__tests__' || nombre === 'i18n' || nombre === 'node_modules') continue
      salida.push(...ficheros(ruta))
    } else if (/\.(tsx|ts)$/.test(nombre) && !/\.test\.tsx?$/.test(nombre) && !nombre.endsWith('.d.ts')) {
      salida.push(ruta)
    }
  }
  return salida
}

function hallazgos(): Record<string, string[]> {
  const res: Record<string, string[]> = {}
  for (const f of ficheros(RAIZ)) {
    const rel = relative(RAIZ, f).split(sep).join('/')
    // Los tipos de la API describen campos, no los pintan.
    if (rel.startsWith('services/api/')) continue
    readFileSync(f, 'utf8').split('\n').forEach((linea, i) => {
      for (const [regla, rx] of Object.entries(REGLAS)) {
        const m = rx.exec(linea)
        if (!m) continue
        const trozo = m[0]
        if (EXCEPCIONES.some(e => linea.includes(e))) continue
        if (regla === 'columna_de_ids' && /render\s*:/.test(trozo)) continue
        ;(res[`${rel}:${regla}`] ??= []).push(`${rel}:${i + 1}: ${trozo.slice(0, 100)}`)
      }
    })
  }
  return res
}

describe('nunca ids a la vista (pantallas)', () => {
  const encontrados = hallazgos()

  it('ningún fichero pasa de su cupo', () => {
    const fuera = Object.entries(encontrados)
      .filter(([clave, lista]) => lista.length > (CUPO[clave] ?? 0))
      .flatMap(([, lista]) => lista)
    expect(fuera, `Ids a la vista: pinta «código · nombre» o un respaldo legible.* (src/lib/legible.ts)\n${fuera.join('\n')}`).toEqual([])
  })

  it('el cupo solo baja: ninguna entrada sobra', () => {
    const sobran = Object.entries(CUPO).filter(([clave, n]) => (encontrados[clave]?.length ?? 0) < n).map(([c]) => c)
    expect(sobran, 'Baja el cupo de estas entradas (o quítalas)').toEqual([])
  })
})

describe('nunca ids a la vista (diccionarios)', () => {
  const HUECO_DE_ID = /\{\{?\s*(?:id|uuid|[a-z]+(?:_[a-z]+)*_id)\s*\}\}?/
  const DICCIONARIOS = [
    ...['es', 'en', 'zh'].map(l => `i18n/langs/${l}.mjs`),
    ...readdirSync(join(RAIZ, 'i18n/portal')).filter(f => f.endsWith('.ts')).map(f => `i18n/portal/${f}`),
  ]
  it.each(DICCIONARIOS)('%s no tiene textos con huecos de id', ruta => {
    const malos = readFileSync(join(RAIZ, ruta), 'utf8').split('\n')
      .map((l, i) => [l, i + 1] as const)
      .filter(([l]) => !/^\s*\/\//.test(l) && HUECO_DE_ID.test(l))
      .map(([l, n]) => `${ruta}:${n}: ${l.trim().slice(0, 120)}`)
    expect(malos).toEqual([])
  })

  it('el catálogo legible existe en es, en y zh', async () => {
    for (const l of ['es', 'en', 'zh']) {
      const d = (await import(`../i18n/langs/${l}.mjs`)).default as Record<string, Record<string, unknown>>
      for (const k of ['sin_nombre', 'persona_no_disponible', 'proyecto_no_disponible', 'tarea_no_disponible',
        'ticket_no_disponible', 'elemento_no_disponible', 'paso_sin_nombre', 'ejecucion_del', 'tipo', 'accion']) {
        expect(d.legible?.[k], `${l}: legible.${k}`).toBeTruthy()
      }
    }
  })
})
