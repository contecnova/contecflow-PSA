import { describe, it, expect } from 'vitest'
import { extractErr, statusColor } from './helpers'

describe('helpers', () => {
  it('extractErr normalizes pydantic array errors', () => {
    const err = {
      response: {
        data: {
          detail: [
            { loc: ['body', 'email'], msg: 'field required' },
            { loc: ['body', 'password'], msg: 'too short' },
          ],
        },
      },
    }
    expect(extractErr(err)).toContain('email: field required')
    expect(extractErr(err)).toContain('password: too short')
  })

  it('statusColor falls back safely for unknown status', () => {
    expect(statusColor('in_progress')).toBe('var(--accent)')
    expect(statusColor('unknown_status')).toBe('var(--text-3)')
  })
})

describe('extractErr: texto genérico en el idioma del operador', () => {
  const sinDetalle = { response: { data: {} } }
  it('sale en en y zh, y en es por defecto', async () => {
    const { loadLanguage } = await import('../i18n/appTranslations.ts')
    const { GENERIC_ERROR_FALLBACK } = await import('../constants/errors')
    await loadLanguage('en')
    await loadLanguage('zh')
    try {
      localStorage.setItem('contecflow_operator_lang', 'en')
      expect(extractErr(sinDetalle)).toBe('Unexpected error')
      expect(extractErr(sinDetalle, GENERIC_ERROR_FALLBACK)).toBe('Unexpected error')
      localStorage.setItem('contecflow_operator_lang', 'zh')
      expect(extractErr(sinDetalle)).toBe('意外错误')
      expect(extractErr(sinDetalle, GENERIC_ERROR_FALLBACK)).toBe('意外错误')
      localStorage.setItem('contecflow_operator_lang', 'es')
      expect(extractErr(sinDetalle)).toBe('Error inesperado')
    } finally {
      localStorage.setItem('contecflow_operator_lang', 'es')
    }
  })
  it('respeta un fallback explícito distinto del genérico', () => {
    expect(extractErr(sinDetalle, 'Otro texto')).toBe('Otro texto')
  })
})

describe('extractErr: un 500 muestra la referencia del registro', () => {
  it('con request_id, el aviso lleva sus 8 primeros caracteres', () => {
    const err = { response: { status: 500, data: { detail: 'Internal Server Error', request_id: '5dd7ac1f-7f4d-4549-9b5e-ae34234c82d5' } } }
    const texto = extractErr(err)
    expect(texto).toContain('5dd7ac1f')
    expect(texto).not.toContain('Internal Server Error')
  })
  it('sin request_id, sigue como antes', () => {
    expect(extractErr({ response: { status: 500, data: { detail: 'Internal Server Error' } } })).toBe('Internal Server Error')
  })
})

describe('fmtRelative (PENDIENTE 72: Intl.RelativeTimeFormat, sin date-fns)', () => {
  it('usa la unidad mayor que cabe, en pasado y en futuro', async () => {
    const { textoRelativo, fijarIdiomaDeFormato } = await import('./helpers')
    fijarIdiomaDeFormato('es')
    const ahora = Date.parse('2026-12-12T12:00:00Z')
    expect(textoRelativo(new Date(ahora - 2 * 3600_000), ahora)).toBe('hace 2 horas')
    expect(textoRelativo(new Date(ahora - 86400_000), ahora)).toBe('ayer')
    expect(textoRelativo(new Date(ahora + 3 * 86400_000), ahora)).toBe('dentro de 3 días')
    fijarIdiomaDeFormato('en')
    expect(textoRelativo(new Date(ahora - 5 * 60_000), ahora)).toBe('5 minutes ago')
    fijarIdiomaDeFormato(null)
  })

  it('una fecha no válida da «—» en vez de lanzar', async () => {
    const { fmtRelative } = await import('./helpers')
    expect(fmtRelative('no-es-fecha')).toBe('—')
    expect(fmtRelative(null)).toBe('—')
  })
})
