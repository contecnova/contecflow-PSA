// Regla de ESLint (PENDIENTE 110, 22-12-2026): nada de `.toFixed()` en las pantallas.
//
// `toFixed` escribe siempre con punto decimal («35.8»): en castellano y en el resto de idiomas con coma la cifra sale
// mal y la guía de diseño (docs/GUIA_DE_DISENO.md, «Números») lo prohíbe. Se usa el formateador del idioma activo de
// utils/helpers: `fmtNumber(n, máx)`, `fmtFijo(n, dec)` (decimales fijos, p. ej. CPI «1,00»), `fmtPct(n, dec)`,
// `fmtHours`, `fmtCurrency`/`formatearMoneda` o `fmtBytes`.
//
// Excepción solo si el número no se ve (una ruta de un SVG, una clave técnica): desactivar la regla en esa línea con
// el motivo, `// eslint-disable-next-line contec/sin-tofixed-en-pantalla -- coordenadas del trazado SVG, no se ven`.
export default {
  meta: {
    type: 'problem',
    schema: [],
    messages: {
      tofixed: '`.toFixed()` pinta el número con punto en todos los idiomas: usa fmtNumber/fmtFijo/fmtPct/fmtHours de utils/helpers (idioma activo). Si el número no se ve, desactiva la regla en la línea con el motivo.',
    },
  },
  create(context) {
    return {
      CallExpression(node) {
        const c = node.callee
        if (c.type !== 'MemberExpression') return
        const nombre = c.computed ? (c.property.type === 'Literal' ? c.property.value : null) : c.property.name
        if (nombre === 'toFixed') context.report({ node, messageId: 'tofixed' })
      },
    }
  },
}
