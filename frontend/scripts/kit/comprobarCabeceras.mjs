// Comprobación de cabeceras de página (24-11-2026, paso 1 del programa de estabilidad de diseño).
// La usa scripts/kit_pendientes.mjs (sección `cabeceras` de kit-pendientes.json, cupo que solo baja).
//
// Dos reglas, contadas por fichero:
//   paginaSinCabecera  un `*Page.tsx` que no pinta `PageHeader` (ni `<Page>`, que lo lleva dentro). Toda pantalla
//                      del operador es `PageShell` + `PageHeader` (icono en caja, título, subtítulo, acciones a la
//                      derecha y «Exportar Excel» si aplica); dentro de Configuración o de una pestaña la cabecera se
//                      adapta sola (`PaginaIncrustada`, components/layout/incrustacion.ts). Las secciones del portal
//                      usan `PortalPageHeader` (también cuenta: su nombre contiene «PageHeader»). También cuenta la
//                      página que entrega su contenido entero a un componente que ya pinta `PageShell` + `PageHeader`
//                      (CON_CABECERA_PROPIA): la cabecera está, en ese componente, y no se repite.
//   h1AMano            un `<h1>` fuera del kit: el título de página lo pinta SOLO `PageHeader` (o `PortalPageHeader`
//                      en el portal). No cuentan los bloques de contenido de un documento (`heading1` de la wiki,
//                      del roadmap del portal…), que son texto del usuario, no cabeceras.
// Excepciones (no son pantallas del operador con menú): las de PANTALLAS_SUELTAS. Ver GUIA_DE_DISENO §7.1.
import fs from 'node:fs'
import path from 'node:path'

export const COMPROBACIONES_CABECERAS = ['paginaSinCabecera', 'h1AMano']

/** Pantallas sin menú ni barra (públicas, de acceso, de error o a pantalla completa): tienen su propia composición. */
export const PANTALLAS_SUELTAS = [
  'src/pages/LoginPage.tsx', // acceso
  'src/pages/ResetPasswordPage.tsx', // acceso
  'src/pages/AprobacionPorCorreoPage.tsx', // pública: aprobar desde el correo, sin sesión
  'src/pages/PortalPublicViewPage.tsx', // pública: enlace compartido de proyecto
  'src/pages/IntakeFormPage.tsx', // pública: formulario de entrada
  'src/pages/ForbiddenPage.tsx', // error 403 (estado centrado)
  'src/pages/NotFoundPage.tsx', // error 404 (estado centrado)
  'src/pages/CallPage.tsx', // llamada a pantalla completa
  'src/pages/portal-client/portalClientContext.tsx', // acceso al portal de clientes
  'src/pages/portal-client/RecuperarContrasena.tsx', // acceso al portal de clientes
]

/** Componentes que pintan ellos mismos `PageShell` + `PageHeader`: la página que los usa ya tiene cabecera. */
const CON_CABECERA_PROPIA = /<VisorDelManual[\s>/]/

/** Donde vive la cabecera estándar (operador y portal). */
const KIT = /^src\/(components\/ui\/|components\/layout\/PageHeader\.tsx$|pages\/portal-client\/PortalUI\.tsx$|__tests__\/)|\.test\.tsx?$/

function archivos(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) { if (e.name !== 'node_modules' && e.name !== '__tests__') archivos(p, salida) } else if (/\.tsx$/.test(e.name)) salida.push(p)
  }
  return salida
}

export function recuentoCabeceras(raiz) {
  const r = Object.fromEntries(COMPROBACIONES_CABECERAS.map((c) => [c, {}]))
  for (const f of archivos(path.join(raiz, 'src'))) {
    const rel = path.relative(raiz, f).split(path.sep).join('/')
    if (KIT.test(rel) || PANTALLAS_SUELTAS.includes(rel)) continue
    const texto = fs.readFileSync(f, 'utf8')
    if (/Page\.tsx$/.test(rel) && !/PageHeader|<Page[\s>/]/.test(texto) && !CON_CABECERA_PROPIA.test(texto)) r.paginaSinCabecera[rel] = 1
    for (const linea of texto.split('\n')) {
      // Bloques de contenido de un documento (`case 'heading1'`, `block.type === 'heading1'`): no son cabeceras.
      if (/<h1\b/.test(linea) && !/heading1/.test(linea)) r.h1AMano[rel] = (r.h1AMano[rel] || 0) + 1
    }
  }
  for (const c of COMPROBACIONES_CABECERAS) r[c] = Object.fromEntries(Object.entries(r[c]).sort(([a], [b]) => a.localeCompare(b)))
  return r
}
