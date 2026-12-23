/**
 * PENDIENTE 102 (22-12-2026): si una tesela del panel recibe «métrica no certificada» (o retirada), quien no
 * gestiona el catálogo no ve jerga de gobierno de datos («La métrica «Horas imputadas» no está certificada»):
 * solo «Dato del panel». Quien tiene `analitica.catalogo` ve el motivo y el enlace a la ficha de la métrica.
 * Escrito sin ejecutar: se ejecuta en la prueba final.
 */
import type { ReactNode } from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { AppLangProvider } from '../i18n/AppLangContext'
import { AuthContext } from '../context/AuthContext'
import { MOTIVOS_DE_GOBIERNO } from '../hooks/useCifraDelCatalogo'
import { KpiDelCatalogo } from '../components/dashboard/DashKit'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const { consultar } = vi.hoisted(() => ({ consultar: vi.fn() }))
vi.mock('../services/api/analitica', async (original) => {
  const real = await original<typeof import('../services/api/analitica')>()
  return { ...real, analiticaApi: { ...real.analiticaApi, consultar: (...a: unknown[]) => consultar(...a) } }
})

function montar(nodo: ReactNode, capacidades: string[]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const auth = { puede: (c: string) => capacidades.includes(c) }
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

const tesela = () => (
  <KpiDelCatalogo label="Horas" respaldo={12} metrica={{ clave: 'horas_imputadas', origen: 'mi_trabajo/horas_semana' }} />
)
const noCertificada = {
  response: { status: 403, data: { code: 'analitica_metrica_no_certificada', message: 'La métrica «Horas imputadas» no está certificada', params: { clave: 'Horas imputadas' } } },
}

beforeEach(() => { consultar.mockReset() })

describe('tesela con métrica sin certificar (PENDIENTE 102)', () => {
  it('sin analitica.catalogo: solo «Dato del panel», sin jerga ni enlace', async () => {
    consultar.mockRejectedValue(noCertificada)
    const { container } = montar(tesela(), ['analitica.metricas'])
    await waitFor(() => expect(container.querySelector('[data-origen="operativo"]')).not.toBeNull())
    const origen = container.querySelector('[data-origen="operativo"]')
    expect(origen?.getAttribute('data-motivo')).toBe('analitica_metrica_no_certificada')
    expect(origen?.textContent).toBe('Dato del panel')
    expect(origen?.textContent).not.toMatch(/certific/i)
    expect(container.querySelector('a[href*="/metricas"]')).toBeNull()
    expect(screen.getByText('12')).toBeInTheDocument()
  })

  it('con analitica.catalogo: el motivo y el enlace a la ficha, sin la clave a la vista', async () => {
    consultar.mockRejectedValue(noCertificada)
    const { container } = montar(tesela(), ['analitica.metricas', 'analitica.catalogo'])
    await waitFor(() => expect(container.querySelector('[data-origen="operativo"]')).not.toBeNull())
    const enlace = container.querySelector('a[href*="/metricas"]')
    expect(enlace?.getAttribute('href')).toBe('/metricas?metrica=horas_imputadas')
    expect(enlace?.textContent).toBe('Ver la métrica en el catálogo')
    expect(container.querySelector('[data-origen="operativo"]')?.textContent).not.toContain('horas_imputadas')
  })

  it('una retirada también es motivo de gobierno', () => {
    expect(MOTIVOS_DE_GOBIERNO.has('analitica_metrica_retirada')).toBe(true)
    expect(MOTIVOS_DE_GOBIERNO.has('analitica_metrica_sin_capacidad')).toBe(false)
  })

  it('los textos nuevos están en es, en y zh', () => {
    for (const lang of [es, en, zh] as unknown as Array<Record<string, Record<string, string>>>) {
      expect(lang.dashkit.cifra_del_panel).toBeTruthy()
      expect(lang.dashkit.ver_en_el_catalogo).toBeTruthy()
      expect(lang.analitica.certificada_por_producto).toContain('{fecha}')
    }
  })
})
