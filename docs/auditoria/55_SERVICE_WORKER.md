# PENDIENTE 55 [A5] — Service worker (`frontend/public/sw.js`)

09-12-2026. Origen: el agente Z (PENDIENTE 48) vio que, con el service worker activo, tras ~120 navegaciones la
siguiente se quedaba 30 s sin respuesta (3 de 3 con `test_e2e_all_pages_regression.py` seguido de
`test_e2e_approvals.py`; 0 de 1 sin SW) y desactivó el SW en los e2e. Además, el usuario vio en su navegador un 503
devuelto por el propio SW («Sin conexion») en `/work-dashboard` mientras se reiniciaba la aplicación.

Entorno de medida: `./setup.sh demo` en Docker (PostgreSQL, API, nginx `web`), Chromium 158 con Playwright 1.63,
contexto con `service_workers="allow"`.

## 1. Cuelgue de 30 s: dos service workers en el mismo ámbito

**Reproducido** antes de tocar nada: 1 de 1 con el par original (`/approvals: la navegación no terminó (TimeoutError);
pendientes: GET /approvals (document), GET /approvals (fetch)`) y 3 de 3 con un guion propio que hace lo mismo
(pestaña del login abierta + otra que recorre las 99 rutas estáticas + pestaña nueva a `/approvals`).

**Medida de la causa.**

1. *Net-log* de Chromium (`--log-net-log`): la petición del SW a `/approvals` **sí llega a nginx** (200 en 1 ms) y
   se cancela justo tras las cabeceras; en los 30 s siguientes el navegador no hace ninguna otra petición. No era la
   red ni nginx (lo que se anotó en el 48, «no llegaba a nginx», no es exacto).
2. CDP `ServiceWorker.workerVersionUpdated` durante el recorrido: al entrar en **`/chat` (navegación 99)** aparece una
   versión nueva del registro `/` con script **`/collab-sw.js`**, se instala y se queda `installed` (en espera); la
   versión de `/sw.js` se para y se rearranca. La navegación de la pestaña nueva espera a esa activación.
3. Origen: `ChatPage` llama a `registerCollabPush()`, que hacía
   `navigator.serviceWorker.register('/collab-sw.js', { scope: '/' })`, el mismo ámbito que `main.tsx` usa para
   `/sw.js`. Un registro solo tiene un script: cada pantalla que cargaba la aplicación volvía a poner `/sw.js` y cada
   visita al chat ponía `/collab-sw.js` (que no tiene `fetch`: sin caché ni modo sin conexión mientras mandaba). Con
   eventos del SW en curso, la versión nueva no se activa y la navegación queda esperando.
4. Prueba aislada: con solo `/dashboard` y `/chat`, el registro pasa a `/collab-sw.js` siempre; el cuelgue aparece
   cuando además hay eventos en curso (recorrido largo).

**Arreglo.** Un único service worker:

- El aviso push del chat (`push` y `notificationclick`, con su lista blanca de rutas) pasa a `sw.js`;
  `public/collab-sw.js` se borra.
- `src/pwa/serviceWorker.ts` es el único sitio que registra (`registrarServiceWorker()`), con la misma URL desde
  `main.tsx` y desde `collabPush.ts` (otra URL sería otro script). Lo vigila `src/pwa/__tests__/sw.test.ts`.

## 2. 503 falso «Sin conexion» y peticiones que el SW no debía tocar

El SW interceptaba **toda** petición GET del propio origen. Para la API hacía `fetch` y, si fallaba, inventaba un
`503 {"error":"Sin conexion"}`; para estáticos y navegaciones sin copia, un `503 'Sin conexion'` en texto plano (sin
traducir). Un fallo pasajero de red (nginx reiniciándose en un `setup update`) se convertía en un error HTTP de
servidor que no existía.

**Medida** (`/work-dashboard` con el SW activo, parando un contenedor y navegando):

| Parado | Antes (`sw.js` v28) | Después (v29) |
|---|---|---|
| `api` | 0 respuestas 503 del SW (nginx responde) | 0 |
| `web` (nginx) | **4 respuestas 503 `{"error":"Sin conexion"}` fabricadas por el SW** | **0**; el documento sale de la copia (200) y las llamadas a la API fallan como error de red, igual que sin SW |

**Arreglo** (`sw.js` v29):

- **La API y todo lo que no es la aplicación no pasan por el SW** (no hay `respondWith`): el navegador los trata
  igual que sin SW, sin coste ni respuestas inventadas. Solo se interceptan navegaciones, los estáticos con huella
  (`/assets/`) y el armazón (`/`, `/index.html`, manifiesto e iconos).
- **Navegación**: red primero con **navigation preload** (activado en `activate`: la petición sale mientras el SW
  arranca); sin red, la copia del index (`ignoreSearch`, `ignoreVary`, y `/` de respaldo); **sin copia,
  `Response.error()`** (el error de red del navegador), nunca un 503. Solo se guarda como index una respuesta 200
  `text/html` del propio origen. Las navegaciones a `/api/` (descargas, vista previa en iframe) pasan tal cual
  aprovechando el preload, y nunca se guardan como index.
- **Tope de espera por ajuste**: pasada `VITE_SW_ESPERA_NAVEGACION_MS` (8.000 ms por defecto) sin respuesta, se sirve
  la copia del index si la hay y la respuesta tardía la refresca; sin copia se sigue esperando a la red (no se
  inventa un error).
- **Caché con límite**: los estáticos crecían sin tope entre despliegues (la versión de la caché solo sube a mano;
  medido: ~720 entradas tras recorrer la aplicación una vez, y una compilación trae 729 ficheros en `assets/`).
  Ahora `VITE_SW_MAX_ESTATICOS` (1.500 por defecto, dos compilaciones) y se borran las más antiguas; nunca el armazón.
- Las escrituras en caché van con `event.waitUntil` (antes, promesas sueltas que el navegador podía cortar).
- Los dos ajustes viajan en la URL del registro (`/sw.js?espera=…&max=…`); 0 = sin tope.

## 3. `sw.js` en caché un año

`/sw.js` caía en el bloque de nginx de los estáticos con huella (`Cache-Control: public, immutable`, `expires 1y`).
Chrome revalida el script del SW igualmente, pero un CDN o proxy de delante podía servir un SW viejo durante un año.
Ahora `location = /sw.js` con `Cache-Control: no-cache` (medido con `curl -I`).

## 4. Pruebas

| Prueba | Antes | Después |
|---|---|---|
| Par original con SW (`E2E_SERVICE_WORKERS=allow pytest test_e2e_all_pages_regression.py test_e2e_approvals.py`) | 1 de 1 colgado (30 s) aquí; 3 de 3 en el 48 | **3 de 3 en verde** (4 passed, 189-194 s cada una) |
| Nueva `tests_e2e/test_e2e_service_worker.py` (contexto propio con SW activo; el resto de la suite sigue sin SW) | **2 de 2 fallan** (`['/sw.js', '/collab-sw.js']` tras `/chat`) | **4 de 4 en verde** sin carga (41-68 s) |
| Nueva `frontend/src/pwa/__tests__/sw.test.ts` (vitest, `sw.js` real en un entorno simulado) | 8 de 9 fallan con el `sw.js` v28 | 9 de 9 |

Dos pasadas de la prueba nueva fallaron por tiempo mientras un `pip install` compilaba en paralelo en la misma
máquina (4 CPU) y otra del par original tardó 9 min con pantallas vacías en esas mismas condiciones; repetidas sin esa
carga, todas en verde. La espera de `networkidle` en `/chat` de la prueba nueva lleva ahora tope (8 s) como `abrir()`.

Vigilantes afectados en verde: `tests/test_auditorias_f4.py`, `test_multitenant_estructura_2026_11_29.py`,
`test_barrido_final_2026_11.py`, `test_nginx_websockets_2026_11.py`, `test_segunda_auditoria_2026_11_infra.py`
(49 passed); `tsc --noEmit` y `eslint` de lo tocado sin errores.

## 5. Revisión

- **Privilegios y multitenant**: el SW sigue sin guardar respuestas de la API (vigilante del 29-11); ahora ni las ve.
- **RGPD**: la caché del SW solo tiene el index y estáticos públicos del frontend, sin datos personales; tiene tope.
  La suscripción push no cambia (misma `ServiceWorkerRegistration`, ámbito `/`).
- **Auditoría (`audit_logs`)**: no aplica (no hay cambios de datos en el servidor).
- **Sin migración.**
- La protección de los e2e se mantiene: siguen sin SW por defecto (el SW no debe ocultar respuestas al vigilante);
  `E2E_SERVICE_WORKERS=allow` lo activa y la prueba nueva lo activa siempre en su propio contexto.
