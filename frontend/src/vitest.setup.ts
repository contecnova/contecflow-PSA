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
