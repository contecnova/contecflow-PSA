/**
 * 09-12-2026 (PENDIENTE 48): `<html lang>` sigue al idioma de la interfaz (antes quedaba en el `es` del index.html).
 */
import { useEffect } from 'react'
import { describe, it, expect } from 'vitest'
import { render, act } from '@testing-library/react'
import { AppLangProvider, useAppLang } from '../AppLangContext'

let cambiar: (code: string) => void = () => {}

function Sonda() {
  const { setLang } = useAppLang()
  useEffect(() => { cambiar = setLang }, [setLang])
  return null
}

describe('html lang', () => {
  it('cambia con el idioma elegido', async () => {
    render(<AppLangProvider><Sonda /></AppLangProvider>)
    for (const code of ['en', 'zh', 'es']) {
      await act(async () => { cambiar(code) })
      expect(document.documentElement.lang).toBe(code)
    }
  })
})
