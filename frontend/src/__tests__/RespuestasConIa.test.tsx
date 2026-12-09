// PENDIENTE 49: el panel de respuestas propuestas por la IA no guarda nada; «Aceptar» pone el valor en el
// formulario y dice al padre qué preguntas se tomaron (con el token) para mandarlas al guardar.
import { vi, describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => ({
  useAppT: () => (k: string) => k,
  useAppLang: () => ({ t: (k: string) => k, lang: 'es', translations: {} }),
}))

import RespuestasConIa from '../components/formularios/RespuestasConIa'
import type { Definicion } from '../lib/formularios/evaluar'

const DEF: Definicion = { secciones: [{ clave: 'c', preguntas: [
  { clave: 'a', tipo: 'opcion_unica', textos: { es: 'Objetivos' }, opciones: [{ clave: 'si', textos: { es: 'Sí' } }] },
  { clave: 'b', tipo: 'texto_largo', textos: { es: 'Qué fue bien' } },
] }] }

describe('RespuestasConIa', () => {
  it('propone sin guardar; aceptar rellena y avisa con el token; descartar la quita', async () => {
    const pedir = vi.fn().mockResolvedValue({ token: 'tk', descartadas: 1, propuestas: [
      { pregunta: 'a', valor: 'si', comentario: null, motivo: 'plan' },
      { pregunta: 'b', valor: 'Todo', comentario: null, motivo: null }] })
    const onAceptar = vi.fn()
    const onTomadas = vi.fn()
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RespuestasConIa definicion={DEF} idioma="es" pedir={pedir} onAceptar={onAceptar} onTomadas={onTomadas} />
      </QueryClientProvider>)
    fireEvent.click(screen.getByText('frm.ia_proponer_respuestas'))
    await waitFor(() => expect(screen.getByText('Objetivos')).toBeTruthy())
    expect(screen.getByText('Sí')).toBeTruthy()                 // el valor legible, nunca la clave
    expect(screen.getByText('frm.ia_descartadas')).toBeTruthy()
    expect(onAceptar).not.toHaveBeenCalled()
    fireEvent.click(screen.getAllByText('frm.ia_aceptar')[0])
    expect(onAceptar).toHaveBeenCalledWith('a', { valor: 'si' })
    expect(onTomadas).toHaveBeenLastCalledWith({ token: 'tk', preguntas: ['a'] })
    fireEvent.click(screen.getByText('frm.ia_descartar'))
    expect(screen.queryByText('Qué fue bien')).toBeNull()
    expect(onAceptar).toHaveBeenCalledTimes(1)
  })
})
