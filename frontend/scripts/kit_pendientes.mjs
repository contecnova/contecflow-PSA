#!/usr/bin/env node
// Lista de pendientes de la migración al kit (16-11-2026, fase 1).
//
// Cuenta, fichero a fichero, lo que hoy incumplen las reglas del kit
// (scripts/eslint/kit-sin-marcado-propio.mjs) y la comprobación de CSS
// (scripts/kit/comprobarCss.mjs), y escribe:
//   kit-pendientes.json    las excepciones temporales (las leen eslint.config.js
//                          y src/__tests__/kitCssSinRestos.test.ts)
//   kit-migracion-plan.md  el plan de la fase 2, en 3 bloques
//
// Uso (desde frontend/):
//   node scripts/kit_pendientes.mjs              encoge: baja cada cupo a lo que queda, quita los
//                                                ficheros ya limpios; nunca sube un cupo ni añade
//                                                ficheros (si hay incumplimientos nuevos, los lista y sale con 1)
//   node scripts/kit_pendientes.mjs --comprobar  solo comprueba (no escribe); sale con 1 si algo supera su cupo
//   (24-11-2026) Además de ESLint y CSS cuenta, en la sección `campos`: campoConEtiquetaPropia (label/span de
//   etiqueta propia junto a un campo del kit: se usa SIEMPRE la prop `label` del componente) y
//   selectorDeContextoAMano (selector de proyecto/cliente/sprint/unidad fuera de <SelectorDeContexto>).
//   Ver scripts/kit/comprobarCampos.mjs y docs/GUIA_DE_DISENO.md §9.
//   (24-11-2026, paso 0 de estabilidad de diseño) Sección `avisos`: enlaceAConfiguracionAMano (enlace a
//   `/settings/…` fuera de Configuración sin `AvisoDeConfiguracion`) y contadorAMano (contador «99+» hecho a mano
//   fuera de `BotonConContador`/`Contador`). Ver scripts/kit/comprobarAvisosYContadores.mjs y GUIA_DE_DISENO §8.10-§8.11.
//   (24-11-2026, paso 1) Sección `cabeceras`: paginaSinCabecera (`*Page.tsx` sin `PageHeader` ni `<Page>`) y h1AMano
//   (`<h1>` fuera de PageHeader/PortalPageHeader). Ver scripts/kit/comprobarCabeceras.mjs y GUIA_DE_DISENO §7.1.
//   (24-11-2026, paso 3) Sección `modales`: anchoSuelto (`width=` en Modal/Drawer/PortalModal; el ancho lo da `size`),
//   pieDeModalAMano (pie de botones de un Modal hecho a mano en vez de `PieDeModal`/`footer`) y modalXl (`size="xl"`,
//   excepcional). Ver scripts/kit/comprobarModales.mjs y GUIA_DE_DISENO §8.2.
//   (24-11-2026, paso 2) Sección `tarjetas`: tarjetaAMano (regla CSS con fondo de superficie + borde + radio fuera
//   del kit: la tarjeta es `<Card>`/`.ds-card`), rellenoDeTarjeta (`padding` propio en una clase que va sobre una
//   tarjeta del kit: el relleno es el del tamaño, normal/compacto/plano) y gapSinFlex (`gap` en una regla cuyo
//   elemento no es flex ni grid: los hijos quedan pegados). Ver scripts/kit/comprobarTarjetas.mjs y GUIA_DE_DISENO §8.5.
//   (24-11-2026, paso 5) Sección `valores`: radioLiteral (radio en px → `--radius-*`), espacioLiteral (gap/padding/
//   margin en px → `--space-*`), colorSinToken (color a mano, también `white`/`black`, → token del tema),
//   altoDeControlAMano (alto en px de un control → `--alto-control-*`) y estiloEnLineaNoVariable (`style={…}` con
//   propiedades CSS o con valores fijos: en línea solo variables CSS calculadas). Mira todo src, kit incluido.
//   PENDIENTE 94 (E, 21-12-2026): estiloCambiadoPorJs (`x.style.… = …`, `cssText`, `setProperty`, `Object.assign(x.style`,
//   `setAttribute('style'` en .ts/.tsx; solo valen geometría calculada y variables CSS calculadas).
//   Ver scripts/kit/comprobarValores.mjs y GUIA_DE_DISENO §2.6 y §5.
//   (24-11-2026, paso 4) Sección `iconosYBotones`: tamanoDeIconoFueraDeEscala (icono lucide fuera de 12/14/16/18/20/28/40),
//   tamanoDeIconoEnBoton (`size` en un icono que el kit ya dimensiona: Button/EnlaceBoton, IconButton caja, EmptyState,
//   Tabla, PageHeader, KpiCard), tamanoDeBotonSuelto (`size` xs/md, lg fuera de pantallas sueltas o `size` en un pie de
//   diálogo: el tamaño lo da la zona) y botonQueImitaVariante (clase CSS de botón propia que copia una variante del kit).
//   Ver scripts/kit/comprobarIconosYBotones.mjs y GUIA_DE_DISENO §8.1 y §11.
//   (29-11-2026, paso 6) Sección `estados`: pastillaPropia (regla CSS de pastilla con fondo fuera del kit → `StatusBadge`,
//   `Chip` o `Contador`), cargaAMano («Cargando…» escrito a mano o caja propia alrededor de `<Spinner />` → `<Cargando />`
//   o esqueletos), vacioAMano (vacío de lista con texto suelto o emoji → `<EmptyState />`) y avisoPropio (caja de aviso o
//   error propia → `<Aviso tono>`). Ver scripts/kit/comprobarEstados.mjs y GUIA_DE_DISENO §8.3, §8.4 y §8.6.
//   (30-11-2026, punto 11 de diseño) Sección `ritmo`: margenSobreElHueco (bloque de PageShell/Page cuya clase vuelve a
//   poner margen vertical con `!important` o más especificidad: suma al hueco común de la página). Ver
//   scripts/kit/comprobarRitmo.mjs y GUIA_DE_DISENO §8. En `eslint`, regla nueva contec/boton-de-fila-en-sm (botón con
//   texto de una fila o tarjeta de lista fuera de una zona `sm`; GUIA §8.1.1).
//   PENDIENTE 99 (21-12-2026): sección `piezas`: pieAMano (fila de botones a la derecha con clase propia → PieDeModal),
//   botonAMano (Pulsable pintado como botón, enlace, pestaña o filtro → Button/Tabs/Chip), barraAMano (barra de
//   progreso propia → BarraDeProgreso), celdaConRelleno (padding propio en celdas de TablaSimple/Tabla),
//   insigniaAMano (etiqueta o insignia pintada como pastilla → StatusBadge) y esqueletoAMano (esqueleto con medidas
//   fijas por clase → Esqueleto). Ver scripts/kit/comprobarPiezas.mjs y GUIA_DE_DISENO §8.12.
//   node scripts/kit_pendientes.mjs --regenerar  rehace la lista desde cero con lo que hay hoy
//                                                (solo para crearla; después, encoger)
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ESLint } from 'eslint'
import tsParser from '@typescript-eslint/parser'
import { reglasDelKit, IGNORADOS_KIT, NOMBRES_DE_REGLAS } from './eslint/kit-sin-marcado-propio.mjs'
import { recuentoCss, COMPROBACIONES_CSS } from './kit/comprobarCss.mjs'
import { recuentoCampos, COMPROBACIONES_CAMPOS } from './kit/comprobarCampos.mjs'
import { recuentoAvisos, COMPROBACIONES_AVISOS } from './kit/comprobarAvisosYContadores.mjs'
import { recuentoCabeceras, COMPROBACIONES_CABECERAS } from './kit/comprobarCabeceras.mjs'
import { recuentoTarjetas, COMPROBACIONES_TARJETAS } from './kit/comprobarTarjetas.mjs'
import { recuentoModales, COMPROBACIONES_MODALES } from './kit/comprobarModales.mjs'
import { recuentoValores, COMPROBACIONES_VALORES } from './kit/comprobarValores.mjs'
import { recuentoIconosYBotones, COMPROBACIONES_ICONOS_Y_BOTONES } from './kit/comprobarIconosYBotones.mjs'
import { recuentoEstados, COMPROBACIONES_ESTADOS } from './kit/comprobarEstados.mjs'
import { recuentoRitmo, COMPROBACIONES_RITMO } from './kit/comprobarRitmo.mjs'
import { recuentoPiezas, COMPROBACIONES_PIEZAS } from './kit/comprobarPiezas.mjs'

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const FICHERO = path.join(RAIZ, 'kit-pendientes.json')
const PLAN = path.join(RAIZ, 'kit-migracion-plan.md')
const modo = process.argv.includes('--regenerar') ? 'regenerar' : process.argv.includes('--comprobar') ? 'comprobar' : 'encoger'

async function recuentoEslint() {
  const eslint = new ESLint({
    cwd: RAIZ,
    overrideConfigFile: true,
    overrideConfig: [{
      files: ['src/**/*.{js,jsx,ts,tsx}'],
      ignores: IGNORADOS_KIT,
      linterOptions: { reportUnusedDisableDirectives: 'off' },
      languageOptions: { parser: tsParser, parserOptions: { ecmaFeatures: { jsx: true } } },
      plugins: { contec: { rules: reglasDelKit } },
      rules: Object.fromEntries(NOMBRES_DE_REGLAS.map((r) => [r, 'error'])),
    }],
  })
  const resultados = await eslint.lintFiles(['src/**/*.{js,jsx,ts,tsx}'])
  const r = Object.fromEntries(NOMBRES_DE_REGLAS.map((n) => [n, {}]))
  for (const res of resultados) {
    const rel = path.relative(RAIZ, res.filePath).split(path.sep).join('/')
    for (const m of res.messages) {
      if (!m.ruleId) { if (m.fatal) console.warn(`[kit] ${rel}: ${m.message}`); continue }
      if (!r[m.ruleId]) continue // reglas de comentarios eslint-disable que esta config no carga
      r[m.ruleId][rel] = (r[m.ruleId][rel] || 0) + 1
    }
  }
  return r
}

const ordenar = (o) => Object.fromEntries(Object.entries(o).sort(([a], [b]) => a.localeCompare(b)))

function combinar(previo, actual, nuevos, seccion, crear = false) {
  const salida = {}
  for (const [regla, ficheros] of Object.entries(actual)) {
    const cupos = (previo && previo[regla]) || {}
    salida[regla] = {}
    for (const [f, n] of Object.entries(ficheros)) {
      if (modo === 'regenerar' || crear) { salida[regla][f] = n; continue }
      const cupo = cupos[f] || 0
      if (n > cupo) nuevos.push(`${seccion} ${regla}: ${f} tiene ${n} (cupo ${cupo})`)
      if (cupo) salida[regla][f] = Math.min(cupo, n)
    }
    salida[regla] = ordenar(salida[regla])
  }
  return salida
}

// ── Plan de la fase 2 ────────────────────────────────────────────────────────

/** Área de un fichero: la pantalla o la carpeta. */
function area(rel) {
  let m = /^src\/pages\/([^/]+)\//.exec(rel)
  if (m) return `pages/${m[1]}`
  m = /^src\/pages\/([^/.]+?)(Page)?(Sections)?\.\w+$/.exec(rel)
  if (m) return `pages/${m[1]}`
  m = /^src\/components\/([^/]+)\//.exec(rel)
  if (m) return `components/${m[1]}`
  m = /^src\/([^/]+)\//.exec(rel)
  if (m) return m[1]
  return rel.replace(/^src\//, '').replace(/\.\w+$/, '')
}

export const BLOQUES = {
  A: 'Operador A–L',
  B: 'Operador M–Z (incluido service desk)',
  C: 'Portal de clientes, componentes compartidos y Ajustes',
}

/** Bloque de un fichero. Las carpetas de componentes propias de un área van
 *  con sus pantallas (un mismo agente migra el área entera); el resto de
 *  components/ es compartido. Ajustes (Settings*, settings-sections) va al
 *  bloque C para equilibrar: con él, M–Z tendría ~45 % de los incumplimientos. */
export function bloque(rel) {
  if (/^src\/pages\/(portal-client\/|Portal|ClientPortalPage)/.test(rel) || /^src\/components\/portal\//.test(rel)) return 'C'
  if (/^src\/pages\/(settings-sections\/|SettingsPage)/.test(rel)) return 'C'
  if (/^src\/pages\/(service-desk\/|ServiceDeskPage)/.test(rel)) return 'B'
  const m = /^src\/pages\/([^/]+)/.exec(rel)
  if (m) return /^[a-l]/i.test(m[1]) ? 'A' : 'B'
  const c = /^src\/components\/([^/]+)\//.exec(rel)
  if (c && COMPONENTES_POR_BLOQUE[c[1]]) return COMPONENTES_POR_BLOQUE[c[1]]
  return 'C'
}
/** Carpetas de components/ que son de un área concreta (no compartidas). */
const COMPONENTES_POR_BLOQUE = {
  alm: 'A', aprobaciones: 'A', externos: 'A', flujos: 'A', gastos: 'A', invoices: 'A',
  servicedesk: 'B', cmdb: 'B',
}

const ABREV = {
  'contec/sin-boton-nativo': 'botón', 'contec/sin-tabla-propia': 'tabla', 'contec/sin-select-nativo': 'select',
  'contec/sin-casilla-suelta': 'casilla', 'contec/sin-fieldset-propio': 'fieldset', 'contec/sin-input-nativo': 'input',
  'contec/sin-boton-de-icono-propio': 'botón icono',
  mayusculas: 'MAYÚS', monoespaciada: 'mono', colorLiteral: 'color', altoFijoControl: 'alto px',
  minAltoCampo: 'min alto campo', selectorDsInput: '.ds-input', botonDeIcono: 'botón icono CSS',
}

function escribirPlan(lista) {
  const columnas = [...NOMBRES_DE_REGLAS, ...COMPROBACIONES_CSS]
  const porFichero = {}
  for (const r of NOMBRES_DE_REGLAS) for (const [f, n] of Object.entries(lista.eslint[r] || {})) (porFichero[f] ??= {})[r] = n
  for (const c of COMPROBACIONES_CSS) for (const [f, n] of Object.entries(lista.css[c] || {})) (porFichero[f] ??= {})[c] = n
  const total = (f) => columnas.reduce((s, c) => s + (porFichero[f][c] || 0), 0)
  const totales = Object.fromEntries(columnas.map((c) => [c, 0]))
  for (const f of Object.keys(porFichero)) for (const c of columnas) totales[c] += porFichero[f][c] || 0

  const L = []
  L.push('# Migración al kit — plan de la fase 2', '')
  L.push('> Generado por `node scripts/kit_pendientes.mjs` a partir de `kit-pendientes.json`. No se edita a mano:')
  L.push('> al terminar un fichero, se vuelve a ejecutar el script (encoge la lista y rehace este plan).', '')
  L.push('Cada fichero tiene un cupo de incumplimientos por regla (lo que tenía al crear la lista). ESLint y el test')
  L.push('`kitCssSinRestos` fallan si un fichero supera su cupo o si aparece en un fichero que no está en la lista.')
  L.push('Objetivo: dejar cada fichero a 0 y que salga de la lista. Piezas y cuándo usarlas: `src/components/ui/DESIGN_SYSTEM.md`, «Migración al kit».', '')
  L.push('## Recuento total', '', '| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of columnas) {
    const nombre = c.startsWith('contec/') ? `\`${c}\`` : `CSS \`${c}\``
    L.push(`| ${nombre} | ${totales[c]} | ${Object.keys(c.startsWith('contec/') ? lista.eslint[c] || {} : lista.css[c] || {}).length} |`)
  }
  const sumaTotal = Object.values(totales).reduce((a, b) => a + b, 0)
  L.push(`| **Total** | **${sumaTotal}** | **${Object.keys(porFichero).length}** |`, '')

  L.push('## Campos con etiqueta del kit (vigilante `campos`)', '')
  L.push('Un campo con etiqueta se escribe SIEMPRE con la prop del componente del kit (`<Select label=… />`, `<Input label=… />`…); el selector de')
  L.push('contexto de una pantalla (proyecto, cliente, sprint, unidad…) va SIEMPRE en `<SelectorDeContexto>`. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_CAMPOS) {
    const fs_ = lista.campos?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Avisos de configuración y contadores (vigilante `avisos`)', '')
  L.push('Desde fuera de Configuración se enlaza SIEMPRE con `AvisoDeConfiguracion` (enlace solo a quien puede abrir la sección); los')
  L.push('contadores de pendientes son `BotonConContador` (barras) o `Contador` (menús y listas). Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_AVISOS) {
    const fs_ = lista.avisos?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Cabeceras de página (vigilante `cabeceras`)', '')
  L.push('Toda pantalla es `PageShell` + `PageHeader` (portal: `PortalPageHeader`); dentro de Configuración o de una pestaña la cabecera')
  L.push('se adapta sola con `PaginaIncrustada`. Ningún `<h1>` fuera de la cabecera del kit. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_CABECERAS) {
    const fs_ = lista.cabeceras?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Diálogos (vigilante `modales`)', '')
  L.push('Ancho por `size` (Modal y PortalModal `sm` 480 / `md` 620 / `lg` 760, `xl` excepcional; Drawer `sm` 480 / `lg` 640), nunca `width=`.')
  L.push('Pie de botones con `PieDeModal` o la prop `footer`. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_MODALES) {
    const fs_ = lista.modales?.[c] || {}
    L.push(`| \`${c}\` |${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Tarjetas y separaciones (vigilante `tarjetas`)', '')
  L.push('Una tarjeta es SIEMPRE `<Card>` del kit (o `.ds-card` donde no haya componente): mismo fondo, borde y radio; relleno por tamaño')
  L.push('(`tamano` normal/compacto/plano, nunca un `padding` propio) y columna con `--card-gap` entre hijos. Un `gap` va siempre con')
  L.push('`display: flex|grid`. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_TARJETAS) {
    const fs_ = lista.tarjetas?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Iconos y botones (vigilante `iconosYBotones`)', '')
  L.push('Icono en la escala 12 · 14 · 16 · 18 · 20 · 28 · 40 y sin `size` donde el kit lo fija (botones, IconButton caja, vacíos, cabecera,')
  L.push('KPI). Botón sin `size`: lo da la zona (`sm` en cabeceras de sección y filas de tabla, `md` en el resto; `lg` solo en pantallas')
  L.push('sueltas). Nada de clases de botón propias que copien una variante: `Button` o `EnlaceBoton`. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_ICONOS_Y_BOTONES) {
    const fs_ = lista.iconosYBotones?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Valores de diseño (vigilante `valores`)', '')
  L.push('Radios por `--radius-*`, gap/padding/margin por la escala `--space-*` (1px y negativos permitidos), colores por token del tema,')
  L.push('altos de control por `--alto-control-*` y, en línea, solo variables CSS con valores calculados; nada de estilo cambiado desde JS')
  L.push('(hover/foco en la hoja; desde JS solo geometría medida y variables CSS calculadas). Mira todo src (kit incluido).')
  L.push('Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_VALORES) {
    const fs_ = lista.valores?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Pastillas, cargas, vacíos y avisos (vigilante `estados`)', '')
  L.push('Pastilla de estado = `StatusBadge` (filtro o etiqueta con aspa = `Chip`, contador = `Contador`); carga = `<Cargando />` (o esqueletos);')
  L.push('vacío = `<EmptyState />` (`compacto` dentro de tarjetas y paneles); aviso o error en línea = `<Aviso tono>`. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_ESTADOS) {
    const fs_ = lista.estados?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Ritmo de página (vigilante `ritmo`)', '')
  L.push('La página (`PageShell`, `<Page>`, incrustada) separa sus bloques con un solo hueco (`--space-5`) y anula sus márgenes;')
  L.push('ninguna clase de pantalla vuelve a ponerlos con `!important` o más especificidad. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_RITMO) {
    const fs_ = lista.ritmo?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  L.push('## Piezas hechas a mano (vigilante `piezas`)', '')
  L.push('Pie de botones = `PieDeModal` (`enLinea` fuera de un diálogo); botón, enlace, pestaña o filtro = `Button`, `Tabs`,')
  L.push('`Segmentado` o `Chip`; barra de avance = `BarraDeProgreso`; celdas sin `padding` propio (lo da la densidad de la tabla);')
  L.push('etiqueta de estado = `StatusBadge`; esqueleto = `Esqueleto` con su alto con nombre. Cupo que solo puede bajar:', '')
  L.push('| Regla | Incumplimientos | Ficheros |', '|---|---:|---:|')
  for (const c of COMPROBACIONES_PIEZAS) {
    const fs_ = lista.piezas?.[c] || {}
    L.push(`| \`${c}\` | ${Object.values(fs_).reduce((a, b) => a + b, 0)} | ${Object.keys(fs_).length} |`)
  }
  L.push('')
  const bloques = { A: [], B: [], C: [] }
  for (const f of Object.keys(porFichero)) bloques[bloque(f)].push(f)
  L.push('## Reparto', '', '| Bloque | Ficheros | Incumplimientos |', '|---|---:|---:|')
  for (const [b, fs_] of Object.entries(bloques)) L.push(`| ${b}. ${BLOQUES[b]} | ${fs_.length} | ${fs_.reduce((s, f) => s + total(f), 0)} |`)
  L.push('')
  L.push('Columnas: botón = `<button>`, tabla = `<table>`, select = `<select>`, casilla = checkbox/radio suelto,')
  L.push('fieldset = `<fieldset>` propio, MAYÚS = text-transform, mono = letra monoespaciada, color = hex/rgb literal,')
  L.push('alto px = `height` fijo en un control.', '')

  for (const [b, ficheros] of Object.entries(bloques)) {
    const porArea = {}
    for (const f of ficheros) (porArea[area(f)] ??= []).push(f)
    const areas = Object.entries(porArea).sort(([a], [b2]) => a.localeCompare(b2))
    L.push(`## Bloque ${b}. ${BLOQUES[b]} — ${ficheros.length} ficheros, ${ficheros.reduce((s, f) => s + total(f), 0)} incumplimientos`, '')
    L.push(`| Área | Fichero | ${columnas.map((c) => ABREV[c]).join(' | ')} | Total |`)
    L.push(`|---|---|${columnas.map(() => '---:').join('|')}|---:|`)
    for (const [a, fsArea] of areas) {
      fsArea.sort((x, y) => total(y) - total(x) || x.localeCompare(y))
      for (const f of fsArea) L.push(`| ${a} | \`${f.replace(/^src\//, '')}\` | ${columnas.map((c) => porFichero[f][c] || '').join(' | ')} | ${total(f)} |`)
    }
    L.push('')
  }
  fs.writeFileSync(PLAN, L.join('\n'))
}

// ── Un solo chat (24-11-2026, docs/GUIA_DE_DISENO.md §«Un solo chat») ──────────
// Los chats del portal (los dos lados) usan las piezas del chat interno de
// src/components/chat (pantalla, lista, cabecera, fila de mensaje y editor). Falla si un
// chat del portal deja de importarlas o vuelve a pintar su propia lista, burbuja o editor.
export const CHATS_DEL_PORTAL = [
  'src/components/portal/GovernedConversations.tsx',
  'src/components/portal/GovernedConversationsPiezas.tsx',
  'src/components/portal/ChatColaboracionDelPortal.tsx',
  'src/components/portal/MensajeDelChatEnVivo.tsx',
  'src/pages/portal-client/PortalAsistenteYChat.tsx',
  'src/components/servicedesk/BandejaDeCanales.tsx',
]
// 24-11-2026 (burbujas «como WhatsApp»: propio a la derecha, ajeno a la izquierda): también
// el resto de chats de la aplicación (chat interno, panel flotante, llamada y asistentes de IA)
// pintan sus mensajes con FilaDeMensaje (y, si escriben, con EditorDeChat).
export const OTROS_CHATS = [
  'src/pages/chat/Mensajes.tsx',
  'src/pages/chat/PanelDeConversacion.tsx',
  'src/components/layout/GlobalChatPanel.tsx',
  'src/components/layout/NexusAssistPanel.tsx',
  // PENDIENTE 91: el asistente único del portal (sustituye a la burbuja flotante PortalAIChatWidget).
  'src/pages/portal-client/PortalAsistente.tsx',
  'src/pages/NexusAgentPage.tsx',
  'src/pages/CallPage.tsx',
  // 29-11-2026 (motor analítico, F3): «Preguntar a los datos» (/preguntar) es un chat con el motor.
  'src/pages/analitica/PreguntarPage.tsx',
  // 30-11-2026 (gestor documental, F3): «Preguntar a los documentos» (con cita) es un chat con el índice.
  'src/components/documentos/PreguntarALosDocumentos.tsx',
  // 30-11-2026 (gestor documental, F5): «Preguntar a la documentación» del portal de clientes (canal `portal`).
  'src/pages/portal-client/PortalPreguntarALaDocumentacion.tsx',
]
const MARCADO_PROPIO_DE_CHAT = /chat-portal-(burbuja|acciones|reaccion|contexto|cita|herramientas|escribiendo)|goveconv-(cardstyle5|grid-1|row-6)|portalad-sx[45]|ConversationListItem|sdm-chat__msg|chat-thread__msg|glchpa-box-1[45]|global-chat-panel-m1[3-6]|portal-aichat-widget-m[12]|neaspa-stack-4|nexus-assist-panel-m[3467]|call-msg__(meta|body)/
export function comprobarChatUnico(raiz = RAIZ) {
  const fallos = []
  for (const rel of [...CHATS_DEL_PORTAL, ...OTROS_CHATS]) {
    const fichero = path.join(raiz, rel)
    if (!fs.existsSync(fichero)) { fallos.push(`chat: falta ${rel}`); continue }
    const texto = fs.readFileSync(fichero, 'utf8')
    if (!/from '(\.\.\/)+(components\/)?chat'/.test(texto)) fallos.push(`chat: ${rel} no usa las piezas de src/components/chat`)
    const propio = MARCADO_PROPIO_DE_CHAT.exec(texto)
    if (propio) fallos.push(`chat: ${rel} pinta su propio chat (${propio[0]}); usa src/components/chat`)
    if (OTROS_CHATS.includes(rel) && !/FilaDeMensaje|MessageBubble/.test(texto)) fallos.push(`chat: ${rel} no pinta sus mensajes con FilaDeMensaje (burbujas)`)
  }
  // Toda fila de mensaje dice de quién es (propio a la derecha, ajeno a la izquierda).
  for (const rel of [...CHATS_DEL_PORTAL, ...OTROS_CHATS]) {
    const fichero = path.join(raiz, rel)
    if (!fs.existsSync(fichero)) continue
    const texto = fs.readFileSync(fichero, 'utf8')
    // Se miran los primeros props de cada <FilaDeMensaje (hasta 400 caracteres): `propio` o `esBot`
    // van al principio, antes de los textos y las funciones.
    for (const m of texto.matchAll(/<FilaDeMensaje\b/g)) {
      const props = texto.slice(m.index, m.index + 400)
      if (!/\bpropio\b|\besBot\b/.test(props)) fallos.push(`chat: ${rel} tiene una FilaDeMensaje sin \`propio\` (o \`esBot\`)`)
    }
  }
  // 30-11-2026 (motor analítico, F6): la respuesta del motor la pinta SOLO `RespuestaAnalitica`, y los
  // chats que la muestran (/preguntar y Nexus) la importan; nadie pinta su propia tabla/gráfico/recibo
  // del motor ni conserva las piezas retiradas (Ask-the-Data, Data Explorer, constructores visuales).
  for (const rel of ['src/pages/analitica/PreguntarPage.tsx', 'src/components/layout/NexusAssistPanel.tsx']) {
    const fichero = path.join(raiz, rel)
    if (fs.existsSync(fichero) && !/RespuestaAnalitica/.test(fs.readFileSync(fichero, 'utf8'))) {
      fallos.push(`chat: ${rel} no pinta la respuesta del motor con RespuestaAnalitica`)
    }
  }
  const RETIRADAS = /(?:from|import\()\s*['\"][^'\"]*\/(AskDataWidget|ConversacionDeAsk|VisualQueryBuilderWidget|BiQueryBuilderPanel|BiConditionalDeliveryPanel|DataExplorerPage|PreguntarALaEmpresaPage|EstadoDelAlmacen)['\"]/
  const recorrer = (dir) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const ruta = path.join(dir, e.name)
      if (e.isDirectory()) { if (e.name !== '__tests__') recorrer(ruta); continue }
      if (!/\.(tsx?|mjs)$/.test(e.name) || /\.test\./.test(e.name)) continue
      const m = RETIRADAS.exec(fs.readFileSync(ruta, 'utf8'))
      if (m) fallos.push(`chat: ${path.relative(raiz, ruta).split(path.sep).join('/')} importa la pieza retirada ${m[1]} (el motor analítico la sustituye)`)
    }
  }
  if (fs.existsSync(path.join(raiz, 'src'))) recorrer(path.join(raiz, 'src'))
  return fallos
}

// ── Principal ────────────────────────────────────────────────────────────────

const previo = fs.existsSync(FICHERO) ? JSON.parse(fs.readFileSync(FICHERO, 'utf8')) : null
if (!previo && modo !== 'regenerar') {
  console.error('[kit] No existe kit-pendientes.json: créalo con --regenerar.')
  process.exit(1)
}
const actualEslint = await recuentoEslint()
const actualCss = recuentoCss(RAIZ)
const actualCampos = recuentoCampos(RAIZ)
const actualAvisos = recuentoAvisos(RAIZ)
const actualCabeceras = recuentoCabeceras(RAIZ)
const actualModales = recuentoModales(RAIZ)
const actualTarjetas = recuentoTarjetas(RAIZ)
const actualValores = recuentoValores(RAIZ)
const actualIconosYBotones = recuentoIconosYBotones(RAIZ)
const actualEstados = recuentoEstados(RAIZ)
const actualRitmo = recuentoRitmo(RAIZ)
const actualPiezas = recuentoPiezas(RAIZ)
const nuevos = [...comprobarChatUnico()]
const lista = {
  _leeme: 'Excepciones temporales de la migración al kit: cupo de incumplimientos por regla y fichero. Solo puede encoger. Regenera con node scripts/kit_pendientes.mjs (ver cabecera del script).',
  eslint: combinar(previo?.eslint, actualEslint, nuevos, 'eslint'),
  css: combinar(previo?.css, actualCss, nuevos, 'css'),
  // La sección `campos` nace con el cupo que había al crearla (24-11-2026) y desde entonces solo encoge.
  campos: combinar(previo?.campos, actualCampos, nuevos, 'campos', !previo?.campos && modo !== 'comprobar'),
  // La sección `avisos` nace el 24-11-2026 (paso 0) con lo que quedaba (nada) y desde entonces solo encoge.
  avisos: combinar(previo?.avisos, actualAvisos, nuevos, 'avisos', !previo?.avisos && modo !== 'comprobar'),
  // La sección `cabeceras` nace el 24-11-2026 (paso 1) con lo que quedaba y desde entonces solo encoge.
  cabeceras: combinar(previo?.cabeceras, actualCabeceras, nuevos, 'cabeceras', !previo?.cabeceras && modo !== 'comprobar'),
  // La sección `modales` nace el 24-11-2026 (paso 3) con lo que quedaba y desde entonces solo encoge.
  modales: combinar(previo?.modales, actualModales, nuevos, 'modales', !previo?.modales && modo !== 'comprobar'),
  // La sección `tarjetas` nace el 24-11-2026 (paso 2) con lo que quedaba y desde entonces solo encoge.
  tarjetas: combinar(previo?.tarjetas, actualTarjetas, nuevos, 'tarjetas', !previo?.tarjetas && modo !== 'comprobar'),
  // La sección `valores` nace el 24-11-2026 (paso 5) con lo que quedaba (cupos escritos a mano) y desde entonces solo encoge.
  valores: combinar(previo?.valores, actualValores, nuevos, 'valores', !previo?.valores && modo !== 'comprobar'),
  // La sección `iconosYBotones` nace el 24-11-2026 (paso 4) con lo que quedaba (cupos escritos a mano) y desde entonces solo encoge.
  iconosYBotones: combinar(previo?.iconosYBotones, actualIconosYBotones, nuevos, 'iconosYBotones', !previo?.iconosYBotones && modo !== 'comprobar'),
  // La sección `estados` nace el 29-11-2026 (paso 6) con lo que quedaba (cupos escritos a mano) y desde entonces solo encoge.
  estados: combinar(previo?.estados, actualEstados, nuevos, 'estados', !previo?.estados && modo !== 'comprobar'),
  // La sección `ritmo` nace el 30-11-2026 (punto 11 de diseño) en 0 y desde entonces solo encoge.
  ritmo: combinar(previo?.ritmo, actualRitmo, nuevos, 'ritmo', !previo?.ritmo && modo !== 'comprobar'),
  // La sección `piezas` nace el 21-12-2026 (PENDIENTE 99) en 0: nunca se crea con cupo (lo que haya, falla).
  piezas: combinar(previo?.piezas, actualPiezas, nuevos, 'piezas'),
}

if (nuevos.length) {
  console.error(`[kit] ${nuevos.length} incumplimientos por encima del cupo (usa el kit; la lista no crece):`)
  for (const n of nuevos) console.error(`  - ${n}`)
}
if (modo !== 'comprobar') {
  fs.writeFileSync(FICHERO, `${JSON.stringify(lista, null, 2)}\n`)
  escribirPlan(lista)
  const cuenta = (s) => Object.values(s).reduce((a, o) => a + Object.values(o).reduce((x, y) => x + y, 0), 0)
  console.log(`[kit] ${modo}: eslint ${cuenta(lista.eslint)} · css ${cuenta(lista.css)} · campos ${cuenta(lista.campos)} · avisos ${cuenta(lista.avisos)} · cabeceras ${cuenta(lista.cabeceras)} · modales ${cuenta(lista.modales)} · tarjetas ${cuenta(lista.tarjetas)} · valores ${cuenta(lista.valores)} · iconosYBotones ${cuenta(lista.iconosYBotones)} · estados ${cuenta(lista.estados)} · ritmo ${cuenta(lista.ritmo)} · piezas ${cuenta(lista.piezas)} pendientes. Escritos kit-pendientes.json y kit-migracion-plan.md.`)
}
process.exit(nuevos.length ? 1 : 0)
