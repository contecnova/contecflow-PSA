# PENDIENTE 72 (segunda parte) — composición medida del chunk `index` del frontend

Fecha: 12-12-2026. Código analizado: `main` en `8064a89`. Vite 7.3.8, Node 22.23.5. **Solo análisis: no se ha
cambiado código de la aplicación.** Las variantes compiladas se aplicaron en local, se midieron y se deshicieron
(`git checkout -- src`); el plugin de medida no se ha subido.

**Nota de vigencia:** mientras se hacía este análisis entró `377d969` (PENDIENTE 72, «lo accesorio del marco tras
la primera carga»). Comprobado en ese commit: **no cambia ninguna de las cadenas de import estático** de abajo
(`AuthContext.tsx:6-8` siguen importando Dexie; los paneles de `Layout.tsx:9-16,41` siguen estáticos). Solo
desplaza líneas: en `377d969`, `limpiarDatosDeSesion` está en `AuthContext.tsx:119`, el ámbito en `:220-221`, los
paneles en `Layout.tsx:1004-1022` y `EditorDeMenu` en `:877`. Las cifras son del build de `8064a89`.

## 1. Resumen

| Medida | Valor |
|---|---|
| Chunk de entrada `assets/index-*.js` (el que se ejecuta antes de pintar) | **647 375 B = 632,2 KiB** (gzip -9: 196 214 B) |
| Módulos que lo forman | 413 |
| Arranque completo (index + vendor-react 141,8 kB + vendor-axios 59,0 + vendor-router 39,1 + vendor-react-query 38,9) | 890 070 caracteres |
| Bytes del index atribuibles a un fichero fuente (por el sourcemap) | 624 573 B; 22,3 KiB sin atribuir (pegamento del minificador) |
| Con las propuestas A + B (compiladas de verdad) | **411 472 B = 401,8 KiB (−230,4 KiB, −36 %)**, gzip 122 225 B |
| Con A + B + F (compiladas de verdad) | **356 577 B = 348,2 KiB (−284,0 KiB, −45 %)**, gzip 109 010 B |

Los otros `index-*.js` del build (469,7 kB, 201,0 kB, 6,2 kB) son chunks perezosos con el mismo nombre por
defecto; no se descargan al arrancar (no están en `index.html`).

Todos los módulos del index son alcanzables desde `src/main.tsx` **solo con imports estáticos** (comprobado sobre el
grafo de Rollup: 0 excepciones). Es decir: cada KiB está ahí por una cadena de `import` estático, no por
`manualChunks`.

## 2. Top 40 por grupo (bytes minificados atribuidos por sourcemap)

`node_modules` agrupado por paquete; `src` por carpeta de dos niveles (o fichero si cuelga directamente).

| # | Grupo | Ficheros | KiB | % del chunk |
|---:|---|---:|---:|---:|
| 1 | `src/components/layout/` | 19 | 100.7 | 15.9 |
| 2 | `src/services/api/` | 19 | 95.1 | 15.0 |
| 3 | npm: `dexie` | 2 | 93.8 | 14.8 |
| 4 | `src/components/ui/` | 24 | 62.4 | 9.9 |
| 5 | npm: `date-fns` | 71 | 53.8 | 8.5 |
| 6 | `src/App.tsx` | 1 | 32.3 | 5.1 |
| 7 | npm: `lucide-react` | 138 | 30.5 | 4.8 |
| 8 | [sin atribuir] | 1 | 22.3 | 3.5 |
| 9 | `src/pages/settings/` | 1 | 14.5 | 2.3 |
| 10 | `src/lib/auditorias/` | 3 | 13.8 | 2.2 |
| 11 | `src/components/security/` | 6 | 11.4 | 1.8 |
| 12 | `src/main.tsx` | 1 | 7.5 | 1.2 |
| 13 | `src/components/chat/` | 3 | 6.7 | 1.1 |
| 14 | `src/utils/fechas.ts` | 1 | 5.5 | 0.9 |
| 15 | `src/components/documentos/` | 1 | 5.4 | 0.9 |
| 16 | `src/components/avisos/` | 2 | 5.2 | 0.8 |
| 17 | `src/components/SmartScheduleModal.tsx` | 1 | 4.8 | 0.8 |
| 18 | `src/context/AuthContext.tsx` | 1 | 4.2 | 0.7 |
| 19 | `src/context/ChatRealtimeContext.tsx` | 1 | 4.1 | 0.6 |
| 20 | `src/services/collaborationApi.ts` | 1 | 4.0 | 0.6 |
| 21 | `src/context/ConfirmContext.tsx` | 1 | 3.2 | 0.5 |
| 22 | `src/i18n/appTranslations.mjs` | 1 | 3.1 | 0.5 |
| 23 | `src/permisos/navegacion.ts` | 1 | 2.9 | 0.5 |
| 24 | `src/i18n/AppLangContext.tsx` | 1 | 2.9 | 0.5 |
| 25 | `src/components/OfflineIndicator.tsx` | 1 | 2.7 | 0.4 |
| 26 | `src/utils/helpers.ts` | 1 | 2.6 | 0.4 |
| 27 | `src/context/ToastContext.tsx` | 1 | 2.3 | 0.4 |
| 28 | `src/services/offlineQueue.ts` | 1 | 2.3 | 0.4 |
| 29 | `src/hooks/useUserPreferences.ts` | 1 | 2.2 | 0.3 |
| 30 | `src/rutasAntiguas.ts` | 1 | 2.0 | 0.3 |
| 31 | `src/components/cuaderno/` | 1 | 1.9 | 0.3 |
| 32 | `src/components/RouteBoundary.tsx` | 1 | 1.7 | 0.3 |
| 33 | `src/permisos/menuPersonal.ts` | 1 | 1.7 | 0.3 |
| 34 | `src/hooks/useAvisosEnVivo.ts` | 1 | 1.6 | 0.3 |
| 35 | `src/lib/queryErrorBus.ts` | 1 | 1.6 | 0.2 |
| 36 | `src/constants/theme.ts` | 1 | 1.5 | 0.2 |
| 37 | `src/services/biOfflineDb.ts` | 1 | 1.5 | 0.2 |
| 38 | `src/lib/webauthn.ts` | 1 | 1.3 | 0.2 |
| 39 | `src/i18n/translationRuntime.mjs` | 1 | 1.2 | 0.2 |
| 40 | `src/utils/erroresDeValidacion.ts` | 1 | 1.1 | 0.2 |

Ficheros sueltos más pesados: `dexie/dist/dexie.min.js` 93,4 · `services/api/_core.ts` 55,7 · `App.tsx` 32,3 ·
`layout/Layout.tsx` 23,3 · `ui/index.tsx` 15,8 · `layout/UserProfilePanel.tsx` 15,2 · `settings/catalogoDeAjustes.tsx` 14,5 ·
`services/api/analitica.ts` 13,0 · `layout/GlobalChatPanel.tsx` 11,9 · `ui/SelectorDeFecha.tsx` 11,0 ·
`layout/NexusAssistPanel.tsx` 9,6 · `layout/menuLateral.tsx` 9,1 · `lib/auditorias/almacenSinConexion.ts` 8,7 ·
`ui/Tabla.tsx` 8,1 · `main.tsx` 7,5 · `services/api/documentosGestor.ts` 7,4 (KiB).

## 3. Los 15 mayores: por qué están y si hacen falta para pintar

Cadena = el camino estático más corto desde `index.html` (BFS sobre `importedIds` de Rollup).

| # | Qué (KiB) | Cadena que lo arrastra | ¿Hace falta para pintar? |
|---:|---|---|---|
| 1 | `dexie` (93,8) | `dexie` ← `services/biOfflineDb.ts` ← `context/AuthContext.tsx:6` ← `App.tsx` ← `main.tsx`. También `AuthContext.tsx:7` (`cuaderno/colaOffline`) y `:8` (`lib/auditorias/almacenSinConexion`), y `hooks/useOfflineSync.ts:19-21` (← `App.tsx:15`) | **No.** AuthContext solo fija el ámbito (`establecerAmbitoBi`/`establecerAmbitoAuditorias`, variables simples) y borra las bases al salir; `useOfflineSync` cuenta pendientes en un `useEffect` (después de pintar) |
| 2 | `src/components/layout/` (100,7) | `Layout.tsx` ← `App.tsx:8`; `Layout.tsx:9-16,41` importa estáticos `GlobalSearch`, `QuickCreateMenu`, `NexusAssistPanel`, `GlobalChatPanel`, `VoiceCommandModal`, `UserProfilePanel`, `AlertsDrawer`, `EditorDeMenu` | **Solo el marco** (`Layout`, `menuLateral`, `Breadcrumbs`, campana…). Los 8 paneles se pintan solo al abrirse (`{searchOpen && …}`, `Layout.tsx:1000-1017`); `VoiceCommandModal` se monta siempre con `open={false}` (`:1017`) |
| 3 | `src/services/api/` (95,1; `_core.ts` 55,7) | `_core.ts` ← `services/api/index.ts` (barril, `export * from './_core'`) ← `services/api.ts` ← `main.tsx:31` (`import api`) y 12 módulos del arranque | **Una parte.** El arranque usa 12 nombres (`apiWsUrl armazonApi authApi imputationsApi mentionsApi menuPorDefectoApi projectsApi refrescarSesionAlArrancar settingsApi tasksApi usersApi wsApi` + `default`); `_core.ts` (1 971 líneas, 133 `*Api`) es un único módulo y Rollup no puede partirlo: entra entero con todo lo que use cualquier pantalla |
| 4 | `src/components/ui/` (62,4) | `ui/index.tsx` ← `main.tsx` (`Button`) y 30 módulos del arranque | **Parte.** El arranque usa 18 componentes. `ui/index.tsx` no es un barril puro: tiene código propio que importa `Tabla` (`:14`), `SelectorDeFecha` (`:11`) y `DateInput` (`:12`) para `DataTable`/`Table`; las reexportaciones puras que nadie del arranque usa sí se quedan fuera |
| 5 | `date-fns` (53,8; 71 módulos, casi todo locales) | `date-fns/locale` ← `utils/helpers.ts:1-2` ← `security/EstadoDeCuenta.tsx` ← `App.tsx:9` (y 474 líneas de `import` de `utils/helpers` en `src`) | **No.** Solo lo usa `fmtRelative` (`helpers.ts:79-80`) con 8 locales estáticos (es, enUS, zhCN, fr, de, pt, it, pl); en el arranque lo llaman `AlertsDrawer` y `BandejaDesplegable` (cajones cerrados) |
| 6 | `App.tsx` (32,3) | ← `main.tsx` | **Sí** (tabla de rutas y 116 `pantallaPerezosa`) |
| 7 | `lucide-react` (30,5; 138 iconos) | `App.tsx:11`, `Layout`, `menuLateral`, paneles, `catalogoDeAjustes` | **Parte** (iconos del menú). Con B baja a 25,1 KiB (112 iconos) |
| 8 | `Layout.tsx` (23,3) | ← `App.tsx:8` | **Sí** (marco) |
| 9 | `ui/index.tsx` (15,8) | ← `main.tsx` | Sí (Button, Modal, EmptyState…) |
| 10 | `layout/UserProfilePanel.tsx` (15,2) | ← `Layout.tsx:15` | **No** (`{profileOpen && …}`) |
| 11 | `pages/settings/catalogoDeAjustes.tsx` (14,5) | ← `rutasAntiguas.ts:18` ← `App.tsx:24`; y ← `ui/AvisoDeConfiguracion.tsx:5` ← barril `ui` | **No.** `rutasAntiguas` solo lee el campo `rutaAntigua` de `SECCIONES_DE_AJUSTES`; el catálogo trae los `lazy()` y los iconos de ~40 secciones |
| 12 | `services/api/analitica.ts` (13,0) | ← `layout/NexusAssistPanel.tsx` ← `Layout.tsx:11` | **No** (panel de IA cerrado) |
| 13 | `layout/GlobalChatPanel.tsx` (11,9) | ← `Layout.tsx:13` | **No** (`{chatOpen && …}`) |
| 14 | `ui/SelectorDeFecha.tsx` (11,0) | ← `ui/index.tsx:11` (código propio del barril) | **No** para pintar |
| 15 | `layout/NexusAssistPanel.tsx` (9,6) + `documentosGestor.ts` (7,4, ← `documentos/comun.tsx` ← NexusAssistPanel) | ← `Layout.tsx:11` | **No** |

## 4. Propuestas, ordenadas por ahorro / riesgo

«Medido» = compilado de verdad con la variante aplicada en local (`vite build`, bytes del index). «Grafo» =
estimado quitando la arista del grafo de Rollup y sumando lo que deja de ser alcanzable (en A y B el grafo dio
116,3 y 106,9 KiB frente a 117,3 y 113,6 medidos: fiable, algo conservador). «esbuild» = estimación con un
bundle mínimo.

| Id | Cambio (fichero:línea) | Ahorro en el index | Cómo se midió | Riesgo |
|---|---|---:|---|---|
| **A** | Sacar Dexie del arranque. `context/AuthContext.tsx:6-8`: quitar los imports estáticos de `biOfflineDb`, `cuaderno/colaOffline` y `lib/auditorias/almacenSinConexion`; en `limpiarDatosDeSesion` (`:117-129`) usar `void import('…').then(m => m.borrar…())`. El ámbito (`:196-197`) **no** debe pasar a `import()` asíncrono: mover las dos variables de ámbito (`_ambito` de `biOfflineDb.ts:47-51` y el `fijar` de `almacenSinConexion.ts:443`) a un módulo pequeño sin Dexie (p. ej. `services/ambitoSinConexion.ts`) que lean los almacenes al abrirse; así sigue siendo síncrono. `hooks/useOfflineSync.ts:19-21`: `resumenDeCola`, `sincronizarAuditorias` y `clienteDeSincronizacion` por `import()` dentro de `refresh` y del efecto | **117,3 KiB** (647 375 → 527 298 B; gzip 196 214 → 156 219) | Medido | Bajo-medio: Dexie se sigue bajando tras pintar (el contador de `useOfflineSync` corre en `useEffect`), pero ya no bloquea. Vigilar el orden ámbito→uso (por eso el módulo de ámbito síncrono) y los tests de `AuthContext`/F4 de auditorías |
| **B** | Paneles del `Layout` perezosos. `components/layout/Layout.tsx:9-11,13-16,41`: `GlobalSearch`, `QuickCreateMenu`, `NexusAssistPanel`, `GlobalChatPanel`, `VoiceCommandModal`, `UserProfilePanel`, `AlertsDrawer`, `EditorDeMenu` con `lazy(() => import('./…'))` (como ya se hace con `PanelRapido`, `:47`), envolviendo `:1000-1018` en un `<Suspense fallback={null}>` y `EditorDeMenu` (`:873`) en el suyo; `:1017` pasar a `{voiceOpen && <VoiceCommandModal …/>}` | **113,6 KiB** (647 375 → 531 001 B; gzip → 161 851) | Medido | Bajo: el primer clic en cada panel espera su chunk (pocos kB; se puede precargar en `onMouseEnter`/idle como `precargarPantallasDe`). Comprobar que `VoiceCommandModal` no tenga estado que deba vivir cerrado |
| **A+B** | Las dos | **230,4 KiB** (→ 411 472 B; gzip 122 225) | Medido | — |
| **F** | `utils/helpers.ts:1-3,75,79-80`: `fmtRelative` con `Intl.RelativeTimeFormat(localeActivo(), { numeric: 'auto' })` (el resto de `helpers` ya usa `Intl`) y quitar `date-fns` y los 8 locales del arranque. Alternativa más conservadora: mantener `date-fns` cargando solo el locale activo por `import()` | **53,6 KiB** sobre A+B (411 472 → 356 577 B; gzip → 109 010) | Medido (variante `Intl`) | Medio: cambia el texto («hace alrededor de 2 horas» → «hace 2 horas»); revisar tests que comparen esa cadena. `date-fns` sigue disponible para las pantallas que lo usen |
| **G** | Partir `services/api/_core.ts` (1 971 líneas, 133 `*Api`) en ficheros por dominio reexportados nombre a nombre desde `services/api/index.ts:22-24` (lo que el propio barril ya prevé). Rollup deja fuera del index las reexportaciones que el arranque no usa (comprobado: `alm`, `gastos`, `proveedores`… ya no están en el index) | **≈ 50-58 KiB** (de 69,4 KiB de `services/api/` tras A+B a ≈ 11 KiB que necesita el arranque) | esbuild: bundle de los 12 nombres + `default` del barril = 11 311 B; no compilado con Vite | Medio por volumen (cambio mecánico grande; los importadores no cambian si el barril sigue igual); riesgo funcional bajo |
| **C** | `rutasAntiguas.ts:18`: no importar `SECCIONES_DE_AJUSTES` entero; sacar la lista `rutaAntigua` a un módulo de datos sin `lazy()` ni iconos (p. ej. `pages/settings/rutasAntiguasDeAjustes.ts`) que use también el catálogo. Y `ui/AvisoDeConfiguracion.tsx:5` (reexportado por el barril `ui`) que lea ese mismo módulo ligero | **14,5-14,8 KiB** | Grafo (quitando las 2 aristas) | Bajo |
| **H** | `components/ui/index.tsx:11-14`: mover `DataTable`/`Table` (envoltorios de `Tabla`, `:920` en adelante) y lo que use `CampoFecha`/`eventoDeCambio` a su propio fichero, dejando el barril con reexportaciones | **≈ 8,5 KiB** (`Tabla.tsx` 8,0 + `DateInput` 0,5; `SelectorDeFecha` sigue por otro camino) | Grafo | Bajo |
| **D** | `App.tsx:9`: `GuardaDeSeguridadDeCuenta` (`security/EstadoDeCuenta.tsx`) por `lazy` | 6,7 KiB | Grafo | Medio: es una guarda; si es perezosa hay un parpadeo o hay que mantener su parte de decisión estática. No recomendado salvo que se separe la lógica de la vista |
| **E** | `App.tsx:16` y `Layout.tsx:26`: `OfflineIndicator` por `lazy` | 2,7 KiB | Grafo | Bajo, poco ahorro |
| — | `ChatRealtimeContext` + `collaborationApi` (8,1 KiB) | — | Grafo | **No recomendado**: el marco lo usa para el contador de no leídos |

Total razonable (A+B+F medidos, más G+C+H estimados): de 632 KiB a **≈ 270-280 KiB** (≈ −56 %). Lo que queda
y sí hace falta para pintar: `App.tsx` (~34), `Layout`+`menuLateral` (~33), `ui` base, iconos del menú
(~25), contextos e i18n de arranque.

No se ha medido el efecto en CPU (45-55 ms del perfil): se espera proporcional a los bytes de JS evaluados, pero
hay que comprobarlo en el navegador con `scripts/medir_experiencia.py` tras aplicar los cambios.

## 5. Cómo repetirlo

1. `cd frontend && npm ci`
2. Crear (sin subir) `frontend/vite.analisis72.tmp.mjs`:

```js
import base from './vite.config.js'
import fs from 'node:fs'
function analisis() {
  return { name: 'analisis-72', generateBundle(_o, bundle) {
    const chunks = {}
    for (const [f, c] of Object.entries(bundle)) if (c.type === 'chunk')
      chunks[f] = { size: c.code.length, isEntry: c.isEntry, imports: c.imports,
        modules: Object.fromEntries(Object.entries(c.modules).map(([id, m]) => [id, m.renderedLength])) }
    const graph = {}
    for (const id of this.getModuleIds()) { const i = this.getModuleInfo(id)
      graph[id] = { imp: i.importedIds, dyn: i.dynamicallyImportedIds, entry: i.isEntry } }
    fs.writeFileSync(process.env.OUT72, JSON.stringify({ chunks, graph }))
  } }
}
export default (env) => { const c = base(env); c.plugins.push(analisis())
  c.build.outDir = process.env.DIST72 || 'dist'; c.build.sourcemap = true; return c }
```

3. `OUT72=/ruta/base.json DIST72=/ruta/dist npx vite build --config vite.analisis72.tmp.mjs`
   (el hash del index sale igual con y sin sourcemap: el código es el mismo).
4. Atribuir bytes por fuente con el sourcemap (`@jridgewell/trace-mapping`, ya en `node_modules`): para cada
   segmento del código generado se suma `Buffer.byteLength` del tramo hasta el siguiente segmento a su `source`.
   `renderedLength` de Rollup **no sirve** para esto: es antes de minificar (suma 1 063 264 frente a 647 375 B reales).
5. Cadenas: BFS desde el `isEntry` por `importedIds` (solo estáticos). Estimación de una propuesta: quitar la
   arista y sumar los módulos del index que dejan de ser alcanzables.
6. Variante: aplicar el cambio, compilar igual, `stat -c%s` del `index-*.js` de `dist/index.html` y
   `gzip -9c … | wc -c`; después `git checkout -- src` y borrar el `.tmp.mjs`.

Medidas de este informe (bytes del `index-*.js` de entrada):

| Variante | Bytes | gzip -9 |
|---|---:|---:|
| Base (`8064a89`) | 647 375 | 196 214 |
| A (Dexie fuera) | 527 298 | 156 219 |
| B (paneles perezosos) | 531 001 | 161 851 |
| A + B | 411 472 | 122 225 |
| A + B + F (`Intl.RelativeTimeFormat`) | 356 577 | 109 010 |
