/**
 * Generador ÚNICO de informes (30-11-2026, D4; docs/MOTOR_ANALITICO.md §15.1): `ReportBuilderPage` en
 * `/informes` sobre `/analitica/informes`. Un informe es una lista de bloques (métrica del catálogo +
 * dimensiones, periodo, grano y límite); se ejecuta por el camino gobernado del motor y cada bloque sale con
 * su origen (métrica y versión) o con su error traducido (`err_srv.<code>`). Guardar y borrar, solo con
 * `informes.gestionar`. Los cuatro constructores de antes (`/reports/*`, `/bi/reports/v2/*`,
 * `/bi/intelligence/reports/*` y el catálogo de facturación) se retiraron con sus clientes y claves.
 */
import type { ReactNode } from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import fs from 'node:fs'
import path from 'node:path'
import { AppLangProvider } from '../i18n/AppLangContext'
import { AuthContext } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'
import ReportBuilderPage, { accionesDeInforme, cuerpoDeInforme, ordenarInformes } from '../pages/ReportBuilderPage'
import type { Informe, InformeEjecutado } from '../services/api/analitica'
import { REDIRECCIONES_D7, REPORT_BUILDER_RETIRADO } from '../pages/analitica/rutas'
import { RUTAS_ANTIGUAS } from '../rutasAntiguas'
import { rutaDeclarada } from '../permisos/navegacion'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

// El cliente real (`informesApi`) contra un `api` simulado: así se comprueba la ruta que pide cada acción.
const { get, post, put, del } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), del: vi.fn() }))
vi.mock('../services/api/_core', async (original) => {
  const real = await original<typeof import('../services/api/_core')>()
  return { ...real, default: { get, post, put, delete: del } }
})

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')
type Dic = Record<string, Record<string, string>>
const IDIOMAS = { es, en, zh } as unknown as Record<string, Dic>
const T = (es as unknown as Dic).constructorinformes

const informe = (extra: Partial<Informe> = {}): Informe => ({
  id: null, clave: 'finance_revenue_by_client', alias: ['exec_top_clients'], nombre: 'Ingresos por cliente', nombre_i18n: {},
  descripcion: 'Ingresos agrupados por cliente', categoria: 'finanzas', grafico: 'table',
  bloques: [{ metrica: 'revenue_by_client', dimensiones: [], periodo: 'ultimos_12_meses', limite: 0 }],
  origen: 'sistema', is_public: true, editable: false, revisar: false, ...extra,
})
const LISTA: Informe[] = [
  informe(),
  informe({ id: 'r9', clave: 'r9', nombre: 'Mi informe migrado', categoria: 'otros', origen: 'propio', editable: true,
    is_public: false, revisar: true }),
  informe({ id: null, clave: 'exec_kpi_summary', nombre: 'Resumen de dirección', categoria: 'direccion' }),
]
const RESULTADO: InformeEjecutado = {
  informe: informe(),
  bloques: [
    { metrica: 'revenue_by_client', etiqueta: 'Ingresos por cliente', columnas: ['cliente', 'ingresos'], filas: [['Acme', 1200]],
      truncado: false, motor: { motor: 'postgres', motivo: 'directo', frescura: null, en_directo: true }, version: 'abc123',
      recibo: { id: 'rc1', firmado: true }, pregunta_id: 'p1', avisos: [], error: null },
    { metrica: 'margen_por_proyecto', etiqueta: 'Margen por proyecto', columnas: [], filas: [], truncado: false, motor: null,
      version: null, recibo: null, pregunta_id: null, avisos: [],
      error: { code: 'analitica_metrica_retirada', params: { clave: 'margen_por_proyecto' } } },
  ],
}
const METRICAS = [
  { id: 'm1', clave: 'revenue_by_client', etiqueta: 'Ingresos por cliente', descripcion: '', categoria: 'finanzas', tipo: 'calculada',
    entidad_base: null, dimensiones: ['cliente'], grano: null, grafico_defecto: null, estado: 'certificada', version: 'abc123',
    certificada_por: null, certificada_en: null, propietario_id: null, origen: 'semilla' },
]

beforeEach(() => {
  for (const f of [get, post, put, del]) f.mockReset()
  get.mockImplementation((url: string) => {
    if (url === '/analitica/informes') return Promise.resolve({ data: LISTA })
    if (url.startsWith('/analitica/informes/')) {
      const clave = decodeURIComponent(url.split('/').pop() as string)
      return Promise.resolve({ data: LISTA.find(i => i.clave === clave) ?? informe() })
    }
    if (url === '/analitica/metricas') return Promise.resolve({ data: METRICAS })
    return Promise.reject(new Error(`GET inesperado ${url}`))
  })
  post.mockImplementation((url: string, cuerpo: unknown) => {
    if (url.endsWith('/ejecutar')) return Promise.resolve({ data: RESULTADO })
    if (url === '/analitica/informes') return Promise.resolve({ data: { ...informe(), ...(cuerpo as object), origen: 'empresa', id: 'e1' } })
    return Promise.reject(new Error(`POST inesperado ${url}`))
  })
})

function montar(capacidades: string[], ruta = '/informes') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const auth = { puede: (c: string) => capacidades.includes(c) }
  const nodo: ReactNode = <ReportBuilderPage />
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[ruta]}>
        <AuthContext.Provider value={auth as never}>
          <ToastProvider>
            <AppLangProvider>{nodo}</AppLangProvider>
          </ToastProvider>
        </AuthContext.Provider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const USA = ['analitica.metricas', 'informes.usar', 'exportar.usar']
const GESTIONA = [...USA, 'informes.gestionar']

describe('piezas puras', () => {
  it('ordena por categoría (orden del catálogo) y por nombre', () => {
    expect(ordenarInformes(LISTA).map(i => i.clave)).toEqual(['exec_kpi_summary', 'finance_revenue_by_client', 'r9'])
  })

  it('personalizar uno de serie manda su clave; uno propio no; el límite se limpia', () => {
    const campos = { nombre: ' Ingresos ', descripcion: '', categoria: 'finanzas', grafico: 'table', is_public: false,
      bloques: [{ metrica: 'revenue_by_client', dimensiones: ['cliente'], periodo: 'ultimos_12_meses' as const, grano: null, limite: -3 }] }
    const c = cuerpoDeInforme('personalizar', informe(), campos)
    expect(c.clave).toBe('finance_revenue_by_client')
    expect(c.nombre).toBe('Ingresos')
    expect(c.bloques[0]).toEqual({ metrica: 'revenue_by_client', dimensiones: ['cliente'], periodo: 'ultimos_12_meses', limite: 0 })
    expect(cuerpoDeInforme('nuevo', null, campos).clave).toBeUndefined()
    expect(cuerpoDeInforme('editar', LISTA[1], campos).clave).toBeUndefined()
  })

  it('sin `informes.gestionar` no hay ninguna acción de gestión', () => {
    for (const i of LISTA) expect(Object.values(accionesDeInforme(i, false)).some(Boolean)).toBe(false)
    expect(accionesDeInforme(LISTA[0], true).personalizar).toBe(true)
    expect(accionesDeInforme(LISTA[1], true)).toMatchObject({ editar: true, borrar: true, personalizar: false })
  })
})

describe('ReportBuilderPage', () => {
  it('lista los informes de /analitica/informes con su origen y la marca «Revisar»', async () => {
    montar(USA)
    expect(await screen.findByText('Mi informe migrado')).toBeInTheDocument()
    expect(get).toHaveBeenCalledWith('/analitica/informes')
    expect(screen.getByText('Ingresos por cliente')).toBeInTheDocument()
    expect(screen.getAllByText(T.revisar).length).toBeGreaterThan(0)
    expect(screen.getAllByText(T.origen_sistema).length).toBeGreaterThan(0)
    expect(screen.getAllByText(T.origen_propio).length).toBeGreaterThan(0)
  })

  it('sin `informes.gestionar` no hay botones de gestión (nuevo, personalizar, editar, borrar)', async () => {
    montar(USA, '/informes?informe=r9')
    expect(await screen.findByRole('button', { name: T.ejecutar })).toBeInTheDocument()
    for (const k of ['nuevo', 'personalizar', 'editar', 'borrar', 'restaurar']) {
      expect(screen.queryByRole('button', { name: T[k] })).toBeNull()
    }
  })

  it('con `informes.gestionar` se ofrece crear y gestionar', async () => {
    montar(GESTIONA, '/informes?informe=r9')
    expect(await screen.findByRole('button', { name: T.editar })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: T.borrar })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: T.nuevo })).toBeInTheDocument()
  })

  it('ejecutar llama a /analitica/informes/{clave}/ejecutar y pinta cada bloque: origen o error traducido', async () => {
    montar(USA, '/informes?informe=finance_revenue_by_client')
    fireEvent.click(await screen.findByRole('button', { name: T.ejecutar }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/analitica/informes/finance_revenue_by_client/ejecutar'))
    expect(await screen.findByText('Acme')).toBeInTheDocument()
    // 01-12-2026 (nunca ids a la vista): el bloque nombra la métrica por su etiqueta, no por su clave.
    expect(screen.getByText(T.metrica_y_version.replace('{metrica}', 'Ingresos por cliente').replace('{version}', 'abc123'))).toBeInTheDocument()
    expect(screen.getByText(T.bloque_error)).toBeInTheDocument()
    const errSrv = (es as unknown as Dic).err_srv.analitica_metrica_retirada.replace('{clave}', 'margen_por_proyecto')
    expect(screen.getByText(errSrv)).toBeInTheDocument()
  })

  it('exportar pide el fichero con el formato (solo con `exportar.usar`)', async () => {
    post.mockImplementationOnce(() => Promise.resolve({ data: new Blob(['a;b']) }))
    const url = globalThis.URL as unknown as { createObjectURL?: unknown; revokeObjectURL?: unknown }
    url.createObjectURL = vi.fn(() => 'blob:x')
    url.revokeObjectURL = vi.fn()
    montar(USA, '/informes?informe=finance_revenue_by_client')
    fireEvent.click(await screen.findByRole('button', { name: T.exportar_csv }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/analitica/informes/finance_revenue_by_client/exportar', null,
      { params: { formato: 'csv' }, responseType: 'blob' }))
  })

  it('sin `exportar.usar` no hay botones de exportar', async () => {
    montar(['analitica.metricas', 'informes.usar'], '/informes?informe=finance_revenue_by_client')
    await screen.findByRole('button', { name: T.ejecutar })
    expect(screen.queryByRole('button', { name: T.exportar_csv })).toBeNull()
  })

  it('personalizar uno de serie guarda con POST /analitica/informes y su clave', async () => {
    montar(GESTIONA, '/informes?informe=finance_revenue_by_client')
    fireEvent.click(await screen.findByRole('button', { name: T.personalizar }))
    const dialogo = await screen.findByRole('dialog')
    await within(dialogo).findByText(T.bloque_n.replace('{n}', '1'))
    fireEvent.click(within(dialogo).getByRole('button', { name: T.guardar }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/analitica/informes', expect.objectContaining({
      clave: 'finance_revenue_by_client', bloques: [{ metrica: 'revenue_by_client', dimensiones: [], periodo: 'ultimos_12_meses', limite: 0 }],
    })))
  })

  it('editar uno propio guarda con PUT /analitica/informes/{id}', async () => {
    put.mockResolvedValue({ data: LISTA[1] })
    montar(GESTIONA, '/informes?informe=r9')
    fireEvent.click(await screen.findByRole('button', { name: T.editar }))
    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: T.guardar }))
    await waitFor(() => expect(put).toHaveBeenCalledWith('/analitica/informes/r9', expect.objectContaining({ nombre: 'Mi informe migrado' })))
  })

  it('sin `analitica.metricas` no se piden informes: aviso', () => {
    montar(['informes.usar'])
    expect(screen.getByText(T.sin_metricas)).toBeInTheDocument()
    expect(get).not.toHaveBeenCalled()
  })
})

describe('ruta, menú y retirada de los constructores de antes', () => {
  it('/informes es la página única; /report-builder redirige una versión', () => {
    const app = leer('App.tsx')
    expect(app).toMatch(/<Route path="\/informes" element=\{<ProtectedRoute><Layout><SafeReportBuilder \/>/)
    expect(REPORT_BUILDER_RETIRADO).toBe(true)
    expect(REDIRECCIONES_D7['/report-builder']).toBe('/informes')
    // D-40: la redirección está en la tabla única de rutas antiguas (con sesión).
    expect(RUTAS_ANTIGUAS.find((r) => r.desde === '/report-builder')).toMatchObject({ hasta: '/informes', conSesion: true })
    expect(rutaDeclarada('/informes')?.capacidad).toBe('informes.usar')
    const menu = leer('components/layout/menuLateral.tsx')
    expect(menu).toContain("to: '/informes'")
    expect(menu).not.toContain("to: '/report-builder'")
    expect(menu).toMatch(/'\/informes': 'report_builder'/)
  })

  it('no quedan clientes ni tipos de los constructores retirados', () => {
    const core = leer('services/api/_core.ts')
    expect(core).not.toMatch(/export const (reportBuilderApi|biReportBuilderV2Api)\b/)
    expect(core).not.toMatch(/(reportPresets|previewPreset):/)
    expect(core).not.toMatch(/api\.\w+\('\/(reports\/|bi\/reports\/v2|bi\/intelligence\/reports)/)
    const tipos = leer('services/api/tipos-bi.ts')
    for (const tipo of ['PresetBiV2', 'VistaPreviaDePresetBiV2', 'ExportacionDePresetBiV2', 'PresetAvanzadoBi',
      'VistaPreviaDePresetAvanzado', 'PlantillaDeInforme', 'EsquemaDeInformes', 'VistaPreviaDeInforme']) {
      expect(tipos).not.toMatch(new RegExp(`export type ${tipo}\\b`))
    }
    expect(leer('pages/DataPlatformPage.tsx')).not.toMatch(/reportPresets|previewPreset/)
    expect(fs.existsSync(path.join(raiz, 'pages/ReportBuilderPage.css'))).toBe(false)
  })
})

describe('i18n es/en/zh', () => {
  const pagina = leer('pages/ReportBuilderPage.tsx')
  const usadas = [...new Set([...pagina.matchAll(/t\('constructorinformes\.(\w+)'/g)].map(m => m[1]))]
  const dinamicas = [
    ...['sistema', 'empresa', 'propio', 'compartido'].map(o => `origen_${o}`),
    ...['direccion', 'finanzas', 'comercial', 'entrega', 'operaciones', 'recursos', 'personas', 'service_desk', 'panel', 'otros'].map(c => `cat_${c}`),
    ...['sin_periodo', 'mes_en_curso', 'ultimos_3_meses', 'ultimos_12_meses', 'proximas_12_semanas'].map(p => `periodo_${p}`),
    ...['csv', 'xlsx', 'pdf'].map(f => `exportar_${f}`),
    ...['nuevo', 'editar', 'personalizar'].map(m => `editor_${m}`),
  ]

  it('cada clave nueva existe y no está vacía en los tres idiomas', () => {
    expect(usadas.length).toBeGreaterThan(30)
    for (const [idioma, d] of Object.entries(IDIOMAS)) {
      for (const k of [...usadas, ...dinamicas]) expect(d.constructorinformes?.[k], `${idioma}.constructorinformes.${k}`).toBeTruthy()
      for (const k of ['informes', 'abrir_informe', 'sin_informes']) expect(d.dataplatform?.[k], `${idioma}.dataplatform.${k}`).toBeTruthy()
      expect(d.nav.report_builder).toBeTruthy()
    }
  })

  it('los tres idiomas tienen las mismas claves y las de antes se fueron', () => {
    const claves = (d: Dic) => Object.keys(d.constructorinformes).sort()
    expect(claves(IDIOMAS.en)).toEqual(claves(IDIOMAS.es))
    expect(claves(IDIOMAS.zh)).toEqual(claves(IDIOMAS.es))
    for (const d of Object.values(IDIOMAS)) {
      expect(d.constructor_informes_ui).toBeUndefined()
      expect(d.report_builder).toBeUndefined()
      // `reportbuilder.seleccionar_todos` sigue: lo usa la lista de tareas.
      expect(Object.keys(d.reportbuilder)).toEqual(['seleccionar_todos'])
      expect(d.dataplatform.presets).toBeUndefined()
      expect(d.dataplatform.filas_preview).toBeUndefined()
    }
  })
})
