// Motor analítico, F3 (29-11-2026; docs/MOTOR_ANALITICO.md §12): pantallas /preguntar, /metricas y
// /metricas/catalogo. Rutas por permiso, redirecciones D7, menú, que el chat use las piezas comunes,
// i18n es/en/zh, piezas puras (SSE, normalización, gráfico, consulta, D9) y que el nombre del producto
// de origen no aparezca. Escrito sin ejecutar (se ejecuta en la prueba general).
import { describe, it, expect } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { puedeAbrir, rutaDeclarada } from '../permisos/navegacion'
import type { Capacidad } from '../permisos/capacidades'
import { REDIRECCIONES_D7 } from '../pages/analitica/rutas'
import { RUTAS_ANTIGUAS } from '../rutasAntiguas'
import { graficoDeFilas, normalizarConversacion, normalizarRespuesta, partirSse } from '../services/api/analitica'
import { armarConsulta, valoresDeFiltro } from '../components/analitica/ConsultaDeMetrica'
import { puedeCertificar } from '../components/analitica/FichaDeMetrica'
import { graficoDeExplicacion, periodoValido, periodosPorDefecto, textoDeAviso } from '../components/analitica/ExplicarCambio'
import type { ExplicacionDeCambio } from '../services/api/analitica'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')

describe('rutas del motor por permiso', () => {
  it.each([
    ['/preguntar', 'analitica.preguntar'],
    ['/metricas', 'analitica.metricas'],
    ['/metricas/catalogo', 'analitica.catalogo'],
  ])('%s pide %s (la capacidad de su API)', (ruta, capacidad) => {
    expect(rutaDeclarada(ruta)?.capacidad).toBe(capacidad)
  })

  it('quien solo consulta métricas no abre la capa semántica ni el chat', () => {
    const puede = (c: Capacidad) => c === 'analitica.metricas'
    expect(puedeAbrir('/metricas', puede)).toBe(true)
    expect(puedeAbrir('/metricas/catalogo', puede)).toBe(false)
    expect(puedeAbrir('/preguntar', puede)).toBe(false)
  })

  it('App.tsx declara las tres pantallas protegidas', () => {
    const app = leer('App.tsx')
    for (const r of ['/preguntar', '/metricas', '/metricas/catalogo']) {
      expect(app).toMatch(new RegExp(`<Route path="${r}"\\s+element=\\{<ProtectedRoute>`))
    }
  })
})

describe('redirecciones D7', () => {
  it('/ask-company va a /preguntar', () => {
    expect(REDIRECCIONES_D7['/ask-company']).toBe('/preguntar')
    // D-40: en la tabla única de rutas antiguas, sin sesión como antes.
    expect(RUTAS_ANTIGUAS.find((r) => r.desde === '/ask-company')).toMatchObject({ hasta: '/preguntar' })
    expect(RUTAS_ANTIGUAS.find((r) => r.desde === '/ask-company')?.conSesion).toBeFalsy()
  })
  it('/data-explorer retirado (08-12-2026, PENDIENTE 33): el explorador, sus widgets y la redirección', () => {
    expect(REDIRECCIONES_D7['/data-explorer']).toBeUndefined()
    expect(RUTAS_ANTIGUAS.find((r) => r.desde === '/data-explorer')).toBeUndefined()
    for (const f of ['pages/DataExplorerPage.tsx', 'components/bi/VisualQueryBuilderWidget.tsx',
      'components/bi/BiQueryBuilderPanel.tsx', 'components/bi/EstadoDelAlmacen.tsx',
      'components/bi/BiConditionalDeliveryPanel.tsx']) {
      expect(fs.existsSync(path.join(raiz, f))).toBe(false)
    }
    // Los enlaces viejos /bi/explore y /bi/analytics también van a /preguntar, y el menú ya no lo ofrece.
    // PENDIENTE 34: las redirecciones de /bi/<sección> viven en la tabla única.
    expect(RUTAS_ANTIGUAS.find((r) => r.desde === '/bi/explore')).toMatchObject({ hasta: '/preguntar' })
    expect(leer('components/layout/menuLateral.tsx')).not.toMatch(/'\/data-explorer'/)
  })
})

describe('menú de BI', () => {
  it('las tres entradas están en el grupo de análisis con su clave de traducción', () => {
    const menu = leer('components/layout/menuLateral.tsx')
    const grupo = menu.slice(menu.indexOf("id: 'analisis'"), menu.indexOf("id: 'cumplimiento'"))
    for (const r of ['/preguntar', '/metricas', '/metricas/catalogo']) expect(grupo).toContain(`to: '${r}'`)
    expect(menu).toMatch(/'\/metricas\/catalogo': 'metricas_catalogo'/)
    for (const d of [es, en, zh] as unknown as Array<Record<string, Record<string, string>>>) {
      for (const k of ['preguntar', 'metricas', 'metricas_catalogo']) expect(d.nav[k]).toBeTruthy()
    }
  })
})

describe('/preguntar usa las piezas comunes del chat', () => {
  const rel = 'pages/analitica/PreguntarPage.tsx'
  const texto = leer(rel)
  it('importa de components/chat y pinta con FilaDeMensaje y EditorDeChat', () => {
    expect(texto).toMatch(/from '(\.\.\/)+components\/chat'/)
    expect(texto).toMatch(/<FilaDeMensaje\b/)
    expect(texto).toMatch(/<EditorDeChat\b/)
    expect(texto).toMatch(/<PantallaDeChat\b/)
    expect(texto).not.toMatch(/chat-portal-|ConversationListItem|sdm-chat__msg|chat-thread__msg/)
  })
  it('cada FilaDeMensaje dice si es propia (derecha) o del motor', () => {
    for (const m of texto.matchAll(/<FilaDeMensaje\b/g)) {
      expect(texto.slice(m.index, (m.index ?? 0) + 400)).toMatch(/\bpropio\b|\besBot\b/)
    }
  })
  it('el vigilante comprobarChatUnico la vigila', () => {
    expect(fs.readFileSync(path.resolve(raiz, '../scripts/kit_pendientes.mjs'), 'utf8')).toContain(`'src/${rel}'`)
  })
  it('pantallas con PageShell + PageHeader', () => {
    for (const p of ['PreguntarPage', 'MetricasPage', 'CatalogoSemanticoPage']) {
      const s = leer(`pages/analitica/${p}.tsx`)
      expect(s).toMatch(/<PageShell>/)
      expect(s).toMatch(/<PageHeader\b/)
    }
  })
})

describe('i18n del grupo analitica', () => {
  const grupo = (d: unknown) => (d as Record<string, Record<string, string>>).analitica
  it('las mismas claves en es, en y zh, y traducidas', () => {
    const claves = Object.keys(grupo(es)).sort()
    expect(claves.length).toBeGreaterThan(200)
    expect(Object.keys(grupo(en)).sort()).toEqual(claves)
    expect(Object.keys(grupo(zh)).sort()).toEqual(claves)
    expect(grupo(en).conversacion_nueva).not.toBe(grupo(es).conversacion_nueva)
  })
  it('cada clave estática usada en las pantallas existe', () => {
    const dirs = ['components/analitica', 'pages/analitica']
    for (const d of dirs) for (const f of fs.readdirSync(path.join(raiz, d))) {
      const s = leer(`${d}/${f}`)
      for (const m of s.matchAll(/t\(\s*'analitica\.([a-z0-9_]+)'/g)) expect(grupo(es)[m[1]], `${f}: ${m[1]}`).toBeTruthy()
    }
  })
})

describe('sin el nombre del producto de origen', () => {
  // Armado por trozos para que este fichero no se delate a sí mismo.
  const NOMBRE = new RegExp('contec_?' + 'intelligence', 'i')
  const ficheros = [
    ...['components/analitica', 'pages/analitica'].flatMap(d => fs.readdirSync(path.join(raiz, d)).map(f => `${d}/${f}`)),
    'services/api/analitica.ts', 'i18n/langs/es.mjs', 'i18n/langs/en.mjs', 'i18n/langs/zh.mjs',
    // D4: tesela del catálogo y conmutador de NexusAssist.
    'hooks/useCifraDelCatalogo.ts', 'components/dashboard/DashKit.tsx', 'components/layout/NexusAssistPanel.tsx',
  ]
  it.each(ficheros)('%s no lo nombra', rel => {
    expect(leer(rel)).not.toMatch(NOMBRE)
  })
})

describe('flujo SSE', () => {
  it('trocea eventos `data:` y respeta `event:` y lo que queda a medias', () => {
    const { eventos, resto } = partirSse(
      'data: {"type":"fase","fase":"consultando"}\n\n'
      + 'event: respuesta\ndata: {"texto":"Hola","columnas":["n"],"filas":[[3]]}\n\n'
      + 'data: no-json\n'
      + 'data: {"type":"error","code":"analitica_sql_rechazado","params":{"motivo":"x"}}\n'
      + 'data: {"type":"tok',
    )
    expect(eventos.map(e => e.tipo)).toEqual(['fase', 'respuesta', 'error'])
    expect(resto).toBe('data: {"type":"tok')
    const r = eventos[1]
    expect(r.tipo === 'respuesta' && r.respuesta.texto).toBe('Hola')
    const e = eventos[2]
    expect(e.tipo === 'error' && e.codigo).toBe('analitica_sql_rechazado')
  })
})

describe('normalizar la respuesta (F1 y F2)', () => {
  it('la de una consulta de métrica de F1 trae motor, recibo y un gráfico deducido', () => {
    const r = normalizarRespuesta({
      pregunta_id: 'p1', columnas: ['mes', 'horas'], filas: [['2026-09-01', 10], ['2026-10-01', 12]], truncado: false,
      motor: { motor: 'postgres', motivo: 'consulta_ligera', frescura: '2026-11-29T10:00:00+00:00', en_directo: true },
      sql: 'SELECT 1', metrica: { clave: 'horas', version: 'abc', estado: 'certificada', uniones: [] },
      recibo: { id: 'r1', firmado: true }, ms: 12, avisos: [],
    })
    expect(r.estado).toBe('ok')
    expect(r.recibo).toEqual({ id: 'r1', firmado: true })
    expect(r.motor?.en_directo).toBe(true)
    expect(r.grafico?.type).toBe('timeseries_line')
  })
  it('acepta los nombres en inglés y la aclaración', () => {
    const r = normalizarRespuesta({ text: 'x', receipt: { id: 'r2', signed: false }, confidence: 0.9 })
    expect(r.texto).toBe('x')
    expect(r.recibo).toEqual({ id: 'r2', firmado: false })
    expect(r.confianza?.nivel).toBe('alta')
    const a = normalizarRespuesta({ aclaracion: { motivo: 'm', preguntas: [{ texto: '¿Año?', opciones: ['natural', 'fiscal'] }] } })
    expect(a.estado).toBe('aclarar')
    expect(a.aclaracion?.preguntas[0].opciones).toEqual(['natural', 'fiscal'])
  })
  it('una conversación con la respuesta anidada o plana', () => {
    const c = normalizarConversacion({ id: 'c1', titulo: 'T', turnos: [
      { id: 'p1', pregunta: 'a', respuesta: { texto: 'r' } },
      { id: 'p2', pregunta: 'b', columnas: ['n'], filas: [[1]] },
    ] })
    expect(c.turnos.map(t => t.respuesta?.estado)).toEqual(['ok', 'ok'])
    expect(c.turnos[1].respuesta?.grafico?.type).toBe('kpi_card')
  })
})

describe('gráfico por defecto (si no se sabe dibujar, tabla)', () => {
  it('1×1 es una cifra; categoría + número, barras; texto suelto, nada', () => {
    expect(graficoDeFilas(['n'], [[5]])?.type).toBe('kpi_card')
    expect(graficoDeFilas(['cliente', 'n'], [['A', 1], ['B', 2]])?.type).toBe('bar_chart')
    expect(graficoDeFilas(['a', 'b'], [['x', 'y']])).toBeNull()
  })
})

describe('consulta de una métrica (MetricQuery, nunca SQL)', () => {
  it('arma dimensiones, filtros y periodo', () => {
    expect(valoresDeFiltro('in', 'a, 2 ,b')).toEqual(['a', 2, 'b'])
    expect(valoresDeFiltro('is_null', 'x')).toEqual([])
    const q = armarConsulta({ clave: 'horas' }, ['proyecto'], [
      { column: 'estado', op: 'eq', valor: 'abierto' }, { column: 'x', op: 'eq', valor: '' },
    ], { desde: '2026-09-01', hasta: '2026-11-29' }, 'month')
    expect(q).toEqual({ metric: 'horas', dimensions: ['proyecto'], filters: [{ column: 'estado', op: 'eq', values: ['abierto'] }],
      time: { start: '2026-09-01', end: '2026-11-29', granularity: 'month' } })
    expect(JSON.stringify(q)).not.toMatch(/select/i)
  })
})

describe('D9: certificar', () => {
  const m = { estado: 'borrador' as const, creada_por: 'u1', version: 'v2', validada_version: 'v2' }
  it('solo un administrador, nunca quien la creó, y con la versión actual ensayada', () => {
    expect(puedeCertificar(m, 'u2', true)).toEqual({ puede: true, motivo: null })
    expect(puedeCertificar(m, 'u1', true).motivo).toBe('autor')
    expect(puedeCertificar(m, 'u2', false).motivo).toBe('capacidad')
    expect(puedeCertificar({ ...m, validada_version: 'v1' }, 'u2', true).motivo).toBe('ensayo')
    expect(puedeCertificar({ ...m, estado: 'certificada' }, 'u2', true).motivo).toBe('estado')
  })
})

describe('restos de F4/F5 retirados (D4)', () => {
  const dic = (d: unknown) => d as Record<string, Record<string, Record<string, string> | string>>
  it.each([['es', es], ['en', en], ['zh', zh]])('%s: sin «Ask the Data» y con sus sustitutos del motor', (_l, d) => {
    expect(JSON.stringify(d)).not.toMatch(/retencion_tipo_ask_data_conversations|"ask_the_data"|"ASK_DATA_/)
    for (const t of ['analitica_conversaciones', 'analitica_preguntas', 'analitica_valoraciones']) {
      expect(dic(d).grc[`retencion_tipo_${t}`], t).toBeTruthy()
    }
    expect((dic(d).aihub.modulo as Record<string, string>).analitica).toBeTruthy()
    for (const k of ['ANALITICA_SQL_LIBRE', 'ANALITICA_FILAS_MAX', 'ANALITICA_UMBRAL_CLARIDAD', 'ANALITICA_CARGA_COMPLETA_HORAS']) {
      expect(dic(d).ajuste_clave[k], k).toBeTruthy()
    }
  })
})

describe('«¿Por qué ha cambiado?» y guardar como ejemplo (30-11-2026)', () => {
  const ex: ExplicacionDeCambio = {
    metrica: { clave: 'ingresos', version: 'v1' }, periodo_a: {}, periodo_b: {}, dimension: 'cliente',
    resumen: { total_a: 100, total_b: 150, diferencia: 50, variacion_pct: 50, aditiva: true },
    columnas: ['cliente', 'periodo_a', 'periodo_b', 'diferencia', 'aporte_pct'],
    filas: [['Acme', 40, 100, 60, 120], ['Beta', 60, 50, -10, -20]], truncado: false,
    motor: null, recibo: null, recibos: [], avisos: [], ms: 5,
  }
  it('los periodos por defecto son 30 días seguidos, el reciente acaba hoy', () => {
    const p = periodosPorDefecto('2026-11-30')
    expect(p.b).toEqual({ start: '2026-11-01', end: '2026-11-30' })
    expect(p.a).toEqual({ start: '2026-10-02', end: '2026-10-31' })
    expect(periodoValido(p.a) && periodoValido(p.b)).toBe(true)
    expect(periodoValido({ start: '2026-11-02', end: '2026-11-01' })).toBe(false)
    expect(periodoValido({ start: '', end: '2026-11-01' })).toBe(false)
  })
  it('el gráfico es de barras con la diferencia por valor; sin dimensión, no hay gráfico', () => {
    const g = graficoDeExplicacion(ex, { titulo: 'T', serie: 'S' })
    expect(g?.type).toBe('bar_chart')
    expect(g?.data).toEqual([{ valor: 'Acme', diferencia: 60 }, { valor: 'Beta', diferencia: -10 }])
    expect(graficoDeExplicacion({ ...ex, dimension: null }, { titulo: 'T', serie: 'S' })).toBeNull()
  })
  it('el aviso de no aditiva se traduce y el desconocido sale tal cual', () => {
    const t = ((k: string) => `«${k}»`) as unknown as Parameters<typeof textoDeAviso>[1]
    expect(textoDeAviso('analitica_cambio_no_aditivo', t)).toBe('«analitica.cambio_no_aditivo»')
    expect(textoDeAviso('otro', t)).toBe('otro')
  })
  it('el cliente usa las dos rutas y las pantallas las pintan con su capacidad', () => {
    const api = leer('services/api/analitica.ts')
    expect(api).toContain('/metricas/${encodeURIComponent(clave)}/explicar')
    expect(api).toContain('/preguntas/${preguntaId}/ejemplo')
    const resp = leer('components/analitica/RespuestaAnalitica.tsx')
    expect(resp).toMatch(/puede\('analitica\.catalogo'\)/)
    expect(resp).toMatch(/puede\('analitica\.metricas'\)/)
    expect(resp).toContain('confirmar(')
    expect(leer('components/analitica/FichaDeMetrica.tsx')).toContain('<ExplicarCambio')
  })
  it('hay textos en es, en y zh', () => {
    for (const d of [es, en, zh]) {
      const g = (d as unknown as Record<string, Record<string, string>>).analitica
      for (const k of ['explicar_boton', 'explicar_titulo', 'cambio_no_aditivo', 'ejemplo_boton', 'ejemplo_confirmar', 'ejemplo_guardado']) expect(g[k], k).toBeTruthy()
    }
  })
})
