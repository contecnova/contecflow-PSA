// Comprobación de campos de la migración al kit (24-11-2026). La usa scripts/kit_pendientes.mjs
// (sección `campos` de kit-pendientes.json, con cupo que solo puede bajar).
//
// Dos reglas, contadas por fichero:
//   campoConEtiquetaPropia   un <label> (o un <span>/<div>/<p> con clase de etiqueta que no sea la del kit)
//                            junto a un Select/Input/Textarea/CampoFecha/DateInput/SelectRico/Buscador/…
//                            del kit, o un <label> que lo envuelve. El campo con etiqueta se escribe SIEMPRE
//                            con la prop del componente del kit: `<Select label=… />`, `<Input label=… />`…
//                            (etiqueta `uiinde-estiloetiqueta`, alto `--alto-control`, ancho de desplegable
//                            estándar `--ancho-min-desplegable`). Nunca label + control sueltos con clases propias.
//                            PENDIENTE 55 [A4] (09-12-2026): también un <label htmlFor=…> con clase propia que apunta al
//                            `id` de un control del kit aunque no sean hermanos (etiqueta en una fila con un enlace o un
//                            botón al lado). Medido: 16 con clase propia (11 sin mayúsculas, peso 600/700 y hasta otro
//                            color), pasadas a la etiqueta del kit; las de `uiinde-estiloetiqueta` o `ds-field__label` valen.
//   selectorDeContextoAMano  un Select/ProjectSelect/ClientSelect de contexto de la pantalla (proyecto, cliente,
//                            sprint, unidad…) fuera de <SelectorDeContexto>, que es el único patrón permitido
//                            (tarjeta + etiqueta del kit + desplegable de ancho estándar). Los selectores de
//                            formularios en un Modal/Drawer/FormField no cuentan.
//                            PENDIENTE 94 (21-12-2026): el nombre del valor admite prefijos y sufijos (`jiraProject`,
//                            `projectFilter`, `churnClientId`, `project_id`). No cuentan, por ser campos y no contexto:
//                            una unidad de medida con opciones fijas (`unidad` minutos/horas), el campo de una fila de
//                            lista (`fila.cliente` dentro de `.map`), el campo de un objeto de formulario o de filtros
//                            (`form.project_id` cuyo `onChange` escribe esa clave) y un filtro con opción «todos» dentro de
//                            `BarraDeFiltros`/`FiltrosDeLista` (o de una constante JSX que se pinta en ella). Ya no exime
//                            cualquier `role="group"`.
import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'

export const COMPROBACIONES_CAMPOS = ['campoConEtiquetaPropia', 'selectorDeContextoAMano']

const K = ts.SyntaxKind
const CONTROLES = new Set([
  'Select', 'Input', 'Textarea', 'SelectRico', 'DateInput', 'CampoFecha', 'ClientSelect', 'UserSelect', 'ProjectSelect',
  'SprintSelect', 'EpicSelect', 'Buscador', 'SelectorDePeriodo', 'CampoRangoDeFechas',
])
const DE_CONTEXTO = new Set(['Select', 'ProjectSelect', 'ClientSelect'])
const RE_CLASE_DEL_KIT = /uiinde-estiloetiqueta|ds-field__label/
const RE_CLASE_ETIQUETA = /(^|[\s_-])(label|lbl|etiqueta|ls)([\s_-]|$)|__label|\{\s*(ls|LS|labelStyle)\s*\}/i
// PENDIENTE 94 (21-12-2026): el nombre del valor puede llevar delante cualquier palabra (`selectedProject`, `jiraProject`,
// `churnClientId`, `cargoProyecto`) y detrás un sufijo de selección (`Id`, `_id`, `Filter`, `Filtro`, `Push`…), con o sin
// guion bajo (`project_id`). `unit`/`unidad` es ambiguo: solo es contexto (unidad organizativa) cuando sus opciones salen de
// datos (`unidades.map(…)`); una unidad de medida (minutos/horas, días/horas) tiene opciones fijas escritas en el código.
const RE_VALOR_DE_CONTEXTO = /^(?:[a-z][a-z0-9]*_?)??(project|proyecto|client|cliente|sprint|unit|unidad)(?:_?(id|filter|filtro|push|elegido|elegida|seleccionado|actual))?$/i
const RE_UNIDAD = /(unit|unidad)(?:_?(id|filter|filtro|push|elegido|elegida|seleccionado|actual))?$/i
// 24-11-2026: también un diálogo propio (`role="dialog"`, p. ej. la ficha flotante de una reserva): es un formulario.
// PENDIENTE 94 (21-12-2026): ya no vale cualquier `role="group"` (eximía todo lo de dentro); lo que lo justificaba, las
// filas de una lista que se editan (asignaciones del SSO), se reconoce por el valor: `fila.campo` donde `fila` es el
// parámetro del `.map(…)` que pinta la fila. Eso es un campo de la fila, no el contexto de la pantalla.
const CONTENEDORES_DE_FORMULARIO = new Set(['Modal', 'Drawer', 'FormField', 'SelectorDeContexto', 'form', 'dialog'])
const DEL_KIT_O_FUERA = /^src\/(components\/ui\/|__tests__\/)|\.test\.tsx$/

const nombre = (n) => (n.openingElement || n).tagName.getText()
const esElemento = (n) => n.kind === K.JsxElement || n.kind === K.JsxSelfClosingElement
const hijos = (n) => n.children.filter((c) => !(c.kind === K.JsxText && !c.text.trim()))
const atributos = (n) => (n.openingElement || n).attributes.properties
const atributo = (n, nom) => atributos(n).find((a) => a.name && a.name.getText() === nom)
const claseDe = (n) => {
  const a = atributo(n, 'className')
  return a && a.initializer ? a.initializer.getText() : ''
}

function archivos(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules') archivos(p, salida) } else if (/\.tsx$/.test(e.name)) salida.push(p)
  }
  return salida
}

/** Hijos del elemento que son controles del kit (a cualquier profundidad de un solo nivel de envoltorio). */
function contieneControl(n) {
  return hijos(n).some((c) => esElemento(c) && CONTROLES.has(nombre(c)))
}
/** Opciones escritas en el código (`<option value="minutes">`, `(['dias', 'horas'] as const).map(…)`, `options={[…]}`), no de datos. */
function opcionesFijas(n) {
  const op = atributo(n, 'options')
  if (op && op.initializer) {
    const e = op.initializer.kind === K.JsxExpression ? op.initializer.expression : op.initializer
    return e.kind === K.ArrayLiteralExpression && !/\.map\(/.test(e.getText())
  }
  const texto = n.kind === K.JsxElement ? n.children.map((c) => c.getText()).join('') : ''
  return [...texto.matchAll(/(\S{0,12})\.map\(/g)].every((m) => /(\]|const\))$/.test(m[1]))
}
/** `fila.campo` donde `fila` es el parámetro de la función que se pasa a un `.map(…)`: un campo de una fila de lista. */
function campoDeFila(expr) {
  if (!expr || expr.kind !== K.PropertyAccessExpression || expr.expression.kind !== K.Identifier) return false
  const base = expr.expression.getText()
  for (let p = expr.parent; p; p = p.parent) {
    if ((p.kind === K.ArrowFunction || p.kind === K.FunctionExpression) && p.parameters.some((x) => x.name.getText() === base)) {
      const llamada = p.parent
      return !!llamada && llamada.kind === K.CallExpression && /\.map$/.test(llamada.expression.getText())
    }
  }
  return false
}
/** `obj.campo` cuyo `onChange` escribe esa misma clave en el objeto (`setForm({ ...form, project_id })`, `set('project_id')`,
 *  `poner({ project_id })`): es un campo de un formulario o de un objeto de filtros, no un estado de contexto suelto. */
function campoDeObjeto(n, expr) {
  if (!expr || expr.kind !== K.PropertyAccessExpression) return false
  const cambio = atributo(n, 'onChange')?.initializer?.getText() ?? ''
  const clave = expr.name.getText()
  return new RegExp(`(^|[^\\w.])${clave}\\s*[:,}]|\\(\\s*['"]${clave}['"]\\s*\\)`).test(cambio)
}
/** Filtro de una lista: con opción «todos» (`<option value="">` o `placeholder` con texto) dentro de la barra de filtros
 *  del kit (`BarraDeFiltros`/`FiltrosDeLista`), directamente o en una constante JSX que se pinta dentro de ella. */
const BARRAS_DE_FILTROS = ['BarraDeFiltros', 'FiltrosDeLista']
function filtroDeLista(n, ancestros, texto) {
  const ph = atributo(n, 'placeholder')
  const conTodos = (ph && ph.initializer && ph.initializer.getText() !== '{false}') || /<option\s+value=(""|\{''\})/.test(n.getText())
  if (!conTodos) return false
  if (ancestros.some((x) => BARRAS_DE_FILTROS.includes(x))) return true
  for (let p = n.parent; p; p = p.parent) {
    if (p.kind === K.VariableDeclaration) {
      const v = p.name.getText()
      return new RegExp(`<(${BARRAS_DE_FILTROS.join('|')})\\b[^>]*>\\s*\\{${v}\\}`).test(texto)
    }
  }
  return false
}
function contieneCasilla(n) {
  const re = /<(Checkbox|Radio|Switch|GrupoDeOpciones)\b|type="(checkbox|radio|file)"/
  return re.test(n.getText())
}

export function recuentoCampos(raiz, detalle = false) {
  const r = Object.fromEntries(COMPROBACIONES_CAMPOS.map((c) => [c, {}]))
  for (const f of archivos(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (DEL_KIT_O_FUERA.test(rel)) continue
    const texto = fs.readFileSync(f, 'utf8')
    const sf = ts.createSourceFile(f, texto, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
    const suma = (regla, n) => { if (detalle) (r[regla][rel] ??= []).push(sf.getLineAndCharacterOfPosition(n.getStart()).line + 1); else r[regla][rel] = (r[regla][rel] || 0) + 1 }
    // Ids de los controles del kit del fichero (texto del inicializador: literal o plantilla) y etiquetas ya contadas.
    const idsDeControles = new Set()
    const contadas = new Set()
    const recoger = (n) => {
      if (esElemento(n) && CONTROLES.has(nombre(n))) {
        const id = atributo(n, 'id')
        if (id && id.initializer) idsDeControles.add(id.initializer.getText())
      }
      ts.forEachChild(n, recoger)
    }
    recoger(sf)
    const visitar = (n, ancestros) => {
      if (n.kind === K.JsxElement || n.kind === K.JsxFragment) {
        const k = hijos(n)
        for (let i = 0; i < k.length; i++) {
          const a = k[i]
          if (a.kind !== K.JsxElement) continue
          const ta = nombre(a)
          const clase = claseDe(a)
          if (RE_CLASE_DEL_KIT.test(clase)) continue
          if (ta === 'label') {
            if (contieneCasilla(a)) continue
            const b = k[i + 1]
            // Un <label> que envuelve su propio control nativo (input/select/textarea) no es la etiqueta del hermano.
            if (!contieneControl(a) && /<(input|select|textarea)\b/.test(a.getText())) continue
            if (contieneControl(a) || (b && esElemento(b) && CONTROLES.has(nombre(b)))) { suma('campoConEtiquetaPropia', a); contadas.add(a) }
          } else if ((ta === 'span' || ta === 'div' || ta === 'p') && RE_CLASE_ETIQUETA.test(clase)) {
            // Una etiqueta es solo texto: con un icono u otro componente dentro es una marca (chip), no una etiqueta.
            if (hijos(a).some((c) => esElemento(c))) continue
            const b = k[i + 1]
            if (b && esElemento(b) && CONTROLES.has(nombre(b))) suma('campoConEtiquetaPropia', a)
          }
        }
      }
      if (n.kind === K.JsxElement && nombre(n) === 'label' && !contadas.has(n) && !RE_CLASE_DEL_KIT.test(claseDe(n))) {
        const para = atributo(n, 'htmlFor')
        if (para && para.initializer && idsDeControles.has(para.initializer.getText())) suma('campoConEtiquetaPropia', n)
      }
      if (esElemento(n) && DE_CONTEXTO.has(nombre(n))) {
        const v = atributo(n, 'value')
        const expr = v && v.initializer && v.initializer.kind === K.JsxExpression ? v.initializer.expression : null
        const ident = expr && (expr.kind === K.Identifier ? expr.getText() : expr.kind === K.PropertyAccessExpression ? expr.name.getText() : '')
        if (ident && RE_VALOR_DE_CONTEXTO.test(ident) && !ancestros.some((x) => CONTENEDORES_DE_FORMULARIO.has(x))
          && !(RE_UNIDAD.test(ident) && opcionesFijas(n)) && !campoDeFila(expr) && !campoDeObjeto(n, expr)
          && !filtroDeLista(n, ancestros, texto)) suma('selectorDeContextoAMano', n)
      }
      const nom = esElemento(n) || n.kind === K.JsxElement ? nombre(n) : null
      const rol = esElemento(n) ? atributo(n, 'role')?.initializer?.getText() : null
      const sig = nom ? [...ancestros, nom, ...(rol === '"dialog"' ? ['dialog'] : [])] : ancestros
      ts.forEachChild(n, (c) => visitar(c, sig))
    }
    visitar(sf, [])
  }
  for (const c of COMPROBACIONES_CAMPOS) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
