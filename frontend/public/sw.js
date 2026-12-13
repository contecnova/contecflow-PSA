// 29-11-2026 (revisión multitenant): v26. El SW ya NO guarda respuestas de la API.
// Guardaba las de BI con la URL como única clave (sin usuario ni empresa) y las
// servía sin red a quien entrara después en el mismo navegador, de otra empresa.
// La copia offline de BI vive en IndexedDB, separada por empresa y usuario
// (`src/services/biOfflineDb.ts`). Al activarse se borra la caché antigua.
// 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): v27. El ejecutor móvil sin conexión trabaja con su copia
// cifrada en IndexedDB (nunca con respuestas de la API en caché); su código se pide al descargar una auditoría
// y queda aquí como cualquier estático (caché primero). Subir la versión vacía los estáticos de la anterior.
// 02-12-2026: v28. Solo peticiones del propio origen (las de extensiones del navegador, chrome-extension://,
// hacían fallar `cache.put`); nunca se guarda una respuesta de error como index.html.
// 09-12-2026 (PENDIENTE 55 [A5], docs/auditoria/55_SERVICE_WORKER.md): v29.
//  · ÚNICO service worker del ámbito `/`: el aviso push del chat (antes `/collab-sw.js`, registrado con el mismo
//    ámbito desde /chat) vive aquí. Los dos scripts se turnaban en el registro y, con eventos en curso, la versión
//    nueva quedaba en espera y la navegación siguiente se colgaba 30 s.
//  · La API y todo lo que no es la aplicación NO pasan por el SW (sin `respondWith`): el navegador los trata igual
//    que sin SW. Antes un fallo pasajero de red se convertía en un 503 «Sin conexion» inventado por el SW.
//  · Navegación: red primero (con navigation preload); sin red, la copia del index; sin copia, error de red del
//    navegador (`Response.error()`), nunca un 503 falso. Tope de espera por ajuste: pasado, se sirve la copia.
//  · Caché primero solo para los estáticos con huella (`/assets/`) y el armazón; con tope de entradas por ajuste.
// Ajustes en la URL del registro (`src/pwa/serviceWorker.ts`, VITE_SW_* en frontend/.env.example):
//   espera = ms de espera de la red en una navegación antes de servir la copia (0: sin tope)
//   max    = entradas como máximo en la caché de estáticos (0: sin tope)
const AJUSTES = new URL(self.location.href).searchParams;
const enteroDeAjuste = (nombre) => {
  const n = Number.parseInt(AJUSTES.get(nombre) || '', 10);
  return Number.isFinite(n) && n > 0 ? n : 0;
};
const ESPERA_NAVEGACION_MS = enteroDeAjuste('espera');
const MAX_ESTATICOS = enteroDeAjuste('max');

const CACHE_NAME = 'contecflow-pwa-v29';
const INDEX = '/index.html';
const APP_SHELL = ['/', INDEX, '/manifest.json', '/contecflow-icon.svg', '/icon-192.png', '/icon-512.png'];
const PREFIJO_ESTATICOS = '/assets/';
const PREFIJO_API = '/api/';

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)));
      // La petición de la página sale a la vez que arranca el SW (no espera a que despierte).
      if (self.registration.navigationPreload) await self.registration.navigationPreload.enable();
      await self.clients.claim();
    })()
  );
});

/** La respuesta adelantada por navigation preload, o la petición de siempre. */
async function pedirNavegacion(event) {
  const adelantada = event.preloadResponse ? await event.preloadResponse.catch(() => undefined) : undefined;
  return adelantada || fetch(event.request);
}

async function copiaDelIndex() {
  const cache = await caches.open(CACHE_NAME);
  return (await cache.match(INDEX, { ignoreSearch: true, ignoreVary: true })) || cache.match('/', { ignoreVary: true });
}

async function navegar(event) {
  const red = pedirNavegacion(event).then((response) => {
    const tipo = response.headers.get('Content-Type') || '';
    if (response.ok && response.type === 'basic' && tipo.includes('text/html')) {
      const copia = response.clone();
      event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.put(INDEX, copia)).catch(() => {}));
    }
    return response;
  });
  if (ESPERA_NAVEGACION_MS > 0) {
    let temporizador;
    const tarde = new Promise((resolver) => { temporizador = setTimeout(resolver, ESPERA_NAVEGACION_MS); });
    const primera = await Promise.race([red.then(() => 'red', () => 'red'), tarde.then(() => 'tarde')]);
    clearTimeout(temporizador);
    if (primera === 'tarde') {
      const copia = await copiaDelIndex();
      if (copia) {
        event.waitUntil(red.catch(() => {}));   // la respuesta tardía refresca la copia
        return copia;
      }
    }
  }
  try {
    return await red;
  } catch {
    return (await copiaDelIndex()) || Response.error();
  }
}

/** Quita las entradas más antiguas (orden de inserción) por encima de MAX_ESTATICOS; nunca el armazón. */
async function podar(cache) {
  if (!MAX_ESTATICOS) return;
  const claves = (await cache.keys()).filter((r) => !APP_SHELL.includes(new URL(r.url).pathname));
  const sobran = claves.length - MAX_ESTATICOS;
  for (let i = 0; i < sobran; i += 1) await cache.delete(claves[i]);
}

async function estatico(event) {
  const cache = await caches.open(CACHE_NAME);
  const guardada = await cache.match(event.request);
  if (guardada) return guardada;
  const response = await fetch(event.request);   // si falla, el error de red llega tal cual a la página
  if (response.status === 200 && response.type === 'basic') {
    const copia = response.clone();
    event.waitUntil(cache.put(event.request, copia).then(() => podar(cache)).catch(() => {}));
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  // Solo lo del propio origen: extensiones (chrome-extension://) y terceros siguen su camino sin el SW.
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    // Navegaciones a la API (descargas, vista previa en iframe): tal cual, aprovechando el preload si lo hay.
    event.respondWith(url.pathname.startsWith(PREFIJO_API) ? pedirNavegacion(event) : navegar(event));
    return;
  }
  if (url.pathname.startsWith(PREFIJO_ESTATICOS) || APP_SHELL.includes(url.pathname)) {
    event.respondWith(estatico(event));
  }
  // El resto (API, ficheros subidos, sw.js…): sin SW.
});

// ── Aviso push del chat (antes /collab-sw.js) ──────────────────────────────────
self.addEventListener('push', (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch { data = { title: 'Contecflow Chat', body: event.data?.text() || '' }; }
  const title = data.title || 'Contecflow Chat';
  event.waitUntil(self.registration.showNotification(title, {
    body: data.body || '',
    tag: data.tag || 'collab',
    icon: '/favicon.ico',
    badge: '/favicon.ico',
    data: { url: data.url || '/chat' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const rawUrl = event.notification.data?.url || '/chat';
  // Lista blanca: solo rutas internas del mismo origen.
  // `?seccion=` de los avisos del portal (PENDIENTE 76): el push del portal abre `/portal?seccion=<id>`.
  const ALLOWED_PATH_RE = /^\/(?:chat|portal|dashboard|tickets|projects|reports)(?:\/[\w-]*)*(?:\?seccion=[\w-]+)?$/;
  const targetUrl = ALLOWED_PATH_RE.test(rawUrl) ? rawUrl : '/chat';
  event.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const raiz = targetUrl.startsWith('/portal') ? '/portal' : '/chat';
    const existing = all.find((c) => c.url.includes(raiz));
    if (existing) {
      existing.focus();
      try { existing.navigate(targetUrl); } catch { /* noop */ }
    } else {
      self.clients.openWindow(targetUrl);
    }
  })());
});
