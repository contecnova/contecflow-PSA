// Gestor documental, F3 (30-11-2026; docs/DOCUMENTOS.md §25): pantallas de Documentos.
// Ruta por permiso, sección de Configuración, piezas puras (árbol, rutas, filtros, metadatos, citas),
// que «Preguntar a los documentos» use las piezas comunes del chat y la vigile `comprobarChatUnico`,
// que las fichas usen el mismo explorador, i18n es/en/zh y kit. Escrito sin ejecutar (prueba general).
// F4 (30-11-2026): papelera de carpetas, restaurar con destino, valorar respuestas, salud del índice,
// grupo Documentos en /search, citas pulsables en Nexus, marca de agua y «Incluir en el índice» del cuaderno.
import { describe, it, expect } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { puedeAbrir, rutaDeclarada } from '../permisos/navegacion'
import type { Capacidad } from '../permisos/capacidades'
import { SECCIONES_DE_AJUSTES } from '../pages/settings/catalogoDeAjustes'
import { construirArbol, opcionesDeCarpeta, rutasLegibles, textoEnIdioma, claseDeFichero, sitioDeCita, etiquetaFuente } from '../components/documentos/comun'
import { faltanObligatorios, limpiarMetadatos } from '../components/documentos/FormularioDeMetadatos'
import { estadoDeDocumento, filtrarDocumentos } from '../components/documentos/ExploradorDeDocumentos'
import { textoDeCita } from '../components/documentos/PreguntarALosDocumentos'
import { codigoDelError, FUENTES_DEL_INDICE } from '../services/api/documentosGestor'
import type { Carpeta, Cita, DocumentoGestorEnLista, TipoDocumental } from '../services/api/documentosGestor'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')

const carpeta = (id: string, nombre: string, ruta: string, padre: string | null, extra: Partial<Carpeta> = {}): Carpeta => ({
  id, nombre, ruta, padre_id: padre, profundidad: ruta.split('/').filter(Boolean).length - 1, entidad: null, entidad_id: null,
  tipo_por_defecto_id: null, clasificacion: null, retencion_dias: null, hereda_permisos: true, protegida: false,
  clasificacion_efectiva: 'interno', retencion_efectiva: null, mi_nivel: null, eliminado_en: null, ...extra,
})

const CARPETAS: Carpeta[] = [
  carpeta('r', 'Documentos', '/r/', null, { protegida: true }),
  carpeta('p', 'Proyectos', '/r/p/', 'r', { protegida: true }),
  carpeta('a', 'Alfa', '/r/p/a/', 'p'),
  carpeta('b', 'beta', '/r/b/', 'r', { hereda_permisos: false }),
  // Camino visible sin su padre: queda arriba.
  carpeta('h', 'Huérfana', '/x/h/', 'x'),
]

const doc = (id: string, extra: Partial<DocumentoGestorEnLista> = {}): DocumentoGestorEnLista => ({
  id, title: `Doc ${id}`, category: 'other', is_archived: false, requires_approval: false, approval_status: 'approved',
  created_by_name: 'Ana', created_at: '2026-11-30T10:00:00', latest_version: null, checkout: null, tags: [], version_count: 1,
  ...extra,
} as DocumentoGestorEnLista)

describe('ruta y permisos', () => {
  it('/documents pide documentos.ver (la capacidad de la API del gestor)', () => {
    expect(rutaDeclarada('/documents')?.capacidad).toBe('documentos.ver')
    const sinCapacidad = (() => false) as (c: Capacidad) => boolean
    expect(puedeAbrir('/documents', sinCapacidad)).toBe(false)
  })
  it('Configuración › Documentos existe, en «empresa», con documentos.gestionar y el componente del gestor', () => {
    const s = SECCIONES_DE_AJUSTES.find(x => x.id === 'documentos')
    expect(s?.grupo).toBe('empresa')
    expect(s?.capacidad).toBe('documentos.gestionar')
    expect(leer('pages/settings/catalogoDeAjustes.tsx')).toMatch(/components\/documentos\/ConfigDocumentos/)
  })
})

describe('árbol y rutas de carpeta', () => {
  it('construye el árbol ordenado y deja arriba lo que llega sin su padre', () => {
    const arbol = construirArbol(CARPETAS)
    expect(arbol.map(n => n.id).sort()).toEqual(['h', 'r'])
    const raizNodo = arbol.find(n => n.id === 'r')!
    expect(raizNodo.hijas.map(n => n.nombre)).toEqual(['beta', 'Proyectos'])
    expect(raizNodo.hijas.find(n => n.id === 'p')!.hijas.map(n => n.id)).toEqual(['a'])
  })
  it('ruta legible por nombres', () => {
    expect(rutasLegibles(CARPETAS).get('a')).toBe('Documentos / Proyectos / Alfa')
  })
  it('al mover una carpeta, ni ella ni su rama pueden ser destino', () => {
    const ids = opcionesDeCarpeta(CARPETAS, 'p').map(o => o.value)
    expect(ids).not.toContain('p')
    expect(ids).not.toContain('a')
    expect(ids).toContain('b')
  })
})

describe('filtros del explorador', () => {
  const docs = [
    doc('1', { tipo_id: 't1', clasificacion_efectiva: 'confidencial', latest_version: { estado: 'vigente' } as never, tags: ['iso'] }),
    doc('2', { tipo_id: 't2', clasificacion_efectiva: 'interno', latest_version: { estado: 'borrador' } as never }),
    doc('3', { version_vigente: 2 }),
  ]
  it('el estado es el de la última versión (o vigente si tiene una)', () => {
    expect(estadoDeDocumento(docs[0])).toBe('vigente')
    expect(estadoDeDocumento(docs[2])).toBe('vigente')
    expect(estadoDeDocumento(doc('4'))).toBeNull()
  })
  it('filtra por tipo, clasificación efectiva, estado, etiquetas y texto', () => {
    expect(filtrarDocumentos(docs, { tipo: 't2' }).map(d => d.id)).toEqual(['2'])
    expect(filtrarDocumentos(docs, { clasificacion: 'confidencial' }).map(d => d.id)).toEqual(['1'])
    expect(filtrarDocumentos(docs, { estado: 'borrador' }).map(d => d.id)).toEqual(['2'])
    expect(filtrarDocumentos(docs, { etiquetas: ['iso'] }).map(d => d.id)).toEqual(['1'])
    expect(filtrarDocumentos(docs, { texto: 'doc 3' }).map(d => d.id)).toEqual(['3'])
    expect(filtrarDocumentos(docs, {})).toHaveLength(3)
  })
})

describe('metadatos generados desde el tipo', () => {
  const tipo = {
    id: 't', clave: 'contrato', nombres: { es: 'Contrato', en: 'Contract', zh: '合同' }, descripciones: {},
    campos: [
      { clave: 'importe', tipo: 'numero', obligatorio: true, etiquetas: { es: 'Importe', en: 'Amount', zh: '金额' } },
      { clave: 'firmado', tipo: 'booleano', obligatorio: true, etiquetas: { es: 'Firmado', en: 'Signed', zh: '已签' } },
      { clave: 'nota', tipo: 'texto', etiquetas: { es: 'Nota', en: 'Note', zh: '备注' } },
    ],
  } as unknown as TipoDocumental
  it('quita lo vacío y convierte los números', () => {
    expect(limpiarMetadatos({ importe: '12.5', nota: '', otro: 'x' }, tipo)).toEqual({ importe: 12.5 })
  })
  it('marca los obligatorios que faltan (un sí/no no falta nunca)', () => {
    expect(faltanObligatorios({}, tipo)).toEqual(['importe'])
    expect(faltanObligatorios({ importe: 3 }, tipo)).toEqual([])
  })
  it('el nombre sale en el idioma activo y cae al español', () => {
    expect(textoEnIdioma(tipo.nombres, 'zh')).toBe('合同')
    expect(textoEnIdioma({ es: 'Contrato' }, 'en')).toBe('Contrato')
  })
  it('el formulario no tiene campos escritos a mano: los pinta desde `tipo.campos`', () => {
    const s = leer('components/documentos/FormularioDeMetadatos.tsx')
    expect(s).toMatch(/tipo\?\.campos/)
    expect(s).not.toMatch(/'importe'|'contrato'/)
  })
})

describe('citas', () => {
  const t = (k: string, p?: Record<string, unknown>) => `${k}${p ? JSON.stringify(p) : ''}`
  it('la cita dice documento, versión, página y párrafo', () => {
    const c = { n: 2, titulo: 'Manual', version: 3, pagina: 7, parrafo: 4, hoja: null } as unknown as Cita
    const s = textoDeCita(t, c)
    expect(s).toContain('[2] Manual (v3)')
    expect(s).toContain('documentos.cita_pagina{"n":7}')
    expect(s).toContain('documentos.cita_parrafo{"n":4}')
  })
  it('la página abre la cita del índice (`?doc=…&pagina=…&parrafo=…`) en la página citada', () => {
    const s = leer('pages/DocumentsPage.tsx')
    expect(s).toMatch(/params\.get\('doc'\)/)
    expect(s).toMatch(/params\.get\('pagina'\)/)
    expect(s).toMatch(/params\.get\('parrafo'\)/)
    expect(leer('components/documentos/FichaDeDocumento.tsx')).toMatch(/#page=\$\{destino\.pagina\}/)
  })
  it('clase de fichero por tipo MIME o extensión', () => {
    expect(claseDeFichero('application/pdf', 'x')).toBe('pdf')
    expect(claseDeFichero(null, 'a.xlsx')).toBe('hoja')
    expect(claseDeFichero('image/png', 'a')).toBe('imagen')
  })
})

describe('«Preguntar a los documentos» usa las piezas comunes del chat', () => {
  const rel = 'components/documentos/PreguntarALosDocumentos.tsx'
  const texto = leer(rel)
  it('importa de components/chat y pinta con FilaDeMensaje y EditorDeChat', () => {
    expect(texto).toMatch(/from '\.\.\/chat'/)
    expect(texto).toMatch(/<FilaDeMensaje\b/)
    expect(texto).toMatch(/<EditorDeChat\b/)
    expect(texto).toMatch(/<PantallaDeChat\b/)
  })
  it('cada FilaDeMensaje dice si es propia o del asistente', () => {
    for (const m of texto.matchAll(/<FilaDeMensaje\b/g)) {
      expect(texto.slice(m.index, (m.index ?? 0) + 400)).toMatch(/\bpropio\b|\besBot\b/)
    }
  })
  it('el vigilante comprobarChatUnico lo vigila', () => {
    expect(fs.readFileSync(path.resolve(raiz, '../scripts/kit_pendientes.mjs'), 'utf8')).toContain(`'src/${rel}'`)
  })
})

describe('un solo explorador en todas partes', () => {
  it('proyecto, cliente, ticket y tarea usan DocumentosDeFicha (el mismo componente)', () => {
    for (const [f, entidad] of [
      ['pages/ProjectDetailPage.tsx', 'project'], ['pages/proyectos/DetalleDeProyecto.tsx', 'project'],
      ['pages/ClientsPage.tsx', 'client'], ['pages/service-desk/TicketDetail.tsx', 'ticket'], ['pages/tareas/DetalleDeTarea.tsx', 'task'],
    ]) {
      const s = leer(f)
      expect(s, f).toMatch(new RegExp(`<DocumentosDeFicha entidad="${entidad}"`))
      expect(s, f).not.toMatch(/DocumentsPanel/)
    }
    expect(fs.existsSync(path.join(raiz, 'components/DocumentsPanel.tsx'))).toBe(false)
  })
  it('la página es PageShell + PageHeader y usa el explorador, la papelera y el panel de preguntas', () => {
    const s = leer('pages/DocumentsPage.tsx')
    expect(s).toMatch(/<PageShell>/)
    expect(s).toMatch(/<PageHeader\b/)
    for (const c of ['ExploradorDeDocumentos', 'PapeleraDeDocumentos', 'PreguntarALosDocumentos']) expect(s).toContain(`<${c}`)
  })
  it('las pantallas del gestor solo usan piezas del kit: sin <table>, <select>, <button> ni emojis', () => {
    const dir = path.join(raiz, 'components/documentos')
    for (const f of fs.readdirSync(dir).filter(x => x.endsWith('.tsx'))) {
      const s = fs.readFileSync(path.join(dir, f), 'utf8')
      expect(s, f).not.toMatch(/<table\b|<select\b|<button\b|<h1\b/)
      expect(s, f).not.toMatch(/\p{Extended_Pictographic}/u)
    }
  })
  it('la aprobación respeta la segregación de funciones: quien subió la versión no la decide', () => {
    const s = leer('components/documentos/PestanaVersiones.tsx')
    expect(s).toMatch(/uploader_id === miId/)
    expect(s).toMatch(/disabled=\{esMia\(v\)/)
  })
})

describe('i18n del bloque documentos', () => {
  const grupo = (d: unknown) => (d as Record<string, Record<string, string>>).documentos
  it('las mismas claves en es, en y zh, traducidas y con las mismas variables', () => {
    const claves = Object.keys(grupo(es)).sort()
    expect(claves.length).toBeGreaterThan(300)
    expect(Object.keys(grupo(en)).sort()).toEqual(claves)
    expect(Object.keys(grupo(zh)).sort()).toEqual(claves)
    const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map(m => m[1]).sort()
    for (const k of claves) {
      expect(vars(grupo(en)[k]), `en ${k}`).toEqual(vars(grupo(es)[k]))
      expect(vars(grupo(zh)[k]), `zh ${k}`).toEqual(vars(grupo(es)[k]))
    }
    expect(grupo(en).subtitulo).not.toBe(grupo(es).subtitulo)
  })
  it('cada clave estática usada en las pantallas existe', () => {
    const ficheros = [
      ...fs.readdirSync(path.join(raiz, 'components/documentos')).filter(f => f.endsWith('.tsx')).map(f => `components/documentos/${f}`),
      'pages/DocumentsPage.tsx', 'pages/ClientsPage.tsx', 'pages/SearchPage.tsx', 'pages/NexusAgentPage.tsx',
    ]
    for (const f of ficheros) {
      for (const m of leer(f).matchAll(/t\(\s*'documentos\.([a-zA-Z0-9_]+)'/g)) expect(grupo(es)[m[1]], `${f}: ${m[1]}`).toBeTruthy()
    }
  })
  it('la sección de Configuración tiene título y descripción en los tres idiomas', () => {
    for (const d of [es, en, zh] as unknown as Array<{ ajustes: Record<string, string> }>) {
      expect(d.ajustes.s_documentos).toBeTruthy()
      expect(d.ajustes.s_documentos_d).toBeTruthy()
    }
  })
})

// ── F4 ───────────────────────────────────────────────────────────────────────

describe('F4: papelera de carpetas y restaurar con destino', () => {
  const papelera = leer('components/documentos/PapeleraDeDocumentos.tsx')
  it('la papelera tiene documentos y carpetas, la mía y la de la empresa', () => {
    expect(papelera).toMatch(/documentosApi\.papeleraDeCarpetas\(deLaEmpresa\)/)
    expect(papelera).toMatch(/documentosApi\.restaurarCarpeta\(/)
    expect(papelera).toMatch(/valor: 'carpetas'/)
    expect(leer('services/api/documentosGestor.ts')).toMatch(/papelera\/carpetas`, \{ params: deLaEmpresa \? \{ empresa: true \}/)
  })
  it('una carpeta cuyo padre está en la papelera no se restaura sin restaurar antes el padre', () => {
    expect(papelera).toMatch(/disabled=\{restaurar\.isPending \|\| c\.padre_en_papelera\}/)
  })
  it('con la carpeta del documento en la papelera, pregunta y reintenta con destino carpeta o raíz', () => {
    expect(papelera).toMatch(/codigo === 'documento_carpeta_en_papelera'/)
    expect(papelera).toMatch(/destino: 'raiz'/)
    expect(papelera).toMatch(/destino: 'carpeta'/)
    expect(papelera).toMatch(/<Modal\b/)
  })
  it('codigoDelError lee `code` y `params` de la respuesta de error', () => {
    const e = { response: { data: { code: 'documento_carpeta_en_papelera', params: { carpeta: 'Ofertas', carpeta_id: 'c1' } } } }
    expect(codigoDelError(e)).toEqual({ codigo: 'documento_carpeta_en_papelera', params: { carpeta: 'Ofertas', carpeta_id: 'c1' } })
    expect(codigoDelError(new Error('x'))).toEqual({ codigo: null, params: {} })
  })
})

describe('F4: valorar respuestas', () => {
  it('cada respuesta lleva «Útil» / «No útil» (IconButton) y el aviso del hueco de conocimiento', () => {
    const s = leer('components/documentos/PreguntarALosDocumentos.tsx')
    expect(s).toMatch(/conocimientoApi\.valorar\(preguntaId/)
    expect(s).toMatch(/<IconButton variante="caja"[^>]*aria-pressed=\{valor === 1\}/)
    expect(s).toMatch(/documentos\.no_util_hueco/)
    expect(s).toMatch(/maxLength=\{2000\}/)
    expect(leer('services/api/documentosGestor.ts')).toMatch(/\/conocimiento\/preguntas\/\$\{preguntaId\}\/valorar/)
  })
})

describe('F4: salud del índice en Configuración › Documentos', () => {
  const s = leer('components/documentos/ConfigDocumentos.tsx')
  it('solo con documentos.administrar, con el estado y «Reindexar todo»', () => {
    expect(s).toMatch(/\{administra && <SaludDelIndiceDeConocimiento \/>\}/)
    expect(s).toMatch(/puede\('documentos\.administrar'\)/)
    expect(s).toMatch(/conocimientoApi\.salud/)
    expect(s).toMatch(/conocimientoApi\.reindexarTodo/)
    expect(leer('services/api/documentosGestor.ts')).toMatch(/'\/conocimiento\/reindexar', \{ forzar: true \}/)
  })
  it('cada fuente del índice tiene su etiqueta en es, en y zh', () => {
    for (const f of FUENTES_DEL_INDICE) {
      for (const d of [es, en, zh] as unknown as Array<{ documentos: Record<string, string> }>) expect(d.documentos[`fuente_${f}`], f).toBeTruthy()
    }
    const t = (k: string) => k
    expect(etiquetaFuente(t, 'wiki')).toBe('documentos.fuente_wiki')
    expect(etiquetaFuente(t, null)).toBe('—')
  })
})

describe('F4: grupo «Documentos» en /search', () => {
  const s = leer('pages/SearchPage.tsx')
  it('con 3 letras o más busca en el índice, aparte, y si falla el grupo no sale', () => {
    expect(s).toMatch(/conocimientoApi\.buscarEnTodo\(qDocs, 10\)/)
    expect(s).toMatch(/qDocs\.length >= 3 && puede\('documentos\.ver'\)/)
    expect(s).toMatch(/!enDocumentos\.isError/)
    expect(s).toMatch(/nav\(c\.enlace\)/)
  })
  it('el sitio de la cita dice versión, página y párrafo', () => {
    const t = (k: string, p?: Record<string, unknown> | string) => `${k}${p ? JSON.stringify(p) : ''}`
    expect(sitioDeCita(t, { version: 2, pagina: 5, parrafo: null })).toBe('v2 · documentos.cita_pagina{"n":5}')
    expect(sitioDeCita(t, { version: null, pagina: null, parrafo: null })).toBe('')
  })
})

describe('F4: citas de Nexus y rutas que abren lo citado', () => {
  it('Nexus pinta las citas de buscar_documentos / preguntar_documentos, pulsables, y `[n]` lleva a la cita', () => {
    const s = leer('pages/NexusAgentPage.tsx')
    expect(s).toMatch(/'buscar_documentos', 'preguntar_documentos'/)
    expect(s).toMatch(/<CitaConEnlace\b/)
    expect(s).toMatch(/onCita: irACita/)
    expect(leer('components/ui/MarkdownText.tsx')).toMatch(/opciones\.onCita\(Number\(n\)\)/)
  })
  it('cada pantalla abre el elemento citado por su parámetro', () => {
    expect(leer('pages/WikiPage.tsx')).toMatch(/params\.get\('page'\)/)
    expect(leer('pages/LeccionesPage.tsx')).toMatch(/params\.get\('leccion'\)/)
    expect(leer('pages/ServiceDeskPage.tsx')).toMatch(/searchParams\.get\('kb'\)/)
    expect(leer('pages/service-desk/ITSMKnowledgeTab.tsx')).toMatch(/params\.get\('kb'\)/)
    expect(leer('pages/CuadernoPage.tsx')).toMatch(/params\.get\('page'\)/)
  })
})

describe('F4: marca de agua y descarga marcada', () => {
  it('confidencial o restringido: capa que no bloquea y descarga por /descarga-marcada', () => {
    const s = leer('components/documentos/FichaDeDocumento.tsx')
    expect(s).toMatch(/new Set\(\['confidencial', 'restringido'\]\)/)
    expect(s).toMatch(/<MarcaDeAgua texto=/)
    expect(s).toMatch(/documentosApi\.descargaMarcada\(/)
    expect(s).toMatch(/marca === 'no-aplicable'/)
    expect(leer('components/documentos/Documentos.css')).toMatch(/\.doc-marca-agua \{[^}]*pointer-events: none/)
    expect(leer('services/api/documentosGestor.ts')).toMatch(/descarga-marcada`/)
  })
})

describe('F4: fichas por enlaces', () => {
  it('la ficha de cliente lista por enlaces (`/by-client`) y existe `/by-milestone`', () => {
    expect(leer('components/documentos/ExploradorDeDocumentos.tsx')).toMatch(/documentosApi\.porCliente\(origen\.id\)/)
    const api = leer('services/api/documentosGestor.ts')
    expect(api).toMatch(/by-client\//)
    expect(api).toMatch(/by-milestone\//)
  })
})

describe('F4: «Incluir en el índice de búsqueda» del cuaderno', () => {
  it('solo el dueño, con la explicación, y manda `en_indice`', () => {
    const arbol = leer('components/cuaderno/ArbolDeCuadernos.tsx')
    expect(arbol).toMatch(/if \(nb\.permission === 'owner'\) \{[\s\S]*setIndexando\(nb\)/)
    const modal = leer('components/cuaderno/ModalIndice.tsx')
    expect(modal).toMatch(/editarCuaderno\(cuaderno\.id, \{ en_indice: enIndice \}\)/)
    expect(modal).toMatch(/<Switch\b/)
    for (const d of [es, en, zh] as unknown as Array<{ cuaderno: Record<string, string> }>) {
      for (const k of ['incluir_en_indice', 'incluir_en_indice_ayuda', 'indice_al_activar', 'indice_al_desactivar']) expect(d.cuaderno[k], k).toBeTruthy()
    }
  })
})
