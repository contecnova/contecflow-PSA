/**
 * 30-11-2026: elección de empresa del superadmin.
 *
 * Reproduce lo que vio el usuario: con la ventana abierta, los 409 `empresa_requerida` de las
 * pantallas de fondo reiniciaban la empresa, el motivo y la duración (se perdía lo escrito); y
 * esos 409 sacaban avisos rojos de error.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const elegir = vi.fn()
let accesoActual: Record<string, unknown> | null = null
vi.mock('../services/api/plataforma', () => ({
  EVENTO_EMPRESA_REQUERIDA: 'contecflow:empresa-requerida',
  accesoEmpresaApi: {
    estado: vi.fn(() => Promise.resolve({ data: { acceso: accesoActual, con_sesion: true, minutos_por_defecto: 60, minutos_maximo: 480 } })),
    empresas: vi.fn(() => Promise.resolve({ data: [
      { id: 'org-a', name: 'Empresa A', slug: 'a' },
      { id: 'org-b', name: 'Empresa B', slug: 'b' },
    ] })),
    elegir: (...a: unknown[]) => elegir(...a),
    salir: vi.fn(() => Promise.resolve({ data: {} })),
  },
}))
vi.mock('../utils/limpiezaDeSesion', () => ({ limpiarAlCambiarDeEmpresa: vi.fn(() => Promise.resolve()) }))
// Textos: la clave con sus parámetros, para poder buscarla.
vi.mock('../i18n/AppLangContext', () => ({
  useAppT: () => (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k),
  useAppLang: () => ({ lang: 'es', t: (k: string) => k }),
}))
const avisoToast = vi.fn()
vi.mock('../context/ToastContext', () => ({
  useToast: () => ({ warning: avisoToast, error: vi.fn(), success: vi.fn(), info: vi.fn() }),
}))

import SelectorDeEmpresaDePlataforma from '../components/layout/SelectorDeEmpresaDePlataforma'
import { shouldToastQueryError } from '../lib/queryErrorBus'

function montar() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}><SelectorDeEmpresaDePlataforma /></QueryClientProvider>)
}

const disparar409 = () => window.dispatchEvent(new CustomEvent('contecflow:empresa-requerida', { detail: { path: '/x' } }))

describe('SelectorDeEmpresaDePlataforma', () => {
  beforeEach(() => {
    accesoActual = null
    elegir.mockReset()
    elegir.mockResolvedValue({ data: {} })
    Object.defineProperty(window, 'location', { value: { assign: vi.fn() }, writable: true })
    try { localStorage.clear() } catch { /* sin almacenamiento */ }
  })

  it('un 409 abre la ventana con la duración por defecto', async () => {
    montar()
    await act(async () => { disparar409() })
    const duracion = await screen.findByRole('spinbutton')
    await waitFor(() => expect((duracion as HTMLInputElement).value).toBe('60'))
  })

  it('los 409 de fondo NO reinician lo elegido y escrito con la ventana abierta', async () => {
    montar()
    await act(async () => { disparar409() })
    const select = await screen.findByRole('combobox')
    await screen.findByRole('option', { name: 'Empresa B' })
    fireEvent.change(select, { target: { value: 'org-b' } })
    const motivo = screen.getByRole('textbox')
    fireEvent.change(motivo, { target: { value: 'Revisar una incidencia' } })

    // Las pantallas de fondo siguen pidiendo datos y reciben 409 varias veces.
    await act(async () => { disparar409(); disparar409(); disparar409() })
    await new Promise(r => setTimeout(r, 50))

    expect((screen.getByRole('combobox') as HTMLSelectElement).value).toBe('org-b')
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('Revisar una incidencia')
  })

  it('«Entrar» envía la empresa, el motivo y la duración, y recarga en el inicio', async () => {
    montar()
    await act(async () => { disparar409() })
    await screen.findByRole('option', { name: 'Empresa A' })
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'org-a' } })
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Soporte al cliente' } })
    await act(async () => { disparar409() })   // un 409 tardío no cambia nada
    const botones = screen.getAllByRole('button')
    const entrar = botones.find(b => !(b as HTMLButtonElement).disabled && /empresa_elegida\.entrar|Entrar/i.test(b.textContent || ''))
    expect(entrar).toBeTruthy()
    await act(async () => { fireEvent.click(entrar!) })
    await waitFor(() => expect(elegir).toHaveBeenCalledWith({ organization_id: 'org-a', motivo: 'Soporte al cliente', minutos: 60 }))
    await waitFor(() => expect(window.location.assign).toHaveBeenCalledWith('/'))
  })

  it('la ventana ya no tiene botón «Salir» (queda en la franja)', async () => {
    montar()
    await act(async () => { disparar409() })
    await screen.findByRole('combobox')
    expect(screen.queryAllByRole('button').some(b => /empresa_elegida\.salir/.test(b.textContent || ''))).toBe(false)
  })

  it('con empresa elegida: el botón muestra empresa y hora, sin franja, y no se reabre con un 409', async () => {
    accesoActual = { id: 'acc-1', organization_id: 'org-a', organization_name: 'Empresa A', motivo: 'Soporte',
      expira: new Date(Date.now() + 3600_000).toISOString(), desde: new Date().toISOString(), minutos: 60 }
    montar()
    const boton = await screen.findByRole('button', { name: /empresa_elegida\.viendo/ })
    expect(boton.textContent).toContain('empresa_elegida.boton_empresa')
    expect(boton.textContent).toContain('Empresa A')
    expect(document.querySelector('.layo-banner-fijo')).toBeNull()       // ya no hay franja fija
    await act(async () => { disparar409() })
    await new Promise(r => setTimeout(r, 50))
    expect(screen.queryByRole('combobox')).toBeNull()                // la ventana no se ha abierto sola
  })

  it('el 409 empresa_requerida no saca aviso rojo; otros errores sí', () => {
    expect(shouldToastQueryError({ response: { status: 409, data: { code: 'empresa_requerida' } } })).toBe(false)
    expect(shouldToastQueryError({ response: { status: 409, data: { code: 'otro' } } })).toBe(true)
  })
})
