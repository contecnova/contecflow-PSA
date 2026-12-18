// @vitest-environment node
/**
 * `public/sw.js` (PENDIENTE 55 [A5], docs/auditoria/55_SERVICE_WORKER.md) en un entorno simulado: `self`, `caches` y
 * `fetch` falsos; el script se ejecuta tal cual y se disparan sus eventos.
 */
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { runInNewContext } from 'node:vm'
import { describe, expect, it } from 'vitest'
import { SCRIPT_DEL_SERVICE_WORKER, urlDelServiceWorker } from '../serviceWorker'

const RAIZ = resolve(__dirname, '../../..')
const CODIGO = readFileSync(resolve(RAIZ, 'public/sw.js'), 'utf-8')
const ORIGEN = 'http://localhost'

class CacheFalsa {
  entradas = new Map<string, Response>()
  private clave(r: Request | string, ignoreSearch = false) {
    const u = new URL(typeof r === 'string' ? r : r.url, ORIGEN)
    return ignoreSearch ? u.pathname : u.pathname + u.search
  }
  async match(r: Request | string, op: { ignoreSearch?: boolean } = {}) {
    const k = this.clave(r, op.ignoreSearch)
    for (const [c, v] of this.entradas) if ((op.ignoreSearch ? new URL(c, ORIGEN).pathname : c) === k) return v.clone()
    return undefined
  }
  async put(r: Request | string, res: Response) { this.entradas.set(this.clave(r), res) }
  async addAll(urls: string[]) { for (const u of urls) this.entradas.set(u, new Response('x', { status: 200 })) }
  async keys() { return [...this.entradas.keys()].map((k) => new Request(ORIGEN + k)) }
  async delete(r: Request | string) { return this.entradas.delete(this.clave(r)) }
}

type Manejador = (e: unknown) => void

function cargar(ajustes = '', red: (r: Request) => Promise<Response> = async () => new Response('ok')) {
  const manejadores: Record<string, Manejador> = {}
  const cache = new CacheFalsa()
  const caches = {
    open: async () => cache,
    keys: async () => ['contecflow-pwa-v28', 'contecflow-pwa-v29'],
    borradas: [] as string[],
    async delete(n: string) { this.borradas.push(n); return true },
  }
  const pedidas: string[] = []
  // En el navegador las respuestas del propio origen son `basic`; en Node, `default`.
  const fetch = (r: Request) => { pedidas.push(new URL(r.url).pathname); return red(r).then(basica) }
  const self = {
    location: new URL(`${ORIGEN}/sw.js${ajustes}`),
    addEventListener: (t: string, f: Manejador) => { manejadores[t] = f },
    skipWaiting: async () => undefined,
    clients: { claim: async () => undefined, matchAll: async () => [], openWindow: () => undefined },
    registration: { navigationPreload: { habilitada: false, async enable() { this.habilitada = true } }, showNotification: async () => undefined },
  }
  runInNewContext(CODIGO, { self, caches, fetch, URL, Response, setTimeout, clearTimeout })
  return { manejadores, cache, caches, pedidas, self }
}

/** Dispara `fetch` y devuelve la respuesta del SW, o `null` si no llamó a `respondWith` (va sin SW). */
async function pedir(sw: ReturnType<typeof cargar>, ruta: string, init: { mode?: string; method?: string; preload?: Response } = {}) {
  let respuesta = null as Promise<Response> | null
  const espera: Promise<unknown>[] = []
  const request = { url: ORIGEN + ruta, method: init.method ?? 'GET', mode: init.mode ?? 'cors' } as unknown as Request
  sw.manejadores.fetch({
    request,
    preloadResponse: Promise.resolve(init.preload),
    respondWith: (p: Promise<Response>) => { respuesta = p },
    waitUntil: (p: Promise<unknown>) => { espera.push(p) },
  })
  if (!respuesta) return null
  const r = await respuesta
  await Promise.all(espera)
  return r
}

const basica = (r: Response) => Object.defineProperty(r, 'type', { value: 'basic' })
const caida = async () => { throw new TypeError('Failed to fetch') }
const html = (cuerpo = '<html>') => new Response(cuerpo, { status: 200, headers: { 'Content-Type': 'text/html' } })

describe('public/sw.js', () => {
  it('no intercepta la API, los POST ni otros orígenes: nunca un 503 inventado', async () => {
    const sw = cargar('', caida)
    expect(await pedir(sw, '/api/v1/work/dashboard')).toBeNull()
    expect(await pedir(sw, '/assets/a.js', { method: 'POST' })).toBeNull()
    expect(await pedir(sw, '/uploads/f.pdf')).toBeNull()
    expect(CODIGO).not.toMatch(/status:\s*503/)
  })

  it('navegación sin red: la copia del index; sin copia, error de red del navegador (no 503)', async () => {
    const sw = cargar('', caida)
    sw.cache.entradas.set('/index.html', html('copia'))
    expect(await (await pedir(sw, '/work-dashboard', { mode: 'navigate' }))!.text()).toBe('copia')
    sw.cache.entradas.clear()
    const r = await pedir(sw, '/work-dashboard', { mode: 'navigate' })
    expect(r!.type).toBe('error')
  })

  it('navegación con red: usa el navigation preload, guarda la copia y no vuelve a pedir', async () => {
    const sw = cargar()
    const r = await pedir(sw, '/approvals', { mode: 'navigate', preload: basica(html('adelantada')) })
    expect(await r!.text()).toBe('adelantada')
    expect(sw.pedidas).toEqual([])
    expect(await (await sw.cache.match('/index.html'))!.text()).toBe('adelantada')
  })

  it('una navegación a la API pasa tal cual y no se guarda como index', async () => {
    const sw = cargar('', async () => html('pdf'))
    await pedir(sw, '/api/v1/documents/file/1', { mode: 'navigate' })
    expect(sw.cache.entradas.has('/index.html')).toBe(false)
  })

  it('red lenta: pasado el tope del ajuste sirve la copia; sin copia, espera a la red', async () => {
    const lenta = () => new Promise<Response>((ok) => setTimeout(() => ok(html('red')), 200))
    const sw = cargar('?espera=20', lenta)
    sw.cache.entradas.set('/index.html', html('copia'))
    expect(await (await pedir(sw, '/dashboard', { mode: 'navigate' }))!.text()).toBe('copia')
    const sinCopia = cargar('?espera=20', lenta)
    expect(await (await pedir(sinCopia, '/dashboard', { mode: 'navigate' }))!.text()).toBe('red')
  })

  it('estáticos con huella: caché primero y con tope de entradas (sin tocar el armazón)', async () => {
    const sw = cargar('?max=2')
    sw.cache.entradas.set('/index.html', html())
    for (const f of ['a', 'b', 'c']) await pedir(sw, `/assets/${f}.js`)
    expect([...sw.cache.entradas.keys()]).toEqual(['/index.html', '/assets/b.js', '/assets/c.js'])
    await pedir(sw, '/assets/c.js')
    expect(sw.pedidas.filter((p) => p === '/assets/c.js')).toHaveLength(1)
  })

  it('estático sin red y sin copia: el error de red llega tal cual', async () => {
    const sw = cargar('', caida)
    await expect(pedir(sw, '/assets/x.js')).rejects.toThrow('Failed to fetch')
  })

  it('al activarse borra las cachés viejas y activa el navigation preload', async () => {
    const sw = cargar()
    const espera: Promise<unknown>[] = []
    sw.manejadores.activate({ waitUntil: (p: Promise<unknown>) => espera.push(p) })
    await Promise.all(espera)
    expect(sw.caches.borradas).toEqual(['contecflow-pwa-v28'])
    expect(sw.self.registration.navigationPreload.habilitada).toBe(true)
  })

  it('es el único service worker: lleva el aviso push y nadie registra otro script', () => {
    const sw = cargar()
    expect(Object.keys(sw.manejadores)).toEqual(expect.arrayContaining(['push', 'notificationclick', 'fetch']))
    const publicos = readdirSync(resolve(RAIZ, 'public')).filter((f) => /sw\.js$/.test(f))
    expect(publicos).toEqual(['sw.js'])
    expect(urlDelServiceWorker().startsWith(`${SCRIPT_DEL_SERVICE_WORKER}?`)).toBe(true)
    for (const f of ['src/main.tsx', 'src/utils/collabPush.ts']) {
      const fuente = readFileSync(resolve(RAIZ, f), 'utf-8')
      expect(fuente).toContain('registrarServiceWorker()')
      expect(fuente).not.toContain('serviceWorker.register(')
    }
  })
})
