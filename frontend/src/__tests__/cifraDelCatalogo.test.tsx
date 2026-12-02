/**
 * Teselas de DashKit leyendo del catálogo único del motor (D4, docs/MOTOR_ANALITICO.md §14).
 *
 * La cifra de una tesela con métrica equivalente sale de `POST /analitica/metricas/{clave}/consultar`
 * (la misma que BI y Nexus) y dice de dónde sale (métrica y versión, motor y frescura). Si el catálogo no
 * la sirve, la tesela usa su dato y lo dice con el motivo, como `cifra_del_catalogo` de Nexus.
 */
import type { ReactNode } from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import fs from 'node:fs'
import path from 'node:path'
import { AppLangProvider } from '../i18n/AppLangContext'
import { AuthContext } from '../context/AuthContext'
import { normalizarRespuesta } from '../services/api/analitica'
import {
  MOTIVO_SIN_CAPACIDAD, MOTIVO_SIN_VENTANA, consultaDeCifra, motivoDelFallo, valorDeRespuesta,
} from '../hooks/useCifraDelCatalogo'
import { KpiDelCatalogo } from '../components/dashboard/DashKit'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const { consultar } = vi.hoisted(() => ({ consultar: vi.fn() }))
vi.mock('../services/api/analitica', async (original) => {
  const real = await original<typeof import('../services/api/analitica')>()
  return { ...real, analiticaApi: { ...real.analiticaApi, consultar: (...a: unknown[]) => consultar(...a) } }
})

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')

function montar(nodo: ReactNode, capacidades: string[] | null) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const auth = capacidades ? { puede: (c: string) => capacidades.includes(c) } : null
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthContext.Provider value={auth as never}>
          <AppLangProvider>{nodo}</AppLangProvider>
        </AuthContext.Provider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const tesela = (extra: Record<string, unknown> = {}) => (
  <KpiDelCatalogo label="Activos" respaldo={7}
    metrica={{ clave: 'proyectos_activos', origen: 'proyectos/activos', ...extra }} />
)

// Con llaves: en Vitest 4 lo que devuelve beforeEach es su limpieza, y mockReset() devuelve el propio mock.
beforeEach(() => { consultar.mockReset() })

describe('piezas puras', () => {
  it('la consulta de una tesela: sin dimensiones, con ventana y filtros; nunca SQL', () => {
    expect(consultaDeCifra({ clave: 'tickets_creados' })).toEqual({ metric: 'tickets_creados', dimensions: [], filters: [] })
    const q = consultaDeCifra({ clave: 'horas_imputadas', desde: '2026-11-24', hasta: '2026-11-30',
      filtros: [{ column: 'usuario_id', op: 'eq', values: ['u1'] }] })
    expect(q).toEqual({ metric: 'horas_imputadas', dimensions: [], filters: [{ column: 'usuario_id', op: 'eq', values: ['u1'] }],
      time: { start: '2026-11-24', end: '2026-11-30' } })
    expect(JSON.stringify(q)).not.toMatch(/select/i)
  })

  it('el número: última columna de la primera fila; sin filas, 0; un desglose se suma', () => {
    expect(valorDeRespuesta({ columnas: ['n'], filas: [[12]] })).toBe(12)
    expect(valorDeRespuesta({ columnas: ['n'], filas: [] })).toBe(0)
    expect(valorDeRespuesta({ columnas: ['n'], filas: [[null]] })).toBe(0)
    expect(valorDeRespuesta({ columnas: ['etiqueta', 'valor'], filas: [['a', 2], ['b', '3.5']] })).toBe(5.5)
    expect(valorDeRespuesta({ columnas: ['etiqueta', 'valor'], filas: [['a', 'x'], ['b', 1]] })).toBeNull()
  })

  it('el motivo: el código del servidor, el estado HTTP o «no disponible»', () => {
    expect(motivoDelFallo({ response: { status: 403, data: { code: 'analitica_metrica_no_certificada' } } }))
      .toBe('analitica_metrica_no_certificada')
    expect(motivoDelFallo({ response: { status: 403, data: { detail: { code: 'analitica_metrica_sin_capacidad' } } } }))
      .toBe('analitica_metrica_sin_capacidad')
    expect(motivoDelFallo({ response: { status: 404, data: {} } })).toBe('http_404')
    expect(motivoDelFallo(new Error('red'))).toBe('catalogo_no_disponible')
  })
})

describe('KpiDelCatalogo', () => {
  it('con `analitica.metricas`: la cifra del catálogo con métrica, versión y motor; queda auditada como panel', async () => {
    consultar.mockResolvedValue(normalizarRespuesta({
      columnas: ['valor'], filas: [[42]], metrica: { clave: 'proyectos_activos', version: 'abcdef1234' },
      motor: { motor: 'postgres', motivo: 'directo', frescura: null, en_directo: true }, recibo: { id: 'r1', firmado: true },
      pregunta_id: 'p1',
    }))
    const { container } = montar(tesela(), ['analitica.metricas'])
    expect(await screen.findByText('42')).toBeInTheDocument()
    const origen = container.querySelector('[data-origen="catalogo"]')
    // Nunca identificadores en pantalla (02-12-2026): ni la clave de la métrica ni su versión; van en `data-`.
    expect(origen?.textContent).not.toContain('proyectos_activos')
    expect(origen?.textContent).not.toContain('abcdef12')
    expect(origen?.textContent).not.toContain('PostgreSQL')
    expect(origen?.getAttribute('data-metrica')).toBe('proyectos_activos')
    // 01-12-2026 (nunca ids a la vista): el título dice que hay recibo verificable, sin su id.
    expect(origen?.getAttribute('title')).toBeTruthy()
    expect(origen?.getAttribute('title')).not.toContain('r1')
    expect(consultar).toHaveBeenCalledWith('proyectos_activos', { metric: 'proyectos_activos', dimensions: [], filters: [] },
      'auto', 'panel: proyectos/activos', 'panel')
  })

  it('si el catálogo no la sirve: el dato del panel y el motivo (métrica no certificada)', async () => {
    consultar.mockRejectedValue({ response: { status: 403, data: { code: 'analitica_metrica_no_certificada', params: { clave: 'proyectos_activos' } } } })
    const { container } = montar(tesela(), ['analitica.metricas'])
    await waitFor(() => expect(container.querySelector('[data-origen="operativo"]')).not.toBeNull())
    expect(screen.getByText('7')).toBeInTheDocument()
    expect(container.querySelector('[data-origen="operativo"]')?.getAttribute('data-motivo')).toBe('analitica_metrica_no_certificada')
  })

  it('sin la capacidad no se pide al motor: dato del panel con su motivo', () => {
    const { container } = montar(tesela(), [])
    expect(consultar).not.toHaveBeenCalled()
    expect(screen.getByText('7')).toBeInTheDocument()
    expect(container.querySelector('[data-origen="operativo"]')?.getAttribute('data-motivo')).toBe(MOTIVO_SIN_CAPACIDAD)
  })

  it('sin sesión (widget suelto) tampoco: se comporta como sin capacidad', () => {
    const { container } = montar(tesela(), null)
    expect(consultar).not.toHaveBeenCalled()
    expect(container.querySelector('[data-origen="operativo"]')?.getAttribute('data-motivo')).toBe(MOTIVO_SIN_CAPACIDAD)
  })

  it('una tesela que aún no sabe su periodo no pide nada y lo dice', () => {
    const { container } = montar(tesela({ activa: false }), ['analitica.metricas'])
    expect(consultar).not.toHaveBeenCalled()
    expect(container.querySelector('[data-origen="operativo"]')?.getAttribute('data-motivo')).toBe(MOTIVO_SIN_VENTANA)
  })
})

describe('paneles cableados al catálogo (una sola pieza)', () => {
  const casos: [string, string[]][] = [
    ['pages/ProjectsDashboardPage.tsx', ["clave: 'proyectos_activos'"]],
    ['pages/WorkDashboardPage.tsx', ["clave: 'horas_imputadas', origen: 'mi_trabajo/horas_semana'", "clave: 'horas_imputadas', origen: 'mi_trabajo/horas_mes'"]],
    ['pages/service-desk/MetricsDashboardTab.tsx', ["clave: 'tickets_creados'", "clave: 'satisfaccion_media'"]],
    ['components/servicedesk/WidgetsDelPanel.tsx', ["clave: 'tickets_creados'"]],
  ]
  it.each(casos)('%s pide su métrica al catálogo', (rel, claves) => {
    const texto = leer(rel)
    for (const c of claves) expect(texto).toContain(c)
    // Nada de llamar al motor por su cuenta: siempre por la pieza común.
    expect(texto).not.toMatch(/analiticaApi\.consultar/)
  })

  it('i18n de la tesela en es, en y zh', () => {
    const grupo = (d: unknown) => (d as Record<string, Record<string, string>>).dashkit
    for (const d of [es, en, zh]) {
      for (const k of ['cifra_consultando', 'cifra_catalogo', 'cifra_recibo', 'cifra_operativa',
        'motivo_sin_capacidad', 'motivo_sin_ventana', 'motivo_no_disponible']) {
        expect(grupo(d)[k], k).toBeTruthy()
      }
    }
    expect(grupo(en).cifra_operativa).not.toBe(grupo(es).cifra_operativa)
  })
})
