// Provee una implementación de IndexedDB en jsdom (que no lo trae). Necesario para
// el código basado en Dexie (offline sync, AppLangProvider); sin esto los tests
// fallan con "IndexedDB API missing". Debe cargarse antes que cualquier módulo Dexie.
import 'fake-indexeddb/auto';

// Register @testing-library/jest-dom matchers for all test files
// (toBeInTheDocument, toHaveTextContent, toHaveValue, etc.)
import '@testing-library/jest-dom';

// PENDIENTE 55 (rendimiento, 09-12-2026): el castellano ya no va en el chunk inicial de la aplicación (se carga bajo
// demanda como el inglés y el chino). Los tests pintan con él sin esperar descargas, como antes, así que se precarga.
import { loadLanguage } from './i18n/appTranslations.ts';
await loadLanguage('es');

// PENDIENTE 131 (22-12-2026): los diccionarios del portal también se cargan por idioma (`i18n/portalIdiomas.ts`).
// Los tests pintan piezas del portal sin su proveedor perezoso, así que se precargan los 8.
import { cargarTodosLosIdiomasDelPortal } from './i18n/portalIdiomas';
await cargarTodosLosIdiomasDelPortal();

// PENDIENTE 72: lo accesorio del marco espera a la primera carga (`src/lib/marcoDiferido.ts`), que en la app vigila
// `main.tsx`. Los tests montan piezas sueltas sin esa vigilancia: el marco se da por abierto, como se comportaba antes.
import { abrirMarco } from './lib/marcoDiferido';
abrirMarco();

// jsdom no trae ResizeObserver (lo usa el carril del tablero). Sin medidas reales no hay nada que avisar.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
