// Reglas de ESLint de la migración al kit (16-11-2026, fase 1): fuera de
// src/components/ui no se pinta marcado propio para lo que el kit ya resuelve.
//
//   contec/sin-boton-nativo     <button>                       → Button / IconButton / Pulsable / Chip / Segmentado
//   contec/sin-tabla-propia     <table>                        → Tabla / TablaSimple
//   contec/sin-select-nativo    <select>                       → Select (suelto en barras y celdas)
//   contec/sin-casilla-suelta   <input type="checkbox|radio">  → Checkbox / Radio / Switch / GrupoDeOpciones
//   contec/sin-input-nativo    <input> de texto / <textarea>  → Input / Textarea / SearchInput
//   contec/sin-fieldset-propio  <fieldset> sin ds-grupo-opciones → GrupoDeOpciones
//   contec/sin-boton-de-icono-propio  <button>/<Pulsable>/<Button> con solo un icono de lucide
//                                     → IconButton (variante="caja" en tarjetas y filas; 23-11-2026)
//   contec/boton-de-fila-en-sm  <Button> sin `size` en una fila o tarjeta de una lista fuera de una zona `sm`
//                               → <AccionesDeFila> o size="sm" (30-11-2026)
//
// Excepciones temporales: la opción `pendientes` ({ 'src/x.tsx': n }) admite
// en ese fichero hasta n incumplimientos (los que tenía al crear la lista). Si
// el fichero tiene más, se marcan todos; un fichero que no está en la lista no
// admite ninguno. La lista vive en kit-pendientes.json y la regenera/encoge
// scripts/kit_pendientes.mjs. `raiz` es la carpeta respecto a la que van las
// rutas de la lista (la del frontend; por defecto, el cwd de ESLint).
import path from 'node:path'

const nombre = (node) => (node.name && node.name.type === 'JSXIdentifier' ? node.name.name : null)

function atributo(node, clave) {
  return node.attributes.find((a) => a.type === 'JSXAttribute' && a.name && a.name.name === clave)
}

/** Los textos literales que puede tomar el valor de un atributo. */
function literales(valor) {
  if (!valor) return []
  if (valor.type === 'Literal') return [String(valor.value)]
  if (valor.type === 'JSXExpressionContainer') return literalesDeExpresion(valor.expression)
  return []
}
function literalesDeExpresion(e) {
  if (!e) return []
  if (e.type === 'Literal') return [String(e.value)]
  if (e.type === 'TemplateLiteral') return e.quasis.map((q) => q.value.cooked ?? '')
  if (e.type === 'ConditionalExpression') return [...literalesDeExpresion(e.consequent), ...literalesDeExpresion(e.alternate)]
  if (e.type === 'LogicalExpression') return [...literalesDeExpresion(e.left), ...literalesDeExpresion(e.right)]
  return []
}

export const ESQUEMA = [{
  type: 'object',
  properties: {
    pendientes: { type: 'object', additionalProperties: { type: 'integer', minimum: 0 } },
    raiz: { type: 'string' },
  },
  additionalProperties: false,
}]

function rutaRelativa(context, raiz) {
  const base = raiz || context.cwd || process.cwd()
  return path.relative(base, context.filename).split(path.sep).join('/')
}

function crearRegla({ mensaje, detectar }) {
  return {
    meta: {
      type: 'problem',
      schema: ESQUEMA,
      messages: {
        prohibido: mensaje,
        excedido: `${mensaje} Este fichero está en kit-pendientes.json con {{permitidos}} pendientes y ahora tiene {{total}}: la lista solo puede encoger.`,
      },
    },
    create(context) {
      const opciones = context.options[0] || {}
      const permitidos = (opciones.pendientes || {})[rutaRelativa(context, opciones.raiz)] || 0
      const hallados = []
      return {
        JSXOpeningElement(node) { if (detectar(node, context)) hallados.push(node) },
        'Program:exit'() {
          if (hallados.length <= permitidos) return
          for (const node of hallados) {
            context.report({ node, messageId: permitidos ? 'excedido' : 'prohibido', data: { permitidos: String(permitidos), total: String(hallados.length) } })
          }
        },
      }
    },
  }
}

// 24-11-2026: también `month` (el `Input` del kit lo admite: `<Input label=… type="month" />`).
const TIPOS_DE_TEXTO = new Set(['', 'text', 'search', 'email', 'number', 'password', 'url', 'tel', 'month'])

// ── Botón de solo icono (23-11-2026) ─────────────────────────────────────────
// Los nombres locales que el fichero importa de lucide-react (por programa).
const iconosPorPrograma = new WeakMap()
function iconosImportados(context) {
  const ast = context.sourceCode.ast
  if (!iconosPorPrograma.has(ast)) {
    const nombres = new Set()
    for (const s of ast.body) {
      if (s.type !== 'ImportDeclaration' || s.source.value !== 'lucide-react') continue
      for (const e of s.specifiers) if (e.type === 'ImportSpecifier' || e.type === 'ImportDefaultSpecifier') nombres.add(e.local.name)
    }
    iconosPorPrograma.set(ast, nombres)
  }
  return iconosPorPrograma.get(ast)
}
/** ¿Es la expresión solo un icono de lucide (o un ternario/&& entre iconos)? */
function esIcono(e, iconos) {
  if (!e) return false
  if (e.type === 'JSXElement') {
    const n = e.openingElement.name
    return n.type === 'JSXIdentifier' && iconos.has(n.name)
  }
  if (e.type === 'ConditionalExpression') return esIcono(e.consequent, iconos) && esIcono(e.alternate, iconos)
  if (e.type === 'LogicalExpression') return esIcono(e.right, iconos)
  return false
}
/** <button>, <Pulsable> o <Button> cuyo único hijo es un icono de lucide, o
 *  <Button icon={…}> sin texto. */
export function esBotonDeSoloIcono(n, context) {
  const nom = nombre(n)
  if (nom !== 'button' && nom !== 'Pulsable' && nom !== 'Button') return false
  const hijos = n.selfClosing ? [] : n.parent.children.filter((h) => !(h.type === 'JSXText' && !h.value.trim())
    && !(h.type === 'JSXExpressionContainer' && h.expression.type === 'JSXEmptyExpression'))
  if (nom === 'Button' && hijos.length === 0 && atributo(n, 'icon')) return true
  const iconos = iconosImportados(context)
  if (!iconos.size || hijos.length !== 1) return false
  const h = hijos[0]
  return esIcono(h.type === 'JSXExpressionContainer' ? h.expression : h, iconos)
}

// ── Botón con texto de una fila o tarjeta (30-11-2026, punto 11 de diseño) ───
// GUIA §8.1.1: en filas de tabla, tarjetas de una lista y acciones de fila, el botón con texto es `sm` (32 px, el
// alto de IconButton caja). El kit lo pone en Tabla/TablaSimple/DataTable, `Section actions` y `AccionesDeFila`;
// fuera de esas zonas, un Button sin `size` sale `md` (38 px). Una tarjeta suelta (también la compacta) que lleva un
// formulario no es una fila: su botón va en `md`, como los campos.
const BOTONES_CON_TEXTO = new Set(['Button', 'PortalButton', 'EnlaceBoton'])
/** Piezas del kit que ponen `sm` a los botones de dentro. */
const ZONAS_SM = new Set(['Tabla', 'TablaSimple', 'DataTable', 'Table', 'AccionesDeFila'])
/** Piezas que vuelven a `md` (diálogos): una fila por debajo de ellas sigue contando. */
const ZONAS_MD = new Set(['Modal', 'PortalModal', 'Drawer'])
/** Campos del kit (y nativos): un botón junto a ellos va en `md`, su mismo alto. */
const CAMPOS = /^(Input|Textarea|DateInput|SearchInput|CampoFecha|SelectorDeFecha|SelectorDePeriodo|SelectorDeContexto|FormField|input|select|textarea)$|Select$/
/** Componentes que pintan una fila o una tarjeta de una lista (por su nombre). */
export const COMPONENTE_DE_FILA = /^(Fila|Tarjeta|Item)[A-Z]|(Fila|Row|Item|Card|Tarjeta)$/
const RE_CLASE_DE_FILA = /(?<![\w-])ui-acciones(?![\w-])/
/** Componentes del fichero que se pintan una vez por elemento de una lista (dentro de un `.map` o de un `<li>`). */
const filasPorPrograma = new WeakMap()
function componentesDeFila(context) {
  const ast = context.sourceCode.ast
  if (filasPorPrograma.has(ast)) return filasPorPrograma.get(ast)
  const nombres = new Set()
  const visitar = (n, enFila) => {
    if (!n || typeof n.type !== 'string') return
    if (n.type === 'CallExpression' && n.callee.type === 'MemberExpression' && n.callee.property && n.callee.property.name === 'map'
      && n.arguments[0] && /Function/.test(n.arguments[0].type)) {
      visitar(n.callee, enFila)
      visitar(n.arguments[0], true)
      return
    }
    if (n.type === 'JSXElement' && nombre(n.openingElement) === 'li') enFila = true
    if (enFila && n.type === 'JSXOpeningElement') { const x = nombre(n); if (x && /^[A-Z]/.test(x)) nombres.add(x) }
    for (const k of Object.keys(n)) {
      if (k === 'parent' || k === 'loc' || k === 'range' || k === 'tokens' || k === 'comments') continue
      const v = n[k]
      if (Array.isArray(v)) v.forEach((x) => visitar(x, enFila)); else if (v && typeof v.type === 'string') visitar(v, enFila)
    }
  }
  visitar(ast, false)
  filasPorPrograma.set(ast, nombres)
  return nombres
}
function textoDe(n, clave, context) {
  const a = atributo(n, clave)
  if (!a) return ''
  return a.value ? context.sourceCode.getText(a.value) : 'true'
}

/** ¿Es un Button/PortalButton/EnlaceBoton sin `size` dentro de una fila (li, `.map`, componente de fila o
 *  `.ui-acciones`) que ninguna pieza del kit pone en `sm`? No cuenta junto a campos (va en `md`) ni en la cabecera
 *  de página, el pie de un diálogo o un estado vacío. */
export function esBotonDeFilaSinSm(n, context) {
  if (!BOTONES_CON_TEXTO.has(nombre(n)) || atributo(n, 'size')) return false
  // `variant="link"` no tiene caja ni alto: es texto en el acento, va con la letra de su línea.
  if (/^['"]link['"]$/.test(textoDe(n, 'variant', context))) return false
  const el = n.parent
  // Formulario: un campo en el mismo contenedor o en el de arriba (campos + fila de botones de guardar).
  const elementoPadre = (x) => {
    let pe = x.parent
    while (pe && pe.type !== 'JSXElement' && pe.type !== 'JSXAttribute' && !/Function/.test(pe.type)) pe = pe.parent
    return pe && pe.type === 'JSXElement' ? pe : null
  }
  const conCampos = (x) => x && x.children.some((h) => h.type === 'JSXElement' && CAMPOS.test(nombre(h.openingElement) || ''))
  const pe = elementoPadre(el)
  if (conCampos(pe) || (pe && conCampos(elementoPadre(pe)))) return false
  let fila = false
  // Elementos entre el botón y el `.map`/componente: si el botón ES el elemento repetido (opciones, formatos,
  // botones de una barra), es un grupo de botones, no una fila.
  let envueltos = 0
  let exterior = null
  // Una tarjeta repetida que lleva un formulario (campos dentro) no es una fila: su botón de guardar va en `md`.
  const tieneCampos = (x) => {
    if (!x || typeof x.type !== 'string') return false
    if (x.type === 'JSXOpeningElement') return CAMPOS.test(nombre(x) || '')
    if (x.type === 'JSXElement' && ZONAS_MD.has(nombre(x.openingElement) || '')) return false // el diálogo de editar no cuenta
    for (const k of Object.keys(x)) {
      if (k === 'parent' || k === 'loc' || k === 'range') continue
      const v = x[k]
      if (Array.isArray(v) ? v.some(tieneCampos) : (v && typeof v.type === 'string' && tieneCampos(v))) return true
    }
    return false
  }
  const esFila = (raiz) => !tieneCampos(raiz)
  for (let p = el.parent; p; p = p.parent) {
    if (p.type === 'JSXAttribute') {
      const a = p.name && p.name.name
      const tag = nombre(p.parent) || ''
      if (a === 'actions' && tag === 'Section') return false
      if (a === 'footer' || a === 'vacio' || (a === 'action' && tag === 'EmptyState') || (a === 'actions' && /^(PageHeader|PortalPageHeader|Page)$/.test(tag))) return false
    }
    if (p.type === 'JSXElement') {
      const o = p.openingElement
      const tag = nombre(o) || ''
      if (ZONAS_SM.has(tag) || tag === 'EmptyState' || tag === 'PieDeModal') return false
      if (tag === 'ZonaDeBotones') return /['"]sm['"]/.test(textoDe(o, 'tamano', context)) ? false : fila
      if (ZONAS_MD.has(tag)) return fila
      if (RE_CLASE_DE_FILA.test(textoDe(o, 'className', context)) || (/^(li|tr|td)$/.test(tag) && esFila(p))) fila = true
      envueltos++
      exterior = p
    }
    if (/Function/.test(p.type) && p.parent && p.parent.type === 'CallExpression' && p.parent.arguments[0] === p
      && p.parent.callee.type === 'MemberExpression' && p.parent.callee.property && p.parent.callee.property.name === 'map'
      && envueltos > 0 && esFila(exterior)) fila = true
    if ((p.type === 'FunctionDeclaration' || p.type === 'VariableDeclarator') && p.id && p.id.type === 'Identifier'
      && (COMPONENTE_DE_FILA.test(p.id.name) || componentesDeFila(context).has(p.id.name)) && envueltos > 0 && esFila(exterior)) fila = true
  }
  return fila
}

export const reglasDelKit = {
  'boton-de-fila-en-sm': crearRegla({
    mensaje: 'Botón con texto en una fila, tarjeta de una lista o acciones de fila sin tamaño `sm`: pon las acciones en <AccionesDeFila> o `size="sm"`. Junto a campos, en la cabecera de página, en el pie de un diálogo y en un estado vacío va `md` (GUIA §8.1.1).',
    detectar: esBotonDeFilaSinSm,
  }),
  'sin-boton-nativo': crearRegla({
    mensaje: '<button> propio: usa Button (variant primary/secondary/ghost/danger/link), IconButton, Chip, Segmentado o Pulsable del kit (components/ui).',
    detectar: (n) => nombre(n) === 'button',
  }),
  'sin-boton-de-icono-propio': crearRegla({
    mensaje: 'Botón de solo icono hecho a mano (<button>, <Pulsable> o <Button> con un icono de lucide como único hijo): usa IconButton del kit; en tarjetas y filas, <IconButton variante="caja" tono="neutro|peligro|acento" ariaLabel="…"> dentro de .ui-acciones (cuadrado de alto fijo, no se estira).',
    detectar: esBotonDeSoloIcono,
  }),
  'sin-tabla-propia': crearRegla({
    mensaje: '<table> propia: usa Tabla (columnas declarativas) o TablaSimple (marcado libre con el estilo contecflow-table) del kit.',
    detectar: (n) => nombre(n) === 'table',
  }),
  'sin-select-nativo': crearRegla({
    mensaje: '<select> nativo: usa Select del kit (con `suelto` en barras de filtros y celdas; las <option> van como `options` o hijos).',
    detectar: (n) => nombre(n) === 'select',
  }),
  'sin-casilla-suelta': crearRegla({
    mensaje: '<input type="checkbox|radio"> suelto: usa Checkbox, Radio, Switch o GrupoDeOpciones del kit.',
    detectar: (n) => nombre(n) === 'input' && literales(atributo(n, 'type')?.value).some((v) => /^(checkbox|radio)$/.test(v.trim())),
  }),
  'sin-input-nativo': crearRegla({
    mensaje: '<input>/<textarea> nativo de texto: usa Input/Textarea del kit (components/ui) o SearchInput para buscadores; no se pintan campos a mano.',
    detectar: (n) => {
      const nom = nombre(n)
      if (nom === 'textarea') return true
      if (nom !== 'input') return false
      const attr = atributo(n, 'type')
      if (!attr) return true
      const tipos = literales(attr.value).map((v) => v.trim().toLowerCase())
      if (tipos.length === 0) return true // type dinámico: se asume texto
      return tipos.some((v) => TIPOS_DE_TEXTO.has(v))
    },
  }),
  'sin-fieldset-propio': crearRegla({
    mensaje: '<fieldset> sin la clase ds-grupo-opciones: usa GrupoDeOpciones del kit (o la clase ds-grupo-opciones con su <legend>).',
    detectar: (n, context) => {
      if (nombre(n) !== 'fieldset') return false
      const clase = atributo(n, 'className')
      return !clase || !clase.value || !context.sourceCode.getText(clase.value).includes('ds-grupo-opciones')
    },
  }),
}

/** Donde no se aplican: el propio kit y las pruebas. */
export const IGNORADOS_KIT = ['src/components/ui/**', 'src/**/__tests__/**', 'src/**/*.test.{js,jsx,ts,tsx}']

export const NOMBRES_DE_REGLAS = Object.keys(reglasDelKit).map((r) => `contec/${r}`)

export default reglasDelKit
