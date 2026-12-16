import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

// Auditoria 2026-11 (#24a): el ingles ya no va en el chunk inicial, pero el
// castellano tiene claves sin traducir que hasta ahora se resolvian con el
// ingles. Este modulo virtual lleva SOLO esas entradas inglesas (unos pocos kB),
// calculadas en cada build a partir de los dos diccionarios: no hay fichero
// generado que se pueda quedar desfasado.
// PENDIENTE 55 (rendimiento, 09-12-2026): el castellano tampoco va ya en el chunk
// inicial (1,4 MB de fuente que un usuario en ingles o chino descargaba sin usar).
// El modulo simetrico `virtual:i18n-respaldo-es` lleva solo las entradas
// castellanas que el ingles no resuelve: el ultimo respaldo sin descargar el
// castellano entero.
const RESPALDOS = { 'virtual:i18n-respaldo-en': ['en', 'es'], 'virtual:i18n-respaldo-es': ['es', 'en'] }
function respaldosDeIdioma() {
  const dir = path.join(path.dirname(fileURLToPath(import.meta.url)), 'src', 'i18n', 'langs') + path.sep
  const usable = (v, clave) => typeof v === 'string' && v.trim() !== '' && v !== clave
  const esObjeto = (v) => v != null && typeof v === 'object' && !Array.isArray(v)
  // Hojas de `origen` cuyo equivalente en `destino` no resolveria (falta, vacio o igual a la clave).
  function faltantes(origen, destino) {
    const out = {}
    for (const [k, v] of Object.entries(origen)) {
      const e = esObjeto(destino) ? destino[k] : undefined
      if (esObjeto(v)) {
        const sub = faltantes(v, e)
        if (Object.keys(sub).length) out[k] = sub
      } else if (!usable(e, k)) {
        out[k] = v
      }
    }
    return out
  }
  return {
    name: 'i18n-respaldos',
    resolveId: (id) => (id in RESPALDOS ? '\0' + id : undefined),
    async load(id) {
      const virtual = id.startsWith('\0') ? id.slice(1) : ''
      if (!(virtual in RESPALDOS)) return undefined
      const cargar = async (lang) => {
        const fichero = dir + lang + '.mjs'
        this.addWatchFile(fichero)
        return (await import(pathToFileURL(fichero).href + '?t=' + Date.now())).default
      }
      const [origen, destino] = await Promise.all(RESPALDOS[virtual].map(cargar))
      return 'export default ' + JSON.stringify(faltantes(origen, destino))
    },
  }
}

// PENDIENTE 82 (16-12-2026): el manual (src/manual/contenido/<idioma>/*.md). `virtual:manual-<idioma>` lleva todas las
// páginas de un idioma para el índice y el buscador, en un solo fichero que se pide al abrir la ayuda.
function manualDeUsuario() {
  const raiz = path.join(path.dirname(fileURLToPath(import.meta.url)), 'src', 'manual', 'contenido')
  const PREFIJO = 'virtual:manual-'
  return {
    name: 'manual-de-usuario',
    resolveId: (id) => (id.startsWith(PREFIJO) ? '\0' + id : undefined),
    async load(id) {
      if (!id.startsWith('\0' + PREFIJO)) return undefined
      const dir = path.join(raiz, id.slice(PREFIJO.length + 1))
      const paginas = {}
      for (const fichero of (await readdir(dir).catch(() => [])).filter(f => f.endsWith('.md')).sort()) {
        this.addWatchFile(path.join(dir, fichero))
        paginas[fichero.slice(0, -3)] = await readFile(path.join(dir, fichero), 'utf8')
      }
      return 'export default ' + JSON.stringify(paginas)
    },
  }
}

export default defineConfig(({ mode }) => {
  const apiTarget = process.env.VITE_API_URL || process.env.API_URL || 'http://localhost:8000'
  let apiOrigin = 'http://localhost:8000'
  try {
    apiOrigin = new URL(apiTarget, 'http://localhost:8000').origin
  } catch {
    apiOrigin = 'http://localhost:8000'
  }

  return {
    plugins: [
      react(),
      respaldosDeIdioma(),
      manualDeUsuario(),
    ],
    server: {
      port: Number(process.env.VITE_PORT) || 3000,
      proxy: {
        '/api': {
          target: apiOrigin,
          changeOrigin: true,
          ws: true,
        }
      },
      headers: {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        // Relaxed CSP for Vite dev (HMR needs ws:, injected scripts need unsafe-inline/eval)
        'Content-Security-Policy':
          "default-src 'self'; " +
          "script-src  'self' 'unsafe-inline' 'unsafe-eval'; " +
          "style-src   'self' 'unsafe-inline'; " +
          "img-src     'self' data: blob:; " +
          "media-src   'self' blob:; " +
          "frame-src   'self' blob:; " +
          "font-src    'self' data:; " +
          `connect-src 'self' ${apiOrigin} ws: wss:; ` +
          "object-src  'none'; " +
          "base-uri    'self'; " +
          "worker-src  'self' blob:;",
      },
    },
    optimizeDeps: {
      force: false,
    },
    // Strip console.* and debugger statements from production bundles
    esbuild: {
      drop: mode === 'production' ? ['console', 'debugger'] : [],
    },
    build: {
      // ECharts bundle is intentionally isolated and lazy-loaded on BI routes.
      chunkSizeWarningLimit: 900,
      rollupOptions: {
        output: {
          // Auditoria 2026-11 (#19): solo se nombran los vendor que necesita el
          // arranque (React, router, react-query, axios). Antes todas las paginas
          // de src/pages caian en route-*/route-misc (3 MB) y todo node_modules sin
          // regla en vendor-core; como el shell importa modulos compartidos que
          // vivian en esos chunks, index.html los precargaba enteros y las rutas
          // "lazy" no lo eran. Ahora Rollup trocea por import() dinamico: cada
          // pagina y cada libreria pesada (recharts, d3, bpmn, xyflow, livekit,
          // yjs...) va en su propio chunk y solo se descarga al visitarla.
          manualChunks(id) {
            if (!id.includes('node_modules')) return
            if (/[\/]node_modules[\/](react|react-dom|scheduler)[\/]/.test(id)) return 'vendor-react'
            if (id.includes('react-router')) return 'vendor-router'
            if (id.includes('@tanstack')) return 'vendor-react-query'
            if (id.includes('/axios/')) return 'vendor-axios'
          },
        },
      },
    },
    test: {
      environment: 'jsdom',
      include: ['src/**/*.test.{js,jsx,ts,tsx}'],
      setupFiles: ['./src/vitest.setup.ts'],
      globals: true,
      // PENDIENTE 62 (10 y 11-12-2026): los vigilantes leen cientos de ficheros de `src/` en disco y, con toda la tanda
      // en paralelo, superaban los 5 s por defecto sin fallar de verdad (medido: `kitCssSinRestos` 5 073 ms en la
      // tanda, ~1 s solo). Un límite común en vez de ir subiéndolo test a test; un test colgado sigue fallando.
      testTimeout: 30_000,
    },
  }
})
