
/**
 * Devuelve todas las claves planas de un diccionario con su módulo: [{module, key, base_es}]
 * (PENDIENTE 55: el castellano ya no está siempre cargado; quien llama pasa el diccionario).
 */
export function getAllKeys(obj) {
	const result = [];
	// 16-11-2026: los módulos pueden anidar textos (`almint.criterio.todos`); la
	// clave es la ruta dentro del módulo y solo se listan hojas de texto.
	const recorrer = (module, nodo, prefijo) => {
		for (const [k, value] of Object.entries(nodo || {})) {
			const key = prefijo ? `${prefijo}.${k}` : k;
			if (value && typeof value === 'object' && !Array.isArray(value)) recorrer(module, value, key);
			else if (typeof value === 'string') result.push({ module, key, full_key: `${module}.${key}`, base_es: value });
		}
	};
	for (const [module, keys] of Object.entries(obj)) recorrer(module, keys, '');
	return result;
}
/**
 * Archivo migrado a .mjs para evitar problemas de análisis con Vite.
 * No editar appTranslations.js, solo este archivo.
 */

// Copiado automáticamente desde appTranslations.js


// ── Idiomas soportados: los tres que se venden ────────────────────────────────
// Auditoría 2026-08 (hallazgo 16). Antes había SIETE en el selector y ninguno
// estaba completo: el usuario veía interfaz mezclada castellano-inglés en
// cualquiera que eligiese. Medido entonces:
//
//   es  3756 claves (base)          en  62,2 %
//   fr / de / pt / it  44,2 %       pl / zh  62,2 % (ocultos con enabled:false)
//
// Mantener siete idiomas al 44-62 % era peor que ofrecer tres bien: un cliente
// internacional lo detecta en la demo. Se retiran fr, de, pt e it —que no se
// venden— y se conservan los tres que sí: castellano, inglés y chino.
//
// El chino estaba oculto con `enabled: false` pese a tener MÁS cobertura que los
// cuatro que sí se mostraban. Ahora está soportado de primera clase.
export const APP_LANGUAGES = [
	{ code: 'es', label: 'Español' },
	{ code: 'en', label: 'English' },
	{ code: 'zh', label: '中文' },
];

// Se conserva como export separado porque lo consumen los selectores de idioma y
// el editor de traducciones. Ya no filtra nada —los tres idiomas están
// soportados— pero se mantiene la indirección para no romper a sus llamadores.
export const AVAILABLE_LANGUAGES = APP_LANGUAGES.filter(l => l.enabled !== false);

// ── Carga de idiomas (auditoría 2026-11, #24a; PENDIENTE 55) ──────────────────
// Antes se importaban los tres diccionarios de forma estática (~1 MB de fuente)
// y acababan los tres en el chunk inicial aunque el usuario solo usa uno. Desde
// el PENDIENTE 55 (09-12-2026) ninguno va en el chunk inicial: el castellano
// también se pide con import() (1,4 MB de fuente que un usuario en inglés o
// chino descargaba sin usarlo nunca). El registro de lo ya cargado, la mezcla
// con los respaldos y la carga viven en appTranslations.ts (solo navegador).
// Los scripts de Node y los tests que necesitan los tres idiomas a la vez
// importan ./todosLosIdiomas.mjs.

/** Cargadores de los idiomas (ninguno va en el chunk inicial). */
export const CARGADORES_DE_IDIOMA = {
	es: () => import('./langs/es.mjs'),
	en: () => import('./langs/en.mjs'),
	zh: () => import('./langs/zh.mjs'),
};
