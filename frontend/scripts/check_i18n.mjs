// Vigilante global de las claves del operador (es/en/zh). PENDIENTE 55 [A4] (09-12-2026): recorre las claves anidadas
// (antes daba 1690 «faltan» falsas) y sustituye a las copias por módulo que había en los tests («mismas claves en X y
// ninguna vacía», «el chino no es una copia del inglés»): ahora se comprueba una vez para todas las claves.
//   · faltan: claves de es que no están en en o zh;
//   · sobran: claves de en o zh que no están en es;
//   · vacías: textos vacíos o solo espacios en cualquier idioma;
//   · zh = en: textos chinos idénticos al inglés (con palabras), solo nombres propios o técnicos; cupo que solo baja.
import { APP_TRANSLATIONS, getAllKeys } from '../src/i18n/todosLosIdiomas.mjs'

/** Cupo medido el 09-12-2026 (118: Teams, SharePoint, GitHub…). Solo puede bajar. */
const CUPO_ZH_IGUAL_A_EN = 118

const idiomas = Object.keys(APP_TRANSLATIONS)
const claves = (lang) => getAllKeys(APP_TRANSLATIONS[lang])
const valor = (lang, e) => e.key.split('.').reduce(
  (nodo, parte) => (nodo && typeof nodo === 'object' ? nodo[parte] : undefined), APP_TRANSLATIONS[lang][e.module])

const base = claves('es')
const enBase = new Set(base.map(e => e.full_key))
const informe = { faltan: {}, sobran: {}, vacias: {}, zh_igual_a_en: [] }
for (const lang of idiomas) {
  const faltan = base.filter(e => typeof valor(lang, e) !== 'string').map(e => e.full_key)
  const sobran = claves(lang).filter(e => !enBase.has(e.full_key)).map(e => e.full_key)
  const vacias = claves(lang).filter(e => !String(valor(lang, e) ?? '').trim()).map(e => e.full_key)
  if (faltan.length) informe.faltan[lang] = faltan
  if (sobran.length) informe.sobran[lang] = sobran
  if (vacias.length) informe.vacias[lang] = vacias
}
if (APP_TRANSLATIONS.zh && APP_TRANSLATIONS.en) {
  informe.zh_igual_a_en = base.filter(e => {
    const en = valor('en', e)
    return typeof en === 'string' && en === valor('zh', e) && /[a-z]{4,}/.test(en)
  }).map(e => e.full_key)
}

const errores = [
  ...Object.entries(informe.faltan).map(([l, v]) => `${l}: faltan ${v.length} (${v.slice(0, 10).join(', ')})`),
  ...Object.entries(informe.sobran).map(([l, v]) => `${l}: sobran ${v.length} (${v.slice(0, 10).join(', ')})`),
  ...Object.entries(informe.vacias).map(([l, v]) => `${l}: vacías ${v.length} (${v.slice(0, 10).join(', ')})`),
]
if (informe.zh_igual_a_en.length > CUPO_ZH_IGUAL_A_EN) {
  errores.push(`zh igual que en: ${informe.zh_igual_a_en.length} > cupo ${CUPO_ZH_IGUAL_A_EN}`)
}
if (errores.length) {
  console.error(JSON.stringify({ ok: false, errores }, null, 2))
  process.exit(1)
}
if (informe.zh_igual_a_en.length < CUPO_ZH_IGUAL_A_EN) {
  console.log(`Baja CUPO_ZH_IGUAL_A_EN a ${informe.zh_igual_a_en.length} en scripts/check_i18n.mjs`)
}
console.log(JSON.stringify({ ok: true, languages: idiomas.length, keys: base.length, zh_igual_a_en: informe.zh_igual_a_en.length }, null, 2))
