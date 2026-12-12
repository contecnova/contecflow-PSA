// @vitest-environment node
/**
 * PENDIENTE 72 (12-12-2026, docs/auditoria/72_CHUNK_INDEX.md): vigilante del JS que se ejecuta antes de pintar.
 * Estos módulos están en la cadena estática desde `main.tsx`; no pueden volver a importar de forma estática Dexie,
 * date-fns, los almacenes sin conexión ni los paneles de la barra (se cargan con `import()` / `lazy`).
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = resolve(__dirname, '..', '..')
const leer = (f: string) => readFileSync(resolve(SRC, f), 'utf-8')
const importsEstaticos = (codigo: string) =>
  [...codigo.matchAll(/^\s*import\s+(?!type\b)[^;]*?from\s+['"]([^'"]+)['"]/gm)].map(m => m[1])

const PROHIBIDO: Record<string, RegExp[]> = {
  'context/AuthContext.tsx': [/^dexie$/, /biOfflineDb$/, /colaOffline$/, /almacenSinConexion$/],
  'hooks/useOfflineSync.ts': [/^dexie$/, /almacenSinConexion$/, /sincronizar$/, /auditoriasSinConexion$/],
  'utils/helpers.ts': [/^date-fns/],
  'components/layout/Layout.tsx': [
    /\/GlobalSearch$/, /\/QuickCreateMenu$/, /\/NexusAssistPanel$/, /\/GlobalChatPanel$/, /\/VoiceCommandModal$/,
    /\/UserProfilePanel$/, /\/AlertsDrawer$/, /\/EditorDeMenu$/,
  ],
}

describe('arranque ligero (PENDIENTE 72)', () => {
  for (const [fichero, prohibidos] of Object.entries(PROHIBIDO)) {
    it(`${fichero} no arrastra al arranque lo que se usa después`, () => {
      const malos = importsEstaticos(leer(fichero)).filter(m => prohibidos.some(p => p.test(m)))
      expect(malos).toEqual([])
    })
  }
})
