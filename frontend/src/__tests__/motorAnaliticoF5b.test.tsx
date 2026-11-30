/**
 * F5b del motor analítico (30-11-2026, docs/MOTOR_ANALITICO.md §17). Escrito sin ejecutar (prueba general).
 *
 * - Pestaña «Ejemplos» de `/metricas/catalogo`: lista del banco de ejemplos validados con filtros y retirada.
 * - NexusAssist: al restaurar una conversación de «Preguntar a los datos», cada respuesta recupera la del motor.
 * - Teselas nuevas del catálogo (finanzas, service desk, equipo) y canal `panel`.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import fs from 'node:fs'
import path from 'node:path'
import { AppLangProvider } from '../i18n/AppLangContext'
import { ToastProvider } from '../context/ToastContext'
import { ConfirmProvider } from '../context/ConfirmContext'
import { emparejarTurnosDelMotor, normalizarRespuesta } from '../services/api/analitica'
import type { RespuestaAnalitica, Turno } from '../services/api/analitica'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const { ejemplos, activarEjemplo } = vi.hoisted(() => ({ ejemplos: vi.fn(), activarEjemplo: vi.fn() }))
vi.mock('../services/api/analitica', async (original) => {
  const real = await original<typeof import('../services/api/analitica')>()
  return {
    ...real,
    analiticaApi: {
      ...real.analiticaApi,
      ejemplos: (...a: unknown[]) => ejemplos(...a),
      activarEjemplo: (...a: unknown[]) => activarEjemplo(...a),
    },
  }
})

import EjemplosValidados from '../components/analitica/EjemplosValidados'

const raiz = path.resolve(__dirname, '..')
const leer = (rel: string) => fs.readFileSync(path.join(raiz, rel), 'utf8')

beforeEach(() => { ejemplos.mockReset(); activarEjemplo.mockReset() })

describe('banco de ejemplos validados', () => {
  it('lista los ejemplos con su tipo, plan y estado, y pide la página filtrada (activos por defecto)', async () => {
    ejemplos.mockResolvedValue({
      items: [
        { id: 'e1', pregunta: 'Horas imputadas por proyecto', plan: { metric: 'horas_imputadas' }, sql: null, tipo: 'validada',
          activa: true, origen: 'motor', usos: 4, validada_por: 'u1', validada_por_nombre: 'Ana', creado_en: '2026-11-30T10:00:00', ultimo_uso_en: null },
      ],
      total: 1, page: 1, page_size: 30,
    })
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AppLangProvider>
            <ToastProvider>
              <ConfirmProvider><EjemplosValidados /></ConfirmProvider>
            </ToastProvider>
          </AppLangProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    await waitFor(() => expect(screen.getByText('Horas imputadas por proyecto')).toBeTruthy())
    expect(screen.getByText('horas_imputadas')).toBeTruthy()
    expect(screen.getByText('Ana')).toBeTruthy()
    expect(ejemplos).toHaveBeenCalledWith(expect.objectContaining({ activa: true, page: 1 }))
  })

  it('la pestaña está en la capa semántica y el cliente usa las rutas del servidor', () => {
    const pagina = leer('pages/analitica/CatalogoSemanticoPage.tsx')
    expect(pagina).toContain("'ejemplos'")
    expect(pagina).toContain('<EjemplosValidados />')
    const cliente = leer('services/api/analitica.ts')
    expect(cliente).toContain('`${B}/preguntas/ejemplos`')
    expect(cliente).toContain('`${B}/preguntas/ejemplos/${id}`')
  })

  it('las claves nuevas están en los tres idiomas', () => {
    const claves = ['tab_ejemplos', 'ejemplo_retirar', 'ejemplo_activar', 'ejemplo_retirar_confirmar', 'sin_ejemplos', 'canal_panel']
    for (const idioma of [es, en, zh] as unknown as Array<{ analitica: Record<string, string> }>) {
      for (const c of claves) expect(idioma.analitica[c], c).toBeTruthy()
    }
    for (const idioma of [es, en, zh] as unknown as Array<{ dashkit: Record<string, string> }>) {
      expect(idioma.dashkit.motivo_sin_datos).toBeTruthy()
    }
  })
})

describe('NexusAssist recupera la conversación del motor', () => {
  const turno = (pregunta: string, valor: number): Turno => ({
    id: pregunta, pregunta, fecha: null,
    respuesta: normalizarRespuesta({ estado: 'ok', columnas: ['v'], filas: [[valor]], texto: `${valor}` }),
  })

  it('empareja cada respuesta con el turno de su pregunta y deja el resto como estaba', () => {
    const mensajes: { role: string; content: string; analitica?: RespuestaAnalitica; pregunta?: string }[] = [
      { role: 'user', content: 'Horas del mes' },
      { role: 'assistant', content: '120' },
      { role: 'user', content: 'Tickets abiertos' },
      { role: 'assistant', content: '7' },
      { role: 'assistant', content: 'suelto' },
    ]
    const salida = emparejarTurnosDelMotor(mensajes, [turno('Tickets abiertos', 7), turno('Horas del mes', 120)])
    expect(salida[1].analitica?.filas).toEqual([[120]])
    expect(salida[1].pregunta).toBe('Horas del mes')
    expect(salida[3].analitica?.filas).toEqual([[7]])
    expect(salida[4].analitica).toBeUndefined()
    expect(mensajes[1]).not.toHaveProperty('analitica')
  })

  it('al restaurar pide la conversación del motor si la guardada es de «Preguntar a los datos»', () => {
    const panel = leer('components/layout/NexusAssistPanel.tsx')
    expect(panel).toContain("data.context_type === 'analitica'")
    expect(panel).toContain('analiticaApi.conversacion(motor)')
    expect(panel).toContain('emparejarTurnosDelMotor')
  })
})

describe('teselas del catálogo y canal panel', () => {
  it('las teselas sin equivalente leen ahora del catálogo', () => {
    const finanzas = leer('pages/FinanceDashboardPage.tsx')
    for (const c of ['ingresos_cartera', 'costes_cartera', 'margen_bruto_cartera', 'clientes_activos', 'pipeline_abierto', 'facturas_pendientes_importe']) {
      expect(finanzas).toContain(`clave: '${c}'`)
    }
    const sd = leer('pages/service-desk/MetricsDashboardTab.tsx')
    for (const c of ['tickets_en_curso', 'tickets_resueltos', 'mttr_minutos', 'sla_brechas_resolucion', 'sla_cumplimiento_resueltos']) {
      expect(sd).toContain(`clave: '${c}'`)
    }
    expect(sd).toContain('<GaugeDelCatalogo')
    const equipo = leer('pages/TeamDashboardPage.tsx')
    for (const c of ['personas_activas', 'objetivos_okr', 'ausencias_hoy', 'ausencias_pendientes']) {
      expect(equipo).toContain(`clave: '${c}'`)
    }
  })

  it('la tesela se audita con canal panel', () => {
    expect(leer('hooks/useCifraDelCatalogo.ts')).toContain("`panel: ${p.origen}`, 'panel')")
    expect(leer('services/api/analitica.ts')).toContain("canal: 'api' | 'panel' = 'api'")
  })
})
