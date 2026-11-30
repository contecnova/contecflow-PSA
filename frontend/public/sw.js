// 29-11-2026 (revisión multitenant): v26. El SW ya NO guarda respuestas de la API.
// Guardaba las de BI con la URL como única clave (sin usuario ni empresa) y las
// servía sin red a quien entrara después en el mismo navegador, de otra empresa.
// La copia offline de BI vive en IndexedDB, separada por empresa y usuario
// (`src/services/biOfflineDb.ts`). Al activarse se borra la caché antigua.
// 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): v27. El ejecutor móvil sin conexión trabaja con su copia
// cifrada en IndexedDB (nunca con respuestas de la API en caché); su código se pide al descargar una auditoría
// y queda aquí como cualquier estático (caché primero). Subir la versión vacía los estáticos de la anterior.
const CACHE_NAME = 'contecflow-pwa-v27';
const APP_SHELL  = ['/', '/index.html', '/manifest.json', '/contecflow-icon.svg', '/icon-192.png', '/icon-512.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = request.url;

  // API: siempre red; sin red, un JSON de error. Nunca se guarda una respuesta.
  if (url.includes('/api/')) {
    event.respondWith(
      fetch(request).catch(
        () =>
          new Response(JSON.stringify({ error: 'Sin conexion' }), {
            headers: { 'Content-Type': 'application/json' },
            status: 503,
          })
      )
    );
    return;
  }

  // App navigation: network-first, fallback to cached app shell.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put('/index.html', copy));
          return response;
        })
        .catch(() => caches.match('/index.html'))
    );
    return;
  }

  // Static assets: cache-first for instant app shell rendering.
  event.respondWith(
    caches.match(request).then(async (cached) => {
      if (cached) return cached;
      try {
        const response = await fetch(request);
        if (response && response.status === 200) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      } catch {
        return cached;
      }
    })
  );
});
