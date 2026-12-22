// Importar desde Excel (PENDIENTE 98): el asistente común. Elegir fichero → revisar (sin guardar) → importar.
// Con errores no deja importar; un fallo al confirmar dice la fila; nunca enseña identificadores.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const { api } = vi.hoisted(() => ({ api: { plantilla: vi.fn(), vistaPrevia: vi.fn(), confirmar: vi.fn() } }))

vi.mock('../services/api/importar', () => ({ importarApi: api }))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppT: () => t, useAppLang: () => ({ lang: 'es', t }) }
})
vi.mock('../utils/helpers', async orig => ({
  ...(await orig<typeof import('../utils/helpers')>()),
  extractErr: () => 'motivo traducido',
  downloadBlob: vi.fn(),
}))

import AsistenteDeImportacion, { mensajeDeConfirmacion } from '../components/importar/AsistenteDeImportacion'
import type { VistaPreviaDeImportacion } from '../services/api/importar'

const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)

function envolver(nodo: ReactNode) {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{nodo}</QueryClientProvider>,
  )
}

const vista = (cambios: Partial<VistaPreviaDeImportacion> = {}): VistaPreviaDeImportacion => ({
  tipo: 'clientes',
  columnas: [{ clave: 'nombre', titulo: 'Nombre', obligatoria: true }, { clave: 'estado', titulo: 'Estado', obligatoria: false }],
  filas: [
    { fila: 2, estado: 'nueva', valores: { nombre: 'Nórdica Logística' }, errores: [], acciones: ['cliente', 'contacto'] },
    { fila: 3, estado: 'repetida', valores: { nombre: 'Acme Industries SA' }, errores: [], acciones: [] },
  ],
  totales: { nuevas: 1, repetidas: 1, con_errores: 0 },
  max_filas: 2000,
  ...cambios,
})

function elegirFichero() {
  const input = screen.getByLabelText('importar.elegir_fichero') as HTMLInputElement
  const fichero = new File(['x'], 'clientes.xlsx', { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
  fireEvent.change(input, { target: { files: [fichero] } })
  return fichero
}

describe('AsistenteDeImportacion', () => {
  beforeEach(() => Object.values(api).forEach(f => f.mockReset()))

  it('avisa de que es todo o nada y no deja revisar sin fichero', () => {
    envolver(<AsistenteDeImportacion tipo="clientes" onClose={() => {}} />)
    expect(screen.getByText('importar.todo_o_nada')).toBeTruthy()
    expect(screen.getByText('importar.no_se_guarda')).toBeTruthy()
    expect((screen.getByRole('button', { name: 'importar.revisar' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('con personas avisa de los datos personales', () => {
    envolver(<AsistenteDeImportacion tipo="personas" onClose={() => {}} />)
    expect(screen.getByText('importar.rgpd_personas')).toBeTruthy()
  })

  it('imputaciones y gastos avisan de que se importan a nombre de quien importa (PENDIENTE 99)', () => {
    const { unmount } = envolver(<AsistenteDeImportacion tipo="imputaciones" onClose={() => {}} />)
    expect(screen.getByText('importar.propias_imputaciones')).toBeTruthy()
    expect(screen.getByText('importar.titulo_imputaciones')).toBeTruthy()
    unmount()
    envolver(<AsistenteDeImportacion tipo="gastos" onClose={() => {}} />)
    expect(screen.getByText('importar.propios_gastos')).toBeTruthy()
    expect(screen.queryByText('importar.propias_imputaciones')).toBeNull()
  })

  it('revisa, enseña nuevas y repetidas, importa y da el resumen', async () => {
    api.vistaPrevia.mockResolvedValue(vista())
    api.confirmar.mockResolvedValue({ tipo: 'clientes', creados: { clientes: 1, contactos: 1 }, totales: vista().totales })
    const onImportado = vi.fn()
    envolver(<AsistenteDeImportacion tipo="clientes" onClose={() => {}} onImportado={onImportado} />)
    const fichero = elegirFichero()
    fireEvent.click(screen.getByRole('button', { name: 'importar.revisar' }))
    await waitFor(() => expect(screen.getByText('Nórdica Logística')).toBeTruthy())
    expect(api.vistaPrevia).toHaveBeenCalledWith('clientes', fichero)
    expect(screen.getByText('importar.estado_nueva')).toBeTruthy()
    expect(screen.getByText('importar.estado_repetida')).toBeTruthy()
    expect(screen.getByText('importar.accion_cliente · importar.accion_contacto')).toBeTruthy()
    expect(screen.getByText('importar.ya_existe')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'importar.importar_n {"n":1}' }))
    await waitFor(() => expect(onImportado).toHaveBeenCalled())
    expect(api.confirmar).toHaveBeenCalledWith('clientes', fichero)
    expect(screen.getByText('importar.creados_clientes {"n":1} · importar.creados_contactos {"n":1}')).toBeTruthy()
  })

  it('con errores enseña columna y motivo y no deja importar', async () => {
    api.vistaPrevia.mockResolvedValue(vista({
      filas: [{
        fila: 2, estado: 'error', valores: { nombre: 'X', estado: 'durmiendo' }, acciones: [],
        errores: [{ columna: 'estado', code: 'importar_valor_no_permitido', params: { valor: 'durmiendo' } }],
      }],
      totales: { nuevas: 0, repetidas: 0, con_errores: 1 },
    }))
    envolver(<AsistenteDeImportacion tipo="clientes" onClose={() => {}} />)
    elegirFichero()
    fireEvent.click(screen.getByRole('button', { name: 'importar.revisar' }))
    await waitFor(() => expect(screen.getByText('importar.corrige_y_vuelve')).toBeTruthy())
    expect(screen.getByText('Estado: err_srv.importar_valor_no_permitido {"valor":"durmiendo"}')).toBeTruthy()
    expect((screen.getByRole('button', { name: 'importar.importar_n {"n":0}' }) as HTMLButtonElement).disabled).toBe(true)
    expect(api.confirmar).not.toHaveBeenCalled()
  })

  it('un fallo al confirmar dice la fila', () => {
    const e = { response: { status: 422, data: { code: 'importar_fila_fallida', params: { fila: 7 } } } }
    expect(mensajeDeConfirmacion(e, t as never)).toBe('importar.error_en_fila {"fila":7,"mensaje":"motivo traducido"}')
    expect(mensajeDeConfirmacion(new Error('x'), t as never)).toBe('motivo traducido')
  })
})
