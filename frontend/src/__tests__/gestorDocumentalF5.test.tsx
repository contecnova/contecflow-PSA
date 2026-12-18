// Gestor documental, F5 (30-11-2026; docs/DOCUMENTOS.md): pantallas de la última fase. Escrito sin ejecutar
// (se ejecuta en la prueba general).
// - Medios con cita por segundo: `?segundo=` en la página, el momento en la cita (m:ss / h:mm:ss), el reproductor
//   que salta al segundo y la transcripción.
// - Marca de agua: sin `download_url` (requiere_marca) todo va por la ruta marcada; nombre de Content-Disposition.
// - Nexus: una sola serie de citas por ejecución; NexusAssist con `[n]` y `[KB-n]` pulsables y sin emoji.
// - Ficha de hito con la pestaña Documentos (el mismo `DocumentosDeFicha`, `/by-milestone`).
// - Portal: «Preguntar a la documentación» con los textos en los 8 idiomas (mismas claves y variables).
// - Configuración › Documentos: ajustes nuevos con etiqueta es/en/zh.
import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import fs from 'node:fs'
import path from 'node:path'
import { fmtSegundo, momentoDeCita, sitioDeCita, claseDeFichero } from '../components/documentos/comun'
import { destinoDeCita, textoDeCita } from '../components/documentos/PreguntarALosDocumentos'
import { descargaDirecta, llevaMarca, saltarAlSegundo, vistaPorRutaMarcada } from '../components/documentos/FichaDeDocumento'
import { camposDeFicha } from '../components/documentos/SubidaDeDocumento'
import { AJUSTES_DE_CONOCIMIENTO, AJUSTES_DE_DOCUMENTOS } from '../components/documentos/ConfigDocumentos'
import {
  ESTADOS_DE_TRANSCRIPCION, nombreDeContentDisposition, nombreDeLaDescarga, type Cita,
} from '../services/api/documentosGestor'
import MarkdownText from '../components/ui/MarkdownText'
import {
  ERRORES_DEL_CONOCIMIENTO_DEL_PORTAL, momentoDelPortal, sitioDeCitaDelPortal, type CitaDelPortal,
} from '../pages/portal-client/PortalPreguntarALaDocumentacion'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'
import pEs from '../i18n/portal/es'
import pEn from '../i18n/portal/en'
import pZh from '../i18n/portal/zh'
import pDe from '../i18n/portal/de'
import pFr from '../i18n/portal/fr'
import pIt from '../i18n/portal/it'
import pPl from '../i18n/portal/pl'
import pPt from '../i18n/portal/pt'

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')
const t = (k: string, p?: Record<string, unknown>) => (p ? `${k}${JSON.stringify(p)}` : k)
type Dic = Record<string, Record<string, string>>
const documentos = (d: unknown) => (d as Dic).documentos

const cita = (extra: Partial<Cita> = {}): Cita => ({
  n: 1, fuente: 'documento', fuente_id: 'f', documento_id: 'd1', titulo: 'Reunión', version_id: 'v', version: 2,
  pagina: null, parrafo: null, hoja: null, fragmento_id: 'fr', clasificacion: 'interno', enlace: '/documents?doc=d1&segundo=135',
  extracto: 'hola', extracto_retenido: false, ...extra,
})

describe('medios: cita por segundo', () => {
  it('formatea el momento como m:ss o h:mm:ss', () => {
    expect(fmtSegundo(0)).toBe('00:00')
    expect(fmtSegundo(135)).toBe('02:15')
    expect(fmtSegundo(3725)).toBe('1:02:05')
    expect(fmtSegundo(null)).toBe('')
    expect(fmtSegundo(-3)).toBe('')
    expect(momentoDeCita({ segundo: 135, segundo_fin: 160 })).toBe('02:15–02:40')
    expect(momentoDeCita({ segundo: 135, segundo_fin: null })).toBe('02:15')
    expect(momentoDeCita({ segundo: null })).toBe('')
  })
  it('la cita dice el momento y abre con {segundo}', () => {
    const c = cita({ segundo: 135, segundo_fin: 160 })
    expect(textoDeCita(t, c)).toContain('documentos.cita_momento{"t":"02:15–02:40"}')
    expect(sitioDeCita(t as never, c)).toContain('documentos.cita_momento')
    expect(destinoDeCita(c)).toEqual({ pagina: null, parrafo: null, segundo: 135 })
    // Una cita de texto sigue igual (sin momento).
    expect(textoDeCita(t, cita())).not.toContain('cita_momento')
  })
  it('la página lee ?segundo= como ?pagina= y lo pasa a la ficha', () => {
    const s = leer('pages/DocumentsPage.tsx')
    expect(s).toMatch(/segundo: entero\(params\.get\('segundo'\)\)/)
    expect(s).toMatch(/segundo: d\?\.cita\?\.segundo/)
    expect(s).toMatch(/segundo: cita\.segundo/)
  })
  it('vídeo y audio son medios y se piden por la ruta marcada', () => {
    expect(claseDeFichero('video/mp4', 'a.mp4')).toBe('video')
    expect(claseDeFichero('audio/mpeg', 'a.mp3')).toBe('audio')
    expect(claseDeFichero(null, 'grabacion.m4a')).toBe('audio')
    expect(vistaPorRutaMarcada('video', 'https://s3/x')).toBe(true)
    expect(vistaPorRutaMarcada('audio', null)).toBe(true)
    expect(vistaPorRutaMarcada('pdf', 'https://s3/x')).toBe(false)
    expect(vistaPorRutaMarcada('pdf', null)).toBe(true)
    expect(vistaPorRutaMarcada('texto', null)).toBe(false)
  })
  it('el reproductor salta al segundo citado (currentTime)', () => {
    const medio = { currentTime: 0 }
    expect(saltarAlSegundo(medio, 135)).toBe(true)
    expect(medio.currentTime).toBe(135)
    expect(saltarAlSegundo(medio, null)).toBe(false)
    expect(saltarAlSegundo(null, 5)).toBe(false)
    const s = leer('components/documentos/FichaDeDocumento.tsx')
    expect(s).toMatch(/<video\b[^>]*controls/)
    expect(s).toMatch(/<audio\b[^>]*controls/)
    expect(s).toMatch(/onLoadedMetadata=\{\(\) => \{ if \(segundo != null\) saltar\(segundo\) \}\}/)
    // El fichero del medio viene por la ruta marcada, como blob con la sesión.
    expect(s).toMatch(/queryFn: \(\) => documentosApi\.descargaMarcada\(documentoId, version\?\.id\)/)
    expect(s).toMatch(/URL\.createObjectURL/)
    expect(s).toMatch(/URL\.revokeObjectURL/)
  })
  it('transcripción: estados con StatusBadge, segmentos pulsables, acciones por nivel, aviso RGPD y Modal al borrar', () => {
    const s = leer('components/documentos/FichaDeDocumento.tsx')
    expect(s).toMatch(/documentosApi\.transcripcion\(documentoId\)/)
    expect(s).toMatch(/onFila=\{s => onSaltar\(s\.ini\)\}/)
    expect(s).toMatch(/\{puedeEditar && \(/)
    expect(s).toMatch(/\{esAdmin && /)
    expect(s).toMatch(/documento_bajo_bloqueo_legal/)
    expect(s).toMatch(/documentos\.transcripcion_rgpd/)
    expect(s).toMatch(/<Modal open onClose=\{\(\) => setBorrando\(false\)\}/)
    for (const e of ESTADOS_DE_TRANSCRIPCION) {
      for (const d of [es, en, zh]) expect(documentos(d)[`transcripcion_estado_${e}`], e).toBeTruthy()
    }
    for (const d of [es, en, zh]) expect(documentos(d).indice_transcripcion_pendiente).toBeTruthy()
  })
})

describe('marca de agua: descarga sin enlace directo', () => {
  it('con requiere_marca no hay enlace directo; sin enlace, tampoco', () => {
    expect(descargaDirecta({ download_url: 'https://s3/x', s3_url: 'https://s3/x' }, true)).toBeNull()
    expect(descargaDirecta({ download_url: null, s3_url: null })).toBeNull()
    expect(descargaDirecta({ download_url: null, s3_url: 'https://s3/y' })).toBe('https://s3/y')
    expect(descargaDirecta({ download_url: 'https://s3/x' })).toBe('https://s3/x')
  })
  it('lleva marca lo que dice el servidor (y, si no lo dice, confidencial o superior)', () => {
    expect(llevaMarca({ requiere_marca: true, clasificacion_efectiva: 'publico' })).toBe(true)
    expect(llevaMarca({ requiere_marca: false, clasificacion_efectiva: 'restringido' })).toBe(false)
    expect(llevaMarca({ clasificacion_efectiva: 'confidencial' })).toBe(true)
    expect(llevaMarca(null)).toBe(false)
  })
  it('el botón de descarga usa la ruta marcada cuando download_url es null', () => {
    const s = leer('components/documentos/FichaDeDocumento.tsx')
    expect(s).toMatch(/conMarca \|\| !vista\.download_url \? \(/)
    expect(s).toMatch(/descargaDirecta\(v, requiereMarca\)/)
  })
  it('nombre del fichero: el de Content-Disposition; si no, el propio (en .pdf si se convirtió)', () => {
    expect(nombreDeContentDisposition('attachment; filename="acta.pdf"')).toBe('acta.pdf')
    expect(nombreDeContentDisposition("attachment; filename*=UTF-8''acta%20final.pdf")).toBe('acta final.pdf')
    expect(nombreDeContentDisposition(null)).toBeNull()
    expect(nombreDeLaDescarga({ marca: 'marcada-pdf', nombre: null }, 'informe.docx')).toBe('informe.pdf')
    expect(nombreDeLaDescarga({ marca: 'marcada-pdf', nombre: 'informe (marcado).pdf' }, 'informe.docx')).toBe('informe (marcado).pdf')
    expect(nombreDeLaDescarga({ marca: 'no-necesaria', nombre: null }, 'a.xlsx')).toBe('a.xlsx')
  })
  it('ningún sitio del gestor usa download_url sin pasar por la ruta marcada', () => {
    const dir = path.join(raiz, 'components/documentos')
    for (const f of fs.readdirSync(dir).filter(x => x.endsWith('.tsx') && x !== 'FichaDeDocumento.tsx')) {
      expect(fs.readFileSync(path.join(dir, f), 'utf8'), f).not.toMatch(/download_url|s3_url/)
    }
  })
})

describe('Nexus: una serie de citas por ejecución', () => {
  it('NexusAgent junta las citas de todos los pasos (también los del directo) por n', () => {
    const s = leer('pages/NexusAgentPage.tsx')
    expect(s).toMatch(/citasDeLosPasos\(result\?\.steps, liveSteps\)/)
    expect(s).toMatch(/listas\.flatMap/)
  })
  it('NexusAssist: [n] y [KB-n] del texto son pulsables y llevan a su cita', () => {
    const onCita = vi.fn()
    const onKb = vi.fn()
    render(<MarkdownText text="Según [1] y [KB-0012]; [9] no existe." citas={{
      citas: new Set([1]), onCita, etiqueta: n => `cita ${n}`,
      kb: { numeros: new Set(['KB-0012']), onKb, etiqueta: x => `art ${x}` },
    }} />)
    fireEvent.click(screen.getByRole('button', { name: 'cita 1' }))
    fireEvent.click(screen.getByRole('button', { name: 'art KB-0012' }))
    expect(onCita).toHaveBeenCalledWith(1)
    expect(onKb).toHaveBeenCalledWith('KB-0012')
    expect(screen.queryByRole('button', { name: 'cita 9' })).toBeNull()
  })
  it('NexusAssist pinta las citas con la pieza común, abre el enlace del artículo y no usa el emoji de libro', () => {
    const s = leer('components/layout/NexusAssistPanel.tsx')
    expect(s).toMatch(/<CitaConEnlace\b/)
    expect(s).toMatch(/citas: data\.citas \|\| \[\]/)
    expect(s).toMatch(/navegar\(enlaceDeFuenteKb\(s\)\)/)
    expect(s).not.toMatch(/href="\/service-desk\?tab=kb"/)
    expect(s).not.toContain('\u{1F4D6}')
    // El vigilante del chat sigue pidiendo la respuesta del motor con su pieza.
    expect(s).toMatch(/RespuestaAnalitica/)
  })
})

describe('ficha de hito con la pestaña Documentos', () => {
  it('la subida desde el hito manda milestone_id y el proyecto', () => {
    expect(camposDeFicha({ entidad: 'milestone', id: 'h1', proyectoId: 'p1' })).toEqual([['milestone_id', 'h1'], ['project_id', 'p1']])
    expect(camposDeFicha({ entidad: 'project', id: 'p1' })).toEqual([['project_id', 'p1']])
    expect(camposDeFicha(null)).toEqual([])
  })
  it('el explorador lee /by-milestone y la ficha usa el MISMO DocumentosDeFicha', () => {
    expect(leer('components/documentos/ExploradorDeDocumentos.tsx')).toMatch(/origen\?\.entidad === 'milestone'\) return documentosApi\.porHito/)
    const ficha = leer('components/documentos/FichaDeHito.tsx')
    expect(ficha).toMatch(/<DocumentosDeFicha entidad="milestone" id=\{hito\.id\} proyectoId=\{hito\.project_id\} \/>/)
    expect(ficha).toMatch(/<Tabs\b/)
    expect(ficha).toMatch(/<Drawer\b/)
    expect(leer('pages/MilestoneBillingPage.tsx')).toMatch(/<FichaDeHito\b/)
  })
})

describe('Configuración › Documentos: ajustes de F5', () => {
  it('cada ajuste tiene su etiqueta en es, en y zh', () => {
    for (const k of [...AJUSTES_DE_DOCUMENTOS, ...AJUSTES_DE_CONOCIMIENTO]) {
      for (const d of [es, en, zh]) expect(documentos(d)[`ajuste_${k}`], k).toBeTruthy()
    }
    expect(AJUSTES_DE_DOCUMENTOS).toContain('DOCUMENTOS_MARCA_SIN_CONVERSOR')
    expect(AJUSTES_DE_DOCUMENTOS).toContain('DOCUMENTOS_CONVERSOR_OFIMATICA')
    for (const v of ['entregar', 'bloquear']) {
      for (const d of [es, en, zh]) expect(documentos(d)[`ajuste_DOCUMENTOS_MARCA_SIN_CONVERSOR_${v}`]).toBeTruthy()
    }
    expect(leer('components/documentos/ConfigDocumentos.tsx')).toMatch(/grupo: 'conocimiento'/)
  })
  it('NexusAssist tiene su texto para ir al artículo en es, en y zh', () => {
    for (const d of [es, en, zh]) expect((d as unknown as Dic).nexusassist.ir_a_articulo).toMatch(/\{numero\}/)
  })
})

describe('portal: Preguntar a la documentación', () => {
  const PORTAL = { es: pEs, en: pEn, zh: pZh, de: pDe, fr: pFr, it: pIt, pl: pPl, pt: pPt } as Record<string, Record<string, string>>
  const propias = (d: Record<string, string>) => Object.keys(d).filter(k => k.startsWith('pconoc.') || k.startsWith('err_srv.conocimiento_')).sort()
  const vars = (s: string) => [...s.matchAll(/\{\{(\w+)\}\}/g)].map(m => m[1]).sort()

  it('las mismas claves y variables en los 8 idiomas, todas traducidas', () => {
    const claves = propias(PORTAL.es)
    expect(claves.length).toBeGreaterThan(40)
    for (const [l, d] of Object.entries(PORTAL)) {
      expect(propias(d), l).toEqual(claves)
      for (const k of claves) {
        expect(d[k], `${l} ${k}`).toBeTruthy()
        expect(vars(d[k]), `${l} ${k}`).toEqual(vars(PORTAL.es[k]))
      }
    }
  })
  it('los errores con código del contrato están traducidos', () => {
    for (const c of ERRORES_DEL_CONOCIMIENTO_DEL_PORTAL) {
      for (const [l, d] of Object.entries(PORTAL)) expect(d[`err_srv.${c}`], `${l} ${c}`).toBeTruthy()
    }
  })
  it('cada clave usada en la pantalla existe (también las de fuente y aviso)', () => {
    const s = leer('pages/portal-client/PortalPreguntarALaDocumentacion.tsx')
    for (const m of s.matchAll(/t\(\s*'(pconoc\.[a-zA-Z0-9_]+)'/g)) expect(PORTAL.es[m[1]], m[1]).toBeTruthy()
    for (const f of ['kb', 'wiki', 'portal_documento']) expect(PORTAL.es[`pconoc.fuente_${f}`]).toBeTruthy()
    for (const a of ['conocimiento_sin_ia_local', 'conocimiento_ia_no_disponible']) expect(PORTAL.es[`pconoc.aviso_${a}`]).toBeTruthy()
  })
  it('usa el cliente del portal, las piezas comunes del chat y el kit, sin emojis', () => {
    const s = leer('pages/portal-client/PortalPreguntarALaDocumentacion.tsx')
    expect(s).toMatch(/CLIENT_API\.get\(`\$\{P\}\/estado`\)/)
    expect(s).toMatch(/CLIENT_API\.post\(`\$\{P\}\/preguntar`/)
    expect(s).toMatch(/CLIENT_API\.get\(`\$\{P\}\/preguntas`/)
    expect(s).toMatch(/CLIENT_API\.post\(`\$\{P\}\/preguntas\/\$\{id\}\/valorar`/)
    expect(s).toMatch(/from '\.\.\/\.\.\/components\/chat'/)
    expect(s).not.toMatch(/\p{Extended_Pictographic}/u)
    expect(s).not.toMatch(/<button\b|<table\b|<select\b/)
    expect(leer('../scripts/kit_pendientes.mjs')).toContain('src/pages/portal-client/PortalPreguntarALaDocumentacion.tsx')
  })
  it('la pestaña solo sale si está activo y cada cita abre lo suyo dentro del portal', () => {
    const s = leer('pages/portal-client/PortalRoadmapYDocumentosSections.tsx')
    expect(s).toMatch(/\.\.\.\(preguntarActivo \?/)
    expect(s).toMatch(/c\.fuente === 'kb'\) setArticuloAbierto\(c\.fuente_id\)/)
    expect(s).toMatch(/c\.fuente === 'wiki'\) setSelected\(c\.fuente_id\)/)
    expect(s).toMatch(/c\.fuente === 'portal_documento'\) onAbrirDocumento\?\.\(c\.fuente_id\)/)
    expect(leer('pages/PortalClientePage.tsx')).toMatch(/<PortalDocuments resaltado=\{docCitado\} \/>/)
  })
  it('la cita del portal dice la fuente, el sitio y el momento', () => {
    const c: CitaDelPortal = {
      n: 2, fuente: 'portal_documento', fuente_id: 'x', titulo: 'Acta', pagina: 3, parrafo: null, hoja: null,
      segundo: 75, segundo_fin: null, extracto: null, extracto_retenido: false, clasificacion: 'publico',
    }
    const tp = (k: string, v?: Record<string, unknown>) => (v ? `${k}${JSON.stringify(v)}` : k)
    expect(momentoDelPortal(75)).toBe('01:15')
    expect(sitioDeCitaDelPortal(tp, c)).toBe('pconoc.fuente_portal_documento · pconoc.cita_pagina{"n":3} · pconoc.cita_momento{"t":"01:15"}')
  })
})
